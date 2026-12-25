"""
THERMO_DB — base de datos termodinámica rigurosa.

Carga lazy desde data/thermo_db.md (Antoine + DIPPR Cp + ΔH_f) y
expone una API estructurada.  La primera llamada parsea el archivo
(~100ms para 108 componentes); las siguientes leen del cache.

Capas cubiertas:
  · Capa 1 — Antoine: log10(P_sat/kPa) = A - B/(T_°C + C)
  · Capa 2a — Cp gas DIPPR-100: J/(kmol·K), polinomio cuártico en T_K
  · Capa 2b — Cp líquido DIPPR-100: idem
  · Capa 3 — ΔH_f° a 298.15 K, kJ/mol (gas/liq)

Funciones derivadas:
  · ΔH_vap(T) via Clausius-Clapeyron desde Antoine + Tb (no necesita
    valor tabulado; lo deriva).
  · Bubble point T de mezclas (vía Antoine de los componentes).

API:
  get(name)                      → ComponentThermo | None
  cp_kJ_kg_K(name, T_C, phase)   → float (compat con solver actual)
  cp_mix_kJ_kg_K(comp, T_C, ph)  → idem para mezclas (weighted avg)
  vapor_pressure_kPa(name, T_C)  → float
  bubble_T_C(comp, P_kPa=101.3)  → float
  delta_h_vap_kJ_kg(name, T_C)   → float
  has(name)                      → bool

Naming: los nombres del .md (e.g., 'Methanol') se normalizan a
lowercase con '_' (e.g., 'methanol') para coincidir con las claves
de components.py (catálogo viejo) y de los streams en flowsheet_model.
"""

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

R_GAS = 8.314         # J/(mol·K)
T_REF_K = 298.15      # K
P_ATM_KPA = 101.325


@dataclass
class ComponentThermo:
    name:    str                   # canónico: lowercase + underscores
    label:   str                   # del .md, ej "Methanol (CH4O)"
    cas:     str = ""
    formula: str = ""
    mw:      float = 0.0           # g/mol
    tb_c:    float = 0.0           # ebullición a 1 atm (°C)
    tc_c:    Optional[float] = None
    pc_bar:  Optional[float] = None
    omega:   Optional[float] = None
    # Antoine: log10(P_sat/kPa) = A - B/(T_°C + C)
    antoine_A: Optional[float] = None
    antoine_B: Optional[float] = None
    antoine_C: Optional[float] = None
    antoine_range_C: Tuple[float, float] = (0, 0)
    # Cp DIPPR-100: J/(kmol·K), T en K
    cp_gas_coefs:   Optional[Tuple[float, float, float, float, float]] = None
    cp_gas_range_K: Tuple[float, float] = (0, 0)
    # NIST Shomate segments: (Tmin, Tmax, A, B, C, D, E), Cp in J/mol/K,
    # t=T/1000.  Explicit data file retains the source and validity range.
    cp_gas_shomate: List[Tuple[float, ...]] = field(default_factory=list)
    cp_condensed_powers: List[Tuple[float, float]] = field(default_factory=list)
    cp_condensed_range_K: Tuple[float, float] = (0, 0)
    # Calidad del Cp condensado (clave "data_quality" del JSON): "" si es
    # un dato con fuente medida; "estimated" si sale de un método de
    # estimación.  Un Cp estimado sigue usándose, pero el auditor avisa
    # (property_model, warning) con el texto de "data_quality_warning".
    cp_condensed_quality: str = ""
    cp_condensed_quality_warning: str = ""
    cp_liq_coefs:   Optional[Tuple[float, float, float, float, float]] = None
    cp_liq_range_K: Tuple[float, float] = (0, 0)
    # ΔH_f° (kJ/mol)
    dh_f_gas_kJ_mol: Optional[float] = None
    dh_f_liq_kJ_mol: Optional[float] = None
    # Calidad de la data
    quality: str = ""              # 'NIST', 'DIPPR', 'FIT', 'Joback', 'estim'
    # Override de densidad (Capa 7) — si vienen de la segunda db de
    # densidades experimentales, calibran Spencer-Danner-Yamada para
    # matchear un punto experimental.
    rho_ref_kg_m3: Optional[float] = None   # densidad experimental
    rho_ref_T_C:   Optional[float] = None   # T del punto experimental
    z_ra_override: Optional[float] = None   # Z_RA pre-calibrado

    # ---- Capa 8 — viscosidad y conductividad líquidas (ciclo 4 C.1) ----
    # Mismo patrón declarativo que rho_ref: UN punto experimental por
    # línea del .md, nada de tablas paralelas.  μ(T) se extrapola con
    # Lewis-Squires desde el punto; k se toma del punto (varía débil
    # con T).  None = capa despoblada → los consumidores conservan sus
    # defaults documentados (pressure_drop heurístico, U por servicio).
    mu_ref_mPa_s: Optional[float] = None    # μ líquida [mPa·s] @ mu_ref_T_C
    mu_ref_T_C:   Optional[float] = None
    k_liq_W_mK:   Optional[float] = None    # k líquida [W/(m·K)] @ k_liq_T_C
    k_liq_T_C:    Optional[float] = None

    # ---- Capa 4b (predictor) — campos cheminformaticos ----
    # SMILES canonico para el predictor. Si vacio, predictor cae a
    # lookup manual de grupos (functional_groups_db.md).
    smiles: str = ""
    # Grupos funcionales detectados (lista de strings, populada por
    # functional_groups.detect_groups() lazy on demand).
    functional_groups: List[str] = field(default_factory=list)
    # Procedencia del compuesto.
    #   'unverified'   — DEFAULT honesto: el dato existe y se usa, pero su
    #                    fuente NO está confirmada en el catálogo (.md no
    #                    declara procedencia).  Los valores son buenos
    #                    (verificados contra NIST en barridos, error ~0%);
    #                    lo único que no se conoce es la fuente.  NO afirmar
    #                    'experimental' sin base — sería falsa precisión.
    #   'pseudo'       — pseudo-componente (cut de petróleo, sólido
    #                    alimentario, especie sin VLE/DIPPR riguroso) según
    #                    data/pseudo_components.json.  No tiene datos
    #                    experimentales por definición.
    #   'experimental' — del thermo_db curado con fuente CONFIRMADA
    #                    (NIST/DIPPR/FIT).  Sólo si hay base, no por default.
    #   'estimated'    — estimado via Joback/Benson
    #   'predicted'    — producto generado por un template del predictor
    origin: str = "unverified"
    # Si origin in ('estimated', 'predicted'): cual metodo lo estimo.
    estimation_method: str = ""        # 'joback', 'benson', 'auto_combustion'
    # Bandas de incertidumbre por campo, en su escala natural.
    # Ej: {'dh_f': 12.0, 'cp_gas_298': 5.0} (en kJ/mol y J/(mol·K)).
    estimation_uncertainty: Dict[str, float] = field(default_factory=dict)
    # Si origin == 'predicted': el template T01..T20 que lo genero.
    parent_transformation: Optional[str] = None

    # ---- Métodos ----
    def cp_J_mol_K(self, T_K: float, phase: str = "liquid") -> Optional[float]:
        """Cp en J/(mol·K) a T en K para la fase indicada.
        Devuelve None si no hay coeficientes para esa fase."""
        if self.cp_condensed_powers:
            # A nonvolatile solid carried by a gas stream remains a solid;
            # use its particulate Cp, never an invented atomic-gas Cp.
            # Outside the validity range the Cp is held at the range limit
            # (no silent extrapolation of the correlation); the consistency
            # audit warns about it (category property_range, D3.3).
            lo, hi = self.cp_condensed_range_K
            T_K = min(max(T_K, lo), hi)
            return self.mw * sum(a * T_K**p for p, a in self.cp_condensed_powers)
        if phase in ("vapor", "gas"):
            if self.cp_gas_shomate:
                for lo, hi, a, b, c, d, e in self.cp_gas_shomate:
                    if lo <= T_K <= hi:
                        t = T_K / 1000.0
                        return a + b*t + c*t*t + d*t*t*t + e/(t*t)
                return None
            coefs = self.cp_gas_coefs
        else:
            coefs = self.cp_liq_coefs
        if coefs is None:
            return None
        c1, c2, c3, c4, c5 = coefs
        cp_kmol = c1 + c2*T_K + c3*T_K**2 + c4*T_K**3 + c5*T_K**4
        return cp_kmol / 1000.0   # J/(kmol·K) → J/(mol·K)

    def cp_kJ_kg_K(self, T_C: float, phase: str = "liquid") -> Optional[float]:
        """Cp en kJ/(kg·K) a T en °C — compat con solver."""
        if self.mw <= 0:
            return None
        T_K = T_C + 273.15
        cp_J_mol_K = self.cp_J_mol_K(T_K, phase)
        if cp_J_mol_K is None:
            return None
        # J/(mol·K) ÷ MW(g/mol) = J/(g·K) = kJ/(kg·K) (mismas unidades)
        return cp_J_mol_K / self.mw

    def vapor_pressure_kPa(self, T_C: float) -> Optional[float]:
        """Presión de vapor a T en °C, en kPa."""
        if self.antoine_A is None:
            return None
        denom = T_C + self.antoine_C
        if abs(denom) < 1e-9:
            return None
        log10_P = self.antoine_A - self.antoine_B / denom
        # Acotar el exponente: a T muy fuera del rango Antoine el valor
        # diverge y 10**log10_P desborda float (OverflowError).  Clamp a un
        # rango físico amplio (1e-30 .. 1e30 kPa) — no afecta valores válidos.
        if log10_P > 30.0:
            return 1e30
        if log10_P < -30.0:
            return 0.0
        return 10.0 ** log10_P

    def delta_h_vap_kJ_mol(self, T_C: float) -> Optional[float]:
        """ΔH_vap a T (°C) via Clausius-Clapeyron desde Antoine.
        d(ln P)/dT = ΔH_vap / (R · T²)
        de Antoine: d(log10 P)/dT = B / (T_°C + C)²
        d(ln P)/dT = ln(10) · B / (T_°C + C)²
        ⇒ ΔH_vap = R · T_K² · ln(10) · B / (T_°C + C)²
        """
        if self.antoine_B is None or self.antoine_C is None:
            return None
        T_K = T_C + 273.15
        denom = (T_C + self.antoine_C) ** 2
        if denom < 1e-9:
            return None
        # R en J/(mol·K), T_K en K, B en °C-units → ΔH en J/mol
        dh_J_mol = R_GAS * T_K * T_K * math.log(10) * self.antoine_B / denom
        return dh_J_mol / 1000.0  # → kJ/mol

    def delta_h_vap_kJ_kg(self, T_C: float) -> Optional[float]:
        """ΔH_vap a T en °C, kJ/kg."""
        if self.mw <= 0:
            return None
        dh_kJ_mol = self.delta_h_vap_kJ_mol(T_C)
        if dh_kJ_mol is None:
            return None
        # kJ/mol ÷ MW(g/mol) = kJ/g = kJ/kg (el factor 1000 cancela)
        return dh_kJ_mol * 1000.0 / self.mw

    # --- Capa 7: densidad líquida (Spencer-Danner-Rackett) ---
    def density_kg_m3(self, T_C: float) -> Optional[float]:
        """Densidad del líquido saturado a T (°C), en kg/m³.

        Ecuación de Spencer-Danner (Rackett modificada):
            V_sat = (R·Tc/Pc) · Z_RA ^ [1 + (1 - Tr)^(2/7)]
            ρ_L  = MW / V_sat
        Z_RA = 0.29056 - 0.08775·ω   (Spencer-Danner)

        Requiere Tc, Pc, ω, MW. Devuelve None si falta algo.

        Precisión típica:
          · Hidrocarburos no polares: 1-3% error.
          · Polares ligeros (alcoholes): 3-7% error.
          · Agua / ácidos / aminas (puente H fuerte): hasta 15% error
            — Rackett subestima por no capturar bien el puente H.

        Para T > Tc, devuelve None (no hay líquido saturado).

        Calibración Spencer-Danner-Yamada (cuando hay data experimental):
            Si rho_ref_kg_m3 + rho_ref_T_C están definidos (vienen de la
            segunda db de densidades experimentales), se recalcula un
            Z_RA "efectivo" que matchea ese punto exacto.  Esto baja
            errores de 12% → <2% para agua, alcoholes, etc.
        """
        if (self.tc_c is None or self.pc_bar is None
                or self.mw <= 0):
            return None
        T_K = T_C + 273.15
        Tc_K = self.tc_c + 273.15
        if T_K >= Tc_K:
            return None   # supercrítico, no hay líquido
        Pc_Pa = self.pc_bar * 1e5
        Tr = T_K / Tc_K

        # --- Determinar Z_RA: override, calibrado o calculado de ω ---
        if self.z_ra_override is not None:
            Z_RA = self.z_ra_override
        elif (self.rho_ref_kg_m3 is not None
                and self.rho_ref_T_C is not None
                and self.rho_ref_kg_m3 > 0):
            # Backsolve Z_RA del punto experimental (Spencer-Danner-Yamada)
            T_ref_K = self.rho_ref_T_C + 273.15
            Tr_ref = T_ref_K / Tc_K
            if Tr_ref >= 1.0:
                return None
            mw_kg_mol_ = self.mw / 1000.0
            V_ref = mw_kg_mol_ / self.rho_ref_kg_m3      # m³/mol
            base = V_ref * Pc_Pa / (R_GAS * Tc_K)
            exp_ref = 1.0 + (1.0 - Tr_ref) ** (2.0 / 7.0)
            if base <= 0 or exp_ref <= 0:
                return None
            Z_RA = base ** (1.0 / exp_ref)
        else:
            if self.omega is None:
                return None
            Z_RA = 0.29056 - 0.08775 * self.omega   # Spencer-Danner default
        if Z_RA <= 0:
            return None

        exponent = 1.0 + (1.0 - Tr) ** (2.0 / 7.0)
        V_sat = (R_GAS * Tc_K / Pc_Pa) * (Z_RA ** exponent)   # m³/mol
        mw_kg_mol = self.mw / 1000.0
        return mw_kg_mol / V_sat   # kg/m³

    def viscosity_Pa_s(self, T_C: float) -> Optional[float]:
        """Viscosidad LÍQUIDA a T (°C), en Pa·s (capa 8).

        Lewis-Squires (Poling/Prausnitz/O'Connell 5ª ed., ec. 9-11.3):
        extrapola desde UN punto experimental —exactamente lo que la
        capa declara— sin pedir parámetros extra:

            μ^(-0.2661) = μ_ref^(-0.2661) + (T − T_ref) / 233

        con μ en cP y T en °C (solo entra la diferencia).  Precisión
        típica ±5-15 % lejos del punto; suficiente para Re/f de Darcy
        (dependencia débil en turbulento).  None si la capa está
        despoblada o la extrapolación sale del rango físico de la forma
        (T muy por encima del punto para líquidos muy livianos).
        """
        if (self.mu_ref_mPa_s is None or self.mu_ref_T_C is None
                or self.mu_ref_mPa_s <= 0):
            return None
        base = (self.mu_ref_mPa_s ** (-0.2661)
                + (T_C - self.mu_ref_T_C) / 233.0)
        if base <= 0:
            return None
        return (base ** (1.0 / -0.2661)) * 1e-3

    def thermal_conductivity_W_mK(self, T_C: float) -> Optional[float]:
        """Conductividad térmica LÍQUIDA, W/(m·K), desde el punto
        experimental de la capa 8.  Se devuelve el punto sin pendiente
        inventada: para los líquidos del set k varía <10-15 % en ±50 °C
        (CRC 97ª, tabla de k(T)) y su consumidor (Prandtl informativo
        del diagnóstico HX) no amerita más — la firma conserva T para
        cuando alguien pueble una pendiente."""
        if self.k_liq_W_mK is None or self.k_liq_W_mK <= 0:
            return None
        return self.k_liq_W_mK


# ======================================================
# PARSER DEL .md
# ======================================================

_DB: Optional[Dict[str, ComponentThermo]] = None
_DB_PATH = Path(__file__).parent / "data" / "thermo_db.md"


def _normalize_name(label: str) -> str:
    """'Methanol (CH4O)' → 'methanol'.  'o-Xylene' → 'xylene'."""
    base = label.split("(")[0].strip()
    base = base.lower().replace("-", " ")
    # Anclar al inicio: si no, 'carbon dioxide' pierde 'n ' interno ('carbodioxide').
    # Afecta CO2/CO/H2S/HCl/HBr/HCN/HF/CS2/CCl4/CF4/NF3/DMF.
    base = re.sub(r"^[on]\s+", "", base)   # 'o xylene' / 'n hexane' → 'xylene' / 'hexane'
    base = re.sub(r"\s+", "_", base.strip())
    return base


def _try_float(s: str) -> Optional[float]:
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


def _parse_db() -> Dict[str, ComponentThermo]:
    """Parsea data/thermo_db.md y devuelve dict {name: ComponentThermo}."""
    if not _DB_PATH.is_file():
        return {}
    text = _DB_PATH.read_text(encoding="utf-8")

    # Splittear por '## ' (componentes top-level).  Saltar 'Convenciones'
    # y secciones helpers al final ('## 1. ΔH_vap...', etc).
    sections = re.split(r"^## ", text, flags=re.MULTILINE)
    out: Dict[str, ComponentThermo] = {}

    for sec in sections[1:]:   # skip prefacio
        head = sec.split("\n", 1)[0].strip()
        # filtrar headers que no son componentes
        if head.startswith("Convenciones") or re.match(r"^\d+\.\s", head):
            continue
        if "Limitaciones" in head or "Ejemplo" in head:
            continue
        # nombre canónico
        name = _normalize_name(head)
        if not name:
            continue

        body = sec
        comp = ComponentThermo(name=name, label=head)

        # IDs
        m = re.search(r"CAS:\s*([A-Za-z0-9\-]+)", body)
        if m: comp.cas = m.group(1)
        m = re.search(r"Formula:\s*(\S+)", body)
        if m: comp.formula = m.group(1)
        m = re.search(r"MW:\s*([\d.]+)", body)
        if m: comp.mw = float(m.group(1))
        m = re.search(r"Tb \(1 atm\):\s*([\-\d.]+)", body)
        if m: comp.tb_c = float(m.group(1))
        m = re.search(r"Tc:\s*([\-\d.]+)", body)
        if m: comp.tc_c = float(m.group(1))
        m = re.search(r"Pc:\s*([\d.]+)", body)
        if m: comp.pc_bar = float(m.group(1))
        m = re.search(r"omega:\s*([\-\d.]+)", body)
        if m: comp.omega = float(m.group(1))

        # Antoine
        m_block = re.search(r"### Capa 1.*?(?=###|---|\Z)", body, re.DOTALL)
        if m_block:
            blk = m_block.group()
            mA = re.search(r"^A\s*=\s*([\-\de\.+]+)", blk, re.MULTILINE)
            mB = re.search(r"^B\s*=\s*([\-\de\.+]+)", blk, re.MULTILINE)
            mC = re.search(r"^C\s*=\s*([\-\de\.+]+)", blk, re.MULTILINE)
            mR = re.search(r"Range:\s*([\-\d.]+)\s*to\s*([\-\d.]+)\s*°?C", blk)
            if mA: comp.antoine_A = float(mA.group(1))
            if mB: comp.antoine_B = float(mB.group(1))
            if mC: comp.antoine_C = float(mC.group(1))
            if mR: comp.antoine_range_C = (float(mR.group(1)), float(mR.group(2)))

        # Cp gas (Capa 2a)
        m_block = re.search(r"### Capa 2a.*?(?=###|---|\Z)", body, re.DOTALL)
        if m_block:
            blk = m_block.group()
            coefs = []
            for k in ("C1", "C2", "C3", "C4", "C5"):
                m = re.search(rf"^{k}\s*=\s*([\-\de\.+]+)", blk, re.MULTILINE)
                coefs.append(float(m.group(1)) if m else 0.0)
            comp.cp_gas_coefs = tuple(coefs)
            mR = re.search(r"Range:\s*([\-\d.]+)\s*to\s*([\-\d.]+)\s*K", blk)
            if mR: comp.cp_gas_range_K = (float(mR.group(1)), float(mR.group(2)))

        # Cp liq (Capa 2b)
        m_block = re.search(r"### Capa 2b.*?(?=###|---|\Z)", body, re.DOTALL)
        if m_block:
            blk = m_block.group()
            coefs = []
            for k in ("C1", "C2", "C3", "C4", "C5"):
                m = re.search(rf"^{k}\s*=\s*([\-\de\.+]+)", blk, re.MULTILINE)
                coefs.append(float(m.group(1)) if m else 0.0)
            comp.cp_liq_coefs = tuple(coefs)
            mR = re.search(r"Range:\s*([\-\d.]+)\s*to\s*([\-\d.]+)\s*K", blk)
            if mR: comp.cp_liq_range_K = (float(mR.group(1)), float(mR.group(2)))

        # ΔH_f
        m = re.search(r"dH_f_gas_298K\s*=\s*([\-\d.]+)", body)
        if m: comp.dh_f_gas_kJ_mol = float(m.group(1))
        m = re.search(r"dH_f_liq_298K\s*=\s*([\-\d.]+)", body)
        if m: comp.dh_f_liq_kJ_mol = float(m.group(1))

        # Capa 7 — densidad experimental opcional (segunda db).
        # Formato A (dos líneas):
        #     rho_ref_kg_m3 = 997.0
        #     rho_ref_T_C   = 25
        # Formato B (una línea, más compacto):
        #     rho_ref = 997.0 kg/m3 @ 25 °C
        # Formato C (Z_RA pre-calibrado):
        #     z_ra = 0.2374
        m = re.search(r"rho_ref_kg_m3\s*=\s*([\d.]+)", body)
        if m: comp.rho_ref_kg_m3 = float(m.group(1))
        m = re.search(r"rho_ref_T_C\s*=\s*([\-\d.]+)", body)
        if m: comp.rho_ref_T_C = float(m.group(1))
        # Formato compacto (sobrescribe si presente)
        m = re.search(r"rho_ref\s*=\s*([\d.]+)\s*kg/m[3³]?\s*@\s*([\-\d.]+)", body)
        if m:
            comp.rho_ref_kg_m3 = float(m.group(1))
            comp.rho_ref_T_C   = float(m.group(2))
        m = re.search(r"z_ra\s*=\s*([\d.]+)", body)
        if m: comp.z_ra_override = float(m.group(1))

        # Capa 8 — viscosidad/conductividad líquidas (una línea cada una,
        # mismo formato compacto que rho_ref):
        #     mu_ref = 0.890 mPa·s @ 25 °C
        #     k_liq = 0.607 W/mK @ 25 °C
        m = re.search(r"mu_ref\s*=\s*([\d.]+)\s*mPa.{0,2}s\s*@\s*([\-\d.]+)",
                      body)
        if m:
            comp.mu_ref_mPa_s = float(m.group(1))
            comp.mu_ref_T_C   = float(m.group(2))
        m = re.search(r"k_liq\s*=\s*([\d.]+)\s*W/m.{0,2}K\s*@\s*([\-\d.]+)",
                      body)
        if m:
            comp.k_liq_W_mK = float(m.group(1))
            comp.k_liq_T_C  = float(m.group(2))

        # Merge en lugar de overwrite. Si el nombre ya existe (compuesto
        # repetido con datos por capa: e.g. Perry da Cp_liq + ΔHf, otra
        # entrada da Antoine), conserva los campos previos no vacíos.
        # Sin esto, Perry sobrescribiría Antoine de methanol/water con
        # None y rompería Wang-Henke.
        if name in out:
            prev = out[name]
            for f, default in _DEFAULTS.items():
                old_v = getattr(prev, f)
                new_v = getattr(comp, f)
                if old_v == default and new_v != default:
                    setattr(prev, f, new_v)
            # label/quality: prefer the more specific (non-empty)
            if not prev.label and comp.label:
                prev.label = comp.label
        else:
            out[name] = comp

    return out


# Defaults por campo, para el merge. Cualquier campo que aún esté en
# default es "vacío" y puede ser rellenado por una entrada posterior.
_DEFAULTS: Dict[str, object] = {
    "cas": "", "formula": "", "mw": 0.0, "tb_c": 0.0,
    "tc_c": None, "pc_bar": None, "omega": None,
    "antoine_A": None, "antoine_B": None, "antoine_C": None,
    "antoine_range_C": (0, 0),
    "cp_gas_coefs": None, "cp_gas_range_K": (0, 0),
    "cp_liq_coefs": None, "cp_liq_range_K": (0, 0),
    "dh_f_gas_kJ_mol": None, "dh_f_liq_kJ_mol": None,
    "quality": "",
    "rho_ref_kg_m3": None, "rho_ref_T_C": None, "z_ra_override": None,
}


_PSEUDO_PATH = Path(__file__).parent / "data" / "pseudo_components.json"


def _pseudo_names() -> set:
    """Nombres canónicos de los pseudo-componentes según el catálogo curado
    data/pseudo_components.json — la ÚNICA autoridad sobre qué es pseudo (la
    misma que usa el auditor).  Incluye las cuatro categorías: mezclas
    industriales (industrial), cortes de petróleo (petroleum), sólidos
    alimentarios/biológicos (food) y especies que el VLE no modela
    rigurosamente (material).  Devuelve los nombres ya normalizados
    a la convención del thermo_db."""
    try:
        d = json.loads(_PSEUDO_PATH.read_text(encoding="utf-8"))
    except Exception:
        return set()
    names = set()
    for key in ("industrial_pseudo", "petroleum_pseudo_allowed",
                "food_pseudo_allowed", "material_pseudo_allowed"):
        for n in d.get(key, []):
            cn = _normalize_name(n)
            if cn:
                names.add(cn)
    return names


def _apply_pseudo_provenance(db: Dict[str, "ComponentThermo"]) -> None:
    """PR-E — marca la procedencia REAL de los pseudo-componentes.

    Un compuesto designado pseudo en pseudo_components.json no tiene datos
    experimentales en el sentido VLE/DIPPR riguroso (es un cut de petróleo,
    un sólido alimentario o una especie que el solver VLE no modela): afirmar
    origin='experimental' para él era falso.  Se marca origin/quality='pseudo'.

    SOLO toca compuestos con entrada PROPIA en el db (match por clave directa,
    no por alias): así un alias como vegetable_oil→triolein NO marca a la
    molécula real triolein como pseudo.  No altera ningún VALOR numérico
    (MW/Tb/Antoine/Cp/ΔHf) — solo el metadato de procedencia."""
    for cn in _pseudo_names():
        c = db.get(cn)          # clave directa del dict (sin resolver alias)
        if c is not None:
            c.origin = "pseudo"
            c.quality = "pseudo"


def _ensure_loaded() -> Dict[str, ComponentThermo]:
    global _DB
    if _DB is None:
        _DB = _parse_db()
        shomate_path = Path(__file__).parent / "data" / "caloric_shomate.json"
        if shomate_path.exists():
            for name, record in json.loads(shomate_path.read_text(encoding="utf-8")).items():
                if name in _DB:
                    _DB[name].cp_gas_shomate = [tuple(row) for row in record["segments"]]
        condensed_path = Path(__file__).parent / "data" / "caloric_condensed.json"
        if condensed_path.exists():
            for name, record in json.loads(condensed_path.read_text(encoding="utf-8")).items():
                if name in _DB:
                    _DB[name].cp_condensed_powers = [tuple(row) for row in record["powers"]]
                    _DB[name].cp_condensed_range_K = tuple(record["range_K"])
                    _DB[name].cp_condensed_quality = record.get("data_quality", "")
                    _DB[name].cp_condensed_quality_warning = record.get(
                        "data_quality_warning", "")
        _apply_pseudo_provenance(_DB)
    return _DB


# ======================================================
# API PÚBLICA
# ======================================================

# Alias de nombres pseudo legacy → molécula real equivalente.  Mantienen
# resolubles los flowsheets viejos (y ejemplos de aceite genérico) sin
# migración de schema: 'vegetable_oil' es modelado como triolein y
# 'biodiesel' como oleato de metilo (mismas fórmulas C57H104O6 / C19H36O2).
_ALIASES = {
    "vegetable_oil": "triolein",
    "biodiesel":     "methyl_oleate",
    # Same CAS 124-38-9.  The later spelling only contains liquid Cp and
    # previously hid the gas Cp/Antoine in the complete CO2 entry.
    "carbon_dioxide": "co2",
    "carbon_monoxide": "co",
    "hydrogen_sulfide": "h2s",
    "sulfur_dioxide": "so2",
}


def get(name: str) -> Optional[ComponentThermo]:
    """Devuelve el ComponentThermo por nombre (case-insensitive,
    underscore-tolerant).  None si no existe."""
    db = _ensure_loaded()
    norm = name.lower().replace("-", "_").replace(" ", "_")
    if norm in ("carbon_dioxide", "carbon_monoxide", "hydrogen_sulfide", "sulfur_dioxide"):
        return db.get(_ALIASES[norm]) or db.get(norm)
    if name in db:
        return db[name]
    # fallback: lowercase + underscores
    norm = name.lower().replace("-", "_").replace(" ", "_")
    if norm in db:
        return db[norm]
    alias = _ALIASES.get(norm)
    if alias is not None:
        return db.get(alias)
    # Overlay de estimados (Capa 4b): el sourceado ya falló → consultar
    # el overlay DESPUÉS (sourceado gana siempre).  Aditivo, no muta el .md.
    try:
        import estimated_overlay as _ov
        comp = _ov.get(name)
        if comp is None and norm != name:
            comp = _ov.get(norm)
        if comp is not None:
            return comp
    except Exception:
        pass
    return None


def has(name: str) -> bool:
    return get(name) is not None


def list_names() -> List[str]:
    return sorted(_ensure_loaded().keys())


# ════════════════════════════════════════════════════════
#  Masa molar con respaldo en components.py (ROADMAP §8, visto en D4.3)
# ════════════════════════════════════════════════════════
# Antes cada sitio del solver leía M solo de esta base y, si el componente
# no estaba (caliza, NaCl, almidón, sólidos lácteos…: viven solo en
# components.py), usaba M = 1 g/mol sin avisar.  Ahora hay UNA cadena:
#   1. thermo_db (incluye el overlay de estimados y los pseudo),
#   2. components.py (el catálogo que ya usa el solver para Cp/entalpía),
#   3. si ninguna tiene M: None + registro en _PROPERTY_GAPS.  El llamador
#      decide qué hacer (omitir el componente, saltar un cálculo), y
#      flowsheet_solver.solve() vuelca el registro como aviso [W-PROP] en
#      awareness_warnings.  Nunca un M = 1 silencioso.
# Las fuentes de cada M de components.py están en docs/MASA_MOLAR_SOLIDOS.md.

# (propiedad, componente) → dónde se pidió.  Se vacía al empezar cada solve.
_PROPERTY_GAPS: Dict[Tuple[str, str], str] = {}


def _legacy_component(name: str):
    try:
        import components as _cm
    except ImportError:
        return None
    leg = _cm.get(name)
    if leg is None:
        norm = name.lower().replace("-", "_").replace(" ", "_")
        if norm != name:
            leg = _cm.get(norm)
    return leg


def molar_mass(name: str) -> Tuple[Optional[float], Optional[str]]:
    """(M en g/mol, fuente) del componente puro.

    Fuente: ``"thermo_db"`` o ``"components.py"``.  Devuelve (None, None)
    si ninguna base tiene un M positivo; NO registra el hueco (para eso,
    ``mw_g_mol``)."""
    co = get(name)
    mw = getattr(co, "mw", None) if co is not None else None
    if mw is not None and mw > 0:
        return float(mw), "thermo_db"
    leg = _legacy_component(name)
    if leg is not None and getattr(leg, "mw", 0) and leg.mw > 0:
        return float(leg.mw), "components.py"
    return None, None


def mw_g_mol(name: str, context: str = "") -> Optional[float]:
    """M (g/mol) por la cadena thermo_db → components.py.  Si no hay dato,
    registra el hueco (``report_property_gap``) y devuelve None: el
    llamador NO debe sustituirlo por 1.0."""
    mw, _src = molar_mass(name)
    if mw is None:
        report_property_gap("M", name, context)
    return mw


# ════════════════════════════════════════════════════════
#  M media de una mezcla y ρ de gas ideal (docs/MASA_MOLAR_SOLIDOS.md §7)
# ════════════════════════════════════════════════════════
# Las composiciones del simulador son fracciones MÁSICAS wᵢ.  La masa molar
# media es la masa total sobre los moles totales:
#     M = Σwᵢ / Σ(wᵢ/Mᵢ)        (= Σyᵢ·Mᵢ con fracciones molares yᵢ)
# Antes, la ρ de gas y el ΔP de tuberías y el dimensionamiento usaban
# Σwᵢ·Mᵢ, que sobreestima M en cuanto las Mᵢ difieren (H₂/CH₄ 50/50 en masa:
# 9,02 g/mol en vez de 3,55).  Esta es la ÚNICA función que la calcula.
#
# Fase gas: una especie que no se vaporiza a las condiciones de proceso
# (polvo, sales, sólidos de alimentos) no ejerce presión parcial, así que
# no aporta moles al gas ideal.  Criterio: temperatura normal de ebullición
# (thermo_db si la tiene; si no, components.py) de al menos
# NONVOLATILE_TB_C.  components.py marca con 99999 °C a lo que no hierve
# (sílice, caliza, sólidos lácteos…); NaCl (1465 °C) y NaOH (1388 °C)
# también quedan fuera.  Además, toda especie sin Tc en thermo_db que tenga
# ρ de condensado en data/condensed_density.json (azúcares: components.py
# les pone como «Tb» 146–186 °C, que es su fusión; se descomponen sin
# hervir).  Una especie sin Tb en ninguna base se trata como volátil (no
# cambia nada respecto de antes).
NONVOLATILE_TB_C = 1000.0


def normal_boiling_point_C(name: str) -> Optional[float]:
    """Tb a 1 atm (°C): thermo_db si la tiene (> 0 o con Tc), si no
    components.py.  None si ninguna base la tiene."""
    co = get(name)
    if co is not None and (co.tb_c or co.tc_c is not None):
        return float(co.tb_c)
    leg = _legacy_component(name)
    tb = getattr(leg, "tb_c", None) if leg is not None else None
    return float(tb) if tb is not None else None


def is_nonvolatile(name: str) -> bool:
    """True si la especie no cuenta en la fase gas ideal: Tb ≥ 1000 °C, o
    sin Tc en thermo_db y con entrada en data/condensed_density.json."""
    tb = normal_boiling_point_C(name)
    if tb is not None and tb >= NONVOLATILE_TB_C:
        return True
    co = get(name)
    if co is not None and co.tc_c is not None:
        return False
    tbl = _condensed_density_table()
    leg = _legacy_component(name)
    keys = {name, getattr(co, "name", None), getattr(leg, "name", None),
            name.lower().replace("-", "_").replace(" ", "_")}
    return any(k and k in tbl for k in keys)


def mixture_molar_mass(composition: Dict[str, float], context: str = "",
                       *, gas_phase: bool = False,
                       strict: bool = False) -> Optional[float]:
    """M media (g/mol) de una composición en fracciones MÁSICAS:
    M = Σwᵢ / Σ(wᵢ/Mᵢ), con Mᵢ por la cadena thermo_db → components.py.

    gas_phase: excluye las especies no volátiles (``is_nonvolatile``) y da
        la M del gas solo (renormalizado).
    strict: si a alguna especie le falta M devuelve None (sin M no hay
        promedio).  Si no, la especie se omite y queda registrada como
        hueco [W-PROP] (``mw_g_mol``).
    None también si no queda ninguna especie con M."""
    moles = 0.0
    mass = 0.0
    for c, w in (composition or {}).items():
        if not w or w <= 0:
            continue
        if gas_phase and is_nonvolatile(c):
            continue
        mw = mw_g_mol(c, context)
        if mw is None:
            if strict:
                return None
            continue
        moles += w / mw
        mass += w
    if moles <= 0 or mass <= 0:
        return None
    return mass / moles


def ideal_gas_density(composition: Dict[str, float], T_K: float,
                      P_Pa: float, context: str = "") -> Optional[float]:
    """ρ (kg/m³) de una corriente gaseosa, con polvo si lo lleva.

    El gas (especies volátiles) es gas ideal: ρ_g = P·M_g/(R·T), con M_g de
    ``mixture_molar_mass(gas_phase=True)``.  Las especies no volátiles
    viajan con el gas como masa sin presión parcial (modelo homogéneo):
        1/ρ = w_g/ρ_g + Σ w_s/ρ_s
    con ρ_s de ``condensed_density``.  Si un sólido no tiene ρ_s se
    desprecia su volumen (con ρ_s ≥ 1000 kg/m³ y ρ_g ~ 1 kg/m³, el error
    relativo es menor que w_s·ρ_g/ρ_s, del orden de 1e-5).  Así ṁ/ρ es el
    caudal real: el del gas más el del polvo.
    None si no hay gas con M o si T o P no son positivas."""
    if not (T_K and T_K > 0 and P_Pa and P_Pa > 0):
        return None
    m_g = mixture_molar_mass(composition, context, gas_phase=True)
    if m_g is None:
        return None
    w_gas = 0.0
    v_solid = 0.0
    for c, w in (composition or {}).items():
        if not w or w <= 0:
            continue
        if is_nonvolatile(c):
            rho_s, _src = condensed_density(c, T_K - 273.15)
            if rho_s:
                v_solid += w / rho_s
        else:
            w_gas += w
    total = sum(w for w in (composition or {}).values() if w and w > 0)
    if w_gas <= 0 or total <= 0:
        return None
    rho_g = P_Pa * m_g * 1e-3 / (8.314 * T_K)
    return total / (w_gas / rho_g + v_solid)


_CONDENSED_DENSITY_PATH = Path(__file__).parent / "data" / "condensed_density.json"
_CONDENSED_DENSITY: Optional[Dict[str, dict]] = None


def _condensed_density_table() -> Dict[str, dict]:
    global _CONDENSED_DENSITY
    if _CONDENSED_DENSITY is None:
        try:
            raw = json.loads(_CONDENSED_DENSITY_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        _CONDENSED_DENSITY = {k: v for k, v in raw.items()
                              if not k.startswith("_") and isinstance(v, dict)}
    return _CONDENSED_DENSITY


def condensed_density(name: str, T_C: float) -> Tuple[Optional[float], Optional[str]]:
    """(ρ en kg/m³, fuente) del componente condensado puro a T (°C).

    1. thermo_db: líquido saturado por Spencer-Danner-Rackett
       (``ComponentThermo.density_kg_m3``);
    2. data/condensed_density.json: sólidos y componentes de alimentos sin
       Tc/Pc (caliza, NaCl, azúcares, sólidos lácteos), ρ = a + b·T con su
       fuente en el archivo;
    3. (None, None): sin dato.  NO registra el hueco; el llamador decide.
    Antes la hidráulica omitía (2) o les suponía 800 kg/m³ en silencio."""
    co = get(name)
    if co is not None:
        try:
            rho = co.density_kg_m3(T_C)
        except Exception:
            rho = None
        if rho is not None and math.isfinite(rho) and rho > 0:
            return float(rho), "thermo_db"
    tbl = _condensed_density_table()
    entry = tbl.get(name)
    if entry is None:
        canon = co.name if co is not None else None
        leg = _legacy_component(name)
        for key in (canon, getattr(leg, "name", None),
                    name.lower().replace("-", "_").replace(" ", "_")):
            if key and key in tbl:
                entry = tbl[key]
                break
    if entry is not None:
        rho = float(entry.get("a", 0.0)) + float(entry.get("b", 0.0)) * T_C
        if math.isfinite(rho) and rho > 0:
            return rho, "condensed_density.json"
    return None, None


def report_property_gap(prop: str, name: str, context: str = "") -> None:
    """Anota que a `name` le falta la propiedad `prop` (p.ej. "M", "ρ")."""
    _PROPERTY_GAPS.setdefault((prop, str(name)), context)


def reset_property_gaps() -> None:
    _PROPERTY_GAPS.clear()


def property_gaps() -> List[Tuple[str, str, str]]:
    """[(propiedad, componente, contexto)] ordenado, sin vaciar."""
    return sorted((p, n, c) for (p, n), c in _PROPERTY_GAPS.items())


def cp_kJ_kg_K(name: str, T_C: float, phase: str = "liquid") -> Optional[float]:
    """Cp del componente puro a T (°C) en kJ/(kg·K)."""
    c = get(name)
    if c is None:
        return None
    return c.cp_kJ_kg_K(T_C, phase)


def cp_mix_kJ_kg_K(comp_dict: Dict[str, float], T_C: float,
                    phase: str = "liquid") -> float:
    """Cp de la mezcla ponderado por fracción másica a T (°C).

    Filtra valores absurdos del polinomio DIPPR cuando se extrapola
    fuera del rango calibrado.  Cp físicamente posible:
       gases:  0.5 - 15 kJ/kg·K (H2 ~14, He ~5, CH4 ~2.5, aire ~1)
       líquidos / sólidos: 0.5 - 7 kJ/kg·K (agua 4.18 es el más alto
                                              razonable)
    Si el DIPPR liquid de un componente da > 50 o < 0 a T,P del stream,
    es señal de que el componente está super-crítico (e.g. H2, CO,
    CH4 a 40°C nunca son líquidos).  En ese caso se sustituye por su
    valor en fase gaseosa, que SÍ está dentro del rango DIPPR válido.
    """
    if not comp_dict:
        return 0.0
    cp = 0.0
    for name, w in comp_dict.items():
        if w <= 0:
            continue
        c = get(name)
        if c is None:
            continue
        cp_pure = c.cp_kJ_kg_K(T_C, phase)
        # Sanitize: si el polinomio extrapola a valor absurdo, intentar
        # con phase='gas' (probablemente el componente es super-crítico
        # a las condiciones del stream y no existe como líquido).
        if cp_pure is None or cp_pure < 0.1 or cp_pure > 50.0:
            cp_gas = c.cp_kJ_kg_K(T_C, "gas")
            if cp_gas is not None and 0.1 < cp_gas < 50.0:
                cp_pure = cp_gas
            else:
                continue   # skip silently — falta DB para este comp
        cp += w * cp_pure
    return cp


def vapor_pressure_kPa(name: str, T_C: float) -> Optional[float]:
    c = get(name)
    if c is None:
        return None
    return c.vapor_pressure_kPa(T_C)


def vapor_pressure_bar(name: str, T_C: float) -> Optional[float]:
    p = vapor_pressure_kPa(name, T_C)
    return None if p is None else p / 100.0


def delta_h_vap_kJ_kg(name: str, T_C: float) -> Optional[float]:
    """ΔH_vap del componente a T (°C) en kJ/kg, via Clausius-Clapeyron
    desde Antoine."""
    c = get(name)
    if c is None:
        return None
    return c.delta_h_vap_kJ_kg(T_C)


def delta_h_vap_mix_kJ_kg(comp_dict: Dict[str, float], T_C: float) -> float:
    """ΔH_vap de mezcla, ponderado por fracción másica."""
    if not comp_dict:
        return 0.0
    dh = 0.0
    for name, w in comp_dict.items():
        if w <= 0: continue
        v = delta_h_vap_kJ_kg(name, T_C)
        if v is not None:
            dh += w * v
    return dh


def density_kg_m3(name: str, T_C: float) -> Optional[float]:
    """Densidad líquida del componente puro a T (°C), kg/m³.
    Spencer-Danner-Rackett. None si faltan Tc/Pc/ω."""
    c = get(name)
    if c is None:
        return None
    return c.density_kg_m3(T_C)


def density_mix_kg_m3(comp_dict: Dict[str, float], T_C: float,
                       phase: str = "liquid") -> Optional[float]:
    """Densidad de la mezcla líquida a T (°C), kg/m³.

    Usa la regla de volúmenes aditivos (Amagat — más rigurosa que
    promedio ponderado de densidades cuando las densidades difieren):

        1 / ρ_mix = Σᵢ wᵢ / ρᵢ

    donde wᵢ es la fracción MÁSICA del componente i.  El razonamiento:
    1 kg de mezcla ocupa Σᵢ wᵢ/ρᵢ m³, así ρ_mix = 1 / (Σᵢ wᵢ/ρᵢ).

    Para gases la cosa cambia (ley de gas ideal o EOS), así que si
    phase != 'liquid' devuelve None.  Densidad de gas se calcula en
    otra función si hace falta.

    Si algún componente no tiene Rackett (le faltan Tc/Pc/ω), se lo
    omite de la suma (sus wᵢ se redistribuyen implícitamente).
    """
    if phase != "liquid":
        return None
    if not comp_dict:
        return None
    inv_rho_sum = 0.0
    w_used = 0.0
    for name, w in comp_dict.items():
        if w <= 0:
            continue
        rho = density_kg_m3(name, T_C)
        if rho is None or rho <= 0:
            continue
        inv_rho_sum += w / rho
        w_used += w
    if w_used <= 0 or inv_rho_sum <= 0:
        return None
    # Si solo algunos componentes tenían data, normalizo a esos
    return w_used / inv_rho_sum


def viscosity_Pa_s(name: str, T_C: float) -> Optional[float]:
    """μ líquida del componente puro a T (°C), Pa·s.  Lewis-Squires
    desde el punto experimental de la capa 8.  None si está despoblada."""
    c = get(name)
    if c is None:
        return None
    return c.viscosity_Pa_s(T_C)


def viscosity_mix_Pa_s(comp_dict: Dict[str, float], T_C: float,
                        phase: str = "liquid") -> Optional[float]:
    """μ de la mezcla líquida a T (°C), Pa·s.

    Regla de mezcla de Arrhenius (Grunberg-Nissan con G_ij = 0):

        ln μ_mix = Σᵢ wᵢ · ln μᵢ

    con wᵢ fracción MÁSICA (consistente con density_mix/cp_mix, que
    también mezclan en base másica).  Componentes sin capa 8 se omiten
    y sus wᵢ se renormalizan; si NINGUNO tiene dato devuelve None —
    el caller decide su fallback (pressure_drop conserva su heurística
    documentada).  Para gas no aplica (None): el default de gas vive
    en pressure_drop.
    """
    if phase != "liquid" or not comp_dict:
        return None
    import math as _m
    ln_sum = 0.0
    w_used = 0.0
    for name, w in comp_dict.items():
        if w <= 0:
            continue
        mu = viscosity_Pa_s(name, T_C)
        if mu is None or mu <= 0:
            continue
        ln_sum += w * _m.log(mu)
        w_used += w
    if w_used <= 0:
        return None
    return _m.exp(ln_sum / w_used)


def k_liq_mix_W_mK(comp_dict: Dict[str, float], T_C: float
                    ) -> Optional[float]:
    """k de la mezcla líquida, W/(m·K): promedio ponderado másico de los
    puntos de la capa 8 (regla lineal simple — el consumidor es el Pr
    informativo del HX, no un rating).  None si ningún componente tiene
    dato."""
    if not comp_dict:
        return None
    k_sum = 0.0
    w_used = 0.0
    for name, w in comp_dict.items():
        if w <= 0:
            continue
        k = None
        c = get(name)
        if c is not None:
            k = c.thermal_conductivity_W_mK(T_C)
        if k is None:
            continue
        k_sum += w * k
        w_used += w
    if w_used <= 0:
        return None
    return k_sum / w_used


def prandtl_liq(comp_dict: Dict[str, float], T_C: float,
                cp_kJ_kg_K: Optional[float] = None) -> Optional[float]:
    """Número de Prandtl de la mezcla líquida: Pr = cp·μ/k.

    cp opcional (kJ/kg·K) — si no viene, se calcula de cp_mix_kJ_kg_K.
    Devuelve None si falta cualquiera de las tres propiedades (capa 8
    despoblada para esos componentes): el caller NO debe inventar un Pr.
    """
    mu = viscosity_mix_Pa_s(comp_dict, T_C)
    k = k_liq_mix_W_mK(comp_dict, T_C)
    cp = (cp_kJ_kg_K if cp_kJ_kg_K is not None
          else cp_mix_kJ_kg_K(comp_dict, T_C, phase="liquid"))
    if mu is None or k is None or not cp or k <= 0:
        return None
    return (cp * 1000.0) * mu / k


def bubble_T_C(comp_dict: Dict[str, float], P_kPa: float = P_ATM_KPA,
                T_init_C: float = 50.0, max_iter: int = 50,
                tol: float = 0.01) -> Optional[float]:
    """Punto de burbuja de la mezcla a P (kPa) — bisección.

    Definición: T donde Σᵢ xᵢ · P_sat,ᵢ(T) = P (Raoult ideal).
    Las xᵢ acá son fracciones MÁSICAS (aproximación; estrictamente
    debería ser molar — para comparación rápida, la diferencia es
    chica para mezclas similares).

    Devuelve T en °C o None si no encuentra (componentes sin Antoine).
    """
    if not comp_dict:
        return None
    # convertir a molar (aproximadamente)
    total_mol = 0.0
    mol_frac = {}
    for name, w in comp_dict.items():
        c = get(name)
        if c is None or c.mw <= 0 or c.antoine_A is None:
            continue
        m = w / c.mw
        mol_frac[name] = m
        total_mol += m
    if total_mol <= 0:
        return None
    for n in mol_frac:
        mol_frac[n] /= total_mol

    def _residual(T_C: float) -> float:
        s = 0.0
        for n, x in mol_frac.items():
            p = vapor_pressure_kPa(n, T_C)
            if p is None: continue
            s += x * p
        return s - P_kPa

    # bisección
    lo, hi = -50.0, 500.0
    f_lo = _residual(lo)
    f_hi = _residual(hi)
    if f_lo * f_hi > 0:
        return None  # no hay raíz en el rango
    for _ in range(max_iter):
        mid = (lo + hi) / 2.0
        f_mid = _residual(mid)
        if abs(f_mid) < tol * P_kPa:
            return mid
        if f_lo * f_mid < 0:
            hi = mid
            f_hi = f_mid
        else:
            lo = mid
            f_lo = f_mid
    return (lo + hi) / 2.0

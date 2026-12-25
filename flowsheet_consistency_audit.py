"""Auditor unificado de consistencia (Frente A).

Una sola pasada al final de solve() que reporta cuatro clases de
inconsistencia en un resultado estructurado:

  (1) phase            — phase declarada incompatible con (T, P, composición)
  (2) component_balance — balance por componente roto en bloques no-reactor
  (3) pseudo            — pseudo-componentes en uso (sin Antoine/DIPPR reales)
  (4) redundant_lock    — composiciones lockeadas que el solver pudo calcular
  (1b) phase_saturation — fase declarada contra p_burbuja/p_rocío (D3.2)

Diseño: un módulo, una pasada, un AuditReport.  Sustituye al viejo
_check_component_balance del solver (Detector 2 lo integra).
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from typing import Dict, List

# Fases válidas para clasificar una phase declarada (gas == vapor).
VALID_PHASES = {"liquid", "vapor", "gas", "two_phase"}

# Componentes "agua" para la excepción de cambio de fase en el balance.
_WATER_NAMES = {"water", "h2o", "agua"}

# Fallback hardcoded si no existe data/pseudo_components.json.
INDUSTRIAL_PSEUDO_FALLBACK = {'syngas'}
# Cortes de petróleo (TBP): pseudo-componentes LEGÍTIMOS, no reemplazables por
# una molécula.  INFO, no warning.
PETROLEUM_PSEUDO_FALLBACK = {
    'crude_oil', 'naphtha', 'kerosene', 'diesel', 'gasoline_97',
    'atmospheric_residue',
}
FOOD_PSEUDO_FALLBACK = {'sucrose', 'glucose', 'vegetable_oil'}
# Especies inorgánicas / materiales sin modelo VLE razonable (sales, óxidos,
# minerales, polímeros, mezclas).  Son reales pero el solver VLE no las modela
# rigurosamente → auditor genera INFO (no error), no hay nada que "arreglar".
MATERIAL_PSEUDO_FALLBACK = set()

_PSEUDO_CACHE = None


def _load_pseudo_sets():
    """Carga (lazy) los sets de pseudo-componentes desde el JSON curado.
    Fallback a los sets hardcoded si el archivo no existe o es inválido.
    Devuelve (industrial, petroleum, food, material)."""
    global _PSEUDO_CACHE
    if _PSEUDO_CACHE is not None:
        return _PSEUDO_CACHE
    industrial = set(INDUSTRIAL_PSEUDO_FALLBACK)
    petroleum = set(PETROLEUM_PSEUDO_FALLBACK)
    food = set(FOOD_PSEUDO_FALLBACK)
    material = set(MATERIAL_PSEUDO_FALLBACK)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "data", "pseudo_components.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            d = json.load(fh)
        if isinstance(d.get("industrial_pseudo"), list):
            industrial = set(d["industrial_pseudo"])
        if isinstance(d.get("petroleum_pseudo_allowed"), list):
            petroleum = set(d["petroleum_pseudo_allowed"])
        if isinstance(d.get("food_pseudo_allowed"), list):
            food = set(d["food_pseudo_allowed"])
        if isinstance(d.get("material_pseudo_allowed"), list):
            material = set(d["material_pseudo_allowed"])
    except (OSError, ValueError):
        pass
    _PSEUDO_CACHE = (industrial, petroleum, food, material)
    return _PSEUDO_CACHE


# ======================================================================
# DATACLASSES
# ======================================================================

@dataclass
class AuditFinding:
    category: str       # 'phase' | 'phase_saturation' | 'component_balance' | 'pseudo' | …
    severity: str       # 'info' | 'warning' | 'error'
    target_kind: str    # 'stream' | 'block'
    target_name: str
    message: str
    data: Dict = field(default_factory=dict)


@dataclass
class AuditReport:
    findings: List[AuditFinding] = field(default_factory=list)
    n_errors: int = 0
    n_warnings: int = 0
    n_infos: int = 0

    def by_category(self, cat: str) -> List[AuditFinding]:
        return [f for f in self.findings if f.category == cat]

    def by_severity(self, sev: str) -> List[AuditFinding]:
        return [f for f in self.findings if f.severity == sev]

    def summary_text(self) -> str:
        """Texto formateado para la UI / consola."""
        if not self.findings:
            return "Auditoría de consistencia: sin hallazgos."
        lines = [f"Auditoría de consistencia ({self.n_errors} errores, "
                 f"{self.n_warnings} warnings, {self.n_infos} infos):"]
        for cat in ('phase', 'phase_saturation', 'component_balance', 'component_balance_strict',
                    'pressure_source', 'pseudo', 'redundant_lock', 'model_scope'):
            cat_f = self.by_category(cat)
            if not cat_f:
                continue
            ne = sum(1 for f in cat_f if f.severity == 'error')
            nw = sum(1 for f in cat_f if f.severity == 'warning')
            ni = sum(1 for f in cat_f if f.severity == 'info')
            lines.append(f"  · {cat}: {len(cat_f)} hallazgo(s) "
                         f"({ne}E/{nw}W/{ni}I)")
            for f in cat_f[:5]:
                lines.append(f"      [{f.severity}] {f.message[:120]}")
        return "\n".join(lines)


# ======================================================================
# HELPERS DE THERMO
# ======================================================================

def _thermo(name):
    try:
        import thermo_db as _td
        return _td.get(name)
    except Exception:
        return None


def _has_antoine(comp) -> bool:
    return (comp is not None and comp.antoine_A is not None
            and comp.antoine_B is not None and comp.antoine_C is not None)


def _t_out_of_antoine_range(main_component, T_C) -> bool:
    """True si T_C cae fuera del rango Antoine del componente principal
    (la inferencia de fase entonces extrapola y no es confiable)."""
    comp = _thermo(main_component)
    if not _has_antoine(comp):
        return True
    lo, hi = getattr(comp, "antoine_range_C", (0, 0)) or (0, 0)
    if hi <= lo:
        return False   # rango no informado → no podemos afirmar fuera de rango
    return T_C < lo - 1e-6 or T_C > hi + 1e-6


def _stream_components(s):
    """Componentes presentes en el stream (composición o main_component)."""
    comp = s.composition or {}
    if comp:
        return [c for c, w in comp.items() if w and w > 0]
    if s.main_component:
        return [s.main_component]
    return []


# ======================================================================
# DETECTOR 1 — PHASE vs (T, P, composición)
# ======================================================================

def _tc_c(name):
    """Tc (°C) del componente, o None si no está en thermo_db."""
    comp = _thermo(name)
    tc = getattr(comp, "tc_c", None) if comp is not None else None
    return tc if (tc is not None and tc > -273.0) else None


def _is_melt(comp, T_C):
    """Fundido (melt): líquido a T MUY por encima del Tb de sus componentes,
    o componentes-proxy sin Tb (clinker, vidrio, escoria) a T alta — fuera
    del modelo VLE."""
    import thermo_db as _td
    tbs = []
    for c in comp:
        co = _td.get(c)
        tb = getattr(co, "tb_c", 0.0) if co is not None else 0.0
        if tb and tb > 0:
            tbs.append(tb)
    if not tbs:
        return T_C > 600.0          # sin Tb conocido + T alta → proxy fundido
    return T_C > max(tbs) + 300.0   # líquido muy por encima de todos los Tb


def _audit_phase(fs, findings):
    try:
        from flowsheet_solver import _infer_phase_from_TP
    except Exception:
        return
    for s in fs.streams.values():
        f = check_stream_phase(s)
        if f is not None:
            findings.append(f)


def check_stream_phase(s):
    """Chequeo de fase de UNA corriente.  Devuelve un AuditFinding (mismo que
    _audit_phase) o None si es consistente / no auditable.  Reutilizable por
    la UI (tooltip/burbuja) para marcar la fase con el hallazgo del verificador
    sin re-correr toda la auditoría."""
    if s.mass_flow <= 0:
        return None
    allocation = getattr(s, "component_vapor_fractions", {})
    if allocation or not isinstance(allocation, dict):
        # An explicit heterogeneous allocation is a process specification,
        # not the result of an equilibrium flash. Validate its own complete
        # mass/phase definition before applying any equilibrium inference.
        from stream_enthalpy import resolved_vapor_fraction
        try:
            quality = resolved_vapor_fraction(s)
            stored_quality = float(s.vapor_fraction)
        except (TypeError, ValueError):
            quality, stored_quality = None, None
        data = {"reason": "specified_component_phase_allocation",
                "derived_vapor_fraction": quality,
                "stored_vapor_fraction": stored_quality,
                "declared_phase": s.phase}
        problem = None
        if quality is None:
            problem = "asignacion incompleta o invalida de fases por componente"
        else:
            expected = ("liquid" if quality <= 1e-12 else
                        "vapor" if quality >= 1-1e-12 else "two_phase")
            declared = (s.phase or "").lower()
            declared = "vapor" if declared == "gas" else declared
            data["expected_phase"] = expected
            if declared != expected:
                problem = f"fase declarada '{s.phase}' incompatible con calidad masica {quality:.8g}"
            elif (stored_quality is None or not math.isfinite(stored_quality)
                  or abs(stored_quality - quality) > 1e-9):
                problem = "vapor_fraction no coincide con la asignacion masica por componente"
        if problem:
            return AuditFinding(category="phase", severity="error",
                                target_kind="stream", target_name=s.name,
                                message=f"{s.name}: {problem}.", data=data)
        return AuditFinding(
            category="model_scope", severity="info", target_kind="stream",
            target_name=s.name,
            message=(f"{s.name}: asignacion de fases por componente especificada "
                     f"(calidad masica={quality:.8g}); no es una prediccion de equilibrio."),
            data=data)
    try:
        from flowsheet_solver import _infer_phase_from_TP
    except Exception:
        return None
    if s.mass_flow <= 0:
        return None
    comp = s.composition or {}
    if not comp:
        return None                        # sin composición → nada que comparar
    if not (s.phase or ""):
        return None                        # phase no declarada → el solver puede setearla
    # Solo auditamos phases DECLARADAS (locked) por el builder/user — el
    # objetivo es cazar hardcodes inconsistentes.  Las phases que el
    # solver calculó (column/flash/reactor) son consistentes con SU termo
    # por construcción; re-chequearlas con otro método da falsos positivos.
    if not getattr(s, "phase_locked", False):
        return None
    decl0 = (s.phase or "").lower()
    # FASE 4.10b: phase='solid' → sin presión de vapor, Antoine/VLE no
    # aplica.  No se verifica contra la termo de fluidos.
    if decl0 == "solid":
        return None
    T_C = s.temperature
    P = float(getattr(s, "pressure_bar", 0.0) or 0.0)
    if T_C <= -273.0 or P <= 0:
        return None
    # FASE 4.10c: fundido/melt — líquido a T >> Tb de todos los componentes
    # (clinker ~1450°C, vidrio ~1500°C): proxy fuera del modelo VLE.  Aviso
    # específico, no el genérico de inconsistencia de fase.
    if decl0 == "liquid" and _is_melt(comp, T_C):
        return AuditFinding(
            category='phase', severity='info', target_kind='stream',
            target_name=s.name,
            message=(f"{s.name}: phase='liquid' a T={T_C:.0f}°C — FUNDIDO "
                     f"(componente proxy fuera del modelo VLE: mineral/óxido/"
                     f"vidrio fundido). La verificación Antoine no aplica."),
            data={'T_C': T_C, 'reason': 'melt'})
    # FASE 4.10a: T > Tc del componente principal → gas/supercrítico
    # confirmado.  Declarar gas/vapor es correcto (no emitir "no confiable").
    # El "principal" es main_component o, si está vacío, el dominante de la
    # composición (mayor fracción).
    dom = s.main_component or (max(comp, key=comp.get) if comp else "")
    tc = _tc_c(dom)
    if (tc is not None and T_C > tc + 1e-6
            and decl0 in ("gas", "vapor")):
        return None
    T_K = T_C + 273.15
    inferred, vfrac = _infer_phase_from_TP(comp, T_K, P)
    if not inferred:
        return None                        # termo no pudo resolver → sin hallazgo
    decl = (s.phase or "").lower()
    decl_cmp = "vapor" if decl == "gas" else decl
    if decl_cmp == inferred:
        return None                        # consistente
    # Saturación: una corriente EN su frontera (V_frac≈0 = líquido
    # saturado en el punto de burbuja; V_frac≈1 = vapor saturado en
    # el punto de rocío) declarada liquid/vapor es consistente — la
    # termo la marca 'two_phase' por estar exactamente en el borde.
    if inferred == "two_phase":
        if vfrac <= 0.02 and decl_cmp == "liquid":
            return None
        if vfrac >= 0.98 and decl_cmp == "vapor":
            return None
        # Componente ~puro en su punto de ebullición (vapor o líquido
        # saturado): la termo lo marca 'two_phase' por estar en el borde,
        # pero declarar liquid o vapor es físicamente válido (vapor de un
        # evaporador, vapor saturado de una caldera, etc.).
        if comp and max(comp.values()) > 0.95 and decl_cmp in ("liquid", "vapor"):
            return None
    # Excepción: T fuera del rango Antoine → la inferencia extrapola.
    if _t_out_of_antoine_range(s.main_component, T_C):
        return AuditFinding(
            category='phase', severity='info', target_kind='stream',
            target_name=s.name,
            message=(f"{s.name}: phase='{s.phase}' a T={T_C:.1f}°C, "
                     f"P={P:.2f}bar; verificación de fase no confiable "
                     f"(T fuera del rango Antoine del componente "
                     f"principal '{s.main_component}')."),
            data={'T_C': T_C, 'P_bar': P, 'expected': inferred,
                  'declared': s.phase, 'V_frac': vfrac,
                  'reason': 'antoine_range'})
    sev = 'warning' if decl in VALID_PHASES else 'error'
    return AuditFinding(
        category='phase', severity=sev, target_kind='stream',
        target_name=s.name,
        message=(f"{s.name}: declarado phase='{s.phase}' a T={T_C:.1f}°C, "
                 f"P={P:.2f}bar, pero la composición está en "
                 f"phase='{inferred}' (V_frac={vfrac:.3f}). Posibles "
                 f"causas: (a) phase hardcoded en ejemplo, (b) T/P "
                 f"incorrectas, (c) cambio de fase no modelado."),
        data={'T_C': T_C, 'P_bar': P, 'expected': inferred,
              'declared': s.phase, 'V_frac': vfrac})


# ======================================================================
# DETECTOR 1b — FASE IMPOSIBLE POR PRESIÓN DE SATURACIÓN (D3.2)
# ======================================================================
#
# Compara la fase declarada de cada corriente con la presión de saturación
# de su composición a la T de la corriente:
#   · 'liquid' con P < p_burbuja(T)  → a esa presión debería haber vapor.
#   · 'vapor'/'gas' con P > p_rocío(T) → debería condensar.
#
# Modelo (el mismo que usa el solver en _infer_phase_from_TP y en
# nrtl._Psat_bar):
#   · Psat_i(T): Antoine de thermo_db dentro de su rango declarado; fuera de
#     ese rango, Peng-Robinson (eos.psat_bar, igual que el camino de
#     componente puro del solver).  Antoine fuera de rango sin datos EOS, o
#     un componente sin ninguna de las dos → no se evalúa la corriente
#     (no se inventa una presión de vapor).
#   · Componentes por encima de su Tc (H₂, N₂, CH₄, CO…): no tienen Psat;
#     se tratan como no condensables y se omiten de las sumas.  Omitirlos
#     solo puede bajar p_burbuja y subir p_rocío, así que el chequeo queda
#     del lado conservador (no avisa de más).
#   · Vapor: cota superior del punto de rocío sin coeficientes de
#     actividad.  En un líquido estable la actividad x_i·γ_i ≤ 1, así que
#     y_i·P > Psat_i obliga a condensar i, sea cual sea γ.  Se usa
#     p_rocío ≤ min_i Psat_i / y_i.
#   · Líquido: p_burbuja = Σ x_i·γ_i·Psat_i con γ de NRTL (Raoult
#     modificado, como nrtl.bubble_point).  Un solo condensable, o uno con
#     x ≥ 0,99 (el umbral de «componente puro» del solver), usa x·Psat sin
#     γ.  Una mezcla con algún par sin parámetros NRTL no se evalúa (Raoult
#     ideal puede errar por órdenes de magnitud, p. ej. HCl–agua), y si NRTL
#     predice dos líquidos tampoco (la burbuja homogénea no aplica).
#   · Margen: se avisa solo si la discrepancia supera el 5 % en presión
#     (SATURATION_PRESSURE_MARGIN), para no saltar por redondeo ni en
#     corrientes saturadas.  Es un supuesto de este detector, no un dato.
#   · Vapor que un flash del solver dejó en equilibrio (D3.6): la cota
#     ideal supone vapor ideal y sin Poynting.  A 80–200 bar con un gas rico
#     en H₂, Peng-Robinson da en equilibrio y_i·P/Psat_i > 1 (factor de
#     realce), y el detector contradecía al flash del solver (industrial,
#     V-201 a 79 bar: y·P/Psat del metanol 1,6 con V/F = 1,000 según PR).
#     Para la salida vapor de un flash activo, y para las corrientes aguas
#     abajo que conservan su composición (divisor, compresor, válvula,
#     intercambiador), la referencia deja de ser 1 y pasa a ser el cociente
#     del propio flash: se avisa solo si
#         y_i·P/Psat_i(T) > (1 + margen)·max(1, y_i·P_f/Psat_i(T_f)),
#     con T_f y P_f las del flash.  En la salida misma (T = T_f, P = P_f)
#     nunca avisa; aguas abajo avisa si la corriente quedó más cerca de
#     condensar que en el flash (más fría o más comprimida).  No hay umbral
#     nuevo: es el mismo margen.  Una salida con la composición fijada por
#     el usuario no conserva la del flash y se evalúa como cualquier otra.
#     Ver docs/DISENO_D3_6.md (opción D-b).
#
# Severidad: 'warning' (D3.2, aprobado por Karma el 2026-12-25).  En el
# PR #187 era 'info' mientras los ejemplos tenían fases imposibles; se
# subió después de corregir los ejemplos uno por uno.  Los que siguen
# disparando están listados, con su motivo, en docs/D3_EJEMPLOS_WARNING.md
# (sección «D3.2 — Corrección de los ejemplos»).

SATURATION_PRESSURE_MARGIN = 0.05
SATURATION_SEVERITY = "warning"
_PURE_MOLE_FRACTION = 0.99


def _saturation_pressure_bar(name, T_C):
    """(Psat en bar, fuente) o (None, motivo) para un componente a T_C.

    fuente ∈ {'antoine', 'peng_robinson'}; motivo ∈ {'sin_registro',
    'supercritico', 'antoine_fuera_de_rango_sin_eos', 'sin_presion_de_vapor'}.
    """
    rec = _thermo(name)
    if rec is None:
        return None, "sin_registro"
    tc = getattr(rec, "tc_c", None)
    if tc is not None and tc > -273.0 and T_C >= tc:
        return None, "supercritico"
    has_antoine = _has_antoine(rec)
    if has_antoine:
        lo, hi = getattr(rec, "antoine_range_C", (0, 0)) or (0, 0)
        if hi <= lo or lo - 1e-6 <= T_C <= hi + 1e-6:
            p_kpa = rec.vapor_pressure_kPa(T_C)
            if p_kpa is not None and math.isfinite(p_kpa) and p_kpa > 0:
                return p_kpa / 100.0, "antoine"
    try:
        from eos import psat_bar
        p_bar = psat_bar(name, T_C)
    except Exception:
        p_bar = None
    if p_bar is not None and math.isfinite(p_bar) and p_bar > 0:
        return p_bar, "peng_robinson"
    if has_antoine:
        return None, "antoine_fuera_de_rango_sin_eos"
    return None, "sin_presion_de_vapor"


def saturation_phase_check(s, flash_reference=None):
    """Chequeo D3.2 de UNA corriente.

    Devuelve (AuditFinding o None, motivo).  `motivo` dice por qué no hay
    hallazgo ('ok', 'sin_datos:<componente>:<razón>', 'sin_nrtl', …) o
    'contradice' cuando lo hay; sirve para medir qué se evaluó.

    `flash_reference` (D3.6): dict {'method', 'block', 'T_C', 'P_bar'} del
    flash del solver que dejó esta composición de vapor en equilibrio (lo
    arma _flash_vapor_references).  Si la corriente supera la cota ideal
    pero no el cociente y·P/Psat del propio flash, el motivo es
    'equilibrio_flash:<método>'."""
    if s.mass_flow <= 0 or getattr(s, "stream_kind", "mass") != "mass":
        return None, "sin_flujo"
    declared = (s.phase or "").lower()
    declared = "vapor" if declared == "gas" else declared
    if declared not in ("liquid", "vapor"):
        return None, "fase_no_aplica"
    if getattr(s, "component_vapor_fractions", {}):
        return None, "asignacion_por_componente"
    comp = s.composition or {}
    if not comp:
        return None, "sin_composicion"
    T_C = s.temperature
    P = float(getattr(s, "pressure_bar", 0.0) or 0.0)
    if not (math.isfinite(T_C) and math.isfinite(P)) or T_C <= -273.0 or P <= 0:
        return None, "sin_TP"
    try:
        from flowsheet_solver import _mass_to_mol
    except Exception:
        return None, "sin_solver"
    x = _mass_to_mol(comp)
    if not x:
        return None, "sin_composicion"
    psat, source, noncondensable = {}, {}, []
    for c in x:
        value, why = _saturation_pressure_bar(c, T_C)
        if value is None and why == "supercritico":
            noncondensable.append(c)
            continue
        if value is None:
            return None, f"sin_datos:{c}:{why}"
        psat[c], source[c] = value, why
    if not psat:
        return None, "todo_supercritico"
    names = list(psat)
    data = {"T_C": T_C, "P_bar": P, "declared": s.phase,
            "margin": SATURATION_PRESSURE_MARGIN,
            "psat_bar": dict(psat), "psat_source": source,
            "noncondensable": noncondensable,
            "x_mol": {c: x[c] for c in x}}
    src_txt = ", ".join(f"{c}: {'Antoine' if source[c] == 'antoine' else 'Peng-Robinson'}"
                        for c in names)
    if declared == "vapor":
        worst = max(names, key=lambda c: x[c] * P / psat[c])
        p_dew = psat[worst] / x[worst]
        data.update(expected="two_phase", reason="vapor_above_dew_pressure",
                    p_dew_bar=p_dew, limiting_component=worst)
        if P <= (1.0 + SATURATION_PRESSURE_MARGIN) * p_dew:
            return None, "ok"
        if flash_reference is not None:
            ref = _flash_reference_ratios(flash_reference, names)
            if ref is not None and all(
                    x[c] * P / psat[c]
                    <= (1.0 + SATURATION_PRESSURE_MARGIN) * max(1.0, x[c] * ref[c])
                    for c in names):
                return None, f"equilibrio_flash:{flash_reference['method']}"
        msg = (f"{s.name}: declarado phase='{s.phase}' a T={T_C:.1f}°C, "
               f"P={P:.2f}bar, pero p_rocio(T) <= {p_dew:.3g}bar: "
               f"y·P de '{worst}' ({x[worst] * P:.3g}bar) supera su Psat "
               f"({psat[worst]:.3g}bar, {src_txt}); a esa presion deberia "
               f"condensar.")
    else:
        dom = max(names, key=lambda c: x[c])
        if len(names) == 1 or x[dom] >= _PURE_MOLE_FRACTION:
            p_bub = x[dom] * psat[dom]
            how = "un_condensable" if len(names) == 1 else "componente_puro"
        else:
            try:
                import nrtl as _nrtl
            except Exception:
                return None, "sin_nrtl"
            if not all(_nrtl.has_params(a, b)
                       for i, a in enumerate(names) for b in names[i + 1:]):
                return None, "sin_nrtl"
            tot = sum(x[c] for c in names)
            xl = [x[c] / tot for c in names]
            lle = _nrtl.flash_LLE(names, xl, T_C + 273.15)
            if lle and lle.get("two_phase"):
                return None, "dos_liquidos"
            gam = _nrtl.gamma(names, xl, T_C + 273.15)
            if gam is None:
                return None, "sin_nrtl"
            # x_i referidas a toda la corriente: los no condensables no aportan.
            p_bub = sum(x[c] * gam[i] * psat[c] for i, c in enumerate(names))
            how = "nrtl"
        data.update(expected="two_phase", reason="liquid_below_bubble_pressure",
                    p_bubble_bar=p_bub, method=how)
        if P >= (1.0 - SATURATION_PRESSURE_MARGIN) * p_bub:
            return None, "ok"
        msg = (f"{s.name}: declarado phase='{s.phase}' a T={T_C:.1f}°C, "
               f"P={P:.2f}bar, pero p_burbuja(T)={p_bub:.3g}bar "
               f"({src_txt}); a esa presion deberia haber vapor.")
    return AuditFinding(category="phase_saturation",
                        severity=SATURATION_SEVERITY, target_kind="stream",
                        target_name=s.name, message=msg, data=data), "contradice"


def _flash_reference_ratios(ref, names):
    """P_f/Psat_i(T_f) de cada condensable en el estado del flash de
    referencia, o None si falta alguna Psat (entonces no hay exención)."""
    out = {}
    for c in names:
        value, _ = _saturation_pressure_bar(c, ref["T_C"])
        if value is None:
            return None
        out[c] = ref["P_bar"] / value
    return out


_FLASH_COMPOSITION_TOL = 1e-6


def _same_composition(a, b):
    a, b = a or {}, b or {}
    return bool(a) and all(abs(a.get(k, 0.0) - b.get(k, 0.0)) <= _FLASH_COMPOSITION_TOL
                           for k in set(a) | set(b))


def _flash_vapor_references(fs):
    """D3.6: {id de corriente: referencia del flash} para la salida vapor de
    cada flash del solver y para las corrientes aguas abajo que conservan
    su composición.  Solo se siguen corrientes cuya composición es la que
    calculó el flash (anotada en b._flash_vapor_state por solve_flashes);
    un mezclador con otra alimentación la cambia y corta el recorrido."""
    refs = {}
    for b in fs.blocks.values():
        st = getattr(b, "_flash_vapor_state", None)
        if not st or not getattr(b, "flash_active", False):
            continue
        y = st.get("composition") or {}
        ref = {"method": st.get("method", "?"), "block": b.name,
               "T_C": float(st["T_C"]), "P_bar": float(st["P_bar"])}
        start = fs.streams.get(st.get("vapor_stream"))
        if start is None or not _same_composition(start.composition, y):
            continue
        pending, seen = [start], set()
        while pending:
            s = pending.pop()
            if s.id in seen:
                continue
            seen.add(s.id)
            refs.setdefault(s.id, ref)
            if s.dst is None or s.dst not in fs.blocks:
                continue
            for o in fs.streams.values():
                if o.src == s.dst and _same_composition(o.composition, y):
                    pending.append(o)
    return refs


def _audit_phase_saturation(fs, findings):
    """D3.2: fase declarada imposible frente a la presión de saturación.
    Omite las corrientes que el Detector 1 ya marcó como warning/error."""
    already = {f.target_name for f in findings
               if f.category == "phase" and f.severity in ("warning", "error")}
    refs = _flash_vapor_references(fs)
    for s in fs.streams.values():
        if s.name in already:
            continue
        finding, _ = saturation_phase_check(s, refs.get(s.id))
        if finding is not None:
            findings.append(finding)


# ======================================================================
# DETECTOR 2 — BALANCE POR COMPONENTE (integra el viejo _check_component_balance)
# ======================================================================

def _block_transforms_composition(b) -> bool:
    """True si el bloque legítimamente cambia la composición entre in/out, por
    lo que un balance por-componente NO debe aplicarse (reactor, columna,
    separador de fases/sólidos).  El balance global de MASA sí debe cerrar —
    eso lo cubre _check_mass_balance del solver, no este detector.

    Detección robusta (no sólo b.reactions, que puede estar vacío en reactores
    de modo 'equilibrium' cuya química viene por otra vía):
      · reactor por eq_type / reactor_mode / heat_of_reaction != 0
      · columna activa (column_active)
      · separador que reparte componentes entre salidas (flash, mech_sep,
        splitter) o cambia de fase (crystallizer, dryer, evaporator)
    """
    if getattr(b, "reactions", None) or getattr(b, "custom_reactions", None):
        return True
    if getattr(b, "lumped_yield_active", False):
        return True
    if getattr(b, "column_active", False):
        return True
    if getattr(b, "flash_active", False):
        return True
    if getattr(b, "mech_sep_active", False):
        return True
    if getattr(b, "splitter_active", False):
        return True
    # heat_of_reaction != 0 → hay química real (independiente del eq_type).
    if abs(float(getattr(b, "heat_of_reaction", 0.0) or 0.0)) > 1e-9:
        return True
    et = (getattr(b, "eq_type", "") or "").lower()
    is_reactor_type = "reactor" in et
    # modo de reactor explícito (pfr/cstr/batch/stoich), NO 'equilibrium' que
    # es el DEFAULT de TODOS los bloques (incluidos HX) y no implica reacción.
    mode = (getattr(b, "reactor_mode", "") or "").lower()
    if mode in ("pfr", "cstr", "batch", "stoich"):
        return True
    if is_reactor_type and mode == "equilibrium":
        return True   # reactor de equilibrio (química por rxn_ids o auto)
    # equipos que reparten/transforman composición por su naturaleza.
    for kw in ("reactor", "crystall", "dryer", "evaporator", "tower",
               "column", "absorber", "stripper"):
        if kw in et:
            return True
    return False


def _audit_component_balance(fs, findings, tol_rel=0.02):
    rxn_blocks = {b.id for b in fs.blocks.values()
                  if _block_transforms_composition(b)}
    for b in fs.blocks.values():
        if b.id in rxn_blocks:
            continue
        if getattr(b, "splitter_active", False):
            continue
        ins  = [s for s in fs.streams.values() if s.dst == b.id]
        outs = [s for s in fs.streams.values() if s.src == b.id]
        if not ins or not outs:
            continue
        if any(s.mass_flow <= 0 for s in ins + outs):
            continue
        in_t = sum(s.mass_flow for s in ins)
        out_t = sum(s.mass_flow for s in outs)
        comp_in: Dict[str, float] = {}
        comp_out: Dict[str, float] = {}
        for s in ins:
            comp = s.composition or ({s.main_component: 1.0}
                                     if s.main_component else {})
            for c, w in comp.items():
                item = _thermo(c)
                c = item.name if item is not None else c
                comp_in[c] = comp_in.get(c, 0.0) + w * s.mass_flow
        for s in outs:
            comp = s.composition or ({s.main_component: 1.0}
                                     if s.main_component else {})
            for c, w in comp.items():
                item = _thermo(c)
                c = item.name if item is not None else c
                comp_out[c] = comp_out.get(c, 0.0) + w * s.mass_flow
        # ¿el bloque cruza el Tb del agua? (in/out straddle 100°C)
        T_in = [s.temperature for s in ins]
        T_out = [s.temperature for s in outs]
        crosses_water_tb = (min(T_in) < 100.0 < max(T_out)
                            or min(T_out) < 100.0 < max(T_in))
        for c in set(comp_in) | set(comp_out):
            ci, co = comp_in.get(c, 0.0), comp_out.get(c, 0.0)
            if max(ci, co) < 0.01 * max(in_t, out_t):
                continue
            d = abs(ci - co)
            r = d / max(ci, co, 1e-9)
            if r < tol_rel:
                continue
            sev = 'error' if r > 0.10 else 'warning'
            findings.append(AuditFinding(
                category='component_balance', severity=sev,
                target_kind='block', target_name=b.name,
                message=(f"{b.name} balance por componente: {c} in={ci:.0f} "
                         f"out={co:.0f} ({r*100:.0f}%)"),
                data={'component': c, 'in': ci, 'out': co,
                      'percent_off': r * 100.0}))


# ======================================================================
# DETECTOR 2b — BALANCE POR COMPONENTE ESTRICTO (harness permanente)
# ======================================================================

def _audit_component_balance_strict(fs, findings):
    """Integra audit_examples_components (tol 1% relativa, severidad por
    fracción del flujo del bloque, soporte de inline_reaction y pseudo_cut)
    como WARNINGS (nunca error → no altera overall_status ni los goldens).

    Categoría propia 'component_balance_strict' para no solaparse con el
    Detector 2 (tol 2%, exclusión transitiva downstream).  Es la fuente del
    ratchet gate_component_balance.py."""
    try:
        import audit_examples_components as aec
    except Exception:
        return
    try:
        rep = aec.audit_flowsheet_components(fs)
    except Exception:
        return
    for f in rep.get("findings", []):
        findings.append(AuditFinding(
            category='component_balance_strict',
            severity='error' if f.get('severity') == 'CRITICO' else 'warning',
            target_kind='block', target_name=f.get("block", "?"),
            message=f.get("message", ""),
            data={k: v for k, v in f.items() if k != "message"}))

    for f in rep.get("element_findings", []):
        findings.append(AuditFinding(
            category="element_balance", severity="error" if f.get("severity") == "CRITICO" else "warning",
            target_kind="block", target_name=f.get("block", "?"),
            message=f.get("message", ""),
            data={k: v for k, v in f.items() if k != "message"}))


# ======================================================================
# DETECTOR 2c — FUENTE DE PRESIÓN (atribución por dispositivo)
# ======================================================================

_P_TOL = 0.05   # bar — tolerancia para "P creada"


def _is_rotative(eq):
    e = (eq or "").lower()
    return ("pump" in e or "compressor" in e or "fan" in e or "bomba" in e
            or "blower" in e or "soplador" in e or "turbin" in e)


def _is_column_like(eq):
    e = (eq or "").lower()
    return any(kw in e for kw in ("tower", "column", "columna"))


def _audit_pressure_source(fs, findings):
    """FASE 2.3 — la presión sólo la crea un dispositivo (rotativo o columna).

    (a) Bloque NO rotativo ni columna con P_out > P_in (+tol) → "presión
        creada sin dispositivo" (un horno/HX/mixer/vessel no eleva P).
    (b) Rotativo cuyo outlet sube de P pero sin delta_p_bar ni P_op_bar
        declarados ni auto-dimensionados → "rotativo sin spec".
    (c) Corriente con pressure_locked cuyo lock viene de la heurística de
        carga (no de spec explícita) → recordatorio para declarar el origen.
    """
    for b in fs.blocks.values():
        ins  = [s for s in fs.streams.values() if s.dst == b.id and s.src != -1]
        outs = [s for s in fs.streams.values() if s.src == b.id and s.dst != -1]
        if not ins or not outs:
            continue
        pin  = max((s.pressure_bar for s in ins if s.pressure_bar > 0),
                   default=0.0)
        pout = max((s.pressure_bar for s in outs if s.pressure_bar > 0),
                   default=0.0)
        if pin <= 0 or pout <= pin + _P_TOL:
            continue
        rise = pout - pin
        if not _is_rotative(b.eq_type):
            if _is_column_like(b.eq_type):
                continue   # columnas tienen gradiente de P propio
            findings.append(AuditFinding(
                category='pressure_source', severity='warning',
                target_kind='block', target_name=b.name,
                message=(f"{b.name} ({b.eq_type}): P sube {pin:.2f}→{pout:.2f} "
                         f"bar (+{rise:.2f}) sin ser rotativo ni columna — "
                         f"presión CREADA sin dispositivo. Mover el salto a la "
                         f"bomba/compresor/soplador del tren (P_op_bar o "
                         f"delta_p_bar) y deslockear las corrientes intermedias."),
                data={'P_in': pin, 'P_out': pout, 'rise_bar': rise}))
            continue
        # rotativo que sube P: ¿tiene spec o fue auto-dimensionado?
        dp = abs(float(getattr(b, "delta_p_bar", 0.0) or 0.0))
        pop = float(getattr(b, "P_op_bar", 0.0) or 0.0)
        auto = (getattr(b, "duty_origin", "") == "auto-hidraulico")
        if dp < _P_TOL and pop <= 1.013 + _P_TOL and not auto:
            findings.append(AuditFinding(
                category='pressure_source', severity='warning',
                target_kind='block', target_name=b.name,
                message=(f"{b.name} ({b.eq_type}): eleva P {pin:.2f}→{pout:.2f} "
                         f"bar sólo por el lock de una corriente, sin "
                         f"delta_p_bar ni P_op_bar declarados ni "
                         f"auto-dimensionados — rotativo sin spec. Declarar "
                         f"P_op_bar/delta_p_bar para costing y duty correctos."),
                data={'P_in': pin, 'P_out': pout, 'rise_bar': rise}))

    # (c) locks de presión de origen heurístico
    for s in fs.streams.values():
        if not getattr(s, "pressure_locked", False):
            continue
        if abs(s.pressure_bar - 1.013) <= _P_TOL:
            continue   # ≈1 atm: no es un lock "fuerte" que atribuir
        origin = getattr(s, "pressure_lock_origin", "") or "heuristic"
        if origin == "heuristic":
            findings.append(AuditFinding(
                category='pressure_source', severity='warning',
                target_kind='stream', target_name=s.name,
                message=(f"{s.name}: pressure_locked={s.pressure_bar:.2f} bar de "
                         f"origen HEURÍSTICO (no spec explícita del user). "
                         f"Verificar que el dispositivo que la entrega esté "
                         f"declarado; marcar pressure_lock_origin='user' si es "
                         f"una especificación deliberada."),
                data={'P_bar': s.pressure_bar, 'origin': origin}))


# ======================================================================
# DETECTOR 3 — PSEUDO-COMPONENTES
# ======================================================================

def _audit_condensed_cp_range(s, c, findings):
    """Avisa si un sólido con Cp de fuente (data/caloric_condensed.json)
    está fuera del rango de validez de su correlación (D3.3).

    El Cp no se extrapola: thermo_db y stream_enthalpy lo mantienen en el
    valor del límite. Este aviso hace visible ese límite."""
    tc = _thermo(c)
    powers = getattr(tc, "cp_condensed_powers", None) if tc is not None else None
    if not powers:
        return
    lo, hi = tc.cp_condensed_range_K
    T_K = s.temperature + 273.15
    if not math.isfinite(T_K) or lo <= T_K <= hi:
        return
    limit = lo if T_K < lo else hi
    findings.append(AuditFinding(
        category="property_range", severity="warning",
        target_kind="stream", target_name=s.name,
        message=(f"{s.name}: '{c}' a {s.temperature:.1f} °C está fuera del "
                 f"rango de validez de su Cp ({lo - 273.15:.1f} a "
                 f"{hi - 273.15:.1f} °C); se usa el Cp del límite "
                 f"({limit - 273.15:.1f} °C), sin extrapolar."),
        data={"component": c, "T_C": s.temperature,
              "range_K": [lo, hi]}))


def _audit_condensed_cp_quality(s, c, findings):
    """Avisa si el Cp de fuente de un sólido (data/caloric_condensed.json)
    es una estimación y no un dato medido.

    Depende de la marca "data_quality" de la entrada, no del nombre del
    componente: cualquier Cp marcado como estimado produce el aviso."""
    tc = _thermo(c)
    if tc is None or not getattr(tc, "cp_condensed_powers", None):
        return
    quality = getattr(tc, "cp_condensed_quality", "") or ""
    if quality in ("", "measured"):
        return
    note = (getattr(tc, "cp_condensed_quality_warning", "") or
            f"Cp de calidad '{quality}', sin dato medido.")
    findings.append(AuditFinding(
        category="property_model", severity="warning",
        target_kind="stream", target_name=s.name,
        message=f"{s.name}: '{c}': {note}",
        data={"component": c, "cp_quality": quality}))


def _audit_pseudo(fs, findings):
    industrial, petroleum, food, material = _load_pseudo_sets()
    for s in fs.streams.values():
        seen = set()
        for c in _stream_components(s):
            if c in seen:
                continue
            seen.add(c)
            _audit_condensed_cp_range(s, c, findings)
            _audit_condensed_cp_quality(s, c, findings)
            if c in industrial:
                findings.append(AuditFinding(
                    category='pseudo', severity='warning',
                    target_kind='stream', target_name=s.name,
                    message=(f"{s.name}: usa pseudo-componente '{c}' (sin "
                             f"Antoine/DIPPR completos). Reemplazar por "
                             f"molécula real (ver Frente C). Balances por "
                             f"componente y VLE no son físicamente "
                             f"significativos para este stream."),
                    data={'component': c}))
            elif c in petroleum:
                findings.append(AuditFinding(
                    category='pseudo', severity='info',
                    target_kind='stream', target_name=s.name,
                    message=(f"{s.name}: corte de petróleo '{c}' — "
                             f"pseudo-componente legítimo caracterizado por "
                             f"rango de ebullición (TBP), como en todo "
                             f"simulador de proceso. No se reemplaza por una "
                             f"molécula; VLE aproximado por caracterización."),
                    data={'component': c}))
            elif c in food:
                findings.append(AuditFinding(
                    category='pseudo', severity='info',
                    target_kind='stream', target_name=s.name,
                    message=(f"{s.name}: usa pseudo-componente "
                             f"alimentario/biológico '{c}' — comportamiento "
                             f"aproximado, mantener como tal."),
                    data={'component': c}))
            elif c in material:
                findings.append(AuditFinding(
                    category='pseudo', severity='info',
                    target_kind='stream', target_name=s.name,
                    message=(f"{s.name}: especie inorgánica/material '{c}' "
                             f"(sal, óxido, mineral, polímero o mezcla) sin "
                             f"modelo VLE — balances por componente y VLE no "
                             f"son físicamente significativos; tratar como "
                             f"pseudo aproximado."),
                    data={'component': c}))
            elif _thermo(c) is None:
                # The caloric catalog also contains characterized solids and
                # petroleum cuts without a full molecular VLE record.
                import components
                legacy = components.get(c)
                if legacy is not None and getattr(legacy, "valid", False):
                    findings.append(AuditFinding(
                        category="property_model", severity="warning",
                        target_kind="stream", target_name=s.name,
                        message=f"{s.name}: '{c}' usa propiedades caloricas aproximadas de components; sin modelo VLE completo.",
                        data={"component": c}))
                    continue
                findings.append(AuditFinding(
                    category='pseudo', severity='error',
                    target_kind='stream', target_name=s.name,
                    message=(f"{s.name}: componente '{c}' desconocido. "
                             f"Agregar a thermo_db o reemplazar por uno "
                             f"existente."),
                    data={'component': c}))


# ======================================================================
# DETECTOR 4 — COMPOSICIONES LOCKEADAS REDUNDANTES (soft, orienta Frente C)
# ======================================================================

def _block_has_inputs(fs, bid):
    return any(s.dst == bid for s in fs.streams.values())


def _any_reaction_resolves(rxn_ids):
    """True si al menos una reacción del bloque existe en el catálogo.
    Las reacciones placeholder (R*_PLACEHOLDER, R_CELDA_*, R_FUSION_*, …) NO
    resuelven: el reactor NO recalcula composición (especies fuera de
    thermo_db), así que un lock downstream es load-bearing, no redundante."""
    if not rxn_ids:
        return False
    try:
        import reactions_db as _rdb
    except ImportError:
        return True                        # sin catálogo → comportamiento previo
    for rid in rxn_ids:
        try:
            if _rdb.get(rid) is not None:
                return True
        except Exception:
            pass
    return False


def _audit_redundant_locks(fs, findings):
    for s in fs.streams.values():
        if not getattr(s, "composition_locked", False):
            continue
        # Feed (spec del problema, no redundante):
        if (s.role or "") == "feed":
            continue
        if s.src not in fs.blocks:
            continue                       # entra del exterior → spec
        src = fs.blocks[s.src]
        is_tank = "tank" in (src.eq_type or "").lower()
        if is_tank and not _block_has_inputs(fs, src.id):
            continue                       # tanque feeder sin upstream → spec
        # Separador (1-in-N-out, N>1): cada salida es una fase/corte con
        # composición DISTINTA que el equipo reparte.  La propagación copia
        # la misma composición del input a todas las salidas → no aplica.  Y
        # si el unit op no puede recalcular el reparto rigurosamente (VLE de
        # N2/O2 criogénico, cortes de crudo pseudo, sólidos), el lock ES la
        # spec de separación → load-bearing, NO redundante.  (Una columna que
        # SÍ separa rigurosamente recomputa y sobreescribe el lock; ahí el
        # detector no lo ve como locked tras solve.)
        _proc_outs = [t for t in fs.streams.values()
                      if t.src == src.id and t.dst != -1
                      and not getattr(t, "auto_aux", False)]
        if len(_proc_outs) > 1 and not all(
                _has_antoine(_thermo(c)) for c in _stream_components(s)):
            continue
        # ¿El upstream RECALCULA la composición? Solo si tiene una reacción
        # real (no placeholder) o una unit op automática activa.
        rxn_ids = list(getattr(src, "reactions", None) or [])
        has_custom = bool(getattr(src, "custom_reactions", None))
        rxn_recalcs = has_custom or _any_reaction_resolves(rxn_ids)
        has_rxn_tags = bool(rxn_ids or has_custom)
        # Reactor con reacción PLACEHOLDER (no resoluble): la química define
        # composiciones de salida que el motor no puede calcular — el lock es
        # load-bearing AUNQUE el bloque tenga splitter/flash activo (p.ej.
        # talara R-FCC/R-FCK: fraccionador de cortes con reacción R_FCC
        # placeholder; cada corte tiene composición distinta hardcodeada).
        if has_rxn_tags and not rxn_recalcs:
            continue
        active = (getattr(src, "column_active", False)
                  or getattr(src, "flash_active", False)
                  or getattr(src, "splitter_active", False))
        if rxn_recalcs or active:
            # ¿El unit op realmente PUEDE recalcular esta composición? Un
            # flash/column necesita ANTOINE de cada componente; si alguno no es
            # VLE-modelable (NOx, cortes de petróleo, sales, sólidos, especies
            # con sólo MW como H2SO4/HNO3/NO2), el unit op se saltea y la
            # composición queda hardcodeada → load-bearing, no redundante.
            # (Chequear existencia en thermo NO basta: una especie con MW pero
            # sin Antoine igual no se puede flashear.)
            computable = all(_has_antoine(_thermo(c))
                             for c in _stream_components(s))
            if active and not rxn_recalcs and not computable:
                continue
            kind = ("reactor de equilibrio/cinético" if rxn_recalcs
                    else "unit op automática (column/flash/splitter)")
            findings.append(AuditFinding(
                category='redundant_lock', severity='info',
                target_kind='stream', target_name=s.name,
                message=(f"{s.name}: composition_locked=True pero el bloque "
                         f"upstream {src.name} es un {kind}. El lock se "
                         f"ignoró: la composición fue recalculada por la "
                         f"termodinámica."),
                data={'src_block': src.name, 'reason': 'recalculated'}))
            continue
        if has_rxn_tags:
            # Reactor con reacción placeholder/no resoluble: la composición
            # hardcodeada representa química que el solver no puede calcular
            # (especies fuera de thermo_db). El lock es load-bearing.
            continue
        # Separador (1-in-N-out con N>1): cada salida lleva una composición
        # DISTINTA que el equipo reparte.  La propagación copiaría la misma
        # composición del input a TODAS las salidas → no aplica.  El lock es
        # load-bearing (es la spec de separación), NO redundante.
        proc_outs = [t for t in fs.streams.values()
                     if t.src == src.id and t.dst != -1
                     and not getattr(t, "auto_aux", False)]
        if len(proc_outs) > 1:
            continue
        # Equipo no-reactivo 1-in-1-out (pass-through: HX/bomba): el lock SÍ
        # se respeta, pero si ningún input tiene composición lockeada el
        # solver pudo propagarla → redundante.
        inputs = [t for t in fs.streams.values() if t.dst == src.id]
        if inputs and not any(getattr(t, "composition_locked", False)
                              for t in inputs):
            findings.append(AuditFinding(
                category='redundant_lock', severity='info',
                target_kind='stream', target_name=s.name,
                message=(f"{s.name}: composition_locked=True pero {src.name} "
                         f"es un equipo no-reactivo. El solver pudo haber "
                         f"propagado composición desde los inputs. Considerar "
                         f"quitar el lock para que la UI muestre el cálculo "
                         f"automático."),
                data={'src_block': src.name, 'reason': 'propagable'}))


# ======================================================================
# ENTRY POINT
# ======================================================================

def _audit_thermal_availability(fs, findings):
    """Missing enthalpy is a model limitation, never zero heat consumption."""
    from stream_enthalpy import stream_enthalpy_kW
    missing = set()
    for stream in fs.streams.values():
        if getattr(stream, "stream_kind", "mass") != "mass" or stream.mass_flow <= 0:
            continue
        try:
            value = stream_enthalpy_kW(stream)
        except (ValueError, TypeError, ArithmeticError):
            value = None
        if value is None:
            missing.add(stream.id)
            findings.append(AuditFinding(
                category="thermo_missing", severity="warning", target_kind="stream",
                target_name=stream.name,
                message=f"{stream.name}: entalpia no disponible; el balance de energia no puede verificarse.",
                data={"mass_flow": stream.mass_flow}))
    if not missing:
        return
    for block in fs.blocks.values():
        eq = (block.eq_type or "").lower()
        thermal = (any(word in eq for word in ("exchanger", "heater", "cooler", "evaporator", "boiler", "reactor"))
                   or any(getattr(block, flag, False) for flag in
                          ("flash_active", "column_active", "evaporator_active")))
        if not thermal:
            continue
        ins = [st for st in fs.streams.values() if st.dst == block.id
               and getattr(st, "stream_kind", "mass") == "mass" and st.mass_flow > 0]
        outs = [st for st in fs.streams.values() if st.src == block.id
                and getattr(st, "stream_kind", "mass") == "mass" and st.mass_flow > 0]
        affected = [st.name for st in ins + outs if st.id in missing]
        if ins and outs and affected:
            findings.append(AuditFinding(
                category="thermo_missing", severity="error", target_kind="block",
                target_name=block.name,
                message=f"{block.name}: calculo termico incompleto; faltan entalpias de {', '.join(affected)}.",
                data={"streams": affected}))


_CRACKING_WORDS = ("fcc", "fck", "crack", "craqueo", "coqu", "coker",
                   "visbreak", "viscorreduc")
_FUSION_WORDS = ("fusion", "fusión", "vidrio", "glass", "melt")


def _lumped_yield_heat(block) -> str:
    """Fenómeno cuyo calor no predicen los rendimientos especificados, fiel
    al tipo de bloque: «cracking» solo en FCC/coquizadores; en hornos de
    fusión, el de fusión y descomposición; si no, un texto neutro."""
    text = " ".join(str(getattr(block, attr, "") or "") for attr in
                    ("name", "eq_type", "lumped_yield_basis")).lower()
    if any(word in text for word in _CRACKING_WORDS):
        return "calor de cracking"
    if any(word in text for word in _FUSION_WORDS):
        return "calor de fusion y descomposicion"
    return "calor de reaccion"


def audit_flowsheet(fs) -> AuditReport:
    """Pasada única que detecta los 4 tipos de inconsistencia."""
    findings: List[AuditFinding] = []
    _audit_phase(fs, findings)
    _audit_phase_saturation(fs, findings)
    _audit_thermal_availability(fs, findings)
    _audit_component_balance(fs, findings)
    _audit_component_balance_strict(fs, findings)
    _audit_pressure_source(fs, findings)
    _audit_pseudo(fs, findings)
    _audit_redundant_locks(fs, findings)
    for block in fs.blocks.values():
        if getattr(block, "lumped_yield_active", False):
            findings.append(AuditFinding(
                category="model_scope", severity="warning", target_kind="block",
                target_name=block.name,
                message=f"{block.name}: rendimientos masicos especificados; no predicen cinetica, equilibrio ni {_lumped_yield_heat(block)}.",
                data={"basis": getattr(block, "lumped_yield_basis", "")}))
    report = AuditReport(findings=findings)
    report.n_errors = sum(1 for f in findings if f.severity == 'error')
    report.n_warnings = sum(1 for f in findings if f.severity == 'warning')
    report.n_infos = sum(1 for f in findings if f.severity == 'info')
    return report

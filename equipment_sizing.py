"""
equipment_sizing.py — Auto-sizing del parámetro S desde resultados del solver.

Cada categoría de equipo tiene un S característico que correlaciona con
el costo Turton (área para HX, volumen para reactores, potencia para
bombas, etc.).  Hoy el user pone S a mano; esto lo computa desde
condiciones físicas reales (duty, mass_flow, ΔP, T_op, P_op).

Fórmulas:
  · Heat exchangers   A = |Q| / (U · ΔTlm)         [m²]
  · Fired heaters     S = duty                      [kW]
  · Reactors          V = m_in / ρ · τ              [m³]
  · Pumps             W = m · ΔP / (ρ · η)         [kW]
  · Compressors       W politrópico                 [kW]
  · Towers            V = π·D²/4 · H (Souders-B.)  [m³]
  · Vessels           V = m_in/ρ · τ_separator     [m³]
  · Storage tanks     V = caudal · 7 días / ρ      [m³]
  · Evaporators       A = Q / (U·ΔT)               [m²]

Los valores típicos U, τ, η, ρ vienen de Turton Tabla 11.11 y rangos
industriales estándar.  El sizing NO reemplaza un diseño riguroso —
es una primera estimación que reemplaza el número mágico inicial por
algo físicamente coherente.
"""
import math
from typing import Optional, List, Tuple

import equipment_costs as ec
import equipment_design as ed
from flowsheet_model import SEC_PER_YEAR, TM_TO_KG

try:
    import thermo_db as _td
except ImportError:
    _td = None


# ─────────────────────────────────────────────────────────────
# Constantes típicas (Turton § 11.4, Perry Ch 11)
# ─────────────────────────────────────────────────────────────

# Coeficientes globales U (W/m²·K) — valor mid-range por tipo de HX
U_TYPICAL = {
    "Heat exch. — floating head":   500,
    "Heat exch. — fixed tube":      400,
    "Heat exch. — U-tube":          500,
    "Heat exch. — double pipe":     300,
    "Heat exch. — multiple pipe":   300,
    "Heat exch. — flat plate":      800,
    "Heat exch. — spiral plate":    600,
    "Heat exch. — air cooler":      350,
    "Heat exch. — kettle reboiler": 800,
    # Condensación: U alto (transición de fase + agua/aire del lado frío).
    "Heat exch. — condenser shell-tube":  1000,
    "Heat exch. — condenser air-cooled":  600,
    # Evaporadores: ebullición forzada con U alto (Turton §11).  El
    # catálogo solo expone "Evaporator — vertical"; si se agregan otros
    # tipos (forced circ., falling film) declarar acá su U propio.
    "Evaporator — vertical":              1500,
    # A3.6 — economizador gas–agua: lo limita el coeficiente del gas;
    # orden de magnitud supuesto (no es dato de un fabricante).
    "Heat exch. — economizer":            50,
}
U_DEFAULT = 400

# ΔT_lm típicos por tipo de servicio (K)
DTLM_TYPICAL = {
    "Heat exch. — air cooler":      30.0,
    "Heat exch. — kettle reboiler": 25.0,
    "Heat exch. — floating head":   40.0,
    "Heat exch. — fixed tube":      40.0,
    "Heat exch. — U-tube":          40.0,
    "Heat exch. — flat plate":      15.0,   # plate-frame con close-approach
    "Heat exch. — spiral plate":    25.0,
    "Heat exch. — double pipe":     45.0,
    "Heat exch. — multiple pipe":   45.0,
    # Condensación casi isotérmica → ΔT_lm chico (la T del fluido que
    # condensa cambia poco; el lado frío hace la mayor variación).
    "Heat exch. — condenser shell-tube":  15.0,
    "Heat exch. — condenser air-cooled":  20.0,
    # Evaporador: ΔT moderado entre vapor de calefacción y el líquido
    # en ebullición (Turton §11, típico 20 K).
    "Evaporator — vertical":              20.0,
    # A3.6 — economizador: supuesto (gas 200 → 150 °C contra BFW ~105 °C).
    "Heat exch. — economizer":            70.0,
}
DTLM_DEFAULT = 40.0

# Tiempos de residencia τ (s) por tipo de reactor
TAU_REACTOR = {
    "Reactor — autoclave":          1800,    # batch agitado 30 min
    "Reactor — jacketed agitated":  600,     # CSTR 10 min
    "Reactor — jacketed non-agit.": 60,      # tubular ~ 1 min
    "Reactor — CSTR (agitado)":     600,     # CSTR 10 min (igual que jacketed agit.)
    "Reactor — PFR (tubular)":      60,      # tubular ~ 1 min (igual que non-agit.)
}
TAU_REACTOR_DEFAULT = 600

# Tiempos de residencia para vessels / separadores (s)
TAU_VESSEL_DEFAULT = 300        # 5 min separación bifásica
TAU_CRYSTALLIZER   = 7200       # 2 h — retención de magma (Perry §18): los
                                # cristales necesitan tiempo para crecer; τ
                                # de un cristalizador es horas, no minutos.

# Flux típico de un filtro de banda al vacío [m³ de slurry / (m²·h)] — usado
# para dimensionar el área de filtración desde el caudal (Sinnott §10, Perry
# §18: 0.5–2 m³/m²·h según torta; 1.5 es un valor medio razonable).
FILTER_BELT_FLUX_M3_M2_H = 1.5

# Densidades default (kg/m³)
RHO_LIQUID_DEFAULT = 800.0
RHO_GAS_DEFAULT    = 20.0       # gas comprimido típico


def _mw_avg_kg_per_mol(stream) -> float:
    """MW promedio (kg/mol) del stream (M por thermo_db.mw_g_mol: thermo_db
    → components.py), ponderada por la composición.  §4.3: ya no usamos M=0.030 hardcoded.  Si la composición
    falta o thermo_db no resuelve, devuelve fallback 0.029 (aire).
    """
    comp = getattr(stream, "composition", None) or (
        {stream.main_component: 1.0} if getattr(stream, "main_component", None) else {}
    )
    if not comp or _td is None:
        return 0.029
    mw_g = 0.0
    total = 0.0
    for c, w in comp.items():
        # M por la cadena única thermo_db → components.py; sin dato se
        # omite y queda registrado como hueco [W-PROP].
        mw = _td.mw_g_mol(c, "dimensionamiento (M media)")
        if mw is None:
            continue
        mw_g += w * mw
        total += w
    if total <= 0:
        return 0.029
    return (mw_g / total) * 1e-3      # g/mol → kg/mol


def _rho_estimate(stream, T_K=None, P_bar=None):
    """Densidad del stream.  Gas via ideal P·M/(R·T) usando MW real de
    componentes (§4.3); liquid 800 kg/m³ default si no hay info mejor.
    """
    phase = (stream.phase or "").lower()
    if "gas" in phase or "vapor" in phase:
        T = T_K or (stream.temperature + 273.15)
        P = P_bar or (getattr(stream, "pressure_bar", 1.0) or 1.0)
        M = _mw_avg_kg_per_mol(stream)
        return P * 1e5 * M / (8.314 * max(T, 100))
    return RHO_LIQUID_DEFAULT


def _flow_kg_s(mass_flow_tm_yr):
    """tm/año → kg/s."""
    return mass_flow_tm_yr * TM_TO_KG / SEC_PER_YEAR


# ─────────────────────────────────────────────────────────────
# Sizers por categoría
# ─────────────────────────────────────────────────────────────

def _service_label(hot_phase, cold_phase, pc) -> str:
    """Etiqueta legible del servicio térmico (para la UI rigurosa)."""
    if pc:
        pcl = str(pc).lower()
        if "cond" in pcl:
            return "condensación de vapor"
        if "evap" in pcl or "boil" in pcl:
            return "evaporación de líquido"
        if "refrig" in pcl:
            return "refrigerante"
    _is_vap = lambda p: any(k in (p or "").lower() for k in ("gas", "vap"))
    h = "gas" if _is_vap(hot_phase) else "líquido"
    c = "gas" if _is_vap(cold_phase) else "líquido"
    return f"{h}-{c}"


def _process_streams(fs, block):
    """Separa corrientes de proceso (role != utility/ambient) de un HX."""
    ins  = [s for s in fs.streams.values() if s.dst == block.id]
    outs = [s for s in fs.streams.values() if s.src == block.id]
    proc_in  = [s for s in ins  if (s.role or "") not in ("utility", "ambient")]
    proc_out = [s for s in outs if (s.role or "") not in ("utility", "ambient")]
    return ins, outs, proc_in, proc_out


def _pair_by_mass(ins, outs):
    """Empareja entradas con salidas por mass_flow más cercano (misma
    línea física conserva caudal).  Devuelve lista de (in, out)."""
    pairs, used = [], set()
    for i in ins:
        best, bd = None, float("inf")
        for j, o in enumerate(outs):
            if j in used:
                continue
            d = abs((i.mass_flow or 0) - (o.mass_flow or 0))
            if d < bd:
                bd, best = d, j
        if best is not None:
            used.add(best)
            pairs.append((i, outs[best]))
    return pairs


def _rigorous_lmtd_cross(fs, block, diag):
    """ΔT_lm + F + U para un cross-exchange (proceso-proceso).  Devuelve
    (U, dTlm, F) o None si faltan las 4 T coherentes."""
    import heat_exchanger_rigorous as hxr
    ins  = [s for s in fs.streams.values() if s.dst == block.id]
    outs = [s for s in fs.streams.values() if s.src == block.id]
    pairs = _pair_by_mass(ins, outs)
    hot = next(((i, o) for i, o in pairs if i.temperature > o.temperature), None)
    cold = next(((i, o) for i, o in pairs if o.temperature > i.temperature), None)
    if hot is None or cold is None:
        return None
    T_hi, T_ho = hot[0].temperature, hot[1].temperature
    T_ci, T_co = cold[0].temperature, cold[1].temperature
    lmtd, w = hxr.compute_lmtd_real(T_hi, T_ho, T_ci, T_co, flow="counter")
    if w:
        diag["warnings"].append(w)
    if lmtd is None:
        return None
    denom_R = (T_co - T_ci)
    denom_P = (T_hi - T_ci)
    R = (T_hi - T_ho) / denom_R if abs(denom_R) > 1e-9 else 1.0
    P = (T_co - T_ci) / denom_P if abs(denom_P) > 1e-9 else 0.0
    F, wf = hxr.f_correction_factor(R, P, n_shell=1, n_tube=2)
    if wf:
        diag["warnings"].append(wf)
    ap = hxr.check_approach(T_ho, T_ci)
    if ap:
        diag["warnings"].append(ap)
    U = hxr.u_typical_by_service(hot[0].phase, cold[0].phase)
    diag["T_h_in"], diag["T_h_out"] = T_hi, T_ho
    diag["T_c_in"], diag["T_c_out"] = T_ci, T_co
    diag["approach"] = min(T_ho - T_ci, T_hi - T_co)
    diag["dT_min"]   = 10.0
    diag["data_source"] = "computed_from_streams"
    diag["n_shell"], diag["n_tube"] = 1, 2
    diag["service"] = _service_label(hot[0].phase, cold[0].phase, None)
    diag["cross_check"] = "cross-exchange (proceso-proceso)"
    return U, lmtd, F


def _rigorous_lmtd_simple(fs, block, diag):
    """ΔT_lm + U para un HX simple (proceso + utility implícita).  La
    utility se modela isotérmica a la T representativa de su T_range.
    Devuelve (U, dTlm, F=1.0) o None si faltan datos."""
    import heat_exchanger_rigorous as hxr
    import equipment_ports as ep
    _, _, proc_in, proc_out = _process_streams(fs, block)
    if len(proc_in) != 1 or len(proc_out) != 1:
        return None
    T_pin, T_pout = proc_in[0].temperature, proc_out[0].temperature
    duty = float(block.duty or 0.0)
    T_avg = (T_pin + T_pout) / 2.0
    util_key = ep.resolve_heat_source(block, T_avg, fs)
    if not util_key or util_key not in ep.UTILITIES:
        return None
    util = ep.UTILITIES[util_key]
    t_lo, t_hi = util.get("T_range", (None, None))
    if t_lo is None:
        return None
    util_type = util.get("type", "")

    # Cambio de fase del PROCESO: vapor→líquido = condensación;
    # líquido→vapor = evaporación.  Define el U de servicio.
    ph_in  = (proc_in[0].phase  or "").lower()
    ph_out = (proc_out[0].phase or "").lower()
    _is_vap = lambda p: any(k in p for k in ("vap", "gas"))
    pc = None
    if _is_vap(ph_in) and not _is_vap(ph_out):
        pc = "condensation"
    elif _is_vap(ph_out) and not _is_vap(ph_in):
        pc = "evaporation"

    if duty > 0:
        # calentamiento: la utility (vapor/horno) es el lado CALIENTE,
        # isotérmica a la T alta de su rango; el vapor de calefacción
        # condensa a T_sat IF97 de su presión declarada (A2.6).
        import steam_utilities as _su
        _p = _su.utility_pressure_bar_a(util) if util_type == "heating" else None
        T_hi = T_ho = (_su.saturation_temperature_C(_p) if _p is not None
                       else t_hi)
        T_ci, T_co = T_pin, T_pout
        if pc is None and util.get("type") == "heating" \
                and util_key.startswith("steam"):
            pc = "condensation"        # vapor de calefacción condensa
    elif util_type == "generation":
        # waste-heat boiler: el lado frío VAPORIZA BFW a T constante
        # (Tsat del vapor producido) — no es el rango sensible de CW.
        T_sat = float(util.get("T_sat", t_lo))
        T_ci = T_co = T_sat
        T_hi, T_ho = T_pin, T_pout
    else:
        # enfriamiento: la utility (agua/refrigerante) es el lado FRÍO,
        # entra a la T baja del rango y sube ~ΔT sensible.
        T_ci = t_lo
        T_co = min(t_lo + 15.0, t_hi)
        T_hi, T_ho = T_pin, T_pout
        if pc is None and util_key == "refrigeration":
            pc = "refrigerant"

    lmtd, w = hxr.compute_lmtd_real(T_hi, T_ho, T_ci, T_co, flow="counter")
    if w:
        diag["warnings"].append(w)
    if lmtd is None:
        return None
    ap = hxr.check_approach(T_ho, T_ci)
    if ap:
        diag["warnings"].append(ap)

    # Guard de rango (punto 5): si la T del proceso excede el T_max de la
    # utility por >50°C, advertir (típico WHB modelado como cooler normal).
    # NO aplica a utilities de generación: un WHB enfría gas mucho más
    # caliente que la Tsat del vapor que genera — ese es su propósito.
    t_proc_max = max(T_pin, T_pout)
    if util_type != "generation" and t_proc_max > t_hi + 50.0:
        extra = (" — verificar si debería ser un WHB/steam-generator"
                 if util_type == "cooling" else "")
        diag["warnings"].append(
            f"utility '{util_key}' fuera de rango: T_proceso="
            f"{t_proc_max:.0f}°C vs T_max_util={t_hi:.0f}°C{extra}")

    # U por servicio: si hay cambio de fase usar el U del servicio; si no,
    # preferir el U calibrado por tipo de equipo (U_TYPICAL) — coherente
    # con el catálogo y con el sizing previo.
    if pc is not None:
        U = hxr.u_typical_by_service(proc_in[0].phase, "water",
                                     phase_change=pc)
    else:
        U = U_TYPICAL.get(block.eq_type) or hxr.u_typical_by_service(
            proc_in[0].phase, "liquid")
    diag["T_h_in"], diag["T_h_out"] = T_hi, T_ho
    diag["T_c_in"], diag["T_c_out"] = T_ci, T_co
    diag["approach"] = min(T_ho - T_ci, T_hi - T_co)
    diag["dT_min"]   = 10.0
    diag["data_source"] = "partial_from_utility_range"
    diag["n_shell"], diag["n_tube"] = 1, 2
    diag["service"] = _service_label(proc_in[0].phase, "water", pc)
    diag["cross_check"] = f"simple HX (utility={util_key})"
    return U, lmtd, 1.0


# ── Interenfriadores de compresores multietapa ─────────────────────────
# El solver enfría el gas entre etapas hasta la T de succión
# (compressor_thermo, Q_intercool) pero antes ese calor no se cobraba ni
# se costeaba (docs/A2_IF97_SOLVER.md, «Interenfriadores»).
INTERCOOLER_EQ_TYPE = "Heat exch. — floating head"
INTERCOOLER_UTILITY = "cooling_water"


def intercooler_units(fs, block):
    """Interenfriadores de un compresor multietapa, o None si no tiene.

    Devuelve dict(n, Q_kW (total), Q_each_kW, T_hot_in_C, T_hot_out_C,
    utility, U, dTlm, area_m2 (de cada uno; None si cruza), warning).

    SUPUESTOS (sin fuente verificada en el repo):
      · servicio: agua de enfriamiento, como es habitual en
        interenfriadores; el solver enfría hasta la T de succión, que en
        los ejemplos es 25 °C, bajo el suministro de 30 °C;
      · para el área, el gas sale a max(T_succión, 30 + 5 K) (el mismo
        acercamiento ``MIN_APPROACH_CW_K`` de la elección de servicio) y el
        agua sube 15 K como en ``_rigorous_lmtd_simple``;
      · U de gas sensible contra líquido (``u_typical_by_service``)."""
    import equipment_ports as ep
    import heat_exchanger_rigorous as hxr
    q = float(getattr(block, "_q_intercool_kW", 0.0) or 0.0)
    n = int(getattr(block, "_n_stages", 1) or 1) - 1
    T_hi = getattr(block, "_t_intercool_hot_C", None)
    T_suc = getattr(block, "_t_intercool_cold_C", None)
    if q <= 0 or n < 1 or T_hi is None or T_suc is None:
        return None
    t_lo, t_hi_u = ep.UTILITIES[INTERCOOLER_UTILITY]["T_range"]
    T_ci, T_co = t_lo, min(t_lo + 15.0, t_hi_u)
    T_ho = max(float(T_suc), t_lo + ep.MIN_APPROACH_CW_K)
    out = dict(n=n, Q_kW=q, Q_each_kW=q / n, T_hot_in_C=float(T_hi),
               T_hot_out_C=T_ho, utility=INTERCOOLER_UTILITY,
               U=None, dTlm=None, area_m2=None, warning="")
    lmtd, w = hxr.compute_lmtd_real(float(T_hi), T_ho, T_ci, T_co)
    if lmtd is None or lmtd <= 0:
        out["warning"] = w or "ΔT_lm no positivo"
        return out
    U = hxr.u_typical_by_service("gas", "liquid")
    out.update(U=U, dTlm=lmtd,
               area_m2=max(out["Q_each_kW"] * 1000.0 / (U * lmtd), 0.5))
    return out


def size_heat_exchanger(block, fs):
    """A = |Q| / (U · F · ΔT_lm).  Q de block.duty [kW], devuelve
    (A_m², diagnostics).

    Cálculo riguroso (heat_exchanger_rigorous):
      · cross-exchange → ΔT_lm real de las 4 T + factor F (Bowman 1940)
        + U por servicio (Perry 11-3 / Sinnott 19.1).
      · HX simple      → ΔT_lm proceso vs T de la utility (T_range).
    Fallback a U_TYPICAL/DTLM_TYPICAL si faltan datos (con warning).

    Overrides del bloque (U_override / dtlm_override > 0) siempre ganan.

    diagnostics = {U_used, dTlm, F, cross_check, warnings}.
    """
    diag = {"U_used": None, "dTlm": None, "F": 1.0,
            "cross_check": None, "warnings": [],
            "T_h_in": None, "T_h_out": None, "T_c_in": None, "T_c_out": None,
            "approach": None, "dT_min": 10.0, "data_source": None,
            "n_shell": 1, "n_tube": 2, "service": None}
    # Los WHB dedicados (Sinnott) se dimensionan por caudal de vapor [kg/h],
    # no por área — los maneja size_whb.  Acá NO computamos área para ellos,
    # pero sí poblamos el diag térmico (ΔT_lm, approach, T's) para la UI.
    if block.eq_type in WHB_STEAM_SIZED:
        diag["cross_check"] = "WHB (dimensionado por caudal de vapor, ver size_whb)"
        try:
            rig = _rigorous_lmtd_simple(fs, block, diag)
            if rig is not None:
                diag["U_used"], diag["dTlm"], diag["F"] = rig
        except Exception:
            pass
        return None, diag
    Q = abs(float(block.duty or 0.0))
    if Q <= 0:
        return None, diag

    U_user  = getattr(block, "U_override",    None)
    dT_user = getattr(block, "dtlm_override", None)

    rig = None
    try:
        import flowsheet_solver as _fsv
        if _fsv.is_cross_exchange(fs, block):
            rig = _rigorous_lmtd_cross(fs, block, diag)
        else:
            rig = _rigorous_lmtd_simple(fs, block, diag)
    except Exception as e:               # nunca romper el sizing por esto
        diag["warnings"].append(f"cálculo riguroso falló ({e!r})")
        rig = None

    if (rig is None and not (dT_user is not None and dT_user > 0)
            and any("cruce térmico" in w for w in diag["warnings"])):
        # Cruce térmico entre el proceso y su servicio: ΔT_lm indefinido.
        # Antes se caía a la tabla (ΔT_lm = 40 K inventado) y el estado
        # quedaba ok; ahora no se dimensiona y el solver lo avisa en
        # hx_warnings (_check_heat_exchangers).
        diag["warnings"].append(
            "cruce térmico con el servicio: no se dimensiona el área "
            "(ΔT_lm indefinido; elegir otro servicio o fijar dtlm_override)")
        diag["data_source"] = "thermal_cross"
        return None, diag

    if rig is not None:
        U, dT, F = rig
    else:
        diag["warnings"].append(
            "fallback: U/ΔT_lm de tabla (datos insuficientes para "
            "cálculo riguroso)")
        diag["data_source"] = "hardcoded_fallback"
        U = U_TYPICAL.get(block.eq_type, U_DEFAULT)
        dT = DTLM_TYPICAL.get(block.eq_type, DTLM_DEFAULT)
        F = 1.0

    # overrides del usuario tienen precedencia absoluta
    if U_user is not None and U_user > 0:
        U = U_user
    if dT_user is not None and dT_user > 0:
        dT = dT_user

    # Pr informativo del lado proceso (capa 8 de thermo_db, ciclo 4
    # C.1): cp·μ/k de la mezcla líquida de entrada.  NO toca U — la U
    # sigue saliendo del servicio/catálogo (decisión documentada en
    # CASOS_LIBRO.md §Frente 4); es evidencia didáctica para el
    # inspector, y queda None si la capa está despoblada.
    try:
        import thermo_db as _td
        _, _, proc_in, _ = _process_streams(fs, block)
        if proc_in:
            s0 = proc_in[0]
            if (s0.phase or "liquid").lower() == "liquid":
                comp = (s0.composition
                        or ({s0.main_component: 1.0}
                            if s0.main_component else {}))
                diag["Pr_process"] = _td.prandtl_liq(
                    comp, float(s0.temperature or 25.0))
    except Exception:
        pass

    diag["U_used"], diag["dTlm"], diag["F"] = U, dT, F
    A = Q * 1000.0 / (U * F * dT)        # Q en kW → W
    return max(A, 0.5), diag


def size_fired_heater(block, fs) -> Optional[float]:
    """S = duty térmico [kW] directo (Turton usa Q como sizing param)."""
    Q = abs(float(block.duty or 0.0))
    if Q <= 0:
        return None
    return max(Q, 1000.0)


def size_reactor(block, fs) -> Optional[float]:
    """V = m_in/ρ · τ.  Si block.reactor_volume_L declarado, usar."""
    if getattr(block, "reactor_volume_L", 0) > 0:
        return float(block.reactor_volume_L) / 1000.0
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    if not ins:
        return None
    m_yr = sum(s.mass_flow for s in ins)
    if m_yr <= 0:
        return None
    m_s = _flow_kg_s(m_yr)
    rho = _rho_estimate(ins[0],
                          T_K=getattr(block, "T_op_K", 0) or None,
                          P_bar=getattr(block, "P_op_bar", 0) or None)
    tau = TAU_REACTOR.get(block.eq_type, TAU_REACTOR_DEFAULT)
    V = m_s / rho * tau
    return max(V, 0.1)


def size_pump(block, fs) -> Optional[float]:
    """Delega a equipment_design.design_pump_for_block (§4.1).
    Una sola fuente de verdad para hidráulica de bombas.  Devuelve
    potencia eléctrica [kW]."""
    res = ed.design_pump_for_block(block, fs)
    if res is None:
        return None
    W = res.get("W_elec_kW") or res.get("W_shaft_kW")
    if W is None or W <= 0:
        return None
    return max(W, 1.0)


def size_compressor(block, fs) -> Optional[float]:
    """Delega a equipment_design.design_compressor_for_block (§4.1).
    Una sola fuente de verdad para isentrópica de compresores.
    Devuelve potencia real al eje [kW]."""
    res = ed.design_compressor_for_block(block, fs)
    if res is None:
        return None
    W = res.get("W_act_kW")
    if W is None or W <= 0:
        return None
    return max(W, 5.0)


def size_turbine(block, fs) -> Optional[float]:
    """Turbina/expansor: S = |W| generada [kW] (Turton A.1, fluid power).

    El duty lo computa el solver con la MISMA expansión isentrópica que
    la convención histórica "compresor con P_out < P_in = turbina"
    (_propagate_T_compressor_isentropic, rama TURBINA): duty < 0 = genera.
    Aquí solo se toma el valor absoluto como parámetro de costeo."""
    duty = getattr(block, "duty", 0.0) or 0.0
    W = abs(duty)
    if W <= 0:
        return None
    return max(W, 70.0)     # piso = S_min de steam turbine (Turton)


def size_tower(block, fs) -> Optional[float]:
    """V = π·D²/4 · H para columnas de destilación.

    Souders-Brown (Perry 8ª §14, Walas §13.1):

        v_max = K · sqrt( (ρ_L − ρ_V) / ρ_V )    [m/s]

    Con K en m/s.  Defaults canónicos en econ_defaults.COLUMN_DEFAULTS:
        K_SB           0.06 m/s  (24" tray spacing, sin foaming severo)
        tray_spacing   0.6 m     (24")
        head_height    3.0 m     (sumidero + cabezal)
        tray_eff       1.0       (asume N_real = N_teorico)
        HETP           0.5 m     (random packing; estructurado ~0.3)

    Precedencia por parámetro:
        1. block.{tray_spacing_m, K_souders_brown, ...} si > 0
        2. econ_defaults.COLUMN_DEFAULTS[*]
        3. fallback hardcoded conservador

    Si block.packing_type ∈ {'random','structured'}, la altura por
    etapa se calcula con HETP_m en lugar de tray_spacing_m, y
    N_real = N_teorico (no se aplica tray_efficiency).
    """
    # Defaults canónicos centralizados
    try:
        import econ_defaults as _ed
        defaults = _ed.get_column_defaults()
    except Exception:
        defaults = {"K_souders_brown": 0.06, "tray_spacing_m": 0.6,
                     "column_head_height_m": 3.0, "tray_efficiency": 1.0,
                     "HETP_m": 0.5}
    def _pick(attr, key):
        v = getattr(block, attr, None)
        return v if (v is not None and v > 0) else defaults[key]
    K_SB        = _pick("K_souders_brown",      "K_souders_brown")
    tray_space  = _pick("tray_spacing_m",       "tray_spacing_m")
    head        = _pick("column_head_height_m", "column_head_height_m")
    tray_eff    = _pick("tray_efficiency",      "tray_efficiency")
    HETP        = _pick("HETP_m",               "HETP_m")

    # N teóricas: del solver FUG (column_N) o declarado por el user.
    N_th = (getattr(block, "_column_N", 0)
            or getattr(block, "column_N_stages", 0) or 10)
    # Convertir a N reales según tipo de columna.
    packing_type = (getattr(block, "packing_type", "") or "").lower()
    if packing_type in ("random", "structured"):
        # Empacada: H = N_teorico · HETP + head (tray_eff ignorada,
        # HETP ya incorpora la eficiencia del relleno).
        H = N_th * HETP + head
    else:
        # Platos: N_real = N_teorico / tray_eff (eff < 1 → más platos
        # reales que teóricos para alcanzar la separación).
        N_real = N_th / max(tray_eff, 1e-3)
        H = N_real * tray_space + head
    # Vapor flow (preferir corriente declarada vapor/gas)
    vap = next((s for s in fs.streams.values()
                if s.dst == block.id
                and any(k in (s.phase or "").lower()
                          for k in ("vap", "gas"))), None)
    if vap is None:
        feeds = [s for s in fs.streams.values() if s.dst == block.id]
        if not feeds:
            return None
        vap = feeds[0]
    m_s = _flow_kg_s(vap.mass_flow)
    # ρ_V con MW real (§4.3).  Forzamos fase gas en _rho_estimate.
    T_vap = (vap.temperature or 25.0) + 273.15
    P_vap = getattr(vap, "pressure_bar", 1.0) or 1.0
    M_vap = _mw_avg_kg_per_mol(vap)
    rho_v = P_vap * 1e5 * M_vap / (8.314 * max(T_vap, 100))
    # ρ_L: si tenemos stream líquido (bottoms o reflux), tomarlo; si no, 800.
    liq = next((s for s in fs.streams.values()
                if s.src == block.id
                and "liq" in (s.phase or "").lower()), None)
    rho_l = _rho_estimate(liq) if liq is not None else RHO_LIQUID_DEFAULT
    if m_s <= 0 or rho_v <= 0 or rho_l <= rho_v:
        D = 1.0
    else:
        Q_v = m_s / rho_v          # m³/s
        v_max = K_SB * math.sqrt((rho_l - rho_v) / rho_v)
        D = math.sqrt(4 * Q_v / (math.pi * v_max))
        D = max(D, 0.3)
    V = math.pi * D**2 / 4 * H
    return max(V, 0.5)


def size_vessel(block, fs) -> Optional[float]:
    """V = m_in/ρ · τ_separator (5 min default)."""
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    if not ins:
        return None
    m_s = _flow_kg_s(sum(s.mass_flow for s in ins))
    if m_s <= 0:
        return None
    rho = _rho_estimate(ins[0],
                          T_K=getattr(block, "flash_T_K", None),
                          P_bar=getattr(block, "flash_P_bar", None))
    V = m_s / rho * TAU_VESSEL_DEFAULT
    return max(V, 0.5)


STORAGE_TANK_DAYS = 1        # day-tank: buffer corto de 1 día (entrega/
                            # despacho frecuente), no 7 días (mega-tanque).


def size_storage_tank(block, fs) -> Optional[float]:
    """V = caudal · STORAGE_TANK_DAYS / ρ — day-tank (buffer corto).

    Usa _rho_estimate(stream) para detectar gas vs líquido en lugar de
    asumir siempre RHO_LIQUID_DEFAULT. Esto corrige el sub-sizing 400x
    de tanques de gas comprimido (e.g., H₂ a 25 bar tiene ρ≈2 kg/m³,
    no 800).
    """
    streams = [s for s in fs.streams.values()
                if s.src == block.id or s.dst == block.id]
    if not streams:
        return None
    # Tomar el stream con mayor flow para dimensionar
    stream_ref = max(streams, key=lambda s: s.mass_flow)
    if stream_ref.mass_flow <= 0:
        return None
    m_s = _flow_kg_s(stream_ref.mass_flow)
    rho = _rho_estimate(stream_ref)
    tau = STORAGE_TANK_DAYS * 86400
    V = m_s / rho * tau
    return max(V, 10.0)


def size_crystallizer(block, fs) -> Optional[float]:
    """V = m_in/ρ · τ_crystallizer (2 h).  Como size_vessel pero con el
    tiempo de residencia largo propio de un cristalizador (retención de
    magma para que crezca el cristal), no los 5 min de un separador."""
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    if not ins:
        return None
    m_s = _flow_kg_s(sum(s.mass_flow for s in ins))
    if m_s <= 0:
        return None
    rho = _rho_estimate(ins[0])
    V = m_s / rho * TAU_CRYSTALLIZER
    return max(V, 0.5)


def size_filter(block, fs) -> Optional[float]:
    """A [m²] = caudal volumétrico de slurry / flux del filtro de banda.

    El S de un filtro de banda es el ÁREA de filtración, que se dimensiona
    por el caudal de slurry a procesar y un flux típico (m³/m²·h), no por
    duty ni volumen.  Antes no tenía sizer → un filtro desbloqueado quedaba
    en S=0 (costo nulo)."""
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    if not ins:
        return None
    m_s = _flow_kg_s(sum(s.mass_flow for s in ins))
    if m_s <= 0:
        return None
    rho = _rho_estimate(ins[0])
    Q_m3_h = (m_s / rho) * 3600.0            # caudal volumétrico [m³/h]
    A = Q_m3_h / FILTER_BELT_FLUX_M3_M2_H
    return max(A, 1.0)


TAU_MIXER_S = 30.0      # tiempo de residencia de un mezclador estático [s]


def size_mixer_splitter(block, fs) -> Optional[float]:
    """Dimensiona mixers y splitters según su base de costo Turton, que varía
    por eq_type: 'Flow' (kg/s del feed, p.ej. flow divider) o 'Volume' (m³,
    Q·τ con τ corto de mezclador en línea).  La categoría 'Mixers / splitters'
    tenía correlación de costo (K1) pero NINGÚN sizer → un mixer/splitter
    standalone quedaba en S=0 (costo nulo).  Los ejemplos existentes no lo
    notaban porque modelan el split con splitter_active sobre un vessel real."""
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    if not ins:
        return None
    m_s = _flow_kg_s(sum(s.mass_flow for s in ins))
    if m_s <= 0:
        return None
    spec = ec.EQUIPMENT_DATA.get(block.eq_type, {})
    s_param = (spec.get("S_param") or "").lower()
    if s_param == "flow":
        return max(m_s, 0.1)                       # kg/s
    # base Volume: Q[m³/s]·τ  (mezclador en línea, retención corta)
    rho = _rho_estimate(ins[0])
    if rho <= 0:
        return None
    return max((m_s / rho) * TAU_MIXER_S, 0.05)    # m³


# Agitador mecánico (Mixer — impeller): S = potencia del impulsor [kW].
#   P = (P/V típico) · V,  V = Q·τ del tanque de mezcla.
# P/V (Walas, Chemical Process Equipment §10; Sinnott & Towler §10):
#   suave 0.1-0.3 · vigorosa 0.5-1.0 · dispersión/reacción 1.5-2.0 kW/m³.
AGITATOR_KW_PER_M3 = 0.5    # agitación vigorosa media (default honesto)
AGITATOR_TAU_S = 600.0      # tanque de mezcla ~10 min de residencia


def size_agitator(block, fs) -> Optional[float]:
    """Mixer — impeller: potencia del impulsor [kW] desde el volumen del
    tanque (Q·τ) por la regla P/V de Walas.  A diferencia del resto de la
    categoría 'Mixers / splitters' (volumen o flujo), su base Turton es
    Power — por eso vive en SIZER_BY_EQTYPE."""
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    if not ins:
        return None
    m_s = _flow_kg_s(sum(s.mass_flow for s in ins))
    if m_s <= 0:
        return None
    rho = _rho_estimate(ins[0])
    if rho <= 0:
        return None
    V_m3 = (m_s / rho) * AGITATOR_TAU_S
    return max(V_m3 * AGITATOR_KW_PER_M3, 5.0)     # kW; piso = S_min Turton


TAU_CENTRIFUGE_S = 60.0     # residencia en el bowl de una centrífuga [s]


def size_centrifuge(block, fs) -> Optional[float]:
    """Centrífuga (disc-stack / decanter).  Despacha por la base de costo:
    'Volume' (m³ del bowl = Q·τ) o 'Flow' (m³/h de alimentación).  La
    categoría 'Solids / sep.' no está en SIZER_BY_CAT y estos eq_types no
    tenían sizer → S=0 (costo nulo)."""
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    if not ins:
        return None
    feed = max(ins, key=lambda s: s.mass_flow or 0.0)
    m_s = _flow_kg_s(feed.mass_flow or 0.0)
    if m_s <= 0:
        return None
    rho = _rho_estimate(feed)
    if rho <= 0:
        return None
    Q_m3_s = m_s / rho
    spec = ec.EQUIPMENT_DATA.get(block.eq_type, {})
    if (spec.get("S_param") or "").lower() == "flow":
        return max(Q_m3_s * 3600.0, 1.0)          # m³/h
    return max(Q_m3_s * TAU_CENTRIFUGE_S, 0.05)   # m³ (bowl)


def size_cooling_tower(block, fs) -> Optional[float]:
    """Cooling tower (Utilities).  S = carga de enfriamiento en MW = |duty|/
    1000 (duty en kW).  Si el bloque no trae duty, se estima del ΔT del agua
    (m·Cp·ΔT).  La categoría 'Utilities' no tiene sizer → S=0 (costo nulo)."""
    duty_kW = abs(float(getattr(block, "duty", 0.0) or 0.0))
    if duty_kW <= 0:
        ins = [s for s in fs.streams.values() if s.dst == block.id]
        outs = [s for s in fs.streams.values() if s.src == block.id]
        if ins and outs:
            feed = max(ins, key=lambda s: s.mass_flow or 0.0)
            cold = max(outs, key=lambda s: s.mass_flow or 0.0)
            m_s = _flow_kg_s(feed.mass_flow or 0.0)
            dT = abs((feed.temperature or 0.0) - (cold.temperature or 0.0))
            duty_kW = m_s * 4.18 * dT              # agua Cp≈4.18 kJ/kg·K
    if duty_kW <= 0:
        return None
    return max(duty_kW / 1000.0, 1.0)             # MW


def size_cyclone(block, fs) -> Optional[float]:
    """S [m³/s] = caudal volumétrico de gas de entrada (Turton usa Flow en
    m³/s para el ciclón gas/sólido).  El gas es la fase carrier del feed;
    su densidad se estima con gas ideal (P·M/RT).  Antes no tenía sizer → un
    ciclón desbloqueado quedaba en S=0 (costo nulo)."""
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    if not ins:
        return None
    feed = max(ins, key=lambda s: s.mass_flow or 0.0)
    m_s = _flow_kg_s(feed.mass_flow or 0.0)
    if m_s <= 0:
        return None
    rho = _rho_estimate(feed)                 # gas ideal si phase gas/vapor
    if rho <= 0:
        return None
    return max(m_s / rho, 0.1)                # m³/s


def size_fan(block, fs) -> Optional[float]:
    """S [m³/s] = caudal volumétrico de gas (Fans / blowers usan Fluid flow
    en m³/s).  Densidad por gas ideal.  La categoría no tenía sizer → S=0."""
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    outs = [s for s in fs.streams.values() if s.src == block.id]
    ref = (ins or outs)
    if not ref:
        return None
    feed = max(ref, key=lambda s: s.mass_flow or 0.0)
    m_s = _flow_kg_s(feed.mass_flow or 0.0)
    if m_s <= 0:
        return None
    rho = _rho_estimate(feed)
    if rho <= 0:
        return None
    return max(m_s / rho, 0.1)                     # m³/s


def size_valve(block, fs) -> Optional[float]:
    """S [m³/h] = caudal volumétrico de la corriente (Valves: Flow/Capacity
    en m³/h).  Los eq_types de válvula no tenían sizer → S=0 (costo nulo)."""
    streams = [s for s in fs.streams.values()
               if s.dst == block.id or s.src == block.id]
    if not streams:
        return None
    ref = max(streams, key=lambda s: s.mass_flow or 0.0)
    m_s = _flow_kg_s(ref.mass_flow or 0.0)
    if m_s <= 0:
        return None
    rho = _rho_estimate(ref)
    if rho <= 0:
        return None
    return max((m_s / rho) * 3600.0, 1.0)          # m³/h


def size_boiler_steam(block, fs) -> Optional[float]:
    """S [kg/s] = |duty| / Δh — caudal de vapor generado por una caldera
    pirotubular/acuotubular (Boiler — fire/water tube, S=Steam output kg/s).
    Estos eq_types no tenían sizer → una caldera desbloqueada quedaba en S=0.

    Δh por IAPWS-IF97 (A2.6, antes 2100 kJ/kg fijo): h del vapor de salida
    menos h del agua de alimentación, de las corrientes reales del bloque
    con la h del solver; sin ellas, supuesto explícito con aviso
    (``steam_utilities.boiler_steam_state``).  El origen y el aviso quedan
    en ``block._boiler_steam_diagnostics``."""
    import equipment_ports as ep
    import steam_utilities as su
    Q_kW = abs(float(getattr(block, "duty", 0.0) or 0.0))
    if Q_kW <= 0:
        return None
    T_avg = block_avg_temperature_safe(fs, block)
    try:
        util_key = ep.resolve_heat_source(block, T_avg, fs)
    except Exception:
        util_key = ""
    if (util_key == "fuel_gas" and block.eq_type in ep.BOILER_EQ_TYPES
            and not getattr(block, "heat_source", "")):
        # La caldera paga combustible (autoselect → fuel_gas), pero el
        # nivel de vapor supuesto cuando no hay corrientes sigue eligiéndose
        # por la T media, como antes del arreglo del cobro de vapor.
        util_key = ep.autoselect_heat_source("", Q_kW, T_avg)
    st = su.boiler_steam_state(block, fs, util_key)
    if st is None or not st["delta_h"] or st["delta_h"] <= 0:
        return None
    S = Q_kW / st["delta_h"]
    block._boiler_steam_diagnostics = dict(st, steam_kg_s=S)
    if st["aviso"]:
        import warnings
        warnings.warn(f"{block.name}: {st['aviso']}", UserWarning, stacklevel=2)
    return max(S, 0.1)                              # kg/s


def block_avg_temperature_safe(fs, block) -> float:
    """T media de las corrientes del bloque (°C); 25 °C sin corrientes."""
    Ts = [s.temperature for s in fs.streams.values()
          if (s.src == block.id or s.dst == block.id)
          and not getattr(s, "auto_aux", False)
          and s.temperature is not None]
    return sum(Ts) / len(Ts) if Ts else 25.0


def size_evaporator(block, fs) -> Optional[float]:
    """A = |Q| / (U·ΔT_lm).  Mismo patrón que size_heat_exchanger,
    permite override por bloque y catálogo por tipo."""
    Q = abs(float(block.duty or 0.0))
    if Q <= 0:
        return None
    U_user  = getattr(block, "U_override",    None)
    dT_user = getattr(block, "dtlm_override", None)
    U  = (U_user  if (U_user  is not None and U_user  > 0)
          else U_TYPICAL.get(block.eq_type, 1500))
    dT = (dT_user if (dT_user is not None and dT_user > 0)
          else DTLM_TYPICAL.get(block.eq_type, 20.0))
    A = Q * 1000.0 / (U * dT)
    return max(A, 1.0)


# Clases WHB dedicadas (Sinnott): el parámetro de tamaño S es el caudal de
# vapor generado [kg/h], no área — se dimensionan con size_whb, no con
# size_heat_exchanger.  (El kettle reboiler NO está acá: su S sigue siendo
# área m² y usa el sizer de HX normal.)
WHB_STEAM_SIZED = (
    "Heat exch. — WHB packaged",
    "Heat exch. — WHB field erected",
)


def size_whb(block, fs) -> Optional[float]:
    """Dimensiona un waste-heat boiler por el caudal de vapor que genera.

        S [kg/h] = |Q [kW]| · 3600 / ΔH_vap [kJ/kg] · η_gen

    η sale de la utility de generación elegida (bfw_to_steam_*); ΔH_vap
    es IF97 a p_sat(T_sat) de esa utility con la h del solver (A2.6, antes
    1700/2000/2200 fijos; supuesto: BFW saturado, ver steam_utilities).
    Si el bloque no resuelve a una utility de generación, devuelve None.

    GUARD DE SUB-ESCALA: si el caudal calculado cae por debajo del S_min
    de la correlación Sinnott del eq_type, emite un UserWarning y persiste
    diagnostics en block._whb_diagnostics (con scale_mismatch=True si la
    diferencia es >5×), devolviendo S clampeado al floor.  Esto evita
    extrapolar silenciosamente la correlación Sinnott fuera de su rango.
    """
    import equipment_ports as ep
    Q_kW = abs(float(block.duty or 0.0))
    if Q_kW <= 0:
        return None
    _, _, proc_in, proc_out = _process_streams(fs, block)
    proc_T = [s.temperature for s in (proc_in + proc_out)]
    T_avg = (sum(proc_T) / len(proc_T)) if proc_T else 200.0
    heat_src = ep.resolve_heat_source(block, T_avg, fs)
    util = ep.UTILITIES.get(heat_src)
    if not util or util.get("type") != "generation":
        return None
    import steam_utilities as su
    dh_vap = su.steam_utility_delta_h(util)
    eff    = util.get("efficiency", 0.85)
    S_real = Q_kW * 3600.0 / dh_vap * eff

    spec  = ec.EQUIPMENT_DATA.get(block.eq_type, {})
    S_min = float(spec.get("S_min", 0.0) or 0.0)
    diag = {"steam_rate_kg_h": S_real, "S_min": S_min,
            "scale_mismatch": False, "warning": "",
            "delta_h_kJ_kg": dh_vap,
            "p_bar_a": su.utility_pressure_bar_a(util)}
    if S_min > 0 and S_real < S_min:
        diag["scale_mismatch"] = (S_real * 5.0 < S_min)
        diag["warning"] = (
            f"WHB sub-escala: steam_rate={S_real:.0f} kg/h < "
            f"S_min={S_min:.0f} kg/h.  Considerá usar "
            f"'Heat exch. — kettle reboiler' o 'Heat exch. — fixed tube' "
            f"para esta escala.")
        import warnings
        warnings.warn(diag["warning"], UserWarning, stacklevel=2)
        block._whb_diagnostics = diag
        return S_min                      # clamp al floor de la correlación
    block._whb_diagnostics = diag
    return S_real


def autoselect_whb_subtype(steam_kg_per_h):
    """Elige variante Packaged vs Field erected según producción de vapor.
    Regla simple: ≤50 000 kg/h → Packaged, >50 000 → Field erected.
    Función auxiliar exportable (todavía NO cableada a la UI ni a
    autoselect_heat_source)."""
    return ("Heat exch. — WHB packaged" if steam_kg_per_h <= 50_000
            else "Heat exch. — WHB field erected")


# ─────────────────────────────────────────────────────────────
# Dispatch + función pública
# ─────────────────────────────────────────────────────────────

SIZER_BY_CAT = {
    "Heat exchangers":   size_heat_exchanger,
    "Fired heaters":     size_fired_heater,
    "Reactors":          size_reactor,
    "Pumps":             size_pump,
    "Compressors":       size_compressor,
    "Turbines":          size_turbine,
    "Vessels":           size_vessel,
    "Towers":            size_tower,
    "Storage":           size_storage_tank,
    "Evaporators":       size_evaporator,
    "Mixers / splitters": size_mixer_splitter,
    "Fans / blowers":    size_fan,
    "Valves":            size_valve,
}

# Sizers específicos por eq_type — tienen prioridad sobre SIZER_BY_CAT.
# Los WHB son categoría "Heat exchangers" pero su S es caudal de vapor
# [kg/h], no área, así que usan size_whb (no size_heat_exchanger).
#
# Los equipos de "Solids / sep." (evaporador, dryer, crystallizer) NO tienen
# su categoría en SIZER_BY_CAT, pero su S es un parámetro que un sizer
# existente ya sabe calcular: área de transferencia (Q/U·ΔT → size_evaporator)
# para evaporador y dryer, volumen por tiempo de residencia (size_vessel)
# para el crystallizer.  Reconectarlos acá evita que un evaporador
# desbloqueado quede en S=0 (costo nulo → ISBL colapsado; caso sugar).
# El filtro de banda (S = área de filtración desde caudal de slurry) no
# tiene sizer aplicable → se deja sin dimensionar (lo reporta el warning
# de bloque sin costo).
SIZER_BY_EQTYPE = {
    "Mixer — impeller":               size_agitator,
    "Heat exch. — WHB packaged":      size_whb,
    "Heat exch. — WHB field erected": size_whb,
    "Evaporator — vertical":          size_evaporator,
    "Dryer — drum":                   size_evaporator,
    "Crystallizer":                   size_crystallizer,
    "Filter — belt":                  size_filter,
    "Cyclone — gas/solid":            size_cyclone,
    "Centrifuge — disc stack":        size_centrifuge,
    "Centrifuge — decanter":          size_centrifuge,
    "Cooling tower — induced draft":  size_cooling_tower,
    "Cooling tower — natural draft":  size_cooling_tower,
    "Boiler — fire tube":             size_boiler_steam,
    "Boiler — water tube":            size_boiler_steam,
}


def auto_size_blocks(fs, only_if_unset=False) -> List[Tuple[str, float, float, str, str]]:
    """Recorre fs.blocks y actualiza b.S desde las condiciones de
    operación (duty, mass_flow, ΔP, T_op, P_op).

    Args:
        only_if_unset: si True, solo updates blocks fuera de rango
                       Turton o con S=0.  Si False, sobreescribe siempre.

    Returns:
        Lista de tuples (block_name, S_old, S_new, unit, reason) para log.
    """
    results = []
    for b in fs.blocks.values():
        spec = ec.EQUIPMENT_DATA.get(b.eq_type, {})
        cat  = spec.get("categoria", "")
        # eq_type específico (ej. WHB → size_whb) tiene prioridad sobre cat.
        sizer = SIZER_BY_EQTYPE.get(b.eq_type) or SIZER_BY_CAT.get(cat)
        if sizer is None:
            continue
        try:
            S_new = sizer(b, fs)
        except Exception:
            S_new = None
        # size_heat_exchanger devuelve (A, diagnostics); el resto float.
        diag = None
        if isinstance(S_new, tuple):
            S_new, diag = S_new
            b._hx_diagnostics = diag      # inspeccionable desde la UI
        if S_new is None or S_new <= 0:
            continue
        S_old = float(b.S)
        if only_if_unset:
            S_min = spec.get("S_min", 0)
            S_max = spec.get("S_max", float("inf"))
            if S_min <= S_old <= S_max:
                continue
        # Clamp al rango Turton para que no caiga "fuera_rango"
        S_min = spec.get("S_min", 0)
        S_max = spec.get("S_max", float("inf"))
        if S_new < S_min:
            reason = f"computed {S_new:.2f}, clamped al S_min"
            S_new = S_min
        elif S_new > S_max:
            reason = f"computed {S_new:.2f}, clamped al S_max"
            S_new = S_max
        else:
            reason = "in range"
        if diag is not None and (diag.get("U_used") or diag.get("warnings")):
            extra = (f" [U={diag['U_used']:.0f} ΔTlm={diag['dTlm']:.1f} "
                     f"F={diag['F']:.2f}]") if diag.get("U_used") else ""
            if diag.get("warnings"):
                extra += " ⚠ " + "; ".join(diag["warnings"][:2])
            reason += extra
        b.S = S_new
        results.append((b.name, S_old, S_new, spec.get("S_unit", ""),
                          reason))
    return results


def format_sizing_log(results) -> str:
    """Format el log para mostrar en dialog/consola."""
    if not results:
        return "Auto-sizing: no se actualizó ningún bloque."
    out = [f"Auto-sizing: {len(results)} bloque(s) actualizados\n"]
    out.append(f"  {'Block':10} {'Old':>10} {'→':>3} {'New':>10}  Unit   Notes")
    out.append("  " + "─" * 60)
    for name, s_old, s_new, unit, reason in results:
        out.append(f"  {name:10} {s_old:>10.2f} {'→':>3} {s_new:>10.2f}  "
                    f"{unit:6} {reason}")
    return "\n".join(out)

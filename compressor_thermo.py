"""Compressor/expander calculation with the stream caloric model.

The reversible state solves integral(Cp(T)/T dT) = R_specific ln(P2/P1).
Isentropic efficiency acts on enthalpy differences, not temperature ratios.
Ideal gas unless the Peng-Robinson residual of the stream model applies
(D1: vapor of any stream that is not pure water and has PR constants, at
any pressure): then each stage adds S^R and H^R of PR
(``_real_gas_machine``).
Internal interstage cooling and motor/mechanical losses are explicit duties.
"""
import copy
import math

from scipy.integrate import quad
from scipy.optimize import brentq

from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
from stream_enthalpy import _resolve_cp, stream_enthalpy_kW, temperature_for_enthalpy


def mixture_molecular_weight(composition):
    """Return kg/kmol from mass fractions: 1/M = sum(w_i/M_i)."""
    import thermo_db
    import components
    moles, total = 0.0, 0.0
    for name, fraction in composition.items():
        if fraction <= 0:
            continue
        component = thermo_db.get(name) or components.get(name)
        mw = getattr(component, "mw", 0.0)
        if not mw or not math.isfinite(mw) or mw <= 0:
            return None
        moles += fraction / mw
        total += fraction
    return total / moles if moles > 0 else None


# Tipos de compresor sin enfriamiento entre secciones.  Un compresor axial
# comprime en una sola carcasa adiabática: sus 5 a 20 escalonamientos de
# álabes no llevan interenfriador (Saravanamuttoo, Rogers, Cohen y
# Straznicky, *Gas Turbine Theory*, cap. 5: el ejemplo de diseño lleva el
# aire de 288 a 452,5 K con relación 4,15 en siete escalonamientos, sin
# enfriar).  Partirlo en «etapas» con interenfriado a T de succión, como a
# un centrífugo o alternativo de varias etapas, bajaría la T de descarga e
# inventaría un calor rechazado que la máquina no tiene.
UNCOOLED_COMPRESSOR_TYPES = ("Compressor — axial",)


def max_ratio_per_stage_for(eq_type, default=4.0):
    """Relación máxima por sección enfriada según el tipo de equipo."""
    return math.inf if eq_type in UNCOOLED_COMPRESSOR_TYPES else default


def gas_machine_for_stream(feed, pressure_out_bar, efficiency=0.75,
                           mechanical_efficiency=0.95, max_ratio_per_stage=4.0):
    """Return thermal/electrical design without mutating the feed.

Positive W_act is electricity consumed, negative is electricity generated.
Q_intercool and Q_mechanical_loss are positive heat rejected. Therefore
Hout-Hin = W_act-Q_intercool-Q_mechanical_loss for the complete machine.
"""
    pin, pout = float(feed.pressure_bar), float(pressure_out_bar)
    tin = float(feed.temperature) + 273.15
    eta, eta_m = float(efficiency), float(mechanical_efficiency)
    if (not all(math.isfinite(x) for x in (pin, pout, tin, eta, eta_m))
            or min(pin, pout, tin) <= 0 or not 0 < eta <= 1
            or not 0 < eta_m <= 1 or feed.mass_flow <= 0):
        return None
    composition = feed.composition or {feed.main_component: 1.0}
    mw = mixture_molecular_weight(composition)
    if mw is None:
        return None
    if pout < pin:
        import thermo_db
        if all((thermo_db.get(name) is not None
                and thermo_db.get(name).name == "water")
               for name, fraction in composition.items() if fraction > 0):
            from steam_expander import wet_steam_expander
            return wet_steam_expander(feed, pout, eta, eta_m)
    elif pout > pin:
        # Vapor de agua pura: IF97 (A2), coherente con stream_enthalpy.
        from stream_enthalpy import pure_water_fraction
        if pure_water_fraction(feed.composition, feed.main_component) is not None:
            from steam_expander import steam_compressor
            return steam_compressor(feed, pout, eta, eta_m, max_ratio_per_stage)
    probe = copy.copy(feed)
    probe.phase = "gas"
    probe.vapor_fraction = 1.0
    probe.mass_flow = SEC_PER_YEAR / TM_TO_KG  # one kg/s: H[kW] = h[kJ/kg]
    hin = stream_enthalpy_kW(probe)
    if hin is None:
        return None
    ratio = pout / pin
    compressing = ratio >= 1
    stages = (max(1, math.ceil(math.log(ratio) /
                 math.log(max(1.2, max_ratio_per_stage)))) if ratio > 1 else 1)
    stage_ratio = ratio ** (1.0 / stages)
    r_specific = 8.314 / mw
    if _residual_applies(probe, pin, pout):
        return _real_gas_machine(feed, probe, pin, pout, tin, eta, eta_m,
                                 stages, stage_ratio, mw)

    def entropy_residual(tout):
        def cp_over_t(t):
            cp = _resolve_cp(probe, t - 273.15)
            if cp is None or not math.isfinite(cp) or cp <= r_specific:
                raise ValueError("gas Cp unavailable or Cp <= R")
            return cp / t
        return quad(cp_over_t, tin, tout, epsabs=1e-9, epsrel=1e-9)[0] - \
            r_specific * math.log(stage_ratio)

    try:
        if ratio == 1:
            ts = tin
        elif compressing:
            upper = min(max(tin * 1.5, tin + 50), 2273.15)
            while entropy_residual(upper) < 0 and upper < 2273.15:
                upper = min(2273.15, upper * 1.5)
            ts = brentq(entropy_residual, tin, upper, xtol=1e-9)
        else:
            lower = max(1.0, tin / 2)
            while entropy_residual(lower) > 0 and lower > 1.0:
                lower = max(1.0, lower / 2)
            ts = brentq(entropy_residual, lower, tin, xtol=1e-9)
    except (ValueError, OverflowError):
        return None
    probe.temperature = ts - 273.15
    hs = stream_enthalpy_kW(probe)
    if hs is None:
        return None
    dh_s = hs - hin
    dh_stage = dh_s / eta if compressing else eta * dh_s
    tout_c = temperature_for_enthalpy(probe, hin + dh_stage)
    if tout_c is None:
        return None
    mass = feed.mass_flow * TM_TO_KG / SEC_PER_YEAR
    w_gas = mass * dh_stage * stages
    w_actual = w_gas / eta_m if compressing else w_gas * eta_m
    q_mech = w_actual - w_gas
    q_ic = mass * dh_stage * (stages - 1)
    return {
        "ratio": ratio, "ratio_per_stage": stage_ratio,
        "n_stages": stages, "n_stages_rec": stages,
        "W_isen_kW": mass * dh_s * stages, "W_gas_kW": w_gas,
        "W_act_kW": w_actual, "Q_intercool_kW": q_ic,
        "Q_mechanical_loss_kW": q_mech,
        "T_out_K": tout_c + 273.15, "T_out_C": tout_c,
        "T_isen_K": ts, "T_isen_C": ts - 273.15,
        "Q_in_m3_h": mass * 8314 / mw * tin / (pin * 1e5) * 3600,
        "head_kJ_kg": dh_s * stages, "eta_total": eta * eta_m,
        "phase": "gas", "vapor_fraction": 1.0,
        "model": "ideal gas; Cp(T) and enthalpy from stream property model",
    }


def _residual_applies(probe, *pressures):
    """True si la entalpía residual de PR (D1) se aplica en alguna presión."""
    from stream_enthalpy import vapor_residual
    saved = probe.pressure_bar
    try:
        for p in pressures:
            probe.pressure_bar = p
            r = vapor_residual(probe)
            if r is not None and r["status"] == "aplicado":
                return True
        return False
    finally:
        probe.pressure_bar = saved


def _real_gas_machine(feed, probe, pin, pout, tin, eta, eta_m, stages,
                      stage_ratio, mw):
    """Compresor o expansor con propiedades residuales de Peng-Robinson (D1).

    Mismo reparto en etapas e interenfriado a la T de entrada que el caso
    de gas ideal, pero cada etapa se resuelve con la presión de cada
    estado: el estado isentrópico cumple
        integral(Cp_gi/T) − R·ln(p2/p1) + S^R(T2s, p2) − S^R(T1, p1) = 0
    y las entalpías son las de la corriente (``stream_enthalpy``, con su
    H^R). Con H^R las etapas ya no son iguales, así que el trabajo y el
    calor de interenfriado se suman etapa por etapa; el cierre
    H_sal − H_ent = W_gas − Q_interenfriado es exacto por construcción.
    S^R y H^R se aplican enteros a toda presión, igual que en la corriente.
    """
    from stream_enthalpy import vapor_residual
    compressing = pout >= pin
    r_specific = 8.314 / mw
    tin_c = tin - 273.15
    mass = feed.mass_flow * TM_TO_KG / SEC_PER_YEAR

    def state(T_C, p):
        probe.temperature, probe.pressure_bar = T_C, p
        h = stream_enthalpy_kW(probe)
        r = vapor_residual(probe)
        s_r = r["s_kJ_kgK"] if r is not None and r["status"] == "aplicado" else 0.0
        return h, s_r

    def ideal_entropy(t1, t2):
        def cp_over_t(t):
            cp = _resolve_cp(probe, t - 273.15)
            if cp is None or not math.isfinite(cp) or cp <= r_specific:
                raise ValueError("gas Cp unavailable or Cp <= R")
            return cp / t
        return quad(cp_over_t, t1, t2, epsabs=1e-9, epsrel=1e-9)[0]

    try:
        w_isen = w_gas = q_ic = 0.0
        p_stage, t_stage = pin, tin
        h_stage, sr_stage = state(tin_c, pin)
        if h_stage is None:
            return None
        hin = h_stage
        tout_c = ts = tin
        for k in range(stages):
            p_next = pin * stage_ratio ** (k + 1) if k < stages - 1 else pout

            def residual(t2, p1=p_stage, p2=p_next, t1=t_stage, sr1=sr_stage):
                _, sr2 = state(t2 - 273.15, p2)
                return (ideal_entropy(t1, t2) - r_specific * math.log(p2 / p1)
                        + sr2 - sr1)

            if compressing:
                upper = min(max(t_stage * 1.5, t_stage + 50), 2273.15)
                while residual(upper) < 0 and upper < 2273.15:
                    upper = min(2273.15, upper * 1.5)
                ts = brentq(residual, t_stage, upper, xtol=1e-9)
            else:
                lower = max(1.0, t_stage / 2)
                while residual(lower) > 0 and lower > 1.0:
                    lower = max(1.0, lower / 2)
                ts = brentq(residual, lower, t_stage, xtol=1e-9)
            hs, _ = state(ts - 273.15, p_next)
            if hs is None:
                return None
            dh_s = hs - h_stage
            dh = dh_s / eta if compressing else eta * dh_s
            probe.pressure_bar = p_next
            tout_c = temperature_for_enthalpy(probe, h_stage + dh)
            if tout_c is None:
                return None
            w_isen += dh_s
            w_gas += dh
            if k < stages - 1:
                h_cooled, sr_cooled = state(tin_c, p_next)
                if h_cooled is None:
                    return None
                q_ic += h_stage + dh - h_cooled
                p_stage, t_stage, h_stage, sr_stage = p_next, tin, h_cooled, sr_cooled
    except (ValueError, OverflowError):
        return None
    w_gas_kW = mass * w_gas
    w_actual = w_gas_kW / eta_m if compressing else w_gas_kW * eta_m
    probe.temperature, probe.pressure_bar = tin_c, pin
    r_in = vapor_residual(probe)
    z_in = r_in["Z"] if r_in is not None and r_in["status"] == "aplicado" else 1.0
    return {
        "ratio": pout / pin, "ratio_per_stage": stage_ratio,
        "n_stages": stages, "n_stages_rec": stages,
        "W_isen_kW": mass * w_isen, "W_gas_kW": w_gas_kW,
        "W_act_kW": w_actual, "Q_intercool_kW": mass * q_ic,
        "Q_mechanical_loss_kW": w_actual - w_gas_kW,
        "T_out_K": tout_c + 273.15, "T_out_C": tout_c,
        "T_isen_K": ts, "T_isen_C": ts - 273.15,
        "Q_in_m3_h": mass * z_in * 8314 / mw * tin / (pin * 1e5) * 3600,
        "head_kJ_kg": w_isen, "eta_total": eta * eta_m,
        "phase": "gas", "vapor_fraction": 1.0,
        "model": "real gas; ideal-gas Cp(T) plus Peng-Robinson residual H and S",
    }

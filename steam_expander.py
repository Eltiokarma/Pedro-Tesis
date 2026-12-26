"""Máquinas de vapor de agua pura con propiedades IAPWS-IF97 (tarea A2).

Turbina de vapor húmedo (`wet_steam_expander`) y compresor de vapor
(`steam_compressor`) de cribado. La expansión o compresión isentrópica y el
estado de salida se calculan con `steam_tables` (IF97, regiones 1, 2 y 4;
verificado 44/44 contra IAPWS R7-97(2012)).

Base de entalpía: la del solver (`stream_enthalpy`, cero en el líquido a
25 °C). El vapor es h_IF97 − H_REF_IF97 (desfase constante, ver
`stream_enthalpy.water_vapor_enthalpy_if97_kJ_kg`); el líquido de una
mezcla saturada conserva el modelo de Cp del solver. El título de salida se
calcula en esa misma base, de modo que H_salida − H_entrada del solver es
exactamente el trabajo más la pérdida mecánica. Las entropías se informan
referidas al líquido saturado a 25 °C (s_IF97 − s_f,IF97(25 °C)), el mismo
cero del modelo anterior. Región 3 (cerca del punto crítico) y trabajo de
líquido comprimido no se representan: se devuelve None.

`saturation_temperature_C` conserva la curva de Antoine del modelo anterior
(la usa `gate_steam_tables.py` para medir el desvío); la saturación que usan
estas máquinas es la de IF97.

Fuente: IAPWS R7-97(2012), https://iapws.org/technical-guidance/release/IF97-Rev
"""
import math

from scipy.optimize import brentq

import steam_tables as st
import thermo_db
from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
from stream_enthalpy import (if97_reference_kJ_kg, pure_water_fraction,
                             specific_enthalpy_kJ_kg, stream_enthalpy_kW,
                             water_vapor_enthalpy_if97_kJ_kg)

_T0_K = 273.15
_S_REF_KJ_KGK = st.saturation_properties(T_K=298.15)["sf_kJ_kg_K"]


def saturation_temperature_C(pressure_bar):
    """Invert the shared subcritical water saturation curve, or raise."""
    water = thermo_db.get("water")
    if not math.isfinite(pressure_bar) or not 0 < pressure_bar < water.pc_bar:
        raise ValueError("steam pressure must be positive and subcritical")
    return brentq(lambda t: thermo_db.vapor_pressure_bar("water", t) - pressure_bar,
                  .01, water.tc_c - .01, xtol=1e-9)


def _h_liquid_model(T_C):
    h = specific_enthalpy_kJ_kg({"water": 1.0}, T_C, "liquid")
    if h is None:
        raise ValueError("entalpía del líquido no disponible")
    return h


def _h_vapor_model(T_C, p_bar):
    h = water_vapor_enthalpy_if97_kJ_kg(T_C, p_bar)
    if h is None:
        raise ValueError("estado de vapor fuera del dominio IF97")
    return h


def _tsat_C(p_bar):
    return st.saturation_temperature_K(p_bar / 10.0) - _T0_K


def _vapor_state(p_bar, T_C):
    """(s, v) IF97 del vapor con la misma regla que la entalpía de corriente.

    p_ef = min(p, p_sat(T)): por debajo de su saturación a p el vapor se
    evalúa saturado a T (ver stream_enthalpy.water_vapor_enthalpy_if97_kJ_kg).
    """
    T_K = T_C + _T0_K
    if T_K <= st.T_R1_MAX_K and p_bar / 10.0 >= st.saturation_pressure_MPa(T_K):
        sat = st.saturation_properties(T_K=T_K)
        return sat["sg_kJ_kg_K"], sat["vg_m3_kg"]
    state = st.properties_pT(p_bar / 10.0, T_K)
    return state["s_kJ_kg_K"], state["v_m3_kg"]


def wet_steam_expander(feed, pressure_out_bar, efficiency=.75,
                       mechanical_efficiency=.95):
    """Return gas_machine_for_stream-compatible design, or None if unsupported.

    A pure-water vapor inlet must be at or above its IF97 saturation; a wet
    inlet must be at saturation (IF97, or the former Antoine curve within
    0.01 K) and carry a mass vapor fraction in [0,1]. No stream is mutated.
    Negative W_act is electricity generated, as in compressor_thermo (it
    already includes mechanical_efficiency); mechanical loss is positive
    heat rejected, so Hout-Hin = W_act-Q_mechanical_loss.
    """
    try:
        pin, pout = float(feed.pressure_bar), float(pressure_out_bar)
        tin = float(feed.temperature)
        eta, eta_m = float(efficiency), float(mechanical_efficiency)
        if (not all(math.isfinite(v) for v in (pin, pout, tin, eta, eta_m, feed.mass_flow))
                or not 0 < pout < pin or not 0 < eta <= 1
                or not 0 < eta_m <= 1 or feed.mass_flow <= 0):
            return None
        composition = feed.composition or {feed.main_component: 1.0}
        if (not composition or sum(composition.values()) <= 0
                or any(not math.isfinite(w) or w < 0 or
                       (w > 0 and thermo_db.get(name) is not thermo_db.get("water"))
                       for name, w in composition.items())):
            return None
        t1 = _tsat_C(pin)
        phase = (feed.phase or "").lower()
        if phase in ("vapor", "gas"):
            if tin < t1 - .01:
                return None  # a mislabeled subcooled vapor is not steam
            x_in = 1.0
        elif phase in ("two_phase", "2ph", "mixed"):
            x_in = float(feed.vapor_fraction)
            if (not math.isfinite(x_in) or not 0 <= x_in <= 1
                    or min(abs(tin - t1), abs(tin - saturation_temperature_C(pin))) > .01):
                return None
        else:
            return None
        s_in, v_in = _vapor_state(pin, tin)
        if x_in < 1:
            liquid = st.saturation_properties(T_K=tin + _T0_K)
            s_in = liquid["sf_kJ_kg_K"] + x_in * (s_in - liquid["sf_kJ_kg_K"])
            v_in = liquid["vf_m3_kg"] + x_in * (v_in - liquid["vf_m3_kg"])
        hin = stream_enthalpy_kW(feed)
        if hin is None:
            return None
        hin = hin * SEC_PER_YEAR / (feed.mass_flow * TM_TO_KG)
        # Saturation at the outlet pressure, liquid and vapor on the solver basis.
        t2 = _tsat_C(pout)
        sat2 = st.saturation_properties(p_MPa=pout / 10.0)
        sf2, sg2 = sat2["sf_kJ_kg_K"], sat2["sg_kJ_kg_K"]
        hf2, hg2 = _h_liquid_model(t2), _h_vapor_model(t2, pout)
        href = if97_reference_kJ_kg()
        if s_in < sf2:
            return None  # compressed-liquid work needs a pressure-aware model
        if s_in <= sg2:
            xs = (s_in - sf2) / (sg2 - sf2)
            ts, hs = t2, hf2 + xs * (hg2 - hf2)
        else:
            isentropic = st.properties_ps(pout / 10.0, s_in)
            if isentropic["region"] != 2:
                return None
            xs, ts = 1.0, isentropic["T_K"] - _T0_K
            hs = isentropic["h_kJ_kg"] - href
        if hs >= hin:
            return None
        dh_s = hs - hin
        hout = hin + eta * dh_s
        if hout < hf2:
            return None
        if hout <= hg2:
            quality = (hout - hf2) / (hg2 - hf2)
            tout, phase_out = t2, "two_phase"
            sout = sf2 + quality * (sg2 - sf2)
        else:
            outlet = st.properties_ph(pout / 10.0, hout + href)
            if outlet["region"] != 2:
                return None
            quality, phase_out = 1.0, "vapor"
            tout, sout = outlet["T_K"] - _T0_K, outlet["s_kJ_kg_K"]
        mass = feed.mass_flow * TM_TO_KG / SEC_PER_YEAR
        w_gas = mass * (hout - hin)
        w_actual = w_gas * eta_m
        return {
            "ratio": pout / pin, "ratio_per_stage": pout / pin,
            "n_stages": 1, "n_stages_rec": 1,
            "W_isen_kW": mass * dh_s, "W_gas_kW": w_gas,
            "W_act_kW": w_actual, "Q_intercool_kW": 0.0,
            "Q_mechanical_loss_kW": w_actual - w_gas,
            "T_out_K": tout + _T0_K, "T_out_C": tout,
            "T_isen_K": ts + _T0_K, "T_isen_C": ts,
            "Q_in_m3_h": mass * v_in * 3600,
            "head_kJ_kg": dh_s, "eta_total": eta * eta_m,
            "phase": phase_out, "vapor_fraction": quality,
            "isentropic_vapor_fraction": xs,
            "s_in_kJ_kgK": s_in - _S_REF_KJ_KGK, "s_out_kJ_kgK": sout - _S_REF_KJ_KGK,
            "model": "wet steam; IAPWS-IF97 (regions 1, 2, 4) on the solver enthalpy basis",
        }
    except (ValueError, TypeError, OverflowError, ZeroDivisionError):
        return None


def steam_compressor(feed, pressure_out_bar, efficiency=.75,
                     mechanical_efficiency=.95, max_ratio_per_stage=4.0):
    """Compresor de vapor de agua pura (p. ej. recompresión mecánica) con IF97.

    Mismo reparto en etapas que `compressor_thermo.gas_machine_for_stream`
    (razón por etapa <= max_ratio_per_stage) e interenfriamiento entre
    etapas a la temperatura de entrada o, si es menor, a T_sat(p) de la
    etapa: el interenfriador no condensa vapor. Cada etapa: isentrópica por IF97 y
    Δh_real = Δh_s / η. Con la misma regla de evaluación del vapor que la
    corriente, H_salida − H_entrada = W_act − Q_interenfriamiento − Q_mecánica.
    Devuelve None si la entrada no es vapor de agua pura o si algún estado
    sale del dominio implementado de IF97.
    """
    try:
        pin, pout = float(feed.pressure_bar), float(pressure_out_bar)
        tin = float(feed.temperature)
        eta, eta_m = float(efficiency), float(mechanical_efficiency)
        if (not all(math.isfinite(v) for v in (pin, pout, tin, eta, eta_m, feed.mass_flow))
                or not 0 < pin < pout or not 0 < eta <= 1 or not 0 < eta_m <= 1
                or feed.mass_flow <= 0 or (feed.phase or "").lower() not in ("vapor", "gas")
                or pure_water_fraction(feed.composition, feed.main_component) is None):
            return None
        ratio = pout / pin
        stages = max(1, math.ceil(math.log(ratio) / math.log(max(1.2, max_ratio_per_stage))))
        stage_ratio = ratio ** (1.0 / stages)
        href = if97_reference_kJ_kg()
        s_in, v_in = _vapor_state(pin, tin)
        p_stage, h_stage, s_stage = pin, _h_vapor_model(tin, pin), s_in
        w_isen = w_gas = q_ic = 0.0
        t_isen = tout = tin
        s_out = s_in
        for k in range(stages):
            p_next = pin * stage_ratio ** (k + 1) if k < stages - 1 else pout
            isentropic = st.properties_ps(p_next / 10.0, s_stage)
            if isentropic["region"] != 2:
                return None
            dh_s = isentropic["h_kJ_kg"] - href - h_stage
            dh = dh_s / eta
            outlet = st.properties_ph(p_next / 10.0, h_stage + dh + href)
            if outlet["region"] != 2:
                return None
            w_isen += dh_s
            w_gas += dh
            t_isen, tout = isentropic["T_K"] - _T0_K, outlet["T_K"] - _T0_K
            s_out = outlet["s_kJ_kg_K"]
            if k < stages - 1:
                # El interenfriador no condensa: enfría hasta T de entrada o
                # hasta T_sat(p) de la etapa, lo que sea mayor (vapor
                # saturado, como el desobrecalentamiento de un MVR). Enfriar
                # a T de entrada por debajo de T_sat(p) dejaba el vapor
                # evaluado saturado a 1 bar y el trabajo casi se duplicaba.
                t_cool = max(tin, _tsat_C(p_next))
                h_cooled = _h_vapor_model(t_cool, p_next)
                q_ic += h_stage + dh - h_cooled
                p_stage, h_stage = p_next, h_cooled
                s_stage, _ = _vapor_state(p_stage, t_cool)
        mass = feed.mass_flow * TM_TO_KG / SEC_PER_YEAR
        w_gas_kW = mass * w_gas
        w_actual = w_gas_kW / eta_m
        return {
            "ratio": ratio, "ratio_per_stage": stage_ratio,
            "n_stages": stages, "n_stages_rec": stages,
            "W_isen_kW": mass * w_isen, "W_gas_kW": w_gas_kW,
            "W_act_kW": w_actual, "Q_intercool_kW": mass * q_ic,
            "Q_mechanical_loss_kW": w_actual - w_gas_kW,
            "T_out_K": tout + _T0_K, "T_out_C": tout,
            "T_isen_K": t_isen + _T0_K, "T_isen_C": t_isen,
            "Q_in_m3_h": mass * v_in * 3600,
            "head_kJ_kg": w_isen, "eta_total": eta * eta_m,
            "phase": "vapor", "vapor_fraction": 1.0,
            "s_in_kJ_kgK": s_in - _S_REF_KJ_KGK, "s_out_kJ_kgK": s_out - _S_REF_KJ_KGK,
            "model": "steam compressor; IAPWS-IF97 (region 2) on the solver enthalpy basis",
        }
    except (ValueError, TypeError, OverflowError, ZeroDivisionError):
        return None

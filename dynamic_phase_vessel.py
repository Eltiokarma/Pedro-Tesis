"""Rigid water vessel with liquid-vapour equilibrium and dynamic pressure (C5b).

All units are SI except where IAPWS-IF97 is called (MPa, kJ/kg), converted at
the boundary. Differential states: total water mass M and total internal
energy U (water plus a lumped metal mass at the water temperature). The
thermodynamic state follows from (v = V/M, U) by IAPWS-IF97 through
``steam_tables`` (read only; regions 1, 2 and 4):

* ``two_phase``: saturated mixture; T solves M[u_f + x(u_g - u_f)] + m_t c_t
  (T - T_ref) = U with x = (v - v_f)/(v_g - v_f);
* ``liquid``: compressed liquid filling the vessel (region 1, p and T by
  Newton);
* ``vapor``: superheated vapour filling the vessel (region 2).

Phase changes are explicit events located by the integrator: the vapour
disappears (x = 0), dry-out (x = 1), the vapour appears in a compressed
liquid (p = p_sat(T)) and condensation starts in a superheated vapour
(T = T_sat(p)). Each segment integrates one regime; at an event the regime
switches and the integration restarts from the continuous (M, U).
Inputs are prescribed by intervals: feedwater (mass flow, T, p), steam
outlet at the top, drain at the bottom and heat. A completed run verifies
the declared problem; it does not validate a plant.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math

import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

import steam_tables as st
from dynamic_network import _items, _keys, _number

SCHEMA_VERSION = "dynamic-phase-vessel/v1"
MODEL_VERSION = "1.0.0"
REFERENCE_TEMPERATURE_K = 273.15
T_LOW_K = 273.16
T_SAT_MAX_K = 623.15          # límite de la región 4 implementada
T_VAPOR_MAX_K = 1073.15
P_MAX_PA = 100e6
EVAL_T_MAX_K = T_VAPOR_MAX_K + 200.0   # solo iteraciones del integrador
EVAL_P_MAX_PA = 1.5 * P_MAX_PA
MAX_EVENTS = 1000
MAX_PHASE_CHANGES = 50
MAX_SAMPLES = 20000
MAX_RHS_EVALUATIONS = 200000
REGIMES = ("two_phase", "liquid", "vapor")
CLASSIFICATIONS = {"published_reproduction", "documented_adaptation", "analytical_limit"}
INPUT_FIELDS = ("feed_mass_flow_kg_s", "feed_temperature_K", "feed_pressure_Pa", "steam_mass_flow_kg_s",
                "drain_mass_flow_kg_s", "heat_W")


class _Cancelled(Exception):
    pass


class _WorkLimit(Exception):
    pass


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name}: texto no vacío requerido.")
    return value


# ------------------------------------------------------------ termodinámica

def saturation(T_K):
    """Saturated liquid and vapour at T (SI: Pa, m3/kg, J/kg)."""
    s = st.saturation_properties(T_K=T_K)
    return {"T_K": s["T_K"], "p_Pa": s["p_MPa"] * 1e6, "vf": s["vf_m3_kg"], "vg": s["vg_m3_kg"],
            "uf": s["uf_kJ_kg"] * 1e3, "ug": s["ug_kJ_kg"] * 1e3, "hf": s["hf_kJ_kg"] * 1e3,
            "hg": s["hg_kJ_kg"] * 1e3}


def single_phase(p_Pa, T_K, regime):
    """Region 1 (liquid) or 2 (vapour) at (p, T) in SI, also slightly metastable.

    The private IF97 region functions are evaluated directly so that the
    equations can be continued a little across the saturation line, and a
    little past the IF97 limits, while the integrator iterates or locates an
    event; a terminal event stops every run inside the IF97 domain.
    ``steam_tables.properties_pT`` would switch region.
    """
    function = st._region1 if regime == "liquid" else st._region2
    if not (0 < p_Pa <= EVAL_P_MAX_PA and T_LOW_K - 1e-9 <= T_K <= EVAL_T_MAX_K):
        raise FloatingPointError("Estado fuera del dominio IF97 implementado.")
    props = function(p_Pa / 1e6, T_K)
    return {"v": props["v_m3_kg"], "u": props["u_kJ_kg"] * 1e3, "h": props["h_kJ_kg"] * 1e3}


def _metal(vessel, T_K):
    return vessel["metal_mass_kg"] * vessel["metal_cp_J_kg_K"] * (T_K - REFERENCE_TEMPERATURE_K)


def _two_phase_state(vessel, mass, energy):
    volume = vessel["volume_m3"]
    v = volume / mass

    def residual(T_K):
        s = saturation(T_K)
        x = (v - s["vf"]) / (s["vg"] - s["vf"])
        return mass * (s["uf"] + x * (s["ug"] - s["uf"])) + _metal(vessel, T_K) - energy

    lo, hi = T_LOW_K, T_SAT_MAX_K
    flo, fhi = residual(lo), residual(hi)
    if flo > 0 or fhi < 0:
        raise FloatingPointError("Estado bifásico fuera del intervalo de saturación implementado.")
    T_K = brentq(residual, lo, hi, xtol=1e-13, rtol=4 * np.finfo(float).eps, maxiter=200)
    s = saturation(T_K)
    x = (v - s["vf"]) / (s["vg"] - s["vf"])
    return {"regime": "two_phase", "T_K": T_K, "p_Pa": s["p_Pa"], "x": x, "v": v,
            "vapor_mass_kg": mass * x, "liquid_mass_kg": mass * (1 - x),
            "liquid_volume_m3": mass * (1 - x) * s["vf"], "h_vapor": s["hg"], "h_liquid": s["hf"],
            "saturation": s}


def _bracketed_pT(vessel, mass, energy, regime):
    """Robust fallback: p(T) at fixed v by bisection inside an energy bisection on T."""
    v = vessel["volume_m3"] / mass
    T_hi = EVAL_T_MAX_K

    def pressure(T_K):
        return brentq(lambda p: single_phase(p, T_K, regime)["v"] - v, 1.0, EVAL_P_MAX_PA, xtol=1e-6, rtol=1e-14)

    def residual(T_K):
        return mass * single_phase(pressure(T_K), T_K, regime)["u"] + _metal(vessel, T_K) - energy

    T_K = brentq(residual, T_LOW_K + 1e-6, T_hi - 1e-6, xtol=1e-12, rtol=1e-15)
    return pressure(T_K), T_K


def _single_phase_state(vessel, mass, energy, regime):
    """Newton in (p, T) from a deterministic start, with a bracketed fallback."""
    try:
        p_Pa, T_K = _newton_pT(vessel, mass, energy, regime)
    except (FloatingPointError, np.linalg.LinAlgError, OverflowError, ZeroDivisionError):
        try:
            p_Pa, T_K = _bracketed_pT(vessel, mass, energy, regime)
        except (ValueError, FloatingPointError) as exc:
            raise FloatingPointError(f"Estado de una fase sin solución IF97: {exc}") from exc
    v = vessel["volume_m3"] / mass
    props = single_phase(p_Pa, T_K, regime)
    return {"regime": regime, "T_K": T_K, "p_Pa": p_Pa, "x": None, "v": v,
            "vapor_mass_kg": mass if regime == "vapor" else 0.0,
            "liquid_mass_kg": mass if regime == "liquid" else 0.0,
            "liquid_volume_m3": vessel["volume_m3"] if regime == "liquid" else 0.0,
            "h_vapor": props["h"], "h_liquid": props["h"], "saturation": None}


def _newton_pT(vessel, mass, energy, regime):
    """Newton in (p, T) from a deterministic start (a pure function of M and U)."""
    v = vessel["volume_m3"] / mass
    # Start: temperature on the saturation line with the same specific energy.
    key = "uf" if regime == "liquid" else "ug"

    def on_saturation(T_K):
        return mass * saturation(T_K)[key] + _metal(vessel, T_K) - energy

    if regime == "liquid":
        try:
            T_K = brentq(on_saturation, T_LOW_K, T_SAT_MAX_K, xtol=1e-6)
        except ValueError:
            T_K = T_SAT_MAX_K if on_saturation(T_SAT_MAX_K) < 0 else T_LOW_K
        s = saturation(T_K)
        p_Pa = s["p_Pa"] + (s["vf"] - v) / (s["vf"] * 4.5e-10)
    else:
        # Dew point of this specific volume, then a constant-cv step to the energy.
        try:
            dew = brentq(lambda T: saturation(T)["vg"] - v, T_LOW_K, T_SAT_MAX_K, xtol=1e-6)
        except ValueError:
            dew = T_SAT_MAX_K if saturation(T_SAT_MAX_K)["vg"] > v else T_LOW_K
        s = saturation(dew)
        heat_capacity = mass * 2000.0 + vessel["metal_mass_kg"] * vessel["metal_cp_J_kg_K"]
        T_K = dew + (energy - mass * s["ug"] - _metal(vessel, dew)) / heat_capacity
        p_Pa = s["p_Pa"] * T_K / dew
    p_Pa = min(max(p_Pa, 1e3), 0.99 * EVAL_P_MAX_PA)
    T_K = min(max(T_K, T_LOW_K + 1.0), EVAL_T_MAX_K - 1.0)
    for _ in range(60):
        props = single_phase(p_Pa, T_K, regime)
        f = np.array([props["v"] / v - 1.0, (mass * props["u"] + _metal(vessel, T_K) - energy) / max(abs(energy), 1.0)])
        # One-sided increments pointing into the domain.
        dp = 1e-7 * p_Pa * (-1.0 if p_Pa * (1 + 1e-7) > EVAL_P_MAX_PA else 1.0)
        dT = 1e-7 * T_K * (-1.0 if T_K * (1 + 1e-7) > EVAL_T_MAX_K else 1.0)
        a = single_phase(p_Pa + dp, T_K, regime)
        b = single_phase(p_Pa, T_K + dT, regime)
        jac = np.array([[(a["v"] - props["v"]) / (v * dp), (b["v"] - props["v"]) / (v * dT)],
                        [mass * (a["u"] - props["u"]) / (dp * max(abs(energy), 1.0)),
                         (mass * (b["u"] - props["u"]) + _metal(vessel, T_K + dT) - _metal(vessel, T_K))
                         / (dT * max(abs(energy), 1.0))]])
        step = np.linalg.solve(jac, -f)
        factor = 1.0
        while not (0 < p_Pa + factor * step[0] <= EVAL_P_MAX_PA
                   and T_LOW_K <= T_K + factor * step[1] <= EVAL_T_MAX_K):
            factor *= 0.5
            if factor < 1e-6:
                raise FloatingPointError("Estado de una fase fuera del dominio IF97.")
        p_new, T_new = p_Pa + factor * step[0], T_K + factor * step[1]
        done = ((abs(p_new - p_Pa) <= 1e-11 * p_Pa + 1e-9 and abs(T_new - T_K) <= 1e-12 * T_K)
                or float(np.max(np.abs(f))) <= 4 * np.finfo(float).eps)
        p_Pa, T_K = p_new, T_new
        if done:
            break
    else:
        raise FloatingPointError("Newton de una fase sin convergencia.")
    return p_Pa, T_K


def vessel_state(vessel, mass, energy, regime):
    """Thermodynamic state of the vessel for (M, U) in the given regime."""
    if regime == "two_phase":
        return _two_phase_state(vessel, mass, energy)
    return _single_phase_state(vessel, mass, energy, regime)


def initial_inventory(vessel, initial):
    """(M, U, regime) from the declared initial state."""
    regime = initial["regime"]
    if regime == "two_phase":
        T_K = st.saturation_temperature_K(initial["pressure_Pa"] / 1e6)
        s = saturation(T_K)
        liquid = initial["liquid_volume_m3"] / s["vf"]
        vapor = (vessel["volume_m3"] - initial["liquid_volume_m3"]) / s["vg"]
        mass = liquid + vapor
        energy = liquid * s["uf"] + vapor * s["ug"] + _metal(vessel, T_K)
    else:
        props = single_phase(initial["pressure_Pa"], initial["temperature_K"], regime)
        mass = vessel["volume_m3"] / props["v"]
        energy = mass * props["u"] + _metal(vessel, initial["temperature_K"])
    return mass, energy, regime


# -------------------------------------------------------------- validación

def _validate_inputs(values, name, partial=False):
    for key, value in values.items():
        label = f"{name}.{key}"
        if key == "feed_temperature_K":
            values[key] = _number(value, label, low=T_LOW_K, high=T_SAT_MAX_K)
        elif key == "feed_pressure_Pa":
            values[key] = _number(value, label, positive=True, high=P_MAX_PA)
        elif key == "heat_W":
            values[key] = _number(value, label, low=-1e10, high=1e10)
        else:
            values[key] = _number(value, label, low=0)
    return values


def _feed_enthalpy(inputs):
    T_K, p_Pa = inputs["feed_temperature_K"], inputs["feed_pressure_Pa"]
    if p_Pa < st.saturation_pressure_MPa(T_K) * 1e6:
        raise ValueError("Agua de alimentación no subenfriada: p_alim debe superar p_sat(T_alim).")
    return st.properties_pT(p_Pa / 1e6, T_K)["h_kJ_kg"] * 1e3


def validate_phase_vessel(config):
    """Return a validated deep copy; unknown fields and out-of-domain states fail."""
    _keys(config, {"schema_version", "case_id", "title", "provenance", "vessel", "initial", "inputs",
                   "simulation", "events"}, "caso")
    c = copy.deepcopy(dict(config))
    if c["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"schema_version: se requiere {SCHEMA_VERSION}.")
    for key in ("case_id", "title"):
        _text(c[key], key)
    _keys(c["provenance"], {"classification", "source", "notes"}, "provenance")
    for key, value in c["provenance"].items():
        _text(value, "provenance." + key)
    if c["provenance"]["classification"] not in CLASSIFICATIONS:
        raise ValueError("provenance.classification: categoría de verificación teórica requerida.")
    vessel = c["vessel"]
    _keys(vessel, {"volume_m3", "metal_mass_kg", "metal_cp_J_kg_K", "level_area_m2"}, "vessel")
    vessel["volume_m3"] = _number(vessel["volume_m3"], "vessel.volume_m3", positive=True, high=1e5)
    vessel["metal_mass_kg"] = _number(vessel["metal_mass_kg"], "vessel.metal_mass_kg", low=0, high=1e8)
    vessel["metal_cp_J_kg_K"] = _number(vessel["metal_cp_J_kg_K"], "vessel.metal_cp_J_kg_K", low=0, high=1e4)
    vessel["level_area_m2"] = _number(vessel["level_area_m2"], "vessel.level_area_m2", positive=True, high=1e5)
    initial = c["initial"]
    if not isinstance(initial, dict) or initial.get("regime") not in REGIMES:
        raise ValueError(f"initial.regime: uno de {list(REGIMES)}.")
    if initial["regime"] == "two_phase":
        _keys(initial, {"regime", "pressure_Pa", "liquid_volume_m3"}, "initial")
        initial["pressure_Pa"] = _number(initial["pressure_Pa"], "initial.pressure_Pa",
                                         low=st.P_SAT_MIN_MPA * 1e6, high=st.P_SAT_MAX_MPA * 1e6)
        initial["liquid_volume_m3"] = _number(initial["liquid_volume_m3"], "initial.liquid_volume_m3",
                                              positive=True, high=vessel["volume_m3"])
        if not initial["liquid_volume_m3"] < vessel["volume_m3"]:
            raise ValueError("initial.liquid_volume_m3: debe quedar espacio de vapor (use regime liquid).")
    else:
        _keys(initial, {"regime", "pressure_Pa", "temperature_K"}, "initial")
        initial["pressure_Pa"] = _number(initial["pressure_Pa"], "initial.pressure_Pa", positive=True, high=P_MAX_PA)
        initial["temperature_K"] = _number(initial["temperature_K"], "initial.temperature_K",
                                           low=T_LOW_K, high=T_SAT_MAX_K if initial["regime"] == "liquid"
                                           else T_VAPOR_MAX_K)
        region = st.region(initial["pressure_Pa"] / 1e6, initial["temperature_K"])
        if region != (1 if initial["regime"] == "liquid" else 2):
            raise ValueError(f"initial: (p, T) no está en la región IF97 de {initial['regime']}.")
    _keys(c["inputs"], set(INPUT_FIELDS), "inputs")
    _validate_inputs(c["inputs"], "inputs")
    _feed_enthalpy(c["inputs"])
    s = c["simulation"]
    _keys(s, {"duration_s", "output_interval_s", "max_step_s", "rtol", "atol_kg", "atol_J", "method",
              "min_pressure_Pa", "max_pressure_Pa", "min_liquid_volume_m3", "max_liquid_volume_m3"}, "simulation")
    for key in ("duration_s", "output_interval_s", "max_step_s", "rtol", "atol_kg", "atol_J"):
        s[key] = _number(s[key], "simulation." + key, positive=True)
    for key in ("min_pressure_Pa", "max_pressure_Pa"):
        s[key] = _number(s[key], "simulation." + key, positive=True, high=P_MAX_PA)
    for key in ("min_liquid_volume_m3", "max_liquid_volume_m3"):
        s[key] = _number(s[key], "simulation." + key, low=0, high=vessel["volume_m3"])
    if s["method"] not in ("BDF", "Radau"):
        raise ValueError("simulation.method: BDF o Radau.")
    if not 1e-13 <= s["rtol"] <= 1e-2:
        raise ValueError("Tolerancias fuera del dominio numérico admitido.")
    if not s["min_pressure_Pa"] < initial["pressure_Pa"] < s["max_pressure_Pa"]:
        raise ValueError("Presión inicial fuera del intervalo abierto (mínima, máxima).")
    if not s["min_liquid_volume_m3"] < s["max_liquid_volume_m3"]:
        raise ValueError("Intervalo de volumen de líquido vacío.")
    if initial["regime"] == "two_phase" and not (s["min_liquid_volume_m3"] < initial["liquid_volume_m3"]
                                                 < s["max_liquid_volume_m3"]):
        raise ValueError("Volumen de líquido inicial fuera del intervalo abierto (mínimo, máximo).")
    events = c["events"] if isinstance(c["events"], list) else []
    if s["duration_s"] / s["output_interval_s"] + len(events) + 2 > MAX_SAMPLES:
        raise ValueError("Demasiadas muestras de salida.")
    _items(c["events"], "events", MAX_EVENTS)
    previous = 0.0
    check = copy.deepcopy(c["inputs"])
    for event in c["events"]:
        _keys(event, {"time_s", "changes"}, "evento")
        event["time_s"] = _number(event["time_s"], "evento.time_s", positive=True, high=s["duration_s"])
        if event["time_s"] <= previous:
            raise ValueError("Los eventos deben tener tiempos únicos crecientes mayores que cero.")
        previous = event["time_s"]
        _keys(event["changes"], set(), "evento.changes", optional=set(INPUT_FIELDS))
        if not event["changes"]:
            raise ValueError("Evento vacío.")
        _validate_inputs(event["changes"], "evento")
        check.update(event["changes"])
        _feed_enthalpy(check)
    mass, energy, regime = initial_inventory(vessel, initial)
    vessel_state(vessel, mass, energy, regime)
    return c


# --------------------------------------------------------------- simulador

def _rates(inputs, state, feed_enthalpy):
    """Mass (kg/s) and energy (W) rates, and the port enthalpies used."""
    steam_h, drain_h = state["h_vapor"], state["h_liquid"]
    if state["regime"] == "vapor":
        drain_h = state["h_vapor"]
    mass_in = inputs["feed_mass_flow_kg_s"]
    mass_out = inputs["steam_mass_flow_kg_s"] + inputs["drain_mass_flow_kg_s"]
    energy_in = inputs["heat_W"] + mass_in * feed_enthalpy
    energy_out = inputs["steam_mass_flow_kg_s"] * steam_h + inputs["drain_mass_flow_kg_s"] * drain_h
    return mass_in - mass_out, energy_in - energy_out, {"steam_outlet_J_kg": steam_h, "drain_J_kg": drain_h,
                                                         "feed_J_kg": feed_enthalpy}


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


_PHASE_EVENTS = {
    "two_phase": (("vapor_disappears", "liquid"), ("dryout", "vapor")),
    "liquid": (("vapor_appears", "two_phase"),),
    "vapor": (("condensation_starts", "two_phase"),),
}


def _phase_margin(name, state):
    """Signed distance to a phase boundary; it decreases through zero at the event."""
    if name == "vapor_disappears":
        return state["x"]
    if name == "dryout":
        return 1.0 - state["x"]
    if name == "vapor_appears":
        if state["T_K"] > T_SAT_MAX_K:
            return 1.0
        return (state["p_Pa"] - st.saturation_pressure_MPa(state["T_K"]) * 1e6) / state["p_Pa"]
    if state["p_Pa"] > st.P_SAT_MAX_MPA * 1e6:
        return 1.0
    return (state["T_K"] - st.saturation_temperature_K(state["p_Pa"] / 1e6)) / state["T_K"]


def simulate_phase_vessel(config, *, cancel=None):
    """BDF/Radau run with explicit phase events, terminal limits and audits."""
    c = validate_phase_vessel(config)
    vessel, sim = c["vessel"], c["simulation"]
    inputs = copy.deepcopy(c["inputs"])
    feed_h = _feed_enthalpy(inputs)
    mass0, energy0, regime = initial_inventory(vessel, c["initial"])
    y = np.array([mass0, energy0, 0.0, 0.0, 0.0, 0.0])
    scale0 = np.array([mass0, abs(energy0)])
    series, events, diagnostics, phase_log = [], [], [], []
    maximum_relative = np.zeros(2)
    evaluations = 0
    status, reason, time_now = "ok", "completed", 0.0
    active = {"regime": regime}

    def state_of(vector):
        mass, energy = float(vector[0]), float(vector[1])
        if not (mass > 0 and math.isfinite(energy)):
            raise FloatingPointError("Inventario no representable.")
        return vessel_state(vessel, mass, energy, active["regime"])

    def rhs(time, vector):
        nonlocal evaluations
        evaluations += 1
        if cancel is not None and cancel():
            raise _Cancelled()
        if evaluations > MAX_RHS_EVALUATIONS:
            raise _WorkLimit()
        dm, du, _ = _rates(inputs, state_of(vector), feed_h)
        return np.array([dm, du, dm, du, abs(dm), abs(du)])

    def record(time, vector):
        state = state_of(vector)
        dm, du, ports = _rates(inputs, state, feed_h)
        residual = np.array([vector[0] - mass0 - vector[2], vector[1] - energy0 - vector[3]])
        scale = np.maximum(np.maximum(scale0, np.abs(vector[4:6])), 1e-12)
        maximum_relative[:] = np.maximum(maximum_relative, np.abs(residual) / scale)
        row = {"time_s": float(time), "regime": state["regime"], "pressure_Pa": float(state["p_Pa"]),
               "temperature_K": float(state["T_K"]),
               "quality": None if state["x"] is None else float(state["x"]),
               "mass_kg": float(vector[0]), "internal_energy_J": float(vector[1]),
               "vapor_mass_kg": float(state["vapor_mass_kg"]), "liquid_mass_kg": float(state["liquid_mass_kg"]),
               "liquid_volume_m3": float(state["liquid_volume_m3"]),
               "level_m": float(state["liquid_volume_m3"] / vessel["level_area_m2"]),
               "specific_volume_m3_kg": float(state["v"]), "net_mass_flow_kg_s": float(dm),
               "net_energy_rate_W": float(du), "port_enthalpy_J_kg": {k: float(v) for k, v in ports.items()},
               "inputs": copy.deepcopy(inputs),
               "balance_residual": {"mass_kg": float(residual[0]), "energy_J": float(residual[1])}}
        if series and time == series[-1]["time_s"]:
            series[-1] = row
        else:
            series.append(row)
        return state

    def make_events():
        functions, names = [], []
        for name, target in _PHASE_EVENTS[active["regime"]]:
            def phase_event(time, vector, name=name):
                try:
                    return _phase_margin(name, state_of(vector))
                except FloatingPointError:
                    return 1.0
            phase_event.terminal, phase_event.direction = True, -1
            functions.append(phase_event)
            names.append(("phase", name, target))
        for label, sign, key in (("minimum_pressure", 1, "min_pressure_Pa"), ("maximum_pressure", -1, "max_pressure_Pa")):
            def pressure_event(time, vector, sign=sign, key=key):
                try:
                    return sign * (state_of(vector)["p_Pa"] - sim[key]) / sim[key]
                except FloatingPointError:
                    return -1.0
            pressure_event.terminal, pressure_event.direction = True, -1
            functions.append(pressure_event)
            names.append(("limit", label, None))
        if active["regime"] == "two_phase":
            for label, sign, key in (("minimum_liquid_volume", 1, "min_liquid_volume_m3"),
                                     ("maximum_liquid_volume", -1, "max_liquid_volume_m3")):
                if sim[key] in (0.0, vessel["volume_m3"]):
                    continue  # coincide con la frontera de fase, que ya es un evento
                def level_event(time, vector, sign=sign, key=key):
                    try:
                        return sign * (state_of(vector)["liquid_volume_m3"] - sim[key]) / vessel["volume_m3"]
                    except FloatingPointError:
                        return -1.0
                level_event.terminal, level_event.direction = True, -1
                functions.append(level_event)
                names.append(("limit", label, None))
        limit_T = T_SAT_MAX_K if active["regime"] != "vapor" else T_VAPOR_MAX_K

        def domain_event(time, vector):
            try:
                return (limit_T - 1e-6 - state_of(vector)["T_K"]) / limit_T
            except FloatingPointError:
                return -1.0
        domain_event.terminal, domain_event.direction = True, -1
        functions.append(domain_event)
        names.append(("limit", "if97_domain_temperature", None))
        return functions, names

    duration = sim["duration_s"]
    output_times = [*np.arange(0, duration, sim["output_interval_s"]), duration]
    output_index = 1
    changes = {event["time_s"]: event["changes"] for event in c["events"]}
    record(0.0, y)
    stops = sorted({duration, *changes})
    stop_index = 0
    while stop_index < len(stops):
        end = stops[stop_index]
        if cancel is not None and cancel():
            status, reason = "cancelled", "user_cancelled"
            break
        functions, names = make_events()
        try:
            solution = solve_ivp(rhs, (0.0, end - time_now), y, method=sim["method"], rtol=sim["rtol"],
                                 atol=[sim["atol_kg"], sim["atol_J"], sim["atol_kg"], sim["atol_J"],
                                       sim["atol_kg"], sim["atol_J"]],
                                 max_step=sim["max_step_s"], events=functions, dense_output=True)
            if not solution.success:
                status, reason = "error", "integration_failed"
                diagnostics.append(str(solution.message))
                break
            accepted_time = end if solution.status == 0 else time_now + float(solution.t[-1])
            accepted_state = solution.y[:, -1]
            while output_index < len(output_times) and output_times[output_index] < accepted_time:
                sample = float(output_times[output_index])
                record(sample, solution.sol(sample - time_now))
                output_index += 1
            if output_index < len(output_times) and output_times[output_index] == accepted_time:
                output_index += 1
            record(accepted_time, accepted_state)
            time_now, y = accepted_time, accepted_state
        except (_Cancelled, _WorkLimit) as exc:
            status = "cancelled" if isinstance(exc, _Cancelled) else "error"
            reason = "user_cancelled" if isinstance(exc, _Cancelled) else "evaluation_budget_exceeded"
            break
        except (ValueError, FloatingPointError, OverflowError, ZeroDivisionError, np.linalg.LinAlgError) as exc:
            status, reason = "error", "integration_failed"
            diagnostics.append(f"{type(exc).__name__}: {exc}")
            break
        if solution.status == 1:
            hit = next(i for i, hits in enumerate(solution.t_events) if len(hits))
            kind, name, target = names[hit]
            if kind == "limit":
                status, reason = "limit", name
                events.append({"time_s": time_now, "kind": "terminal_limit", "reason": name})
                diagnostics.append(f"Parada terminal: {name} alcanzado en t = {time_now:.9g} s.")
                break
            before = active["regime"]
            active["regime"] = target
            try:
                after = state_of(y)
            except FloatingPointError as exc:
                status, reason = "error", "phase_change_failed"
                diagnostics.append(f"Cambio de fase {name} sin estado consistente: {exc}")
                break
            phase_log.append({"time_s": time_now, "event": name, "from": before, "to": target,
                              "pressure_Pa": float(after["p_Pa"]), "temperature_K": float(after["T_K"])})
            events.append({"time_s": time_now, "kind": "phase_change", "event": name, "from": before, "to": target})
            record(time_now, y)
            if len(phase_log) > MAX_PHASE_CHANGES:
                status, reason = "error", "phase_chattering"
                diagnostics.append("Demasiados cambios de fase: posible oscilación en una frontera.")
                break
            continue
        if end in changes:
            inputs.update(copy.deepcopy(changes[end]))
            feed_h = _feed_enthalpy(inputs)
            events.append({"time_s": end, "kind": "input_change", "changes": copy.deepcopy(changes[end])})
            record(end, y)
        stop_index += 1
    if max(maximum_relative) > max(100 * sim["rtol"], 1e-7):
        diagnostics.append("Residuos integrados de conservación fuera de tolerancia.")
        if status == "ok":
            status, reason = "error", "balance_audit_failed"
    result = {
        "schema_version": SCHEMA_VERSION, "configuration": c,
        "summary": {"success": status == "ok", "status": status, "stop_reason": reason,
                    "final_time_s": series[-1]["time_s"], "requested_duration_s": duration,
                    "final_regime": active["regime"], "phase_changes": len(phase_log),
                    "samples": len(series), "rhs_evaluations": evaluations},
        "metadata": {"model_version": MODEL_VERSION, "config_sha256": _sha(c), "provenance": c["provenance"],
                     "simulation_data_kind": "synthetic", "validation_state": "unvalidated_against_plant",
                     "time_convention": "right_continuous", "properties": "IAPWS-IF97 (steam_tables.py)",
                     "reference_temperature_K_metal": REFERENCE_TEMPERATURE_K, "solver": sim["method"],
                     "numpy_version": np.__version__, "scipy_version": scipy.__version__},
        "assumptions": [
            "Recipiente rígido; agua pura en equilibrio termodinámico (una sola temperatura y presión).",
            "Propiedades IAPWS-IF97 regiones 1, 2 y 4 (steam_tables.py); sin región 3: T <= 623,15 K con líquido.",
            "Metal concentrado a la temperatura del agua (m_t c_t); sin pérdidas al ambiente.",
            "Vapor sale por arriba y purga por abajo con la entalpía de su fase; mezcla bifásica sin arrastre ni "
            "burbujas bajo el nivel (sin «swell»).",
            "Caudales y calor prescritos por intervalos; sin dinámica de válvulas.",
            "Una corrida completada verifica el problema declarado; no acredita una instalación experimental."],
        "audit": {"max_relative_residual": dict(zip(("mass", "energy"), map(float, maximum_relative))),
                  "phase_changes": phase_log, "scope": "vessel water and metal; feed, steam, drain and heat",
                  "evaluated_at": "reported_samples_and_segment_endpoints"},
        "events": events, "diagnostics": diagnostics, "series": series,
    }
    json.dumps(result, allow_nan=False)
    return result

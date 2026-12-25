"""Reproducible phase-change vessel cases and independent references (C5b).

The references never import the production vessel model, its state solver or
its integrator. They use the public ``steam_tables`` API (pressure-based
saturation, ``properties_px``, ``properties_pT``), closed forms of the
energy balance at a fixed specific volume, an integration with temperature
as the independent variable for the vented drum, and the (V_w, p) form of
the Åström & Bell (2000) drum balances with property derivatives by central
differences. Every trajectory is theoretical/synthetic.
"""
from __future__ import annotations

import copy

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

import steam_tables as st

SCHEMA_VERSION = "dynamic-phase-vessel/v1"
T_REF_METAL = 273.15


def _simulation(duration, interval, max_step, rtol=1e-10, method="BDF", *, atol_kg=1e-8, atol_J=1e-2,
                pressure=(1e4, 3e7), liquid=None, volume=1.0):
    low, high = liquid if liquid is not None else (0.0, volume)
    return {"duration_s": duration, "output_interval_s": interval, "max_step_s": max_step, "rtol": rtol,
            "atol_kg": atol_kg, "atol_J": atol_J, "method": method, "min_pressure_Pa": pressure[0],
            "max_pressure_Pa": pressure[1], "min_liquid_volume_m3": low, "max_liquid_volume_m3": high}


def _inputs(feed=0.0, feed_T=300.0, feed_p=1e7, steam=0.0, drain=0.0, heat=0.0):
    return {"feed_mass_flow_kg_s": feed, "feed_temperature_K": feed_T, "feed_pressure_Pa": feed_p,
            "steam_mass_flow_kg_s": steam, "drain_mass_flow_kg_s": drain, "heat_W": heat}


def _case(case_id, title, classification, source, notes, vessel, initial, inputs, simulation, events=()):
    return {"schema_version": SCHEMA_VERSION, "case_id": case_id, "title": title,
            "provenance": {"classification": classification, "source": source, "notes": notes},
            "vessel": vessel, "initial": initial, "inputs": inputs, "simulation": simulation,
            "events": list(events)}


def _vessel(volume=1.0, metal=0.0, cp=0.0, area=1.0):
    return {"volume_m3": volume, "metal_mass_kg": metal, "metal_cp_J_kg_K": cp, "level_area_m2": area}


def _sat_T(T_K):
    s = st.saturation_properties(T_K=T_K)
    return {k: s[k] * (1e3 if k.endswith("kJ_kg") else 1.0) for k in s} | {"p_Pa": s["p_MPa"] * 1e6}


def _sat_p(p_Pa):
    s = st.saturation_properties(p_MPa=p_Pa / 1e6)
    return {k: s[k] * (1e3 if k.endswith("kJ_kg") else 1.0) for k in s} | {"p_Pa": p_Pa}


def liquid_volume_for_specific_volume(pressure_Pa, specific_volume, volume=1.0):
    """Liquid volume of a saturated vessel at p whose mean specific volume is v."""
    s = _sat_p(pressure_Pa)
    mass = volume / specific_volume
    vapor = (mass * s["vf_m3_kg"] - volume) / (s["vf_m3_kg"] - s["vg_m3_kg"])
    return volume - vapor * s["vg_m3_kg"]


# ------------------------------------------------------------------ casos

ANALYTICAL = "analytical_limit"
OWN = "Caso propio; referencia cerrada con IAPWS-IF97 (steam_tables.py)."


def heated_dryout_case():
    """Closed rigid vessel, v = 0.03 m3/kg > v_c: heating dries it out."""
    vl = liquid_volume_for_specific_volume(1.0e6, 0.03)
    return _case("vessel_heated_dryout", "Recipiente cerrado calentado hasta secarse (v > v_c)", ANALYTICAL, OWN,
                 "Sin flujos ni metal; U = U0 + Q t exacta y el secado ocurre cuando v_g(T) = v.",
                 _vessel(), {"regime": "two_phase", "pressure_Pa": 1.0e6, "liquid_volume_m3": vl},
                 _inputs(heat=1.0e5), _simulation(1200.0, 25.0, 25.0, liquid=(0.0, 1.0)))


def heated_fill_case():
    """Closed rigid vessel, v = 0.0015 m3/kg < v_c: liquid expansion fills it."""
    vl = liquid_volume_for_specific_volume(1.0e6, 0.0015)
    return _case("vessel_heated_fill", "Recipiente cerrado calentado hasta llenarse de líquido (v < v_c)",
                 ANALYTICAL, OWN,
                 "Sin flujos ni metal; el vapor desaparece cuando v_f(T) = v y luego sube la presión del líquido.",
                 _vessel(), {"regime": "two_phase", "pressure_Pa": 1.0e6, "liquid_volume_m3": vl},
                 _inputs(heat=2.0e5), _simulation(3000.0, 50.0, 50.0, pressure=(1e4, 4e7), liquid=(0.0, 1.0)))


def cooled_condensation_case():
    """Superheated vapour in a closed vessel cooled until condensation starts."""
    return _case("vessel_cooled_condensation", "Vapor sobrecalentado enfriado hasta condensar", ANALYTICAL, OWN,
                 "Sin flujos ni metal; la condensación empieza cuando v_g(T) = v.",
                 _vessel(), {"regime": "vapor", "pressure_Pa": 1.0e6, "temperature_K": 600.0},
                 _inputs(heat=-2.0e3), _simulation(3000.0, 50.0, 50.0, liquid=(0.0, 1.0)))


def drained_liquid_case():
    """Compressed liquid drained at the bottom until vapour appears."""
    return _case("vessel_drained_liquid", "Líquido comprimido purgado hasta que aparece vapor", ANALYTICAL, OWN,
                 "Purga de líquido sin calor; la presión cae hasta p_sat(T) y aparece el vapor.",
                 _vessel(metal=50.0, cp=500.0), {"regime": "liquid", "pressure_Pa": 5.0e6, "temperature_K": 450.0},
                 _inputs(drain=0.5), _simulation(200.0, 5.0, 5.0, atol_J=1e-3, liquid=(0.05, 1.0)))


def vented_drum_case():
    """Adiabatic depressurisation by steam venting; flashing of the liquid."""
    return _case("vessel_vented_drum", "Despresurización adiabática por venteo de vapor", ANALYTICAL, OWN,
                 "Venteo de vapor saturado a caudal constante, sin calor ni metal: dU = h_g dM; "
                 "la evaporación por flash se compara con el balance entálpico integrado en T.",
                 _vessel(volume=2.0, area=1.0), {"regime": "two_phase", "pressure_Pa": 7.0e6, "liquid_volume_m3": 1.0},
                 _inputs(steam=1.0), _simulation(300.0, 10.0, 10.0, atol_J=1e-2, pressure=(5e5, 3e7),
                                                  liquid=(0.05, 1.95), volume=2.0))


# Åström y Bell (2000), modelo simple (balances globales de masa y energía).
# Volúmenes y metal transcritos de memoria del artículo, sin la fuente a mano:
# adaptación documentada; transcrito, cotejo pendiente. Escenario propio.
ASTROM_BELL = {"total_volume_m3": 88.0, "metal_mass_kg": 300000.0, "metal_cp_J_kg_K": 550.0,
               "drum_area_m2": 20.0, "pressure_Pa": 8.5e6, "water_volume_m3": 57.0,
               "steam_kg_s": 50.0, "feed_temperature_K": 515.0, "feed_pressure_Pa": 9.0e6, "steam_step": 0.1}


def astrom_bell_drum_case():
    """Drum with balanced feed, steam and heat, then a +10 % steam step."""
    p = ASTROM_BELL
    sat = _sat_p(p["pressure_Pa"])
    feed_h = st.properties_pT(p["feed_pressure_Pa"] / 1e6, p["feed_temperature_K"])["h_kJ_kg"] * 1e3
    heat = p["steam_kg_s"] * (sat["hg_kJ_kg"] - feed_h)
    inputs = _inputs(feed=p["steam_kg_s"], feed_T=p["feed_temperature_K"], feed_p=p["feed_pressure_Pa"],
                     steam=p["steam_kg_s"], heat=heat)
    return _case("astrom_bell_drum_step", "Domo de Åström y Bell (2000): escalón de vapor",
                 "documented_adaptation",
                 "Åström, K. J.; Bell, R. D. (2000). Drum-boiler dynamics. Automatica 36(3), 363-378, "
                 "modelo de segundo orden (balances globales).",
                 "Adaptación documentada; volumen total 88 m3, metal 300 t y c_p 550 J/(kg K) transcritos sin la "
                 "fuente a mano: cotejo pendiente. Presión de 8,5 MPa, 57 m3 de agua, 50 kg/s, agua de "
                 "alimentación a 515 K y escalón de +10 % en el vapor a t = 10 s son escenario propio. Nivel = "
                 "volumen de agua / 20 m2 (sin la geometría ni el «swell» del artículo).",
                 _vessel(volume=p["total_volume_m3"], metal=p["metal_mass_kg"], cp=p["metal_cp_J_kg_K"],
                         area=p["drum_area_m2"]),
                 {"regime": "two_phase", "pressure_Pa": p["pressure_Pa"], "liquid_volume_m3": p["water_volume_m3"]},
                 inputs, _simulation(300.0, 5.0, 5.0, atol_kg=1e-6, atol_J=1.0, pressure=(1e6, 1.5e7),
                                     liquid=(20.0, 80.0), volume=p["total_volume_m3"]),
                 [{"time_s": 10.0, "changes": {"steam_mass_flow_kg_s": p["steam_kg_s"] * (1 + p["steam_step"])}}])


def example_cases():
    """Cases stored in data/phase_vessel_examples/, keyed by file name."""
    return {"heated_dryout.json": heated_dryout_case(), "heated_fill.json": heated_fill_case(),
            "cooled_condensation.json": cooled_condensation_case(), "drained_liquid.json": drained_liquid_case(),
            "vented_drum.json": vented_drum_case(), "astrom_bell_drum.json": astrom_bell_drum_case()}


def with_settings(case, **simulation):
    result = copy.deepcopy(case)
    result["simulation"].update(simulation)
    return result


# ----------------------------------------------------------- referencias

def _initial_inventory(case):
    """(M, U) from the declared initial state, with the public API."""
    vessel, initial = case["vessel"], case["initial"]
    metal = vessel["metal_mass_kg"] * vessel["metal_cp_J_kg_K"]
    if initial["regime"] == "two_phase":
        s = _sat_p(initial["pressure_Pa"])
        liquid = initial["liquid_volume_m3"] / s["vf_m3_kg"]
        vapor = (vessel["volume_m3"] - initial["liquid_volume_m3"]) / s["vg_m3_kg"]
        return liquid + vapor, liquid * s["uf_kJ_kg"] + vapor * s["ug_kJ_kg"] + metal * (s["T_K"] - T_REF_METAL)
    props = st.properties_pT(initial["pressure_Pa"] / 1e6, initial["temperature_K"])
    mass = vessel["volume_m3"] / props["v_m3_kg"]
    return mass, mass * props["u_kJ_kg"] * 1e3 + metal * (initial["temperature_K"] - T_REF_METAL)


def equilibrium_reference(volume, mass, energy, metal_heat_capacity=0.0):
    """Saturated state for (V, M, U) by bisection on p with ``properties_px``."""
    v = volume / mass

    def residual(p_Pa):
        s = _sat_p(p_Pa)
        x = (v - s["vf_m3_kg"]) / (s["vg_m3_kg"] - s["vf_m3_kg"])
        u = s["uf_kJ_kg"] + x * (s["ug_kJ_kg"] - s["uf_kJ_kg"])
        return mass * u + metal_heat_capacity * (s["T_K"] - T_REF_METAL) - energy

    p_Pa = brentq(residual, st.P_SAT_MIN_MPA * 1e6 * 1.0001, st.P_SAT_MAX_MPA * 1e6 * 0.9999,
                  xtol=1e-9, rtol=1e-15, maxiter=300)
    s = _sat_p(p_Pa)
    x = (v - s["vf_m3_kg"]) / (s["vg_m3_kg"] - s["vf_m3_kg"])
    mix = st.properties_px(p_Pa / 1e6, min(max(x, 0.0), 1.0))
    return {"pressure_Pa": p_Pa, "temperature_K": s["T_K"], "quality": x, "u_check_J_kg": mix["u_kJ_kg"] * 1e3}


def closed_vessel_reference(case, times):
    """Closed rigid vessel with constant heat: U = U0 + Q t, state by IF97 at fixed v."""
    mass, energy0 = _initial_inventory(case)
    vessel = case["vessel"]
    capacity = vessel["metal_mass_kg"] * vessel["metal_cp_J_kg_K"]
    heat = case["inputs"]["heat_W"]
    return [equilibrium_reference(vessel["volume_m3"], mass, energy0 + heat * t, capacity) for t in times]


def boundary_time_reference(case, boundary):
    """Time at which a closed vessel reaches v_f(T) = v or v_g(T) = v (closed form)."""
    mass, energy0 = _initial_inventory(case)
    vessel = case["vessel"]
    v = vessel["volume_m3"] / mass
    key = "vf_m3_kg" if boundary == "liquid" else "vg_m3_kg"
    T_K = brentq(lambda T: _sat_T(T)[key] - v, 300.0, 623.15, xtol=1e-13, rtol=1e-15)
    s = _sat_T(T_K)
    u = s["uf_kJ_kg"] if boundary == "liquid" else s["ug_kJ_kg"]
    energy = mass * u + vessel["metal_mass_kg"] * vessel["metal_cp_J_kg_K"] * (T_K - T_REF_METAL)
    return {"time_s": (energy - energy0) / case["inputs"]["heat_W"], "temperature_K": T_K, "pressure_Pa": s["p_Pa"]}


def _dT(function, T_K, step=1e-3):
    return (function(T_K + step) - function(T_K - step)) / (2 * step)


def vented_drum_reference(case, times):
    """Integrate liquid and vapour masses with temperature as the independent variable.

    V = L v_f + G v_g and dU = h_g (dL + dG) with U = L u_f + G u_g give two
    linear equations for dL/dT and dG/dT; property derivatives by central
    differences of ``saturation_properties``. M(t) = M0 - m t is exact, so each
    sample time maps to the temperature where L + G = M(t).
    """
    vessel, initial = case["vessel"], case["initial"]
    s0 = _sat_p(initial["pressure_Pa"])
    L0 = initial["liquid_volume_m3"] / s0["vf_m3_kg"]
    G0 = (vessel["volume_m3"] - initial["liquid_volume_m3"]) / s0["vg_m3_kg"]
    rate = case["inputs"]["steam_mass_flow_kg_s"]

    def prop(T_K, key):
        return _sat_T(T_K)[key]

    def rhs(T_K, y):
        L, G = y
        s = _sat_T(T_K)
        dvf, dvg = (_dT(lambda T: prop(T, k), T_K) for k in ("vf_m3_kg", "vg_m3_kg"))
        duf, dug = (_dT(lambda T: prop(T, k), T_K) for k in ("uf_kJ_kg", "ug_kJ_kg"))
        a = np.array([[s["vf_m3_kg"], s["vg_m3_kg"]],
                      [s["uf_kJ_kg"] - s["hg_kJ_kg"], s["ug_kJ_kg"] - s["hg_kJ_kg"]]])
        b = -np.array([L * dvf + G * dvg, L * duf + G * dug])
        return np.linalg.solve(a, b)

    T0 = s0["T_K"]
    T_end = st.saturation_temperature_K(0.9 * case["simulation"]["min_pressure_Pa"] / 1e6)
    solution = solve_ivp(rhs, (T0, T_end), [L0, G0], method="Radau", rtol=1e-12, atol=1e-10, dense_output=True)
    rows = []
    for t in times:
        target = L0 + G0 - rate * t
        if t == 0:
            T_K = T0
        else:
            T_K = brentq(lambda T: sum(solution.sol(T)) - target, T_end, T0, xtol=1e-12, rtol=1e-15)
        L, G = solution.sol(T_K)
        s = _sat_T(T_K)
        rows.append({"time_s": t, "temperature_K": T_K, "pressure_Pa": s["p_Pa"], "liquid_mass_kg": L,
                     "vapor_mass_kg": G, "liquid_volume_m3": L * s["vf_m3_kg"],
                     "flashed_mass_kg": L0 - L, "vented_mass_kg": rate * t})
    return rows


def _ab_coefficients(p_Pa, water_volume, vessel):
    """Åström-Bell e_ij of the (V_w, p) balances; derivatives by central differences."""
    step = 1e-5 * p_Pa

    def props(p):
        s = _sat_p(p)
        return np.array([1 / s["vg_m3_kg"], 1 / s["vf_m3_kg"], s["hg_kJ_kg"], s["hf_kJ_kg"], s["T_K"]])

    rs, rw, hs, hw, ts = props(p_Pa)
    d = (props(p_Pa + step) - props(p_Pa - step)) / (2 * step)
    steam_volume = vessel["volume_m3"] - water_volume
    e11 = rw - rs
    e12 = steam_volume * d[0] + water_volume * d[1]
    e21 = rw * hw - rs * hs
    e22 = (steam_volume * (hs * d[0] + rs * d[2]) + water_volume * (hw * d[1] + rw * d[3]) - vessel["volume_m3"]
           + vessel["metal_mass_kg"] * vessel["metal_cp_J_kg_K"] * d[4])
    return np.array([[e11, e12], [e21, e22]]), hs, hw


def astrom_bell_reference(case, times):
    """Åström & Bell drum balances in (V_w, p), Radau with tight tolerances.

    e11 dVw/dt + e12 dp/dt = q_f - q_s - q_d
    e21 dVw/dt + e22 dp/dt = Q + q_f h_f - q_s h_s - q_d h_w
    """
    vessel = case["vessel"]
    initial = case["initial"]
    schedule = [(0.0, dict(case["inputs"]))]
    for event in case["events"]:
        inputs = dict(schedule[-1][1])
        inputs.update(event["changes"])
        schedule.append((event["time_s"], inputs))

    def feed_h(inputs):
        return st.properties_pT(inputs["feed_pressure_Pa"] / 1e6, inputs["feed_temperature_K"])["h_kJ_kg"] * 1e3

    y = np.array([initial["liquid_volume_m3"], initial["pressure_Pa"]])
    edges = [*[t for t, _ in schedule[1:]], case["simulation"]["duration_s"]]
    pieces = []
    start = 0.0
    for (begin, inputs), end in zip(schedule, edges):
        hf = feed_h(inputs)

        def rhs(t, state, inputs=inputs, hf=hf):
            e, hs, hw = _ab_coefficients(state[1], state[0], vessel)
            mass = inputs["feed_mass_flow_kg_s"] - inputs["steam_mass_flow_kg_s"] - inputs["drain_mass_flow_kg_s"]
            energy = (inputs["heat_W"] + inputs["feed_mass_flow_kg_s"] * hf - inputs["steam_mass_flow_kg_s"] * hs
                      - inputs["drain_mass_flow_kg_s"] * hw)
            return np.linalg.solve(e, [mass, energy])

        solution = solve_ivp(rhs, (start, end), y, method="Radau", rtol=1e-11, atol=[1e-9, 1e-4], dense_output=True)
        pieces.append((start, end, solution))
        y, start = solution.y[:, -1], end
    rows = []
    for t in times:
        for begin, end, solution in pieces:
            if begin <= t <= end:
                water, pressure = solution.sol(t)
                rows.append({"time_s": t, "liquid_volume_m3": float(water), "pressure_Pa": float(pressure)})
                break
    return rows


def astrom_bell_initial_slope(case):
    """dp/dt and dV_w/dt just after the steam step (linear solve, no integration)."""
    vessel, initial = case["vessel"], case["initial"]
    inputs = dict(case["inputs"])
    inputs.update(case["events"][0]["changes"])
    e, hs, hw = _ab_coefficients(initial["pressure_Pa"], initial["liquid_volume_m3"], vessel)
    hf = st.properties_pT(inputs["feed_pressure_Pa"] / 1e6, inputs["feed_temperature_K"])["h_kJ_kg"] * 1e3
    rhs = [inputs["feed_mass_flow_kg_s"] - inputs["steam_mass_flow_kg_s"],
           inputs["heat_W"] + inputs["feed_mass_flow_kg_s"] * hf - inputs["steam_mass_flow_kg_s"] * hs]
    dV, dp = np.linalg.solve(e, rhs)
    return {"dVw_dt_m3_s": float(dV), "dp_dt_Pa_s": float(dp)}


def property_identities(temperatures=(300.0, 373.15, 450.0, 500.0, 550.0, 600.0)):
    """Thermodynamic identities on the IF97 saturation line used by the model."""
    rows = []
    for T_K in temperatures:
        s = st.saturation_properties(T_K=T_K)
        p = s["p_MPa"] * 1e3  # kPa: kJ/kg = kPa m3/kg
        dpdT = _dT(lambda T: st.saturation_pressure_MPa(T) * 1e3, T_K, 1e-3)
        clapeyron = s["hfg_kJ_kg"] / (T_K * (s["vg_m3_kg"] - s["vf_m3_kg"]))
        gibbs_f = s["hf_kJ_kg"] - T_K * s["sf_kJ_kg_K"]
        gibbs_g = s["hg_kJ_kg"] - T_K * s["sg_kJ_kg_K"]
        rows.append({"temperature_K": T_K,
                     "enthalpy_identity_liquid": abs(s["hf_kJ_kg"] - s["uf_kJ_kg"] - p * s["vf_m3_kg"])
                     / s["hf_kJ_kg"],
                     "enthalpy_identity_vapor": abs(s["hg_kJ_kg"] - s["ug_kJ_kg"] - p * s["vg_m3_kg"])
                     / s["hg_kJ_kg"],
                     "gibbs_equality": abs(gibbs_f - gibbs_g) / s["hfg_kJ_kg"],
                     "clapeyron": abs(dpdT - clapeyron) / clapeyron,
                     "tsat_psat_roundtrip_K": abs(st.saturation_temperature_K(s["p_MPa"]) - T_K)})
    return rows

"""Reproducible gravity-drained cases and independent closed-form references.

References here never import the production RHS, integrator or steady solver:
they use Torricelli's closed form, the quadruple-tank algebraic steady state,
matrix exponentials of linear(ised) models and exponential mixing laws.
Every generated trajectory is theoretical/synthetic, never a plant measurement.
"""
from __future__ import annotations

import copy
import math

import numpy as np
from scipy.linalg import expm

SCHEMA_VERSION = "dynamic-gravity-network/v1"
WATER = {"cp_J_kg_K": 4180.0, "density_kg_m3": 1000.0}
JOHANSSON_SOURCE = ("K. H. Johansson, \"The Quadruple-Tank Process: A Multivariable Laboratory Process "
                    "with an Adjustable Zero\", IEEE Transactions on Control Systems Technology 8(3):456-465, 2000; "
                    "punto de operación de fase mínima P-.")
# Valores transcritos (unidades del artículo: cm, s, V); cotejo con la fuente primaria pendiente.
JOHANSSON_P_MINUS = {
    "A_cm2": (28.0, 32.0, 28.0, 32.0), "a_cm2": (0.071, 0.057, 0.071, 0.057), "g_cm_s2": 981.0,
    "k_cm3_V_s": (3.33, 3.35), "gamma": (0.70, 0.60), "v_V": (3.00, 3.00),
    "published_levels_cm": (12.4, 12.7, 1.8, 1.4), "published_time_constants_s": (62.0, 90.0, 23.0, 30.0),
}


def _simulation(duration, interval, max_step, rtol, atol):
    return {"duration_s": duration, "output_interval_s": interval, "max_step_s": max_step, "rtol": rtol,
            "atol": atol, "method": "BDF", "min_temperature_K": 273.16, "max_temperature_K": 373.0}


def _tank(identifier, area, level, minimum, maximum, temperature=293.15, tracer=0.0):
    return {"id": identifier, "area_m2": area, "initial_level_m": level, "min_level_m": minimum,
            "max_level_m": maximum, "initial_temperature_K": temperature, "initial_tracer_mass_fraction": tracer}


def _orifice(identifier, source, target, area):
    return {"id": identifier, "source": source, "target": target, "law": "orifice", "effective_area_m2": area}


def _linear(identifier, source, target, resistance):
    return {"id": identifier, "source": source, "target": target, "law": "linear", "resistance_s_m2": resistance}


def _base(case_id, title, classification, source, notes):
    return {"schema_version": SCHEMA_VERSION, "case_id": case_id, "title": title,
            "provenance": {"classification": classification, "source": source, "notes": notes},
            "fluid": dict(WATER), "gravity_m_s2": 9.81, "tanks": [], "sources": [], "pumps": [],
            "outlets": [], "simulation": None, "events": []}


def torricelli_case():
    case = _base("torricelli-draining", "Vaciado de Torricelli hasta el 95 %", "analytical_limit",
                 "Ley de Torricelli con coeficiente de descarga incluido en el área efectiva; solución cerrada.",
                 "Caso límite propio: un tanque de 1 m2 drena por un orificio libre de 1e-3 m2 desde 2 m; "
                 "la parada terminal por nivel mínimo (5 % de h0) se compara con el tiempo analítico.")
    case["tanks"] = [_tank("Drum", 1.0, 2.0, 0.1, 3.0)]
    case["outlets"] = [_orifice("drain", "Drum", None, 1e-3)]
    case["simulation"] = _simulation(600.0, 5.0, 5.0, 1e-10, 1e-10)
    return case


def quadruple_tank_case():
    p = JOHANSSON_P_MINUS
    cm2 = 1e-4
    q = [k * v * 1e-6 for k, v in zip(p["k_cm3_V_s"], p["v_V"])]
    case = _base("johansson-quadruple-tank-p-minus", "Cuádruple tanque de Johansson, fase mínima P-",
                 "documented_adaptation", JOHANSSON_SOURCE,
                 "Parámetros A_i, a_i, k_i, gamma_i, v_i y g transcritos del artículo y convertidos de cm a SI; "
                 "valores transcritos; cotejo con la fuente primaria pendiente. Cada bomba se representa por su "
                 "caudal k_i*v_i (sin tensión ni curva). Adaptación: niveles iniciales, altura de 0,20 m, agua a "
                 "293,15 K y trazador son propios. El nivel publicado h3 = 1,8 cm no coincide con la solución "
                 "algebraica con estos parámetros (aprox. 1,63 cm); se registra como discrepancia conocida.")
    case["gravity_m_s2"] = p["g_cm_s2"] * 1e-2
    levels = (0.02, 0.18, 0.06, 0.004)
    case["tanks"] = [_tank(f"Tank{i + 1}", p["A_cm2"][i] * cm2, levels[i], 1e-4, 0.20) for i in range(4)]
    case["sources"] = [{"id": "Basin", "temperature_K": 293.15, "tracer_mass_fraction": 0.0}]
    g1, g2 = p["gamma"]
    case["pumps"] = [
        {"id": "Pump1", "source": "Basin", "volumetric_flow_m3_s": q[0], "split": {"Tank1": g1, "Tank4": 1 - g1}},
        {"id": "Pump2", "source": "Basin", "volumetric_flow_m3_s": q[1], "split": {"Tank2": g2, "Tank3": 1 - g2}}]
    a = [value * cm2 for value in p["a_cm2"]]
    case["outlets"] = [_orifice("out1", "Tank1", None, a[0]), _orifice("out2", "Tank2", None, a[1]),
                       _orifice("out3", "Tank3", "Tank1", a[2]), _orifice("out4", "Tank4", "Tank2", a[3])]
    case["simulation"] = _simulation(3000.0, 10.0, 10.0, 1e-10, 1e-12)
    return case


def linear_cascade_case():
    case = _base("linear-two-tank-cascade", "Cascada de dos tanques con descargas lineales", "analytical_limit",
                 "Modelo lineal afín de dos tanques en serie; solución por exponencial matricial.",
                 "Caso límite propio: bomba de 4e-3 m3/s al tanque 1; q = h/R con R1 = 200 y R2 = 400 s/m2; "
                 "constantes de tiempo A1 R1 = 100 s y A2 R2 = 80 s.")
    case["tanks"] = [_tank("Upper", 0.5, 0.2, 1e-3, 2.5), _tank("Lower", 0.2, 0.5, 1e-3, 2.5)]
    case["sources"] = [{"id": "Supply", "temperature_K": 293.15, "tracer_mass_fraction": 0.0}]
    case["pumps"] = [{"id": "Feed", "source": "Supply", "volumetric_flow_m3_s": 4e-3, "split": {"Upper": 1.0}}]
    case["outlets"] = [_linear("upper_to_lower", "Upper", "Lower", 200.0), _linear("lower_out", "Lower", None, 400.0)]
    case["simulation"] = _simulation(800.0, 5.0, 5.0, 1e-10, 1e-10)
    return case


def mixing_case():
    """Two tanks held at their exact closed-form steady levels; source step at 20 s."""
    case = _base("steady-level-mixing", "Mezcla con niveles estacionarios e inyección en la fuente",
                 "analytical_limit", "Respuesta exponencial de un mezclador perfecto, tau = m/mdot.",
                 "Caso límite propio: niveles iniciales en el estacionario cerrado; a t = 20 s la fuente pasa "
                 "a 333,15 K y fracción de trazador 1.")
    g = case["gravity_m_s2"]
    flow, split = 2e-3, {"MixA": 0.4, "MixB": 0.6}
    geometry = {"MixA": (0.5, 4e-4), "MixB": (0.3, 5e-4)}
    for identifier, (area, orifice) in geometry.items():
        level = (flow * split[identifier] / orifice) ** 2 / (2 * g)
        case["tanks"].append(_tank(identifier, area, level, 0.01, 1.0))
        case["outlets"].append(_orifice(identifier + "_out", identifier, None, orifice))
    case["sources"] = [{"id": "Feed", "temperature_K": 293.15, "tracer_mass_fraction": 0.0}]
    case["pumps"] = [{"id": "FeedPump", "source": "Feed", "volumetric_flow_m3_s": flow, "split": split}]
    case["events"] = [{"time_s": 20.0, "changes": {"sources": {"Feed": {"temperature_K": 333.15,
                                                                          "tracer_mass_fraction": 1.0}}}}]
    case["simulation"] = _simulation(600.0, 5.0, 5.0, 1e-9, 1e-9)
    return case


def example_cases():
    """Fresh copies of the cases stored in data/gravity_network_examples/."""
    return {"torricelli.json": torricelli_case(), "quadruple_tank_minimum_phase.json": quadruple_tank_case(),
            "linear_cascade.json": linear_cascade_case()}


# ----------------------------------------------------------------- referencias

def torricelli_level(case, times):
    """sqrt(h) = sqrt(h0) - (a/(2A)) sqrt(2g) t, valid while h > 0."""
    tank, outlet = case["tanks"][0], case["outlets"][0]
    slope = outlet["effective_area_m2"] / (2 * tank["area_m2"]) * math.sqrt(2 * case["gravity_m_s2"])
    root = math.sqrt(tank["initial_level_m"]) - slope * np.asarray(times, dtype=float)
    return root ** 2


def torricelli_time_to_level(case, level):
    tank, outlet = case["tanks"][0], case["outlets"][0]
    slope = outlet["effective_area_m2"] / (2 * tank["area_m2"]) * math.sqrt(2 * case["gravity_m_s2"])
    return (math.sqrt(tank["initial_level_m"]) - math.sqrt(level)) / slope


def _quadruple_parameters(case):
    tanks = {t["id"]: t for t in case["tanks"]}
    outlets = {o["source"]: o for o in case["outlets"]}
    pumps = {p["id"]: p for p in case["pumps"]}
    area = np.array([tanks[f"Tank{i}"]["area_m2"] for i in range(1, 5)])
    orifice = np.array([outlets[f"Tank{i}"]["effective_area_m2"] for i in range(1, 5)])
    q1, q2 = pumps["Pump1"]["volumetric_flow_m3_s"], pumps["Pump2"]["volumetric_flow_m3_s"]
    g1, g2 = pumps["Pump1"]["split"]["Tank1"], pumps["Pump2"]["split"]["Tank2"]
    return area, orifice, q1, q2, g1, g2, case["gravity_m_s2"]


def quadruple_tank_steady(case):
    """Closed form: h4 = ((1-g1) q1/a4)^2/(2g), h3 analogous, h1 and h2 with upstream inflow."""
    area, a, q1, q2, g1, g2, g = _quadruple_parameters(case)
    h4 = ((1 - g1) * q1 / a[3]) ** 2 / (2 * g)
    h3 = ((1 - g2) * q2 / a[2]) ** 2 / (2 * g)
    h1 = ((g1 * q1 + (1 - g2) * q2) / a[0]) ** 2 / (2 * g)
    h2 = ((g2 * q2 + (1 - g1) * q1) / a[1]) ** 2 / (2 * g)
    return np.array([h1, h2, h3, h4])


def quadruple_tank_time_constants(case, levels):
    """Johansson: T_i = (A_i/a_i) sqrt(2 h_i/g)."""
    area, a, *_, g = _quadruple_parameters(case)
    return area / a * np.sqrt(2 * np.asarray(levels, dtype=float) / g)


def _quadruple_linear_system(case, delta_q1):
    """Article's linearisation dx/dt = A x + b for a step delta_q1 in pump 1."""
    area, a, q1, q2, g1, g2, g = _quadruple_parameters(case)
    T = quadruple_tank_time_constants(case, quadruple_tank_steady(case))
    A = np.diag(-1.0 / T)
    A[0, 2] = area[2] / (area[0] * T[2])
    A[1, 3] = area[3] / (area[1] * T[3])
    b = np.array([g1 / area[0], 0.0, 0.0, (1 - g1) / area[3]]) * delta_q1
    return A, b


def quadruple_tank_step_responders(case):
    """Indices of tanks structurally reachable from a pump-1 step.

    Tank i responds if b_i != 0 or it depends (A[i, j] != 0) on a responding
    tank j. It is decided from the sparsity pattern of the linearisation, not
    by comparing a floating-point trajectory against zero.
    """
    A, b = _quadruple_linear_system(case, 1.0)
    responding = {i for i in range(4) if b[i] != 0.0}
    changed = True
    while changed:
        changed = False
        for i in range(4):
            if i not in responding and any(A[i, j] != 0.0 for j in responding if j != i):
                responding.add(i)
                changed = True
    return sorted(responding)


def quadruple_tank_linear_step(case, delta_q1, times):
    """Level deviations of the article's linearisation for a step in pump 1.

    dx/dt = A x + B du; A diagonal -1/T_i, couplings A3/(A1 T3) and A4/(A2 T4);
    x(t) from the exponential of the augmented matrix [[A, B du], [0, 0]].
    """
    A, b = _quadruple_linear_system(case, delta_q1)
    augmented = np.zeros((5, 5))
    augmented[:4, :4], augmented[:4, 4] = A, b
    start = np.zeros(5)
    start[4] = 1.0
    return np.array([(expm(augmented * t) @ start)[:4] for t in times])


def linear_cascade_reference(case, times):
    """Affine model dh/dt = M h + b solved with expm of the augmented matrix."""
    upper, lower = case["tanks"]
    r1 = next(o["resistance_s_m2"] for o in case["outlets"] if o["source"] == upper["id"])
    r2 = next(o["resistance_s_m2"] for o in case["outlets"] if o["source"] == lower["id"])
    q = case["pumps"][0]["volumetric_flow_m3_s"]
    augmented = np.array([[-1 / (upper["area_m2"] * r1), 0.0, q / upper["area_m2"]],
                          [1 / (lower["area_m2"] * r1), -1 / (lower["area_m2"] * r2), 0.0],
                          [0.0, 0.0, 0.0]])
    start = np.array([upper["initial_level_m"], lower["initial_level_m"], 1.0])
    return np.array([(expm(augmented * t) @ start)[:2] for t in times])


def mixing_reference(case, times):
    """Exponential step response per tank, tau = A h / q (held level)."""
    event = case["events"][0]
    new = event["changes"]["sources"]["Feed"]
    pump = case["pumps"][0]
    out = {}
    times = np.asarray(times, dtype=float)
    elapsed = np.clip(times - event["time_s"], 0.0, None)
    for tank in case["tanks"]:
        tau = tank["area_m2"] * tank["initial_level_m"] / (pump["volumetric_flow_m3_s"] * pump["split"][tank["id"]])
        decay = np.exp(-elapsed / tau)
        out[tank["id"]] = {
            "tau_s": tau,
            "temperature_K": new["temperature_K"] + (tank["initial_temperature_K"] - new["temperature_K"]) * decay,
            "tracer_mass_fraction": new["tracer_mass_fraction"]
            + (tank["initial_tracer_mass_fraction"] - new["tracer_mass_fraction"]) * decay}
    return out


def with_settings(case, **simulation):
    candidate = copy.deepcopy(case)
    candidate["simulation"].update(simulation)
    return candidate

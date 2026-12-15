"""Soplo único de Anzelius–Schumann: solución cerrada y casos del intercambiador.

Problema continuo (fluido en flujo pistón con una pared de capacidad finita, sin
conducción axial y sin película en el lado frío):

    C_f (dT/dt + u dT/dx) / L = G' (T_w - T)
    C_w  dT_w/dt / L          = G' (T - T_w)

con G' = G/L la conductancia por unidad de longitud, C_f = rho A L cp el
inventario de fluido en tránsito y C_w la capacidad total de la pared. Inicial
uniforme T0 y escalón de entrada a T_in en t = 0. Con

    xi  = G x / (m cp L),     tau = G (t - x/u) / C_w,

las ecuaciones quedan d(theta_f)/d(xi) = theta_w - theta_f (a tau fijo) y
d(theta_w)/d(tau) = theta_f - theta_w, con theta_f(0, tau) = 1 y
theta_w(xi, 0) = 0. La solución para tau >= 0 es

    theta_f = 1 - int_0^xi exp(-(s+tau)) I0(2 sqrt(s tau)) ds
    theta_w = theta_f - exp(-(xi+tau)) I0(2 sqrt(xi tau))

y theta = 0 para tau < 0 (el frente aún no llegó). Este módulo NO importa el
lado derecho ni el integrador de producción; solo construye casos y, para
traducir (x, t) a (xi, tau), lee G de ``_coefficients`` (solo lectura).
"""
from __future__ import annotations

import copy
import math

import numpy as np
from scipy.integrate import quad
from scipy.special import ive

SOURCES = ("A. Anzelius, Über Erwärmung vermittels durchströmender Medien, ZAMM 6 (1926) 291-294.",
           "T. E. W. Schumann, Heat transfer: a liquid flowing through a porous prism, "
           "J. Franklin Inst. 208 (1929) 405-416.",
           "W. M. Kays y A. L. London, Compact Heat Exchangers, McGraw-Hill (regeneradores, soplo único).")

# Parámetros físicos fijos (SI). La solución depende solo de (xi, tau).
LENGTH_M = 1.
CROSS_AREA_M2 = 1e-3
FLUID_DENSITY = 1000.
FLUID_CP = 4180.
FLOW_KG_S = .1               # tiempo de residencia L/u = rho A L / m = 10 s
HEAT_AREA_M2 = 1.
WALL_THICKNESS_M = 1e-3
WALL_CONDUCTIVITY = 50.      # media pared: 2 k A / e = 1e5 W/K
WALL_DENSITY = 8000.
INITIAL_K = 300.
INLET_K = 360.
OUTPUT_INTERVAL_S = .125
HORIZON_TAU_EXTRA = 5.       # horizonte en tau: xi_L + 5 sqrt(2 xi_L) + 2


def _kernel(s, tau):
    """exp(-(s+tau)) I0(2 sqrt(s tau)) sin desbordes: ive(0, z) = I0(z) e^-z."""
    z = 2. * math.sqrt(s * tau)
    return float(ive(0, z)) * math.exp(-(math.sqrt(s) - math.sqrt(tau)) ** 2)


def _quad(fun, a, b, centre=None):
    if b <= a:
        return 0.
    points = [centre] if centre is not None and a < centre < b else None
    value, _ = quad(fun, a, b, epsabs=1e-13, epsrel=1e-12, limit=400, points=points)
    return value


def schumann_fluid(xi, tau):
    """Temperatura adimensional del fluido theta_f(xi, tau) (Anzelius–Schumann)."""
    xi, tau = float(xi), float(tau)
    if xi < 0 or not math.isfinite(xi) or not math.isfinite(tau):
        raise ValueError("xi debe ser finito y no negativo; tau finito.")
    if tau < 0:
        return 0.
    # El núcleo en s tiene su máximo cerca de s = tau.
    return 1. - _quad(lambda s: _kernel(s, tau), 0., xi, centre=tau)


def schumann_wall(xi, tau):
    """Temperatura adimensional de la pared theta_w(xi, tau)."""
    xi, tau = float(xi), float(tau)
    if tau < 0:
        if xi < 0 or not math.isfinite(xi):
            raise ValueError("xi debe ser finito y no negativo; tau finito.")
        return 0.
    return schumann_fluid(xi, tau) - _kernel(xi, tau)


def schumann_fluid_tau_quadrature(xi, tau):
    """Forma alternativa (integral en tau) por la identidad J(x,y) + J(y,x) = 1 + K(x,y).

    theta_f = e^-(xi+tau) I0(2 sqrt(xi tau)) + int_0^tau e^-(xi+s) I0(2 sqrt(xi s)) ds.
    """
    xi, tau = float(xi), float(tau)
    if tau < 0:
        return 0.
    return _kernel(xi, tau) + _quad(lambda s: _kernel(xi, s), 0., tau, centre=xi)


def schumann_wall_series(xi, tau, terms=400):
    """Serie de Bessel (función Q de Marcum) para la pared, independiente de quad.

    theta_w = e^-(xi+tau) sum_{n>=1} (tau/xi)^(n/2) I_n(2 sqrt(xi tau)).
    """
    xi, tau = float(xi), float(tau)
    if tau <= 0:
        return 0.
    if xi == 0:
        return 1. - math.exp(-tau)
    z = 2. * math.sqrt(xi * tau)
    damp = math.exp(-(math.sqrt(xi) - math.sqrt(tau)) ** 2)
    ratio = math.sqrt(tau / xi)
    total = 0.
    for n in range(1, terms + 1):
        total += ratio ** n * float(ive(n, z))
    return total * damp


def _conductance(case):
    from dynamic_heat_exchanger import _coefficients  # solo lectura de G
    _, gh, gc, _, _ = _coefficients(case)
    return gh * case["cells"], gc * case["cells"]


def correspondence(case):
    """Parámetros continuos equivalentes del caso de producción (C_f, C_w, G, u, NTU)."""
    g = case["geometry"]
    fluid_capacity = case["hot_fluid"]["density_kg_m3"] * g["hot_cross_area_m2"] * g["length_m"] * case["hot_fluid"]["cp_J_kg_K"]
    area = .5 * (g["hot_heat_area_m2"] + g["cold_heat_area_m2"])
    wall_capacity = case["wall"]["density_kg_m3"] * area * case["wall"]["thickness_m"] * case["wall"]["cp_J_kg_K"]
    flow_capacity = case["inputs"]["hot_flow_kg_s"] * case["hot_fluid"]["cp_J_kg_K"]
    conductance, cold_conductance = _conductance(case)
    residence = fluid_capacity / flow_capacity
    return {"fluid_capacity_J_K": fluid_capacity, "wall_capacity_J_K": wall_capacity,
            "capacity_ratio": wall_capacity / fluid_capacity, "flow_capacity_W_K": flow_capacity,
            "conductance_W_K": conductance, "cold_conductance_W_K": cold_conductance,
            "ntu": conductance / flow_capacity, "residence_time_s": residence,
            "velocity_m_s": g["length_m"] / residence, "length_m": g["length_m"],
            "initial_K": case["initial"]["hot_temperature_K"] if not isinstance(case["initial"]["hot_temperature_K"], list)
            else case["initial"]["hot_temperature_K"][0],
            "inlet_K": case["inputs"]["hot_inlet_temperature_K"]}


def reduced_coordinates(case, x_m, time_s):
    p = correspondence(case)
    xi = p["conductance_W_K"] * x_m / (p["flow_capacity_W_K"] * p["length_m"])
    tau = p["conductance_W_K"] * (time_s - x_m / p["velocity_m_s"]) / p["wall_capacity_J_K"]
    return xi, tau


def horizon_s(ntu, capacity_ratio):
    """Duración que cubre la ruptura completa: tau_max = xi_L + 5 sqrt(2 xi_L) + 2."""
    tau_max = ntu + HORIZON_TAU_EXTRA * math.sqrt(2 * ntu) + 2.
    residence = FLUID_DENSITY * CROSS_AREA_M2 * LENGTH_M / FLOW_KG_S
    return residence * (1. + tau_max * capacity_ratio / ntu)


def single_blow_case(ntu, capacity_ratio, cells):
    """Caso dynamic-heat-exchanger/v1 con G = NTU m cp y C_w = capacity_ratio C_f."""
    from dynamic_heat_exchanger import default_case
    ntu, capacity_ratio = float(ntu), float(capacity_ratio)
    if not (ntu > 0 and capacity_ratio > 0 and math.isfinite(ntu) and math.isfinite(capacity_ratio)):
        raise ValueError("NTU y relación de capacidades deben ser positivos y finitos.")
    case = default_case()
    flow_capacity = FLOW_KG_S * FLUID_CP
    fluid_capacity = FLUID_DENSITY * CROSS_AREA_M2 * LENGTH_M * FLUID_CP
    half_wall = 2 * WALL_CONDUCTIVITY * HEAT_AREA_M2 / WALL_THICKNESS_M
    target = ntu * flow_capacity
    if target >= half_wall:
        raise ValueError("NTU demasiado alto para la media pared elegida.")
    film = 1. / (1. / target - 1. / half_wall)
    duration = round(horizon_s(ntu, capacity_ratio), 1)
    case.update(case_id=f"anzelius-schumann-single-blow-ntu{ntu:g}", cells=int(cells),
                title=f"Soplo único de Anzelius–Schumann, NTU {ntu:g}, C_w/C_f {capacity_ratio:g}")
    case["provenance"] = {
        "classification": "published_reproduction",
        "source": " | ".join(SOURCES),
        "notes": ("Se reproduce la solución cerrada publicada del soplo único (fluido en flujo pistón "
                  "más pared de capacidad finita sin conducción axial) para NTU = xi_L y C_w/C_f propios; "
                  "las propiedades dimensionales son sintéticas y solo fijan (xi, tau). Lado frío inerte: "
                  "película fría nula. Valores transcritos; cotejo con la fuente primaria pendiente "
                  "(no se tuvo acceso a las tablas originales). No es validación experimental ni "
                  "un intercambiador de dos corrientes publicado completo.")}
    case["geometry"].update(length_m=LENGTH_M, hot_cross_area_m2=CROSS_AREA_M2, cold_cross_area_m2=CROSS_AREA_M2,
                            hot_heat_area_m2=HEAT_AREA_M2, cold_heat_area_m2=HEAT_AREA_M2)
    case["hot_fluid"].update(density_kg_m3=FLUID_DENSITY, cp_J_kg_K=FLUID_CP)
    case["cold_fluid"].update(density_kg_m3=FLUID_DENSITY, cp_J_kg_K=FLUID_CP)
    wall_cp = capacity_ratio * fluid_capacity / (WALL_DENSITY * HEAT_AREA_M2 * WALL_THICKNESS_M)
    case["wall"].update(thickness_m=WALL_THICKNESS_M, conductivity_W_m_K=WALL_CONDUCTIVITY,
                        density_kg_m3=WALL_DENSITY, cp_J_kg_K=wall_cp)
    case["heat_transfer"].update(hot_h_W_m2_K=film / HEAT_AREA_M2, cold_h_W_m2_K=0.)
    case["initial"].update(hot_temperature_K=INITIAL_K, cold_temperature_K=INITIAL_K, wall_temperature_K=INITIAL_K)
    case["inputs"].update(hot_flow_kg_s=FLOW_KG_S, cold_flow_kg_s=FLOW_KG_S,
                          hot_inlet_temperature_K=INLET_K, cold_inlet_temperature_K=INITIAL_K)
    # A lo sumo 1200 muestras: respeta MAX_PROFILE_VALUES incluso con 128 celdas.
    interval = OUTPUT_INTERVAL_S * math.ceil(duration / (OUTPUT_INTERVAL_S * 1200))
    case["simulation"].update(duration_s=duration, output_interval_s=interval, max_step_s=1.,
                              rtol=1e-9, atol=1e-10, method="BDF", min_temperature_K=275., max_temperature_K=370.)
    case["events"] = []
    return case


def example_cases():
    return {"single_blow_ntu2.json": single_blow_case(2., 2., 32),
            "single_blow_ntu8.json": single_blow_case(8., 2., 32)}


def dimensionless_outlet(result):
    """Tiempos (s y t u/L) y theta del fluido y de la pared en la salida x = L."""
    case = result["configuration"]
    p = correspondence(case)
    t0, tin = p["initial_K"], p["inlet_K"]
    times = np.asarray([row["time_s"] for row in result["series"]], dtype=float)
    fluid = np.asarray([row["hot_outlet_temperature_K"] for row in result["series"]], dtype=float)
    wall = np.asarray([row["wall_temperature_K"][-1] for row in result["series"]], dtype=float)
    return {"time_s": times, "time_over_residence": times / p["residence_time_s"],
            "theta_fluid": (fluid - t0) / (tin - t0), "theta_wall": (wall - t0) / (tin - t0)}


def continuum_outlet(case, times_s, *, side="right"):
    """theta_f y theta_w continuos en x = L. ``side`` fija el límite en el frente tau = 0."""
    p = correspondence(case)
    fluid, wall = [], []
    for time in np.asarray(times_s, dtype=float):
        xi, tau = reduced_coordinates(case, p["length_m"], float(time))
        if abs(tau) < 1e-14:
            tau = 0. if side == "right" else -1.
        fluid.append(schumann_fluid(xi, tau))
        wall.append(schumann_wall(xi, tau))
    return np.asarray(fluid), np.asarray(wall)


def stored_fraction(case, time_s):
    """Fracción de (C_f + C_w)(T_in - T0) almacenada en el lecho continuo a time_s (integral en x)."""
    p = correspondence(case)
    length = p["length_m"]
    front = min(length, p["velocity_m_s"] * time_s)

    def fluid(x):
        return schumann_fluid(*reduced_coordinates(case, x, time_s))

    def wall(x):
        return schumann_wall(*reduced_coordinates(case, x, time_s))
    fluid_mean = (_quad(fluid, 0., front)) / length
    wall_mean = (_quad(wall, 0., front)) / length
    total = p["fluid_capacity_J_K"] + p["wall_capacity_J_K"]
    return (p["fluid_capacity_J_K"] * fluid_mean + p["wall_capacity_J_K"] * wall_mean) / total

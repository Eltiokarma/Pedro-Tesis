"""Intercambiador de dos corrientes con pared: solución continua por transformada de Laplace.

Problema continuo (equivale al límite N -> infinito de ``dynamic-heat-exchanger/v1``),
por unidad de longitud, con c = C/L y g = G/L:

    c_h dT_h/dt + W_h dT_h/dx       = g_h (T_w - T_h)
    c_c dT_c/dt + s_c W_c dT_c/dx   = g_c (T_w - T_c)      (s_c = +1 cocorriente, -1 contracorriente)
    c_w dT_w/dt                     = g_h (T_h - T_w) + g_c (T_c - T_w)

Estado inicial uniforme T0 y un escalón en la entrada de UNO de los fluidos en
t = 0 (el otro queda en T0). En el dominio de Laplace la pared se elimina de forma
algebraica, T_w = (g_h T_h + g_c T_c)/(s c_w + g_h + g_c), y queda un sistema lineal
2x2 en x con las dos condiciones de entrada: en contracorriente por modos propios
anclados (cada exponencial se normaliza en el extremo donde no crece) y en
cocorriente con exp(M L) en forma cerrada. Con c_h = c_c = 0
el modelo es el del intercambiador gas-gas dominado por la pared que resolvió por
Laplace F. E. Romie (contracorriente, 1984); con c_h, c_c > 0 es exactamente el
continuo del módulo de producción. Las transformadas se invierten con dos métodos
independientes: Talbot fijo (Abate-Valkó) y Euler (Abate-Whitt).

Este módulo NO importa el lado derecho, el validador, el constructor de coeficientes
ni el integrador de producción: recalcula G, C y W desde el JSON del caso.
"""
from __future__ import annotations

import copy
import math

import numpy as np

SOURCES = ("F. E. Romie, Transient response of the counterflow heat exchanger, "
           "ASME J. Heat Transfer 106 (1984) 620-626 (formulación gas-gas con capacidad de los fluidos "
           "despreciable frente a la pared; solución por transformada de Laplace).",
           "W. Roetzel e Y. Xuan, Dynamic Behaviour of Heat Exchangers, WIT Press (1999) "
           "(modelo con capacidad de fluidos y pared; soluciones en el dominio de Laplace).",
           "J. Abate y P. P. Valkó, Multi-precision Laplace transform inversion, "
           "Int. J. Numer. Meth. Eng. 60 (2004) 979-993 (Talbot fijo).",
           "J. Abate y W. Whitt, A unified framework for numerically inverting Laplace transforms, "
           "INFORMS J. Computing 18 (2006) 408-421 (algoritmo de Euler).")

# Parámetros físicos comunes (SI). Gas a baja presión frente a una pared metálica:
# C_f / C_w = 1e-4, de modo que el caso queda en el régimen de Romie (fluidos casi sin
# inventario) sin dejar de ser el continuo exacto del módulo de producción.
LENGTH_M = 1.
CROSS_AREA_M2 = .01
GAS_DENSITY = .1
GAS_CP = 1000.
HEAT_AREA_M2 = 1.
WALL_THICKNESS_M = 2.5e-3
WALL_CONDUCTIVITY = 50.       # media pared: 2 k A / e = 4e4 W/K
WALL_DENSITY = 8000.
WALL_CP = 500.                # C_w = 8000 * 1 * 2.5e-3 * 500 = 1e4 J/K
OUTPUT_INTERVAL_S = 2.5

# Casos: caudales, conductancias totales lado-pared (G = película en serie con media
# pared), fluido perturbado y temperaturas. Elegidos aquí (no son valores tabulados
# de una publicación); la duración cubre la relajación a menos de 1e-6 del estacionario.
CASE_SPECS = {
    "counter_balanced": {
        "flow_arrangement": "counter_current", "hot_flow_kg_s": .05, "cold_flow_kg_s": .05,
        "hot_conductance_W_K": 100., "cold_conductance_W_K": 100., "stepped": "hot",
        "initial_K": 300., "step_to_K": 360., "duration_s": 2500.,
        "title": "Contracorriente equilibrado gas-gas con pared dominante (NTU_h = NTU_c = 2), escalón caliente"},
    "counter_unbalanced_cold_step": {
        "flow_arrangement": "counter_current", "hot_flow_kg_s": .05, "cold_flow_kg_s": .1,
        "hot_conductance_W_K": 150., "cold_conductance_W_K": 100., "stepped": "cold",
        "initial_K": 340., "step_to_K": 300., "duration_s": 2500.,
        "title": "Contracorriente desequilibrado (C_r = 0,5; NTU_h = 3, NTU_c = 1), escalón frío"},
    "co_current_balanced": {
        "flow_arrangement": "co_current", "hot_flow_kg_s": .05, "cold_flow_kg_s": .05,
        "hot_conductance_W_K": 100., "cold_conductance_W_K": 100., "stepped": "hot",
        "initial_K": 300., "step_to_K": 360., "duration_s": 2000.,
        "title": "Cocorriente equilibrado gas-gas con pared dominante (NTU_h = NTU_c = 2), escalón caliente"},
}


# --------------------------------------------------------------------------- parámetros

def continuum_parameters(case, *, romie_limit=False):
    """C, G y W totales del continuo, recalculados desde el JSON del caso (sin producción).

    ``romie_limit`` anula la capacidad de ambos fluidos (formulación de Romie).
    """
    g, w, ht = case["geometry"], case["wall"], case["heat_transfer"]
    area = .5 * (g["hot_heat_area_m2"] + g["cold_heat_area_m2"])
    half_wall = 2. * w["conductivity_W_m_K"] * area / w["thickness_m"]
    out = {"length_m": g["length_m"], "wall_capacity_J_K": w["density_kg_m3"] * area * w["thickness_m"] * w["cp_J_kg_K"],
           "counter": case["flow_arrangement"] == "counter_current"}
    for side in ("hot", "cold"):
        cp = case[side + "_fluid"]["cp_J_kg_K"]
        film = ht[side + "_h_W_m2_K"] * g[side + "_heat_area_m2"]
        if film <= 0:
            raise ValueError("La referencia de dos corrientes requiere películas positivas en ambos lados.")
        out[side + "_conductance_W_K"] = 1. / (1. / film + 1. / half_wall)
        out[side + "_fluid_capacity_J_K"] = 0. if romie_limit else (
            case[side + "_fluid"]["density_kg_m3"] * g[side + "_cross_area_m2"] * g["length_m"] * cp)
        out[side + "_flow_capacity_W_K"] = case["inputs"][side + "_flow_kg_s"] * cp
        if out[side + "_flow_capacity_W_K"] <= 0:
            raise ValueError("La referencia requiere caudales positivos en ambos lados.")
    return out


def dimensionless_groups(case):
    p = continuum_parameters(case)
    wh, wc = p["hot_flow_capacity_W_K"], p["cold_flow_capacity_W_K"]
    gh, gc = p["hot_conductance_W_K"], p["cold_conductance_W_K"]
    ua = 1. / (1. / gh + 1. / gc)
    return {"NTU_hot": gh / wh, "NTU_cold": gc / wc, "capacity_rate_ratio": min(wh, wc) / max(wh, wc),
            "NTU_overall": ua / min(wh, wc), "UA_W_K": ua,
            "wall_time_constant_s": p["wall_capacity_J_K"] / min(wh, wc),
            "fluid_over_wall_capacity_hot": p["hot_fluid_capacity_J_K"] / p["wall_capacity_J_K"],
            "fluid_over_wall_capacity_cold": p["cold_fluid_capacity_J_K"] / p["wall_capacity_J_K"],
            "hot_residence_s": p["hot_fluid_capacity_J_K"] / wh, "cold_residence_s": p["cold_fluid_capacity_J_K"] / wc}


# --------------------------------------------------------------------------- Laplace

def laplace_outlets(s, p, stepped):
    """Transformadas de las salidas (T_h(L), T_c,out) para un escalón unitario en ``stepped``.

    ``s`` puede ser un arreglo complejo. Devuelve también la transformada de la energía
    externa acumulada integral de [W_h (T_h,in - T_h,out) + W_c (T_c,in - T_c,out)] dt.
    """
    s = np.asarray(s, dtype=complex)
    gh, gc = p["hot_conductance_W_K"] / p["length_m"], p["cold_conductance_W_K"] / p["length_m"]
    ch, cc = p["hot_fluid_capacity_J_K"] / p["length_m"], p["cold_fluid_capacity_J_K"] / p["length_m"]
    cw = p["wall_capacity_J_K"] / p["length_m"]
    wh, wc, length = p["hot_flow_capacity_W_K"], p["cold_flow_capacity_W_K"], p["length_m"]
    den = s * cw + gh + gc
    ah, ac = gh / den, gc / den
    sign = -1. if p["counter"] else 1.     # dT_c/dx = sign * (...)/W_c
    m11 = (-(s * ch + gh) + gh * ah) / wh
    m12 = gh * ac / wh
    m21 = sign * gc * ah / wc
    m22 = sign * (-(s * cc + gc) + gc * ac) / wc
    half_trace = .5 * (m11 + m22)
    root = np.sqrt(half_trace * half_trace - (m11 * m22 - m12 * m21))
    lam1, lam2 = half_trace - root, half_trace + root
    swap = lam1.real > lam2.real
    lam1, lam2 = np.where(swap, lam2, lam1), np.where(swap, lam1, lam2)
    hot_in = 1. / s if stepped == "hot" else 0. * s
    cold_in = 1. / s if stepped == "cold" else 0. * s
    if not p["counter"]:
        # Cocorriente: ambas condiciones en x = 0; y(L) = exp(M L) y(0) con la fórmula cerrada
        # exp(M L) = e^(hL) [cosh(qL) I + sinh(qL)/q (M - h I)], estable si q -> 0 (autovalor doble).
        q = root * length
        small = np.abs(q) < 1e-6
        safe = np.where(small, 1., q)
        shq = np.where(small, length * (1. + q * q / 6.), np.sinh(safe) / safe * length)
        chq, growth = np.cosh(q), np.exp(half_trace * length)
        hot_out = growth * ((chq + shq * (m11 - half_trace)) * hot_in + shq * m12 * cold_in)
        cold_out = growth * (shq * m21 * hot_in + (chq + shq * (m22 - half_trace)) * cold_in)
    else:
        # Contracorriente: modos propios anclados (modo 1 en x = 0, modo 2 en x = L), de modo que
        # ninguna exponencial crece; autovectores (m12, lam - m11), con m12 != 0 si ambas películas > 0.
        v1h, v1c, v2h, v2c = m12, lam1 - m11, m12, lam2 - m11
        e1, e2 = np.exp(lam1 * length), np.exp(-lam2 * length)
        # Filas: T_h(0) = hot_in;  T_c(L) = cold_in.
        a11, a12, a21, a22 = v1h, v2h * e2, v1c * e1, v2c
        det = a11 * a22 - a12 * a21
        alpha = (hot_in * a22 - a12 * cold_in) / det
        beta = (a11 * cold_in - a21 * hot_in) / det
        hot_out = alpha * v1h * e1 + beta * v2h
        cold_out = alpha * v1c + beta * v2c * e2
    energy = (wh * (hot_in - hot_out) + wc * (cold_in - cold_out)) / s
    return hot_out, cold_out, energy


def _talbot(transform, times, terms=32):
    """Talbot fijo de Abate y Valkó (2004), vectorizado en t."""
    t = np.asarray(times, dtype=float)[:, None]
    r = 2. * terms / (5. * t)
    theta = np.arange(1, terms) * math.pi / terms
    cot = 1. / np.tan(theta)
    nodes = np.concatenate((r + 0j, r * theta * (cot + 1j)), axis=1)
    weights = np.concatenate((np.full_like(r, .5) + 0j,
                              np.broadcast_to(1. + 1j * (theta + (theta * cot - 1.) * cot), (len(t), terms - 1))), axis=1)
    values = transform(nodes)
    return [(r[:, 0] / terms) * np.sum((np.exp(t * nodes) * weights * v).real, axis=1) for v in values]


def _euler(transform, times, terms=18):
    """Algoritmo de Euler de Abate y Whitt (2006), vectorizado en t."""
    t = np.asarray(times, dtype=float)[:, None]
    xi = np.zeros(2 * terms + 1)
    xi[0], xi[1:terms + 1], xi[2 * terms] = .5, 1., 2. ** -terms
    for k in range(1, terms):
        xi[2 * terms - k] = xi[2 * terms - k + 1] + 2. ** -terms * math.comb(terms, k)
    k = np.arange(2 * terms + 1)
    eta = (-1.) ** k * xi
    nodes = (terms * math.log(10.) / 3. + 1j * math.pi * k)[None, :] / t
    values = transform(nodes)
    return [10. ** (terms / 3.) / t[:, 0] * np.sum(eta * v.real, axis=1) for v in values]


def outlet_reference(case, times, *, method="talbot", romie_limit=False):
    """Respuesta continua adimensional theta = (T - T0)/(T_escalón - T0) en ambas salidas.

    Devuelve theta_h(L, t), theta_c(salida, t) y la energía externa acumulada en J por K de
    escalón. Válida para t > 0; con capacidad de fluido > 0 exige t mucho mayor que el
    tiempo de residencia (los frentes de entrada viajan con retardo).
    """
    times = np.asarray(times, dtype=float)
    if times.ndim != 1 or np.any(~np.isfinite(times)) or np.any(times <= 0):
        raise ValueError("La inversión requiere tiempos finitos y positivos.")
    p = continuum_parameters(case, romie_limit=romie_limit)
    stepped = stepped_side(case)
    invert = {"talbot": _talbot, "euler": _euler}[method]
    hot, cold, energy = invert(lambda s: laplace_outlets(s, p, stepped), times)
    return {"theta_hot_outlet": hot, "theta_cold_outlet": cold, "external_energy_J_per_K": energy}


def stepped_side(case):
    """Fluido cuya entrada difiere del estado inicial uniforme (el otro debe quedar en T0)."""
    t0 = uniform_initial(case)
    hot = case["inputs"]["hot_inlet_temperature_K"] - t0
    cold = case["inputs"]["cold_inlet_temperature_K"] - t0
    if case["events"] or (hot != 0) == (cold != 0):
        raise ValueError("La referencia exige un único escalón en t = 0 y ningún evento posterior.")
    return "hot" if hot != 0 else "cold"


def uniform_initial(case):
    values = {float(v) for key in ("hot_temperature_K", "cold_temperature_K", "wall_temperature_K")
              for v in np.atleast_1d(case["initial"][key])}
    if len(values) != 1:
        raise ValueError("La referencia exige un estado inicial uniforme.")
    return values.pop()


def steady_outlets(case):
    """Estacionario continuo por efectividad-NTU (forma cerrada), en theta."""
    g = dimensionless_groups(case)
    p = continuum_parameters(case)
    wh, wc = p["hot_flow_capacity_W_K"], p["cold_flow_capacity_W_K"]
    cr, ntu = g["capacity_rate_ratio"], g["NTU_overall"]
    if case["flow_arrangement"] == "co_current":
        eff = -math.expm1(-ntu * (1 + cr)) / (1 + cr)
    elif abs(1 - cr) < 1e-12:
        eff = ntu / (1 + ntu)
    else:
        f = math.exp(-ntu * (1 - cr))
        eff = (1 - f) / (1 - cr * f)
    heat = eff * min(wh, wc)    # del fluido perturbado (theta = 1) al otro (theta = 0)
    if stepped_side(case) == "hot":
        return {"theta_hot_outlet": 1. - heat / wh, "theta_cold_outlet": heat / wc, "effectiveness": eff}
    return {"theta_hot_outlet": heat / wh, "theta_cold_outlet": 1. - heat / wc, "effectiveness": eff}


def initial_jumps_romie(case):
    """Valores en t = 0+ del límite de Romie: la pared aún está en T0.

    El fluido perturbado sale con e^-NTU de su lado; el otro no cambia.
    """
    g = dimensionless_groups(case)
    if stepped_side(case) == "hot":
        return {"theta_hot_outlet": math.exp(-g["NTU_hot"]), "theta_cold_outlet": 0.}
    return {"theta_hot_outlet": 0., "theta_cold_outlet": math.exp(-g["NTU_cold"])}


# --------------------------------------------------------------------------- casos

def two_stream_case(name, cells):
    """Caso ``dynamic-heat-exchanger/v1`` del intercambiador de dos corrientes ``name``."""
    from dynamic_heat_exchanger import default_case
    spec = CASE_SPECS[name]
    case = default_case()
    half_wall = 2 * WALL_CONDUCTIVITY * HEAT_AREA_M2 / WALL_THICKNESS_M
    films = {}
    for side in ("hot", "cold"):
        target = spec[side + "_conductance_W_K"]
        if not 0 < target < half_wall:
            raise ValueError("Conductancia objetivo fuera de rango para la media pared.")
        films[side] = 1. / (1. / target - 1. / half_wall) / HEAT_AREA_M2
    t0, step = spec["initial_K"], spec["step_to_K"]
    case.update(case_id=f"two-stream-wall-dominated-{name.replace('_', '-')}", cells=int(cells),
                title=spec["title"], flow_arrangement=spec["flow_arrangement"])
    case["provenance"] = {
        "classification": "analytical_limit",
        "source": " | ".join(SOURCES[:2]),
        "notes": ("Intercambiador de dos corrientes con pared de capacidad finita, sin conducción axial, "
                  "estado inicial uniforme y escalón de una entrada en t = 0: la formulación del intercambiador "
                  "gas-gas dominado por la pared resuelta por Laplace en la literatura (Romie 1984; Roetzel y "
                  "Xuan 1999). Descripción de las fuentes transcrita; cotejo con la fuente primaria pendiente. "
                  "Los valores numéricos (caudales, conductancias, capacidades, temperaturas) son propios: no son "
                  "valores tabulados de una publicación, por eso el caso no es una reproducción publicada completa. "
                  "La referencia es la solución continua por Laplace con la capacidad de ambos fluidos incluida, "
                  "invertida con Talbot y Euler. No es validación experimental ni comparación con otro simulador.")}
    case["geometry"].update(length_m=LENGTH_M, hot_cross_area_m2=CROSS_AREA_M2, cold_cross_area_m2=CROSS_AREA_M2,
                            hot_heat_area_m2=HEAT_AREA_M2, cold_heat_area_m2=HEAT_AREA_M2)
    for side in ("hot_fluid", "cold_fluid"):
        case[side].update(density_kg_m3=GAS_DENSITY, cp_J_kg_K=GAS_CP)
    case["wall"].update(thickness_m=WALL_THICKNESS_M, conductivity_W_m_K=WALL_CONDUCTIVITY,
                        density_kg_m3=WALL_DENSITY, cp_J_kg_K=WALL_CP)
    case["heat_transfer"].update(hot_h_W_m2_K=films["hot"], cold_h_W_m2_K=films["cold"])
    case["initial"].update(hot_temperature_K=t0, cold_temperature_K=t0, wall_temperature_K=t0)
    case["inputs"].update(hot_flow_kg_s=spec["hot_flow_kg_s"], cold_flow_kg_s=spec["cold_flow_kg_s"],
                          hot_inlet_temperature_K=step if spec["stepped"] == "hot" else t0,
                          cold_inlet_temperature_K=step if spec["stepped"] == "cold" else t0)
    case["simulation"].update(duration_s=spec["duration_s"], output_interval_s=OUTPUT_INTERVAL_S, max_step_s=10.,
                              rtol=1e-9, atol=1e-10, method="BDF", min_temperature_K=275., max_temperature_K=370.)
    case["events"] = []
    return case


def example_cases():
    return {f"{name}.json": two_stream_case(name, 32) for name in CASE_SPECS}


def dimensionless_outlets(result):
    """Tiempos y theta de ambas salidas de un resultado de producción."""
    case = result["configuration"]
    t0 = uniform_initial(case)
    side = stepped_side(case)
    amplitude = case["inputs"][side + "_inlet_temperature_K"] - t0
    times = np.asarray([row["time_s"] for row in result["series"]], dtype=float)
    hot = np.asarray([row["hot_outlet_temperature_K"] for row in result["series"]], dtype=float)
    cold = np.asarray([row["cold_outlet_temperature_K"] for row in result["series"]], dtype=float)
    energy = np.asarray([row["cumulative_external_energy_J"] for row in result["series"]], dtype=float)
    return {"time_s": times, "time_over_wall_constant": times / dimensionless_groups(case)["wall_time_constant_s"],
            "theta_hot_outlet": (hot - t0) / amplitude, "theta_cold_outlet": (cold - t0) / amplitude,
            "external_energy_J_per_K": energy / amplitude, "step_amplitude_K": amplitude}


def copy_case(case, **simulation):
    out = copy.deepcopy(case)
    out["simulation"].update(simulation)
    return out

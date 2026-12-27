"""Casos de ``dynamic-reactor/v2`` y referencias independientes del integrador.

Las referencias no llaman al RHS, al validador, al jacobiano ni a
``steady_state`` de producción: se reconstruyen desde los parámetros del caso
con fórmulas cerradas (Bateman, paralelas de distinto orden), raíces algebraicas
(brentq), jacobianos escritos a mano, exponencial de matriz y álgebra lineal
(espacio nulo izquierdo de ν). Solo la construcción de casos parte de
``default_case()``.
"""
from __future__ import annotations

import copy
import math

import numpy as np
from scipy.linalg import expm, null_space
from scipy.optimize import brentq

KLATT_ENGELL_SOURCE = (
    "Klatt, K.-U. y Engell, S. (1998), Gain-scheduling trajectory control of a continuous stirred tank reactor, "
    "Computers & Chemical Engineering 22(4-5), 491-502; mismo modelo y parámetros en Chen, Kremling y Allgöwer "
    "(1995), Nonlinear predictive control of a benchmark CSTR, Proc. 3rd European Control Conference. "
    "Esquema de Van de Vusse: ciclopentadieno (A) → ciclopentenol (B) → ciclopentanodiol (C); 2A → diciclopentadieno (D).")
KLATT_ENGELL_NOTES = (
    "Adaptación documentada; parámetros y punto nominal transcritos de memoria, cotejo con la fuente primaria pendiente. "
    "Conversión a SI: k10=k20=1,287e12 1/h=3,575e8 1/s; k30=9,043e9 L/(mol h)=2,5119e3 m3/(mol s); E/R=9758,3, "
    "9758,3 y 8560 K; dH_AB=+4,2, dH_BC=-11,0 y dH_AD=-41,85 kJ/mol (por mol de avance con la tasa k3 c_A^2, "
    "A→½D); rho=0,9342 kg/L; Cp=3,01 kJ/(kg K); kw·A_R=4032 kJ/(h m2 K)·0,215 m2=240,8 W/K; V_R=10 L; "
    "m_K=5 kg; C_PK=2,0 kJ/(kg K); c_A0=5,10 mol/L; theta_0=104,9 °C=378,05 K. Nominal publicado con "
    "F/V_R=14,19 1/h y Q_K=-1113,5 kJ/h: c_A=2,14 mol/L, c_B=1,09 mol/L, theta=114,2 °C, theta_K=112,9 °C. "
    "Diferencias con la fuente: se agregan C, D y el agua (W, en exceso, orden 0, concentración de alimentación "
    "propia de 40000 mol/m3) para cerrar los balances de elementos; la camisa no tiene caudal (Q_K directo); "
    "límites de parada, duración, tolerancias y escenarios propios. Datos sintéticos.")
# Parámetros en sus unidades originales (h, L, mol, kJ, kg, °C).
KLATT_ENGELL_PUBLISHED = {
    "k10_1_h": 1.287e12, "k20_1_h": 1.287e12, "k30_L_mol_h": 9.043e9, "E1_R_K": 9758.3, "E2_R_K": 9758.3,
    "E3_R_K": 8560., "dH_AB_kJ_mol": 4.2, "dH_BC_kJ_mol": -11.0, "dH_AD_kJ_mol": -41.85, "rho_kg_L": .9342,
    "Cp_kJ_kg_K": 3.01, "kw_kJ_h_m2_K": 4032., "A_R_m2": .215, "V_R_L": 10., "m_K_kg": 5., "C_PK_kJ_kg_K": 2.,
    "c_A0_mol_L": 5.10, "theta_0_C": 104.9, "nominal_F_over_V_1_h": 14.19, "nominal_Q_K_kJ_h": -1113.5,
    "nominal_c_A_mol_L": 2.14, "nominal_c_B_mol_L": 1.09, "nominal_theta_C": 114.2, "nominal_theta_K_C": 112.9}
WATER_FEED_MOL_M3 = 40000.
FORMULAS = {"A": {"C": 5, "H": 6}, "B": {"C": 5, "H": 8, "O": 1}, "C": {"C": 5, "H": 10, "O": 2},
            "D": {"C": 10, "H": 12}, "W": {"H": 2, "O": 1}}


def van_de_vusse_case():
    from dynamic_reactor_v2 import default_case
    p = KLATT_ENGELL_PUBLISHED
    case = default_case()
    case.update(case_id="van-de-vusse-klatt-engell", title="CSTR de Van de Vusse con camisa (Klatt y Engell, adaptación SI)")
    case["provenance"] = {"classification": "documented_adaptation", "source": KLATT_ENGELL_SOURCE, "notes": KLATT_ENGELL_NOTES}
    case["reactor"] = {"volume_m3": p["V_R_L"] / 1000., "density_kg_m3": p["rho_kg_L"] * 1000.,
                       "cp_J_kg_K": p["Cp_kJ_kg_K"] * 1000., "ua_W_K": p["kw_kJ_h_m2_K"] * p["A_R_m2"] / 3.6}
    case["species"] = [{"id": s, "elements": dict(f)} for s, f in FORMULAS.items()]
    case["reactions"] = [
        {"id": "AB", "stoichiometry": {"A": -1., "W": -1., "B": 1.}, "orders": {"A": 1.},
         "pre_exponential_factor_SI": p["k10_1_h"] / 3600., "activation_temperature_K": p["E1_R_K"],
         "heat_of_reaction_J_mol": p["dH_AB_kJ_mol"] * 1000.},
        {"id": "BC", "stoichiometry": {"B": -1., "W": -1., "C": 1.}, "orders": {"B": 1.},
         "pre_exponential_factor_SI": p["k20_1_h"] / 3600., "activation_temperature_K": p["E2_R_K"],
         "heat_of_reaction_J_mol": p["dH_BC_kJ_mol"] * 1000.},
        {"id": "AD", "stoichiometry": {"A": -1., "D": .5}, "orders": {"A": 2.},
         "pre_exponential_factor_SI": p["k30_L_mol_h"] / 1000. / 3600., "activation_temperature_K": p["E3_R_K"],
         "heat_of_reaction_J_mol": p["dH_AD_kJ_mol"] * 1000.}]
    case["jacket"] = {"mode": "dynamic", "mass_kg": p["m_K_kg"], "cp_J_kg_K": p["C_PK_kJ_kg_K"] * 1000.}
    case["initial"] = {"concentrations_mol_m3": {"A": p["nominal_c_A_mol_L"] * 1000., "B": p["nominal_c_B_mol_L"] * 1000.,
                                                 "C": 0., "D": 0., "W": WATER_FEED_MOL_M3},
                       "temperature_K": p["nominal_theta_C"] + 273.15, "jacket_temperature_K": p["nominal_theta_K_C"] + 273.15}
    case["inputs"] = {"flow_m3_s": p["nominal_F_over_V_1_h"] * p["V_R_L"] / 1000. / 3600.,
                      "feed_concentrations_mol_m3": {"A": p["c_A0_mol_L"] * 1000., "B": 0., "C": 0., "D": 0.,
                                                     "W": WATER_FEED_MOL_M3},
                      "feed_temperature_K": p["theta_0_C"] + 273.15, "external_heat_W": 0., "coolant_flow_kg_s": 0.,
                      "coolant_inlet_temperature_K": p["nominal_theta_K_C"] + 273.15,
                      "coolant_heat_W": p["nominal_Q_K_kJ_h"] / 3.6}
    case["simulation"] = {"duration_s": 3600., "output_interval_s": 5., "max_step_s": 5., "rtol": 1e-10, "atol": 1e-10,
                          "method": "BDF", "min_temperature_K": 250., "max_temperature_K": 500.}
    case["events"] = []
    return case


def _isomers(ids):
    return [{"id": s, "elements": {"C": 4, "H": 8}} for s in ids]


def _k0_for(k_at_t, ear, temperature):
    return k_at_t * math.exp(ear / temperature)


def series_batch_case(k1=2e-3, k2=1e-3, *, case_id="analytical-series-batch"):
    """A→B→C isoterma en lote (ΔH=0, UA=0): solución de Bateman."""
    from dynamic_reactor_v2 import default_case
    case = default_case()
    case.update(case_id=case_id, title="Serie A→B→C isoterma en lote")
    case["provenance"] = {"classification": "analytical_limit", "source": "Solución cerrada de Bateman para A→B→C de primer orden.",
                          "notes": "Parámetros sintéticos; ΔH=0, UA=0 y q=0 hacen T constante."}
    case["species"] = _isomers("ABC")
    case["reactions"] = [
        {"id": "r1", "stoichiometry": {"A": -1., "B": 1.}, "orders": {"A": 1.}, "pre_exponential_factor_SI": _k0_for(k1, 5000., 300.),
         "activation_temperature_K": 5000., "heat_of_reaction_J_mol": 0.},
        {"id": "r2", "stoichiometry": {"B": -1., "C": 1.}, "orders": {"B": 1.}, "pre_exponential_factor_SI": _k0_for(k2, 6000., 300.),
         "activation_temperature_K": 6000., "heat_of_reaction_J_mol": 0.}]
    case["reactor"]["ua_W_K"] = 0.
    case["jacket"] = {"mode": "prescribed"}
    case["initial"] = {"concentrations_mol_m3": {"A": 1000., "B": 0., "C": 0.}, "temperature_K": 300.}
    case["inputs"] = {"flow_m3_s": 0., "feed_concentrations_mol_m3": {"A": 0., "B": 0., "C": 0.}, "feed_temperature_K": 300.,
                      "external_heat_W": 0., "coolant_temperature_K": 300.}
    case["simulation"].update(duration_s=5000., output_interval_s=10., max_step_s=10.)
    return case


def parallel_batch_case(k1=1e-3, k2=2e-6):
    """A→B (orden 1) y A→C (orden 2) en paralelo, isotermas en lote."""
    case = series_batch_case(case_id="analytical-parallel-batch")
    case["title"] = "Paralelas A→B (orden 1) y A→C (orden 2) isotermas en lote"
    case["provenance"]["source"] = "Solución cerrada de dA/dt=-k1 A-k2 A² y B=(k1/k2) ln(1+k2 A0 (1-e^{-k1 t})/k1)."
    case["reactions"] = [
        {"id": "r1", "stoichiometry": {"A": -1., "B": 1.}, "orders": {"A": 1.}, "pre_exponential_factor_SI": _k0_for(k1, 5000., 300.),
         "activation_temperature_K": 5000., "heat_of_reaction_J_mol": 0.},
        {"id": "r2", "stoichiometry": {"A": -1., "C": 1.}, "orders": {"A": 2.}, "pre_exponential_factor_SI": _k0_for(k2, 4000., 300.),
         "activation_temperature_K": 4000., "heat_of_reaction_J_mol": 0.}]
    return case


def adiabatic_series_case():
    """A→B→C exotérmica en lote adiabático: T−T0 = Σ(−ΔH_j) ξ_j / (ρ Cp)."""
    case = series_batch_case(case_id="analytical-adiabatic-series-batch")
    case["title"] = "Serie A→B→C exotérmica en lote adiabático"
    case["provenance"]["source"] = "Invariante de energía con avances reconstruidos desde las concentraciones."
    case["provenance"]["notes"] = "Parámetros sintéticos; q=0 y UA=0. Ascenso adiabático total de 20 K."
    case["reactions"][0].update(pre_exponential_factor_SI=_k0_for(5e-4, 9000., 300.), activation_temperature_K=9000.,
                                heat_of_reaction_J_mol=-6e4)
    case["reactions"][1].update(pre_exponential_factor_SI=_k0_for(2e-4, 11000., 300.), activation_temperature_K=11000.,
                                heat_of_reaction_J_mol=-2e4)
    case["simulation"].update(duration_s=20000., output_interval_s=20., max_step_s=20.)
    return case


def jacket_linear_case():
    """Sin reacción (k0=0): T y T_c lineales con caudal de servicio y escalón en su entrada."""
    from dynamic_reactor_v2 import default_case
    case = default_case()
    case.update(case_id="analytical-jacket-linear", title="Camisa dinámica sin reacción (sistema lineal 2×2)")
    case["provenance"] = {"classification": "analytical_limit",
                          "source": "Sistema afín 2×2 en (T, T_c) resuelto con exponencial de matriz por tramos.",
                          "notes": "Parámetros sintéticos; k0=0 anula la reacción."}
    for rx in case["reactions"]:
        rx["pre_exponential_factor_SI"] = 0.
    case["initial"].update(temperature_K=330., jacket_temperature_K=320.)
    case["inputs"].update(coolant_flow_kg_s=.05, coolant_inlet_temperature_K=290., coolant_heat_W=500.)
    case["events"] = [{"time_s": 1200., "changes": {"coolant_inlet_temperature_K": 280., "coolant_flow_kg_s": .08}}]
    case["simulation"].update(duration_s=3000., output_interval_s=5., max_step_s=5., rtol=1e-10, atol=1e-10)
    return case


def example_cases():
    from dynamic_reactor_v2 import default_case
    return {"van_de_vusse_klatt_engell.json": van_de_vusse_case(), "series_jacketed_cstr.json": default_case(),
            "series_batch.json": series_batch_case(), "parallel_batch.json": parallel_batch_case(),
            "adiabatic_series_batch.json": adiabatic_series_case(), "jacket_linear.json": jacket_linear_case()}


# ---------------------------------------------------------------- referencias

def element_balance_matrix(case):
    """A·ν por reacción, armado desde las fórmulas del caso (sin el validador)."""
    species = [s["id"] for s in case["species"]]
    elements = sorted({e for s in case["species"] for e in s["elements"]})
    atoms = np.array([[s["elements"].get(e, 0.) for s in case["species"]] for e in elements])
    nu = np.array([[rx["stoichiometry"].get(s, 0.) for rx in case["reactions"]] for s in species])
    return elements, atoms, nu, atoms @ nu


def reaction_invariants(case):
    """Base ortonormal del espacio nulo izquierdo de ν: wᵀC es constante en un lote cerrado."""
    _, _, nu, _ = element_balance_matrix(case)
    return null_space(nu.T).T


def _k(rx, temperature):
    return rx["pre_exponential_factor_SI"] * math.exp(-rx["activation_temperature_K"] / temperature)


def bateman(case, times):
    """C_A, C_B, C_C de A→B→C en lote a T0 (incluye el caso degenerado k1=k2)."""
    t = np.asarray(times, float)
    temp = case["initial"]["temperature_K"]
    k1, k2 = _k(case["reactions"][0], temp), _k(case["reactions"][1], temp)
    c0 = case["initial"]["concentrations_mol_m3"]
    a0, b0, cc0 = c0["A"], c0["B"], c0["C"]
    a = a0 * np.exp(-k1 * t)
    if math.isclose(k1, k2, rel_tol=1e-12):
        b = (b0 + a0 * k1 * t) * np.exp(-k1 * t)
    else:
        b = a0 * k1 / (k2 - k1) * (np.exp(-k1 * t) - np.exp(-k2 * t)) + b0 * np.exp(-k2 * t)
    return a, b, a0 + b0 + cc0 - a - b


def parallel_reference(case, times):
    t = np.asarray(times, float)
    temp = case["initial"]["temperature_K"]
    k1, k2 = _k(case["reactions"][0], temp), _k(case["reactions"][1], temp)
    a0 = case["initial"]["concentrations_mol_m3"]["A"]
    u = np.exp(-k1 * t)
    a = k1 * a0 * u / (k1 + k2 * a0 * (1 - u))
    b = k1 / k2 * np.log1p(k2 * a0 * (1 - u) / k1)
    return a, b, a0 - a - b


def jacket_linear_reference(case, times):
    """(T, T_c) del sistema afín sin reacción, por tramos entre eventos, con expm."""
    r, j = case["reactor"], case["jacket"]
    cap, jcap = r["density_kg_m3"] * r["cp_J_kg_K"] * r["volume_m3"], j["mass_kg"] * j["cp_J_kg_K"]
    ua, rcp = r["ua_W_K"], r["density_kg_m3"] * r["cp_J_kg_K"]
    inputs = copy.deepcopy(case["inputs"])

    def system(inp):
        q, m, cj = inp["flow_m3_s"], inp["coolant_flow_kg_s"], j["cp_J_kg_K"]
        mat = np.array([[-(rcp * q + ua) / cap, ua / cap], [ua / jcap, -(m * cj + ua) / jcap]])
        vec = np.array([(rcp * q * inp["feed_temperature_K"] + inp["external_heat_W"]) / cap,
                        (m * cj * inp["coolant_inlet_temperature_K"] + inp["coolant_heat_W"]) / jcap])
        return mat, vec
    x = np.array([case["initial"]["temperature_K"], case["initial"]["jacket_temperature_K"]])
    t0, out = 0., []
    breaks = [e["time_s"] for e in case["events"]] + [math.inf]
    changes = [e["changes"] for e in case["events"]]
    k = 0
    for t in np.asarray(times, float):
        while t >= breaks[k]:
            mat, vec = system(inputs)
            xs = -np.linalg.solve(mat, vec)
            x = xs + expm(mat * (breaks[k] - t0)) @ (x - xs)
            t0 = breaks[k]
            inputs.update(changes[k])
            k += 1
        mat, vec = system(inputs)
        xs = -np.linalg.solve(mat, vec)
        out.append(xs + expm(mat * (t - t0)) @ (x - xs))
    return np.array(out)


# Van de Vusse: balances escritos a mano en (c_A, c_B, T, T_K), unidades SI.

def _vdv_params(case, inputs):
    r, j = case["reactor"], case["jacket"]
    rx = {x["id"]: x for x in case["reactions"]}
    rcp = r["density_kg_m3"] * r["cp_J_kg_K"]
    return {"d": inputs["flow_m3_s"] / r["volume_m3"], "rcp": rcp, "ua": r["ua_W_K"], "v": r["volume_m3"],
            "jcap": j["mass_kg"] * j["cp_J_kg_K"], "mc": inputs["coolant_flow_kg_s"] * j["cp_J_kg_K"],
            "rx": rx, "feed": inputs["feed_concentrations_mol_m3"], "tin": inputs["feed_temperature_K"],
            "tcin": inputs["coolant_inlet_temperature_K"], "qk": inputs["coolant_heat_W"], "qext": inputs["external_heat_W"]}


def vdv_rhs(case, inputs=None):
    a = dict(copy.deepcopy(case["inputs"]), **(inputs or {}))
    p = _vdv_params(case, a)
    rx = p["rx"]

    def f(x):
        ca, cb, t, tk = x
        k1, k2, k3 = (rx[i]["pre_exponential_factor_SI"] * np.exp(-rx[i]["activation_temperature_K"] / t) for i in ("AB", "BC", "AD"))
        heat = -(rx["AB"]["heat_of_reaction_J_mol"] * k1 * ca + rx["BC"]["heat_of_reaction_J_mol"] * k2 * cb
                 + rx["AD"]["heat_of_reaction_J_mol"] * k3 * ca * ca)
        return np.array([p["d"] * (p["feed"]["A"] - ca) - k1 * ca - k3 * ca * ca,
                         p["d"] * (p["feed"]["B"] - cb) + k1 * ca - k2 * cb,
                         p["d"] * (p["tin"] - t) + heat / p["rcp"] + p["ua"] * (tk - t) / (p["rcp"] * p["v"])
                         + p["qext"] / (p["rcp"] * p["v"]),
                         (p["mc"] * (p["tcin"] - tk) + p["ua"] * (t - tk) + p["qk"]) / p["jcap"]])
    return f


def vdv_jacobian(case, x, inputs=None):
    """∂(ċ_A, ċ_B, Ṫ, Ṫ_K)/∂(c_A, c_B, T, T_K) por derivación analítica directa."""
    a = dict(copy.deepcopy(case["inputs"]), **(inputs or {}))
    p = _vdv_params(case, a)
    rx = p["rx"]
    ca, cb, t, tk = x
    e = {i: rx[i]["activation_temperature_K"] for i in ("AB", "BC", "AD")}
    k1, k2, k3 = (rx[i]["pre_exponential_factor_SI"] * math.exp(-e[i] / t) for i in ("AB", "BC", "AD"))
    h1, h2, h3 = (-rx[i]["heat_of_reaction_J_mol"] / p["rcp"] for i in ("AB", "BC", "AD"))
    dk1, dk2, dk3 = k1 * e["AB"] / t ** 2, k2 * e["BC"] / t ** 2, k3 * e["AD"] / t ** 2
    g = p["ua"] / (p["rcp"] * p["v"])
    return np.array([
        [-p["d"] - k1 - 2 * k3 * ca, 0., -dk1 * ca - dk3 * ca * ca, 0.],
        [k1, -p["d"] - k2, dk1 * ca - dk2 * cb, 0.],
        [h1 * k1 + 2 * h3 * k3 * ca, h2 * k2, -p["d"] - g + h1 * dk1 * ca + h2 * dk2 * cb + h3 * dk3 * ca * ca, g],
        [0., 0., p["ua"] / p["jcap"], -(p["mc"] + p["ua"]) / p["jcap"]]])


def vdv_steady_states(case, inputs=None, low=300., high=480., points=20001):
    """Raíces del balance de energía con c_A, c_B y T_K eliminados en forma cerrada."""
    a = dict(copy.deepcopy(case["inputs"]), **(inputs or {}))
    p = _vdv_params(case, a)
    rx = p["rx"]
    d = p["d"]

    def closed(t):
        k1, k2, k3 = (_k(rx[i], t) for i in ("AB", "BC", "AD"))
        ca = 2 * d * p["feed"]["A"] / ((d + k1) + math.sqrt((d + k1) ** 2 + 4 * k3 * d * p["feed"]["A"]))
        cb = (d * p["feed"]["B"] + k1 * ca) / (d + k2)
        tk = (p["mc"] * p["tcin"] + p["ua"] * t + p["qk"]) / (p["mc"] + p["ua"])
        return ca, cb, tk, (k1, k2, k3)

    def g(t):
        ca, cb, tk, (k1, k2, k3) = closed(t)
        heat = -(rx["AB"]["heat_of_reaction_J_mol"] * k1 * ca + rx["BC"]["heat_of_reaction_J_mol"] * k2 * cb
                 + rx["AD"]["heat_of_reaction_J_mol"] * k3 * ca * ca)
        return d * (p["tin"] - t) + heat / p["rcp"] + (p["ua"] * (tk - t) + p["qext"]) / (p["rcp"] * p["v"])
    grid = np.linspace(low, high, points)
    vals = [g(t) for t in grid]
    roots = [brentq(g, grid[i], grid[i + 1], xtol=1e-13, rtol=4 * np.finfo(float).eps)
             for i in range(points - 1) if vals[i] * vals[i + 1] < 0]
    out = []
    for t in roots:
        ca, cb, tk, (k1, k2, k3) = closed(t)
        f = p["feed"]
        others = {"C": (d * f["C"] + k2 * cb) / d, "D": (d * f["D"] + .5 * k3 * ca * ca) / d,
                  "W": (d * f["W"] - k1 * ca - k2 * cb) / d}
        jac = vdv_jacobian(case, (ca, cb, t, tk), inputs)
        eig = np.linalg.eigvals(jac)
        out.append({"concentration_A_mol_m3": ca, "concentration_B_mol_m3": cb, "temperature_K": float(t),
                    "jacket_temperature_K": tk, **{f"concentration_{s}_mol_m3": v for s, v in others.items()},
                    "eigenvalues_1_s": [[float(z.real), float(z.imag)] for z in eig], "stable": bool(eig.real.max() < 0)})
    return out


def linear_reference(jac, deviation0, times):
    return np.array([expm(jac * t) @ np.asarray(deviation0, float) for t in np.asarray(times, float)])

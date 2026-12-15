"""Casos del reactor transitorio y referencias independientes del integrador.

Las referencias de este módulo no llaman al RHS, al validador, al jacobiano ni a
``steady_states`` de producción: se reconstruyen desde los parámetros del caso
con fórmulas cerradas, raíces algebraicas (brentq), exponencial de matriz y
cuadratura. Solo la construcción de casos parte de ``default_case()``.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.integrate import quad, solve_bvp, solve_ivp
from scipy.linalg import expm
from scipy.optimize import brentq

SEBORG_SOURCE = ("Seborg, Edgar, Mellichamp y Doyle, Process Dynamics and Control, Wiley, "
                 "cap. 2, ejemplo de CSTR no isotermo con reacción A→B de primer orden.")
SEBORG_NOTES = ("Valores transcritos de memoria; cotejo con la fuente primaria pendiente. "
                "Conversión a SI: q=100 L/min=1/600 m3/s; V=100 L=0,1 m3; C_Ai=1 mol/L=1000 mol/m3; "
                "rho=1000 g/L=1000 kg/m3; Cp=0,239 J/(g K)=239 J/(kg K); -dH=5e4 J/mol; E/R=8750 K; "
                "k0=7,2e10 1/min=1,2e9 1/s; UA=5e4 J/(min K)=833,33 W/K; T_i=350 K; T_c=300 K. "
                "Nominal publicado: C_A=0,5 mol/L y T=350 K con k(350 K)=0,99993 1/min. "
                "Se agregan C_B, límites de parada, duración y tolerancias propios (rtol=1e-10, atol=1e-12, elegidas por "
                "estudio de convergencia cerca de la silla). "
                "Datos sintéticos: no se ejecutó otro simulador ni se reprodujeron curvas publicadas.")
# Parámetros publicados en sus unidades originales (L, min, g, mol, J, K).
SEBORG_PUBLISHED = {"q_L_min": 100., "C_Ai_mol_L": 1., "T_i_K": 350., "V_L": 100., "rho_g_L": 1000.,
                    "Cp_J_g_K": .239, "minus_dH_J_mol": 5e4, "E_over_R_K": 8750., "k0_1_min": 7.2e10,
                    "UA_J_min_K": 5e4, "T_c_K": 300., "nominal_C_A_mol_L": .5, "nominal_T_K": 350.,
                    "nominal_k_1_min": .99993}


def seborg_case():
    from dynamic_reactor import default_case
    p = SEBORG_PUBLISHED
    case = default_case()
    case.update(case_id="seborg-nonisothermal-cstr", title="CSTR no isotermo de Seborg et al. (adaptación SI)")
    case["provenance"] = {"classification": "documented_adaptation", "source": SEBORG_SOURCE, "notes": SEBORG_NOTES}
    case["reactor"] = {"volume_m3": p["V_L"] / 1000., "density_kg_m3": p["rho_g_L"], "cp_J_kg_K": p["Cp_J_g_K"] * 1000.,
                       "ua_W_K": p["UA_J_min_K"] / 60.}
    case["kinetics"] = {"order": 1., "pre_exponential_factor_SI": p["k0_1_min"] / 60.,
                        "activation_temperature_K": p["E_over_R_K"], "heat_of_reaction_J_mol": -p["minus_dH_J_mol"]}
    case["initial"] = {"concentration_A_mol_m3": p["nominal_C_A_mol_L"] * 1000.,
                       "concentration_B_mol_m3": (p["C_Ai_mol_L"] - p["nominal_C_A_mol_L"]) * 1000.,
                       "temperature_K": p["nominal_T_K"]}
    case["inputs"] = {"flow_m3_s": p["q_L_min"] / 1000. / 60., "feed_concentration_A_mol_m3": p["C_Ai_mol_L"] * 1000.,
                      "feed_concentration_B_mol_m3": 0., "feed_temperature_K": p["T_i_K"],
                      "coolant_temperature_K": p["T_c_K"], "external_heat_W": 0.}
    case["simulation"] = {"duration_s": 1800., "output_interval_s": 5., "max_step_s": 5., "rtol": 1e-10, "atol": 1e-12,
                          "method": "BDF", "min_temperature_K": 250., "max_temperature_K": 500.}
    case["events"] = []
    return case


def example_cases():
    from dynamic_reactor import default_case
    iso = default_case()
    iso.update(case_id="analytical-isothermal-first-order", title="Límite isotermo de primer orden")
    iso["provenance"] = {"classification": "analytical_limit",
                         "source": "Solución cerrada C_A(t)=C_ss+(C_0-C_ss)exp(-(q/V+k)t).",
                         "notes": "Parámetros sintéticos; dH=0, UA=0 y T_in=T_0 hacen T constante."}
    iso["reactor"].update(volume_m3=1., ua_W_K=0.)
    iso["kinetics"].update(heat_of_reaction_J_mol=0.)
    iso["initial"].update(concentration_A_mol_m3=200., temperature_K=300.)
    iso["inputs"].update(flow_m3_s=1e-3, feed_temperature_K=300., coolant_temperature_K=300.)
    batch = default_case()
    batch.update(case_id="analytical-adiabatic-batch", title="Lote adiabático de primer orden")
    batch["provenance"] = {"classification": "analytical_limit",
                           "source": "Invariante T-T0=(-dH)(C_A0-C_A)/(rho Cp) y cuadratura t(C_A).",
                           "notes": "Parámetros sintéticos; q=0 y UA=0. Ascenso adiabático de 25 K."}
    batch["reactor"].update(volume_m3=1., cp_J_kg_K=4000., ua_W_K=0.)
    batch["kinetics"].update(pre_exponential_factor_SI=5e9, activation_temperature_K=8750., heat_of_reaction_J_mol=-1e5)
    batch["initial"].update(concentration_A_mol_m3=1000., temperature_K=300.)
    batch["inputs"].update(flow_m3_s=0.)
    batch["simulation"].update(duration_s=3600., output_interval_s=20., max_step_s=20., max_temperature_K=400.)
    return {"seborg_cstr.json": seborg_case(), "isothermal_first_order.json": iso, "adiabatic_batch.json": batch}


# ---------------------------------------------------------------- referencias

def _k(case, temperature):
    kin = case["kinetics"]
    return kin["pre_exponential_factor_SI"] * math.exp(-kin["activation_temperature_K"] / temperature)


def _groups(case, inputs):
    r, kin = case["reactor"], case["kinetics"]
    rcp = r["density_kg_m3"] * r["cp_J_kg_K"]
    return (inputs["flow_m3_s"] / r["volume_m3"], -kin["heat_of_reaction_J_mol"] / rcp,
            r["ua_W_K"] / (rcp * r["volume_m3"]), inputs["external_heat_W"] / (rcp * r["volume_m3"]))


def reference_concentration(case, temperature, inputs):
    d = inputs["flow_m3_s"] / case["reactor"]["volume_m3"]
    cin, n, k = inputs["feed_concentration_A_mol_m3"], case["kinetics"]["order"], _k(case, temperature)
    if n == 1:
        return d * cin / (d + k)
    return brentq(lambda x: d * (cin - x) - k * x ** n, 0., cin, xtol=1e-14 * cin)


def reference_steady_states(case, inputs=None, low=300., high=450., points=15001):
    """Raíces del balance de energía (por volumen) con C_A(T) eliminado; requiere q>0."""
    active = dict(case["inputs"], **(inputs or {}))
    d, beta, gamma, qext = _groups(case, active)
    n = case["kinetics"]["order"]

    def g(t):
        ca = reference_concentration(case, t, active)
        return d * (active["feed_temperature_K"] - t) + beta * _k(case, t) * ca ** n + gamma * (active["coolant_temperature_K"] - t) + qext
    grid = np.linspace(low, high, points)
    values = [g(t) for t in grid]
    roots = [brentq(g, grid[i], grid[i + 1], xtol=1e-13) for i in range(points - 1) if values[i] * values[i + 1] < 0]
    out = []
    for t in roots:
        ca = reference_concentration(case, t, active)
        jac = reference_jacobian(case, ca, t, active)
        eig = np.linalg.eigvals(jac)
        out.append({"temperature_K": float(t), "concentration_A_mol_m3": float(ca),
                    "concentration_B_mol_m3": float(active["feed_concentration_A_mol_m3"] + active["feed_concentration_B_mol_m3"] - ca),
                    "eigenvalues_1_s": [[float(e.real), float(e.imag)] for e in eig],
                    "trace_1_min": float(np.trace(jac) * 60.), "determinant_1_min2": float(np.linalg.det(jac) * 3600.),
                    "stable": bool(eig.real.max() < 0),
                    "type": "saddle" if eig.real.min() < 0 < eig.real.max() else ("focus" if abs(eig.imag).max() > 0 else "node")})
    return out


def reference_jacobian(case, ca, temperature, inputs):
    """∂(dC_A/dt, dT/dt)/∂(C_A, T) por derivación analítica directa."""
    d, beta, gamma, _ = _groups(case, inputs)
    n, ear = case["kinetics"]["order"], case["kinetics"]["activation_temperature_K"]
    k = _k(case, temperature)
    rc, rt = n * k * ca ** (n - 1), k * ear / temperature ** 2 * ca ** n
    return np.array([[-d - rc, -rt], [beta * rc, -d - gamma + beta * rt]])


def steady_residual(case, ca, cb, temperature, inputs=None):
    """Residuos relativos de los balances estacionarios de A, B y energía en un estado."""
    active = dict(case["inputs"], **(inputs or {}))
    d, beta, gamma, qext = _groups(case, active)
    r = _k(case, temperature) * ca ** case["kinetics"]["order"]
    a = [d * active["feed_concentration_A_mol_m3"], -d * ca, -r]
    b = [d * active["feed_concentration_B_mol_m3"], -d * cb, r]
    e = [d * (active["feed_temperature_K"] - temperature), beta * r, gamma * (active["coolant_temperature_K"] - temperature), qext]
    return {name: abs(math.fsum(t)) / max(max(abs(x) for x in t), 1e-300)
            for name, t in (("A", a), ("B", b), ("energy", e))}


def isothermal_reference(case, times):
    inputs, ini = case["inputs"], case["initial"]
    d = inputs["flow_m3_s"] / case["reactor"]["volume_m3"]
    k = _k(case, ini["temperature_K"])
    css = d * inputs["feed_concentration_A_mol_m3"] / (d + k)
    return css + (ini["concentration_A_mol_m3"] - css) * np.exp(-(d + k) * np.asarray(times, float))


def adiabatic_batch_reference(case, times):
    """C_A(t) invirtiendo por brentq t(C)=∫ dc/(k(T(c)) c^n), con T(c)=T0+β(C0−c); en s=ln c."""
    ini, kin, r = case["initial"], case["kinetics"], case["reactor"]
    c0, t0, n = ini["concentration_A_mol_m3"], ini["temperature_K"], kin["order"]
    beta = -kin["heat_of_reaction_J_mol"] / (r["density_kg_m3"] * r["cp_J_kg_K"])

    def elapsed(s):
        f = lambda u: 1. / (_k(case, t0 + beta * (c0 - math.exp(u))) * math.exp(u * (n - 1)))
        return quad(f, s, math.log(c0), epsabs=0., epsrel=1e-13, limit=200)[0]
    out = []
    for t in np.asarray(times, float):
        if t == 0:
            out.append(c0); continue
        low = math.log(c0) - 1.
        while elapsed(low) < t:
            low -= 10.
        out.append(math.exp(brentq(lambda s: elapsed(s) - t, low, math.log(c0), xtol=1e-15, rtol=1e-15)))
    concentration = np.array(out)
    return concentration, t0 + beta * (c0 - concentration)


def linear_reference(jac, deviation0, times):
    return np.array([expm(jac * t) @ np.asarray(deviation0, float) for t in np.asarray(times, float)])


def limit_cycle_metrics(times, values, start_time):
    """Picos y valles por ajuste parabólico de tres muestras; periodo medio y amplitud."""
    t, x = np.asarray(times, float), np.asarray(values, float)
    peaks, troughs = [], []
    for i in range(1, len(x) - 1):
        if t[i] < start_time or not math.isclose(t[i + 1] - t[i], t[i] - t[i - 1], rel_tol=1e-9, abs_tol=0.):
            continue
        for store, test in ((peaks, x[i] > x[i - 1] and x[i] >= x[i + 1]), (troughs, x[i] < x[i - 1] and x[i] <= x[i + 1])):
            if test:
                h, a, b, c = t[i] - t[i - 1], x[i - 1], x[i], x[i + 1]
                denom = a - 2 * b + c
                off = .5 * h * (a - c) / denom
                store.append((t[i] + off, b - .25 * (a - c) * off / h))
    if len(peaks) < 3 or len(troughs) < 3:
        return None
    pt = np.array([p[0] for p in peaks])
    return {"period_s": float(np.mean(np.diff(pt))), "period_spread_s": float(np.ptp(np.diff(pt))),
            "max_K": float(np.mean([p[1] for p in peaks])), "min_K": float(np.mean([p[1] for p in troughs])),
            "peak_spread_K": float(np.ptp([p[1] for p in peaks])), "trough_spread_K": float(np.ptp([p[1] for p in troughs])),
            "cycles": len(peaks) - 1}



def reference_rhs(case, inputs=None):
    """f(C_A, T) de los balances de A y energía, escrito desde _groups/_k (no el RHS de producción)."""
    active = dict(case["inputs"], **(inputs or {}))
    d, beta, gamma, qext = _groups(case, active)
    kin = case["kinetics"]
    n, k0, ear = kin["order"], kin["pre_exponential_factor_SI"], kin["activation_temperature_K"]

    def f(ca, temperature):
        r = k0 * np.exp(-ear / temperature) * np.maximum(ca, 0.) ** n
        return np.array([d * (active["feed_concentration_A_mol_m3"] - ca) - r,
                         d * (active["feed_temperature_K"] - temperature) + beta * r
                         + gamma * (active["coolant_temperature_K"] - temperature) + qext])
    return f


def steady_temperature_bounds(case, inputs=None):
    """Cota a priori de T estacionaria: 0 ≤ r ≤ D·C_A,in en el balance de energía (Q_ext incluido)."""
    active = dict(case["inputs"], **(inputs or {}))
    d, beta, gamma, qext = _groups(case, active)
    low = (d * active["feed_temperature_K"] + gamma * active["coolant_temperature_K"] + qext) / (d + gamma)
    return low, low + beta * d * active["feed_concentration_A_mol_m3"] / (d + gamma)


def periodic_orbit_reference(case, inputs=None, *, tol=1e-8, settle_s=3600., guess_nodes=400, max_nodes=20000):
    """Órbita periódica por solve_bvp en s=t/P con P incógnita; y(0)=y(1) y fase dT/dt(0)=0.

    La conjetura inicial sale de DOP853 sobre ``reference_rhs``; no usa el integrador de producción.
    """
    f = reference_rhs(case, inputs)
    rhs = lambda t, y: f(y[0], y[1])
    roots = reference_steady_states(case, inputs, *steady_temperature_bounds(case, inputs))
    start = [roots[0]["concentration_A_mol_m3"] * 1.01, roots[0]["temperature_K"] + 1.]
    settle = solve_ivp(rhs, (0., settle_s), start, method="DOP853", rtol=1e-11, atol=1e-11, dense_output=True)
    tail = np.linspace(settle_s / 2, settle_s, 200001)
    temp = settle.sol(tail)[1]
    peaks = [i for i in range(1, len(temp) - 1) if temp[i] > temp[i - 1] and temp[i] >= temp[i + 1]]
    if len(peaks) < 3:
        raise ValueError("La conjetura inicial no muestra oscilación sostenida.")
    period0 = float(np.mean(np.diff(tail[peaks])))
    t0 = float(tail[peaks[-3]])
    one = solve_ivp(rhs, (t0, t0 + period0), settle.sol(t0), method="DOP853", rtol=1e-11, atol=1e-11, dense_output=True)
    s = np.linspace(0., 1., guess_nodes)
    guess = one.sol(t0 + s * period0)

    def fun(s, y, p):
        return p[0] * f(y[0], y[1])

    def bc(ya, yb, p):
        return np.array([ya[0] - yb[0], ya[1] - yb[1], f(ya[0], ya[1])[1]])
    sol = solve_bvp(fun, bc, s, guess, p=[period0], tol=tol, max_nodes=max_nodes)
    period = float(sol.p[0])
    grid = np.linspace(0., 1., 400001)
    y = sol.sol(grid)
    trace = np.array([np.trace(reference_jacobian(case, ca, t, dict(case["inputs"], **(inputs or {})))) for ca, t in
                      zip(sol.sol(np.linspace(0., 1., 20001))[0], sol.sol(np.linspace(0., 1., 20001))[1])])
    from scipy.integrate import simpson
    integral = float(simpson(trace, x=np.linspace(0., 1., 20001)) * period)
    return {"status": int(sol.status), "message": str(sol.message), "tol": tol, "period_s": period,
            "initial_guess_period_s": period0, "max_K": float(y[1].max()), "min_K": float(y[1].min()),
            "nodes": int(sol.x.size), "trace_integral": integral, "floquet_multiplier": math.exp(integral)}

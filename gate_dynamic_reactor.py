"""Evidencia de aceptación del reactor transitorio dynamic-reactor/v1.

Verificación teórica sintética: compara el integrador de producción con
referencias independientes (raíces algebraicas, jacobiano analítico, expm,
fórmula cerrada y cuadratura). No ejecuta otro simulador ni usa mediciones.
Tres criterios están revisados respecto de la especificación original; cada check
revisado lleva un bloque criterion_revision con el criterio original no cumplido.
Salida: 0 todos los criterios cumplidos, 1 algún criterio incumplido, 2 error.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys

import numpy as np

from dynamic_reactor import simulate_dynamic_reactor, steady_states
from dynamic_reactor_examples import (SEBORG_PUBLISHED, adiabatic_batch_reference, example_cases,
                                      isothermal_reference, limit_cycle_metrics, linear_reference,
                                      periodic_orbit_reference, reference_jacobian, reference_steady_states,
                                      steady_residual, steady_temperature_bounds)

SCHEMA = "dynamic-reactor-verification/v2"
REVISION_DATE = "2026-12-15"


def _arrays(result):
    s = result["series"]
    return (np.array([p["time_s"] for p in s]), np.array([p["concentration_A_mol_m3"] for p in s]),
            np.array([p["concentration_B_mol_m3"] for p in s]), np.array([p["temperature_K"] for p in s]))


def _run(case, **sim):
    candidate = copy.deepcopy(case)
    candidate["simulation"].update(sim)
    return simulate_dynamic_reactor(candidate)


def _audit_max(result):
    return float(max(result["audit"]["max_relative_residual"].values()))


def _evidence(result):
    return {"summary": result["summary"], "audit": result["audit"], "events": result["events"],
            "configuration_sha256": result["metadata"]["config_sha256"],
            "solver_settings": {k: result["configuration"]["simulation"][k] for k in ("method", "rtol", "atol", "max_step_s")}}


def _at_state(case, state, events=(), **sim):
    candidate = copy.deepcopy(case)
    candidate["initial"] = {"concentration_A_mol_m3": state[0], "concentration_B_mol_m3": state[1], "temperature_K": state[2]}
    candidate["events"] = [dict(e) for e in events]
    candidate["simulation"].update(sim)
    return candidate


def check_published_nominal(seborg):
    roots = reference_steady_states(seborg, low=300., high=450.)
    nominal_c, nominal_t = SEBORG_PUBLISHED["nominal_C_A_mol_L"] * 1000., SEBORG_PUBLISHED["nominal_T_K"]
    nearest = min(roots, key=lambda r: abs(r["temperature_K"] - nominal_t))
    dc = abs(nearest["concentration_A_mol_m3"] - nominal_c)
    dt = abs(nearest["temperature_K"] - nominal_t)
    k350 = seborg["kinetics"]["pre_exponential_factor_SI"] * np.exp(-seborg["kinetics"]["activation_temperature_K"] / 350.) * 60.
    api = steady_states(seborg, temperature_range_K=(300., 450.))["steady_states"]
    api_dt = max(abs(a["temperature_K"] - r["temperature_K"]) for a, r in zip(api, roots)) if len(api) == len(roots) else float("inf")
    passed = dc < 1. and dt < .05 and abs(k350 - SEBORG_PUBLISHED["nominal_k_1_min"]) < 5e-5 and api_dt < 1e-8
    return {"name": "seborg_published_nominal", "passed": bool(passed),
            "reference": "brentq escalar sobre el balance de energía con C_A(T) eliminado (raíz algebraica independiente)",
            "published": {"C_A_mol_L": .5, "T_K": 350., "k_350_1_min": .99993},
            "computed": {"C_A_mol_L": nearest["concentration_A_mol_m3"] / 1000., "T_K": nearest["temperature_K"],
                         "k_350_1_min": float(k350)},
            "errors": {"C_A_mol_L": dc / 1000., "T_K": dt, "k_350_1_min": float(abs(k350 - .99993)),
                       "api_vs_reference_T_K": api_dt},
            "tolerances": {"C_A_mol_L": 1e-3, "T_K": .05, "k_350_1_min": 5e-5, "api_vs_reference_T_K": 1e-8},
            "classification": "documented_adaptation",
            "notes": "Valores publicados transcritos; cotejo con la fuente primaria pendiente. "
                     "El nominal publicado deja un residuo de energía de −175 J/min por redondeo de k(350 K)."}


def check_multiplicity(seborg):
    roots = reference_steady_states(seborg, low=300., high=450.)
    api = steady_states(seborg, temperature_range_K=(300., 450.))["steady_states"]
    shape_ok = (len(roots) == 3 and [r["stable"] for r in roots] == [True, False, False]
                and roots[1]["type"] == "saddle" and roots[1]["trace_1_min"] > 0)
    api_ok = len(api) == 3 and all(a["stability"] == ("stable" if r["stable"] else "unstable") and a["type"] == r["type"]
                                   and abs(a["temperature_K"] - r["temperature_K"]) < 1e-8 for a, r in zip(api, roots))
    mid, low = roots[1], roots[0]
    runs = []
    for sign in (1, -1):
        state = (mid["concentration_A_mol_m3"] + sign * 10., mid["concentration_B_mol_m3"], mid["temperature_K"] + sign * 1.)
        for method in ("BDF", "Radau"):
            result = simulate_dynamic_reactor(_at_state(seborg, state, method=method))
            f = result["summary"]["final_state"]
            residual = steady_residual(seborg, f["concentration_A_mol_m3"], f["concentration_B_mol_m3"], f["temperature_K"])
            runs.append({"perturbation": {"C_A_mol_m3": sign * 10., "T_K": sign * 1.}, "method": method,
                         "final_state": f, "distance_from_nominal_K": abs(f["temperature_K"] - mid["temperature_K"]),
                         "error_vs_lower_root_K": abs(f["temperature_K"] - low["temperature_K"]),
                         "error_vs_lower_root_C_A_mol_m3": abs(f["concentration_A_mol_m3"] - low["concentration_A_mol_m3"]),
                         "steady_residual_relative": residual, **_evidence(result)})
    traj_ok = all(r["summary"]["success"] and r["distance_from_nominal_K"] > 1. and max(r["steady_residual_relative"].values()) < 1e-6
                  and r["error_vs_lower_root_K"] < 2e-4 and r["audit"]["max_relative_residual"]["energy"] < 1e-8 for r in runs)
    return {"name": "seborg_multiplicity_and_stability", "passed": bool(shape_ok and api_ok and traj_ok),
            "reference": "raíces algebraicas en [300, 450] K con T_c=300 K; autovalores del jacobiano analítico 2×2",
            "steady_states": roots, "nominal_trace_1_min": mid["trace_1_min"], "nominal_determinant_1_min2": mid["determinant_1_min2"],
            "finding": "El nominal (350,0 K) es un punto de silla: traza +2,38 1/min y determinante −1,29 1/min²; "
                       "el estacionario inferior (324,48 K) es un foco estable y el superior (369,70 K) un foco inestable. "
                       "Ambas perturbaciones ± convergen al estacionario inferior; no se observó ciclo límite con T_c=300 K.",
            "runs": runs, "tolerances": {"distance_from_nominal_min_K": 1., "steady_residual_relative": 1e-6,
                                         "final_vs_root_K": 2e-4, "conservation_relative": 1e-8}}


def _revision(original_statement, original_tolerance, measured, revised_statement, revised_tolerances, reason_class, reason):
    return {"original": {"statement": original_statement, "tolerance": original_tolerance, "measured": measured, "met": False},
            "revised": {"statement": revised_statement, "tolerances": revised_tolerances},
            "reason_class": reason_class, "reason": reason, "tolerance_relaxed": False, "date": REVISION_DATE}


def linear_response_study(seborg, reference_case=None):
    """Desviaciones unilateral y central frente a expm(J t)·δx0 en la silla, para δ y δ/2.

    ``reference_case`` solo cambia el caso con que se arma el jacobiano de referencia
    (control negativo); las simulaciones siempre usan ``seborg``.
    """
    reference_case = reference_case or seborg
    mid = reference_steady_states(seborg, low=300., high=450.)[1]
    base_state = (mid["concentration_A_mol_m3"], mid["concentration_B_mol_m3"], mid["temperature_K"])
    jac = reference_jacobian(reference_case, mid["concentration_A_mol_m3"], mid["temperature_K"], seborg["inputs"])
    settings = dict(duration_s=30., output_interval_s=.5, max_step_s=.5, rtol=1e-12, atol=1e-10)
    base = simulate_dynamic_reactor(_at_state(seborg, base_state, **settings))
    _, bc, _, bt = _arrays(base)
    levels, successes = [], [base["summary"]["success"]]
    for delta in (1e-4, 5e-5):
        runs = {}
        for sign in (1, -1):
            state = (base_state[0] * (1 + sign * delta), base_state[1], base_state[2] * (1 + sign * delta))
            runs[sign] = simulate_dynamic_reactor(_at_state(seborg, state, **settings))
            successes.append(runs[sign]["summary"]["success"])
        times, cp, _, tp = _arrays(runs[1])
        _, cm, _, tm = _arrays(runs[-1])
        lin = linear_reference(jac, [base_state[0] * delta, base_state[2] * delta], times)
        scale = np.max(np.abs(lin), axis=0)
        one = np.max(np.abs(np.column_stack((cp - bc, tp - bt)) - lin), axis=0) / scale
        central = np.max(np.abs(np.column_stack(((cp - cm) / 2, (tp - tm) / 2)) - lin), axis=0) / scale
        levels.append({"relative_perturbation": delta,
                       "central_relative_error_C_A": float(central[0]), "central_relative_error_T": float(central[1]),
                       "one_sided_relative_error_C_A": float(one[0]), "one_sided_relative_error_T": float(one[1]),
                       "max_deviation_T_K": float(scale[1]),
                       "plus": _evidence(runs[1]), "minus": _evidence(runs[-1])})
    central = [max(l["central_relative_error_C_A"], l["central_relative_error_T"]) for l in levels]
    one = [max(l["one_sided_relative_error_C_A"], l["one_sided_relative_error_T"]) for l in levels]
    return {"levels": levels, "central_error": central, "one_sided_error": one,
            "central_ratio": central[0] / central[1], "one_sided_ratio": one[0] / one[1],
            "all_runs_successful": bool(all(successes)), "base": _evidence(base)}


def check_linear_response(seborg):
    study = linear_response_study(seborg)
    met = {"central_error_below_1e-3": study["central_error"][0] < 1e-3,
           "central_ratio_in_3.5_4.5": 3.5 <= study["central_ratio"] <= 4.5,
           "one_sided_ratio_in_1.8_2.2": 1.8 <= study["one_sided_ratio"] <= 2.2,
           "all_runs_successful": study["all_runs_successful"]}
    return {"name": "linear_response_vs_expm", "passed": bool(all(met.values())),
            "reference": "expm(J t)·δx0 con J analítico en el estacionario intermedio (silla); estimador central "
                         "[x(+δ)−x(−δ)]/2, δ=1e-4 relativo en C_A y T, 30 s, rtol=1e-12, atol=1e-10",
            **study, "criteria_met": met,
            "criterion_revision": _revision(
                "Desviación unilateral x(+δ)−x_base con δ=1e-4 contra expm(J t)·δx0: error relativo < 1e-3 y "
                "disminución O(δ²) al reducir δ a la mitad.", 1e-3, study["one_sided_error"][0],
                "Mismos δ, duración, tolerancias y umbral; estimador central [x(+δ)−x(−δ)]/2 con error relativo < 1e-3; "
                "al pasar a δ/2 el error central se divide por un factor en [3,5; 4,5] y el unilateral por uno en [1,8; 2,2].",
                {"central_relative_error": 1e-3, "central_ratio": [3.5, 4.5], "one_sided_ratio": [1.8, 2.2]},
                "specification_estimate_error",
                "El estimador unilateral contiene el término cuadrático de la curvatura de Arrhenius en la silla "
                "(E/(RT²)=0,0714 1/K; la desviación crece ×4,1 en 30 s), que con δ=1e-4 vale ~0,9 % de la desviación. "
                "El estimador central lo cancela y deja un residuo O(δ²) relativo; el umbral 1e-3 no cambia."),
            "tolerances": {"central_relative_error": 1e-3, "central_ratio": [3.5, 4.5], "one_sided_ratio": [1.8, 2.2]}}


def check_isothermal(cases):
    case = cases["isothermal_first_order.json"]
    runs = []
    for name, sim in (("BDF", {}), ("Radau", {"method": "Radau"}), ("refined", {"rtol": 1e-10, "atol": 1e-12})):
        result = _run(case, **sim)
        times, c, _, t = _arrays(result)
        ref = isothermal_reference(case, times)
        runs.append({"run": name, "relative_error_C_A": float(np.max(np.abs(c - ref)) / np.max(np.abs(ref))),
                     "temperature_drift_K": float(np.max(np.abs(t - case["initial"]["temperature_K"]))), **_evidence(result)})
    ok = all(r["summary"]["success"] and r["relative_error_C_A"] < 1e-6 and r["temperature_drift_K"] < 1e-9
             and _audit_max(r) < 1e-8 for r in runs)
    return {"name": "isothermal_first_order_limit", "passed": bool(ok),
            "reference": "C_A(t)=C_ss+(C_0−C_ss)exp(−(q/V+k)t)", "runs": runs,
            "tolerances": {"relative_error_C_A": 1e-6, "temperature_drift_K": 1e-9, "conservation_relative": 1e-8}}


def check_adiabatic_batch(cases):
    case = cases["adiabatic_batch.json"]
    result = _run(case)
    times, c, _, t = _arrays(result)
    rcp = case["reactor"]["density_kg_m3"] * case["reactor"]["cp_J_kg_K"]
    beta = -case["kinetics"]["heat_of_reaction_J_mol"] / rcp
    c0, t0 = case["initial"]["concentration_A_mol_m3"], case["initial"]["temperature_K"]
    invariant = float(np.max(np.abs(t - t0 - beta * (c0 - c))))
    rise = t0 + beta * c0
    final_error = abs(float(t[-1]) - rise)
    ref_c, ref_t = adiabatic_batch_reference(case, times)
    c_error = float(np.max(np.abs(c - ref_c)) / c0)
    t_error = float(np.max(np.abs(t - ref_t)))
    ok = (result["summary"]["success"] and invariant < 2e-4 and final_error < 2e-4 and c_error < 1e-6 and t_error < 2e-4
          and _audit_max(result) < 1e-8)
    return {"name": "adiabatic_batch_invariant", "passed": bool(ok),
            "reference": "invariante T−T0=(−ΔH)(C_A0−C_A)/(ρCp); C_A(t) por inversión de la cuadratura t(C_A)",
            "adiabatic_rise_K": beta * c0, "final_temperature_K": float(t[-1]), "expected_final_temperature_K": rise,
            "errors": {"invariant_K": invariant, "final_temperature_K": final_error, "C_A_relative_to_C_A0": c_error,
                       "T_vs_quadrature_K": t_error},
            "tolerances": {"invariant_K": 2e-4, "final_temperature_K": 2e-4, "C_A_relative_to_C_A0": 1e-6,
                           "T_vs_quadrature_K": 2e-4, "conservation_relative": 1e-8},
            **_evidence(result)}


def check_solvers_and_refinement(cases, seborg):
    roots = reference_steady_states(seborg, low=300., high=450.)
    mid = roots[1]
    comparisons = []
    scenarios = {
        "perturbation_plus": _at_state(seborg, (mid["concentration_A_mol_m3"] + 10., mid["concentration_B_mol_m3"], mid["temperature_K"] + 1.)),
        "coolant_step_290": _at_state(seborg, (mid["concentration_A_mol_m3"], mid["concentration_B_mol_m3"], mid["temperature_K"]),
                                      events=[{"time_s": 60., "changes": {"coolant_temperature_K": 290.}}], duration_s=3600.),
    }
    scale = seborg["inputs"]["feed_concentration_A_mol_m3"]
    for label, scenario in scenarios.items():
        a = simulate_dynamic_reactor(scenario)
        b = _run(scenario, method="Radau")
        _, ca, cba, ta = _arrays(a)
        _, cb, cbb, tb = _arrays(b)
        comparisons.append({"scenario": label, "max_difference_T_K": float(np.max(np.abs(ta - tb))),
                            "max_difference_C_relative": float(max(np.max(np.abs(ca - cb)), np.max(np.abs(cba - cbb))) / scale),
                            "bdf": _evidence(a), "radau": _evidence(b)})
    agree = all(c["bdf"]["summary"]["success"] and c["radau"]["summary"]["success"] and c["max_difference_T_K"] < 2e-4
                and c["max_difference_C_relative"] < 1e-6 for c in comparisons)
    # Autoconvergencia (no independiente): BDF a tres niveles frente a Radau con rtol=1e-12.
    scenario = scenarios["perturbation_plus"]
    reference = _run(scenario, method="Radau", rtol=1e-12, atol=1e-12)
    _, rc, rcb, rt = _arrays(reference)
    sweep = []
    for rtol, atol in ((1e-8, 1e-9), (1e-9, 1e-10), (1e-10, 1e-12)):
        result = _run(scenario, method="BDF", rtol=rtol, atol=atol)
        _, c, cb2, t = _arrays(result)
        sweep.append({"rtol": rtol, "atol": atol, "error_T_K": float(np.max(np.abs(t - rt))),
                      "error_C_relative": float(max(np.max(np.abs(c - rc)), np.max(np.abs(cb2 - rcb))) / scale),
                      "success": result["summary"]["success"], "blocking": rtol != 1e-8})
    monotone = all(sweep[i + 1][k] < sweep[i][k] for i in range(2) for k in ("error_T_K", "error_C_relative"))
    reduction = {k: sweep[0][k] / sweep[2][k] for k in ("error_T_K", "error_C_relative")}
    convergence_ok = monotone and min(reduction.values()) >= 5 and all(s["success"] for s in sweep)
    margin = {f"{s['rtol']:g}": bool(s["error_T_K"] <= 2e-5) for s in sweep}
    refinement = []
    iso = cases["isothermal_first_order.json"]
    batch = cases["adiabatic_batch.json"]
    for label, case in (("isothermal_first_order", iso), ("adiabatic_batch", batch)):
        errors = []
        for sim in ({}, {"rtol": 1e-10, "atol": 1e-12}):
            result = _run(case, **sim)
            times, c, _, _ = _arrays(result)
            ref = isothermal_reference(case, times) if case is iso else adiabatic_batch_reference(case, times)[0]
            errors.append(float(np.max(np.abs(c - ref)) / case["initial"]["concentration_A_mol_m3"]
                                if case is batch else np.max(np.abs(c - ref)) / np.max(np.abs(ref))))
        refinement.append({"case": label, "default_error_relative": errors[0], "refined_error_relative": errors[1],
                           "reduction": errors[0] / errors[1] if errors[1] > 0 else float("inf"),
                           "passed": bool(errors[1] <= errors[0] / 5 or errors[1] < 1e-8)})
    level_1e8 = {"rtol": 1e-8, "atol": 1e-9, "max_difference_T_K": None, "max_difference_C_relative": None}
    a = _run(scenario, rtol=1e-8, atol=1e-9)
    b = _run(scenario, rtol=1e-8, atol=1e-9, method="Radau")
    _, ca, _, ta = _arrays(a)
    _, cb, _, tb = _arrays(b)
    level_1e8.update(max_difference_T_K=float(np.max(np.abs(ta - tb))), max_difference_C_relative=float(np.max(np.abs(ca - cb)) / scale))
    return {"name": "bdf_radau_and_refinement",
            "passed": bool(agree and convergence_ok and all(r["passed"] for r in refinement)),
            "reference": "BDF frente a Radau con la configuración del ejemplo de Seborg (rtol=1e-10, atol=1e-12); "
                         "refinamiento rtol=1e-10 frente a fórmula cerrada (isotermo) y cuadratura (lote adiabático)",
            "comparisons": comparisons, "refinement": refinement,
            "self_convergence": {"label": "self_convergence", "independent": False,
                                 "reference": "Radau rtol=1e-12, atol=1e-12 en perturbation_plus",
                                 "sweep": sweep, "monotone_decreasing": bool(monotone), "reduction_1e-8_to_1e-10": reduction,
                                 "decade_margin_le_2e-5_K": margin},
            "non_blocking_diagnostic_rtol_1e-8": level_1e8,
            "criterion_revision": _revision(
                "BDF frente a Radau < 2e-4 K y < 1e-6 relativo en C con las tolerancias del ejemplo de Seborg (rtol=1e-8).",
                {"T_K": 2e-4, "C_relative": 1e-6}, {"T_K": level_1e8["max_difference_T_K"], "C_relative": level_1e8["max_difference_C_relative"]},
                "Criterio sin cambios (BDF frente a Radau < 2e-4 K y < 1e-6 relativo en C en perturbation_plus y "
                "coolant_step_290) con la configuración corregida del ejemplo (rtol=1e-10, atol=1e-12). Bloquea además "
                "un barrido de autoconvergencia de BDF contra Radau rtol=1e-12: monótono y reducción ≥ ×5 entre 1e-8 y 1e-10.",
                {"T_K": 2e-4, "C_relative": 1e-6, "self_convergence_reduction": 5.},
                "product_configuration_fixed_criterion_unchanged",
                "Hallazgo del producto: rtol=1e-8 no basta en el transitorio rápido que sale de la silla (~7 K/s). "
                "Se fija la tolerancia del ejemplo por estudio de convergencia con una década de margen bajo el "
                "objetivo (≤ 2e-5 K): 1e-9 no la cumple y 1e-10 sí. default_case(), isotermo y lote siguen en 1e-8."),
            "tolerances": {"bdf_radau_T_K": 2e-4, "bdf_radau_C_relative": 1e-6, "refinement_reduction": 5.,
                           "refinement_floor": 1e-8, "self_convergence_reduction": 5., "decade_margin_K": 2e-5}}


def check_coolant_steps(seborg):
    roots = reference_steady_states(seborg, low=300., high=450.)
    mid = roots[1]
    start = (mid["concentration_A_mol_m3"], mid["concentration_B_mol_m3"], mid["temperature_K"])
    # 290 K: estacionario estable único; el final debe coincidir con la raíz algebraica.
    algebraic_290 = reference_steady_states(seborg, inputs={"coolant_temperature_K": 290.}, low=300., high=450.)
    run_290 = simulate_dynamic_reactor(_at_state(seborg, start, events=[{"time_s": 60., "changes": {"coolant_temperature_K": 290.}}],
                                                 duration_s=3600., output_interval_s=.5))
    f = run_290["summary"]["final_state"]
    target = min([r for r in algebraic_290 if r["stable"]], key=lambda r: abs(r["temperature_K"] - f["temperature_K"]))
    step_290 = {"coolant_temperature_K": 290., "algebraic_steady_states": algebraic_290, "matched_root": target,
                "final_state": f, "error_T_K": abs(f["temperature_K"] - target["temperature_K"]),
                "error_C_A_relative": abs(f["concentration_A_mol_m3"] - target["concentration_A_mol_m3"]) / 1000.,
                **_evidence(run_290)}
    step_290["passed"] = bool(run_290["summary"]["success"] and step_290["error_T_K"] < 2e-4 and step_290["error_C_A_relative"] < 1e-6)
    # 305 K: raíz única inestable dentro de la cota a priori y ciclo límite de referencia por BVP.
    inputs = {"coolant_temperature_K": 305.}
    bounds = steady_temperature_bounds(seborg, inputs)
    algebraic = reference_steady_states(seborg, inputs=inputs, low=bounds[0], high=bounds[1])
    root_ok = (len(algebraic) == 1 and algebraic[0]["trace_1_min"] > 0 and algebraic[0]["determinant_1_min2"] > 0
               and all(e[1] != 0 for e in algebraic[0]["eigenvalues_1_s"]))
    orbit = periodic_orbit_reference(seborg, inputs, tol=1e-8)
    coarse = periodic_orbit_reference(seborg, inputs, tol=1e-6)
    period_change = abs(orbit["period_s"] - coarse["period_s"]) / orbit["period_s"]
    orbit_ok = orbit["status"] == 0 and coarse["status"] == 0 and period_change < 1e-8
    floquet_ok = 0 < orbit["floquet_multiplier"] < 1
    production = {}
    for method in ("BDF", "Radau"):
        result = simulate_dynamic_reactor(_at_state(seborg, start, events=[{"time_s": 60., "changes": inputs}],
                                                    duration_s=3600., output_interval_s=.125, method=method))
        times, _, _, t = _arrays(result)
        metrics = limit_cycle_metrics(times, t, start_time=1800.)
        entry = {"metrics": metrics, **_evidence(result)}
        if metrics:
            entry["errors_vs_orbit"] = {"period_relative": abs(metrics["period_s"] - orbit["period_s"]) / orbit["period_s"],
                                        "max_K": abs(metrics["max_K"] - orbit["max_K"]), "min_K": abs(metrics["min_K"] - orbit["min_K"])}
            entry["passed"] = bool(result["summary"]["success"] and metrics["cycles"] >= 10
                                   and entry["errors_vs_orbit"]["period_relative"] < 1e-6
                                   and entry["errors_vs_orbit"]["max_K"] < 2e-4 and entry["errors_vs_orbit"]["min_K"] < 2e-4)
        else:
            entry["passed"] = False
        production[method] = entry
    separation = (production["BDF"]["metrics"]["min_K"] - f["temperature_K"]) if production["BDF"]["metrics"] else float("nan")
    separation_ok = bool(separation > 1.)
    step_305 = {"coolant_temperature_K": 305., "steady_temperature_bounds_K": list(bounds), "algebraic_steady_states": algebraic,
                "unique_unstable_focus": bool(root_ok), "reference_orbit": orbit, "reference_orbit_tol_1e-6": coarse,
                "period_change_tol_1e-6_vs_1e-8": period_change, "floquet_multiplier_stable": bool(floquet_ok),
                "production_vs_orbit": production, "cycle_min_minus_290_final_K": separation}
    step_305["passed"] = bool(root_ok and orbit_ok and floquet_ok and separation_ok
                              and all(p["passed"] for p in production.values()))
    coarse_times, _, _, coarse_t = _arrays(simulate_dynamic_reactor(_at_state(
        seborg, start, events=[{"time_s": 60., "changes": inputs}], duration_s=3600., output_interval_s=.5)))
    sampled_05 = limit_cycle_metrics(coarse_times, coarse_t, start_time=1800.)
    return {"name": "coolant_steps_root_and_limit_cycle", "previous_name": "coolant_steps_vs_algebraic_roots",
            "passed": bool(step_290["passed"] and step_305["passed"]),
            "reference": "290 K: raíz algebraica con la T_c final. 305 K: raíz única en la cota a priori, órbita periódica "
                         "por solve_bvp (s=t/P, y(0)=y(1), dT/dt(0)=0) sobre un RHS propio, Floquet por Liouville",
            "steps": [step_290, step_305], "published_curve_reproduced": False,
            "diagnostic_sampling_0_5_s": sampled_05,
            "criterion_revision": _revision(
                "Escalones de T_c 300→305 K y 300→290 K: estacionarios finales distintos que coinciden con raíces algebraicas.",
                {"final_T_K": 2e-4, "final_C_A_relative": 1e-6},
                {"305_K": "sin estacionario estable; ciclo límite entre 362,45 y 405,45 K"},
                "290 K sin cambios. 305 K: exactamente una raíz en la cota a priori de T estacionaria, con traza > 0, "
                "det > 0 y autovalores complejos; órbita de referencia por solve_bvp (status 0 con tol=1e-8; periodo con "
                "tol=1e-6 frente a 1e-8 < 1e-8 relativo); producción BDF y Radau por separado, t ≥ 1800 s y ≥ 10 ciclos "
                "a 0,125 s: |ΔP|/P < 1e-6, |ΔT_max| y |ΔT_min| < 2e-4 K; 0 < μ < 1; T_min del ciclo − T final a 290 K > 1 K.",
                {"period_relative": 1e-6, "extrema_K": 2e-4, "bvp_tol": 1e-8, "bvp_period_change": 1e-8,
                 "floquet_multiplier": [0., 1.], "separation_K": 1.},
                "specification_false_physical_premise",
                "Con T_c=305 K la única raíz algebraica es un foco inestable: no existe estacionario final y la "
                "trayectoria tiende a un ciclo límite. El criterio original suponía un estacionario que no existe."),
            "tolerances": {"final_T_K": 2e-4, "final_C_A_relative": 1e-6, "period_relative": 1e-6, "extrema_K": 2e-4,
                           "bvp_period_change": 1e-8, "separation_K": 1.}}


def run_checks():
    cases = example_cases()
    seborg = cases["seborg_cstr.json"]
    checks = [check_published_nominal(seborg), check_multiplicity(seborg), check_linear_response(seborg),
              check_isothermal(cases), check_adiabatic_batch(cases), check_solvers_and_refinement(cases, seborg),
              check_coolant_steps(seborg)]
    revised = [c["name"] for c in checks if "criterion_revision" in c]
    return {"schema_version": SCHEMA, "success": all(c["passed"] for c in checks),
            "data_kind": "synthetic_theoretical_verification", "comparison_with_external_simulator_executed": False,
            "original_specification": {"criteria_met_as_written": 4, "criteria_total": 7, "revised_checks": revised},
            "checks": checks}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out"); parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        from dynamic_calibration_cli import guard_outputs, _write_json
        if args.out: guard_outputs([args.out], [], overwrite=args.overwrite)
        report = run_checks()
        if args.out: _write_json(args.out, report, overwrite=args.overwrite)
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if report["success"] else 1
    except (ValueError, OSError, ImportError) as exc:
        print(str(exc), file=sys.stderr); return 2


if __name__ == "__main__": sys.exit(main())

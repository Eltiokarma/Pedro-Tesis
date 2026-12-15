"""Evidencia de aceptación del reactor transitorio dynamic-reactor/v1.

Verificación teórica sintética: compara el integrador de producción con
referencias independientes (raíces algebraicas, jacobiano analítico, expm,
fórmula cerrada y cuadratura). No ejecuta otro simulador ni usa mediciones.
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
                                      reference_jacobian, reference_steady_states, steady_residual)

SCHEMA = "dynamic-reactor-verification/v1"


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


def check_linear_response(seborg):
    roots = reference_steady_states(seborg, low=300., high=450.)
    mid = roots[1]
    base_state = (mid["concentration_A_mol_m3"], mid["concentration_B_mol_m3"], mid["temperature_K"])
    jac = reference_jacobian(seborg, mid["concentration_A_mol_m3"], mid["temperature_K"], seborg["inputs"])
    settings = dict(duration_s=30., output_interval_s=.5, max_step_s=.5, rtol=1e-12, atol=1e-10)
    base = simulate_dynamic_reactor(_at_state(seborg, base_state, **settings))
    _, bc, _, bt = _arrays(base)
    levels = []
    for delta in (1e-4, 5e-5):
        state = (base_state[0] * (1 + delta), base_state[1], base_state[2] * (1 + delta))
        result = simulate_dynamic_reactor(_at_state(seborg, state, **settings))
        times, c, _, t = _arrays(result)
        lin = linear_reference(jac, [base_state[0] * delta, base_state[2] * delta], times)
        dev = np.column_stack((c - bc, t - bt))
        errors = np.max(np.abs(dev - lin), axis=0) / np.max(np.abs(lin), axis=0)
        levels.append({"relative_perturbation": delta, "relative_error_C_A": float(errors[0]), "relative_error_T": float(errors[1]),
                       "max_deviation_T_K": float(np.max(np.abs(lin[:, 1]))), **_evidence(result)})
    worst = [max(l["relative_error_C_A"], l["relative_error_T"]) for l in levels]
    tolerance_ok = worst[0] < 1e-3
    second_order = worst[1] < worst[0] and worst[0] / worst[1] > 1.8
    return {"name": "linear_response_vs_expm", "passed": bool(tolerance_ok and second_order and base["summary"]["success"]),
            "reference": "desviación expm(J t)·δx0 con J analítico en el estacionario intermedio (silla); "
                         "desviación simulada = perturbada − base, mismas tolerancias",
            "levels": levels, "error_ratio_half_perturbation": worst[0] / worst[1],
            "criteria_met": {"relative_error_below_1e-3": bool(tolerance_ok), "error_decreases_O_delta2": bool(second_order)},
            "failure_cause": None if tolerance_ok else (
                "Error no lineal, no numérico: el error relativo se divide por ~2 al dividir δ por 2 (desviación O(δ²)). "
                "En la silla la desviación crece como exp(0,0472 s⁻¹·t) ≈ ×4,1 en 30 s, de 0,035 K a ~0,14 K; con "
                "E/(R T²)=0,0714 1/K la curvatura de Arrhenius da un término cuadrático de ~0,9 % de la desviación. "
                "Con este punto de operación δ=1e-4 no cumple 1e-3; se estima que haría falta δ≲1e-5."),
            "tolerances": {"relative_error": 1e-3, "min_error_ratio_for_half_delta": 1.8}}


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
    for label, scenario in scenarios.items():
        a = simulate_dynamic_reactor(scenario)
        b = _run(scenario, method="Radau")
        _, ca, cba, ta = _arrays(a)
        _, cb, cbb, tb = _arrays(b)
        scale = scenario["inputs"]["feed_concentration_A_mol_m3"]
        comparisons.append({"scenario": label, "max_difference_T_K": float(np.max(np.abs(ta - tb))),
                            "max_difference_C_relative": float(max(np.max(np.abs(ca - cb)), np.max(np.abs(cba - cbb))) / scale),
                            "bdf": _evidence(a), "radau": _evidence(b)})
    agree = all(c["bdf"]["summary"]["success"] and c["radau"]["summary"]["success"] and c["max_difference_T_K"] < 2e-4
                and c["max_difference_C_relative"] < 1e-6 for c in comparisons)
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
    sweep = []
    for rtol, atol in ((1e-8, 1e-9), (1e-9, 1e-10), (1e-10, 1e-12)):
        scenario = scenarios["perturbation_plus"]
        _, ca, _, ta = _arrays(_run(scenario, rtol=rtol, atol=atol))
        _, cb, _, tb = _arrays(_run(scenario, rtol=rtol, atol=atol, method="Radau"))
        sweep.append({"rtol": rtol, "atol": atol, "max_difference_T_K": float(np.max(np.abs(ta - tb))),
                      "max_difference_C_relative": float(np.max(np.abs(ca - cb)) / scenario["inputs"]["feed_concentration_A_mol_m3"])})
    failure = None if agree else (
        "Con las tolerancias del ejemplo (rtol=1e-8, atol=1e-9) BDF y Radau difieren más que 2e-4 K en el transitorio "
        "rápido que sale de la silla (máximo cerca de t=40 s). La diferencia baja con rtol (barrido diagnóstico), por lo "
        "que es error de truncamiento acumulado, no un defecto del modelo; el criterio no se cumple con la configuración por defecto.")
    return {"name": "bdf_radau_and_refinement", "passed": bool(agree and all(r["passed"] for r in refinement)),
            "failure_cause": failure, "diagnostic_tolerance_sweep_perturbation_plus": sweep,
            "reference": "BDF frente a Radau en trayectorias no lineales de Seborg; refinamiento rtol=1e-10 frente a "
                         "fórmula cerrada (isotermo) y cuadratura (lote adiabático)",
            "comparisons": comparisons, "refinement": refinement,
            "tolerances": {"bdf_radau_T_K": 2e-4, "bdf_radau_C_relative": 1e-6, "refinement_reduction": 5., "refinement_floor": 1e-8}}


def check_coolant_steps(seborg):
    roots = reference_steady_states(seborg, low=300., high=450.)
    mid = roots[1]
    start = (mid["concentration_A_mol_m3"], mid["concentration_B_mol_m3"], mid["temperature_K"])
    steps = []
    for tc in (290., 305.):
        algebraic = reference_steady_states(seborg, inputs={"coolant_temperature_K": tc}, low=300., high=450.)
        stable = [r for r in algebraic if r["stable"]]
        event = [{"time_s": 60., "changes": {"coolant_temperature_K": tc}}]
        runs = {}
        for method in ("BDF", "Radau"):
            runs[method] = simulate_dynamic_reactor(_at_state(seborg, start, events=event, duration_s=3600.,
                                                              output_interval_s=.5, method=method))
        f = runs["BDF"]["summary"]["final_state"]
        entry = {"coolant_temperature_K": tc, "algebraic_steady_states": algebraic, "final_state_bdf": f,
                 "final_state_radau": runs["Radau"]["summary"]["final_state"],
                 "bdf": {k: v for k, v in _evidence(runs["BDF"]).items()}, "radau": _evidence(runs["Radau"])}
        if stable:
            target = min(stable, key=lambda r: abs(r["temperature_K"] - f["temperature_K"]))
            entry["matched_root"] = target
            entry["error_T_K"] = abs(f["temperature_K"] - target["temperature_K"])
            entry["error_C_A_relative"] = abs(f["concentration_A_mol_m3"] - target["concentration_A_mol_m3"]) / 1000.
            entry["passed"] = bool(runs["BDF"]["summary"]["success"] and entry["error_T_K"] < 2e-4 and entry["error_C_A_relative"] < 1e-6)
        else:
            metrics = {}
            for method, result in runs.items():
                times, _, _, t = _arrays(result)
                metrics[method] = limit_cycle_metrics(times, t, start_time=1800.)
            entry["limit_cycle"] = metrics
            entry["passed"] = False
            entry["failure_cause"] = ("Con T_c=305 K el único estacionario algebraico en [300, 450] K es un foco inestable; "
                                      "no existe estacionario final y la trayectoria converge a un ciclo límite. El criterio "
                                      "'estacionario final = raíz algebraica' no es alcanzable para este escalón.")
            if all(metrics.values()):
                b, r = metrics["BDF"], metrics["Radau"]
                agreement = {"period_relative": abs(b["period_s"] - r["period_s"]) / b["period_s"],
                             "max_K": abs(b["max_K"] - r["max_K"]), "min_K": abs(b["min_K"] - r["min_K"])}
                entry["limit_cycle_agreement"] = agreement
                entry["limit_cycle_consistent"] = bool(agreement["period_relative"] < 1e-4 and agreement["max_K"] < 1e-3
                                                       and agreement["min_K"] < 1e-3 and b["max_K"] - b["min_K"] > 1.)
                entry["limit_cycle_tolerances"] = {"period_relative": 1e-4, "extrema_K": 1e-3, "min_peak_to_peak_K": 1.}
        steps.append(entry)
    distinct = abs(steps[0]["final_state_bdf"]["temperature_K"] - steps[1]["final_state_bdf"]["temperature_K"]) > 1.
    return {"name": "coolant_steps_vs_algebraic_roots", "passed": bool(distinct and all(s["passed"] for s in steps)),
            "reference": "raíces algebraicas con la T_c final; arranque en el estacionario intermedio (nominal), escalón a 60 s",
            "steps": steps, "published_curve_reproduced": False,
            "tolerances": {"final_T_K": 2e-4, "final_C_A_relative": 1e-6, "distinct_final_T_K": 1.}}


def run_checks():
    cases = example_cases()
    seborg = cases["seborg_cstr.json"]
    checks = [check_published_nominal(seborg), check_multiplicity(seborg), check_linear_response(seborg),
              check_isothermal(cases), check_adiabatic_batch(cases), check_solvers_and_refinement(cases, seborg),
              check_coolant_steps(seborg)]
    return {"schema_version": SCHEMA, "success": all(c["passed"] for c in checks),
            "data_kind": "synthetic_theoretical_verification", "comparison_with_external_simulator_executed": False,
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

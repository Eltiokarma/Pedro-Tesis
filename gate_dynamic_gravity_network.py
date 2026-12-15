"""Evidencia de aceptación de tanques con descarga por gravedad (dynamic-gravity-network/v1).

Referencias independientes del integrador de producción: Torricelli cerrado,
estacionario algebraico de Johansson (2000), exponencial matricial de modelos
lineales y linealizados, y respuesta exponencial de mezcla. Verificación
teórica sintética; no hay validación experimental ni otro simulador ejecutado.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np

import dynamic_gravity_network_examples as ex
from dynamic_gravity_network import simulate_gravity_network, steady_levels

CONSERVATION = 1e-9
TANKS4 = ("Tank1", "Tank2", "Tank3", "Tank4")


def _levels(result, tanks):
    return np.array([[p["tanks"][t]["level_m"] for t in tanks] for p in result["series"]])


def _times(result):
    return np.array([p["time_s"] for p in result["series"]])


def _audit_ok(result):
    return max(result["audit"]["max_relative_residual"].values()) < CONSERVATION


def _run_record(result, case):
    return {"summary": result["summary"], "audit": result["audit"], "events": result["events"],
            "configuration_sha256": result["metadata"]["config_sha256"], "solver_settings": case["simulation"]}


def check_torricelli():
    case = ex.torricelli_case()
    result = simulate_gravity_network(case)
    reference = ex.torricelli_level(case, _times(result))
    level_error = float(np.max(np.abs(_levels(result, ["Drum"])[:, 0] - reference) / reference))
    exact_stop = ex.torricelli_time_to_level(case, case["tanks"][0]["min_level_m"])
    stop_error = abs(result["summary"]["final_time_s"] - exact_stop) / exact_stop
    drained = 1 - result["series"][-1]["tanks"]["Drum"]["level_m"] / case["tanks"][0]["initial_level_m"]
    passed = (result["summary"]["status"] == "limit" and result["summary"]["stop_reason"] == "Drum.minimum_level"
              and level_error < 1e-7 and stop_error < 1e-6 and _audit_ok(result))
    return {"name": "torricelli_exact", "passed": bool(passed),
            "reference": "sqrt(h) = sqrt(h0) - (a/(2A)) sqrt(2g) t; parada analítica en h = 0,05 h0",
            "tolerances": {"level_relative": 1e-7, "stop_time_relative": 1e-6, "conservation_relative": CONSERVATION},
            "errors": {"level_relative": level_error, "stop_time_relative": stop_error},
            "stop_time_s": {"simulated": result["summary"]["final_time_s"], "analytical": exact_stop},
            "drained_fraction": drained, **_run_record(result, case)}


def check_quadruple_steady():
    case = ex.quadruple_tank_case()
    p = ex.JOHANSSON_P_MINUS
    result = simulate_gravity_network(case)
    closed = ex.quadruple_tank_steady(case)
    simulated = _levels(result, TANKS4)[-1]
    solver = np.array([steady_levels(case)[t] for t in TANKS4])
    sim_error = float(np.max(np.abs(simulated - closed) / closed))
    solver_error = float(np.max(np.abs(solver - closed) / closed))
    published = np.array(p["published_levels_cm"]) * 1e-2
    published_error = np.abs(simulated - published) / published
    model_T = ex.quadruple_tank_time_constants(case, simulated)
    T_error = np.abs(model_T - np.array(p["published_time_constants_s"]))
    gated = [0, 1, 3]
    passed = (result["summary"]["success"] and sim_error < 1e-6 and solver_error < 1e-10
              and all(published_error[i] < 0.02 for i in gated) and np.all(T_error <= 1.0) and _audit_ok(result))
    return {"name": "quadruple_tank_minimum_phase_steady_state", "passed": bool(passed),
            "reference": "estacionario algebraico cerrado de Johansson (2000) y valores publicados del punto P-",
            "classification": case["provenance"]["classification"],
            "tolerances": {"steady_relative_simulated": 1e-6, "steady_relative_steady_levels": 1e-10,
                           "published_levels_relative_h1_h2_h4": 0.02, "time_constants_abs_s": 1.0,
                           "conservation_relative": CONSERVATION},
            "errors": {"steady_relative_simulated": sim_error, "steady_relative_steady_levels": solver_error,
                       "published_levels_relative": dict(zip(TANKS4, map(float, published_error))),
                       "time_constants_abs_s": dict(zip(TANKS4, map(float, T_error)))},
            "levels_cm": {"simulated": dict(zip(TANKS4, map(float, simulated * 100))),
                          "closed_form": dict(zip(TANKS4, map(float, closed * 100))),
                          "published": dict(zip(TANKS4, p["published_levels_cm"]))},
            "time_constants_s": {"model": dict(zip(TANKS4, map(float, model_T))),
                                 "published": dict(zip(TANKS4, p["published_time_constants_s"]))},
            "known_discrepancy": {"tank": "Tank3", "published_cm": p["published_levels_cm"][2],
                                  "closed_form_cm": float(closed[2] * 100),
                                  "relative_difference": float(published_error[2]), "gated": False,
                                  "note": "h3 publicado (1,8 cm) no es coherente con los parámetros transcritos; "
                                          "T3 = 23 s publicado sí lo es con 1,63 cm. No se ajustan parámetros."},
            **_run_record(result, case)}


def _step_run(fraction):
    case = ex.quadruple_tank_case()
    closed = ex.quadruple_tank_steady(case)
    for tank, level in zip(case["tanks"], closed):
        tank["initial_level_m"] = float(level)
    base_q = case["pumps"][0]["volumetric_flow_m3_s"]
    case["pumps"][0]["volumetric_flow_m3_s"] = base_q * (1 + fraction)
    case["simulation"].update(duration_s=1000.0, output_interval_s=5.0, max_step_s=5.0)
    case["provenance"]["notes"] += f" Escalón de {fraction:.1%} en el caudal de la bomba 1 desde P-."
    result = simulate_gravity_network(case)
    times = _times(result)
    deviation = _levels(result, TANKS4) - closed
    linear = ex.quadruple_tank_linear_step(ex.quadruple_tank_case(), base_q * fraction, times)
    # Estructural (patrón de A y b), no comparación de una trayectoria en coma
    # flotante contra cero: con numpy 2.4 el tanque 3 recibía ~1e-19 m de
    # redondeo de expm y dejaba de excluirse.
    responding = ex.quadruple_tank_step_responders(ex.quadruple_tank_case())
    absolute = {TANKS4[i]: float(np.max(np.abs(deviation[:, i] - linear[:, i]))) for i in responding}
    relative = {TANKS4[i]: absolute[TANKS4[i]] / float(np.max(np.abs(linear[:, i]))) for i in responding}
    return result, case, absolute, relative, [TANKS4[i] for i in range(4) if i not in responding]


def check_quadruple_linear_step():
    big, big_case, big_abs, big_rel, silent = _step_run(0.01)
    small, small_case, small_abs, small_rel, _ = _step_run(0.005)
    ratio = {t: big_abs[t] / small_abs[t] for t in big_abs}
    passed = (big["summary"]["success"] and small["summary"]["success"]
              and max(big_rel.values()) < 0.01 and max(small_rel.values()) < 0.01
              and all(3.6 <= r <= 4.4 for r in ratio.values()) and _audit_ok(big) and _audit_ok(small))
    return {"name": "quadruple_tank_linearised_step", "passed": bool(passed),
            "reference": "expm de la matriz linealizada analítica del artículo (diagonal -1/T_i; acoples "
                         "A3/(A1 T3) y A4/(A2 T4)) con T_i del estacionario cerrado",
            "tolerances": {"relative_to_level_variation": 0.01, "error_ratio_1pct_over_0p5pct": [3.6, 4.4],
                           "conservation_relative": CONSERVATION},
            "errors": {"relative_1pct": big_rel, "relative_0p5pct": small_rel,
                       "absolute_m_1pct": big_abs, "absolute_m_0p5pct": small_abs, "ratio": ratio},
            "tanks_without_linear_response": silent,
            "runs": [_run_record(big, big_case), _run_record(small, small_case)]}


def _cascade_error(case):
    result = simulate_gravity_network(case)
    reference = ex.linear_cascade_reference(case, _times(result))
    return result, float(np.max(np.abs(_levels(result, ["Upper", "Lower"]) - reference) / np.abs(reference)))


def check_linear_cascade():
    case = ex.linear_cascade_case()
    result, error = _cascade_error(case)
    passed = result["summary"]["success"] and error < 1e-7 and _audit_ok(result)
    return {"name": "linear_cascade_expm", "passed": bool(passed),
            "reference": "exponencial de la matriz afín aumentada de dos tanques con q = h/R",
            "tolerances": {"level_relative": 1e-7, "conservation_relative": CONSERVATION},
            "errors": {"level_relative": error}, **_run_record(result, case)}


def _mixing_errors(case):
    result = simulate_gravity_network(case)
    reference = ex.mixing_reference(case, _times(result))
    temperature = max(float(np.max(np.abs(np.array([p["tanks"][t]["temperature_K"] for p in result["series"]])
                                          - reference[t]["temperature_K"]))) for t in reference)
    tracer = max(float(np.max(np.abs(np.array([p["tanks"][t]["tracer_mass_fraction"] for p in result["series"]])
                                     - reference[t]["tracer_mass_fraction"]))) for t in reference)
    level = max(float(np.max(np.abs(np.array([p["tanks"][t["id"]]["level_m"] for p in result["series"]])
                                    - t["initial_level_m"]) / t["initial_level_m"])) for t in case["tanks"])
    return result, temperature, tracer, level, {t: reference[t]["tau_s"] for t in reference}


def check_mixing():
    case = ex.mixing_case()
    result, temperature, tracer, level, taus = _mixing_errors(case)
    passed = (result["summary"]["success"] and temperature < 2e-4 and tracer < 3e-6 and level < 1e-9
              and _audit_ok(result))
    return {"name": "steady_level_tracer_and_energy", "passed": bool(passed),
            "reference": "mezclador perfecto con nivel estacionario cerrado: x(t) = x_in + (x0 - x_in) exp(-t/tau), tau = m/mdot",
            "tolerances": {"temperature_K": 2e-4, "tracer_fraction": 3e-6, "level_drift_relative": 1e-9,
                           "conservation_relative": CONSERVATION},
            "errors": {"temperature_K": temperature, "tracer_fraction": tracer, "level_drift_relative": level},
            "residence_times_s": taus, **_run_record(result, case)}


def check_methods_and_refinement():
    loose = {"rtol": 1e-6, "atol": 1e-9}
    refined = {"rtol": 1e-11, "atol": 1e-12, "max_step_s": 1.0}
    cases = []
    for label, base, measure in (
            ("linear_cascade", ex.linear_cascade_case(), lambda c: _cascade_error(c)),
            ("steady_level_mixing", ex.mixing_case(), lambda c: (lambda r: (r[0], r[1] / 40.0))(_mixing_errors(c))),
            ("torricelli", ex.torricelli_case(), None)):
        runs = []
        for name, settings in (("BDF", loose), ("Radau", {**loose, "method": "Radau"}), ("refined", refined)):
            case = ex.with_settings(base, **settings)
            if measure is None:
                result = simulate_gravity_network(case)
                reference = ex.torricelli_level(case, _times(result))
                error = float(np.max(np.abs(_levels(result, ["Drum"])[:, 0] - reference) / reference))
                ok = result["summary"]["stop_reason"] == "Drum.minimum_level"
            else:
                result, error = measure(case)
                ok = result["summary"]["success"]
            runs.append({"method": name, "error": error, "completed_as_expected": bool(ok),
                         **_run_record(result, case)})
        reduction_ok = runs[2]["error"] < max(1e-9, runs[0]["error"] / 5)
        cases.append({"case": label, "runs": runs, "refinement_ok": bool(reduction_ok),
                      "error_metric": "relative level" if label != "steady_level_mixing"
                      else "temperature error / 40 K step"})
    passed = all(c["refinement_ok"] and all(r["completed_as_expected"] and r["error"] < 1e-4
                                            and max(r["audit"]["max_relative_residual"].values()) < CONSERVATION
                                            for r in c["runs"]) for c in cases)
    return {"name": "bdf_radau_and_refinement", "passed": bool(passed),
            "reference": "mismas referencias cerradas; BDF y Radau con rtol 1e-6 frente a BDF refinado",
            "tolerances": {"each_method_error": 1e-4, "refinement_reduction": 5.0, "refinement_floor": 1e-9,
                           "conservation_relative": CONSERVATION},
            "cases": cases}


def run_checks():
    checks = [check_torricelli(), check_quadruple_steady(), check_quadruple_linear_step(),
              check_linear_cascade(), check_mixing(), check_methods_and_refinement()]
    return {"schema_version": "dynamic-gravity-network-verification/v1",
            "success": all(c["passed"] for c in checks),
            "data_kind": "synthetic_theoretical_verification",
            "comparison_with_external_simulator_executed": False,
            "experimental_validation": False,
            "checks": checks}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        from dynamic_calibration_cli import _write_json, guard_outputs
        if args.out:
            guard_outputs([args.out], [], overwrite=args.overwrite)
        report = run_checks()
        if args.out:
            _write_json(args.out, report, overwrite=args.overwrite)
        print(json.dumps({"success": report["success"],
                          "checks": {c["name"]: c["passed"] for c in report["checks"]}},
                         ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if report["success"] else 1
    except (ValueError, OSError, ImportError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

"""Evidencia de aceptación de redes con presiones nodales (dynamic-pressure-network/v1).

Referencias independientes del integrador y del solver nodal de producción:
soluciones cerradas de vaciado e igualación, cuadratura, Hardy Cross por
mallas, `dynamic_hydraulics.solve_circuit`, reducción de Kron con
exponencial matricial y linealización analítica. Verificación teórica
sintética; no hay validación experimental ni otro simulador ejecutado.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys

import numpy as np

import dynamic_pressure_network_examples as ex
from dynamic_pressure_network import (SpecificationError, network_state, simulate_pressure_network,
                                      specification_report, validate_pressure_network)

CONSERVATION = 1e-10
JUNCTION_BALANCE = 1e-12


def _times(result):
    return np.array([p["time_s"] for p in result["series"]])


def _levels(result, tank):
    return np.array([p["tanks"][tank]["level_m"] for p in result["series"]])


def _audit_ok(result):
    audit = result["audit"]
    return (max(audit["max_relative_residual"].values()) < CONSERVATION
            and audit["max_junction_imbalance_relative"] < JUNCTION_BALANCE)


def _run_record(result, case):
    audit = {k: v for k, v in result["audit"].items() if k != "initializations"}
    return {"summary": result["summary"], "audit": audit, "events": result["events"],
            "initializations": result["audit"]["initializations"],
            "configuration_sha256": result["metadata"]["config_sha256"], "solver_settings": case["simulation"]}


def _drain_error(case):
    result = simulate_pressure_network(case)
    reference = ex.pressurized_drain_reference(case)
    times, levels = _times(result), _levels(result, "Vessel")
    error = float(np.max(np.abs(levels - reference["level_at"](times)) / levels))
    return result, reference, error


def check_pressurized_drain():
    case = ex.pressurized_drain_case()
    result, reference, error = _drain_error(case)
    exact_stop = reference["time_at_level"](case["tanks"][0]["min_level_m"])
    stop_error = abs(result["summary"]["final_time_s"] - exact_stop) / exact_stop
    passed = (result["summary"]["stop_reason"] == "Vessel.minimum_level" and error < 1e-8
              and stop_error < 1e-8 and _audit_ok(result))
    return {"name": "pressurized_tank_drain_exact", "passed": bool(passed),
            "reference": "t = A(2k(q0-q) + r ln(q0/q)) con k = k_tubería + K_válvula/apertura², u = h + const",
            "tolerances": {"level_relative": 1e-8, "stop_time_relative": 1e-8, "conservation_relative": CONSERVATION,
                           "junction_balance_relative": JUNCTION_BALANCE},
            "errors": {"level_relative": error, "stop_time_relative": stop_error},
            "stop_time_s": {"simulated": result["summary"]["final_time_s"], "analytical": exact_stop},
            **_run_record(result, case)}


def check_closed_gas_drain():
    case = ex.closed_gas_drain_case()
    result = simulate_pressure_network(case)
    reference = ex.closed_gas_drain_reference(case)
    times, levels = _times(result), _levels(result, "Accumulator")
    error = float(np.max(np.abs(levels - reference["level_at"](times)) / levels))
    exact_stop = reference["time_at_level"](case["tanks"][0]["min_level_m"])
    stop_error = abs(result["summary"]["final_time_s"] - exact_stop) / exact_stop
    gas = np.array([p["tanks"]["Accumulator"]["gas_pressure_Pa"] for p in result["series"]])
    gas_case = case["tanks"][0]["gas"]
    pv = gas * (gas_case["total_volume_m3"] - case["tanks"][0]["area_m2"] * levels)
    pv_error = float(np.max(np.abs(pv / pv[0] - 1.0)))
    passed = (result["summary"]["stop_reason"] == "Accumulator.minimum_level" and error < 1e-7
              and stop_error < 1e-7 and pv_error < 1e-12 and _audit_ok(result))
    return {"name": "closed_gas_drain_quadrature", "passed": bool(passed),
            "reference": "t(h) = ∫ A/q(h') dh' por cuadratura (quad, epsrel 1e-13) con p V = cte",
            "tolerances": {"level_relative": 1e-7, "stop_time_relative": 1e-7, "pV_invariant_relative": 1e-12,
                           "conservation_relative": CONSERVATION},
            "errors": {"level_relative": error, "stop_time_relative": stop_error, "pV_invariant_relative": pv_error},
            "stop_time_s": {"simulated": result["summary"]["final_time_s"], "quadrature": exact_stop},
            **_run_record(result, case)}


def _two_tanks_error(case):
    result = simulate_pressure_network(case)
    reference = ex.two_tanks_reference(case)
    low, high = _levels(result, "Low"), _levels(result, "High")
    difference = np.array([reference["difference"](a, b) for a, b in zip(low, high)])
    error = float(np.max(np.abs(difference - reference["difference_at"](_times(result))))) / abs(reference["u0"])
    return result, reference, error, difference


def check_two_tanks():
    case = ex.two_tanks_case()
    result, reference, error, difference = _two_tanks_error(case)
    masses = np.array([p["tanks"]["Low"]["mass_kg"] + p["tanks"]["High"]["mass_kg"] for p in result["series"]])
    mass_drift = float(np.max(np.abs(masses - reference["initial_total_mass_kg"])) / reference["initial_total_mass_kg"])
    energy = np.array([p["tanks"]["Low"]["energy_J"] + p["tanks"]["High"]["energy_J"] for p in result["series"]])
    energy_drift = float(np.max(np.abs(energy - energy[0])) / energy[0])
    passed = (result["summary"]["success"] and error < 1e-8 and mass_drift < 1e-13 and energy_drift < 1e-12
              and _audit_ok(result))
    return {"name": "two_tanks_pipe_exact", "passed": bool(passed),
            "reference": "dH/dt = -q(1/A1 + 1/A2) con k q² + r q = dH en serie: t = A_eq(2k(q0-q) + r ln(q0/q))",
            "tolerances": {"head_difference_relative_to_initial": 1e-8, "closed_system_mass_drift": 1e-13,
                           "closed_system_energy_drift": 1e-12, "conservation_relative": CONSERVATION},
            "errors": {"head_difference_relative_to_initial": error, "closed_system_mass_drift": mass_drift,
                       "closed_system_energy_drift": energy_drift},
            "head_difference_m": {"initial": float(difference[0]), "final": float(difference[-1])},
            **_run_record(result, case)}


def check_loop_network():
    case = ex.loop_network_case()
    state = network_state(case)
    reference = ex.hardy_cross(case)
    flow_error = max(abs(state["flows_m3_s"][e] - q) for e, q in reference["flows_m3_s"].items())
    peak = max(abs(q) for q in reference["flows_m3_s"].values())
    head_error = max(abs(state["junction_heads_m"][j] - h) for j, h in reference["junction_heads_m"].items())
    demand = sum(ex.LOOP_DEMANDS.values())
    supply = state["flows_m3_s"]["PR1A"] + state["flows_m3_s"]["PR2B"]
    passed = (state["converged"] and flow_error / peak < 1e-10 and head_error < 1e-9
              and abs(supply - demand) / demand < 1e-12)
    return {"name": "looped_network_hardy_cross", "passed": bool(passed),
            "reference": "Hardy Cross por mallas (dos mallas y un pseudo-lazo entre embalses), implementado aparte "
                         "de la solución nodal",
            "classification": case["provenance"]["classification"],
            "tolerances": {"flow_relative_to_peak": 1e-10, "head_m": 1e-9, "supply_minus_demand_relative": 1e-12},
            "errors": {"flow_relative_to_peak": flow_error / peak, "head_m": head_error,
                       "supply_minus_demand_relative": abs(supply - demand) / demand},
            "hardy_cross_iterations": reference["iterations"], "loops": reference["loops"],
            "newton_iterations": state["iterations"],
            "flows_m3_s": {"nodal": {e: state["flows_m3_s"][e] for e in reference["flows_m3_s"]},
                           "hardy_cross": reference["flows_m3_s"]},
            "junction_pressure_Pa": state["junction_pressure_Pa"],
            "note": "Red y coeficientes propios con la forma de los ejemplos de libro; no se transcribió un "
                    "ejemplo publicado (cotejo con una red publicada pendiente)."}


def check_pump_curve():
    case = ex.pump_circuit_case()
    state = network_state(case)
    reference = ex.pump_circuit_reference(case)
    flow_error = abs(state["flows_m3_s"]["P1"] - reference["flow_m3_s"]) / reference["flow_m3_s"]
    heads = state["heads_m"]
    pump_head = heads["Discharge"] - heads["Sump"]
    head_error = abs(pump_head - reference["pump_head_m"])
    fill = ex.pump_fill_case()
    result = simulate_pressure_network(fill)
    fill_reference = ex.pump_fill_reference(fill, _times(result))
    fill_error = float(np.max(np.abs(_levels(result, "Tank") - fill_reference) / fill_reference))
    passed = (state["converged"] and reference["operating_point_valid"] and flow_error < 1e-10 and head_error < 1e-8
              and result["summary"]["success"] and fill_error < 1e-8 and _audit_ok(result))
    return {"name": "pump_curve_intersection_and_fill", "passed": bool(passed),
            "reference": "dynamic_hydraulics.solve_circuit (intersección bomba-sistema, otro módulo) y llenado "
                         "sqrt(c-h) = sqrt(c-h0) - t/(2A sqrt(kp+k))",
            "tolerances": {"flow_relative": 1e-10, "pump_head_m": 1e-8, "fill_level_relative": 1e-8,
                           "conservation_relative": CONSERVATION},
            "errors": {"flow_relative": flow_error, "pump_head_m": head_error, "fill_level_relative": fill_error},
            "operating_point": {"flow_m3_s": state["flows_m3_s"]["P1"], "pump_head_m": pump_head,
                                "solve_circuit_flow_m3_s": reference["flow_m3_s"]},
            **_run_record(result, fill)}


def _affine_error(case):
    result = simulate_pressure_network(case)
    reference = ex.affine_reference(case, _times(result))
    levels = np.array([_levels(result, t) for t in ("T1", "T2", "T3")]).T
    return result, float(np.max(np.abs(levels - reference) / np.abs(reference)))


def check_affine_expm():
    case = ex.affine_network_case()
    result, error = _affine_error(case)
    passed = result["summary"]["success"] and error < 1e-8 and _audit_ok(result)
    return {"name": "linear_network_kron_expm", "passed": bool(passed),
            "reference": "reducción de Kron de la matriz de conductancias (uniones eliminadas) y exponencial de la "
                         "matriz afín aumentada",
            "tolerances": {"level_relative": 1e-8, "conservation_relative": CONSERVATION},
            "errors": {"level_relative": error}, **_run_record(result, case)}


def _step_run(fraction):
    case = ex.linearised_plant_case()
    pump = case["elements"][0]
    delta = pump["speed_fraction"] * fraction
    pump_case = copy.deepcopy(case)
    pump_case["elements"][0]["speed_fraction"] = pump["speed_fraction"] + delta
    pump_case["provenance"]["notes"] += f" Escalón de {fraction:.1%} en la velocidad de la bomba."
    result = simulate_pressure_network(pump_case)
    times = _times(result)
    deviation = np.array([_levels(result, "Pressurized") - ex.LINEARISED["h1"],
                          _levels(result, "Open") - ex.LINEARISED["h2"]]).T
    linear, jacobian = ex.linearised_reference(case, delta, times)
    absolute = np.max(np.abs(deviation - linear), axis=0)
    relative = absolute / np.max(np.abs(linear), axis=0)
    return result, pump_case, absolute, relative, jacobian


def check_linearised_step():
    case = ex.linearised_plant_case()
    steady = ex.linearised_steady_residual(case)
    rest = simulate_pressure_network(case)
    drift = max(float(np.max(np.abs(_levels(rest, "Pressurized") - ex.LINEARISED["h1"]))),
                float(np.max(np.abs(_levels(rest, "Open") - ex.LINEARISED["h2"]))))
    big, big_case, big_abs, big_rel, jacobian = _step_run(0.01)
    small, small_case, small_abs, small_rel, _ = _step_run(0.005)
    ratio = big_abs / small_abs
    passed = (steady < 1e-15 and drift < 1e-10 and big["summary"]["success"] and small["summary"]["success"]
              and np.all(big_rel < 0.01) and np.all(small_rel < 0.01) and np.all((ratio >= 3.6) & (ratio <= 4.4))
              and _audit_ok(big) and _audit_ok(small) and _audit_ok(rest))
    return {"name": "closed_gas_pump_linearised_step", "passed": bool(passed),
            "reference": "expm de la jacobiana analítica (bomba H0 s² - kp q², gas p V^1,4 = cte, tubería y válvula "
                         "cuadráticas) escrita aparte",
            "tolerances": {"steady_flow_residual_m3_s": 1e-15, "steady_drift_m": 1e-10,
                           "relative_to_level_variation": 0.01, "error_ratio_1pct_over_0p5pct": [3.6, 4.4],
                           "conservation_relative": CONSERVATION},
            "errors": {"steady_flow_residual_m3_s": steady, "steady_drift_m": drift,
                       "relative_1pct": dict(zip(("Pressurized", "Open"), map(float, big_rel))),
                       "relative_0p5pct": dict(zip(("Pressurized", "Open"), map(float, small_rel))),
                       "ratio": dict(zip(("Pressurized", "Open"), map(float, ratio)))},
            "jacobian_1_s": jacobian.tolist(), "eigenvalues_1_s": sorted(map(float, np.linalg.eigvals(jacobian).real)),
            "runs": [_run_record(rest, case), _run_record(big, big_case), _run_record(small, small_case)]}


def check_events_and_initialization():
    case = ex.events_plant_case()
    result = simulate_pressure_network(case)
    inits = result["audit"]["initializations"]
    final = result["series"][-1]
    isolated = final["junctions"]["J4"]["head_m"] is None and inits[-1]["undetermined_heads"] == ["J4"]
    pump_stopped = all(p["elements"]["P1"]["volumetric_flow_m3_s"] == 0 for p in result["series"] if p["time_s"] > 400)
    at_rest = all(abs(e["volumetric_flow_m3_s"]) < 1e-12 for e in final["elements"].values())
    heads = [final["tanks"]["TK"]["head_m"], final["junctions"]["J3"]["head_m"]]
    passed = (result["summary"]["success"] and all(i["converged"] for i in inits) and len(inits) == 4
              and max(i["max_junction_imbalance_m3_s"] for i in inits) < 1e-8 and isolated and pump_stopped
              and at_rest and abs(heads[0] - heads[1]) < 1e-9 and _audit_ok(result))
    return {"name": "events_consistent_initialization", "passed": bool(passed),
            "reference": "reinicialización algebraica tras cada evento con inventarios continuos; reposo final con "
                         "cargas iguales a ambos lados de la tubería de drenaje",
            "tolerances": {"post_event_junction_imbalance_m3_s": 1e-8, "rest_flow_m3_s": 1e-12,
                           "rest_head_difference_m": 1e-9, "conservation_relative": CONSERVATION},
            "errors": {"post_event_junction_imbalance_m3_s": max(i["max_junction_imbalance_m3_s"] for i in inits),
                       "rest_head_difference_m": abs(heads[0] - heads[1])},
            "undetermined_heads_after_valve_closure": inits[-1]["undetermined_heads"],
            **_run_record(result, case)}


def _expect(case, fragment):
    try:
        validate_pressure_network(case)
    except SpecificationError as exc:
        return fragment in str(exc), str(exc)
    except ValueError as exc:
        return False, "ValueError no específico: " + str(exc)
    return False, "aceptado"


def check_specification_diagnostics():
    cases = []
    # 1. Unión colgada solo de un caudal impuesto que entra y otro que sale: presión sin referencia.
    under = ex.pressurized_drain_case()
    under["junctions"].append(ex._junction("Floating", 0.0))
    under["elements"] += [ex._flow("in", "Atm", "Floating", 1e-3), ex._flow("out", "Floating", "Atm", 1e-3)]
    cases.append(("subdeterminado: unión sin referencia de presión", under, "Subdeterminado"))
    # 2. Dos caudales impuestos distintos en serie: balance imposible.
    over = copy.deepcopy(under)
    over["elements"][-1]["volumetric_flow_m3_s"] = 2e-3
    cases.append(("sobredeterminado: caudales impuestos en serie sin balance", over, "Sobredeterminado"))
    # 3. Caudal impuesto hacia una unión que un cierre de válvula deja sin salida.
    closing = ex.pressurized_drain_case()
    closing["boundaries"].append(ex._boundary("Supply", 0.0))
    closing["elements"].append(ex._flow("feed", "Supply", "J", 1e-3))
    closing["elements"][0] = ex._valve("inlet", "Vessel", "J", 40.0, 1.0)
    closing["events"] = [{"time_s": 50.0, "changes": {"elements": {"inlet": {"opening": 0.0}, "FV": {"opening": 0.0}}}}]
    cases.append(("sobredeterminado tras evento: válvulas cerradas", closing, "Sobredeterminado en t = 50"))
    # 4. Red sin ningún tanque ni frontera.
    none = ex.pressurized_drain_case()
    none["tanks"], none["boundaries"] = [], []
    none["elements"] = [ex._pipe("loop", "J", "J2", k=1.0)]
    none["junctions"].append(ex._junction("J2", 0.0))
    cases.append(("subdeterminado: sin referencias", none, "Subdeterminado"))
    rows = []
    for label, case, fragment in cases:
        ok, message = _expect(case, fragment)
        rows.append({"case": label, "expected": fragment, "diagnosed": bool(ok), "message": message})
    report = specification_report(ex.events_plant_case())
    well_posed = [specification_report(c)["status"] == "well_posed" for c in ex.example_cases().values()]
    passed = all(r["diagnosed"] for r in rows) and all(well_posed) and report["islands_isolated_by_closed_valves"]
    return {"name": "incompatible_specifications_diagnosed", "passed": bool(passed),
            "reference": "islas unidas por elementos con ley de carga: cada una necesita referencia de presión; sin "
                         "ella, sus caudales impuestos deben balancear exactamente",
            "cases": rows, "examples_well_posed": all(well_posed), "events_plant_report": report}


def check_methods_and_refinement():
    loose = {"rtol": 1e-6, "atol": 1e-9}
    refined = {"rtol": 1e-11, "atol": 1e-13, "max_step_s": 2.0}
    rows = []
    for label, base, measure in (
            ("pressurized_drain", ex.pressurized_drain_case(), lambda c: _drain_error(c)[::2]),
            ("two_tanks_pipe", ex.two_tanks_case(), lambda c: _two_tanks_error(c)[::2]),
            ("linear_network", ex.affine_network_case(), _affine_error)):
        runs = []
        for name, settings in (("BDF", loose), ("Radau", {**loose, "method": "Radau"}), ("refined", refined)):
            case = ex.with_settings(base, **settings)
            result, error = measure(case)
            expected = result["summary"]["success"] or result["summary"]["stop_reason"] == "Vessel.minimum_level"
            runs.append({"method": name, "error": error, "completed_as_expected": bool(expected),
                         "conservation_ok": bool(_audit_ok(result)), **_run_record(result, case)})
        reduction = runs[2]["error"] < max(1e-9, runs[0]["error"] / 5)
        rows.append({"case": label, "runs": runs, "refinement_ok": bool(reduction)})
    passed = all(r["refinement_ok"] and all(x["completed_as_expected"] and x["error"] < 1e-4 and x["conservation_ok"]
                                            for x in r["runs"]) for r in rows)
    return {"name": "bdf_radau_and_refinement", "passed": bool(passed),
            "reference": "mismas referencias cerradas; BDF y Radau con rtol 1e-6 frente a BDF refinado",
            "tolerances": {"each_method_error": 1e-4, "refinement_reduction": 5.0, "refinement_floor": 1e-9,
                           "conservation_relative": CONSERVATION},
            "cases": rows}


def run_checks():
    checks = [check_pressurized_drain(), check_closed_gas_drain(), check_two_tanks(), check_loop_network(),
              check_pump_curve(), check_affine_expm(), check_linearised_step(), check_events_and_initialization(),
              check_specification_diagnostics(), check_methods_and_refinement()]
    return {"schema_version": "dynamic-pressure-network-verification/v1",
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

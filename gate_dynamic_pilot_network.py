"""Evidencia de aceptación del adaptador piloto -> red dynamic-network/v1.

Referencias: el simulador del piloto (simulate_dynamic_tank, código
independiente del ensamblador de redes) y, para masa constante sin eventos, una
exponencial de matriz construida aparte desde capacidades y conductancias.
Resultado: synthetic_theoretical_verification; no se ejecuta otro simulador.

Las tolerancias se fijaron antes de medir y no se ajustan a posteriori.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from dynamic_network import simulate_dynamic_network, validate_network
from dynamic_pilot_network import (
    compare_pilot_and_network, compile_pilot_to_network, example_networks, expm_reference,
)
from dynamic_tank import simulate_dynamic_tank

ROOT = Path(__file__).resolve().parent
TEMPERATURE_K = 2e-4
MASS_RELATIVE = 1e-6
TRACER_FRACTION = 3e-6
HEAT_RELATIVE = 1e-9
EXPM_TEMPERATURE_K = 2e-5
NETWORK_RESIDUAL_RELATIVE = 1e-9
ENERGY_RELATIVE = 1e-8
REFINED = {"rtol": 1e-10, "atol": 1e-8, "max_step_s": 5.0}
V1_CASES = ("data/dynamic_examples/heating_500kg.json", "data/dynamic_examples/cooling_feed_step.json",
            "data/dynamic_examples/fill_drain_tracer.json")
V3_CASES = ("data/thermal_loop_examples/energyplus_adiabatic.json",
            "data/thermal_loop_examples/insufficient_power.json",
            "data/thermal_loop_examples/coupled_disturbances.json")


def _load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def _adapt_common_fluid(case):
    """energyplus_adiabatic: tanque desacoplado (UA de pared = 0, sin caudales).

    El original se rechaza por cp distinto (4180 frente a 4183.9 J/kg/K). La
    adaptación documentada iguala el cp del tanque al de la camisa; con la pared
    desacoplada no cambia ninguna temperatura del piloto.
    """
    adapted = copy.deepcopy(case)
    adapted["tank"]["cp_J_kg_K"] = adapted["jacket"]["cp_J_kg_K"]
    return adapted


def _prepared(path):
    """Caso del gate con PI deshabilitado y, si hace falta, fluido común."""
    case = _load(path)
    adaptations = []
    if case["controller"]["enabled"]:
        adaptations.append("controller.enabled=false")
    case["controller"]["enabled"] = False
    rejection = None
    if case["jacket"]["cp_J_kg_K"] != case["tank"]["cp_J_kg_K"]:
        try:
            compile_pilot_to_network(case)
        except ValueError as exc:
            rejection = str(exc)
        case = _adapt_common_fluid(case)
        adaptations.append("tank.cp_J_kg_K = jacket.cp_J_kg_K (tanque térmicamente desacoplado)")
    return case, adaptations, rejection


def _run_entry(path):
    case, adaptations, rejection = _prepared(path)
    report = compare_pilot_and_network(case)
    return {"case": path, "adaptations": adaptations, "expected_rejection_of_original": rejection,
            "pilot_success": report["pilot_summary"]["success"], "network_success": report["network_summary"]["success"],
            "time_grids_identical": report["time_grids_identical"], "compared_samples": report["compared_samples"],
            "errors": {key: report[key] for key in (
                "max_abs_temperature_error_K", "max_relative_tank_mass_error",
                "max_relative_liquid_mass_error_excluding_wall", "max_abs_tracer_mass_fraction_error",
                "max_relative_heat_power_error", "max_relative_utility_flow_error",
                "max_relative_total_energy_error", "initial_total_energy_relative_error")},
            "equivalent_wall_mass_kg": report["equivalent_wall_mass_kg"],
            "network_audit": report["network_audit"], "pilot_audit": report["pilot_audit"],
            "network_max_relative_residual": report["network_max_relative_residual"],
            "configuration_sha256": {"pilot": report["pilot_config_sha256"], "network": report["network_config_sha256"]},
            "solver_settings": case["simulation"]}


def _base_ok(run):
    return run["pilot_success"] and run["network_success"] and run["time_grids_identical"]


def _check(name, passed, reference, classification, tolerances, runs, **extra):
    return {"name": name, "passed": bool(passed), "classification": classification, "reference": reference,
            "tolerances": tolerances,
            "errors": {r["case"]: r["errors"] for r in runs if "errors" in r},
            "audit": {r["case"]: r["network_audit"] for r in runs if "network_audit" in r},
            "configuration_sha256": {r["case"]: r.get("configuration_sha256", r.get("sha256")) for r in runs},
            "runs": runs, **extra}


def _expm_run(case, label):
    case = copy.deepcopy(case)
    case["simulation"].update(REFINED)
    pilot = simulate_dynamic_tank(case)
    compiled = compile_pilot_to_network(case)
    network = simulate_dynamic_network(compiled["network"])
    times = [row["time_s"] for row in pilot["series"]]
    reference = expm_reference(case, times)
    net_rows = {row["time_s"]: row for row in network["series"]}
    keys = {"tank": "tank_temperature_K", "wall": "wall_temperature_K", "jacket": "jacket_temperature_K",
            "utility_reservoir": "utility_reservoir_temperature_K"}
    pilot_error, network_error = {}, {}
    for node, values in reference.items():
        pilot_error[node] = float(np.max(np.abs(np.array([row[keys[node]] for row in pilot["series"]]) - values)))
        network_error[node] = float(np.max(np.abs(np.array([net_rows[t]["nodes"][node]["temperature_K"]
                                                            for t in times]) - values)))
    return {"case": label, "pilot_success": pilot["summary"]["success"],
            "network_success": network["summary"]["success"],
            "time_grids_identical": set(times) == set(net_rows), "compared_samples": len(times),
            "errors": {"pilot_vs_expm_K": pilot_error, "network_vs_expm_K": network_error},
            "network_max_relative_residual": max(network["audit"]["max_relative_residual"].values()),
            "network_audit": network["audit"], "pilot_audit": pilot["audit"],
            "configuration_sha256": {"pilot": pilot["metadata"]["config_sha256"],
                                     "network": network["metadata"]["config_sha256"]},
            "solver_settings": case["simulation"]}


def run_checks():
    checks = []
    runs = {path: _run_entry(path) for path in (*V1_CASES, *V3_CASES)}

    heating = runs[V1_CASES[0]]
    checks.append(_check(
        "heating_500kg_pi_disabled",
        _base_ok(heating) and max(heating["errors"]["max_abs_temperature_error_K"].values()) < TEMPERATURE_K,
        "simulate_dynamic_tank en los mismos tiempos (tanque, pared, camisa)", "documented_adaptation",
        {"temperature_K": TEMPERATURE_K}, [heating]))

    v1 = [runs[path] for path in V1_CASES[1:]]
    checks.append(_check(
        "variable_mass_and_tracer_events",
        all(_base_ok(r) and max(r["errors"]["max_abs_temperature_error_K"].values()) < TEMPERATURE_K
            and r["errors"]["max_relative_tank_mass_error"] < MASS_RELATIVE
            and r["errors"]["max_relative_liquid_mass_error_excluding_wall"] < MASS_RELATIVE
            and r["errors"]["max_abs_tracer_mass_fraction_error"] < TRACER_FRACTION for r in v1),
        "simulate_dynamic_tank en los mismos tiempos; masa de líquido sin la masa equivalente de pared",
        "documented_adaptation",
        {"temperature_K": TEMPERATURE_K, "mass_relative": MASS_RELATIVE, "tracer_fraction": TRACER_FRACTION}, v1))

    v3 = [runs[path] for path in V3_CASES]
    checks.append(_check(
        "thermal_loop_reservoir_heater_pump",
        all(_base_ok(r) and max(r["errors"]["max_abs_temperature_error_K"].values()) < TEMPERATURE_K
            and "utility_reservoir" in r["errors"]["max_abs_temperature_error_K"]
            and max(r["errors"]["max_relative_heat_power_error"].values()) < HEAT_RELATIVE
            and r["errors"]["max_relative_utility_flow_error"] < HEAT_RELATIVE for r in v3)
        and v3[0]["expected_rejection_of_original"] is not None,
        "simulate_dynamic_tank v3: depósito, calor de calentador y de bomba por muestra", "documented_adaptation",
        {"temperature_K": TEMPERATURE_K, "heat_relative": HEAT_RELATIVE, "utility_flow_relative": HEAT_RELATIVE}, v3))

    v1_constant = _load(V1_CASES[0])
    v1_constant["controller"]["enabled"] = False
    v1_constant["case_id"] = "analytical-constant-mass-v1"
    v1_constant["inputs"].update(feed_flow_kg_s=0.05, outlet_flow_kg_s=0.05, feed_temperature_K=288.15)
    v1_constant["jacket"]["pump_heat_fraction"] = 0.3
    v3_constant = _load(V3_CASES[2])
    v3_constant["case_id"] = "analytical-constant-mass-v3"
    v3_constant["events"] = []
    expm_runs = [_expm_run(v1_constant, "heating_500kg sin PI, alimentación=descarga 0.05 kg/s a 288.15 K, "
                                        "pump_heat_fraction=0.3"),
                 _expm_run(v3_constant, "coupled_disturbances sin eventos")]
    checks.append(_check(
        "constant_mass_matrix_exponential",
        all(_base_ok(r) and max(r["errors"]["pilot_vs_expm_K"].values()) < EXPM_TEMPERATURE_K
            and max(r["errors"]["network_vs_expm_K"].values()) < EXPM_TEMPERATURE_K for r in expm_runs),
        "expm([[A, b], [0, 0]] t) construida aparte desde capacidades, UA y caudales de solve_circuit",
        "analytical_limit", {"temperature_K": EXPM_TEMPERATURE_K, "solver_settings": REFINED}, expm_runs))

    all_runs = [*runs.values(), *expm_runs]
    refined_energy = []
    for path in (*V1_CASES, *V3_CASES):
        case, _, _ = _prepared(path)
        case["simulation"].update(rtol=REFINED["rtol"], atol=REFINED["atol"])
        report = compare_pilot_and_network(case)
        refined_energy.append({"case": path, "solver_settings": case["simulation"],
                               "pilot_success": report["pilot_summary"]["success"],
                               "network_success": report["network_summary"]["success"],
                               "max_relative_total_energy_error": report["max_relative_total_energy_error"],
                               "network_max_relative_residual": report["network_max_relative_residual"]})
    checks.append(_check(
        "conservation_audit_and_total_energy",
        all(r["network_max_relative_residual"] < NETWORK_RESIDUAL_RELATIVE for r in all_runs + refined_energy)
        and all(r["errors"]["initial_total_energy_relative_error"] < ENERGY_RELATIVE for r in runs.values())
        and all(r["pilot_success"] and r["network_success"]
                and r["max_relative_total_energy_error"] < ENERGY_RELATIVE for r in refined_energy),
        "auditoría integrada de la red; energía almacenada total del piloto (incluida pared y depósito)",
        "documented_adaptation",
        {"network_residual_relative": NETWORK_RESIDUAL_RELATIVE, "total_energy_relative": ENERGY_RELATIVE,
         "total_energy_trajectory_solver_settings": {"rtol": REFINED["rtol"], "atol": REFINED["atol"]}},
        refined_energy,
        network_residuals={r["case"]: r["network_max_relative_residual"] for r in all_runs},
        initial_energy_relative_error={r["case"]: r["errors"]["initial_total_energy_relative_error"]
                                       for r in runs.values()},
        case_tolerance_total_energy_relative_error={r["case"]: r["errors"]["max_relative_total_energy_error"]
                                                    for r in runs.values()},
        note=("La identidad de energía en t=0 verifica el mapeo de estados (masa equivalente de pared incluida). "
              "La comparación de trayectorias a 1e-8 se evalúa con rtol=1e-10: con las tolerancias de cada caso "
              "(rtol=1e-7) la diferencia entre dos integradores se informa sin criterio en "
              "case_tolerance_total_energy_relative_error.")))

    round_trip = []
    for path in (*V1_CASES, *V3_CASES):
        case, _, _ = _prepared(path)
        first = compile_pilot_to_network(case)["network"]
        second = compile_pilot_to_network(copy.deepcopy(case))["network"]
        reloaded = json.loads(json.dumps(first, ensure_ascii=False, allow_nan=False))
        validated = validate_network(reloaded)
        round_trip.append({"case": path, "sha256": _sha(first), "stable": _sha(first) == _sha(second),
                           "json_round_trip_equal": reloaded == first, "validate_network_idempotent": validated == first})
    examples = example_networks()
    for name, network in examples.items():
        stored = json.loads((ROOT / "data" / "pilot_network_examples" / name).read_text(encoding="utf-8"))
        round_trip.append({"case": "data/pilot_network_examples/" + name, "sha256": _sha(network),
                           "stable": stored == network, "json_round_trip_equal": True,
                           "validate_network_idempotent": validate_network(stored) == stored})
    checks.append(_check(
        "round_trip_validate_and_stable_sha",
        all(r["stable"] and r["json_round_trip_equal"] and r["validate_network_idempotent"] for r in round_trip),
        "validate_network público; SHA-256 de JSON canónico (sort_keys)", "documented_adaptation",
        {"sha256": "idéntico entre compilaciones"}, round_trip))

    return {"schema_version": "dynamic-pilot-network-verification/v1", "success": all(c["passed"] for c in checks),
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

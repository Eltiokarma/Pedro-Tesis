"""Numerical gate with independent synthetic observations, not plant validation.

Two blocks share the same acceptance thresholds:

* v1: three-body tank/wall/jacket study (``data/calibration_examples``).
* v3: finite thermal service loop (``data/calibration_examples/thermal_loop``),
  an analytical limit case with synthetic truth from an independent
  matrix-exponential reference.  Not experimental validation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform
import tempfile

import numpy as np

from dynamic_calibration import calibrate_study
from dynamic_calibration_cli import _write_json, guard_outputs, _input_paths
from dynamic_study import load_study

PARAMETER_RELATIVE_ERROR_MAX = 0.03
OBJECTIVE_RATIO_MAX = 0.01
RELATIVE_BALANCE_RESIDUAL_MAX = 1e-9
TRAJECTORY_ERROR_MAX_K = 2e-4
STORED_REFERENCE_TOLERANCE_K = 1e-9


def _assess(report, true_parameters, n_parameters, n_experiments):
    """Apply the gate acceptance (identical for v1 and v3) to one calibration report."""
    summary = report["summary"]
    recovery = []
    for item in report["parameters"]:
        truth = true_parameters[item["path"]]
        relative_error = abs(item["value"] - truth) / abs(truth)
        recovery.append({"path": item["path"], "reference": truth,
                         "estimated": item["value"], "unit": item["unit"],
                         "relative_error": relative_error,
                         "passed": relative_error <= PARAMETER_RELATIVE_ERROR_MAX})
    experiments = []
    for item in report["experiments"]:
        audit = item.get("balance_audit", {})
        balances_pass = bool(audit) and all(audit[key] < RELATIVE_BALANCE_RESIDUAL_MAX for key in (
            "max_mass_residual_relative", "max_tracer_residual_relative", "max_energy_residual_relative"))
        experiments.append({"experiment_id": item["experiment_id"], "role": item["role"],
                            "baseline_metrics": item["baseline_metrics"], "fitted_metrics": item["fitted_metrics"],
                            "balance_audit": audit, "balances_pass": balances_pass,
                            "provenance": item["provenance"]})
    improved = (summary["objective_before"] is not None and summary["objective_after"] is not None
                and summary["objective_after"] < summary["objective_before"] * OBJECTIVE_RATIO_MAX)
    passed = (summary["status"] == "ok" and summary["optimization_converged"]
              and summary["usable_parameter_estimate"] and summary["validation_status"] == "criteria_met"
              and report["validation_state"] == "synthetic_calibration_only"
              and improved and len(recovery) == n_parameters and all(item["passed"] for item in recovery)
              and len(experiments) == n_experiments and all(item["balances_pass"] for item in experiments))
    return bool(passed), recovery, experiments


def _thermal_loop_trajectories(reference):
    """Production v3 trajectories at the true parameters vs the expm reference."""
    from dynamic_calibration_thermal_reference import (
        SAMPLE_TIMES, TEMPERATURES, TRIALS, reference_temperatures, trial_case)
    from dynamic_tank import simulate_dynamic_tank

    stored = reference["noiseless_reference_K"]
    results = []
    for experiment_id, role, *_ in TRIALS:
        case = trial_case(experiment_id)
        expected = reference_temperatures(case)
        simulation = simulate_dynamic_tank(case, sample_times_s=list(SAMPLE_TIMES))
        rows = {row["time_s"]: row for row in simulation["series"]}
        produced = np.array([[rows[time][name] for name in TEMPERATURES] for time in SAMPLE_TIMES])
        errors = np.abs(produced - expected).max(axis=0)
        stored_error = float(np.abs(np.asarray(stored[experiment_id]) - expected).max())
        maximum = float(errors.max())
        results.append({
            "experiment_id": experiment_id, "role": role,
            "simulation_status": simulation["summary"]["status"],
            "max_abs_error_K": maximum,
            "max_abs_error_by_temperature_K": dict(zip(TEMPERATURES, (float(v) for v in errors))),
            "stored_reference_max_difference_K": stored_error,
            "passed": (simulation["summary"]["success"] is True and maximum < TRAJECTORY_ERROR_MAX_K
                       and stored_error < STORED_REFERENCE_TOLERANCE_K),
        })
    return results


def _heldout(report):
    entry = next(item for item in report["experiments"] if item["role"] == "validation")
    return {"experiment_id": entry["experiment_id"],
            "validation_criteria": entry.get("validation_criteria"),
            "fitted_metrics": entry["fitted_metrics"],
            "used_in_objective": False,
            "partition": report["provenance"]["validation_partition"]}


def run_thermal_loop_gate(folder=None):
    """v3 block: trajectory vs reference, noiseless and seeded-noise recovery, held-out trial."""
    from dynamic_calibration_thermal_reference import TRUE_PARAMETERS, write_thermal_loop_example

    root = Path(folder) if folder is not None else (
        Path(__file__).resolve().parent / "data" / "calibration_examples" / "thermal_loop")
    reference_bytes = (root / "reference.json").read_bytes()
    reference = json.loads(reference_bytes)
    true_parameters = reference["true_parameters"]
    trajectories = _thermal_loop_trajectories(reference)
    cases = {}
    with tempfile.TemporaryDirectory(prefix="thermal-loop-noiseless-") as scratch:
        noiseless_study = write_thermal_loop_example(scratch, noise=False)
        cases["noiseless"] = calibrate_study(noiseless_study)
    cases["seeded_noise"] = calibrate_study(root / "study.json")
    blocks = {}
    for name, report in cases.items():
        passed, recovery, experiments = _assess(report, true_parameters, 2, 3)
        blocks[name] = {"success": passed, "summary": report["summary"],
                        "parameter_recovery": recovery, "diagnostics": report["diagnostics"],
                        "heldout": _heldout(report), "experiments": experiments,
                        "warnings": report["warnings"], "scope_notes": report.get("scope_notes", [])}
    success = (all(item["passed"] for item in trajectories) and all(item["success"] for item in blocks.values())
               and true_parameters == TRUE_PARAMETERS)
    return {"success": bool(success),
            "classification": "analytical_limit_case_with_synthetic_truth_not_experimental_validation",
            "acceptance": {"trajectory_max_abs_error_K": TRAJECTORY_ERROR_MAX_K,
                           "parameter_relative_error_max": PARAMETER_RELATIVE_ERROR_MAX,
                           "objective_ratio_max": OBJECTIVE_RATIO_MAX,
                           "relative_balance_residual_max": RELATIVE_BALANCE_RESIDUAL_MAX,
                           "heldout_error_criteria": "declared_in_study_not_industrial_tolerances"},
            "trajectory_vs_reference": trajectories, **blocks,
            "reference_method": reference["method"],
            "reference_sha256": hashlib.sha256(reference_bytes).hexdigest()}


def run_gate():
    folder = Path(__file__).resolve().parent / "data" / "calibration_examples"
    report = calibrate_study(folder / "study.json")
    reference_bytes = (folder / "reference.json").read_bytes()
    reference = json.loads(reference_bytes)
    summary = report["summary"]
    passed, recovery, experiments = _assess(report, reference["true_parameters"], 2, 3)
    thermal_loop = run_thermal_loop_gate()
    return {"success": bool(passed and thermal_loop["success"]),
            "v1_success": passed,
            "scope": "synthetic_numerical_verification_no_plant_validation",
            "python": platform.python_version(), "summary": summary,
            "acceptance": {"parameter_relative_error_max": PARAMETER_RELATIVE_ERROR_MAX,
                           "objective_ratio_max": OBJECTIVE_RATIO_MAX,
                           "relative_balance_residual_max": RELATIVE_BALANCE_RESIDUAL_MAX,
                           "heldout_error_criteria": "declared_in_study_not_industrial_tolerances"},
            "parameter_recovery": recovery, "diagnostics": report["diagnostics"],
            "experiments": experiments, "warnings": report["warnings"],
            "provenance": report["provenance"],
            "reference_sha256": hashlib.sha256(reference_bytes).hexdigest(),
            "thermal_loop_v3": thermal_loop}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", help="Save numerical gate evidence as JSON.")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    folder = Path(__file__).resolve().parent / "data" / "calibration_examples"
    if args.out:
        study = load_study(folder / "study.json")
        loop_folder = folder / "thermal_loop"
        loop_study = load_study(loop_folder / "study.json")
        guard_outputs([args.out], _input_paths(folder / "study.json", study) + [folder / "reference.json"]
                      + _input_paths(loop_folder / "study.json", loop_study) + [loop_folder / "reference.json"],
                      overwrite=args.overwrite)
    result = run_gate()
    if args.out:
        _write_json(args.out, result, overwrite=args.overwrite)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

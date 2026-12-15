"""Calibration of the v3 finite thermal loop against an independent expm truth.

Analytical limit case with synthetic truth (PI off, ideal actuator and sensors,
constant inventory, step inputs).  These fixtures verify software; they are not
experimental validation and contain no plant measurements.
"""
from __future__ import annotations

import copy
import csv
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from dynamic_calibration import calibrate_study
from dynamic_calibration_cli import main as calibration_cli
from dynamic_calibration_thermal_reference import (
    INITIAL_ESTIMATES, SAMPLE_TIMES, TEMPERATURES, TRIALS, TRUE_PARAMETERS,
    predicted_relative_sd, reference_temperatures, trial_case, write_thermal_loop_example,
)
from gate_dynamic_calibration import _objective_at_truth, run_thermal_loop_gate
from dynamic_study import load_study
from dynamic_tank import default_instrumented_case, simulate_dynamic_tank

EXAMPLE = Path(__file__).resolve().parents[1] / "data" / "calibration_examples" / "thermal_loop"
# Same acceptance as gate_dynamic_calibration.py applies to the v1 study.
PARAMETER_RELATIVE_ERROR_MAX = 0.03
OBJECTIVE_RATIO_MAX = 0.01


def _copy_example(tmp_path):
    target = tmp_path / "study"
    shutil.copytree(EXAMPLE, target)
    return target


def _edit_json(path, change):
    value = json.loads(path.read_text(encoding="utf-8"))
    change(value)
    path.write_text(json.dumps(value), encoding="utf-8")


def _assert_recovered(report):
    summary = report["summary"]
    assert summary["status"] == "ok", (summary, report["warnings"])
    assert summary["optimization_converged"] and summary["usable_parameter_estimate"]
    assert summary["validation_status"] == "criteria_met"
    assert report["validation_state"] == "synthetic_calibration_only"
    assert summary["objective_after"] < summary["objective_before"] * OBJECTIVE_RATIO_MAX
    assert report["diagnostics"]["rank"] == 2
    for item in report["parameters"]:
        truth = TRUE_PARAMETERS[item["path"]]
        assert abs(item["value"] - truth) / truth <= PARAMETER_RELATIVE_ERROR_MAX
    for entry in report["experiments"]:
        audit = entry["balance_audit"]
        assert max(audit[key] for key in ("max_mass_residual_relative", "max_tracer_residual_relative",
                                           "max_energy_residual_relative")) < 1e-9


def test_production_v3_trajectory_matches_independent_reference():
    for experiment_id, *_ in TRIALS:
        case = trial_case(experiment_id)
        expected = reference_temperatures(case)
        result = simulate_dynamic_tank(case, sample_times_s=list(SAMPLE_TIMES))
        assert result["summary"]["success"] is True
        rows = {row["time_s"]: row for row in result["series"]}
        produced = np.array([[rows[time][name] for name in TEMPERATURES] for time in SAMPLE_TIMES])
        assert np.abs(produced - expected).max() < 2e-4


def test_stored_reference_equals_recomputed_truth():
    reference = json.loads((EXAMPLE / "reference.json").read_text(encoding="utf-8"))
    assert reference["true_parameters"] == TRUE_PARAMETERS
    assert reference["data_kind"] == "synthetic"
    for experiment_id, *_ in TRIALS:
        stored = np.asarray(reference["noiseless_reference_K"][experiment_id])
        assert np.abs(stored - reference_temperatures(trial_case(experiment_id))).max() < 1e-9


@pytest.fixture(scope="module")
def loop_gate():
    return run_thermal_loop_gate()


def test_initial_estimates_follow_the_v1_fraction_rule():
    study = json.loads((EXAMPLE / "study.json").read_text(encoding="utf-8"))
    declared = {item["path"]: item["initial"] for item in study["parameters"]}
    for path, truth in TRUE_PARAMETERS.items():
        assert INITIAL_ESTIMATES[path] == pytest.approx(0.55 * truth)
        assert declared[path] == pytest.approx(INITIAL_ESTIMATES[path])


def test_design_rule_predicted_sd():
    adopted = predicted_relative_sd(TRUE_PARAMETERS)
    assert all(value <= 0.01 for value in adopted.values())
    original = predicted_relative_sd({**TRUE_PARAMETERS, "utility_loop.ua_ambient_W_K": 15.0})
    assert 0.01 < original["utility_loop.ua_ambient_W_K"] < 0.03


def test_gate_informative_cases_do_not_decide_success(loop_gate):
    cases = loop_gate["informative_cases"]
    assert set(cases) == {"truth_ua_15_identifiability_limit", "start_efficiency_0p7"}
    assert all(case["counts_toward_success"] is False for case in cases.values())
    assert cases["truth_ua_15_identifiability_limit"]["design_rule"]["passed"] is False
    start = cases["start_efficiency_0p7"]
    assert start["objective_ratio"] > 0.01 and start["ratio_criterion_met"] is False
    assert all(item["relative_error"] <= PARAMETER_RELATIVE_ERROR_MAX for item in start["parameter_recovery"])
    assert loop_gate["design_history"]
    assert loop_gate["design_rule"]["passed"] and loop_gate["objective_vs_truth"]["passed"]
    decisive = (all(item["passed"] for item in loop_gate["trajectory_vs_reference"])
                and loop_gate["noiseless"]["success"] and loop_gate["seeded_noise"]["success"]
                and loop_gate["design_rule"]["passed"] and loop_gate["objective_vs_truth"]["passed"])
    assert loop_gate["success"] is decisive


def test_noiseless_recovery(tmp_path):
    report = calibrate_study(write_thermal_loop_example(tmp_path, noise=False))
    _assert_recovered(report)
    for item in report["parameters"]:
        assert abs(item["value"] - TRUE_PARAMETERS[item["path"]]) / TRUE_PARAMETERS[item["path"]] < 1e-6
    assert any("Circuito térmico v3" in note for note in report["scope_notes"])


def test_seeded_noise_recovery_and_untouched_holdout(tmp_path):
    report = calibrate_study(EXAMPLE / "study.json")
    _assert_recovered(report)
    reference = json.loads((EXAMPLE / "reference.json").read_text(encoding="utf-8"))
    assert report["summary"]["objective_after"] <= _objective_at_truth(EXAMPLE, reference)
    holdout = next(entry for entry in report["experiments"] if entry["role"] == "validation")
    assert holdout["experiment_id"] == "validation_cooling"
    assert all(check["criteria_met"] for check in holdout["validation_criteria"].values())
    # Perturbing the reserved CSV must not move the estimate: it never enters the objective.
    folder = _copy_example(tmp_path)
    csv_path = folder / "validation_cooling.csv"
    rows = list(csv.reader(csv_path.open(encoding="utf-8")))
    for row in rows[1:]:
        for index in range(1, 5):
            row[index] = f"{float(row[index]) + 2.0:.9f}"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    shifted = calibrate_study(folder / "study.json")
    assert [p["value"] for p in shifted["parameters"]] == [p["value"] for p in report["parameters"]]
    assert shifted["summary"]["objective_after"] == report["summary"]["objective_after"]
    assert shifted["summary"]["validation_status"] == "criteria_exceeded"
    assert shifted["summary"]["usable_parameter_estimate"] is False


def test_v3_with_active_pi_is_rejected(tmp_path):
    folder = _copy_example(tmp_path)
    _edit_json(folder / "cal_pump_steps.json", lambda case: case["controller"].update(enabled=True))
    with pytest.raises(ValueError, match="disable the PI"):
        load_study(folder / "study.json")


def test_study_mixing_v2_and_v3_is_rejected(tmp_path):
    folder = _copy_example(tmp_path)
    v2 = default_instrumented_case()
    v2["controller"]["enabled"] = False
    (folder / "cal_pump_steps.json").write_text(json.dumps(v2), encoding="utf-8")
    _edit_json(folder / "study.json", lambda study: study.update(
        parameters=[{"path": "wall.ua_jacket_W_K", "initial": 900, "lower": 100, "upper": 2500}],
        observables={"tank_temperature_K": study["observables"]["tank_temperature_K"]}))
    with pytest.raises(ValueError, match="cannot mix case schemas"):
        load_study(folder / "study.json")


def test_reservoir_observable_and_loop_parameters_require_v3(tmp_path):
    folder = _copy_example(tmp_path)
    v2 = default_instrumented_case()
    v2["controller"]["enabled"] = False
    for experiment_id, *_ in TRIALS:
        (folder / f"{experiment_id}.json").write_text(json.dumps(v2), encoding="utf-8")
    _edit_json(folder / "study.json", lambda study: study.update(
        parameters=[{"path": "wall.ua_jacket_W_K", "initial": 900, "lower": 100, "upper": 2500}]))
    with pytest.raises(ValueError, match="require a dynamic-tank/v3"):
        load_study(folder / "study.json")
    _edit_json(folder / "study.json", lambda study: study.update(
        parameters=[{"path": "utility_loop.ua_ambient_W_K", "initial": 9, "lower": 1, "upper": 60}],
        observables={"tank_temperature_K": study["observables"]["tank_temperature_K"]}))
    with pytest.raises(ValueError, match="utility_loop parameters require dynamic-tank/v3"):
        load_study(folder / "study.json")


def test_heater_efficiency_bounds_stay_in_unit_interval(tmp_path):
    folder = _copy_example(tmp_path)
    _edit_json(folder / "study.json",
               lambda study: study["parameters"][1].update(upper=1.2))
    with pytest.raises(ValueError, match=r"heater efficiency bounds must lie in \(0, 1\]"):
        load_study(folder / "study.json")


def test_heater_always_off_with_tank_only_gives_rank_diagnostic(tmp_path):
    folder = tmp_path / "unidentifiable"
    write_thermal_loop_example(folder, noise=False)
    for experiment_id, *_ in TRIALS:
        def heater_off(case):
            case["inputs"]["heater_power_request_W"] = 0.0
            for event in case["events"]:
                event["changes"].pop("heater_power_request_W", None)
            case["events"] = [event for event in case["events"] if event["changes"]]
        _edit_json(folder / f"{experiment_id}.json", heater_off)
        truth = copy.deepcopy(json.loads((folder / f"{experiment_id}.json").read_text(encoding="utf-8")))
        for path, value in TRUE_PARAMETERS.items():
            section, key = path.split(".")
            truth[section][key] = value
        values = reference_temperatures(truth)[:, 0]
        with (folder / f"{experiment_id}.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["time_s", "tank_temperature_K"])
            writer.writerows([time, f"{value:.9f}"] for time, value in zip(SAMPLE_TIMES, values))
    # With a null Jacobian column the trust region can wander; give this study
    # enough evaluations to reach the rank diagnostic instead of the budget stop.
    _edit_json(folder / "study.json", lambda study: study.update(
        observables={"tank_temperature_K": study["observables"]["tank_temperature_K"]},
        options={"max_evaluations": 400}))
    report = calibrate_study(folder / "study.json")
    assert report["summary"]["status"] != "ok"
    assert report["diagnostics"]["rank"] == 1 < report["diagnostics"]["n_parameters"]
    assert report["summary"]["status"] != "ok"
    assert report["summary"]["usable_parameter_estimate"] is False
    assert any("rango completo" in warning for warning in report["warnings"])


def test_cancellation_returns_partial_report():
    calls = []

    def cancel():
        calls.append(None)
        return len(calls) > 3

    report = calibrate_study(EXAMPLE / "study.json", cancel=cancel)
    assert report["summary"]["status"] == "cancelled"
    assert report["failure"]["reason"] == "user_cancelled"
    assert report["summary"]["usable_parameter_estimate"] is False
    assert all(entry["fitted_case"] is None for entry in report["experiments"])
    json.dumps(report, allow_nan=False)


def test_exhausted_budget_returns_partial_report(tmp_path):
    folder = _copy_example(tmp_path)
    _edit_json(folder / "study.json", lambda study: study["options"].update(max_evaluations=2))
    report = calibrate_study(folder / "study.json")
    assert report["summary"]["status"] == "failed"
    assert report["failure"]["reason"] == "evaluation_budget_exceeded"
    assert report["summary"]["evaluations"] == 2
    assert report["summary"]["validation_status"] == "not_assessed"
    assert all(entry["fitted_case"] is None for entry in report["experiments"])
    assert report["experiments"][0]["baseline_metrics"] is not None


def test_cli_accepts_v3_study(capsys):
    assert calibration_cli([str(EXAMPLE / "study.json"), "--check"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["provenance"]["case_schema_version"] == "dynamic-tank/v3"
    assert output["provenance"]["observation_channels"]["utility_reservoir_temperature_K"] == \
        "physical_service_reservoir_temperature"

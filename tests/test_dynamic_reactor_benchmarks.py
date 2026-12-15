import copy
import json
import math

import numpy as np
import pytest

import gate_dynamic_reactor as gate
from dynamic_reactor_examples import example_cases, limit_cycle_metrics

CHECKS = ["seborg_published_nominal", "seborg_multiplicity_and_stability", "linear_response_vs_expm",
          "isothermal_first_order_limit", "adiabatic_batch_invariant", "bdf_radau_and_refinement",
          "coolant_steps_root_and_limit_cycle"]
REVISED = {"linear_response_vs_expm": "specification_estimate_error",
           "bdf_radau_and_refinement": "product_configuration_fixed_criterion_unchanged",
           "coolant_steps_root_and_limit_cycle": "specification_false_physical_premise"}


@pytest.fixture(scope="module")
def report(): return gate.run_checks()


def _check(report, name):
    return next(c for c in report["checks"] if c["name"] == name)


def test_report_labels(report):
    assert report["schema_version"] == "dynamic-reactor-verification/v2"
    assert report["data_kind"] == "synthetic_theoretical_verification"
    assert report["comparison_with_external_simulator_executed"] is False
    assert [c["name"] for c in report["checks"]] == CHECKS
    assert report["success"] is True
    assert report["original_specification"] == {"criteria_met_as_written": 4, "criteria_total": 7,
                                                "revised_checks": list(REVISED)}
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize("name", CHECKS)
def test_acceptance(report, name):
    check = _check(report, name)
    assert check["passed"], check


@pytest.mark.parametrize("name", sorted(REVISED))
def test_revisions_keep_the_original_failure_on_record(report, name):
    revision = _check(report, name)["criterion_revision"]
    assert revision["original"]["met"] is False
    assert revision["tolerance_relaxed"] is False
    assert revision["reason_class"] == REVISED[name]
    assert revision["date"] == "2026-12-15"
    assert revision["original"]["statement"] and revision["revised"]["statement"] and revision["reason"]


def test_original_measurements_exceed_original_limits(report):
    linear = _check(report, "linear_response_vs_expm")["criterion_revision"]["original"]
    assert linear["measured"] > linear["tolerance"]
    solver = _check(report, "bdf_radau_and_refinement")["criterion_revision"]["original"]
    assert solver["measured"]["T_K"] > solver["tolerance"]["T_K"]
    assert solver["measured"]["C_relative"] > solver["tolerance"]["C_relative"]
    steps = _check(report, "coolant_steps_root_and_limit_cycle")
    assert steps["previous_name"] == "coolant_steps_vs_algebraic_roots"
    assert not any(r["stable"] for r in steps["steps"][1]["algebraic_steady_states"])
    assert steps["published_curve_reproduced"] is False


def test_linear_response_ratios(report):
    check = _check(report, "linear_response_vs_expm")
    assert check["central_error"][0] < 1e-3
    assert 3.5 <= check["central_ratio"] <= 4.5
    assert 1.8 <= check["one_sided_ratio"] <= 2.2
    assert check["one_sided_error"][0] > 1e-3


def test_linear_response_negative_control():
    seborg = example_cases()["seborg_cstr.json"]
    wrong = copy.deepcopy(seborg)
    wrong["kinetics"]["activation_temperature_K"] *= 1.01
    study = gate.linear_response_study(seborg, reference_case=wrong)
    assert study["central_error"][0] > 1e-3


def test_solver_sweep_is_monotone_and_characterises_default_tolerance(report):
    check = _check(report, "bdf_radau_and_refinement")
    sweep = check["self_convergence"]["sweep"]
    assert check["self_convergence"]["independent"] is False
    assert [s["rtol"] for s in sweep] == [1e-8, 1e-9, 1e-10]
    for key in ("error_T_K", "error_C_relative"):
        assert sweep[0][key] > sweep[1][key] > sweep[2][key]
        assert sweep[0][key] / sweep[2][key] >= 5
    assert sweep[0]["error_T_K"] > 2e-4
    assert check["non_blocking_diagnostic_rtol_1e-8"]["max_difference_T_K"] > 2e-4
    assert check["self_convergence"]["decade_margin_le_2e-5_K"] == {"1e-08": False, "1e-09": False, "1e-10": True}
    assert all(c["max_difference_T_K"] < 2e-4 and c["max_difference_C_relative"] < 1e-6 for c in check["comparisons"])
    assert all(r["passed"] for r in check["refinement"])


def test_limit_cycle_against_reference_orbit(report):
    low, high = _check(report, "coolant_steps_root_and_limit_cycle")["steps"]
    assert low["passed"] and low["error_T_K"] < 2e-4
    assert high["unique_unstable_focus"]
    root = high["algebraic_steady_states"][0]
    assert high["steady_temperature_bounds_K"][0] <= root["temperature_K"] <= high["steady_temperature_bounds_K"][1]
    orbit = high["reference_orbit"]
    assert orbit["status"] == 0 and orbit["tol"] == 1e-8
    assert high["period_change_tol_1e-6_vs_1e-8"] < 1e-8
    assert 0 < orbit["floquet_multiplier"] < 1
    for method in ("BDF", "Radau"):
        production = high["production_vs_orbit"][method]
        assert production["metrics"]["cycles"] >= 10
        errors = production["errors_vs_orbit"]
        assert errors["period_relative"] < 1e-6 and errors["max_K"] < 2e-4 and errors["min_K"] < 2e-4
    assert high["cycle_min_minus_290_final_K"] > 1


def test_limit_cycle_metrics_with_inexact_float_steps():
    times = np.arange(0., 100., .1)
    steps = np.diff(times)
    assert np.any(steps[1:] != steps[:-1])  # el muestreo real no tiene pasos idénticos en binario
    metrics = limit_cycle_metrics(times, 300. + 3. * np.sin(2 * math.pi * times / 7.3), start_time=10.)
    assert metrics is not None and metrics["cycles"] >= 10
    assert abs(metrics["period_s"] - 7.3) / 7.3 < 1e-4
    assert abs(metrics["max_K"] - 303.) < 1e-3 and abs(metrics["min_K"] - 297.) < 1e-3


def test_gate_main_exit_codes(tmp_path, monkeypatch, report):
    monkeypatch.setattr(gate, "run_checks", lambda: report)
    path = tmp_path / "gate.json"
    assert gate.main(["--out", str(path)]) == 0
    assert json.loads(path.read_text(encoding="utf-8"))["success"] is True
    assert gate.main(["--out", str(path)]) == 2
    failing = copy.deepcopy(report)
    failing["success"] = False
    monkeypatch.setattr(gate, "run_checks", lambda: failing)
    assert gate.main(["--out", str(path), "--overwrite"]) == 1

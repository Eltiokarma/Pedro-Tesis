import json
from pathlib import Path

import pytest

from dynamic_heat_exchanger_two_stream import CASE_SPECS
from gate_dynamic_heat_exchanger_two_stream import run_checks

NAMES = ([f"reference_consistency_{n}" for n in CASE_SPECS] + [f"spatial_convergence_{n}" for n in CASE_SPECS]
         + [f"time_integration_{n}" for n in CASE_SPECS] + ["conservation"]
         + [f"exchanged_energy_{n}" for n in CASE_SPECS] + ["romie_limit_formulation"])


@pytest.fixture(scope="module")
def report():
    # Única ejecución del gate con N = 128 (fixture de módulo compartida, ≈ 10 s).
    return run_checks()


def _check(report, name):
    return next(item for item in report["checks"] if item["name"] == name)


def test_check_names_are_stable(report):
    assert [c["name"] for c in report["checks"]] == NAMES


@pytest.mark.parametrize("name", NAMES)
def test_two_stream_acceptance(report, name):
    check = _check(report, name)
    assert check["passed"], check


def test_observed_orders_and_richardson(report):
    for case in CASE_SPECS:
        check = _check(report, f"spatial_convergence_{case}")
        for key, orders in check["observed_orders_L1"].items():
            assert .9 <= orders[-1] <= 1.1, (case, key)
            rich = check["richardson_2theta_fine_minus_theta_coarse"][key]
            # La extrapolación elimina el término de primer orden: lo que queda cae ~ con orden 2.
            assert rich["by_pair_max"]["64/128"] < check["outlet_max"][key][-1] / 50
            assert rich["observed_orders"][-1] > 1.5


def test_report_labels_and_serialisation(report):
    assert report["success"]
    assert report["data_kind"] == "synthetic_theoretical_verification"
    assert report["classification"] == "analytical_limit"
    assert not report["comparison_with_external_simulator_executed"]
    assert not report["complete_published_exchanger_case_reproduced"]
    assert not report["published_tabulated_values_checked"]
    json.dumps(report, allow_nan=False)


def test_committed_evidence_matches_current_verdicts(report):
    path = Path(__file__).resolve().parents[1] / "outputs" / "dynamic_heat_exchanger_two_stream_gate.json"
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["success"] and stored["schema_version"] == report["schema_version"]
    assert [(c["name"], c["passed"]) for c in stored["checks"]] == [(c["name"], c["passed"]) for c in report["checks"]]

import json
from pathlib import Path

import pytest

from gate_dynamic_heat_exchanger_single_blow import run_checks

NAMES = ["spatial_convergence_ntu2", "spatial_convergence_ntu8", "richardson_outlet_ntu8",
         "time_integration_ntu2", "time_integration_ntu8", "semidiscrete_exact_ntu2", "semidiscrete_exact_ntu8",
         "conservation_and_inert_cold_side", "stored_heat_ntu2", "stored_heat_ntu8"]


@pytest.fixture(scope="module")
def report():
    # Única ejecución con N = 128 (fixture de módulo compartida).
    return run_checks()


def _check(report, name):
    return next(item for item in report["checks"] if item["name"] == name)


@pytest.mark.parametrize("name", NAMES)
def test_single_blow_acceptance(report, name):
    check = _check(report, name)
    assert check["passed"], check


def test_observed_orders(report):
    ntu8 = _check(report, "spatial_convergence_ntu8")["observed_orders"]
    assert .8 <= ntu8["fluid"][-1] <= 1.2
    ntu2 = _check(report, "spatial_convergence_ntu2")["observed_orders"]
    # Con frente discontinuo el orden L1 cae por debajo de 1; sin la ventana del frente vuelve a ~1.
    assert ntu2["fluid"][-1] < ntu2["fluid_without_front_window"][-1]
    assert .8 <= ntu2["fluid_without_front_window"][-1] <= 1.2


def test_richardson_improves_finest_mesh(report):
    values = _check(report, "richardson_outlet_ntu8")["dimensionless_errors"]
    assert values["fluid_richardson_max"] < 5e-3 and values["fluid_N128_max"] < 3e-2
    assert values["fluid_richardson_max"] < values["fluid_N128_max"] / 5


def test_report_labels_and_serialisation(report):
    assert report["success"]
    assert report["data_kind"] == "synthetic_theoretical_verification"
    assert not report["comparison_with_external_simulator_executed"]
    assert not report["complete_published_exchanger_case_reproduced"]
    assert not report["published_tabulated_values_checked"]
    json.dumps(report, allow_nan=False)


def test_committed_evidence_matches_current_verdicts(report):
    path = Path(__file__).resolve().parents[1] / "outputs" / "dynamic_heat_exchanger_single_blow_gate.json"
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["success"] and stored["schema_version"] == report["schema_version"]
    assert [(c["name"], c["passed"]) for c in stored["checks"]] == [(c["name"], c["passed"]) for c in report["checks"]]

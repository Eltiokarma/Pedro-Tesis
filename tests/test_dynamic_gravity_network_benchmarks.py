import pytest

from gate_dynamic_gravity_network import run_checks

NAMES = ["torricelli_exact", "quadruple_tank_minimum_phase_steady_state", "quadruple_tank_linearised_step",
         "linear_cascade_expm", "steady_level_tracer_and_energy", "bdf_radau_and_refinement"]


@pytest.fixture(scope="module")
def report(): return run_checks()


@pytest.mark.parametrize("name", NAMES)
def test_gravity_acceptance(report, name):
    check = next(c for c in report["checks"] if c["name"] == name)
    assert check["passed"], check


def test_report_is_labelled_synthetic(report):
    assert report["data_kind"] == "synthetic_theoretical_verification"
    assert report["comparison_with_external_simulator_executed"] is False
    assert [c["name"] for c in report["checks"]] == NAMES


def test_h3_discrepancy_is_reported_not_gated(report):
    check = next(c for c in report["checks"] if c["name"] == "quadruple_tank_minimum_phase_steady_state")
    discrepancy = check["known_discrepancy"]
    assert discrepancy["gated"] is False
    assert discrepancy["closed_form_cm"] == pytest.approx(1.634, abs=2e-3)
    assert discrepancy["relative_difference"] > 0.05


def test_pump1_step_responders_are_structural():
    """El tanque 3 solo recibe la bomba 2: no responde a un escalón de la bomba 1."""
    from dynamic_gravity_network_examples import quadruple_tank_case, quadruple_tank_step_responders
    assert quadruple_tank_step_responders(quadruple_tank_case()) == [0, 1, 3]

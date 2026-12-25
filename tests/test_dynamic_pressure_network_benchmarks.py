import pytest

from gate_dynamic_pressure_network import run_checks

NAMES = ["pressurized_tank_drain_exact", "closed_gas_drain_quadrature", "two_tanks_pipe_exact",
         "looped_network_hardy_cross", "pump_curve_intersection_and_fill", "linear_network_kron_expm",
         "closed_gas_pump_linearised_step", "events_consistent_initialization",
         "incompatible_specifications_diagnosed", "bdf_radau_and_refinement"]


@pytest.fixture(scope="module")
def report():
    return run_checks()


@pytest.mark.parametrize("name", NAMES)
def test_pressure_network_acceptance(report, name):
    check = next(c for c in report["checks"] if c["name"] == name)
    assert check["passed"], check


def test_report_is_labelled_synthetic(report):
    assert report["data_kind"] == "synthetic_theoretical_verification"
    assert report["comparison_with_external_simulator_executed"] is False
    assert report["experimental_validation"] is False
    assert [c["name"] for c in report["checks"]] == NAMES


def test_loop_network_is_not_presented_as_published(report):
    check = next(c for c in report["checks"] if c["name"] == "looped_network_hardy_cross")
    assert check["classification"] == "analytical_limit"
    assert "no se transcribió" in check["note"]

import pytest

from gate_dynamic_pilot_network import run_checks


@pytest.fixture(scope="module")
def report(): return run_checks()


def test_report_labels(report):
    assert report["data_kind"] == "synthetic_theoretical_verification"
    assert report["comparison_with_external_simulator_executed"] is False
    assert {c["classification"] for c in report["checks"]} <= {
        "published_reproduction", "documented_adaptation", "analytical_limit"}


@pytest.mark.parametrize("name", ["heating_500kg_pi_disabled", "variable_mass_and_tracer_events",
                                  "thermal_loop_reservoir_heater_pump", "constant_mass_matrix_exponential",
                                  "conservation_audit_and_total_energy", "round_trip_validate_and_stable_sha"])
def test_pilot_network_acceptance(report, name):
    check = next(c for c in report["checks"] if c["name"] == name)
    assert check["passed"], check

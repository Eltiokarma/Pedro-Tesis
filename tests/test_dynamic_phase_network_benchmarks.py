"""Gate de la red bifásica: cada referencia independiente pasa."""
import pytest

import dynamic_phase_network_examples as ex
import gate_dynamic_phase_network as gate


@pytest.mark.parametrize("check", [gate.check_vent_pipe, gate.check_vent_valve, gate.check_isolated_match,
                                   gate.check_pumped_steady_state, gate.check_flash_tank, gate.check_pump_fill,
                                   gate.check_incompatible_specifications])
def test_gate_check_passes(check):
    result = check()
    assert result["passed"], result["name"]


def test_refinement_and_methods():
    assert gate.check_methods_and_refinement()["passed"]


def test_no_case_is_presented_as_published_reproduction():
    cases = ex.example_cases()
    assert all(c["provenance"]["classification"] != "published_reproduction" for c in cases.values())
    assert cases["astrom_bell_drum.json"]["provenance"]["classification"] == "documented_adaptation"
    assert "cotejo pendiente" in cases["astrom_bell_drum.json"]["provenance"]["notes"]


def test_vent_flashes_most_of_the_vented_mass():
    result = gate.check_vent_pipe()
    trajectory = result["trajectory"]
    assert 0.5 < trajectory["flashed_liquid_kg_reference"] / trajectory["vented_mass_kg"] < 1.0

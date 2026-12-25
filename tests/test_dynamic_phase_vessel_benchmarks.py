"""Gate del recipiente con cambio de fase: cada referencia independiente pasa."""
import pytest

import dynamic_phase_vessel_examples as ex
import gate_dynamic_phase_vessel as gate


@pytest.mark.parametrize("check", [gate.check_property_identities, gate.check_heated_dryout, gate.check_heated_fill,
                                   gate.check_cooled_condensation, gate.check_drained_liquid,
                                   gate.check_vented_drum, gate.check_astrom_bell,
                                   gate.check_invalid_specifications])
def test_gate_check_passes(check):
    result = check()
    assert result["passed"], result["name"]


def test_refinement_and_methods():
    assert gate.check_methods_and_refinement()["passed"]


def test_astrom_bell_is_not_presented_as_published_reproduction():
    case = ex.astrom_bell_drum_case()
    assert case["provenance"]["classification"] == "documented_adaptation"
    assert "cotejo pendiente" in case["provenance"]["notes"]
    assert all(c["provenance"]["classification"] != "published_reproduction" for c in ex.example_cases().values())


def test_flash_fraction_is_physical():
    result = gate.check_vented_drum()
    fraction = result["flash"]["flashed_fraction_of_vented"]
    assert 0.5 < fraction < 1.0

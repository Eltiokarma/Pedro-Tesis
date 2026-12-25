"""Recipiente con cambio de fase: validación, estado IF97, eventos de fase, límites y conservación."""
import copy
import json
from pathlib import Path

import pytest

import dynamic_phase_vessel as pv
import dynamic_phase_vessel_examples as ex
import steam_tables as st

EXAMPLES = Path(__file__).resolve().parents[1] / "data" / "phase_vessel_examples"


@pytest.mark.parametrize("filename", sorted(ex.example_cases()))
def test_examples_on_disk_match_generator(filename):
    on_disk = json.loads((EXAMPLES / filename).read_text(encoding="utf-8"))
    assert on_disk == ex.example_cases()[filename]
    assert pv.validate_phase_vessel(on_disk) == pv.validate_phase_vessel(ex.example_cases()[filename])


@pytest.mark.parametrize("mutate", [
    lambda c: c["vessel"].update(swell=True),
    lambda c: c["vessel"].update(volume_m3=0.0),
    lambda c: c["inputs"].update(steam_mass_flow_kg_s=-1.0),
    lambda c: c["inputs"].update(feed_pressure_Pa=1e6),
    lambda c: c["inputs"].update(feed_temperature_K=700.0),
    lambda c: c["initial"].update(pressure_Pa=17e6),
    lambda c: c["initial"].update(liquid_volume_m3=88.0),
    lambda c: c.update(initial={"regime": "liquid", "pressure_Pa": 1e5, "temperature_K": 450.0}),
    lambda c: c.update(initial={"regime": "vapor", "pressure_Pa": 5e6, "temperature_K": 450.0}),
    lambda c: c.update(initial={"regime": "supercritical", "pressure_Pa": 5e6, "temperature_K": 450.0}),
    lambda c: c["provenance"].update(classification="experimental_validation"),
    lambda c: c.update(schema_version="dynamic-phase-vessel/v0"),
    lambda c: c["simulation"].update(method="RK45"),
    lambda c: c["simulation"].update(min_pressure_Pa=9e6),
    lambda c: c.update(events=[{"time_s": 5.0, "changes": {"swell": 1.0}}]),
    lambda c: c.update(events=[{"time_s": 5.0, "changes": {"feed_pressure_Pa": 1e6}}]),
    lambda c: c.update(events=[{"time_s": 5.0, "changes": {}}]),
])
def test_unknown_or_out_of_domain_fields_are_rejected(mutate):
    case = ex.astrom_bell_drum_case()
    mutate(case)
    with pytest.raises(ValueError):
        pv.validate_phase_vessel(case)


def test_validation_does_not_mutate_input():
    case = ex.astrom_bell_drum_case()
    before = copy.deepcopy(case)
    pv.simulate_phase_vessel(ex.with_settings(case, duration_s=20.0))
    assert case == before


@pytest.mark.parametrize("regime, pressure, temperature", [("liquid", 5e6, 450.0), ("vapor", 1e6, 600.0),
                                                            ("liquid", 20e6, 600.0), ("vapor", 0.05e6, 900.0)])
def test_single_phase_state_inverts_if97(regime, pressure, temperature):
    vessel = {"volume_m3": 2.0, "metal_mass_kg": 10.0, "metal_cp_J_kg_K": 500.0, "level_area_m2": 1.0}
    mass, energy, _ = pv.initial_inventory(vessel, {"regime": regime, "pressure_Pa": pressure,
                                                    "temperature_K": temperature})
    state = pv.vessel_state(vessel, mass, energy, regime)
    assert state["p_Pa"] == pytest.approx(pressure, rel=1e-9)
    assert state["T_K"] == pytest.approx(temperature, abs=1e-9)
    assert state["regime"] == regime and state["x"] is None


def test_two_phase_state_matches_public_api():
    vessel = {"volume_m3": 1.0, "metal_mass_kg": 0.0, "metal_cp_J_kg_K": 0.0, "level_area_m2": 1.0}
    mass, energy, _ = pv.initial_inventory(vessel, {"regime": "two_phase", "pressure_Pa": 3e6,
                                                    "liquid_volume_m3": 0.4})
    state = pv.vessel_state(vessel, mass, energy, "two_phase")
    mix = st.properties_px(3.0, state["x"])
    assert state["p_Pa"] == pytest.approx(3e6, rel=1e-11)
    assert state["liquid_volume_m3"] == pytest.approx(0.4, rel=1e-10)
    assert mass * mix["u_kJ_kg"] * 1e3 == pytest.approx(energy, rel=1e-12)


def test_heated_dryout_switches_to_vapor_and_stops_inside_if97():
    result = pv.simulate_phase_vessel(ex.heated_dryout_case())
    assert [e["event"] for e in result["audit"]["phase_changes"]] == ["dryout"]
    assert result["summary"]["stop_reason"] == "if97_domain_temperature"
    assert result["summary"]["final_regime"] == "vapor"
    assert result["series"][-1]["temperature_K"] <= pv.T_VAPOR_MAX_K
    regimes = [s["regime"] for s in result["series"]]
    assert regimes.index("vapor") > 0 and set(regimes[regimes.index("vapor"):]) == {"vapor"}


def test_phase_change_is_continuous_in_inventory_and_state():
    result = pv.simulate_phase_vessel(ex.drained_liquid_case())
    event = result["audit"]["phase_changes"][0]
    rows = [s for s in result["series"] if s["time_s"] == event["time_s"]]
    assert len(rows) == 1 and rows[0]["regime"] == "two_phase"
    assert rows[0]["quality"] == pytest.approx(0.0, abs=1e-9)
    assert rows[0]["pressure_Pa"] == pytest.approx(st.saturation_pressure_MPa(rows[0]["temperature_K"]) * 1e6,
                                                   rel=1e-12)


def test_liquid_volume_limit_is_terminal():
    case = ex.with_settings(ex.vented_drum_case(), min_liquid_volume_m3=0.9)
    result = pv.simulate_phase_vessel(case)
    assert result["summary"]["status"] == "limit"
    assert result["summary"]["stop_reason"] == "minimum_liquid_volume"
    assert result["series"][-1]["liquid_volume_m3"] == pytest.approx(0.9, rel=1e-6)


def test_input_events_are_right_continuous_and_balanced():
    result = pv.simulate_phase_vessel(ex.astrom_bell_drum_case())
    change = next(e for e in result["events"] if e["kind"] == "input_change")
    rows = [s for s in result["series"] if s["time_s"] == change["time_s"]]
    assert rows[-1]["inputs"]["steam_mass_flow_kg_s"] == pytest.approx(55.0)
    assert result["summary"]["success"]
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-12
    assert result["series"][-1]["pressure_Pa"] < result["series"][0]["pressure_Pa"]


def test_cancel_stops_run():
    calls = []

    def cancel():
        calls.append(1)
        return len(calls) > 3

    result = pv.simulate_phase_vessel(ex.vented_drum_case(), cancel=cancel)
    assert result["summary"]["status"] == "cancelled"


def test_result_is_strict_json_and_labelled_synthetic():
    result = pv.simulate_phase_vessel(ex.with_settings(ex.cooled_condensation_case(), duration_s=600.0))
    json.dumps(result, allow_nan=False)
    assert result["metadata"]["simulation_data_kind"] == "synthetic"
    assert result["metadata"]["validation_state"] == "unvalidated_against_plant"
    assert result["events"][0]["kind"] == "phase_change"

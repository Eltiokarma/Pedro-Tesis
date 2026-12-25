"""Red de presiones con recipientes bifásicos (v2): validación, nodos, mezcla, retención, eventos y JSON."""
import copy
import json
from pathlib import Path

import pytest

import dynamic_phase_network as pn
import dynamic_phase_network_examples as ex
import dynamic_pressure_network as v1
import dynamic_pressure_network_examples as v1x
import steam_tables as st

EXAMPLES = Path(__file__).resolve().parents[1] / "data" / "phase_network_examples"


@pytest.mark.parametrize("filename", sorted(ex.example_cases()))
def test_examples_on_disk_match_generator(filename):
    on_disk = json.loads((EXAMPLES / filename).read_text(encoding="utf-8"))
    assert on_disk == ex.example_cases()[filename]
    assert pn.validate_phase_network(on_disk) == pn.validate_phase_network(ex.example_cases()[filename])


@pytest.mark.parametrize("mutate", [
    lambda c: c.update(schema_version="dynamic-pressure-network/v1"),
    lambda c: c["vessels"][0].update(swell=True),
    lambda c: c["vessels"][0].update(volume_m3=0.0),
    lambda c: c["vessels"][0]["initial"].update(pressure_Pa=17e6),
    lambda c: c["boundaries"][0].update(phase="steam"),
    lambda c: c["boundaries"][0].update(temperature_K=500.0),
    lambda c: c["elements"][0].update(source="drum.middle"),
    lambda c: c["elements"][0].update(target="feedwater"),
    lambda c: c["elements"][1].update(kv_m3_h=0.0),
    lambda c: c["provenance"].update(classification="experimental_validation"),
    lambda c: c["simulation"].update(method="RK45"),
    lambda c: c.update(events=[{"time_s": 5.0, "changes": {"vessels": {"drum": {"swell": 1.0}}}}]),
    lambda c: c.update(events=[{"time_s": 5.0, "changes": {"boundaries": {"feedwater": {"temperature_K": 500.0}}}}]),
    lambda c: c.update(events=[{"time_s": 5.0, "changes": {}}]),
])
def test_unknown_or_out_of_domain_fields_are_rejected(mutate):
    case = ex.pumped_drum_case()
    mutate(case)
    with pytest.raises(ValueError):
        pn.validate_phase_network(case)


def test_v1_and_v2_schemas_stay_separate():
    with pytest.raises(ValueError):
        v1.validate_pressure_network(ex.pumped_drum_case())
    with pytest.raises(ValueError):
        pn.validate_phase_network(v1x.pump_fill_case())


def test_validation_does_not_mutate_input():
    case = ex.with_settings(ex.flash_tank_case(), duration_s=10.0)
    case["events"] = []
    before = copy.deepcopy(case)
    pn.simulate_phase_network(case)
    assert case == before


def test_specification_report_lists_phase_zones():
    report = pn.specification_report(ex.flash_tank_case())
    assert report["dae_index"] == 1 and report["status"] == "well_posed"
    assert report["differential_states"] == 4
    phases = {zone["phase"] for zone in report["phase_zones"]}
    assert phases == {"vapor", "liquid"}
    liquid = next(z for z in report["phase_zones"] if "drum.bottom" in z["nodes"])
    assert {"flash.bottom", "condensate", "feedwater", "discharge"} <= set(liquid["nodes"])


def test_bottom_port_adds_vapour_and_liquid_columns():
    case = pn.validate_phase_network(ex.pumped_drum_case())
    vessel = case["vessels"][0]
    state = pn.initial_states(case)[0]
    ports = pn.vessel_ports(vessel, state, case["gravity_m_s2"])
    sat = st.saturation_properties(p_MPa=state["p_Pa"] / 1e6)
    height = vessel["volume_m3"] / vessel["level_area_m2"]
    level = vessel["initial"]["liquid_volume_m3"] / vessel["level_area_m2"]
    expected = state["p_Pa"] + case["gravity_m_s2"] * ((height - level) / sat["vg_m3_kg"] + level / sat["vf_m3_kg"])
    assert ports["drum.top"]["p"] == state["p_Pa"]
    assert ports["drum.bottom"]["p"] == pytest.approx(expected, rel=1e-13)
    assert ports["drum.top"]["z"] == vessel["bottom_elevation_m"] + height


def _mixing_case():
    case = ex.vent_pipe_case()
    case["vessels"][0]["initial"] = {"regime": "two_phase", "pressure_Pa": 1.0e6, "liquid_volume_m3": 1.0}
    case["boundaries"] = [ex._boundary("cold", "liquid", 3.0e6, 300.0), ex._boundary("hot", "liquid", 3.0e6, 420.0),
                          ex._boundary("header", "vapor", 1.0e6, 500.0, elevation=2.0)]
    case["junctions"] = [{"id": "mix", "elevation_m": 0.0}]
    case["elements"] = [ex._pipe("a", "cold", "mix", k=1e8), ex._pipe("b", "hot", "mix", k=4e8),
                        ex._valve("c", "mix", "drum.bottom", 5.0), ex._pipe("vent", "drum.top", "header", r=1e5)]
    return case


def test_junction_mixes_enthalpy_and_specific_volume_of_inflows():
    case = pn.validate_phase_network(_mixing_case())
    result = pn.solve_network(case, pn.initial_states(case))
    assert result["converged"]
    w = result["flows_kg_s"]
    cold, hot = (st.properties_pT(3.0, T) for T in (300.0, 420.0))
    h = (w["a"] * cold["h_kJ_kg"] + w["b"] * hot["h_kJ_kg"]) * 1e3 / (w["a"] + w["b"])
    v = (w["a"] * cold["v_m3_kg"] + w["b"] * hot["v_m3_kg"]) / (w["a"] + w["b"])
    assert result["junction_props"]["mix"]["h"] == pytest.approx(h, rel=1e-13)
    assert result["junction_props"]["mix"]["v"] == pytest.approx(v, rel=1e-13)
    assert result["element_specific_volume_m3_kg"]["c"] == pytest.approx(v, rel=1e-12)
    assert w["c"] == pytest.approx(w["a"] + w["b"], rel=1e-13)
    assert result["density_iterations"] >= 2


def test_mixing_network_conserves_mass_and_energy():
    result = pn.simulate_phase_network(ex.with_settings(_mixing_case(), duration_s=30.0))
    assert result["summary"]["success"]
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-12
    assert result["audit"]["max_junction_imbalance_relative"] < 1e-12
    residuals = [max(ex.element_law_residuals(result["configuration"], row).values()) for row in result["series"]]
    assert max(residuals) < 1e-10


def test_pump_below_dome_pressure_is_held_by_its_check_valve():
    case = ex.pumped_drum_case()
    case["elements"][0]["shutoff_head_m"] = 300.0
    state = pn.network_state(case)
    assert state["converged"]
    assert state["flows_kg_s"]["feed_pump"] == 0.0 and state["flows_kg_s"]["feed_valve"] == 0.0
    case["events"] = []
    result = pn.simulate_phase_network(ex.with_settings(case, duration_s=20.0))
    pump = result["series"][-1]["elements"]["feed_pump"]
    assert pump["check_valve_closed"] and pump["pump_head_m"] >= 300.0


def test_input_events_are_right_continuous():
    result = pn.simulate_phase_network(ex.with_settings(ex.flash_tank_case(), duration_s=110.0))
    change = next(e for e in result["events"] if e["kind"] == "input_change")
    rows = [s for s in result["series"] if s["time_s"] == change["time_s"]]
    before = [s for s in result["series"] if s["time_s"] < change["time_s"]][-1]
    flow_before = before["elements"]["blowdown"]["mass_flow_kg_s"]
    assert rows[-1]["elements"]["blowdown"]["mass_flow_kg_s"] == pytest.approx(flow_before / 2, rel=0.01)
    assert [i["trigger"] for i in result["audit"]["initializations"]] == ["initial", "event"]


def test_cancel_stops_run():
    calls = []

    def cancel():
        calls.append(1)
        return len(calls) > 3

    result = pn.simulate_phase_network(ex.vent_pipe_case(), cancel=cancel)
    assert result["summary"]["status"] == "cancelled" and not result["summary"]["success"]


def test_result_is_strict_json_and_labelled_synthetic():
    result = pn.simulate_phase_network(ex.with_settings(ex.vent_valve_case(), duration_s=20.0))
    json.dumps(result, allow_nan=False)
    assert result["schema_version"] == "dynamic-pressure-network/v2"
    assert result["metadata"]["simulation_data_kind"] == "synthetic"
    assert result["metadata"]["validation_state"] == "unvalidated_against_plant"
    assert result["series"][0]["elements"]["vent"]["donor_phase"] == "vapor"

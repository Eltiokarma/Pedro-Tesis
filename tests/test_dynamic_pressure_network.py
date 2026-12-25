"""Validación, diagnóstico de especificación, hidráulica algebraica, eventos y conservación."""
import copy
import json
from pathlib import Path

import numpy as np
import pytest

import dynamic_pressure_network as pn
import dynamic_pressure_network_examples as ex

EXAMPLES = Path(__file__).resolve().parents[1] / "data" / "pressure_network_examples"


@pytest.mark.parametrize("filename", sorted(ex.example_cases()))
def test_examples_on_disk_match_generator(filename):
    on_disk = json.loads((EXAMPLES / filename).read_text(encoding="utf-8"))
    assert on_disk == ex.example_cases()[filename]
    assert pn.validate_pressure_network(on_disk) == pn.validate_pressure_network(ex.example_cases()[filename])


@pytest.mark.parametrize("mutate", [
    lambda c: c["tanks"][0].update(diameter_m=1.0),
    lambda c: c["elements"][0].update(roughness_m=1e-5),
    lambda c: c["elements"][0].update(kind="orifice"),
    lambda c: c["elements"][0].update(target="Nowhere"),
    lambda c: c["elements"][0].update(target="Vessel"),
    lambda c: c["elements"][0].update(quadratic_coefficient_s2_m5=0.0, linear_coefficient_s_m2=0.0),
    lambda c: c["elements"][0].update(exponent=1.852),
    lambda c: c["elements"][1].update(opening=1.5),
    lambda c: c["tanks"][0].update(initial_level_m=5.0),
    lambda c: c["tanks"][0]["gas"].update(kind="vacuum"),
    lambda c: c["provenance"].update(classification="experimental_validation"),
    lambda c: c.update(schema_version="dynamic-pressure-network/v0"),
    lambda c: c["boundaries"][0].update(pressure_Pa=100.0),
    lambda c: c.update(events=[{"time_s": 5.0, "changes": {"elements": {"line": {"opening": 0.5}}}}]),
    lambda c: c.update(events=[{"time_s": 5.0, "changes": {"tanks": {"Vessel": {"pressure_Pa": 2e5}}}}]),
])
def test_unknown_or_out_of_domain_fields_are_rejected(mutate):
    case = ex.pressurized_drain_case()
    mutate(case)
    with pytest.raises(ValueError):
        pn.validate_pressure_network(case)


def test_duplicate_identifiers_are_rejected():
    case = ex.pressurized_drain_case()
    case["junctions"][0]["id"] = "Vessel"
    with pytest.raises(ValueError, match="duplicado"):
        pn.validate_pressure_network(case)


def test_closed_gas_volume_must_exceed_liquid_capacity():
    case = ex.closed_gas_drain_case()
    case["tanks"][0]["gas"]["total_volume_m3"] = 4.5
    with pytest.raises(ValueError, match="colchón de gas"):
        pn.validate_pressure_network(case)


def test_underdetermined_and_overdetermined_specifications():
    case = ex.pressurized_drain_case()
    case["junctions"].append(ex._junction("Floating", 0.0))
    case["elements"] += [ex._flow("in", "Atm", "Floating", 1e-3), ex._flow("out", "Floating", "Atm", 1e-3)]
    with pytest.raises(pn.SpecificationError, match="Subdeterminado"):
        pn.validate_pressure_network(case)
    case["elements"][-1]["volumetric_flow_m3_s"] = 2e-3
    with pytest.raises(pn.SpecificationError, match="Sobredeterminado"):
        pn.validate_pressure_network(case)
    lonely = ex.pressurized_drain_case()
    lonely["junctions"].append(ex._junction("Lonely", 0.0))
    with pytest.raises(pn.SpecificationError, match="sin elementos"):
        pn.validate_pressure_network(lonely)


def test_closing_valves_around_a_prescribed_flow_is_overdetermined_after_event():
    case = ex.pressurized_drain_case()
    case["boundaries"].append(ex._boundary("Supply", 0.0))
    case["elements"].append(ex._flow("feed", "Supply", "J", 1e-3))
    case["elements"][0] = ex._valve("inlet", "Vessel", "J", 40.0, 1.0)
    case["events"] = [{"time_s": 50.0, "changes": {"elements": {"inlet": {"opening": 0.0}, "FV": {"opening": 0.0}}}}]
    with pytest.raises(pn.SpecificationError, match="Sobredeterminado en t = 50"):
        pn.validate_pressure_network(case)


def test_specification_report_counts_unknowns_and_equations():
    report = pn.specification_report(ex.loop_network_case())
    assert report["unknown_junction_heads"] == report["junction_balance_equations"] == 5
    assert report["unknown_element_flows"] == report["element_law_equations"] == 8
    assert report["prescribed_flows"] == 4 and report["dae_index"] == 1
    plant = pn.specification_report(ex.events_plant_case())
    assert plant["islands_isolated_by_closed_valves"] == [{"state": "event", "time_s": 600.0, "nodes": ["J4"]}]


def test_valve_convention_matches_dynamic_hydraulics_constant():
    element = ex._valve("v", "a", "b", 40.0, 1.0)
    assert pn.valve_coefficient(element, 9.80665) == pytest.approx(ex.valve_resistance(40.0, 1.0, 9.80665), rel=1e-15)


def test_series_pipes_and_junction_close_exactly():
    state = pn.network_state(ex.pressurized_drain_case())
    assert state["flows_m3_s"]["line"] == state["flows_m3_s"]["FV"]
    assert state["max_junction_imbalance_m3_s"] == 0.0
    reference = ex.pressurized_drain_reference(ex.pressurized_drain_case())
    assert state["flows_m3_s"]["line"] == pytest.approx(reference["q0"], rel=1e-13)


def test_blocked_pump_closes_check_valve_and_dead_end_flows_are_exactly_zero():
    case = pn.validate_pressure_network(ex.events_plant_case())
    case["elements"][0]["speed_fraction"] = 0.0
    state = pn.solve_hydraulics(case, np.array([1.5]))
    assert state["converged"]
    assert state["flows_m3_s"]["P1"] == state["flows_m3_s"]["V1"] == state["flows_m3_s"]["fill"] == 0.0
    assert state["junction_heads_m"]["J1"] == pytest.approx(state["heads_m"]["TK"], abs=1e-12)


def test_pump_against_excess_head_is_blocked():
    case = ex.pump_fill_case()
    case["tanks"][0]["bottom_elevation_m"] = 40.0
    state = pn.network_state(case)
    assert state["flows_m3_s"]["P1"] == 0.0 and state["flows_m3_s"]["line"] == 0.0


def test_pressurized_drain_hits_minimum_level_at_analytical_time():
    case = ex.pressurized_drain_case()
    result = pn.simulate_pressure_network(case)
    assert result["summary"]["stop_reason"] == "Vessel.minimum_level"
    exact = ex.pressurized_drain_reference(case)["time_at_level"](0.3)
    assert result["summary"]["final_time_s"] == pytest.approx(exact, rel=1e-8)
    assert result["series"][-1]["tanks"]["Vessel"]["level_m"] == pytest.approx(0.3, rel=1e-9)


def test_minimum_pressure_is_a_terminal_limit():
    case = ex.pressurized_drain_case()
    case["junctions"][0]["elevation_m"] = 20.0  # unión alta: su presión cae al vaciarse el tanque
    case["simulation"]["min_pressure_Pa"] = 70000.0
    result = pn.simulate_pressure_network(case)
    assert result["summary"]["status"] == "limit"
    assert result["summary"]["stop_reason"] == "junction.minimum_pressure"
    assert result["series"][-1]["junctions"]["J"]["pressure_Pa"] == pytest.approx(70000.0, rel=1e-6)


def test_initial_pressure_below_minimum_is_rejected():
    case = ex.pressurized_drain_case()
    case["junctions"][0]["elevation_m"] = 20.0
    case["simulation"]["min_pressure_Pa"] = 90000.0
    with pytest.raises(ValueError, match="presión mínima"):
        pn.validate_pressure_network(case)


def test_events_reinitialise_and_flag_isolated_junction():
    result = pn.simulate_pressure_network(ex.events_plant_case())
    assert result["summary"]["success"]
    inits = result["audit"]["initializations"]
    assert [i["trigger"] for i in inits] == ["initial", "event", "event", "event"]
    assert inits[-1]["undetermined_heads"] == ["J4"]
    final = result["series"][-1]
    assert final["junctions"]["J4"]["head_m"] is None and final["junctions"]["J4"]["pressure_Pa"] is None
    assert final["elements"]["P1"]["check_valve_closed"]
    assert result["audit"]["max_junction_imbalance_m3_s"] == 0.0
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-12


def test_tracer_and_energy_cross_junctions_with_donor_properties():
    result = pn.simulate_pressure_network(ex.two_tanks_case())
    point = result["series"][1]
    assert point["elements"]["leg1"]["donor"] == "Low"
    assert point["elements"]["leg2"]["donor"] == "Mid"
    assert point["junctions"]["Mid"]["temperature_K"] == pytest.approx(293.15, abs=1e-9)
    assert result["series"][-1]["tanks"]["High"]["tracer_mass_fraction"] < 1.0


def test_cancellation_keeps_samples_and_never_reports_success():
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 30

    result = pn.simulate_pressure_network(ex.two_tanks_case(), cancel=cancel)
    assert result["summary"]["status"] == "cancelled" and not result["summary"]["success"]
    assert result["series"]


def test_pump_outside_declared_envelope_is_not_success():
    case = ex.pump_fill_case()
    case["elements"][0]["max_flow_m3_s"] = 0.03
    result = pn.simulate_pressure_network(case)
    assert result["summary"]["stop_reason"] == "pump_curve_envelope_exceeded"
    assert not result["summary"]["success"]


def test_result_is_strict_json_and_labelled_synthetic():
    result = pn.simulate_pressure_network(ex.pump_fill_case())
    json.dumps(result, allow_nan=False)
    assert result["metadata"]["simulation_data_kind"] == "synthetic"
    assert result["metadata"]["validation_state"] == "unvalidated_against_plant"


def test_input_is_not_mutated():
    case = ex.events_plant_case()
    before = copy.deepcopy(case)
    pn.simulate_pressure_network(case)
    assert case == before

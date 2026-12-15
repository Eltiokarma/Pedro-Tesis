"""The five dynamic-network/v3 acceptance criteria (shorter meshes than the gate)."""
import copy
import math

import numpy as np
import pytest

from dynamic_heat_exchanger import simulate_heat_exchanger
from dynamic_network import simulate_dynamic_network
from dynamic_network_examples import example_cases as v1_cases
from dynamic_network_component_examples import example_cases as v2_cases
from dynamic_network_multifluid_examples import (as_single_fluid_v3, effectiveness_ntu, example_cases,
                                                 recirculation_reference, standalone_equivalent)
from gate_dynamic_network_multifluid import _profiles, _relative_difference


@pytest.mark.parametrize("orientation", ["co_current", "counter_current"])
@pytest.mark.parametrize("method", ["BDF", "Radau"])
def test_two_fluid_circuits_against_independent_matrix_exponential(orientation, method):
    case = example_cases()["oil_water_recirculation.json"]
    case["heat_exchangers"][0]["flow_arrangement"] = orientation
    case["simulation"]["method"] = method
    result = simulate_dynamic_network(case)
    assert result["summary"]["success"]
    reference = recirculation_reference(case, [p["time_s"] for p in result["series"]])
    assert np.max(np.abs(_profiles(result)-reference)) < 2e-4
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-9
    assert all(v["max_relative_mass_residual"] < 1e-9 for v in result["audit"]["by_fluid"].values())


def test_time_refinement_reduces_error_five_times():
    case = example_cases()["oil_water_recirculation.json"]
    errors = []
    for settings in ({}, {"rtol": 1e-10, "atol": 1e-12, "max_step_s": 1.}):
        candidate = copy.deepcopy(case)
        candidate["simulation"].update(settings)
        result = simulate_dynamic_network(candidate)
        errors.append(np.max(np.abs(_profiles(result)-recirculation_reference(candidate, [p["time_s"] for p in result["series"]]))))
    assert errors[1] < max(1e-8, errors[0]/5)


def test_effectiveness_ntu_with_unequal_capacities_converges_first_order():
    case = example_cases()["oil_water_feed.json"]
    case["simulation"].update(duration_s=1500., output_interval_s=100., max_step_s=10., rtol=1e-9, atol=1e-10)
    reference = effectiveness_ntu(case)
    assert abs(1-reference["capacity_ratio"]) > .1
    errors = []
    for n in (8, 16, 32):
        candidate = copy.deepcopy(case)
        candidate["heat_exchangers"][0]["cells"] = n
        candidate["heat_exchangers"][0]["initial"] = {k: 300. for k in ("hot_temperature_K", "cold_temperature_K", "wall_temperature_K")}
        result = simulate_dynamic_network(candidate)
        assert result["summary"]["success"]
        last, before = (result["series"][i]["heat_exchangers"]["HX1"] for i in (-1, -2))
        keys = ("hot_outlet_temperature_K", "cold_outlet_temperature_K")
        assert max(abs(last[k]-before[k]) for k in keys) < 1e-5
        errors.append(max(abs(last[k]-reference[k]) for k in keys))
    orders = [math.log2(a/b) for a, b in zip(errors, errors[1:])]
    assert errors[0] > errors[1] > errors[2]
    assert .8 < orders[-1] < 1.2


@pytest.mark.parametrize("orientation", ["co_current", "counter_current"])
def test_network_exchanger_matches_standalone_component(orientation):
    case = example_cases()["oil_water_feed.json"]
    case["heat_exchangers"][0]["flow_arrangement"] = orientation
    case["events"] = [
        {"time_s": 12.25, "changes": {"sources": {"OilFeed": {"temperature_K": 360.}}}},
        {"time_s": 60., "changes": {"edges": {"water_in": {"mass_flow_kg_s": 0.}, "water_out": {"mass_flow_kg_s": 0.}}}},
        {"time_s": 83.3, "changes": {"edges": {"water_in": {"mass_flow_kg_s": .25}, "water_out": {"mass_flow_kg_s": .25}}}}]
    joint = simulate_dynamic_network(case)
    separate = simulate_heat_exchanger(standalone_equivalent(case))
    assert joint["summary"]["success"] and separate["summary"]["success"]
    assert [a["time_s"] for a in joint["series"]] == [b["time_s"] for b in separate["series"]]
    for a, b in zip(joint["series"], separate["series"]):
        for side in ("hot", "cold", "wall"):
            assert a["heat_exchangers"]["HX1"][side+"_temperature_K"] == pytest.approx(b[side+"_temperature_K"], abs=2e-4)


@pytest.mark.parametrize("name,case", [
    ("v1_recirculation", v1_cases()["recirculation.json"]),
    ("v1_cascade", v1_cases()["cascade.json"]),
    ("v2_coupled_recirculation", v2_cases()["coupled_recirculation.json"]),
    ("v2_coupled_feed", v2_cases()["coupled_feed.json"])])
def test_single_fluid_v3_reproduces_legacy_schema(name, case):
    old = simulate_dynamic_network(case)
    new = simulate_dynamic_network(as_single_fluid_v3(case))
    assert old["summary"]["success"] and new["summary"]["success"]
    assert _relative_difference(old, new) <= 1e-12
    assert old["schema_version"] == case["schema_version"] and new["schema_version"] == "dynamic-network/v3"


def test_same_properties_under_two_fluid_ids_reproduce_v2():
    case = v2_cases()["coupled_recirculation.json"]
    v3 = as_single_fluid_v3(case, "proceso")
    v3["fluids"]["servicio"] = copy.deepcopy(v3["fluids"]["proceso"])
    v3["nodes"][1]["fluid"] = "servicio"
    v3["heat_exchangers"][0]["fluid"]["cold"] = "servicio"
    new = simulate_dynamic_network(v3)
    assert _relative_difference(simulate_dynamic_network(case), new) <= 1e-12
    assert set(new["audit"]["by_fluid"]) == {"proceso", "servicio"}

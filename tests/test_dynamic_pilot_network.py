import copy
import json
from pathlib import Path

import pytest

from dynamic_hydraulics import solve_circuit
from dynamic_network import simulate_dynamic_network, validate_network
from dynamic_pilot_network import (
    compile_pilot_to_network, example_networks, network_parameters_at,
)
from dynamic_tank import default_case, default_instrumented_case, default_thermal_loop_case

ROOT = Path(__file__).resolve().parents[1]


def _v1(**inputs):
    case = default_case()
    case["controller"]["enabled"] = False
    case["simulation"].update(duration_s=600.0)
    case["inputs"].update(inputs)
    return case


def _v3():
    case = default_thermal_loop_case()
    case["controller"]["enabled"] = False
    case["instrumentation"]["valve_actuator"]["enabled"] = False
    case["simulation"].update(duration_s=600.0)
    return case


def test_pi_enabled_is_rejected_unless_explicitly_disabled():
    case = default_case()
    with pytest.raises(ValueError, match="PI"):
        compile_pilot_to_network(case)
    compiled = compile_pilot_to_network(case, disable_controller=True)
    assert compiled["mapping"]["adaptations"]
    assert "PI deshabilitado" in compiled["network"]["provenance"]["notes"]
    assert case["controller"]["enabled"] is True  # la entrada no se modifica


def test_dynamic_actuator_is_rejected():
    case = _v3()
    case["instrumentation"]["valve_actuator"]["enabled"] = True
    with pytest.raises(ValueError, match="actuador dinámico"):
        compile_pilot_to_network(case)


def test_sensors_rejected_only_when_indicated_readings_are_requested():
    case = default_instrumented_case()
    case["controller"]["enabled"] = False
    case["instrumentation"]["valve_actuator"]["enabled"] = False
    with pytest.raises(ValueError, match="lecturas indicadas"):
        compile_pilot_to_network(case, require_indicated_readings=True)
    compiled = compile_pilot_to_network(case)
    fields = {item["field"] for item in compiled["mapping"]["ignored_features"]}
    assert "instrumentation.temperature_sensors" in fields
    assert compiled["rejected_features"] == []


@pytest.mark.parametrize("key,value", [("cp_J_kg_K", 4183.9), ("density_kg_m3", 1000.0)])
def test_different_jacket_fluid_is_rejected(key, value):
    case = _v1()
    case["jacket"][key] = value
    with pytest.raises(ValueError, match="fluido común"):
        compile_pilot_to_network(case)


def test_ambient_temperature_event_is_rejected():
    case = _v1()
    case["events"] = [{"time_s": 100.0, "changes": {"ambient_temperature_K": 290.0}}]
    with pytest.raises(ValueError, match="ambient_temperature_K"):
        compile_pilot_to_network(case)


def test_invalid_hydraulic_point_is_rejected_initially_and_after_event():
    case = _v1()
    case["pump"]["max_flow_m3_s"] = 0.0005
    compile_pilot_to_network(case)  # apertura 0.5 dentro de la curva
    case["events"] = [{"time_s": 100.0, "changes": {"valve_opening": 1.0}}]
    with pytest.raises(ValueError, match="operating_point_valid=False"):
        compile_pilot_to_network(case)
    case["events"] = []
    case["inputs"]["valve_opening"] = 1.0
    with pytest.raises(ValueError, match="t=0"):
        compile_pilot_to_network(case)


def test_valve_event_maps_to_solve_circuit_flow_and_pump_heat():
    case = _v1()
    case["jacket"]["pump_heat_fraction"] = 0.4
    case["events"] = [{"time_s": 200.0, "changes": {"valve_opening": 0.25}},
                      {"time_s": 300.0, "changes": {"temperature_setpoint_K": 330.0}}]
    compiled = compile_pilot_to_network(case)
    network = compiled["network"]
    expected = solve_circuit(case["pump"], case["circuit"], 0.25, case["jacket"]["density_kg_m3"])
    assert len(network["events"]) == 1
    event = network["events"][0]
    assert event["time_s"] == 200.0
    assert event["changes"]["edges"] == {"utility_to_jacket": {"mass_flow_kg_s": expected["mass_flow_kg_s"]},
                                         "jacket_return": {"mass_flow_kg_s": expected["mass_flow_kg_s"]}}
    assert event["changes"]["nodes"]["jacket"]["heat_power_W"] == 0.4 * expected["shaft_power_W"]
    assert compiled["mapping"]["dropped_events"][0]["time_s"] == 300.0
    after = network_parameters_at(network, 250.0)
    assert after["edges"]["utility_to_jacket"] == expected["mass_flow_kg_s"]


def test_v3_pump_speed_and_heater_events_update_reservoir_power():
    case = _v3()
    case["events"] = [{"time_s": 100.0, "changes": {"pump_speed_fraction": 0.0}},
                      {"time_s": 200.0, "changes": {"heater_power_request_W": 20000.0}}]
    network = compile_pilot_to_network(case)["network"]
    first, second = network["events"]
    assert first["changes"]["edges"]["reservoir_to_jacket"]["mass_flow_kg_s"] == 0.0
    assert first["changes"]["nodes"]["utility_reservoir"]["heat_power_W"] == pytest.approx(0.98 * 6000.0, rel=1e-15)
    # Calentador saturado: 12000 W * 0.98.
    assert second["changes"]["nodes"]["utility_reservoir"]["heat_power_W"] == pytest.approx(0.98 * 12000.0, rel=1e-15)


def test_stable_identifiers_and_topology():
    v1 = compile_pilot_to_network(_v1())["network"]
    v3 = compile_pilot_to_network(_v3())["network"]
    assert [n["id"] for n in v1["nodes"]] == ["tank", "wall", "jacket"]
    assert [n["id"] for n in v3["nodes"]] == ["tank", "wall", "jacket", "utility_reservoir"]
    assert [s["id"] for s in v1["sources"]] == ["feed", "utility_supply"]
    assert [e["id"] for e in v1["edges"]] == ["feed_to_tank", "tank_outlet", "utility_to_jacket", "jacket_return"]
    assert [e["id"] for e in v3["edges"]] == ["feed_to_tank", "tank_outlet", "reservoir_to_jacket",
                                              "jacket_to_reservoir"]
    assert [h["id"] for h in v1["heat_links"]] == ["wall_tank", "wall_jacket"]
    modes = {n["id"]: n["inventory_mode"] for n in v3["nodes"]}
    assert modes == {"tank": "variable", "wall": "fixed", "jacket": "fixed", "utility_reservoir": "fixed"}


def test_equivalent_wall_mass_and_ambient():
    case = _v1()
    compiled = compile_pilot_to_network(case)
    wall = next(n for n in compiled["network"]["nodes"] if n["id"] == "wall")
    assert compiled["equivalent_wall_mass_kg"] == case["wall"]["heat_capacity_J_K"] / case["tank"]["cp_J_kg_K"]
    assert wall["initial_mass_kg"] == compiled["equivalent_wall_mass_kg"]
    assert "wall" not in compiled["mapping"]["liquid_nodes"]
    assert "masa equivalente" in compiled["network"]["provenance"]["notes"]
    assert compiled["network"]["ambient_temperature_K"] == case["inputs"]["ambient_temperature_K"]
    assert compiled["network"]["provenance"]["classification"] == "documented_adaptation"


def test_compiled_network_runs_with_public_simulator():
    compiled = compile_pilot_to_network(_v3())
    network = compiled["network"]
    assert validate_network(network) == network
    result = simulate_dynamic_network(network)
    assert result["summary"]["success"]
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-9
    last = result["series"][-1]["nodes"]
    assert last["utility_reservoir"]["temperature_K"] < 333.15  # el depósito entrega calor a la camisa
    assert json.loads(json.dumps(network)) == network


@pytest.mark.parametrize("name", ["heating_500kg_network.json", "thermal_loop_network.json"])
def test_stored_examples_equal_compiler_output(name):
    stored = json.loads((ROOT / "data" / "pilot_network_examples" / name).read_text(encoding="utf-8"))
    assert stored == example_networks()[name]
    assert validate_network(stored) == stored


def test_input_case_is_not_mutated():
    case = _v1()
    snapshot = copy.deepcopy(case)
    compile_pilot_to_network(case)
    assert case == snapshot

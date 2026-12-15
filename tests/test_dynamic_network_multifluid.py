import copy
import csv
import json

import pytest

from dynamic_network import REFERENCE_TEMPERATURE_K, simulate_dynamic_network, validate_network
from dynamic_network_cli import main as cli_main
from dynamic_network_components import prepare_multifluid_network, prepare_network
from dynamic_network_component_examples import example_cases as v2_cases
from dynamic_network_multifluid_examples import FLUIDS, example_cases


@pytest.fixture
def ring(): return example_cases()["oil_water_recirculation.json"]


@pytest.fixture
def feed(): return example_cases()["oil_water_feed.json"]


def _error(case):
    with pytest.raises(ValueError) as info:
        validate_network(case)
    return str(info.value)


def test_normalized_configuration_is_stable_and_input_untouched(ring):
    before = copy.deepcopy(ring)
    normalized = validate_network(ring)
    assert ring == before
    assert validate_network(normalized) == normalized
    assert normalized["fluids"] == FLUIDS
    assert {n["id"]: n["fluid"] for n in normalized["nodes"]} == {"OilTank": "aceite", "WaterTank": "agua"}
    assert "_materials" not in normalized and "fluid" not in normalized


def test_connection_between_different_fluids_names_both_endpoints(ring):
    ring["edges"][3]["target"] = "OilTank"  # water out of HX1 into the oil tank
    message = _error(ring)
    assert "water_return" in message and "HX1.cold_out" in message and "OilTank" in message
    assert "agua" in message and "aceite" in message


def test_source_cannot_feed_other_fluid(feed):
    feed["edges"][0]["source"] = "WaterFeed"
    message = _error(feed)
    assert "WaterFeed" in message and "HX1.hot_in" in message


@pytest.mark.parametrize("where", ["node", "source", "exchanger"])
def test_undeclared_fluid_is_rejected(ring, feed, where):
    if where == "node":
        ring["nodes"][0]["fluid"] = "glicol"
        message = _error(ring)
    elif where == "source":
        feed["sources"][0]["fluid"] = "glicol"
        message = _error(feed)
    else:
        ring["heat_exchangers"][0]["fluid"]["cold"] = "glicol"
        message = _error(ring)
    assert "no declarado" in message and "glicol" in message


def test_missing_fluid_declaration_is_rejected(ring):
    del ring["nodes"][1]["fluid"]
    assert "fluid" in _error(ring)


def test_exchanger_side_properties_must_match_declared_fluid(ring):
    ring["heat_exchangers"][0]["hot_fluid"] = copy.deepcopy(FLUIDS["agua"])
    message = _error(ring)
    assert "HX1.hot" in message and "aceite" in message


def test_exchanger_side_connected_to_wrong_circuit(ring):
    ring["heat_exchangers"][0]["fluid"] = {"hot": "agua", "cold": "aceite"}
    ring["heat_exchangers"][0]["hot_fluid"], ring["heat_exchangers"][0]["cold_fluid"] = (
        copy.deepcopy(FLUIDS["agua"]), copy.deepcopy(FLUIDS["aceite"]))
    message = _error(ring)
    assert "OilTank" in message and "HX1.hot_in" in message


@pytest.mark.parametrize("mutation", ["common_fluid_field", "unknown_top", "unknown_fluid_key", "missing_fluid_key",
                                      "unknown_node_key", "unknown_exchanger_fluid_side", "empty_fluids",
                                      "bad_fluid_id", "negative_cp", "reserved_id", "too_many_fluids"])
def test_unknown_or_invalid_fields_rejected(ring, mutation):
    if mutation == "common_fluid_field": ring["fluid"] = copy.deepcopy(FLUIDS["agua"])
    elif mutation == "unknown_top": ring["pressure_Pa"] = 1e5
    elif mutation == "unknown_fluid_key": ring["fluids"]["agua"]["viscosity_Pa_s"] = 1e-3
    elif mutation == "missing_fluid_key": del ring["fluids"]["aceite"]["density_kg_m3"]
    elif mutation == "unknown_node_key": ring["nodes"][0]["level_m"] = 1.
    elif mutation == "unknown_exchanger_fluid_side": ring["heat_exchangers"][0]["fluid"]["wall"] = "agua"
    elif mutation == "empty_fluids": ring["fluids"] = {}
    elif mutation == "bad_fluid_id": ring["fluids"]["1x"] = copy.deepcopy(FLUIDS["agua"])
    elif mutation == "negative_cp": ring["fluids"]["aceite"]["cp_J_kg_K"] = -1.
    elif mutation == "reserved_id": ring["nodes"][0]["id"] = "dx_tank"
    elif mutation == "too_many_fluids": ring["fluids"].update({f"f{i}": copy.deepcopy(FLUIDS["agua"]) for i in range(8)})
    with pytest.raises(ValueError):
        validate_network(ring)


def test_v2_contract_still_rejects_distinct_exchanger_fluids():
    case = v2_cases()["coupled_recirculation.json"]
    case["heat_exchangers"][0]["hot_fluid"]["cp_J_kg_K"] = 2100.
    with pytest.raises(ValueError, match="fluido comun"):
        prepare_network(case)
    with pytest.raises(ValueError):
        prepare_multifluid_network(case)


def test_heat_link_may_cross_fluids_and_carries_no_mass_or_tracer(ring):
    ring["heat_exchangers"][0]["heat_transfer"].update(hot_h_W_m2_K=0., cold_h_W_m2_K=0.)
    ring["events"] = []
    ring["edges"] = []
    ring["heat_links"][0]["ua_W_K"] = 50.
    result = simulate_dynamic_network(ring)
    assert result["summary"]["success"]
    oil, water = (result["series"][-1]["nodes"][k] for k in ("OilTank", "WaterTank"))
    assert oil["mass_kg"] == 20. and water["mass_kg"] == 30.
    assert water["tracer_mass_kg"] == 0. and oil["tracer_mass_fraction"] == pytest.approx(1.)
    c_oil, c_water = 20*FLUIDS["aceite"]["cp_J_kg_K"], 30*FLUIDS["agua"]["cp_J_kg_K"]
    mean = (c_oil*360.+c_water*290.)/(c_oil+c_water)
    assert c_oil*(oil["temperature_K"]-mean) == pytest.approx(-c_water*(water["temperature_K"]-mean), rel=1e-9)


def test_port_energy_uses_donor_heat_capacity(feed):
    result = simulate_dynamic_network(feed)
    ports = {p["id"]: p for p in result["series"][0]["ports"]}
    assert ports["oil_in"]["energy_flow_W"] == pytest.approx(.3*2100.*(380.-REFERENCE_TEMPERATURE_K), rel=1e-14)
    assert ports["water_in"]["energy_flow_W"] == pytest.approx(.2*4180.*(300.-REFERENCE_TEMPERATURE_K), rel=1e-14)
    last = {p["id"]: p for p in result["series"][-1]["ports"]}
    assert last["oil_out"]["energy_flow_W"] == pytest.approx(.3*2100.*(last["oil_out"]["donor_temperature_K"]-REFERENCE_TEMPERATURE_K), rel=1e-14)


def test_zero_flow_and_simultaneous_event_in_both_circuits(ring):
    ring["heat_links"] = []
    result = simulate_dynamic_network(ring)
    assert result["summary"]["success"]
    points = {r["time_s"]: r for r in result["series"]}
    assert all(p["mass_flow_kg_s"] == 0. for p in points[40.]["ports"])
    assert {p["id"]: p["mass_flow_kg_s"] for p in points[70.]["ports"]} == {
        "oil_supply": .3, "oil_return": .3, "water_supply": .2, "water_return": .2}
    for tank in ("OilTank", "WaterTank"):
        assert points[40.]["nodes"][tank]["temperature_K"] == pytest.approx(points[65.]["nodes"][tank]["temperature_K"], abs=1e-10)
    # Both fluids keep exchanging heat with the wall while stopped.
    assert points[40.]["heat_exchangers"]["HX1"]["hot_temperature_K"] != points[65.]["heat_exchangers"]["HX1"]["hot_temperature_K"]
    assert points[40.]["heat_exchangers"]["HX1"]["energy_J"] == pytest.approx(points[65.]["heat_exchangers"]["HX1"]["energy_J"], abs=1e-6)
    assert [e["time_s"] for e in result["events"]] == [40., 70., 150.]


def test_tracer_never_crosses_the_wall(ring):
    result = simulate_dynamic_network(ring)
    for point in result["series"]:
        assert point["nodes"]["WaterTank"]["tracer_mass_kg"] == 0.
        assert max(point["heat_exchangers"]["HX1"]["cold_tracer_mass_fraction"]) == 0.
        assert point["nodes"]["OilTank"]["tracer_mass_fraction"] == pytest.approx(1., abs=1e-12)


def test_thermal_limit_in_one_circuit_stops_with_its_label(ring):
    ring["nodes"][0]["heat_power_W"] = 4e5
    ring["events"] = []
    result = simulate_dynamic_network(ring)
    assert result["summary"]["status"] == "limit"
    assert result["summary"]["stop_reason"] in ("OilTank.temperature_high", "HX1.hot[0].temperature_high")
    assert result["series"][-1]["nodes"]["WaterTank"]["temperature_K"] < 340.


def test_per_fluid_mass_audit_with_variable_inventories(feed):
    feed["nodes"] = [{"id": "WaterTank", "fluid": "agua", "initial_mass_kg": 10., "min_mass_kg": 1., "max_mass_kg": 400.,
                      "initial_temperature_K": 300., "initial_tracer_mass_fraction": 0., "inventory_mode": "variable",
                      "heat_power_W": 0., "ua_ambient_W_K": 0.},
                     {"id": "OilTank", "fluid": "aceite", "initial_mass_kg": 50., "min_mass_kg": 1., "max_mass_kg": 400.,
                      "initial_temperature_K": 300., "initial_tracer_mass_fraction": 0., "inventory_mode": "variable",
                      "heat_power_W": 0., "ua_ambient_W_K": 0.}]
    feed["edges"][1].update(target="OilTank")
    feed["edges"][3].update(target="WaterTank")
    feed["edges"].append({"id": "oil_drain", "source": "OilTank", "target": None, "mass_flow_kg_s": .1})
    feed["events"] = [{"time_s": 100., "changes": {"edges": {"oil_drain": {"mass_flow_kg_s": .5}}}}]
    result = simulate_dynamic_network(feed)
    assert result["summary"]["success"]
    last = result["series"][-1]["nodes"]
    assert last["WaterTank"]["mass_kg"] == pytest.approx(10.+.2*400., rel=1e-9)
    assert last["OilTank"]["mass_kg"] == pytest.approx(50.+.2*100.-.2*300., rel=1e-9)
    audit = result["audit"]["by_fluid"]
    assert set(audit) == {"agua", "aceite"}
    assert all(v["max_relative_mass_residual"] < 1e-9 for v in audit.values())
    assert last["OilTank"]["volume_m3"] == pytest.approx(last["OilTank"]["mass_kg"]/870.)
    assert last["WaterTank"]["volume_m3"] == pytest.approx(last["WaterTank"]["mass_kg"]/998.)


def test_result_metadata_and_schema(ring):
    result = simulate_dynamic_network(ring)
    assert result["schema_version"] == "dynamic-network/v3"
    assert result["metadata"]["model_version"] == "3.0.0"
    assert result["metadata"]["fluids"] == FLUIDS
    assert result["metadata"]["heat_exchangers"]["HX1"]["fluid"] == {"hot": "aceite", "cold": "agua"}
    assert result["configuration"] == validate_network(ring)
    assert "_materials" not in result["configuration"]
    json.dumps(result, allow_nan=False)


def test_cli_runs_v3_and_labels_fluids(tmp_path):
    out, trajectory = tmp_path / "r.json", tmp_path / "r.csv"
    assert cli_main(["--example", "oil_water_recirculation", "--out", str(out), "--csv", str(trajectory)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["schema_version"] == "dynamic-network/v3"
    rows = list(csv.DictReader(trajectory.open(encoding="utf-8")))
    assert {r["fluid_id"] for r in rows if r["unit_kind"] == "tank"} == {"aceite", "agua"}
    assert {(r["hot_fluid_id"], r["cold_fluid_id"]) for r in rows if r["unit_kind"] == "heat_exchanger_cell"} == {("aceite", "agua")}
    case = tmp_path / "c.json"
    assert cli_main(["--example", "oil_water_feed", "--write-example", str(case)]) == 0
    assert cli_main([str(case), "--check"]) == 0
    bad = json.loads(case.read_text(encoding="utf-8"))
    bad["edges"][0]["source"] = "WaterFeed"
    case.write_text(json.dumps(bad), encoding="utf-8")
    assert cli_main([str(case), "--check"]) == 2


def test_data_files_match_examples():
    from pathlib import Path
    folder = Path(__file__).resolve().parents[1] / "data" / "network_multifluid_examples"
    for name, case in example_cases().items():
        assert json.loads((folder / name).read_text(encoding="utf-8")) == case

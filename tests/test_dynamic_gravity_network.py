"""Validación, paradas terminales, eventos, conservación y cancelación de la red por gravedad."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

import dynamic_gravity_network as gravity
from dynamic_gravity_network_examples import (example_cases, linear_cascade_case, mixing_case,
                                              quadruple_tank_case, quadruple_tank_steady, torricelli_case)

EXAMPLES = Path(__file__).resolve().parents[1] / "data" / "gravity_network_examples"


@pytest.mark.parametrize("filename", sorted(example_cases()))
def test_examples_on_disk_match_generator(filename):
    on_disk = json.loads((EXAMPLES / filename).read_text(encoding="utf-8"))
    assert on_disk == example_cases()[filename]
    assert gravity.validate_gravity_network(on_disk) == gravity.validate_gravity_network(example_cases()[filename])


def _expect_invalid(case, fragment):
    with pytest.raises(ValueError, match=fragment):
        gravity.validate_gravity_network(case)


def test_duplicate_identifiers_are_rejected():
    case = quadruple_tank_case()
    case["outlets"][1]["id"] = "out1"
    _expect_invalid(case, "duplicado")
    case = quadruple_tank_case()
    case["sources"][0]["id"] = "Tank1"
    _expect_invalid(case, "duplicado")


def test_split_must_sum_to_one():
    case = quadruple_tank_case()
    case["pumps"][0]["split"]["Tank1"] = 0.71
    _expect_invalid(case, "suman")


def test_split_in_event_must_sum_to_one():
    case = quadruple_tank_case()
    case["events"] = [{"time_s": 10.0, "changes": {"pumps": {"Pump1": {"split": {"Tank1": 0.5, "Tank4": 0.4}}}}}]
    _expect_invalid(case, "suman")


@pytest.mark.parametrize("section", ["pump", "outlet"])
def test_missing_target_is_rejected(section):
    case = quadruple_tank_case()
    if section == "pump":
        case["pumps"][0]["split"] = {"Tank1": 0.7, "Tank9": 0.3}
    else:
        case["outlets"][2]["target"] = "Tank9"
    _expect_invalid(case, "inexistente")


def test_self_connection_is_rejected():
    case = quadruple_tank_case()
    case["outlets"][2]["target"] = "Tank3"
    _expect_invalid(case, "autoconexión")


@pytest.mark.parametrize("mutate", [
    lambda c: c["tanks"][0].update(diameter_m=1.0),
    lambda c: c["outlets"][0].update(discharge_coefficient=0.6),
    lambda c: c.update(pressure_Pa=101325.0),
    lambda c: c["outlets"][0].update(law="weir"),
    lambda c: c["outlets"][0].update(target=None, law="linear"),
    lambda c: c["tanks"][0].update(initial_level_m=0.3),
    lambda c: c["pumps"][0].update(source="Tank2"),
    lambda c: c["pumps"][0].update(volumetric_flow_m3_s=-1e-6),
    lambda c: c["provenance"].update(classification="experimental_validation"),
    lambda c: c.update(events=[{"time_s": 5.0, "changes": {"outlets": {"out1": {"effective_area_m2": 1e-6}}}}]),
])
def test_unknown_or_out_of_domain_fields_are_rejected(mutate):
    case = quadruple_tank_case()
    mutate(case)
    with pytest.raises(ValueError):
        gravity.validate_gravity_network(case)


def test_emptying_stops_at_minimum_level_with_diagnosis():
    result = gravity.simulate_gravity_network(torricelli_case())
    assert not result["summary"]["success"]
    assert result["summary"]["status"] == "limit"
    assert result["summary"]["stop_reason"] == "Drum.minimum_level"
    assert result["events"][-1]["kind"] == "terminal_limit"
    assert any("Drum.minimum_level" in text for text in result["diagnostics"])
    assert result["series"][-1]["tanks"]["Drum"]["level_m"] == pytest.approx(0.1, rel=1e-9)


def test_overflow_stops_at_maximum_level():
    case = linear_cascade_case()
    case["pumps"][0]["volumetric_flow_m3_s"] = 2e-2  # steady upper level 4 m > 2.5 m
    result = gravity.simulate_gravity_network(case)
    assert result["summary"]["status"] == "limit"
    assert result["summary"]["stop_reason"].endswith(".maximum_level")
    tank = result["summary"]["stop_reason"].split(".")[0]
    assert result["series"][-1]["tanks"][tank]["level_m"] == pytest.approx(2.5, rel=1e-9)
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-9


def test_pump_event_switches_flow_and_split():
    case = linear_cascade_case()
    case["simulation"]["duration_s"] = 400.0
    case["events"] = [{"time_s": 150.0, "changes": {"pumps": {"Feed": {"volumetric_flow_m3_s": 0.0}}}}]
    result = gravity.simulate_gravity_network(case)
    assert result["summary"]["success"], result["summary"]
    at_event = [p for p in result["series"] if p["time_s"] == 150.0][-1]
    feed = next(port for port in at_event["ports"] if port["id"] == "Feed->Upper")
    assert feed["mass_flow_kg_s"] == 0.0
    assert result["events"][0]["kind"] == "input_change"
    # Después de la parada de la bomba el tanque superior es un drenaje lineal puro.
    level0 = at_event["tanks"]["Upper"]["level_m"]
    later = [p for p in result["series"] if p["time_s"] == 300.0][0]
    assert later["tanks"]["Upper"]["level_m"] == pytest.approx(level0 * math.exp(-150.0 / 100.0), rel=1e-7)


def test_split_event_redirects_pump():
    case = quadruple_tank_case()
    case["simulation"].update(duration_s=100.0)
    case["events"] = [{"time_s": 50.0, "changes": {"pumps": {"Pump1": {"split": {"Tank1": 0.0, "Tank4": 1.0}}}}}]
    result = gravity.simulate_gravity_network(case)
    assert result["summary"]["success"]
    final = result["series"][-1]
    flows = {port["id"]: port["volumetric_flow_m3_s"] for port in final["ports"]}
    assert flows["Pump1->Tank1"] == 0.0
    assert flows["Pump1->Tank4"] == pytest.approx(case["pumps"][0]["volumetric_flow_m3_s"])


def test_zero_flows_conserve_every_inventory_exactly():
    case = quadruple_tank_case()
    case["outlets"] = []
    for pump in case["pumps"]:
        pump["volumetric_flow_m3_s"] = 0.0
    case["tanks"][0]["initial_temperature_K"] = 330.0
    case["tanks"][1]["initial_tracer_mass_fraction"] = 0.25
    case["simulation"]["duration_s"] = 200.0
    result = gravity.simulate_gravity_network(case)
    assert result["summary"]["success"]
    first, last = result["series"][0]["tanks"], result["series"][-1]["tanks"]
    for tank in first:
        for key in ("mass_kg", "energy_J", "tracer_mass_kg", "level_m"):
            assert last[tank][key] == first[tank][key]
    assert max(result["audit"]["max_residual"].values()) == 0.0


def test_each_transfer_is_equal_and_opposite():
    case = gravity.validate_gravity_network(quadruple_tank_case())
    state = gravity._initial_state(case)
    rates, external, _, ports = gravity._rates(case, state, with_ports=True)
    assert np.allclose(rates.sum(axis=0), external, rtol=1e-14, atol=1e-18)
    out3 = next(p for p in ports if p["id"] == "out3")
    level3 = case["tanks"][2]["initial_level_m"]
    assert out3["volumetric_flow_m3_s"] == pytest.approx(7.1e-6 * math.sqrt(2 * 9.81 * level3), rel=1e-14)
    assert out3["target"] == "Tank1" and out3["source"] == "Tank3"


def test_steady_levels_match_closed_form_and_reject_cycles():
    case = quadruple_tank_case()
    levels = gravity.steady_levels(case)
    assert np.allclose([levels[f"Tank{i}"] for i in range(1, 5)], quadruple_tank_steady(case), rtol=1e-12)
    mixed = linear_cascade_case()
    mixed["outlets"].append({"id": "spill", "source": "Lower", "target": None, "law": "orifice",
                             "effective_area_m2": 1e-3})
    h = gravity.steady_levels(mixed)["Lower"]
    assert 1e-3 * math.sqrt(2 * 9.81 * h) + h / 400.0 == pytest.approx(4e-3, rel=1e-12)
    cyclic = linear_cascade_case()
    cyclic["outlets"][1]["target"] = "Upper"
    with pytest.raises(ValueError, match="ciclo"):
        gravity.steady_levels(cyclic)
    blind = linear_cascade_case()
    blind["outlets"] = blind["outlets"][:1]
    with pytest.raises(ValueError, match="no tiene descarga"):
        gravity.steady_levels(blind)


def test_cancellation_keeps_samples_and_never_reports_success():
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 40

    result = gravity.simulate_gravity_network(quadruple_tank_case(), cancel=cancel)
    assert result["summary"]["status"] == "cancelled"
    assert result["summary"]["stop_reason"] == "user_cancelled"
    assert not result["summary"]["success"]
    assert result["series"]
    json.dumps(result, allow_nan=False)


def test_evaluation_budget_is_enforced(monkeypatch):
    monkeypatch.setattr(gravity, "MAX_RHS_EVALUATIONS", 300)
    case = quadruple_tank_case()
    case["simulation"]["max_step_s"] = 3000.0
    result = gravity.simulate_gravity_network(case)
    assert result["summary"]["stop_reason"] == "evaluation_budget_exceeded"
    assert not result["summary"]["success"]


@pytest.mark.parametrize("method", ["BDF", "Radau"])
def test_mixing_event_on_source_conserves_and_tracks_exponential(method):
    case = mixing_case()
    case["simulation"]["method"] = method
    result = gravity.simulate_gravity_network(case)
    assert result["summary"]["success"]
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-9
    assert max(result["audit"]["max_relative_rate_residual"].values()) < 1e-12
    assert 0.0 <= result["audit"]["min_tracer_mass_fraction"] <= result["audit"]["max_tracer_mass_fraction"] <= 1.0 + 1e-9

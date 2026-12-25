"""Adaptador lienzo PFD → dynamic-network/v3 (tarea C3 del roadmap)."""
import copy

import numpy as np
import pytest

from dynamic_network import simulate_dynamic_network, validate_network
from dynamic_pfd_network import (PFDTranslationError, classify_block, compile_flowsheet_to_network,
                                 compile_solved_copy)
from dynamic_pfd_network_examples import linear_reference, synthetic_two_fluid_flowsheet, with_source_step
from flowsheet_model import Flowsheet


def _example(key):
    from export_examples import _headless_mocks
    _headless_mocks()
    import examples_registry
    return examples_registry.load_example(key)


@pytest.fixture(scope="module")
def synthetic():
    return compile_flowsheet_to_network(synthetic_two_fluid_flowsheet())


def test_example_hydraulic_translates_to_v3_and_starts_steady():
    fs = _example("hydraulic")
    before = fs.to_dict()
    compiled = compile_solved_copy(fs)
    assert fs.to_dict() == before, "el lienzo original no debe cambiar"
    network = compiled["network"]
    assert network["schema_version"] == "dynamic-network/v3"
    assert {n["id"]: n["inventory_mode"] for n in network["nodes"]} == {
        "P-101": "fixed", "E-101": "fixed", "T-101": "variable"}
    assert compiled["mapping"]["blocks"] == {"P-101": ["P-101"], "E-101": ["E-101"], "T-101": ["T-101"]}
    assert compiled["steady_state"]["max_abs_dT_dt_K_s"] < 1e-12
    result = simulate_dynamic_network(network)
    assert result["summary"]["status"] == "ok"
    first, last = result["series"][0]["nodes"], result["series"][-1]["nodes"]
    assert max(abs(last[k]["temperature_K"] - first[k]["temperature_K"]) for k in first) < 1e-9
    # El duty de la bomba del PFD no cierra con sus temperaturas: se avisa, no se oculta.
    assert any(w.startswith("P-101") for w in compiled["warnings"])


def test_vessel_inventory_comes_from_volume_and_assumed_fill():
    compiled = compile_solved_copy(_example("hydraulic"))
    tank = next(n for n in compiled["network"]["nodes"] if n["id"] == "T-101")
    rho = compiled["network"]["fluids"]["water"]["density_kg_m3"]
    assert tank["initial_mass_kg"] == pytest.approx(0.5 * rho * 45.0)
    by_target = {a["target"]: a for a in compiled["assumptions"]}
    assert by_target["nodes.T-101.volume_m3"]["provenance"] == "from_pfd"
    assert by_target["nodes.T-101.initial_mass_kg"]["provenance"] == "assumed_default"
    assert by_target["nodes.E-101.initial_mass_kg"]["provenance"] == "assumed_default"
    assert by_target["fluids.water.cp_J_kg_K"]["provenance"] == "from_pfd"


def test_two_fluid_exchanger_becomes_two_inventories_and_heat_link(synthetic):
    network = synthetic["network"]
    assert sorted(network["fluids"]) == ["toluene", "water"]
    assert synthetic["mapping"]["blocks"]["E-1"] == ["E-1_tubos", "E-1_coraza"]
    (link,) = network["heat_links"]
    assert (link["first"], link["second"]) == ("E-1_tubos", "E-1_coraza")
    nodes = {n["id"]: n for n in network["nodes"]}
    q = link["ua_W_K"] * (nodes["E-1_tubos"]["initial_temperature_K"] - nodes["E-1_coraza"]["initial_temperature_K"])
    fs = synthetic_two_fluid_flowsheet()
    assert q == pytest.approx(1000 * fs.blocks[3].duty, rel=1e-3)
    assert synthetic["steady_state"]["max_abs_dT_dt_K_s"] < 1e-12


def test_step_matches_independent_matrix_exponential(synthetic):
    network = synthetic["network"]
    source = next(s for s in network["sources"] if s["fluid"] == "toluene")
    t_event = 100.0
    result = simulate_dynamic_network(with_source_step(network, source["id"], source["temperature_K"] + 10, t_event))
    times = np.array([p["time_s"] for p in result["series"]])
    ref = linear_reference(network, np.clip(times - t_event, 0, None), source_step=(source["id"], source["temperature_K"] + 10))
    sim = np.array([[p["nodes"][i]["temperature_K"] for i in ref["ids"]] for p in result["series"]])
    assert np.max(np.abs(sim - ref["temperature_K"])) < 2e-4
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-9
    assert all(v["max_relative_mass_residual"] < 1e-9 for v in result["audit"]["by_fluid"].values())


@pytest.mark.parametrize("key, fragment", [("feed_effluent", "reactor"), ("distillation", "columna"),
                                           ("cw_natural", "torre de enfriamiento")])
def test_untranslatable_examples_are_rejected_with_reason(key, fragment):
    with pytest.raises(PFDTranslationError) as info:
        compile_solved_copy(_example(key))
    assert any(fragment in reason for reason in info.value.reasons)
    assert "no se puede traducir" in str(info.value)


def _mutated(mutate):
    d = copy.deepcopy(synthetic_two_fluid_flowsheet().to_dict())
    d["streams"] = {int(k): v for k, v in d["streams"].items()}
    d["blocks"] = {int(k): v for k, v in d["blocks"].items()}
    mutate(d)
    return Flowsheet.from_dict(d)


@pytest.mark.parametrize("mutate, fragment", [
    (lambda d: d["streams"][15].update(phase="vapor", vapor_fraction=1.0), "líquido incompresible"),
    (lambda d: d["streams"][11].update(composition={"toluene": 0.9, "water": 0.1}), "otra composición"),
    (lambda d: d["streams"][13].update(mass_flow=d["streams"][13]["mass_flow"] * 1.01), "resuelva el balance"),
    (lambda d: d["streams"][12].update(dst_port=""), "sin puertos tube/shell"),
    (lambda d: d["blocks"][1].update(S=0.0), "sin volumen"),
])
def test_synthetic_defects_are_rejected(mutate, fragment):
    with pytest.raises(PFDTranslationError) as info:
        compile_flowsheet_to_network(_mutated(mutate))
    assert any(fragment in reason for reason in info.value.reasons), info.value.reasons


def test_user_options_override_defaults_and_are_marked():
    compiled = compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(),
                                            options={"volume_m3": {"TK-1": 4.0}, "pass_through_residence_s": 2.0})
    nodes = {n["id"]: n for n in compiled["network"]["nodes"]}
    rho = compiled["network"]["fluids"]["toluene"]["density_kg_m3"]
    assert nodes["TK-1"]["initial_mass_kg"] == pytest.approx(0.5 * rho * 4.0)
    assert nodes["P-1"]["initial_mass_kg"] == pytest.approx(4.0)
    marks = {a["target"]: a["provenance"] for a in compiled["assumptions"]}
    assert marks["nodes.TK-1.volume_m3"] == "user"
    assert marks["nodes.P-1.initial_mass_kg"] == "user"
    with pytest.raises(ValueError, match="claves desconocidas"):
        compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(), options={"volumen": 1})


def test_network_is_valid_public_json_and_deterministic(synthetic):
    again = compile_flowsheet_to_network(synthetic_two_fluid_flowsheet())
    assert again["network"] == synthetic["network"]
    assert validate_network(copy.deepcopy(synthetic["network"])) == synthetic["network"]


def test_classify_block_covers_ascii_and_em_dash():
    from flowsheet_model import Block
    assert classify_block(Block(id=1, name="T", eq_type="Storage tank - cone roof", S=1))[0] == "vessel"
    assert classify_block(Block(id=1, name="T", eq_type="Storage tank — cone roof", S=1))[0] == "vessel"
    kind, reason = classify_block(Block(id=1, name="V", eq_type="Valve — relief", S=1))
    assert kind is None and "presión" in reason

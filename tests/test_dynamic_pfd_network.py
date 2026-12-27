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


def test_two_fluid_exchanger_becomes_distributed_component(synthetic):
    network = synthetic["network"]
    assert sorted(network["fluids"]) == ["toluene", "water"]
    assert synthetic["mapping"]["blocks"]["E-1"] == ["E-1"]
    assert network["heat_links"] == []
    (hx,) = network["heat_exchangers"]
    assert hx["fluid"] == {"hot": "toluene", "cold": "water"}
    assert hx["cells"] == 20 and hx["flow_arrangement"] == "counter_current"
    assert hx["geometry"]["hot_heat_area_m2"] == 20.0          # tamaño S del bloque (m²)
    edges = {e["id"]: e for e in network["edges"]}
    assert edges["S-tol-p"]["target"] == "E-1.hot_in" and edges["S-tol-f"]["source"] == "E-1.hot_out"
    assert edges["S-agua"]["target"] == "E-1.cold_in" and edges["S-agua-c"]["source"] == "E-1.cold_out"
    # El estacionario de las celdas reproduce las salidas del PFD.
    fs = synthetic_two_fluid_flowsheet()
    assert hx["initial"]["hot_temperature_K"][-1] == pytest.approx(fs.streams[13].temperature + 273.15, abs=1e-9)
    assert hx["initial"]["cold_temperature_K"][0] == pytest.approx(fs.streams[15].temperature + 273.15, abs=1e-9)
    report = synthetic["exchangers"]["E-1"]
    assert report["heat_W"] == pytest.approx(1000 * fs.blocks[3].duty, rel=1e-3)
    assert 0 < report["UA_W_K"] / report["UA_effectiveness_ntu_W_K"] - 1 < 0.05
    marks = {a["target"]: a["provenance"] for a in synthetic["assumptions"]}
    assert marks["heat_exchangers.E-1.geometry.heat_area_m2"] == "from_pfd"
    assert marks["heat_exchangers.E-1.flow_arrangement"] == "assumed_default"
    assert marks["heat_exchangers.E-1.UA_W_K"] == "from_pfd"
    assert marks["heat_exchangers.E-1.wall.thickness_m"] == "assumed_default"
    assert synthetic["steady_state"]["max_abs_dT_dt_K_s"] < 1e-9


def test_lumped_option_keeps_two_inventories_and_heat_link():
    compiled = compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(), options={"exchanger_model": "lumped"})
    network = compiled["network"]
    assert compiled["mapping"]["blocks"]["E-1"] == ["E-1_tubos", "E-1_coraza"]
    assert network["heat_exchangers"] == [] and network["simulation"]["atol"] == 1e-9
    (link,) = network["heat_links"]
    assert (link["first"], link["second"]) == ("E-1_tubos", "E-1_coraza")
    nodes = {n["id"]: n for n in network["nodes"]}
    q = link["ua_W_K"] * (nodes["E-1_tubos"]["initial_temperature_K"] - nodes["E-1_coraza"]["initial_temperature_K"])
    fs = synthetic_two_fluid_flowsheet()
    assert q == pytest.approx(1000 * fs.blocks[3].duty, rel=1e-3)
    assert compiled["steady_state"]["max_abs_dT_dt_K_s"] < 1e-12
    # Una sola celda por lado es el mismo modelo: mismo UA.
    one = compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(), options={"exchanger_cells": 1})
    assert one["exchangers"]["E-1"]["UA_W_K"] == pytest.approx(link["ua_W_K"], rel=1e-9)


def test_calibrated_ua_converges_to_effectiveness_ntu():
    gaps = []
    for cells in (8, 16, 32):
        report = compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(),
                                              options={"exchanger_cells": cells})["exchangers"]["E-1"]
        gaps.append(report["UA_W_K"] / report["UA_effectiveness_ntu_W_K"] - 1)
    assert gaps[0] > gaps[1] > gaps[2] > 0
    assert 1.8 < gaps[0] / gaps[1] < 2.2 and 1.8 < gaps[1] / gaps[2] < 2.2      # primer orden en 1/N


def test_co_current_and_closure_inventory_start_steady():
    co = compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(),
                                      options={"exchanger_flow_arrangement": {"E-1": "co_current"}})
    assert co["network"]["heat_exchangers"][0]["flow_arrangement"] == "co_current"
    assert {a["target"]: a["provenance"] for a in co["assumptions"]}["heat_exchangers.E-1.flow_arrangement"] == "user"
    assert co["steady_state"]["max_abs_dT_dt_K_s"] < 1e-9
    # Salida del agua 0,3 K sobre el cierre: los lados difieren con Cp constantes.
    closure = compile_flowsheet_to_network(_mutated(lambda d: d["streams"][15].update(
        temperature=d["streams"][15]["temperature"] + 0.3)))
    assert closure["mapping"]["blocks"]["E-1"] == ["E-1", "E-1_cierre"]
    assert any("E-1_cierre" in w for w in closure["warnings"])
    edges = {e["id"]: e for e in closure["network"]["edges"]}
    assert edges["S-tol-f"]["source"] == "E-1_cierre"
    assert edges["E-1_cierre_entrada"]["source"] == "E-1.hot_out"
    assert closure["steady_state"]["max_abs_dT_dt_K_s"] < 1e-9


def test_temperature_cross_is_rejected_for_the_arrangement():
    with pytest.raises(PFDTranslationError) as info:
        compile_flowsheet_to_network(_mutated(lambda d: d["streams"][15].update(temperature=60.0)),
                                     options={"exchanger_flow_arrangement": "co_current"})
    assert any("cruce de temperaturas" in r for r in info.value.reasons)
    with pytest.raises(ValueError, match="exchanger_model"):
        compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(), options={"exchanger_model": "x"})


def test_step_matches_independent_matrix_exponential(synthetic):
    network = synthetic["network"]
    source = next(s for s in network["sources"] if s["fluid"] == "toluene")
    t_event = 100.0
    result = simulate_dynamic_network(with_source_step(network, source["id"], source["temperature_K"] + 10, t_event))
    times = np.array([p["time_s"] for p in result["series"]])
    ref = linear_reference(network, np.clip(times - t_event, 0, None), source_step=(source["id"], source["temperature_K"] + 10))
    sim = np.array([[p["nodes"][i]["temperature_K"] for i in ref["ids"]] for p in result["series"]])
    assert np.max(np.abs(sim - ref["temperature_K"])) < 2e-4
    for side in ("hot", "cold", "wall"):
        cells = np.array([p["heat_exchangers"]["E-1"][side + "_temperature_K"] for p in result["series"]])
        assert np.max(np.abs(cells - ref["exchangers"]["E-1"][side])) < 2e-4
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


def test_distributed_exchanger_runs_with_default_atol_on_both_methods(synthetic):
    """C3e: el núcleo da a sus libros de auditoría un atol propio; ya no hace falta subir atol a 1e-4."""
    network = synthetic["network"]
    assert network["simulation"]["atol"] == 1e-9
    assert not any(a["target"] == "simulation.atol" for a in synthetic["assumptions"])
    for method in ("BDF", "Radau"):
        case = copy.deepcopy(network)
        case["simulation"]["method"] = method
        result = simulate_dynamic_network(case)
        assert result["summary"]["status"] == "ok", result["summary"]
        # Con el atol escalar BDF pasaba de 1e5 evaluaciones y Radau agotaba el presupuesto de 2e5.
        assert result["summary"]["rhs_evaluations"] < 5000
        first, last = result["series"][0]["nodes"], result["series"][-1]["nodes"]
        assert max(abs(last[k]["temperature_K"] - first[k]["temperature_K"]) for k in first) < 1e-6


def test_gate_reports_why_a_run_failed(monkeypatch):
    """C3e: si una corrida no termina en ok, el gate dice status, stop_reason y diagnóstico."""
    import dynamic_network
    import gate_dynamic_pfd_network as gate
    # Una muestra: la validación admite entonces un presupuesto de 12 evaluaciones,
    # que no alcanza ni para el primer paso con jacobiana.
    monkeypatch.setattr(dynamic_network, "MAX_RHS_EVALUATIONS", 12)
    case = {"synthetic_two_fluid": compile_flowsheet_to_network(synthetic_two_fluid_flowsheet(),
                                                                options={"samples": 1})}
    check = gate.steady_state_check(case)
    assert not check["passed"]
    run = check["runs"][0]
    assert run["solver"]["status"] == "error"
    assert run["solver"]["stop_reason"] == "evaluation_budget_exceeded"
    assert any("evaluation_budget_exceeded" in f and "synthetic_two_fluid" in f for f in check["failures"])

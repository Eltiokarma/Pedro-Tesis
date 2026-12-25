"""C7b: casos mínimos de la revisión independiente del código transitorio (parte 2).

Cada prueba reproduce un hallazgo de docs/REVISION_TRANSITORIO_C7.md (sección
parte 2) y fallaba en la base claude/zen-pasteur-83xy9y-base-c.
"""
import pytest

import dynamic_phase_network as pnw
import dynamic_phase_network_examples as pex
import dynamic_pressure_network as pn
import dynamic_pressure_network_examples as ex
import dynamic_reactor as dr


# --- H1: bomba parada como único camino de un caudal impuesto ---------------

def _v1_stopped_pump_case():
    case = ex.pressurized_drain_case()
    case["boundaries"].append(ex._boundary("Supply", 0.0))
    case["elements"] = [ex._flow("feed", "Supply", "J", 1e-3), ex._pump("P", "J", "Vessel", 20.0, 1e4, 0.0, 0.1),
                        ex._valve("FV", "Vessel", "Atm", 40.0, 0.5)]
    return case


def test_h1_v1_bomba_parada_no_une_nodos_y_el_caudal_impuesto_queda_sobredeterminado():
    # La bomba con speed_fraction = 0 siempre se bloquea (q = 0); antes contaba como
    # ley de carga en el diagnóstico, el caso pasaba y la corrida perdía 1e-3 m3/s.
    with pytest.raises(pn.SpecificationError, match="Sobredeterminado"):
        pn.validate_pressure_network(_v1_stopped_pump_case())


def test_h1_v1_parada_de_bomba_por_evento_tambien_se_detecta_al_validar():
    case = _v1_stopped_pump_case()
    case["elements"][1]["speed_fraction"] = 1.0
    case["events"] = [{"time_s": 10.0, "changes": {"elements": {"P": {"speed_fraction": 0.0}}}}]
    with pytest.raises(pn.SpecificationError, match="t = 10 s"):
        pn.validate_pressure_network(case)


def test_h1_v2_bomba_parada_no_une_nodos_y_el_caudal_impuesto_queda_sobredeterminado():
    case = pex.pumped_drum_case()
    case["elements"] = [pex._flow("feed", "feedwater", "discharge", 5.0),
                        pex._pump("P", "discharge", "drum.bottom", 900.0, 1.1835e7, speed=0.0),
                        case["elements"][2]]
    case["events"] = []
    with pytest.raises(pnw.SpecificationError, match="Sobredeterminado"):
        pnw.validate_phase_network(case)


# --- H2: isla sin referencia de presión con caudales impuestos balanceados ----

def _v1_isolated_island_case():
    # Una válvula cerrada aísla J1-J2; entra 1e-3 m3/s en J1 y sale 1e-3 m3/s de J2:
    # el diagnóstico la acepta (balancea) y la tubería J1-J2 debe llevar 1e-3 m3/s.
    case = ex.pressurized_drain_case()
    case["boundaries"].append(ex._boundary("Supply", 0.0, temperature=330.0))
    case["junctions"] += [ex._junction("J1", 0.0), ex._junction("J2", 0.0)]
    case["elements"] += [ex._valve("iso", "J", "J1", 40.0, 0.0), ex._flow("in", "Supply", "J1", 1e-3),
                         ex._pipe("link", "J1", "J2", k=1e4), ex._flow("out", "J2", "Atm", 1e-3)]
    case["simulation"]["duration_s"] = 50.0
    return case


def test_h2_v1_isla_sin_referencia_lleva_el_caudal_que_imponen_sus_balances():
    state = pn.network_state(_v1_isolated_island_case())
    assert state["converged"]
    assert state["flows_m3_s"]["link"] == pytest.approx(1e-3, rel=1e-12)
    assert state["max_junction_imbalance_m3_s"] <= 1e-15
    assert state["undetermined_heads"] == ["J1", "J2"]


def test_h2_v1_isla_sin_referencia_conserva_energia_en_la_corrida():
    result = pn.simulate_pressure_network(_v1_isolated_island_case())
    assert result["summary"]["success"], result["summary"]
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-10
    final = result["series"][-1]
    assert final["junctions"]["J2"]["temperature_K"] == pytest.approx(330.0, abs=1e-9)
    assert final["junctions"]["J1"]["head_m"] is None


def test_h2_v2_isla_sin_referencia_lleva_el_caudal_que_imponen_sus_balances():
    case = pex.pumped_drum_case()
    case["junctions"] += [{"id": "J1", "elevation_m": 0.0}, {"id": "J2", "elevation_m": 0.0}]
    case["elements"] += [pex._valve("iso", "discharge", "J1", 40.0, opening=0.0),
                         pex._flow("in", "feedwater", "J1", 2.0), pex._pipe("link", "J1", "J2", k=1e4),
                         pex._flow("out", "J2", "feedwater", 2.0)]
    case["events"] = []
    state = pnw.network_state(case)
    assert state["converged"]
    assert state["flows_kg_s"]["link"] == pytest.approx(2.0, rel=1e-12)
    assert state["max_junction_imbalance_kg_s"] <= 1e-12
    assert set(state["undetermined"]) == {"J1", "J2"}


def test_h2_solver_no_declara_convergencia_con_desbalance_en_union_sin_referencia():
    # Salvaguarda: si la especificación cambia sin pasar por la validación, el solver
    # algebraico ya no informa "converged" con un desbalance de 1e-3 m3/s.
    case = pn.validate_pressure_network(_v1_stopped_pump_case() | {"elements": [
        ex._flow("feed", "Supply", "J", 1e-3), ex._pump("P", "J", "Vessel", 20.0, 1e4, 1.0, 0.1),
        ex._valve("FV", "Vessel", "Atm", 40.0, 0.5)]})
    case["elements"][1]["speed_fraction"] = 0.0
    state = pn.solve_hydraulics(case, pn._initial_levels(case))
    assert not state["converged"]
    assert "sin referencia" in state["message"]


# --- H3: signo del flujo de energía informado en v1 bajo 273,15 K -------------

def test_h3_v1_flujo_de_energia_informado_conserva_su_signo_bajo_la_referencia():
    case = ex.pressurized_drain_case()
    case["simulation"].update(min_temperature_K=200.0, duration_s=20.0)
    case["tanks"][0]["initial_temperature_K"] = 260.0
    case["boundaries"][0]["temperature_K"] = 260.0
    result = pn.simulate_pressure_network(case)
    row = result["series"][1]
    cp = case["fluid"]["cp_J_kg_K"]
    for element in row["elements"].values():
        expected = element["mass_flow_kg_s"] * cp * (260.0 - pn.REFERENCE_TEMPERATURE_K)
        assert expected < 0
        assert element["energy_flow_W"] == pytest.approx(expected, rel=1e-9)


# --- H4: entradas de steady_states del reactor sin validar --------------------

@pytest.mark.parametrize("inputs", [
    {"flow_m3_s": -1e-4},
    {"feed_concentration_A_mol_m3": -5.0},
    {"feed_temperature_K": 1e4},
    {"coolant_temperature_K": float("nan")},
    {"flow_m3_s": "1"},
    {"external_heat_W": True},
])
def test_h4_reactor_steady_states_rechaza_entradas_fuera_de_dominio(inputs):
    with pytest.raises(ValueError):
        dr.steady_states(dr.default_case(), inputs=inputs)


def test_h4_reactor_steady_states_acepta_entradas_validas_como_antes():
    base = dr.steady_states(dr.default_case())
    same = dr.steady_states(dr.default_case(), inputs={"flow_m3_s": 1e-4})
    assert same["steady_states"] == base["steady_states"]

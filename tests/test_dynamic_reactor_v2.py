import copy
import json
from pathlib import Path

import numpy as np
import pytest

import dynamic_reactor as d1
import dynamic_reactor_v2 as d2
from dynamic_reactor_v2_examples import (bateman, element_balance_matrix, example_cases, van_de_vusse_case, vdv_jacobian,
                                         vdv_steady_states)

ROOT = Path(__file__).resolve().parents[1]


def _col(result, key):
    return np.array([p[key] for p in result["series"]])


def test_default_case_runs_with_closed_balances():
    result = d2.simulate_dynamic_reactor_v2(d2.default_case())
    assert result["summary"]["success"] and result["summary"]["stop_reason"] == "completed"
    audit = result["audit"]["max_relative_residual"]
    assert set(audit) >= {"moles_A", "element_C", "element_H", "energy_reactor", "energy_jacket", "energy_total"}
    assert max(audit.values()) < 1e-8
    assert result["metadata"]["jacket_mode"] == "dynamic"
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("mutate", [
    lambda c: c.update(extra=1),
    lambda c: c["reactor"].update(wall_mass_kg=1.),
    lambda c: c["species"].append({"id": "A", "elements": {"C": 4, "H": 8}}),
    lambda c: c["species"][0].update(elements={}),
    lambda c: c["reactions"][0]["stoichiometry"].update(Z=1.),
    lambda c: c["reactions"][0]["stoichiometry"].update(C=0.),
    lambda c: c["reactions"][0].update(stoichiometry={"A": -1.}),
    lambda c: c["reactions"][0]["orders"].update(A=.5),
    lambda c: c["reactions"][0]["orders"].update(A=0.),
    lambda c: c["reactions"][0]["stoichiometry"].update(B=2.),       # no conserva C ni H
    lambda c: c["reactions"].append(copy.deepcopy(c["reactions"][0])),
    lambda c: c["jacket"].update(mode="ideal"),
    lambda c: c["jacket"].pop("mass_kg"),
    lambda c: c["initial"].pop("jacket_temperature_K"),
    lambda c: c["inputs"].update(coolant_temperature_K=300.),
    lambda c: c["inputs"]["feed_concentrations_mol_m3"].pop("B"),
    lambda c: c["inputs"].update(coolant_flow_kg_s=-1.),
    lambda c: c["simulation"].update(method="LSODA"),
    lambda c: c["events"].append({"time_s": 10., "changes": {"feed_concentrations_mol_m3": {"Z": 1.}}}),
    lambda c: c["events"].append({"time_s": 10., "changes": {"feed_concentrations_mol_m3": {}}}),
    lambda c: c["events"].append({"time_s": 10., "changes": {"volume_m3": 1.}}),
    lambda c: c["events"].extend([{"time_s": 20., "changes": {"flow_m3_s": 0.}}, {"time_s": 10., "changes": {"flow_m3_s": 0.}}]),
    lambda c: c["reactions"][0].update(pre_exponential_factor_SI=1e300, activation_temperature_K=0.),
])
def test_invalid_cases_are_rejected(mutate):
    case = d2.default_case()
    mutate(case)
    with pytest.raises(ValueError):
        d2.validate_reactor_v2(case)


def test_prescribed_mode_rejects_dynamic_inputs():
    case = d2.upgrade_v1_case(d1.default_case())
    case["inputs"]["coolant_flow_kg_s"] = 1.
    with pytest.raises(ValueError):
        d2.validate_reactor_v2(case)


def test_input_is_not_mutated_and_hash_is_deterministic():
    case = d2.default_case()
    snapshot = copy.deepcopy(case)
    a = d2.simulate_dynamic_reactor_v2(case)
    assert case == snapshot
    b = d2.simulate_dynamic_reactor_v2(case)
    assert a["metadata"]["config_sha256"] == b["metadata"]["config_sha256"]
    case["reactions"][1]["heat_of_reaction_J_mol"] *= 1.001
    assert d2.simulate_dynamic_reactor_v2(case)["metadata"]["config_sha256"] != a["metadata"]["config_sha256"]


@pytest.mark.parametrize("name", ["seborg_cstr", "isothermal_first_order", "adiabatic_batch"])
def test_upgraded_v1_case_reproduces_v1(name):
    from dynamic_reactor_examples import example_cases as v1_cases
    case = v1_cases()[name + ".json"]
    a = d1.simulate_dynamic_reactor(case)
    b = d2.simulate_dynamic_reactor_v2(d2.upgrade_v1_case(case))
    assert np.array_equal(_col(a, "time_s"), _col(b, "time_s"))
    assert np.max(np.abs(_col(a, "temperature_K") - _col(b, "temperature_K"))) < 1e-8
    for s in "AB":
        assert np.max(np.abs(_col(a, f"concentration_{s}_mol_m3") - _col(b, f"concentration_{s}_mol_m3"))) < 1e-6


def test_physical_and_full_jacobians_match_finite_differences():
    case = van_de_vusse_case()
    c = d2.validate_reactor_v2(case)
    model = d2._Model(c)
    rng = np.random.default_rng(3)
    state = np.concatenate([[2000., 1000., 900., 300., 36000., 390., 385.], rng.uniform(0, 10, len(model.ledgers))])
    inputs = copy.deepcopy(c["inputs"])
    inputs["coolant_flow_kg_s"] = .02
    jac = model.full_jacobian(state, inputs)
    fd = np.zeros_like(jac)
    for k in range(model.n):
        h = 1e-6 * max(abs(state[k]), 1.)
        up, dn = state.copy(), state.copy()
        up[k] += h; dn[k] -= h
        fd[:, k] = (model.derivatives(up, inputs)[0] - model.derivatives(dn, inputs)[0]) / (2 * h)
    assert np.allclose(jac, fd, rtol=1e-6, atol=1e-9 * np.max(np.abs(jac)))
    reduced = d2.jacobian(case, state[:model.nphys], {"coolant_flow_kg_s": .02})
    hand = vdv_jacobian(case, [state[0], state[1], state[5], state[6]], {"coolant_flow_kg_s": .02})
    idx = [0, 1, 5, 6]
    assert np.allclose(reduced[np.ix_(idx, idx)], hand, rtol=1e-12, atol=1e-18)


def test_steady_state_matches_independent_reference():
    case = van_de_vusse_case()
    ref = vdv_steady_states(case)[0]
    api = d2.steady_state(case)
    assert api["converged"] and api["stability"] == "stable"
    for key, value in api["state"].items():
        assert abs(value - ref[key]) <= 1e-9 * max(abs(ref[key]), 1.)
    with pytest.raises(ValueError):
        d2.steady_state(case, guess=[1., 2.])
    with pytest.raises(ValueError):
        d2.steady_state(case, inputs={"volume_m3": 1.})


def test_series_batch_matches_bateman():
    case = example_cases()["series_batch.json"]
    result = d2.simulate_dynamic_reactor_v2(case)
    refs = bateman(case, _col(result, "time_s"))
    for s, ref in zip("ABC", refs):
        assert np.max(np.abs(_col(result, f"concentration_{s}_mol_m3") - ref)) < 1e-6 * 1000.


def test_feed_concentration_event_is_partial_and_right_continuous():
    case = d2.default_case()
    case["events"] = [{"time_s": 500., "changes": {"feed_concentrations_mol_m3": {"B": 200.}}}]
    result = d2.simulate_dynamic_reactor_v2(case)
    rows = [r for r in result["series"] if r["time_s"] == 500.]
    assert len(rows) == 1 and rows[0]["feed_concentration_B_mol_m3"] == 200. and rows[0]["feed_concentration_A_mol_m3"] == 1000.
    assert result["events"][0]["kind"] == "input_change" and result["summary"]["success"]


def test_jacket_temperature_limit_stops_with_diagnosis():
    case = d2.default_case()
    case["events"] = [{"time_s": 100., "changes": {"coolant_heat_W": -2e5}}]
    result = d2.simulate_dynamic_reactor_v2(case)
    assert result["summary"]["status"] == "limit" and result["summary"]["stop_reason"] == "jacket_temperature_low"
    assert result["events"][-1]["kind"] == "terminal_limit"
    assert result["summary"]["final_state"]["jacket_temperature_K"] == pytest.approx(250., abs=1e-6)
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-8


def test_cancellation_and_budget_are_not_success(monkeypatch):
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 20
    assert d2.simulate_dynamic_reactor_v2(d2.default_case(), cancel=cancel)["summary"]["status"] == "cancelled"
    monkeypatch.setattr(d2, "MAX_RHS_EVALUATIONS", 50)
    case = d2.default_case()
    case["simulation"].update(max_step_s=3000., output_interval_s=1000.)
    result = d2.simulate_dynamic_reactor_v2(case)
    assert result["summary"]["stop_reason"] == "evaluation_budget_exceeded" and not result["summary"]["success"]


def test_zero_order_solvent_is_reported_in_audit():
    case = van_de_vusse_case()
    assert case["reactions"][0]["orders"] == {"A": 1.}
    result = d2.simulate_dynamic_reactor_v2(case)
    assert set(result["audit"]["min_concentration_mol_m3"]) == {"A", "B", "C", "D", "W"}
    assert result["audit"]["min_concentration_mol_m3"]["W"] > 0


def test_examples_on_disk_match_generator_and_conserve_elements():
    for name, case in example_cases().items():
        on_disk = json.loads((ROOT / "data" / "reactor_examples_v2" / name).read_text(encoding="utf-8"))
        assert on_disk == case
        d2.validate_reactor_v2(on_disk)
        assert np.max(np.abs(element_balance_matrix(case)[3])) == 0.
    vdv = example_cases()["van_de_vusse_klatt_engell.json"]["provenance"]
    assert vdv["classification"] == "documented_adaptation" and "cotejo con la fuente primaria pendiente" in vdv["notes"]


def test_v1_module_is_unchanged_in_behaviour():
    assert d1.SCHEMA_VERSION == "dynamic-reactor/v1"
    with pytest.raises(ValueError):
        d1.validate_reactor(d2.default_case())
    with pytest.raises(ValueError):
        d2.validate_reactor_v2(d1.default_case())

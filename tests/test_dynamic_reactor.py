import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest

import dynamic_reactor as dr
from dynamic_reactor_examples import example_cases, isothermal_reference, reference_steady_states, steady_residual

ROOT = Path(__file__).resolve().parents[1]


def _case(name):
    return example_cases()[name + ".json"]


def test_default_case_runs_with_closed_balances():
    result = dr.simulate_dynamic_reactor(dr.default_case())
    assert result["summary"]["success"] and result["summary"]["stop_reason"] == "completed"
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-8
    assert result["metadata"]["simulation_data_kind"] == "synthetic"
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("mutate", [
    lambda c: c.update(extra=1),
    lambda c: c["reactor"].update(wall_mass_kg=1.),
    lambda c: c["kinetics"].pop("order"),
    lambda c: c["inputs"].update(pressure_Pa=1e5),
    lambda c: c["simulation"].update(solver="LSODA"),
    lambda c: c["provenance"].update(author="x"),
    lambda c: c["events"].append({"time_s": 10., "changes": {"volume_m3": 1.}}),
    lambda c: c["events"].append({"time_s": 10., "changes": {"flow_m3_s": 0.}, "note": "x"}),
])
def test_unknown_or_missing_fields_are_rejected(mutate):
    case = dr.default_case()
    mutate(case)
    with pytest.raises(ValueError):
        dr.validate_reactor(case)


@pytest.mark.parametrize("section,key,value", [
    ("reactor", "volume_m3", float("nan")), ("reactor", "density_kg_m3", float("inf")),
    ("kinetics", "pre_exponential_factor_SI", float("-inf")), ("initial", "temperature_K", float("nan")),
    ("inputs", "external_heat_W", float("inf")), ("reactor", "volume_m3", True), ("reactor", "volume_m3", "1"),
    ("reactor", "volume_m3", 0.), ("reactor", "ua_W_K", -1.), ("kinetics", "order", .5), ("kinetics", "order", 3.5),
    ("kinetics", "activation_temperature_K", -1.), ("initial", "concentration_A_mol_m3", -1.),
    ("initial", "temperature_K", 250.), ("initial", "temperature_K", 460.), ("inputs", "flow_m3_s", -1e-3),
    ("inputs", "feed_temperature_K", 200.), ("inputs", "coolant_temperature_K", 500.),
    ("simulation", "method", "RK45"), ("simulation", "rtol", 1.), ("simulation", "atol", 0.),
    ("simulation", "min_temperature_K", 460.), ("simulation", "output_interval_s", 1e-6),
    ("provenance", "classification", "measured"), ("provenance", "notes", " "),
])
def test_non_finite_and_out_of_domain_values_are_rejected(section, key, value):
    case = dr.default_case()
    case[section][key] = value
    with pytest.raises(ValueError):
        dr.validate_reactor(case)


@pytest.mark.parametrize("events", [
    [{"time_s": 10., "changes": {}}],
    [{"time_s": 0., "changes": {"flow_m3_s": 0.}}],
    [{"time_s": 5000., "changes": {"flow_m3_s": 0.}}],
    [{"time_s": 20., "changes": {"flow_m3_s": 0.}}, {"time_s": 20., "changes": {"flow_m3_s": 1e-4}}],
    [{"time_s": 20., "changes": {"flow_m3_s": 0.}}, {"time_s": 10., "changes": {"flow_m3_s": 1e-4}}],
    [{"time_s": 20., "changes": {"coolant_temperature_K": float("nan")}}],
])
def test_invalid_events_are_rejected(events):
    case = dr.default_case()
    case["events"] = events
    with pytest.raises(ValueError):
        dr.validate_reactor(case)


def test_huge_rate_bound_is_an_input_error():
    case = dr.default_case()
    case["kinetics"].update(pre_exponential_factor_SI=1e300, activation_temperature_K=0., order=3.)
    with pytest.raises(ValueError):
        dr.validate_reactor(case)


def test_config_hash_is_deterministic_and_sensitive():
    case = dr.default_case()
    first = dr.simulate_dynamic_reactor(case)["metadata"]["config_sha256"]
    reordered = json.loads(json.dumps(case, sort_keys=True))
    assert dr.simulate_dynamic_reactor(reordered)["metadata"]["config_sha256"] == first
    changed = copy.deepcopy(case)
    changed["inputs"]["coolant_temperature_K"] = 301.
    assert dr.simulate_dynamic_reactor(changed)["metadata"]["config_sha256"] != first
    assert len(first) == 64


def test_input_does_not_get_mutated():
    case = dr.default_case()
    before = json.dumps(case, sort_keys=True)
    dr.simulate_dynamic_reactor(case)
    assert json.dumps(case, sort_keys=True) == before


def test_event_applies_at_exact_instant_and_is_right_continuous():
    case = _case("isothermal_first_order")
    case["simulation"].update(output_interval_s=100.)
    case["events"] = [{"time_s": 1234.5, "changes": {"feed_concentration_A_mol_m3": 400.}}]
    result = dr.simulate_dynamic_reactor(case)
    assert result["summary"]["success"]
    times = [p["time_s"] for p in result["series"]]
    i = times.index(1234.5)
    assert result["series"][i]["feed_concentration_A_mol_m3"] == 400.
    assert result["series"][i - 1]["feed_concentration_A_mol_m3"] == 1000.
    assert result["events"] == [{"time_s": 1234.5, "kind": "input_change", "changes": {"feed_concentration_A_mol_m3": 400.}}]
    # Referencia cerrada por tramos: el estado en el evento es la condición inicial del segundo tramo.
    c_event = float(isothermal_reference(case, [1234.5])[0])
    second = copy.deepcopy(case)
    second["inputs"]["feed_concentration_A_mol_m3"] = 400.
    second["initial"]["concentration_A_mol_m3"] = c_event
    for point in result["series"][i:]:
        expected = float(isothermal_reference(second, [point["time_s"] - 1234.5])[0])
        assert abs(point["concentration_A_mol_m3"] - expected) < 1e-6 * 1000.
    assert abs(result["series"][i]["concentration_A_mol_m3"] - c_event) < 1e-6 * 1000.


def test_upper_temperature_limit_stops_with_diagnosis_and_no_clipping():
    case = _case("adiabatic_batch")
    case["simulation"]["max_temperature_K"] = 310.
    result = dr.simulate_dynamic_reactor(case)
    summary = result["summary"]
    assert not summary["success"] and summary["status"] == "limit" and summary["stop_reason"] == "temperature_high"
    assert summary["final_time_s"] < case["simulation"]["duration_s"]
    final = result["series"][-1]["temperature_K"]
    assert abs(final - 310.) < 1e-6
    assert max(p["temperature_K"] for p in result["series"]) <= 310. + 1e-6
    assert result["events"][-1]["kind"] == "terminal_limit" and result["events"][-1]["limit_K"] == 310.
    assert any("límite" in d for d in result["diagnostics"])
    # Invariante adiabático también en el instante de parada: el estado no se recortó.
    beta = 1e5 / (1000. * 4000.)
    point = result["series"][-1]
    assert abs(point["temperature_K"] - 300. - beta * (1000. - point["concentration_A_mol_m3"])) < 1e-9


def test_lower_temperature_limit_stops_with_diagnosis():
    case = dr.default_case()
    case["inputs"]["external_heat_W"] = -2e5
    case["simulation"]["min_temperature_K"] = 280.
    result = dr.simulate_dynamic_reactor(case)
    assert result["summary"]["status"] == "limit" and result["summary"]["stop_reason"] == "temperature_low"
    assert abs(result["series"][-1]["temperature_K"] - 280.) < 1e-6
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-8


def test_cancellation_is_not_success():
    result = dr.simulate_dynamic_reactor(dr.default_case(), cancel=lambda: True)
    assert not result["summary"]["success"]
    assert result["summary"]["status"] == "cancelled" and result["summary"]["stop_reason"] == "user_cancelled"
    calls = {"n": 0}

    def later():
        calls["n"] += 1
        return calls["n"] > 50
    result = dr.simulate_dynamic_reactor(dr.default_case(), cancel=later)
    assert result["summary"]["status"] == "cancelled" and result["summary"]["final_time_s"] < 3000.


def test_evaluation_budget_is_reported(monkeypatch):
    monkeypatch.setattr(dr, "MAX_RHS_EVALUATIONS", 30)
    case = dr.default_case()
    case["simulation"]["max_step_s"] = 1000.
    result = dr.simulate_dynamic_reactor(case)
    assert not result["summary"]["success"] and result["summary"]["stop_reason"] == "evaluation_budget_exceeded"


def test_zero_flow_is_a_closed_batch():
    case = dr.default_case()
    case["inputs"]["flow_m3_s"] = 0.
    case["initial"].update(concentration_A_mol_m3=800., concentration_B_mol_m3=100.)
    result = dr.simulate_dynamic_reactor(case)
    assert result["summary"]["success"]
    for point in result["series"]:
        assert abs(point["concentration_A_mol_m3"] + point["concentration_B_mol_m3"] - 900.) < 1e-6
        assert point["moles_A_in_mol"] == point["moles_A_out_mol"] == point["enthalpy_in_J"] == 0.
    assert result["series"][-1]["extent_mol"] > 0
    with pytest.raises(ValueError):
        dr.steady_states(_case("adiabatic_batch"))


def test_flow_step_to_zero_and_back_keeps_ledgers_closed():
    case = dr.default_case()
    case["events"] = [{"time_s": 500., "changes": {"flow_m3_s": 0.}},
                      {"time_s": 1500., "changes": {"flow_m3_s": 2e-4, "external_heat_W": 1000.}}]
    result = dr.simulate_dynamic_reactor(case)
    assert result["summary"]["success"]
    assert max(result["audit"]["max_relative_residual"].values()) < 1e-8
    assert [e["time_s"] for e in result["events"]] == [500., 1500.]


@pytest.mark.parametrize("order", [1., 1.5, 2., 3.])
def test_reaction_orders_converge_to_algebraic_steady_state(order):
    case = dr.default_case()
    case["kinetics"]["order"] = order
    case["kinetics"]["pre_exponential_factor_SI"] = 1e6 / 1000. ** (order - 1)
    case["simulation"]["duration_s"] = 20000.
    case["simulation"].update(output_interval_s=100., max_step_s=100.)
    roots = dr.steady_states(case)["steady_states"]
    assert len(roots) == 1 and roots[0]["stability"] == "stable"
    result = dr.simulate_dynamic_reactor(case)
    final = result["summary"]["final_state"]
    assert abs(final["temperature_K"] - roots[0]["temperature_K"]) < 2e-4
    assert abs(final["concentration_A_mol_m3"] - roots[0]["concentration_A_mol_m3"]) < 1e-3
    residual = steady_residual(case, roots[0]["concentration_A_mol_m3"], roots[0]["concentration_B_mol_m3"], roots[0]["temperature_K"])
    assert max(residual.values()) < 1e-9


def test_steady_states_match_independent_reference_and_jacobian():
    case = _case("seborg_cstr")
    api = dr.steady_states(case, temperature_range_K=(300., 450.))
    ref = reference_steady_states(case)
    assert [s["type"] for s in api["steady_states"]] == ["focus", "saddle", "focus"]
    assert [s["stability"] for s in api["steady_states"]] == ["stable", "unstable", "unstable"]
    for a, r in zip(api["steady_states"], ref):
        assert abs(a["temperature_K"] - r["temperature_K"]) < 1e-8
        assert np.allclose(sorted(e[0] for e in a["eigenvalues_1_s"]), sorted(e[0] for e in r["eigenvalues_1_s"]), rtol=1e-9)
    mid = api["steady_states"][1]
    assert math.isclose(mid["trace_1_s"] * 60., 2.38, abs_tol=.01) and mid["determinant_1_s2"] < 0
    assert len(api["metadata"]["config_sha256"]) == 64
    with pytest.raises(ValueError):
        dr.steady_states(case, inputs={"volume_m3": 1.})


def test_analytic_jacobian_matches_finite_differences():
    case = dr.validate_reactor(_case("seborg_cstr"))
    state = np.array([400., 600., 355., *[0.] * len(dr.LEDGERS)])
    jac = dr._full_jacobian(case, state, case["inputs"])
    for j in range(3):
        h = 1e-6 * max(1., abs(state[j]))
        up, down = state.copy(), state.copy()
        up[j] += h; down[j] -= h
        fd = (dr._derivatives(case, up, case["inputs"])[0] - dr._derivatives(case, down, case["inputs"])[0]) / (2 * h)
        assert np.allclose(jac[:, j], fd, rtol=1e-6, atol=1e-9 * max(1., np.max(np.abs(fd))))


def test_examples_on_disk_match_generator():
    for name, case in example_cases().items():
        on_disk = json.loads((ROOT / "data" / "reactor_examples" / name).read_text(encoding="utf-8"))
        assert on_disk == case
        dr.validate_reactor(on_disk)
    assert "cotejo con la fuente primaria pendiente" in example_cases()["seborg_cstr.json"]["provenance"]["notes"]
    assert example_cases()["seborg_cstr.json"]["provenance"]["classification"] == "documented_adaptation"

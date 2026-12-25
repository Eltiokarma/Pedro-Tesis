import json
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.integrate import solve_ivp

import dynamic_heat_exchanger_two_stream as ts
from dynamic_heat_exchanger import _coefficients, simulate_heat_exchanger, validate_heat_exchanger

ROOT = Path(__file__).resolve().parents[1]
NAMES = list(ts.CASE_SPECS)


def _shooting(s, p, stepped):
    """Transformadas de salida integrando el sistema completo 3x3 en x (pared incluida como estado algebraico)."""
    length = p["length_m"]
    gh, gc = p["hot_conductance_W_K"] / length, p["cold_conductance_W_K"] / length
    ch, cc = p["hot_fluid_capacity_J_K"] / length, p["cold_fluid_capacity_J_K"] / length
    cw = p["wall_capacity_J_K"] / length
    wh, wc = p["hot_flow_capacity_W_K"], p["cold_flow_capacity_W_K"]
    direction = -1. if p["counter"] else 1.

    def rhs(x, y):
        th, tc = y
        tw = (gh * th + gc * tc) / (s * cw + gh + gc)      # s c_w T_w = g_h(T_h - T_w) + g_c(T_c - T_w)
        return [(gh * (tw - th) - s * ch * th) / wh, direction * (gc * (tw - tc) - s * cc * tc) / wc]

    def shoot(y0):
        sol = solve_ivp(rhs, (0., length), np.asarray(y0, dtype=complex), rtol=1e-12, atol=1e-14, method="DOP853")
        return sol.y[:, -1]
    hot_in = 1. / s if stepped == "hot" else 0.
    cold_in = 1. / s if stepped == "cold" else 0.
    if not p["counter"]:
        end = shoot([hot_in, cold_in])
        return end[0], end[1]
    # Contracorriente: T_c(0) desconocido; el problema es lineal, dos disparos bastan.
    e0, e1 = shoot([hot_in, 0.]), shoot([hot_in, 1.])
    tc0 = (cold_in - e0[1]) / (e1[1] - e0[1])
    return e0[0] + tc0 * (e1[0] - e0[0]), tc0


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("romie", [False, True])
@pytest.mark.parametrize("s", [1e-3, .05 + .02j, .3 - .4j, 4. + 30.j])
def test_laplace_transform_matches_direct_shooting(name, romie, s):
    case = ts.two_stream_case(name, 16)
    p = ts.continuum_parameters(case, romie_limit=romie)
    side = ts.stepped_side(case)
    hot, cold, _ = ts.laplace_outlets(np.array([s]), p, side)
    hot_ref, cold_ref = _shooting(complex(s), p, side)
    scale = 1. / abs(s)
    assert abs(hot[0] - hot_ref) < 1e-8 * scale
    assert abs(cold[0] - cold_ref) < 1e-8 * scale


@pytest.mark.parametrize("name", NAMES)
def test_final_and_initial_value_theorems(name):
    case = ts.two_stream_case(name, 16)
    side = ts.stepped_side(case)
    steady = ts.steady_outlets(case)
    small = np.array([1e-9 + 0j])
    hot, cold, _ = ts.laplace_outlets(small, ts.continuum_parameters(case), side)
    assert (small * hot)[0].real == pytest.approx(steady["theta_hot_outlet"], abs=1e-6)
    assert (small * cold)[0].real == pytest.approx(steady["theta_cold_outlet"], abs=1e-6)
    # Límite de Romie: s F(s) -> salto inicial cuando s -> infinito (pared aún en T0).
    big = np.array([1e9 + 0j])
    hot, cold, _ = ts.laplace_outlets(big, ts.continuum_parameters(case, romie_limit=True), side)
    jumps = ts.initial_jumps_romie(case)
    assert (big * hot)[0].real == pytest.approx(jumps["theta_hot_outlet"], abs=1e-6)
    assert (big * cold)[0].real == pytest.approx(jumps["theta_cold_outlet"], abs=1e-6)


def test_inversion_algorithms_on_known_transform():
    times = np.array([.1, 1., 5., 20.])
    exact = 1. - np.exp(-times) * (1. + times)          # L^-1 {1 / (s (s + 1)^2)}
    for invert in (ts._talbot, ts._euler):
        (value,) = invert(lambda s: (1. / (s * (s + 1.) ** 2),), times)
        assert np.max(np.abs(value - exact)) < 1e-9


@pytest.mark.parametrize("name", NAMES)
def test_reference_bounds_and_monotone_approach(name):
    case = ts.two_stream_case(name, 16)
    times = np.linspace(2.5, case["simulation"]["duration_s"], 200)
    ref = ts.outlet_reference(case, times)
    steady = ts.steady_outlets(case)
    for key in ("theta_hot_outlet", "theta_cold_outlet"):
        assert np.all((ref[key] > -1e-9) & (ref[key] < 1. + 1e-9))
        assert np.all(np.diff(ref[key]) > -1e-9)        # respuesta a un escalón: no decrece
        assert ref[key][-1] == pytest.approx(steady[key], abs=1e-6)
    energy = ref["external_energy_J_per_K"]
    assert np.all(np.diff(energy) > -1e-9 * energy[-1])   # crece hasta el estacionario (ruido de inversión)


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("cells", [1, 16, 128])
def test_cases_validate_and_match_production_coefficients(name, cells):
    case = ts.two_stream_case(name, cells)
    validate_heat_exchanger(case)
    p = ts.continuum_parameters(case)
    capacities, gh, gc, _, _ = _coefficients(case)
    assert gh * cells == pytest.approx(p["hot_conductance_W_K"], rel=1e-13)
    assert gc * cells == pytest.approx(p["cold_conductance_W_K"], rel=1e-13)
    assert capacities[0] * cells == pytest.approx(p["hot_fluid_capacity_J_K"], rel=1e-13)
    assert capacities[cells] * cells == pytest.approx(p["cold_fluid_capacity_J_K"], rel=1e-13)
    assert capacities[2 * cells] * cells == pytest.approx(p["wall_capacity_J_K"], rel=1e-13)
    spec = ts.CASE_SPECS[name]
    assert p["hot_conductance_W_K"] == pytest.approx(spec["hot_conductance_W_K"], rel=1e-12)
    assert p["cold_conductance_W_K"] == pytest.approx(spec["cold_conductance_W_K"], rel=1e-12)
    groups = ts.dimensionless_groups(case)
    assert groups["fluid_over_wall_capacity_hot"] == pytest.approx(1e-4)
    assert groups["wall_time_constant_s"] == pytest.approx(200.)


def test_invalid_reference_requests():
    case = ts.two_stream_case("counter_balanced", 8)
    with pytest.raises(ValueError):
        ts.outlet_reference(case, np.array([0., 1.]))
    both = ts.copy_case(case)
    both["inputs"]["cold_inlet_temperature_K"] = 310.
    with pytest.raises(ValueError):
        ts.stepped_side(both)
    evented = ts.copy_case(case)
    evented["events"] = [{"time_s": 10., "changes": {"hot_flow_kg_s": .1}}]
    with pytest.raises(ValueError):
        ts.stepped_side(evented)
    uneven = ts.copy_case(case)
    uneven["initial"]["wall_temperature_K"] = 301.
    with pytest.raises(ValueError):
        ts.uniform_initial(uneven)
    no_film = ts.copy_case(case)
    no_film["heat_transfer"]["cold_h_W_m2_K"] = 0.
    with pytest.raises(ValueError):
        ts.continuum_parameters(no_film)
    with pytest.raises(KeyError):
        ts.two_stream_case("inexistente", 8)


def test_reference_does_not_use_production_rhs():
    source = Path(ts.__file__).read_text(encoding="utf-8")
    for name in ("_rates", "simulate_heat_exchanger", "solve_ivp", "validate_heat_exchanger", "_coefficients"):
        assert name not in source


def test_examples_on_disk_equal_generator():
    folder = ROOT / "data" / "two_stream_examples"
    generated = ts.example_cases()
    assert sorted(p.name for p in folder.glob("*.json")) == sorted(generated)
    for name, case in generated.items():
        text = (folder / name).read_text(encoding="utf-8")
        assert json.loads(text) == case
        assert text == json.dumps(case, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        assert case["provenance"]["classification"] == "analytical_limit"
        assert "cotejo con la fuente primaria pendiente" in case["provenance"]["notes"]
        assert "no es una reproducción publicada completa" in case["provenance"]["notes"]


def test_coarse_production_run_tracks_reference():
    case = ts.two_stream_case("counter_unbalanced_cold_step", 16)
    result = simulate_heat_exchanger(case)
    assert result["summary"]["success"]
    out = ts.dimensionless_outlets(result)
    assert out["step_amplitude_K"] == -40.
    ref = ts.outlet_reference(case, out["time_s"][1::50])
    for key in ("theta_hot_outlet", "theta_cold_outlet"):
        # Malla gruesa: error de primer orden acotado, no exactitud.
        assert np.max(np.abs(out[key][1::50] - ref[key])) < .03
    assert out["theta_hot_outlet"][0] == out["theta_cold_outlet"][0] == 0.
    assert math.isclose(out["time_over_wall_constant"][-1], 12.5)

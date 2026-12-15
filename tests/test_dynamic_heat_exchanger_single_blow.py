import json
import math
from pathlib import Path

import numpy as np
import pytest
from scipy.special import i0e

import dynamic_heat_exchanger_single_blow as sb
from dynamic_heat_exchanger import _coefficients, simulate_heat_exchanger, validate_heat_exchanger

ROOT = Path(__file__).resolve().parents[1]
POINTS = [(.5, .5), (1., 3.), (2., 2.), (3., 1.), (8., 6.), (8., 12.), (5., 20.)]


@pytest.mark.parametrize("xi", [.1, 2., 8.])
def test_front_and_long_time_limits(xi):
    assert sb.schumann_fluid(xi, 0.) == pytest.approx(math.exp(-xi), abs=1e-13)
    assert sb.schumann_wall(xi, 0.) == pytest.approx(0., abs=1e-13)
    assert sb.schumann_fluid(xi, -1e-3) == sb.schumann_wall(xi, -1e-3) == 0.
    assert sb.schumann_fluid(xi, 400.) == pytest.approx(1., abs=1e-10)
    assert sb.schumann_wall(xi, 400.) == pytest.approx(1., abs=1e-10)


def test_inlet_boundary():
    for tau in (0., .5, 4.):
        assert sb.schumann_fluid(0., tau) == pytest.approx(1., abs=1e-14)
        assert sb.schumann_wall(0., tau) == pytest.approx(1 - math.exp(-tau), abs=1e-12)


@pytest.mark.parametrize("xi,tau", POINTS)
def test_both_pdes_residual_by_finite_differences(xi, tau):
    h = 1e-4
    fluid_x = (sb.schumann_fluid(xi + h, tau) - sb.schumann_fluid(xi - h, tau)) / (2 * h)
    wall_t = (sb.schumann_wall(xi, tau + h) - sb.schumann_wall(xi, tau - h)) / (2 * h)
    difference = sb.schumann_fluid(xi, tau) - sb.schumann_wall(xi, tau)
    assert abs(fluid_x + difference) < 1e-6   # d(theta_f)/d(xi) = theta_w - theta_f
    assert abs(wall_t - difference) < 1e-6    # d(theta_w)/d(tau) = theta_f - theta_w


@pytest.mark.parametrize("xi,tau", POINTS)
def test_alternative_quadrature_and_bessel_series(xi, tau):
    fluid, wall = sb.schumann_fluid(xi, tau), sb.schumann_wall(xi, tau)
    assert sb.schumann_fluid_tau_quadrature(xi, tau) == pytest.approx(fluid, abs=1e-11)
    assert sb.schumann_wall_series(xi, tau) == pytest.approx(wall, abs=1e-11)


@pytest.mark.parametrize("xi", [.5, 2., 8., 20.])
def test_diagonal_identity(xi):
    # J(x, y) + J(y, x) = 1 + e^-(x+y) I0(2 sqrt(xy))  =>  theta_f(xi, xi) = (1 + e^-2xi I0(2xi)) / 2.
    assert sb.schumann_fluid(xi, xi) == pytest.approx(.5 * (1 + i0e(2 * xi)), abs=1e-12)


def test_monotone_and_ordered():
    taus = np.linspace(0, 30, 61)
    for xi in (2., 8.):
        fluid = np.array([sb.schumann_fluid(xi, t) for t in taus])
        wall = np.array([sb.schumann_wall(xi, t) for t in taus])
        assert np.all(np.diff(fluid) > 0) and np.all(np.diff(wall) > 0)
        assert np.all(wall <= fluid + 1e-15) and np.all((0 <= wall) & (fluid <= 1 + 1e-15))
    xis = np.linspace(0, 10, 41)
    fluid = np.array([sb.schumann_fluid(x, 5.) for x in xis])
    assert np.all(np.diff(fluid) < 0)


def test_invalid_reference_arguments():
    with pytest.raises(ValueError):
        sb.schumann_fluid(-1., 1.)
    with pytest.raises(ValueError):
        sb.schumann_fluid(1., math.nan)
    with pytest.raises(ValueError):
        sb.single_blow_case(0., 2., 16)
    with pytest.raises(ValueError):
        sb.single_blow_case(500., 2., 16)


def test_reference_does_not_use_production_rhs():
    source = Path(sb.__file__).read_text(encoding="utf-8")
    for name in ("_rates", "simulate_heat_exchanger", "solve_ivp", "validate_heat_exchanger"):
        assert name not in source


@pytest.mark.parametrize("ntu,ratio,cells", [(2., 2., 16), (8., 2., 128), (4., .5, 1), (1., 10., 64)])
def test_cases_validate_and_match_requested_parameters(ntu, ratio, cells):
    case = sb.single_blow_case(ntu, ratio, cells)
    validate_heat_exchanger(case)
    p = sb.correspondence(case)
    capacities, gh, gc, mass_h, _ = _coefficients(case)
    # Inventario de fluido en tránsito: rho A L cp repartido entre N celdas.
    assert capacities[0] * cells == pytest.approx(p["fluid_capacity_J_K"], rel=1e-14)
    assert capacities[2 * cells] * cells == pytest.approx(p["wall_capacity_J_K"], rel=1e-14)
    assert mass_h / case["inputs"]["hot_flow_kg_s"] == pytest.approx(p["residence_time_s"], rel=1e-14)
    assert p["ntu"] == pytest.approx(ntu, rel=1e-12)
    assert p["capacity_ratio"] == pytest.approx(ratio, rel=1e-12)
    assert gc == 0. and gh * cells == p["conductance_W_K"]
    xi, tau = sb.reduced_coordinates(case, p["length_m"], p["residence_time_s"])
    assert xi == pytest.approx(ntu) and tau == pytest.approx(0., abs=1e-12)


def test_examples_on_disk_equal_generator():
    folder = ROOT / "data" / "single_blow_examples"
    generated = sb.example_cases()
    assert sorted(p.name for p in folder.glob("*.json")) == sorted(generated)
    for name, case in generated.items():
        text = (folder / name).read_text(encoding="utf-8")
        assert json.loads(text) == case
        assert text == json.dumps(case, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        assert case["provenance"]["classification"] == "published_reproduction"
        assert "cotejo con la fuente primaria pendiente" in case["provenance"]["notes"]


def test_cold_side_inert_and_outlet_tracks_reference():
    case = sb.single_blow_case(8., 2., 16)
    result = simulate_heat_exchanger(case)
    assert result["summary"]["success"]
    cold = np.array([row["cold_temperature_K"] for row in result["series"]])
    assert np.max(np.abs(cold - 300.)) < 1e-9
    assert all(row["cold_to_wall_heat_W"] == 0. for row in result["series"])
    out = sb.dimensionless_outlet(result)
    fluid, wall = sb.continuum_outlet(case, out["time_s"][::40])
    # Malla gruesa: error de primer orden acotado, no exactitud.
    assert np.max(np.abs(out["theta_fluid"][::40] - fluid)) < .08
    assert np.max(np.abs(out["theta_wall"][::40] - wall)) < .08
    assert out["theta_fluid"][-1] > .99 and out["theta_fluid"][0] == 0.

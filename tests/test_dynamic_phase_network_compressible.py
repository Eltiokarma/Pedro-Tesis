"""Vapor compresible por válvulas en la red v2 (C5d): ley de IEC 60534-2-1, gamma de IF97 y gate."""
import copy

import pytest

import dynamic_phase_network as pn
import dynamic_phase_network_examples as ex
import gate_dynamic_phase_network_compressible as gate
import steam_tables as st


@pytest.mark.parametrize("check", [gate.check_iec_example, gate.check_law_limits, gate.check_gamma_if97,
                                   gate.check_small_x_network, gate.check_choked_vent,
                                   gate.check_series_with_junction, gate.check_default_unchanged_and_rejections])
def test_gate_check_passes(check):
    result = check()
    assert result["passed"], result["name"]


def test_iec_example_is_not_presented_as_published():
    result = gate.check_iec_example()
    assert result["classification"] != "published_reproduction"
    assert "cotejo pendiente" in result["source_status"]
    assert "cotejo pendiente" in ex.choked_vent_case()["provenance"]["source"]


def test_expansion_factor_and_choke():
    terms = pn.expansion_terms(0.3, 1.4, 0.6)
    assert terms["Y"] == pytest.approx(1 - 0.3 / 1.8) and not terms["choked"]
    choked = pn.expansion_terms(0.9, 1.4, 0.6)
    assert choked["choked"] and choked["Y"] == pytest.approx(2 / 3) and choked["dphi_dx"] == 0.0
    assert choked["phi"] == pytest.approx(4 / 9 * 0.6)


def test_drive_derivatives_match_finite_differences():
    for drop in (2e5, -2e5, 9e5, -9e5):
        _, d_a, d_b, _ = pn.compressible_drive(drop, 1e6, 1e6 - drop, 1.3, 0.7)
        h = 1.0

        def value(pa, pb):
            return pn.compressible_drive(pa - pb, pa, pb, 1.3, 0.7)[0]
        pa, pb = 1e6, 1e6 - drop
        assert d_a == pytest.approx((value(pa + h, pb) - value(pa - h, pb)) / (2 * h), rel=1e-6, abs=1e-9)
        assert d_b == pytest.approx((value(pa, pb + h) - value(pa, pb - h)) / (2 * h), rel=1e-6, abs=1e-9)


def test_declared_gamma_is_used():
    case = ex.choked_vent_case(gamma=1.3)
    case["simulation"]["duration_s"] = 20.0
    result = pn.simulate_phase_network(case)
    item = result["series"][0]["elements"]["vent"]
    assert item["specific_heat_ratio"] == 1.3 and item["specific_heat_ratio_source"] == "declarado"
    assert item["choked"] and item["expansion_factor_Y"] == pytest.approx(2 / 3)


def test_if97_gamma_differs_from_isentropic_exponent_near_saturation():
    T = st.saturation_temperature_K(6.0)
    gamma, kappa = pn.vapor_specific_heat_ratio(6e6, T)
    assert gamma > 1.7 and 1.2 < kappa < 1.3


def test_default_cases_have_no_compressible_output():
    case = ex.with_settings(ex.vent_valve_case(), duration_s=10.0)
    result = pn.simulate_phase_network(case)
    assert "compressible_valves" not in result["audit"]
    assert "expansion_factor_Y" not in result["series"][0]["elements"]["vent"]
    assert result["assumptions"] == list(pn.ASSUMPTIONS)


def test_compressible_liquid_valve_rejected():
    case = copy.deepcopy(ex.flash_tank_case())
    case["elements"][3].update(compressible=True, xT=0.6)   # purga de líquido
    with pytest.raises(pn.SpecificationError):
        pn.validate_phase_network(case)

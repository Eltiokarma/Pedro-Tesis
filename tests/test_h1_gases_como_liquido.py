"""Auditoría del solver, hallazgo H1: gases permanentes calculados como líquido.

Cubre (docs/H1_GASES_COMO_LIQUIDO.md):
  · una especie sobre su Tc en una corriente «líquida» vale como gas ideal
    (gas disuelto, referencia de Henry);
  · ``phase=''`` se infiere con la función del solver, nunca líquido mudo;
  · bifásicas: las supercríticas van enteras al vapor;
  · h(T) continua (sin el salto 4542 → 38 kJ/kg del N₂ entre 25 y 30 °C,
    ni en la Tc gracias a la banda de empalme);
  · B2: T_sat del agua pura por IF97;
  · [W-FASE-VACIA] cuando la fase no se puede inferir.
"""
import math

import pytest

import flowsheet_solver as fsv
import stream_enthalpy as se
import thermo_db as td
from flowsheet_model import Flowsheet, Block, Stream

h = se.specific_enthalpy_kJ_kg
S5_HOT = {"hydrogen": 0.04, "methane": 0.41, "benzene": 0.40, "toluene": 0.15}


@pytest.mark.parametrize("species", ["methane", "nitrogen", "hydrogen"])
@pytest.mark.parametrize("T", [-30.0, 0.0, 25.0, 30.0, 45.0, 200.0])
def test_supercritico_en_corriente_liquida_vale_como_gas(species, T):
    """Sin presión no hay residual: líquido y gas deben coincidir exactos."""
    liquid = h({species: 1.0}, T, "liquid")
    gas = h({species: 1.0}, T, "gas")
    assert liquid == pytest.approx(gas, abs=1e-9)


def test_valores_de_la_auditoria_quedan_corregidos():
    # Antes: metano «líquido» a 45 °C = 2672,8 kJ/kg; N₂ 4542,5 a 25 °C.
    assert h({"methane": 1.0}, 45.0, "liquid") == pytest.approx(45.0, abs=0.5)
    assert h({"nitrogen": 1.0}, 25.0, "liquid") == pytest.approx(0.0, abs=1e-9)
    assert h({"nitrogen": 1.0}, 30.0, "liquid") == pytest.approx(5.19, abs=0.05)


def test_gas_disuelto_sin_residual_y_vapor_con_residual():
    """A presión, el gas disuelto es gas ideal; la fase vapor lleva H^R."""
    ideal = h({"methane": 1.0}, 45.0, "gas")
    dissolved = h({"methane": 1.0}, 45.0, "liquid", pressure_bar=28.0)
    vapor = h({"methane": 1.0}, 45.0, "vapor", 1.0, 28.0)
    assert dissolved == pytest.approx(ideal, abs=1e-9)
    assert vapor < ideal                      # H^R < 0 del metano a 28 bar


def test_fase_vacia_a_200C_y_28bar_es_vapor():
    s = se._CompStream(S5_HOT, 200.0, "", 0.0, 28.0)
    assert se.empty_phase_resolution(s)[:2] == ("vapor", 1.0)
    assert se.resolved_vapor_fraction(s) == 1.0
    assert h(S5_HOT, 200.0, "", 0.0, 28.0) == pytest.approx(
        h(S5_HOT, 200.0, "vapor", 1.0, 28.0), abs=1e-9)


def test_fase_vacia_solo_supercriticos_sin_presion_es_gas():
    s = se._CompStream({"hydrogen": 0.3, "methane": 0.7}, 200.0, "", 0.0)
    assert se.empty_phase_resolution(s) == ("vapor", 1.0, "supercritica")


def test_fase_vacia_sin_inferir_es_liquido_marcado():
    s = se._CompStream({"water": 0.75, "sodium_chloride": 0.25}, 60.0, "", 0.0)
    assert se.empty_phase_resolution(s) == ("liquid", 0.0, "sin_inferir")


def test_fase_vacia_usa_la_funcion_del_solver():
    comp = {"benzene": 0.5, "toluene": 0.5}
    for T in (40.0, 150.0):
        s = se._CompStream(comp, T, "", 0.0, 1.01325)
        phase, vf = fsv._infer_phase_from_TP(comp, T + 273.15, 1.01325)
        got = se.empty_phase_resolution(s)
        assert got[0] == phase and got[2] == "inferida"


@pytest.mark.parametrize("species", ["nitrogen", "methane", "hydrogen"])
def test_h_continua_en_T_para_supercriticos_liquidos(species):
    """Paso de 1 K: el salto no puede superar el de un Cp de gas razonable."""
    previous = h({species: 1.0}, -20.0, "liquid")
    for i in range(1, 241):
        T = -20.0 + i
        value = h({species: 1.0}, T, "liquid")
        assert 0 < value - previous < 20.0, (species, T, previous, value)
        previous = value


@pytest.mark.parametrize("species", ["water", "methanol", "carbon dioxide", "ammonia", "benzene"])
def test_h_continua_y_creciente_en_la_tc(species):
    tc = td.get(species).tc_c
    below = h({species: 1.0}, tc - 1e-7, "liquid")
    above = h({species: 1.0}, tc + 1e-7, "liquid")
    assert above == pytest.approx(below, abs=1e-3)
    t1 = se.CRITICAL_BLEND_TR * (tc + 273.15) - 273.15
    grid = [t1 - 2 + i * (tc + 2 - (t1 - 2)) / 40 for i in range(41)]
    values = [h({species: 1.0}, T, "liquid") for T in grid]
    assert all(b > a for a, b in zip(values, values[1:]))


def test_bifasica_supercriticos_enteros_al_vapor():
    # Como S-5 de hda_full: vf global 0,088 con 45 % de CH₄ + H₂.
    comp = {"hydrogen": 0.04, "methane": 0.408, "benzene": 0.40, "toluene": 0.152}
    s = se._CompStream(comp, 45.0, "two_phase", 0.088, 28.0)
    q = se.species_qualities(s)
    assert q["hydrogen"] == q["methane"] == 1.0
    assert q["benzene"] == q["toluene"] == 0.0
    # Si la calidad global alcanza, se conserva la masa de vapor.
    s = se._CompStream(comp, 45.0, "two_phase", 0.6, 28.0)
    q = se.species_qualities(s)
    total = sum(w * q[n] for n, w in comp.items())
    assert total == pytest.approx(0.6)
    assert q["benzene"] == pytest.approx((0.6 - 0.448) / (1 - 0.448))


def test_bifasica_sin_supercriticos_no_cambia():
    comp = {"benzene": 0.5, "toluene": 0.5}
    s = se._CompStream(comp, 95.0, "two_phase", 0.3, 1.01325)
    assert set(se.species_qualities(s).values()) == {0.3}


def test_asignacion_explicita_se_respeta_y_lo_disuelto_es_gas():
    s = Stream(id=1, name="x", src=-1, dst=-1, mass_flow=1000.0,
               temperature=45.0, phase="two_phase", vapor_fraction=0.5,
               composition={"methane": 0.5, "benzene": 0.5})
    s.component_vapor_fractions = {"methane": 0.9, "benzene": 0.1}
    s.pressure_bar = 0.0          # sin residual de PR: comparación de gas ideal
    assert se.species_qualities(s) == {"methane": 0.9, "benzene": 0.1}
    hm = h({"methane": 1.0}, 45.0, "gas")
    hb_l = h({"benzene": 1.0}, 45.0, "liquid")
    hb_g = h({"benzene": 1.0}, 45.0, "gas")
    expected = 0.5 * hm + 0.5 * (0.9 * hb_l + 0.1 * hb_g)
    assert se._specific_stream_enthalpy(s) == pytest.approx(expected, rel=1e-9)


def test_b2_tsat_del_agua_por_if97():
    import steam_tables as st
    for p in (0.05, 1.01325, 5.0, 40.0):
        assert fsv._boiling_point_K("water", p) == pytest.approx(
            st.saturation_temperature_K(p / 10.0), abs=1e-9)
    assert fsv._boiling_point_K("water", 1.01325) == pytest.approx(373.124, abs=0.01)
    phase, _ = fsv._infer_phase_from_TP({"water": 1.0}, 373.124 + 1.0, 1.01325)
    assert phase == "vapor"


def _brine_flowsheet():
    fs = Flowsheet()
    fs.blocks[1] = Block(id=1, name="SRC", eq_type="Source", S=0.0)
    fs.blocks[2] = Block(id=2, name="SNK", eq_type="Sink", S=0.0)
    fs.streams[1] = Stream(id=1, name="S-salmuera", src=1, dst=2, mass_flow=1000.0,
                           temperature=60.0, pressure_bar=1.5, phase="",
                           composition={"water": 0.75, "sodium_chloride": 0.25})
    fs.streams[2] = Stream(id=2, name="S-gas", src=1, dst=2, mass_flow=1000.0,
                           temperature=200.0, pressure_bar=28.0, phase="",
                           composition={"hydrogen": 0.3, "methane": 0.7})
    return fs


def test_aviso_fase_vacia_solo_si_no_se_infiere():
    warns = fsv._compute_awareness_warnings(_brine_flowsheet())
    tagged = [w for w in warns if w.startswith("[W-FASE-VACIA]")]
    assert len(tagged) == 1 and "S-salmuera" in tagged[0]


def test_hda_full_whb_genera_el_vapor_que_corresponde():
    import examples_registry as reg
    import equipment_ports as ep
    fs = reg.load_example("hda_full")
    fsv.solve(fs)
    whb = next(b for b in fs.blocks.values() if b.name == "E-102")
    drum = next(b for b in fs.blocks.values() if b.name == "V-101")
    # Antes −71,8 kW (S-5-hot evaluada como líquido) y V-101 −5241,8 kW.
    assert whb.duty == pytest.approx(-5448.5, abs=5.0)
    assert abs(drum.duty) < 200.0
    steam = ep.utility_consumption("bfw_to_steam_HP", whb.duty)
    assert steam == pytest.approx(84897, rel=0.01)

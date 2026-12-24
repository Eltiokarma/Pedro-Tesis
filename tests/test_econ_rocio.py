"""Propuesta (pendiente de Karma): límite de rocío del economizador según
el combustible declarado.

Clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md):
  · Gas natural: rocío del agua = T_sat IF97 a p_H2O = y_H2O·P, «límite
    analítico» (fracción molar desde la composición en masa y las M de
    thermo_db).
  · Fuel oil / carbón: Verhoff-Banchero (1974).  Los coeficientes vienen
    de fuentes secundarias y NO se cotejó un punto publicado en esta
    sesión (red restringida): el punto de 10 % H₂O y 10 ppm SO₃ es un
    cálculo a mano de la misma ecuación («comparación ejecutada» de la
    implementación, no validación de la correlación).
  · Conversión SO₂ → SO₃ (2 %): supuesto.
  · Gas, caudales y azufre: números elegidos, no de un caso publicado.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import economizer as eco
import flowsheet_solver as fsv
import inspector_evidence as ie
import steam_tables as stt
from flowsheet_model import Block, Flowsheet, Stream

KGH = eco.KGH_TO_TMA
GAS = {"nitrogen": 0.72, "carbon dioxide": 0.15, "water": 0.11,
       "oxygen": 0.02}
M = {"nitrogen": 28.01, "carbon dioxide": 44.01, "water": 18.015,
     "oxygen": 32.0}
P_GAS = 1.05


def _fs(fuel="", s_pct=0.0, dew=0.0, gas=None, caldera=True,
        T_go=150.0):
    fs = Flowsheet()
    e = Block(id=1, name="E-301", eq_type=eco.ECON_EQ_TYPE, S=50.0,
              econ_gas_out_C=T_go, econ_acid_dew_C=dew, econ_fuel=fuel,
              econ_fuel_sulfur_pct=s_pct)
    fs.blocks = {1: e}
    src = 0
    if caldera:
        fs.blocks[2] = Block(id=2, name="B-101",
                             eq_type="Boiler — fire tube", S=1.0)
        src = 2
    fijo = dict(mass_flow_locked=True, temperature_locked=True,
                pressure_locked=True, phase_locked=True,
                composition_locked=True)
    fs.streams = {
        1: Stream(id=1, name="gas", src=src, dst=1, dst_port="shell_in",
                  src_port="chimenea", mass_flow=11000 * KGH,
                  temperature=250.0, pressure_bar=P_GAS, phase="vapor",
                  composition=dict(gas or GAS), main_component="nitrogen",
                  **fijo),
        2: Stream(id=2, name="gas_out", src=1, dst=0, src_port="shell_out"),
        3: Stream(id=3, name="bfw", src=0, dst=1, dst_port="tube_in",
                  mass_flow=10000 * KGH, temperature=105.0,
                  pressure_bar=11.5, phase="liquid",
                  composition={"water": 1.0}, main_component="water",
                  **fijo),
        4: Stream(id=4, name="bfw_out", src=1, dst=0, src_port="tube_out",
                  composition={"water": 1.0}, main_component="water"),
    }
    if caldera:
        # combustible de la caldera: solo se lee su caudal
        fs.streams[5] = Stream(id=5, name="fuel", src=0, dst=2,
                               dst_port="combustible", mass_flow=700 * KGH,
                               temperature=25.0, phase="liquid",
                               composition={"water": 1.0})
    return fs


def _lim(fs):
    return eco.dew_limit(fs.blocks[1], fs, fs.streams[1])


def test_verhoff_banchero_punto_a_mano():
    # 1000/T = 2,276 − 0,0294·ln 76 − 0,0858·ln 0,0076
    #          + 0,0062·ln 76·ln 0,0076 = 2,43633 → 410,45 K
    assert eco.verhoff_banchero_C(76.0, 0.0076) == pytest.approx(137.30,
                                                                abs=0.01)
    # crece con el SO₃ y con el agua
    assert eco.verhoff_banchero_C(76.0, 0.076) > 137.31
    assert eco.verhoff_banchero_C(152.0, 0.0076) > 137.31
    assert eco.verhoff_banchero_C(0.0, 0.0076) is None


def test_gas_natural_usa_rocio_del_agua_if97():
    lim = _lim(_fs(fuel="gas_natural"))
    n = {k: GAS[k] / M[k] for k in GAS}
    y = n["water"] / sum(n.values())
    ref = stt.saturation_temperature_K(y * P_GAS / 10.0) - 273.15
    assert lim["origen"] == "agua" and not lim["supuesto"]
    assert lim["dew"] == pytest.approx(ref, abs=0.05)
    assert 55.0 < lim["dew"] < 60.0          # 57,7 °C


def test_gas_natural_no_avisa_extremo_frio_con_bfw_del_da():
    fs = _fs(fuel="gas_natural")
    res = fsv.solve(fs)
    w = [x for x in res.energy_warnings if "Economizador" in x]
    assert not any("el agua entra a" in x for x in w)
    assert not any("rocío" in x for x in w)


def test_sin_combustible_conservador_y_avisa_supuesto():
    fs = _fs()
    res = fsv.solve(fs)
    w = [x for x in res.energy_warnings if "Economizador" in x]
    assert any("combustible no declarado" in x and "SUPUESTO" in x
               for x in w)
    assert any("el agua entra a 105.0 °C" in x for x in w)
    st = eco.econ_state(fs.blocks[1], fs)
    assert st["dew"] == eco.ACID_DEW_DEFAULT_C
    m = ie.economizer_metrics(fs.blocks[1], fs)
    assert any(s["text"] == "Rocío supuesto" for s in m["status"])


def test_fuel_oil_con_azufre_desde_la_caldera():
    fs = _fs(fuel="fuel_oil", s_pct=1.0)
    lim = _lim(fs)
    assert lim["origen"] == "acido"
    # SO₂ = 1 % · 700 kg/h / 32,06; SO₃ = 2 % de eso, sobre los moles del gas
    n = {k: GAS[k] / M[k] * 11000 / 3600 for k in GAS}
    n_so2 = 0.01 * 700 / 3600 / eco.M_S
    y_so3 = 0.02 * n_so2 / (sum(n.values()) + n_so2)
    assert lim["so3_ppm"] == pytest.approx(y_so3 * 1e6, rel=2e-3)
    p_w = n["water"] / (sum(n.values()) + n_so2) * P_GAS
    ref = eco.verhoff_banchero_C(p_w * eco.MMHG_PER_BAR,
                                 y_so3 * P_GAS * eco.MMHG_PER_BAR)
    assert lim["dew"] == pytest.approx(ref, abs=0.2)
    assert 130.0 < lim["dew"] < 160.0
    # más azufre, rocío más alto
    assert _lim(_fs(fuel="fuel_oil", s_pct=3.0))["dew"] > lim["dew"]
    res = fsv.solve(fs)
    w = [x for x in res.energy_warnings if "Economizador" in x]
    assert any("el agua entra a 105.0 °C" in x and "rocío ácido" in x
               for x in w)


def test_so2_en_la_composicion_del_gas():
    gas = dict(GAS)
    gas["nitrogen"] -= 0.002
    gas["sulfur dioxide"] = 0.002
    lim = _lim(_fs(fuel="carbon", s_pct=2.0, gas=gas, caldera=False))
    assert lim["origen"] == "acido"
    assert "composición del gas" in lim["detalle"]


def test_azufre_sin_so3_estimable_usa_150_supuesto():
    lim = _lim(_fs(fuel="fuel_oil", s_pct=2.0, caldera=False))
    assert lim["dew"] == eco.ACID_DEW_SULFUR_FALLBACK_C
    assert lim["supuesto"] and lim["avisos"]


def test_fuel_oil_sin_azufre_declarado_toma_agua_y_avisa():
    lim = _lim(_fs(fuel="fuel_oil"))
    assert lim["origen"] == "agua" and lim["avisos"]


def test_limite_declarado_manda():
    lim = _lim(_fs(fuel="gas_natural", dew=130.0))
    assert lim["dew"] == 130.0 and lim["origen"] == "declarado"


def test_round_trip_guarda_el_combustible():
    fs = _fs(fuel="carbon", s_pct=1.5)
    b = Flowsheet.from_dict(fs.to_dict()).blocks[1]
    assert b.econ_fuel == "carbon" and b.econ_fuel_sulfur_pct == 1.5

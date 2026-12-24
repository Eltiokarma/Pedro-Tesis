"""A3.3 — desaireador («Deaerator — tray», tag DA).  Modelo en
deaerator.py, documento en docs/A3_3_DESAIREADOR.md.

Verificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md): límite analítico
—balance de masa y entalpía con las cinco h por IAPWS-IF97— más el punto
de diseño típico de Spirax Sarco (0,2 bar g ≈ 105 °C).  La fracción de
venteo de los casos (0,5 %) es un SUPUESTO de las pruebas, no un dato.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import deaerator as da
import equipment_costs as ec
import equipment_ports as ep
import flowsheet_solver as fsv
import inspector_evidence as ie
import steam_tables as st
from flowsheet_model import Block, Flowsheet, Stream

DA = da.DA_EQ_TYPE
K = da.KGH_TO_TMA
P_DA = 1.213                         # 0,2 bar g (Spirax Sarco)
W = dict(composition={"water": 1.0}, main_component="water",
         composition_locked=True)


def _feed(i, port, m, T, P, phase, locked=True):
    return Stream(id=i, name=f"S{i}", src=0, dst=1, dst_port=port,
                  mass_flow=m * K, mass_flow_locked=locked, temperature=T,
                  temperature_locked=True, pressure_bar=P,
                  pressure_locked=True, phase=phase, phase_locked=True, **W)


def _fs(ret=(5000.0, 80.0), mk=(5000.0, 15.0), f=0.005, s_max=0.0,
        s_lock=None, P_liq=3.0, P_s=3.0):
    fs = Flowsheet()
    fs.blocks = {
        1: Block(id=1, name="DA-101", eq_type=DA, S=10.0,
                 da_pressure_bar=P_DA, da_vent_fraction=f,
                 da_steam_max_kg_h=s_max),
        2: Block(id=2, name="ATM", eq_type="Ambient", S=0.0),
    }
    ts = st.saturation_temperature_K(P_s / 10) - 273.15
    fs.streams = {
        10: _feed(10, "retorno", *ret, P_liq, "liquid"),
        11: _feed(11, "makeup", *mk, P_liq, "liquid"),
        12: _feed(12, "vapor_calentamiento", s_lock or 0.0, ts, P_s, "vapor",
                  locked=s_lock is not None),
        13: Stream(id=13, name="BFW", src=1, dst=0, src_port="salida", **W),
        14: Stream(id=14, name="vent", src=1, dst=2, src_port="venteo",
                   dst_port="entrada", **W),
    }
    return fs


def _cierres(fs):
    h = fsv._stream_enthalpy_kW
    dH = (sum(h(fs.streams[i]) for i in (13, 14))
          - sum(h(fs.streams[i]) for i in (10, 11, 12)))
    dm = (sum(fs.streams[i].mass_flow for i in (13, 14))
          - sum(fs.streams[i].mass_flow for i in (10, 11, 12)))
    return dH, dm


def test_catalogo_puertos_tag_y_costo_supuesto():
    assert ec.EQUIPMENT_DATA[DA]["source"].startswith("supuesto_A3.3")
    assert set(ep.get_ports(DA)) == {"retorno", "makeup",
                                     "vapor_calentamiento", "venteo",
                                     "salida"}
    assert ep.get_isa_prefix(DA) == "DA"
    assert ep.get_port_kind(DA, "retorno") == "process_in"
    assert ep.get_port_kind(DA, "venteo") == "vent"


def test_bfw_saturado_y_vapor_por_balance_limite_if97():
    """5 000 kg/h de retorno a 80 °C + 5 000 kg/h de makeup a 15 °C,
    vapor saturado de 3 bar a, tanque a 0,2 bar g, venteo 0,5 % del vapor
    (supuesto).  Con las cinco h por IF97 el vapor es 1 062,0 kg/h; el
    simulador (líquido con su modelo de Cp, A2.3 pendiente) queda a
    −0,07 %."""
    fs = _fs()
    res = fsv.solve(fs)
    assert res.success, res.energy_balance_errors
    assert not res.energy_warnings, res.energy_warnings
    bfw, vent, vap = fs.streams[13], fs.streams[14], fs.streams[12]
    ts = st.saturation_temperature_K(P_DA / 10) - 273.15
    assert bfw.temperature == pytest.approx(ts, abs=1e-9)        # 105,1 °C
    assert bfw.phase == "liquid" and vent.phase == "vapor"
    assert bfw.pressure_bar == pytest.approx(P_DA)
    assert vent.mass_flow == pytest.approx(0.005 * vap.mass_flow)
    dH, dm = _cierres(fs)
    assert abs(dH) < 1e-6 and abs(dm) < 1e-6
    sat = st.saturation_properties(p_MPa=P_DA / 10)
    hf, hg = sat["hf_kJ_kg"], sat["hg_kJ_kg"]
    hs = st.saturation_properties(p_MPa=0.3)["hg_kJ_kg"]
    h = lambda T: st.properties_pT(0.3, T + 273.15)["h_kJ_kg"]
    HL = 5000 * h(80.0) + 5000 * h(15.0)
    S_if97 = (10000 * hf - HL) / (hs - 0.995 * hf - 0.005 * hg)
    assert S_if97 == pytest.approx(1062.0, abs=0.1)
    assert vap.mass_flow / K == pytest.approx(S_if97, rel=1e-3)


def test_sobra_vapor_retorno_caliente_ventea_el_revaporizado():
    fs = _fs(ret=(5000.0, 140.0), mk=(500.0, 15.0))
    res = fsv.solve(fs)
    assert any("sobra vapor" in w for w in res.energy_warnings)
    assert fs.streams[12].mass_flow == 0.0
    assert fs.streams[14].mass_flow > 0
    dH, dm = _cierres(fs)
    assert abs(dH) < 1e-6 and abs(dm) < 1e-6


def test_vapor_fijado_de_mas_se_ventea():
    res = fsv.solve(fs := _fs(s_lock=2000.0))
    assert any("sobra vapor" in w for w in res.energy_warnings)
    dH, dm = _cierres(fs)
    assert abs(dH) < 1e-6 and abs(dm) < 1e-6


def test_falta_vapor_bfw_subenfriado():
    fs = _fs(s_max=500.0)
    res = fsv.solve(fs)
    assert any("falta vapor" in w for w in res.energy_warnings)
    assert fs.streams[12].mass_flow / K == pytest.approx(500.0)
    ts = st.saturation_temperature_K(P_DA / 10) - 273.15
    assert fs.streams[13].temperature < ts - 10
    dH, dm = _cierres(fs)
    assert abs(dH) < 1e-5 and abs(dm) < 1e-6


def test_entrada_a_menor_presion_advierte():
    res = fsv.solve(_fs(P_liq=1.013))
    assert any("no puede entrar sin bomba" in w for w in res.energy_warnings)


def test_sin_presion_no_esta_activo():
    fs = _fs()
    fs.blocks[1].da_pressure_bar = 0.0
    fsv.solve(fs)
    assert not da.is_active_deaerator(fs.blocks[1])
    assert "no declarada" in ie.deaerator_text(fs.blocks[1], fs)


def test_evidencia_e_inspector():
    fs = _fs()
    fsv.solve(fs)
    b = fs.blocks[1]
    txt = ie.deaerator_text(b, fs)
    assert "saturado" in txt and "DOE" in txt and "supuesto" in txt
    m = ie.deaerator_metrics(b, fs)
    assert {x["key"] for x in m["metrics"]} >= {"P", "S", "V", "B"}
    assert "supuesto" in next(x for x in m["metrics"] if x["key"] == "V")["sub"]
    from PySide6.QtWidgets import QApplication, QLabel
    app = QApplication.instance() or QApplication([])
    from block_inspector import BlockInspectorPanel
    panel = BlockInspectorPanel()
    panel.load_block(b, fs, lambda: None)
    for sec in ("diagnostico", "especial"):
        panel._switch_section(sec)
        app.processEvents()
        assert any("Desaireador" in l.text()
                   for l in panel.findChildren(QLabel))
    panel.close()


def test_glifo_propio_y_en_la_paleta():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    import editor_chrome as ech
    import glyph_specs as gs
    import pfd_symbols
    assert ech.isa_type_for_eq(DA) == "desaireador"
    assert gs.has_spec("desaireador") and "desaireador" in ech.BLOCK_DIMS
    assert pfd_symbols.EQ_TYPE_TO_SYMBOL[DA] == "vessel-horizontal"
    pal = ech.EditorPalette()
    assert DA in pal._eq_types_for_palette("separador")
    from tests.test_glyph_coverage import _render_glyph
    assert _render_glyph(DA) != _render_glyph("Vessel — horizontal")


def test_vapor_por_una_prv_aguas_arriba_sigue_la_demanda():
    """El vapor calculado sube por la PRV que lo alimenta (bloque de paso):
    el tramo de alta lleva el mismo caudal y la PRV cierra masa y h."""
    fs = _fs()
    fs.blocks[3] = Block(id=3, name="PCV-101",
                         eq_type="Valve — pressure reducing", S=1.0,
                         prv_set_pressure_bar=3.0)
    fs.streams[12].src, fs.streams[12].src_port = 3, "salida"
    fs.streams[12].mass_flow_locked = False
    fs.streams[12].temperature_locked = False
    fs.streams[12].pressure_locked = False
    fs.streams[12].phase_locked = False
    fs.streams[15] = Stream(id=15, name="HP", src=0, dst=3,
                            dst_port="entrada", temperature=179.886,
                            temperature_locked=True, pressure_bar=10.0,
                            pressure_locked=True, phase="vapor",
                            phase_locked=True, **W)
    res = fsv.solve(fs)
    assert res.success, res.energy_balance_errors
    hp, lp = fs.streams[15], fs.streams[12]
    assert hp.mass_flow == pytest.approx(lp.mass_flow) and lp.mass_flow > 0
    assert lp.pressure_bar == pytest.approx(3.0)
    dH, dm = _cierres(fs)
    assert abs(dH) < 1e-6 and abs(dm) < 1e-6
    h = fsv._stream_enthalpy_kW
    assert abs(h(lp) - h(hp)) < 1e-6

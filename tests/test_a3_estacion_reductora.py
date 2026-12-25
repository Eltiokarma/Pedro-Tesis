"""A3.4 — estación reductora: válvula reductora (PRV, tag PCV) y
desobrecalentador por inyección de agua (DSH).  Modelo en steam_station.py,
documento en docs/A3_4_ESTACION_REDUCTORA.md.

Casos de verificación (clasificación de docs/VERIFICACION_SOLVER_TRANSITORIO.md):
  · PRV: límite analítico — estrangulamiento isoentálpico contra
    steam_tables.properties_ph (IAPWS-IF97).
  · DSH: reproducción publicada — Spirax Sarco, The Steam and Condensate
    Loop, módulo 15.1, ejemplo de desobrecalentamiento (10 000 kg/h a
    10 bar a y 300 °C → 185 °C con agua a 150 °C: 1 208 kg/h); y límite
    analítico con IF97 en las tres entalpías.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import equipment_costs as ec
import equipment_ports as ep
import flowsheet_solver as fsv
import inspector_evidence as ie
import steam_station as ss
import steam_tables as st
from flowsheet_model import Block, Flowsheet, Stream

PRV, DSH = ss.PRV_EQ_TYPE, ss.DSH_EQ_TYPE
KGH = ss.KGH_TO_TMA
W = dict(composition={"water": 1.0}, main_component="water",
         composition_locked=True)


def _feed(id_, dst, port, m_kgh, T, P, phase, **kw):
    return Stream(id=id_, name=f"S{id_}", src=0, dst=dst, dst_port=port,
                  mass_flow=m_kgh * KGH, mass_flow_locked=True,
                  temperature=T, temperature_locked=True, pressure_bar=P,
                  pressure_locked=True, phase=phase, phase_locked=True,
                  **{**W, **kw})


def _prv_fs(P_in=10.0, T_in=None, P_set=4.0, phase="vapor", psv=False):
    T_in = st.saturation_temperature_K(P_in / 10) - 273.15 \
        if T_in is None else T_in
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="PCV-101", eq_type=PRV, S=1.0,
                          prv_set_pressure_bar=P_set)}
    fs.streams = {
        10: _feed(10, 1, "entrada", 1000.0, T_in, P_in, phase),
        11: Stream(id=11, name="out", src=1, dst=2 if psv else 0,
                   src_port="salida", dst_port="entrada", **W),
    }
    if psv:
        fs.blocks[2] = Block(id=2, name="PSV-102", eq_type="Valve — relief",
                             S=1.0)
        fs.streams[12] = Stream(id=12, name="lp", src=2, dst=0,
                                src_port="salida", **W)
    return fs


def _dsh_fs(m_s=10000.0, T_s=300.0, P_s=10.0, T_w=150.0, P_w=15.0,
            target=185.0, margin=0.0, w_max=0.0, w_locked=None):
    fs = Flowsheet()
    fs.blocks = {2: Block(id=2, name="DSH-101", eq_type=DSH, S=1.0,
                          dsh_target_T_C=target, dsh_sat_margin_K=margin,
                          dsh_water_max_kg_h=w_max)}
    agua = _feed(12, 2, "agua_in", w_locked or 0.0, T_w, P_w, "liquid")
    agua.mass_flow_locked = w_locked is not None
    fs.streams = {
        10: _feed(10, 2, "entrada", m_s, T_s, P_s, "vapor"),
        12: agua,
        13: Stream(id=13, name="out", src=2, dst=0, src_port="salida", **W),
    }
    return fs


def _dH(fs, ins, outs):
    h = fsv._stream_enthalpy_kW
    return sum(h(fs.streams[i]) for i in outs) - sum(h(fs.streams[i])
                                                       for i in ins)


# ── catálogo ──────────────────────────────────────────────────────────
def test_catalogo_puertos_tags_y_costo_supuesto():
    for et in (PRV, DSH):
        assert ec.EQUIPMENT_DATA[et]["source"].startswith("supuesto_A3.4")
        assert ep.labor_class_for(et) == "excluded"
    assert set(ep.get_ports(PRV)) == {"entrada", "salida"}
    assert set(ep.get_ports(DSH)) == {"entrada", "agua_in", "salida"}
    assert ep.get_isa_prefix(PRV) == "PCV"
    assert ep.get_isa_prefix(DSH) == "DSH"


# ── PRV ───────────────────────────────────────────────────────────────
def test_prv_isoentalpica_contra_if97():
    """Límite analítico: vapor saturado de 10 bar a estrangulado a 4 bar a
    sale a T = T(p = 4 bar, h = h_g(10 bar)) de IAPWS-IF97."""
    fs = _prv_fs()
    res = fsv.solve(fs)
    assert res.success, res.energy_balance_errors
    out = fs.streams[11]
    hg = st.saturation_properties(p_MPa=1.0)["hg_kJ_kg"]
    T_ref = st.properties_ph(0.4, hg)["T_K"] - 273.15
    assert out.pressure_bar == pytest.approx(4.0)
    assert out.phase == "vapor"
    assert out.temperature == pytest.approx(T_ref, abs=1e-4)     # 160,87 °C
    assert out.mass_flow == pytest.approx(fs.streams[10].mass_flow)
    assert abs(_dH(fs, [10], [11])) < 1e-6
    estado = ss.prv_state(fs.blocks[1], fs)
    assert estado["sobrecalentamiento_out"] == pytest.approx(
        T_ref - (st.saturation_temperature_K(0.4) - 273.15), abs=1e-4)
    assert estado["sobrecalentamiento_out"] > 17.0               # 17,26 K


def test_prv_sobrecalentado_tambien_isoentalpico():
    fs = _prv_fs(P_in=20.0, T_in=300.0, P_set=8.0)
    fsv.solve(fs)
    h_in = st.properties_pT(2.0, 573.15)["h_kJ_kg"]
    T_ref = st.properties_ph(0.8, h_in)["T_K"] - 273.15
    assert fs.streams[11].temperature == pytest.approx(T_ref, abs=1e-4)


def test_prv_sin_ajuste_es_valvula_de_paso():
    fs = _prv_fs(P_set=0.0)
    fsv.solve(fs)
    assert not ss.is_active_prv(fs.blocks[1])
    assert fs.streams[11].pressure_lock_origin != "solver"
    assert "no declarada" in ie.prv_text(fs.blocks[1], fs)


def test_prv_entrada_bajo_el_ajuste_no_regula():
    fs = _prv_fs(P_in=3.0, P_set=4.0)
    res = fsv.solve(fs)
    out = fs.streams[11]
    assert out.pressure_bar == pytest.approx(3.0)
    assert any("no regula" in w for w in res.energy_warnings)


def test_prv_avisa_sin_psv_aguas_abajo_gancho_a6():
    # Desde A6.2 la advertencia la publica el validador del lazo
    # (auditoría, categoría steam_safety), una sola vez.
    res = fsv.solve(_prv_fs())
    assert any("PRV sin PSV aguas abajo" in w
               for w in res.consistency_warnings)
    assert not any("sin PSV" in w for w in res.energy_warnings)
    assert res.overall_status == "warning"
    fs = _prv_fs(psv=True)
    res = fsv.solve(fs)
    assert not any("sin PSV" in w for w in
                   res.energy_warnings + res.consistency_warnings)
    assert ss.prv_state(fs.blocks[1], fs)["psv_aguas_abajo"] == "PSV-102"


def test_prv_entrada_liquida_advierte():
    res = fsv.solve(_prv_fs(T_in=150.0, phase="liquid"))
    assert any("entrada líquida" in w for w in res.energy_warnings)


# ── Desobrecalentador ────────────────────────────────────────────────
def test_dsh_reproduce_ejemplo_spirax_15_1():
    """Spirax Sarco, The Steam and Condensate Loop, mód. 15.1: 10 000 kg/h
    a 10 bar a y 300 °C llevados a 185 °C con agua a 150 °C → 1 208 kg/h
    de agua (con h de tablas: 3 052, ≈2 791 y 4,2·150 = 630 kJ/kg)."""
    fs = _dsh_fs()
    res = fsv.solve(fs)
    assert res.success, res.energy_balance_errors
    m_w = fs.streams[12].mass_flow / KGH
    assert m_w == pytest.approx(1208.0, rel=2e-3)
    assert fs.streams[13].mass_flow / KGH == pytest.approx(10000.0 + m_w)
    assert fs.streams[13].temperature == pytest.approx(185.0, abs=1e-6)
    assert fs.streams[13].phase == "vapor"
    assert abs(_dH(fs, [10, 12], [13])) < 1e-6
    assert not res.energy_warnings


def test_dsh_limite_analitico_if97():
    """Con las tres h por IF97 (agua a 15 bar) el caudal es 1 209,6 kg/h;
    el simulador evalúa el agua líquida con su modelo de Cp (A2.3
    pendiente): la diferencia queda bajo 0,1 %."""
    hs = st.properties_pT(1.0, 573.15)["h_kJ_kg"]
    hd = st.properties_pT(1.0, 458.15)["h_kJ_kg"]
    hw = st.properties_pT(1.5, 423.15)["h_kJ_kg"]
    m_if97 = 10000.0 * (hs - hd) / (hd - hw)
    fs = _dsh_fs()
    fsv.solve(fs)
    assert fs.streams[12].mass_flow / KGH == pytest.approx(m_if97, rel=1e-3)


def test_dsh_margen_sobre_saturacion():
    fs = _dsh_fs(target=0.0, margin=5.0)
    fsv.solve(fs)
    ts = st.saturation_temperature_K(1.0) - 273.15
    assert fs.streams[13].temperature == pytest.approx(ts + 5.0, abs=1e-6)


def test_dsh_objetivo_bajo_saturacion_advierte_y_recorta():
    fs = _dsh_fs(target=150.0)
    res = fsv.solve(fs)
    ts = st.saturation_temperature_K(1.0) - 273.15
    assert any("bajo la saturación" in w for w in res.energy_warnings)
    assert fs.streams[13].temperature == pytest.approx(ts, abs=1e-4)
    assert abs(_dH(fs, [10, 12], [13])) < 1e-6


def test_dsh_agua_no_alcanza():
    fs = _dsh_fs(w_max=800.0)
    res = fsv.solve(fs)
    assert any("el agua no alcanza" in w for w in res.energy_warnings)
    assert fs.streams[12].mass_flow / KGH == pytest.approx(800.0)
    assert fs.streams[13].temperature > 185.0 + 5.0
    assert abs(_dH(fs, [10, 12], [13])) < 1e-6


def test_dsh_agua_fijada_que_sobra_advierte():
    res = fsv.solve(_dsh_fs(w_locked=2000.0))
    assert any("sobra agua" in w for w in res.energy_warnings)


def test_dsh_vapor_ya_bajo_objetivo_no_inyecta():
    fs = _dsh_fs(T_s=180.0, target=185.0)
    res = fsv.solve(fs)
    assert fs.streams[12].mass_flow == 0.0
    assert fs.streams[13].temperature == pytest.approx(180.0, abs=1e-6)
    assert any("no se inyecta agua" in w for w in res.energy_warnings)


def test_dsh_agua_a_menor_presion_advierte():
    res = fsv.solve(_dsh_fs(P_w=8.0))
    assert any("no puede inyectarse" in w for w in res.energy_warnings)


# ── Estación completa ────────────────────────────────────────────────
def test_estacion_prv_mas_dsh_cierra():
    """10 bar a saturado → PRV a 4 bar a → DSH a T_sat + 5 K con agua a
    105 °C; PSV aguas abajo.  El agua depende de la T que la PRV fija en
    el lazo térmico: el solver tiene que acoplarlos."""
    fs = Flowsheet()
    fs.blocks = {
        1: Block(id=1, name="PCV-101", eq_type=PRV, S=1.0,
                 prv_set_pressure_bar=4.0),
        2: Block(id=2, name="DSH-101", eq_type=DSH, S=1.0,
                 dsh_sat_margin_K=5.0),
        3: Block(id=3, name="PSV-101", eq_type="Valve — relief", S=1.0),
    }
    ts10 = st.saturation_temperature_K(1.0) - 273.15
    fs.streams = {
        10: _feed(10, 1, "entrada", 1000.0, ts10, 10.0, "vapor"),
        11: Stream(id=11, name="b", src=1, dst=2, src_port="salida",
                   dst_port="entrada", **W),
        12: _feed(12, 2, "agua_in", 0.0, 105.0, 10.0, "liquid"),
        13: Stream(id=13, name="c", src=2, dst=3, src_port="salida",
                   dst_port="entrada", **W),
        14: Stream(id=14, name="d", src=3, dst=0, src_port="salida", **W),
    }
    fs.streams[12].mass_flow_locked = False
    res = fsv.solve(fs)
    assert res.success, res.energy_balance_errors
    assert not res.energy_warnings, res.energy_warnings
    ts4 = st.saturation_temperature_K(0.4) - 273.15
    assert fs.streams[13].temperature == pytest.approx(ts4 + 5.0, abs=1e-6)
    assert fs.streams[13].pressure_bar == pytest.approx(4.0)
    assert abs(_dH(fs, [10], [11])) < 1e-6
    assert abs(_dH(fs, [11, 12], [13])) < 1e-6
    # 1 000 kg/h · (h(160,9 °C) − h(148,6 °C)) / (h(148,6) − h_agua)
    assert fs.streams[12].mass_flow / KGH == pytest.approx(11.9, abs=0.1)


# ── Evidencia, inspector, glifos ─────────────────────────────────────
def test_evidencia_prv_y_dsh():
    fs = _prv_fs()
    fsv.solve(fs)
    txt = ie.prv_text(fs.blocks[1], fs)
    assert "isoentálpica" in txt and "IF97" in txt
    assert "PRV sin PSV aguas abajo" in txt
    m = ie.prv_metrics(fs.blocks[1], fs)
    assert {x["key"] for x in m["metrics"]} >= {"P", "T", "sh", "psv"}
    assert ie.valve_text(fs.blocks[1], fs) is None
    fs = _dsh_fs()
    fsv.solve(fs)
    txt = ie.desuperheater_text(fs.blocks[2], fs)
    assert "Spirax" in txt and "1,209" in txt
    m = ie.desuperheater_metrics(fs.blocks[2], fs)
    assert {x["key"] for x in m["metrics"]} >= {"Tobj", "Tsat", "agua"}


@pytest.mark.parametrize("fabrica,bid,titulo", [
    (_prv_fs, 1, "Válvula reductora (PRV)"),
    (_dsh_fs, 2, "Desobrecalentador"),
])
def test_inspector_muestra_tarjeta_y_modo_especial(fabrica, bid, titulo):
    from PySide6.QtWidgets import QApplication, QLabel
    app = QApplication.instance() or QApplication([])
    from block_inspector import BlockInspectorPanel
    fs = fabrica()
    fsv.solve(fs)
    panel = BlockInspectorPanel()
    panel.load_block(fs.blocks[bid], fs, lambda: None)
    panel._switch_section("diagnostico")
    app.processEvents()
    assert any(titulo in l.text() for l in panel.findChildren(QLabel))
    panel._switch_section("especial")
    app.processEvents()
    assert any(titulo in l.text() for l in panel.findChildren(QLabel))
    panel.close()


def test_glifos_propios_y_en_la_paleta():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    import editor_chrome as ech
    import glyph_specs as gs
    import pfd_symbols
    pal = ech.EditorPalette()
    for et, isa in ((PRV, "prv"), (DSH, "desobrecalentador")):
        assert ech.isa_type_for_eq(et) == isa
        assert gs.has_spec(isa) and isa in ech.BLOCK_DIMS
        assert et in pfd_symbols.EQ_TYPE_TO_SYMBOL
        assert et in pal._eq_types_for_palette("mezclador")
    from tests.test_glyph_coverage import _render_glyph
    assert _render_glyph(PRV) != _render_glyph("Valve — control globe")
    assert _render_glyph(DSH) != _render_glyph("Mixer — inline")

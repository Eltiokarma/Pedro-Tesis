"""A3.7 — válvula de seguridad (PSV) como equipo de proceso.

«Valve — relief» (tag PSV) deja de ser solo una fila del catálogo de
costos: tiene puertos entrada/salida/venteo, glifo ISA de válvula de
ángulo con resorte, modelo de apertura por presión de ajuste con
capacidad declarada (safety_valve.py), balance de masa y energía y
evidencia en el inspector.  Sin presión de ajuste se comporta como antes
(paso directo): ``cw_natural`` no cambia.

Fuentes del comportamiento: ASME BPVC Sección I PG-67 y Sección VIII
UG-125 (apertura a la presión de ajuste, capacidad certificada), API 520
Parte I / API 526 (capacidad por orificio), API 521 (carga a aliviar).
Los números de estos casos son de prueba, no de un caso publicado.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import equipment_ports as ep
import flowsheet_solver as fsv
import inspector_evidence as ie
import safety_valve as sv
from flowsheet_model import Block, Flowsheet, Stream

KGH = sv.KGH_TO_TMA          # 1 kg/h en t/año


def _fs(P_in, P_set, cap, load=0.0, paso=True, phase="liquid", T=150.0,
        m_kgh=1000.0):
    fs = Flowsheet()
    fs.blocks = {
        1: Block(id=1, name="PSV-1", eq_type="Valve — relief", S=1.0,
                 psv_set_pressure_bar=P_set, psv_capacity_kg_h=cap,
                 psv_relief_load_kg_h=load),
        2: Block(id=2, name="ATM", eq_type="Ambient", S=0.0),
    }
    kw = dict(composition={"water": 1.0}, main_component="water")
    fs.streams = {
        10: Stream(id=10, name="in", src=0, dst=1, mass_flow=m_kgh * KGH,
                   mass_flow_locked=True, temperature=T,
                   temperature_locked=True, pressure_bar=P_in,
                   pressure_locked=True, phase=phase, phase_locked=True,
                   composition_locked=True, dst_port="entrada", **kw),
        12: Stream(id=12, name="vent", src=1, dst=2, src_port="venteo",
                   dst_port="entrada", **kw),
    }
    if paso:
        fs.streams[11] = Stream(id=11, name="out", src=1, dst=0,
                                src_port="salida", **kw)
    return fs


def _kgh(fs, name):
    return next(s for s in fs.streams.values()
                if s.name == name).mass_flow / KGH


def _psv_warnings(res):
    return [w for w in res.energy_warnings if "PSV" in w]


# ── puertos ───────────────────────────────────────────────────────────
def test_puertos_entrada_salida_venteo():
    ports = ep.get_ports("Valve — relief")
    assert {"entrada", "salida", "venteo"} <= set(ports)
    assert ep.get_port_kind("Valve — relief", "entrada") == "process_in"
    assert ep.get_port_kind("Valve — relief", "salida") == "process_out"
    assert ep.get_port_kind("Valve — relief", "venteo") == "vent"
    assert ep.get_isa_prefix("Valve — relief") == "PSV"


# ── balance de masa ───────────────────────────────────────────────────
def test_cerrada_no_descarga():
    fs = _fs(P_in=5.0, P_set=9.0, cap=2000.0)
    res = fsv.solve(fs)
    assert res.success, res.mass_balance_errors + res.energy_balance_errors
    assert _kgh(fs, "vent") == pytest.approx(0.0, abs=1e-9)
    assert _kgh(fs, "out") == pytest.approx(1000.0)
    assert not _psv_warnings(res)


def test_abierta_descarga_parcial_la_carga_declarada():
    fs = _fs(P_in=10.0, P_set=9.0, cap=2000.0, load=500.0)
    res = fsv.solve(fs)
    assert res.success
    assert _kgh(fs, "vent") == pytest.approx(500.0)
    assert _kgh(fs, "out") == pytest.approx(500.0)
    assert not _psv_warnings(res)


def test_abierta_satura_en_capacidad_y_advierte():
    fs = _fs(P_in=10.0, P_set=9.0, cap=300.0)
    res = fsv.solve(fs)
    assert _kgh(fs, "vent") == pytest.approx(300.0)
    assert _kgh(fs, "out") == pytest.approx(700.0)
    w = _psv_warnings(res)
    # Sin carga declarada: además del exceso, avisa que se asumió salida
    # bloqueada con la salida de paso conectada.
    assert len(w) == 2
    assert any("EXCEDE la capacidad" in x for x in w)
    assert any("sin carga a aliviar declarada" in x for x in w)
    st = sv.psv_state(fs.blocks[1], fs)
    assert st["excede_capacidad"] and st["demanda_kgh"] == pytest.approx(1000)


def test_justo_en_la_presion_de_ajuste_abre():
    fs = _fs(P_in=9.0, P_set=9.0, cap=2000.0)
    fsv.solve(fs)
    assert _kgh(fs, "vent") == pytest.approx(1000.0)


def test_abierta_sin_carga_declarada_con_paso_advierte():
    """Revisión del PR: sin escenario declarado y con la salida de paso
    conectada, la PSV mandaba todo el caudal al venteo con estado «ok»."""
    fs = _fs(P_in=10.0, P_set=9.0, cap=5000.0)
    res = fsv.solve(fs)
    assert _kgh(fs, "vent") == pytest.approx(1000.0)
    assert _kgh(fs, "out") == pytest.approx(0.0, abs=1e-9)
    w = _psv_warnings(res)
    assert len(w) == 1 and "sin carga a aliviar declarada" in w[0]
    assert res.overall_status == "warning"


def test_ramal_de_alivio_sin_paso_descarga_todo():
    fs = _fs(P_in=10.0, P_set=9.0, cap=300.0, paso=False)
    res = fsv.solve(fs)
    assert not res.mass_balance_errors
    assert _kgh(fs, "vent") == pytest.approx(1000.0)
    assert any("EXCEDE" in w for w in _psv_warnings(res))


def test_capacidad_no_declarada_advierte():
    fs = _fs(P_in=10.0, P_set=9.0, cap=0.0)
    res = fsv.solve(fs)
    assert _kgh(fs, "vent") == pytest.approx(1000.0)
    assert any("no informada" in w for w in _psv_warnings(res))


# ── balance de energía y composición ──────────────────────────────────
@pytest.mark.parametrize("phase,T", [("liquid", 150.0), ("vapor", 179.9)])
def test_energia_isoentalpica_y_composicion(phase, T):
    fs = _fs(P_in=10.0, P_set=9.0, cap=2000.0, load=400.0, phase=phase, T=T)
    res = fsv.solve(fs)
    assert not res.energy_balance_errors
    s_in = fs.streams[10]
    outs = [fs.streams[11], fs.streams[12]]
    h_in = fsv._stream_enthalpy_kW(s_in)
    h_out = sum(fsv._stream_enthalpy_kW(s) for s in outs)
    assert h_out == pytest.approx(h_in, rel=1e-6)
    h_esp_in = h_in / s_in.mass_flow
    for s in outs:
        assert s.composition == {"water": 1.0}
        assert s.phase == phase
        # Cada salida conserva la entalpía específica (estrangulamiento).
        assert fsv._stream_enthalpy_kW(s) / s.mass_flow == pytest.approx(h_esp_in, rel=1e-6)
        if phase == "liquid":
            # La h del líquido no depende de p: la T no cambia.
            assert s.temperature == pytest.approx(T, abs=0.5)
        else:
            # Vapor: con gas ideal la T no cambia; con IF97 (A2, PR #162)
            # el vapor de 10 bar estrangulado a 1 atm sale a ~150 °C.  En
            # ningún caso se calienta.
            assert s.temperature <= T + 0.5


# ── sin presión de ajuste: comportamiento previo intacto ─────────────
def test_sin_ajuste_es_paso_directo_como_antes():
    fs = _fs(P_in=10.0, P_set=0.0, cap=0.0, paso=False)
    del fs.streams[12]
    fs.streams[11] = Stream(id=11, name="out", src=1, dst=0,
                            composition={"water": 1.0},
                            main_component="water")
    fsv.solve(fs)
    assert _kgh(fs, "out") == pytest.approx(1000.0)
    assert sv.psv_state(fs.blocks[1], fs) is None


def test_cw_natural_no_cambia():
    """El único ejemplo con «Valve — relief» (PSV-301, sin ajuste
    declarado) sigue pasando 900 t/a de 12 a 1 bar."""
    from examples_registry import load_example
    fs = load_example("cw_natural")
    fsv.solve(fs)
    b = next(x for x in fs.blocks.values() if x.name == "PSV-301")
    assert not sv.is_active_psv(b)
    s_out = next(s for s in fs.streams.values() if s.src == b.id)
    assert s_out.mass_flow == pytest.approx(900.0)
    assert ie.valve_text(b, fs) is not None
    assert "no declarada" in ie.psv_text(b, fs)


# ── evidencia en el inspector ─────────────────────────────────────────
def test_evidencia_texto_y_metricas():
    fs = _fs(P_in=10.0, P_set=9.0, cap=300.0)
    fsv.solve(fs)
    b = fs.blocks[1]
    txt = ie.psv_text(b, fs)
    assert "ABIERTA" in txt and "300 kg/h" in txt and "API 520" in txt
    assert "Área requerida: no calculada" in txt   # líquido: A6.1 no aplica
    m = ie.psv_metrics(b, fs)
    keys = {x["key"] for x in m["metrics"]}
    assert {"P", "dem", "cap", "desc", "paso", "src"} <= keys
    assert any("EXCEDE" in w for w in m["warnings"])
    # la PSV activa no se presenta además como válvula de control
    assert ie.valve_text(b, fs) is None and ie.valve_metrics(b, fs) is None


def test_inspector_muestra_tarjeta_psv_y_modo_especial():
    from PySide6.QtWidgets import QApplication, QLabel
    app = QApplication.instance() or QApplication([])
    from block_inspector import BlockInspectorPanel
    fs = _fs(P_in=10.0, P_set=9.0, cap=300.0)
    fsv.solve(fs)
    panel = BlockInspectorPanel()
    panel.load_block(fs.blocks[1], fs, lambda: None)
    panel._switch_section("diagnostico")
    app.processEvents()
    textos = [l.text() for l in panel.findChildren(QLabel)]
    assert any("Válvula de seguridad (PSV)" in t for t in textos)
    panel._switch_section("especial")
    app.processEvents()
    assert {"psv_set_pressure_bar", "psv_capacity_kg_h",
            "psv_relief_load_kg_h"} <= set(panel._fields)
    panel.close()


# ── glifo y paleta ────────────────────────────────────────────────────
def test_glifo_propio_y_en_la_paleta():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    import editor_chrome as ech
    import glyph_specs as gs
    assert ech.isa_type_for_eq("Valve — relief") == "psv"
    assert gs.has_spec("psv") and "psv" in ech.BLOCK_DIMS
    assert "psv" in ech.PALETTE_GROUPS["mezclador"]
    pal = ech.EditorPalette()
    assert "Valve — relief" in pal._eq_types_for_palette("mezclador")
    from tests.test_glyph_coverage import _render_glyph
    assert _render_glyph("Valve — relief") != \
        _render_glyph("Valve — control globe")

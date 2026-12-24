"""A3.8 — mirilla / visor de flujo en línea («Sight glass — flow», tag FG).

Paso directo sin balance propio: la masa, la composición y la entalpía
pasan iguales y el ΔP es despreciable (supuesto documentado en
docs/A3_PSV_MIRILLA.md).  Pensada para ir aguas abajo de las trampas de
vapor: la evidencia del inspector dice qué se vería en la ventana.

Karma confirmó el 2026-12-24 que los «ojos de seguridad» del pedido son
estas mirillas (ROADMAP §8): la evidencia ya no muestra la advertencia de
suposición.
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
from flowsheet_model import Block, Flowsheet, Stream

FG = "Sight glass — flow"


def _fs(phase="liquid", T=120.0, P=2.0):
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="FG-101", eq_type=FG, S=1.0)}
    fs.streams = {
        10: Stream(id=10, name="cond", src=0, dst=1, mass_flow=8760.0,
                   mass_flow_locked=True, temperature=T,
                   temperature_locked=True, pressure_bar=P,
                   pressure_locked=True, phase=phase, phase_locked=True,
                   composition={"water": 1.0}, main_component="water",
                   composition_locked=True, dst_port="entrada"),
        11: Stream(id=11, name="out", src=1, dst=0, src_port="salida",
                   phase=phase),
    }
    return fs


def test_catalogo_puertos_y_tag():
    assert FG in ec.EQUIPMENT_DATA
    assert ec.EQUIPMENT_DATA[FG]["source"].startswith("supuesto")
    assert set(ep.get_ports(FG)) == {"entrada", "salida"}
    assert ep.get_isa_prefix(FG) == "FG"
    assert ep.labor_class_for(FG) == "excluded"


@pytest.mark.parametrize("phase,T", [("liquid", 120.0), ("vapor", 133.5)])
def test_paso_directo_masa_energia_composicion(phase, T):
    fs = _fs(phase=phase, T=T)
    res = fsv.solve(fs)
    assert res.success, res.mass_balance_errors + res.energy_balance_errors
    s_in, s_out = fs.streams[10], fs.streams[11]
    assert s_out.mass_flow == pytest.approx(s_in.mass_flow)
    assert s_out.composition == {"water": 1.0}
    assert s_out.temperature == pytest.approx(T, abs=1e-3)
    assert s_out.pressure_bar == pytest.approx(s_in.pressure_bar)
    assert fsv._stream_enthalpy_kW(s_out) == pytest.approx(
        fsv._stream_enthalpy_kW(s_in), rel=1e-9)
    assert fs.blocks[1].duty == 0.0


def test_evidencia_sin_advertencia_de_suposicion():
    fs = _fs()
    fsv.solve(fs)
    b = fs.blocks[1]
    txt = ie.sight_glass_text(b, fs)
    assert "Paso directo" in txt and "condensado" in txt
    assert "pendiente de confirmar" not in txt and "⚠" not in txt
    assert "ISO 10628" in txt
    m = ie.sight_glass_metrics(b, fs)
    assert {x["key"] for x in m["metrics"]} == {"m", "dP", "fase", "visto"}
    assert m["warnings"] == []
    # no se presenta como válvula
    assert ie.valve_text(b, fs) is None


def test_vapor_en_la_ventana_avisa_de_la_trampa():
    fs = _fs(phase="vapor", T=133.5, P=3.0)
    fsv.solve(fs)
    assert "trampa deja pasar vapor" in ie.sight_glass_text(fs.blocks[1], fs)


def test_inspector_muestra_tarjeta_mirilla():
    from PySide6.QtWidgets import QApplication, QLabel
    app = QApplication.instance() or QApplication([])
    from block_inspector import BlockInspectorPanel
    fs = _fs()
    fsv.solve(fs)
    panel = BlockInspectorPanel()
    panel.load_block(fs.blocks[1], fs, lambda: None)
    panel._switch_section("diagnostico")
    app.processEvents()
    textos = [l.text() for l in panel.findChildren(QLabel)]
    assert any("Mirilla / visor de flujo" in t for t in textos)
    assert not any("pendiente de confirmar" in t for t in textos)
    panel.close()


def test_glifo_propio_y_en_la_paleta():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    import editor_chrome as ech
    import glyph_specs as gs
    import pfd_symbols
    assert ech.isa_type_for_eq(FG) == "mirilla"
    assert gs.has_spec("mirilla") and "mirilla" in ech.BLOCK_DIMS
    assert pfd_symbols.EQ_TYPE_TO_SYMBOL[FG] == "sight-glass"
    pal = ech.EditorPalette()
    assert FG in pal._eq_types_for_palette("mezclador")
    from tests.test_glyph_coverage import _render_glyph
    assert _render_glyph(FG) != _render_glyph("Valve — control globe")
    assert _render_glyph(FG) != _render_glyph("Valve — relief")

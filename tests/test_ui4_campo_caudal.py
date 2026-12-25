"""Campo de caudal en el inspector de corriente (UI 4): no existía."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QLineEdit, QMessageBox


@pytest.fixture
def ventana(monkeypatch):
    QApplication.instance() or QApplication([])
    for f in ("information", "warning", "critical", "question"):
        monkeypatch.setattr(QMessageBox, f, staticmethod(
            lambda *a, **k: QMessageBox.Yes))
    import flowsheet_qt as fq
    w = fq.FlowsheetMainWindow()
    yield w
    w._sin_guardar = False
    w.close()


def escribir(campo, texto):
    """Como si el usuario tecleara (textEdited pasa auto/vacío → spec)."""
    le = campo.findChildren(QLineEdit)[0]
    le.setText(texto)
    le.textEdited.emit(texto)


import flowsheet_solver as fsolv
import flowsheet_units as funits


@pytest.fixture
def corriente(ventana):
    ventana.action_load_example("methanol")
    ventana._solo = next(iter(ventana.fs.streams.values()))
    return ventana, ventana._solo


def abrir(s, fs):
    from stream_inspector import StreamInspectorPanel
    p = StreamInspectorPanel()
    p.load_stream(s, fs)
    p._switch_section("termo")
    return p


def test_escribir_fija_y_auto_libera(corriente):
    w, s = corriente
    s.mass_flow, s.mass_flow_locked = 0.0, False
    p = abrir(s, w.fs)
    assert p._fields["mass_flow"].state() == "empty"
    escribir(p._fields["mass_flow"], "5000")
    p._apply_to_stream()
    assert (s.mass_flow, s.mass_flow_locked) == (5000.0, True)
    p._fields["mass_flow"].setState("auto")
    p._apply_to_stream()
    assert s.mass_flow_locked is False


@pytest.mark.parametrize("texto", ["-3", "abc"])
def test_valor_invalido_no_toca_el_dato(corriente, texto):
    w, s = corriente
    s.mass_flow, s.mass_flow_locked = 5000.0, True
    p = abrir(s, w.fs)
    escribir(p._fields["mass_flow"], texto)
    p._apply_to_stream()
    assert (s.mass_flow, s.mass_flow_locked) == (5000.0, True)


def test_respeta_la_unidad_activa_y_no_redondea(corriente):
    w, s = corriente
    previa = funits.active_unit("flow")
    try:
        funits.set_quantity("flow", "kg/h")
        s.mass_flow, s.mass_flow_locked = 1234.56789012345, True
        p = abrir(s, w.fs)
        p._apply_to_stream()                       # sin tocar: intacto
        assert s.mass_flow == 1234.56789012345
        escribir(p._fields["mass_flow"], "1000")
        p._apply_to_stream()
        assert s.mass_flow == pytest.approx(funits.from_display(1000, "kg/h"))
    finally:
        funits.set_quantity("flow", previa)


def test_abrir_y_guardar_no_cambia_ninguna_corriente(corriente):
    w, _ = corriente
    for s in w.fs.streams.values():
        antes = (s.mass_flow, s.mass_flow_locked)
        abrir(s, w.fs)._apply_to_stream()
        assert (s.mass_flow, s.mass_flow_locked) == antes, s.name


def test_el_solver_usa_el_caudal_escrito():
    """Desde la interfaz se puede dar el dato de entrada de una planta."""
    QApplication.instance() or QApplication([])
    from flowsheet_model import Block, Flowsheet, Stream
    fs = Flowsheet()
    fs.blocks[1] = Block(id=1, name="P-1", eq_type="Pump — centrifugal",
                         S=10.0)
    agua = dict(composition={"water": 1.0}, main_component="water")
    ent = fs.streams[2] = Stream(id=2, name="S-1", src=0, dst=1,
                                 role="feed", **agua)
    sal = fs.streams[3] = Stream(id=3, name="S-2", src=1, dst=0,
                                 role="product", **agua)
    p = abrir(ent, fs)
    escribir(p._fields["mass_flow"], "8760")
    p._apply_to_stream()
    fsolv.solve(fs)
    assert sal.mass_flow == pytest.approx(8760.0)

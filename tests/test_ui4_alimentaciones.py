"""Editar alimentaciones y productos (UI 4): «Bloque no existe»."""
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


@pytest.mark.parametrize("extremo", ["src", "dst"])
def test_guardar_corriente_de_frontera(ventana, monkeypatch, extremo):
    w = ventana
    w.action_load_example("methanol")
    s = next(s for s in w.fs.streams.values() if getattr(s, extremo) == 0)
    errores = []
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(
        lambda *a, **k: errores.append(a[2])))
    w.edit_stream(s)
    p = w._stream_inspector_dock.panel
    p._switch_section("termo")
    escribir(p._fields["temperature"], "40")
    p._do_save()
    assert errores == []
    assert w.fs.streams[s.id].temperature == 40.0
    w.undo_stack.undo()                       # y se puede deshacer
    assert w.fs.streams[s.id].temperature != 40.0


def test_un_bloque_que_de_verdad_falta_sigue_dando_error(ventana, monkeypatch):
    w = ventana
    w.action_load_example("methanol")
    s = next(s for s in w.fs.streams.values() if s.src > 0 and s.dst > 0)
    errores = []
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(
        lambda *a, **k: errores.append(a[2])))
    w.edit_stream(s)
    p = w._stream_inspector_dock.panel
    s.dst = 99999
    p._do_save()
    assert len(errores) == 1

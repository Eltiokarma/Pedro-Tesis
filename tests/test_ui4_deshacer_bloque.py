"""Ctrl+Z tras editar un bloque (UI 4): borraba el diagrama entero."""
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


@pytest.fixture
def editada(ventana):
    w = ventana
    w.action_load_example("methanol")
    bid = next(iter(w.fs.blocks))
    w.edit_block(w.fs.blocks[bid])
    n0 = w.fs.blocks[bid].n
    escribir(w._inspector_dock.panel._fields["n"], str(n0 + 2))
    w._inspector_dock.panel._do_save()
    assert w.fs.blocks[bid].n == n0 + 2
    return w, bid, n0


def test_deshacer_devuelve_el_valor_y_no_borra_el_diagrama(editada):
    w, bid, n0 = editada
    total = len(w.fs.blocks)
    w.undo_stack.undo()
    assert len(w.fs.blocks) == total
    assert w.fs.blocks[bid].n == n0
    w.undo_stack.redo()
    assert w.fs.blocks[bid].n == n0 + 2


def test_dos_guardados_seguidos_son_dos_pasos(editada):
    w, bid, n0 = editada
    escribir(w._inspector_dock.panel._fields["n"], str(n0 + 5))
    w._inspector_dock.panel._do_save()
    w.undo_stack.undo()
    assert w.fs.blocks[bid].n == n0 + 2
    w.undo_stack.undo()
    assert w.fs.blocks[bid].n == n0


def test_guardar_sin_cambios_no_apila(editada):
    w, _, _ = editada
    c = w.undo_stack.count()
    w._inspector_dock.panel._do_save()
    assert w.undo_stack.count() == c


def test_el_inspector_sigue_editando_el_diagrama_tras_deshacer(editada):
    w, bid, n0 = editada
    w.undo_stack.undo()
    p = w._inspector_dock.panel
    assert p.block is w.fs.blocks[bid]
    assert p._fields["n"].value() == str(n0)
    escribir(p._fields["n"], str(n0 + 7))
    p._do_save()
    assert w.fs.blocks[bid].n == n0 + 7


def test_el_inspector_se_cierra_si_el_bloque_ya_no_existe(editada):
    w, _, _ = editada
    w.undo_stack.undo()
    w.undo_stack.undo()               # deshace la carga del ejemplo
    assert not w.fs.blocks
    assert w._inspector_dock.isHidden()


def test_inspector_de_corriente_se_recarga_al_deshacer(editada):
    w, _, _ = editada
    sid = next(iter(w.fs.streams))
    w.edit_stream(w.fs.streams[sid])
    w.undo_stack.undo()
    assert w._stream_inspector_dock.panel.stream is w.fs.streams[sid]

"""Guardar una corriente no arrastra lo guardado en otros equipos, y la X
del inspector de bloque pregunta antes de perder lo escrito."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QLineEdit, QMessageBox


@pytest.fixture
def avisos(monkeypatch):
    """Responde los diálogos con `respuesta` y anota los que salieron."""
    class A(list):
        respuesta = QMessageBox.Yes
    a = A()
    for f in ("information", "warning", "critical", "question"):
        monkeypatch.setattr(QMessageBox, f, staticmethod(
            lambda *x, f=f, **k: (a.append((f, x[1])), a.respuesta)[1]))
    return a


@pytest.fixture
def ventana(avisos):
    QApplication.instance() or QApplication([])
    import flowsheet_qt as fq
    w = fq.FlowsheetMainWindow()
    w.action_load_example("methanol")
    avisos.clear()
    yield w
    w._sin_guardar = False
    for n in ("_inspector_dock", "_stream_inspector_dock"):
        if getattr(w, n, None) is not None:
            getattr(w, n).hide()
    w.close()


def escribir(campo, texto):
    """Como si el usuario tecleara (textEdited pasa auto/vacío → spec)."""
    le = campo.findChildren(QLineEdit)[0]
    le.setText(texto)
    le.textEdited.emit(texto)


@pytest.fixture
def caso(ventana):
    """Corriente abierta y, después, un bloque guardado con n = 7."""
    w = ventana
    s = next(s for s in w.fs.streams.values()
             if s.src in w.fs.blocks and s.dst in w.fs.blocks)
    w.edit_stream(s)
    b = next(iter(w.fs.blocks.values()))
    w.edit_block(b)
    escribir(w._inspector_dock.panel._fields["n"], "7")
    assert w._inspector_dock.panel._do_save()
    return w, w._stream_inspector_dock.panel, s.id, b.id


def cambiar_puerto(p):
    """Elige otro puerto de salida, para que la conexión se valide."""
    cb = p._extras["src_port"]
    if cb.count() < 2:
        cb.addItem("otro", "otro")
    cb.setCurrentIndex((cb.currentIndex() + 1) % cb.count())
    return cb.currentData()


@pytest.mark.parametrize("sev,respuesta", [
    ("error", QMessageBox.Ok), ("warn", QMessageBox.No)])
def test_conexion_rechazada_no_toca_lo_demas(caso, avisos, monkeypatch,
                                             sev, respuesta):
    w, p, sid, bid = caso
    import flowsheet_qt as fq
    monkeypatch.setattr(fq.fval, "validate_connection",
                        lambda *a, **k: (sev, "no va"))
    avisos.respuesta = respuesta
    fs, antes, pila = w.fs, w.fs.to_dict(), w.undo_stack.count()
    nuevo = cambiar_puerto(p)
    assert not p._do_save()
    assert len(avisos) == 1
    assert w.fs is fs and w.fs.to_dict() == antes
    assert w.fs.blocks[bid].n == 7 and w.undo_stack.count() == pila
    # sigue abierto, con lo elegido a la vista para corregirlo
    assert not w._stream_inspector_dock.isHidden()
    assert p._extras["src_port"].currentData() == nuevo
    assert p.hay_cambios_pendientes()


def test_rechazada_tras_cambiar_de_seccion_se_puede_cancelar(
        caso, avisos, monkeypatch):
    w, p, sid, bid = caso
    import flowsheet_qt as fq
    monkeypatch.setattr(fq.fval, "validate_connection",
                        lambda *a, **k: ("error", "no va"))
    antes = w.fs.to_dict()
    cambiar_puerto(p)
    p._switch_section("termo")
    escribir(p._fields["temperature"], "77")
    assert not p._do_save()
    p._cancel_btn.click()
    assert w.fs.to_dict() == antes


def test_deshacer_la_corriente_no_deshace_el_bloque(caso):
    w, p, sid, bid = caso
    T0 = w.fs.streams[sid].temperature
    p._switch_section("termo")
    escribir(p._fields["temperature"], "77")
    p._switch_section("identidad")       # ya aplicado al modelo
    assert p._do_save()
    w.undo_stack.undo()
    assert w.fs.streams[sid].temperature == T0
    assert w.fs.blocks[bid].n == 7
    w.undo_stack.undo()
    assert w.fs.blocks[bid].n != 7
    w.undo_stack.redo(); w.undo_stack.redo()
    assert w.fs.streams[sid].temperature == 77.0
    assert w.fs.blocks[bid].n == 7


@pytest.mark.parametrize("respuesta,cerrado,n", [
    (QMessageBox.Cancel, False, 7), (QMessageBox.Discard, True, 7),
    (QMessageBox.Save, True, 9)])
def test_la_x_del_bloque_pregunta(caso, avisos, respuesta, cerrado, n):
    w, _, _, bid = caso
    dock = w._inspector_dock
    escribir(dock.panel._fields["n"], "9")
    avisos.respuesta = respuesta
    dock.panel._header._close_btn.click()
    assert avisos == [("question", "Cambios sin guardar")]
    assert dock.isHidden() is cerrado and w.fs.blocks[bid].n == n


def test_la_x_sin_cambios_no_pregunta(caso, avisos):
    w, *_ = caso
    w._inspector_dock.panel._header._close_btn.click()
    assert avisos == [] and w._inspector_dock.isHidden()


def test_la_x_de_un_bloque_borrado_no_pregunta(caso, avisos):
    w, _, _, bid = caso
    escribir(w._inspector_dock.panel._fields["n"], "9")
    del w.fs.blocks[bid]
    w._inspector_dock.panel._header._close_btn.click()
    assert avisos == [] and w._inspector_dock.isHidden()

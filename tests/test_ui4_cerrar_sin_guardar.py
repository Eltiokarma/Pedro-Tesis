"""Cerrar o abrir otro con cambios sin guardar (UI 4) no preguntaba."""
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


from PySide6.QtWidgets import QFileDialog


@pytest.fixture
def caso(ventana, monkeypatch):
    w = ventana
    w.action_load_example("methanol")
    w.show()
    resp = {"r": QMessageBox.Cancel, "n": 0}

    def pregunta(*a, **k):
        resp["n"] += 1
        return resp["r"]
    monkeypatch.setattr(QMessageBox, "question", staticmethod(pregunta))
    return w, resp


def editar(w):
    before = w.begin_action()
    next(iter(w.fs.blocks.values())).n += 1
    w.end_action("editar", before)


def test_ejemplo_recien_cargado_cierra_sin_preguntar(caso):
    w, resp = caso
    assert w.close() and resp["n"] == 0


def test_cancelar_no_cierra(caso):
    w, resp = caso
    editar(w)
    assert not w.close()
    assert resp["n"] == 1 and w.isVisible()


def test_descartar_cierra(caso):
    w, resp = caso
    editar(w)
    resp["r"] = QMessageBox.Discard
    assert w.close()


def test_guardar_escribe_y_cierra(caso, monkeypatch, tmp_path):
    w, resp = caso
    editar(w)
    destino = tmp_path / "d.json"
    resp["r"] = QMessageBox.Save
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(
        lambda *a, **k: (str(destino), "")))
    assert w.close()
    assert destino.exists()


def test_guardar_y_cancelar_el_selector_no_cierra(caso, monkeypatch):
    w, resp = caso
    editar(w)
    resp["r"] = QMessageBox.Save
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(
        lambda *a, **k: ("", "")))
    assert not w.close()


def test_abrir_pregunta_y_cancelar_conserva(caso, monkeypatch):
    w, resp = caso
    editar(w)
    fs = w.fs
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(
        lambda *a, **k: pytest.fail("se canceló: no debe pedir archivo")))
    w.action_open()
    assert w.fs is fs and resp["n"] == 1


def test_deshacer_tras_guardar_vuelve_a_preguntar(caso, monkeypatch, tmp_path):
    w, resp = caso
    editar(w)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(
        lambda *a, **k: (str(tmp_path / "d.json"), "")))
    assert w.action_save() is True
    assert w._confirmar_perder_cambios("cerrar") and resp["n"] == 0
    w.undo_stack.undo()
    assert not w.close() and resp["n"] == 1

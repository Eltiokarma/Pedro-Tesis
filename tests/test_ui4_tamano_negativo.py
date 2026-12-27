"""El inspector de bloque aceptaba un tamaño negativo sin decir nada."""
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
    ids = list(ventana.fs.blocks)
    ventana.edit_block(ventana.fs.blocks[ids[0]])
    return ventana, ventana._inspector_dock.panel, ids


@pytest.mark.parametrize("texto", ["-5", "-0,5", "nan"])
def test_tamano_no_valido_no_se_guarda(caso, avisos, texto):
    w, p, ids = caso
    antes, pila = w.fs.to_dict(), w.undo_stack.count()
    escribir(p._fields["S"], texto)
    assert not p._do_save()
    assert avisos == [("warning", "Dato no válido")]
    assert w.fs.to_dict() == antes and w.undo_stack.count() == pila
    assert p._fields["S"].value() == texto      # queda para corregirlo
    escribir(p._fields["S"], "12,5")
    assert p._do_save()
    assert w.fs.blocks[ids[0]].S == 12.5


def test_cero_sigue_valiendo(caso, avisos):
    w, p, ids = caso
    escribir(p._fields["S"], "0")
    assert p._do_save() and avisos == []
    assert w.fs.blocks[ids[0]].S == 0.0


def test_tampoco_pasa_desde_otra_seccion(caso, avisos):
    w, p, ids = caso
    escribir(p._fields["S"], "-5")
    p._switch_section("termo")
    assert not p._do_save()
    assert w.fs.blocks[ids[0]].S > 0


def test_guardar_al_abrir_otro_bloque_no_lo_pierde(caso, avisos):
    w, p, ids = caso
    escribir(p._fields["S"], "-5")
    avisos.respuesta = QMessageBox.Save
    w.edit_block(w.fs.blocks[ids[1]])
    assert p.block.id == ids[0] and p._fields["S"].value() == "-5"


def test_guardar_al_cerrar_la_ventana_se_detiene(caso, avisos, monkeypatch):
    w, p, ids = caso
    abiertos = []
    monkeypatch.setattr(w, "action_save", lambda: abiertos.append(1) or True)
    w._sin_guardar = False
    escribir(p._fields["S"], "-5")
    avisos.respuesta = QMessageBox.Save
    assert not w._confirmar_perder_cambios("cerrar") and abiertos == []


@pytest.mark.parametrize("texto", ["-2", "0"])
def test_unidades_en_paralelo_desde_uno(caso, avisos, texto):
    w, p, ids = caso
    n0 = w.fs.blocks[ids[0]].n
    escribir(p._fields["n"], texto)
    assert not p._do_save()
    assert avisos == [("warning", "Dato no válido")]
    assert w.fs.blocks[ids[0]].n == n0

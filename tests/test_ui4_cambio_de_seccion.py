"""Cambiar de sección en el inspector de bloque (UI 4) perdía lo escrito."""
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
def caso(ventana):
    w = ventana
    w.action_load_example("methanol")
    ids = list(w.fs.blocks)
    w.edit_block(w.fs.blocks[ids[0]])
    return w, w._inspector_dock.panel, ids


def test_lo_escrito_sobrevive_y_se_guarda_todo_junto(caso):
    w, p, ids = caso
    b = w.fs.blocks[ids[0]]
    n0 = b.n
    escribir(p._fields["n"], str(n0 + 2))
    p._switch_section("termo")
    assert b.n == n0                       # todavía no toca el modelo
    assert p.hay_cambios_pendientes()
    escribir(p._fields["P_op_bar"], "42")
    p._switch_section("identidad")
    assert p._fields["n"].value() == str(n0 + 2)
    p._do_save()
    assert b.n == n0 + 2 and b.P_op_bar == 42.0
    assert not p.hay_cambios_pendientes()


def test_cancelar_descarta(caso):
    w, p, ids = caso
    b = w.fs.blocks[ids[0]]
    antes = w.fs.to_dict()
    escribir(p._fields["n"], "9")
    p._switch_section("termo")
    p._cancel_btn.click()
    assert w.fs.to_dict() == antes
    w.edit_block(b)
    assert p._fields["n"].value() == str(b.n)


def test_volver_al_valor_original_no_deja_pendiente(caso):
    _, p, _ = caso
    n0 = p._fields["n"].value()
    escribir(p._fields["n"], "9")
    p._switch_section("termo")
    p._switch_section("identidad")
    escribir(p._fields["n"], n0)
    p._switch_section("termo")
    assert not p.hay_cambios_pendientes()


def test_recorrer_secciones_sin_tocar_no_registra_nada(caso):
    """El redondeo de lo pintado no es una edición."""
    from block_inspector import _sections_for
    w, p, ids = caso
    for i in ids:
        b = w.fs.blocks[i]
        p.load_block(b, w.fs, lambda: None)
        for sec in _sections_for(b.eq_type):
            p._switch_section(sec)
            assert not p.hay_cambios_pendientes(), (b.name, sec)
        assert p._pendientes == {}, b.name


def test_lo_que_recalcula_el_solver_no_se_pisa(caso):
    w, p, ids = caso
    b = w.fs.blocks[ids[0]]
    p._switch_section("termo")
    p._switch_section("identidad")
    b.duty = 123.456                       # el solver corre mientras tanto
    escribir(p._fields["n"], "4")
    p._do_save()
    assert b.duty == 123.456 and b.n == 4


@pytest.mark.parametrize("resp,abre,n", [
    (QMessageBox.Save, True, 9), (QMessageBox.Discard, True, None),
    (QMessageBox.Cancel, False, None)])
def test_abrir_otro_bloque_pregunta(caso, monkeypatch, resp, abre, n):
    w, p, ids = caso
    b = w.fs.blocks[ids[0]]
    n0 = b.n
    preguntas = []
    monkeypatch.setattr(QMessageBox, "question", staticmethod(
        lambda *a, **k: preguntas.append(a[2]) or resp))
    escribir(p._fields["n"], "9")
    w.edit_block(w.fs.blocks[ids[1]])
    assert len(preguntas) == 1 and b.name in preguntas[0]
    assert (p.block is w.fs.blocks[ids[1]]) is abre
    assert b.n == (n or n0)
    if not abre:
        assert p._fields["n"].value() == "9"


def test_sin_cambios_no_pregunta(caso, monkeypatch):
    w, p, ids = caso
    monkeypatch.setattr(QMessageBox, "question", staticmethod(
        lambda *a, **k: pytest.fail("no había nada que preguntar")))
    p._switch_section("termo")
    w.edit_block(w.fs.blocks[ids[1]])
    assert p.block is w.fs.blocks[ids[1]]


def test_reabrir_el_mismo_bloque_y_cambiar_preferencias_conserva(caso):
    w, p, ids = caso
    escribir(p._fields["n"], "9")
    w.edit_block(w.fs.blocks[ids[0]])
    assert p._fields["n"].value() == "9"
    p._on_prefs_changed()
    assert p._fields["n"].value() == "9"
    assert p.hay_cambios_pendientes()

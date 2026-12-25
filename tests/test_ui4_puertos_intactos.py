"""Guardar una corriente sin tocarla (UI 4) le cambiaba los puertos."""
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


import examples_registry as reg
import flowsheet_solver as fsolv


def _guardar_todas(fs):
    from stream_inspector import StreamInspectorPanel
    p = StreamInspectorPanel()
    malas = []
    for s in fs.streams.values():
        antes = (s.src_port, s.dst_port)
        p.load_stream(s, fs)
        p._apply_to_stream()
        if (s.src_port, s.dst_port) != antes:
            malas.append((s.name, antes, (s.src_port, s.dst_port)))
    p.deleteLater()
    return malas


def test_ningun_ejemplo_cambia_de_puertos():
    QApplication.instance() or QApplication([])
    malas = {k: m for k in (e["clave"] for e in reg.list_examples())
             if (m := _guardar_todas(reg.load_example(k)))}
    assert malas == {}


def test_chloralkali_hcl_sigue_ok():
    QApplication.instance() or QApplication([])
    fs = reg.load_example("chloralkali_hcl")
    _guardar_todas(fs)
    assert fsolv.solve(fs).overall_status == "ok"


@pytest.mark.parametrize("puerto,rotulo", [
    ("", "(automático)"), ("chlorine_burner", "chlorine_burner")])
def test_elegir_un_puerto_si_se_guarda(puerto, rotulo):
    QApplication.instance() or QApplication([])
    from stream_inspector import StreamInspectorPanel
    fs = reg.load_example("chloralkali_hcl")
    s = next(s for s in fs.streams.values() if s.name == "S-Cl2-rxn")
    s.src_port = puerto
    p = StreamInspectorPanel()
    p.load_stream(s, fs)
    cb = p._extras["src_port"]
    assert cb.currentText() == rotulo
    cb.setCurrentIndex(1)
    p._apply_to_stream()
    assert s.src_port == cb.itemText(1)


def test_conexion_atipica_intacta_no_pregunta(ventana, monkeypatch):
    """Editar la temperatura no debe cuestionar cómo ya estaba conectada."""
    import flowsheet_validation as fval
    w = ventana
    w.action_load_example("methanol")
    monkeypatch.setattr(fval, "validate_connection",
                        lambda *a, **k: ("warn", "atípica"))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(
        lambda *a, **k: pytest.fail("la conexión no cambió")))
    s = next(s for s in w.fs.streams.values() if s.src > 0 and s.dst > 0)
    w.edit_stream(s)
    p = w._stream_inspector_dock.panel
    p._switch_section("termo")
    escribir(p._fields["temperature"], "40")
    p._do_save()
    assert w.fs.streams[s.id].temperature == 40.0


def test_un_extremo_que_no_existe_sigue_dando_error(ventana, monkeypatch):
    """Lo que se deja pasar es la conexión intacta, no una que se rompió."""
    w = ventana
    w.action_load_example("methanol")
    s = next(s for s in w.fs.streams.values() if s.src > 0 and s.dst > 0)
    errores = []
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(
        lambda *a, **k: errores.append(a[2])))
    w.edit_stream(s)
    s.dst = 99999
    w._stream_inspector_dock.panel._do_save()
    assert len(errores) == 1

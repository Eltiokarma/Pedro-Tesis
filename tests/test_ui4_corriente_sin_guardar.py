"""El inspector de corriente perdía lo no guardado sin avisar."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent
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
    a, b = list(ventana.fs.streams)[:2]
    ventana.edit_stream(ventana.fs.streams[a])
    p = ventana._stream_inspector_dock.panel
    p._switch_section("termo")
    return ventana, p, a, b


PREGUNTA = [("question", "Cambios sin guardar")]


def test_abrir_otra_pregunta_y_cancelar_se_queda(caso, avisos):
    w, p, a, b = caso
    escribir(p._fields["temperature"], "77")
    avisos.respuesta = QMessageBox.Cancel
    w.edit_stream(w.fs.streams[b])
    assert avisos == PREGUNTA
    assert p.stream.id == a and p._fields["temperature"].value() == "77"


def test_abrir_otra_y_guardar(caso, avisos):
    w, p, a, b = caso
    escribir(p._fields["temperature"], "77")
    avisos.respuesta = QMessageBox.Save
    w.edit_stream(w.fs.streams[b])
    assert w.fs.streams[a].temperature == 77.0
    assert p.stream is w.fs.streams[b]
    w.undo_stack.undo()
    assert w.fs.streams[a].temperature != 77.0


def test_abrir_otra_y_descartar_tras_cambiar_de_seccion(caso, avisos):
    w, p, a, b = caso
    antes = w.fs.to_dict()
    escribir(p._fields["temperature"], "77")
    p._switch_section("hidraulica")          # aquí ya se aplica al modelo
    assert w.fs.streams[a].temperature == 77.0
    avisos.respuesta = QMessageBox.Discard
    w.edit_stream(w.fs.streams[b])
    assert avisos == PREGUNTA
    assert w.fs.to_dict() == antes and p.stream is w.fs.streams[b]


def test_la_x_pregunta(caso, avisos):
    w, p, a, _ = caso
    escribir(p._fields["temperature"], "77")
    avisos.respuesta = QMessageBox.Cancel
    p._header._close.click()
    assert avisos == PREGUNTA and not w._stream_inspector_dock.isHidden()
    avisos.respuesta = QMessageBox.Discard
    p._header._close.click()
    assert w._stream_inspector_dock.isHidden()
    assert w.fs.streams[a].temperature != 77.0


def test_el_nombre_tambien_cuenta(caso, avisos):
    w, p, a, b = caso
    p._header._tag.setText("S-NUEVA")
    avisos.respuesta = QMessageBox.Save
    w.edit_stream(w.fs.streams[b])
    assert w.fs.streams[a].name == "S-NUEVA"


def test_cancelar_no_borra_lo_guardado_en_otro_equipo(caso, avisos):
    w, p, a, _ = caso
    T0 = w.fs.streams[a].temperature
    escribir(p._fields["temperature"], "77")
    p._switch_section("identidad")
    bloque = next(iter(w.fs.blocks.values()))
    w.edit_block(bloque)
    escribir(w._inspector_dock.panel._fields["n"], "7")
    w._inspector_dock.panel._do_save()
    p._cancel_btn.click()
    assert avisos == []                       # «Cancelar» no pregunta
    assert w.fs.blocks[bloque.id].n == 7
    assert w.fs.streams[a].temperature == T0


def test_descartar_devuelve_la_geometria(caso, avisos):
    w, p, a, _ = caso
    s = next(s for s in w.fs.streams.values()
             if s.src in w.fs.blocks and s.dst in w.fs.blocks
             and w.fs.blocks[s.src].y != w.fs.blocks[s.dst].y)
    w.edit_stream(s)
    antes = w.fs.to_dict()
    p._on_geo_pick("horz")
    p._on_geo_pick("vert")
    assert p.hay_cambios_pendientes()
    p._cancel_btn.click()
    assert w.fs.to_dict() == antes


def test_cerrar_la_ventana_pregunta(caso, avisos):
    w, p, a, _ = caso
    w._sin_guardar = False
    assert w._confirmar_perder_cambios("cerrar") and avisos == []
    escribir(p._fields["temperature"], "77")
    avisos.respuesta = QMessageBox.Cancel
    assert not w._confirmar_perder_cambios("cerrar")
    assert avisos == PREGUNTA


def test_cambiar_de_tema_no_olvida_lo_pendiente(caso, avisos):
    w, p, a, _ = caso
    T0 = w.fs.streams[a].temperature
    escribir(p._fields["temperature"], "77")
    p._on_prefs_changed()
    assert p.hay_cambios_pendientes()
    p._cancel_btn.click()
    assert w.fs.streams[a].temperature == T0


def test_un_recalculo_del_solver_no_es_una_edicion(caso, avisos):
    w, p, a, b = caso
    w.fs.streams[a].temperature += 5.0
    w.fs.streams[a].mass_flow *= 1.1
    assert not p.hay_cambios_pendientes()


def test_mirar_no_es_editar():
    """Recorrer todas las secciones de todas las corrientes: ni un falso
    aviso, ni un dato cambiado."""
    app = QApplication.instance() or QApplication([])
    import examples_registry as reg
    from stream_inspector import StreamInspectorPanel
    p = StreamInspectorPanel()
    malas = []
    # uno de cada ocho; el barrido completo se corrió aparte (ver bitácora)
    for clave in [e["clave"] for e in reg.list_examples()][::8]:
        fs = reg.load_example(clave)
        antes = fs.to_dict()
        for s in fs.streams.values():
            p.load_stream(s, fs)
            for sec in ("termo", "composicion", "hidraulica", "geometria",
                        "identidad"):
                p._switch_section(sec)
                if p.hay_cambios_pendientes():
                    malas.append((clave, s.name, sec))
            app.sendPostedEvents(None, QEvent.DeferredDelete)
        if fs.to_dict() != antes:
            malas.append((clave, "cambió"))
    p.deleteLater()
    assert malas == []

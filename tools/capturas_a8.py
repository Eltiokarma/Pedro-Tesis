#!/usr/bin/env python3
"""
tools/capturas_a8.py — capturas offscreen de A8 (lazo de vapor del ingenio).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()),
sin estilos nuevos: el lienzo de `sugar` (antes) y de `lazo_vapor_azucar`
(después), el informe del solver del ejemplo nuevo y el inspector de EV-102
(calentado con los vahos de EV-101) y del desaireador DA-101.

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_a8.py claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_a8.py oscuro

Salida: docs/capturas/a8_sugar_*_<tema>.png.  El inspector de EV-102
«antes» (a8_sugar_inspector_ev102_antes_*) se tomó con este mismo script
sobre inspector_evidence.py previo al ajuste de A8 (balance del lado de
proceso por puerto y Q de servicio), y no se regenera.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")
INSPECTOR = (("EV-102", "inspector_ev102_despues", "diagnostico", 1000),
             ("DA-101", "inspector_desaireador", "diagnostico", 1100),
             ("PSV-102", "inspector_psv102_despues", "diagnostico", 900))
# «antes» de la PSV sin caudal: se toma con --psv-antes sobre el
# inspector_evidence.py previo al ajuste (solo esa captura).
PSV_ANTES = (("PSV-102", "inspector_psv102_antes", "diagnostico", 900),)


def _lienzo(app, win, clave, archivo):
    import examples_registry
    import flowsheet_solver as fsv
    from PySide6.QtCore import QRectF, Qt
    from flowsheet_qt import BlockItem
    win.fs = examples_registry.load_example(clave)
    result = fsv.solve(win.fs)
    win._rebuild_scene()
    app.processEvents()
    # Pantalla offscreen de 800×600: el lienzo se toma del mismo
    # QGraphicsView, suelto y a 2000×1250 (igual que capturas_a4.py).
    view = win.view
    view.setParent(None)
    view.resize(2000, 1250)
    view.show()
    app.processEvents()
    caja = QRectF()
    for it in view.scene().items():
        if isinstance(it, BlockItem):
            caja = caja.united(it.sceneBoundingRect())
    for _sid, si in win.stream_items_iter():
        caja = caja.united(si.sceneBoundingRect())
    view.fitInView(caja.adjusted(-120, -40, 200, 80), Qt.KeepAspectRatio)
    pal = getattr(win, "_palette_widget", None)
    if pal is not None:
        pal.move(14, 14)
    for _ in range(3):
        app.processEvents()
    view.grab().save(os.path.join(OUT, archivo))
    return result


def main(tema, solo_lienzo=False, psv_antes=False):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    try:
        import pfd_fonts
        pfd_fonts.load_all()
    except Exception:
        pass
    import tokens
    import solver_report
    from flowsheet_qt import FlowsheetMainWindow
    from block_inspector import BlockInspectorPanel
    os.makedirs(OUT, exist_ok=True)

    win = FlowsheetMainWindow()
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    win._on_theme_changed()
    win.show()
    if not solo_lienzo:
        _lienzo(app, win, "sugar", f"a8_sugar_lienzo_antes_{tema}.png")
    result = _lienzo(app, win, "lazo_vapor_azucar",
                     f"a8_sugar_lienzo_despues_{tema}.png")
    if solo_lienzo:
        win.close()
        return
    if psv_antes:
        _inspectores(app, win, tema, PSV_ANTES)
        win.close()
        return
    dlg = solver_report._build_dialog(solver_report.build_report(result),
                                      result.summary())
    dlg.resize(680, 760)
    dlg.show()
    for _ in range(3):
        app.processEvents()
    dlg.grab().save(os.path.join(OUT, f"a8_sugar_informe_{tema}.png"))
    dlg.close()
    _inspectores(app, win, tema, INSPECTOR)
    win.close()


def _inspectores(app, win, tema, lista):
    from block_inspector import BlockInspectorPanel
    for nombre, archivo, seccion, alto in lista:
        b = next(x for x in win.fs.blocks.values() if x.name == nombre)
        panel = BlockInspectorPanel()
        panel.load_block(b, win.fs, lambda: None)
        panel.resize(600, alto)
        panel.show()
        panel._switch_section(seccion)
        app.processEvents()
        app.processEvents()
        panel.grab().save(os.path.join(OUT, f"a8_sugar_{archivo}_{tema}.png"))
        panel.close()


if __name__ == "__main__":
    main(sys.argv[1], solo_lienzo="--lienzo" in sys.argv,
         psv_antes="--psv-antes" in sys.argv)

#!/usr/bin/env python3
"""
tools/capturas_a4.py — capturas offscreen de A4 (lazo de vapor lácteo).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()),
sin estilos nuevos: el lienzo completo del ejemplo `lazo_vapor_lacteo`, el
informe del solver y el inspector de tres bloques clave (desaireador
DA-101, trampa ST-107 y mirilla FG-107).

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_a4.py claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_a4.py oscuro

Salida: docs/capturas/a4_{lienzo,informe,inspector_<bloque>}_<tema>.png
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")
INSPECTOR = (("DA-101", "desaireador", "especial", 900),
             ("ST-107", "trampa", "especial", 900),
             ("FG-107", "mirilla", "especial", 760))


def main(tema):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    try:
        import pfd_fonts
        pfd_fonts.load_all()
    except Exception:
        pass
    import tokens
    import examples_registry
    import flowsheet_solver as fsv
    import solver_report
    from flowsheet_qt import FlowsheetMainWindow
    from block_inspector import BlockInspectorPanel
    os.makedirs(OUT, exist_ok=True)

    from PySide6.QtCore import QRectF, Qt
    from flowsheet_qt import BlockItem
    win = FlowsheetMainWindow()
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    win._on_theme_changed()
    win.show()
    win.fs = examples_registry.load_example("lazo_vapor_lacteo")
    result = fsv.solve(win.fs)
    win._rebuild_scene()
    app.processEvents()
    # La pantalla offscreen mide 800×600: el lienzo (34 bloques) no se lee
    # a ese tamaño.  Se toma el mismo QGraphicsView de la ventana, suelto y
    # a 2000×1250, encuadrado sobre bloques y corrientes (zoom_fit solo mira
    # los bloques y deja afuera los muñones de borde).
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
    view.fitInView(caja.adjusted(-240, -40, 420, 160), Qt.KeepAspectRatio)
    pal = getattr(win, "_palette_widget", None)
    if pal is not None:
        pal.move(14, 14)          # posición de arranque de la paleta
    for _ in range(3):
        app.processEvents()
    view.grab().save(os.path.join(OUT, f"a4_lienzo_{tema}.png"))

    dlg = solver_report._build_dialog(solver_report.build_report(result),
                                      result.summary())
    dlg.resize(680, 760)
    dlg.show()
    for _ in range(3):
        app.processEvents()
    dlg.grab().save(os.path.join(OUT, f"a4_informe_{tema}.png"))
    dlg.close()

    for nombre, archivo, seccion, alto in INSPECTOR:
        b = next(x for x in win.fs.blocks.values() if x.name == nombre)
        panel = BlockInspectorPanel()
        panel.load_block(b, win.fs, lambda: None)
        panel.resize(600, alto)
        panel.show()
        panel._switch_section(seccion)
        app.processEvents()
        app.processEvents()
        panel.grab().save(os.path.join(
            OUT, f"a4_inspector_{archivo}_{tema}.png"))
        panel.close()
    win.close()


if __name__ == "__main__":
    main(sys.argv[1])

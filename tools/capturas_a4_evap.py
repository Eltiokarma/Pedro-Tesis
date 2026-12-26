#!/usr/bin/env python3
"""
tools/capturas_a4_evap.py — capturas offscreen de los evaporadores en el
lazo de vapor lácteo (A4).

Mismo método que tools/capturas_a4.py (QT_QPA_PLATFORM=offscreen,
widget.grab(), sin estilos nuevos): el lienzo completo de
`lazo_vapor_lacteo` y el inspector (sección Diagnóstico) del evaporador
EV-101.  «Antes» se corre contra una copia de main sin este cambio: el
lazo todavía no tiene evaporadores y el inspector es el de EV-101 en
`leche_gloria` (calor como duty del bloque).  «Después» es el árbol
actual: EV-101 del lazo, con vapor de calefacción conectado.

USO (un proceso por tema y por árbol):
    QT_QPA_PLATFORM=offscreen python tools/capturas_a4_evap.py claro despues
    QT_QPA_PLATFORM=offscreen python tools/capturas_a4_evap.py oscuro despues
    QT_QPA_PLATFORM=offscreen python tools/capturas_a4_evap.py claro antes \\
        --raiz /ruta/a/main
Salida: docs/capturas/a4_evap_{lienzo,inspector}_<momento>_<tema>.png
(siempre en el árbol de este script).
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(_AQUI, "docs", "capturas")


def main(tema, momento, raiz):
    if raiz not in sys.path:
        sys.path.insert(0, raiz)
    os.chdir(raiz)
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
    from flowsheet_qt import FlowsheetMainWindow, BlockItem
    from block_inspector import BlockInspectorPanel
    from PySide6.QtCore import QRectF, Qt
    os.makedirs(OUT, exist_ok=True)

    win = FlowsheetMainWindow()
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    win._on_theme_changed()
    win.show()
    win.fs = examples_registry.load_example("lazo_vapor_lacteo")
    fsv.solve(win.fs)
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
    view.fitInView(caja.adjusted(-240, -40, 420, 160), Qt.KeepAspectRatio)
    pal = getattr(win, "_palette_widget", None)
    if pal is not None:
        pal.move(14, 14)
    for _ in range(3):
        app.processEvents()
    view.grab().save(os.path.join(
        OUT, f"a4_evap_lienzo_{momento}_{tema}.png"))

    fs = win.fs
    if not any(b.name == "EV-101" for b in fs.blocks.values()):
        fs = examples_registry.load_example("leche_gloria")
        fsv.solve(fs)
    b = next(x for x in fs.blocks.values() if x.name == "EV-101")
    panel = BlockInspectorPanel()
    panel.load_block(b, fs, lambda: None)
    panel.resize(600, 900)
    panel.show()
    panel._switch_section("diagnostico")
    app.processEvents()
    app.processEvents()
    panel.grab().save(os.path.join(
        OUT, f"a4_evap_inspector_{momento}_{tema}.png"))
    panel.close()
    win.close()


if __name__ == "__main__":
    args = sys.argv[1:]
    raiz = _AQUI
    if "--raiz" in args:
        i = args.index("--raiz")
        raiz = os.path.abspath(args[i + 1])
        del args[i:i + 2]
    main(args[0], args[1], raiz)

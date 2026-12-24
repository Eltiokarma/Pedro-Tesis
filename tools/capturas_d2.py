#!/usr/bin/env python3
"""
tools/capturas_d2.py — capturas offscreen de D2 (ejemplo de compresor axial).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()),
sin estilos nuevos, el lienzo del ejemplo `axial_compressor` y el
inspector del compresor K-101 (secciones «Termodinámica», «Sizing» y
«Diagnóstico»).

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_d2.py claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_d2.py oscuro

Salida: docs/capturas/d2_{lienzo,inspector_termo,inspector_sizing,
inspector_diagnostico}_<tema>.png
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")


def main(tema):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import tokens
    import examples_registry
    import flowsheet_solver as fsv
    from flowsheet_qt import FlowsheetMainWindow
    from block_inspector import BlockInspectorPanel
    os.makedirs(OUT, exist_ok=True)

    win = FlowsheetMainWindow()
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    win._on_theme_changed()
    win.resize(1200, 700)
    win.show()
    win.fs = examples_registry.load_example("axial_compressor")
    fsv.solve(win.fs)
    win._rebuild_scene()
    app.processEvents()
    win.view.zoom_fit()
    app.processEvents()
    win.view.grab().save(os.path.join(OUT, f"d2_lienzo_{tema}.png"))

    k = next(b for b in win.fs.blocks.values() if b.name == "K-101")
    for seccion in ("termo", "sizing", "diagnostico"):
        panel = BlockInspectorPanel()
        panel.load_block(k, win.fs, lambda: None)
        panel.resize(600, 900)
        panel.show()
        panel._switch_section(seccion)
        app.processEvents(); app.processEvents()
        panel.grab().save(os.path.join(
            OUT, f"d2_inspector_{seccion}_{tema}.png"))
        panel.close()
    win.close()


if __name__ == "__main__":
    main(sys.argv[1])

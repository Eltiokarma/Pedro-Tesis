#!/usr/bin/env python3
"""
tools/capturas_fp.py — capturas offscreen del factor de presión de
recipientes (Forma 2 de Turton, docs/FP_RECIPIENTES.md).

Mismo método que tools/capturas_a2_6.py: Qt offscreen
(QT_QPA_PLATFORM=offscreen, widget.grab()), tema claro y oscuro, un
proceso por tema.  Carga `ammonia`, lo resuelve y captura la Ficha técnica
del inspector de V-101 (recipiente vertical de 18 m³ a 199 barg).  Antes:
FP 1,49 (coeficientes de intercambiador recortados a 140 barg); después:
FP ≈ 43 con D estimado desde el volumen (L/D = 3, supuesto).

USO:
    QT_QPA_PLATFORM=offscreen python tools/capturas_fp.py antes claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_fp.py despues oscuro

Salida: docs/capturas/fp_ficha_v101_<etapa>_<tema>.png
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")


def main(etapa, tema, out=OUT):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import tokens
    import examples_registry as reg
    import flowsheet_solver as fsv
    from flowsheet_qt import FlowsheetMainWindow
    from block_inspector import BlockInspectorPanel
    os.makedirs(out, exist_ok=True)
    sufijo = f"{etapa}_{tema}"

    win = FlowsheetMainWindow()
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    win._on_theme_changed()
    win.fs = reg.load_example("ammonia")
    fsv.solve(win.fs)
    b = next(x for x in win.fs.blocks.values() if x.name == "V-101")

    panel = BlockInspectorPanel()
    panel.load_block(b, win.fs, lambda: None)
    panel.resize(560, 1500)
    panel.show()
    panel._switch_section("ficha")
    app.processEvents(); app.processEvents()
    # La subsección «Costos (bare module)» queda al pie de la ficha:
    # se baja el scroll del contenido hasta el final.
    from PySide6.QtWidgets import QScrollArea
    for sa in panel.findChildren(QScrollArea):
        sb = sa.verticalScrollBar()
        sb.setValue(sb.maximum())
    app.processEvents(); app.processEvents()
    panel.grab().save(os.path.join(out, f"fp_ficha_v101_{sufijo}.png"))
    panel.close()
    win.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], *(sys.argv[3:4]))

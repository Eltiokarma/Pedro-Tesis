#!/usr/bin/env python3
"""
tools/capturas_vapor_cobro.py — capturas offscreen del cobro de vapor de
las calderas (docs/A2_IF97_SOLVER.md, «Cobro de vapor de los bloques que
lo generan»).

Mismo método que tools/capturas_a2_6.py: Qt offscreen
(QT_QPA_PLATFORM=offscreen, widget.grab()), tema claro y oscuro, un
proceso por tema.  Se abre el panel económico del ejemplo boiler_ft, se
calcula y se captura el pane OPEX.  Corre sobre la base (antes: a la
caldera B-101 se le cobra vapor MP) y sobre la rama (después: se le cobra
fuel gas).

USO:
    QT_QPA_PLATFORM=offscreen python tools/capturas_vapor_cobro.py antes claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_vapor_cobro.py despues oscuro

Salida: docs/capturas/vapor_cobro_opex_<etapa>_<tema>.png (en la carpeta
indicada por CAPTURAS_OUT, si se define).
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.environ.get("CAPTURAS_OUT") or os.path.join(_ROOT, "docs", "capturas")


def main(etapa, tema):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import tokens
    import examples_registry as reg
    from flowsheet_qt import FlowsheetMainWindow
    from economics_panel import EconomicsPanel
    os.makedirs(OUT, exist_ok=True)

    win = FlowsheetMainWindow()
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    win._on_theme_changed()
    p = EconomicsPanel(reg.load_example("boiler_ft"))
    p.resize(1280, 860)
    p.show()
    p._run()
    p._rich.set_pane(2)                      # OPEX
    app.processEvents(); app.processEvents()
    p.grab().save(os.path.join(OUT, f"vapor_cobro_opex_{etapa}_{tema}.png"))
    p.close()
    win.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

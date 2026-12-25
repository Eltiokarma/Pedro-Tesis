#!/usr/bin/env python3
"""
tools/capturas_hornos.py — capturas offscreen del cobro de combustible de
los hornos de proceso (docs/A2_IF97_SOLVER.md, «Hornos de proceso:
combustible»).

Mismo método que tools/capturas_vapor_cobro.py: Qt offscreen
(QT_QPA_PLATFORM=offscreen, widget.grab()), tema claro y oscuro, un
proceso por tema.  Se abre el panel económico del ejemplo talara, se
calcula y se captura el pane OPEX.  Corre sobre la base (antes: a los
hornos F-HTN, F-HTF y F-101 se les cobra vapor HP) y sobre la rama
(después: fuel gas).

USO:
    QT_QPA_PLATFORM=offscreen python tools/capturas_hornos.py antes claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_hornos.py despues oscuro

Salida: docs/capturas/hornos_opex_<etapa>_<tema>.png (en la carpeta
indicada por CAPTURAS_OUT, si se define).  CAPTURAS_EJEMPLO y
CAPTURAS_PREFIJO cambian el ejemplo y el nombre (las del servicio
factible y los interenfriadores: methanol, hornos_factible_capex y
hornos_factible_opex con CAPTURAS_PANE=1 o 2).
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

EJEMPLO = os.environ.get("CAPTURAS_EJEMPLO", "talara")
PREFIJO = os.environ.get("CAPTURAS_PREFIJO", "hornos_opex")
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
    p = EconomicsPanel(reg.load_example(EJEMPLO))
    p.resize(1280, 860)
    p.show()
    p._run()
    p._rich.set_pane(int(os.environ.get("CAPTURAS_PANE", "2")))  # 2 = OPEX
    app.processEvents(); app.processEvents()
    p.grab().save(os.path.join(OUT, f"{PREFIJO}_{etapa}_{tema}.png"))
    p.close()
    win.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

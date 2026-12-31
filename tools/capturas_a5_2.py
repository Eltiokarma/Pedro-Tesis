#!/usr/bin/env python3
"""
tools/capturas_a5_2.py — capturas offscreen del panel de ahorro de vapor
(roadmap A5.2).

Mismo método que tools/capturas_vapor_cobro.py: Qt offscreen
(QT_QPA_PLATFORM=offscreen, widget.grab()), tema claro y oscuro, un
proceso por tema.  Se abre el panel económico de ``lazo_vapor_lacteo``.

  · antes   (main): el panel económico tal como abre, sin el pane.
  · despues (rama): el pane «Ahorro de vapor» antes de calcular, después
    de calcular (comparador de steam_savings, ~15 s) y el mensaje de un
    flowsheet sin lazo (``methanol``).

USO:
    QT_QPA_PLATFORM=offscreen python tools/capturas_a5_2.py antes claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_a5_2.py despues oscuro

Salida: docs/capturas/a5_2_*_<etapa>_<tema>.png (en la carpeta indicada
por CAPTURAS_OUT, si se define).
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.environ.get("CAPTURAS_OUT") or os.path.join(_ROOT, "docs", "capturas")
TAM = (900, 900)


def _grab(app, w, nombre):
    app.processEvents(); app.processEvents()
    w.grab().save(os.path.join(OUT, nombre))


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
    suf = f"{etapa}_{tema}"
    p = EconomicsPanel(reg.load_example("lazo_vapor_lacteo"))
    p.resize(*TAM)
    p.show()
    if etapa == "antes":
        _grab(app, p, f"a5_2_panel_{suf}.png")
        p.close(); win.close()
        return
    pane = p._vapor_pane
    p._rich.set_pane(p._rich.PANE_VAPOR)
    _grab(app, p, f"a5_2_pane_vacio_{suf}.png")
    pane.calcular_sync()
    _grab(app, p, f"a5_2_pane_calculado_{suf}.png")
    # Mismo pane, desplazado al final (tabla de medidas y supuestos).
    sa = p._rich._vapor_scroll
    sa.verticalScrollBar().setValue(sa.verticalScrollBar().maximum())
    _grab(app, p, f"a5_2_pane_medidas_{suf}.png")
    p.close()
    # Sin lazo de vapor.
    q = EconomicsPanel(reg.load_example("methanol"))
    q.resize(*TAM)
    q.show()
    q._rich.set_pane(q._rich.PANE_VAPOR)
    _grab(app, q, f"a5_2_pane_sin_lazo_{suf}.png")
    q.close()
    win.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

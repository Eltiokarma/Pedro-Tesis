#!/usr/bin/env python3
"""
tools/capturas_decantador.py — capturas offscreen de la tabla de corrientes
del ejemplo `solvent_rec` (centrífuga-decantador CF-101 sin puertos de fase).

«Antes» con CAPTURAS_CODIGO=<worktree de main>: S-hexano sale con agua pura
y S-agua con el hexano.  «Después» con la rama: cada salida lleva su fase.
Un proceso por tema:
    QT_QPA_PLATFORM=offscreen python tools/capturas_decantador.py despues claro
Salida: docs/capturas/decantador_corrientes_<etapa>_<tema>.png
"""
import json
import os
import sys
import warnings

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ROOT = os.environ.get("CAPTURAS_CODIGO", _AQUI)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
OUT = os.path.join(_AQUI, "docs", "capturas")


def main(etapa, tema):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import tokens
    import flowsheet_model as fm
    import flowsheet_solver as fsv
    from flowsheet_qt import FlowsheetMainWindow
    os.makedirs(OUT, exist_ok=True)
    # El tema se fija ANTES de construir la ventana: la tabla de corrientes
    # toma sus colores al crearse.
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    win = FlowsheetMainWindow()
    win._on_theme_changed()
    win.resize(1300, 760)
    win.show()
    path = os.path.join(_ROOT, "data", "examples", "solvent_rec.json")
    with open(path, encoding="utf-8") as fh:
        win.fs = fm.Flowsheet.from_dict(json.load(fh))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fsv.solve(win.fs)
    win._rebuild_scene()
    dock = win.streams_dock
    dock.show()
    dock.resize(1300, 470)
    dock.setFloating(True)
    dock.resize(1300, 470)
    dock.refresh()
    app.processEvents(); app.processEvents()
    dock.widget().grab().save(
        os.path.join(OUT, f"decantador_corrientes_{etapa}_{tema}.png"))
    win.close()


if __name__ == "__main__":
    main(*sys.argv[1:3])

#!/usr/bin/env python3
"""
tools/capturas_t_salida.py — capturas offscreen de la T de salida de
separadores mecánicos (auditoría solver 2, hallazgo 2) en el ejemplo
`cyclone`.

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()),
sin estilos nuevos, la tabla de corrientes y el informe del solver.  El
mismo guion sirve para «antes» y «después»: con --codigo se importa el
solver de otro árbol (p. ej. un worktree de origin/main).

USO (un proceso por tema):
    QT_QPA_PLATFORM=offscreen python tools/capturas_t_salida.py despues claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_t_salida.py antes oscuro \
        --codigo /ruta/al/worktree_de_main

Salida: docs/capturas/t_salida_{corrientes,informe}_<etapa>_<tema>.png
"""
import argparse
import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(_ROOT, "docs", "capturas")


def main(etapa, tema, codigo=None):
    raiz = os.path.abspath(codigo) if codigo else _ROOT
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from PySide6.QtWidgets import QApplication, QMainWindow
    app = QApplication.instance() or QApplication([])
    try:
        import pfd_fonts
        pfd_fonts.load_all()
    except Exception:
        pass
    import tokens
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    tokens._PrefsBus.emit()
    import flowsheet_solver as fsv
    import solver_report
    from flowsheet_model import Flowsheet
    from streams_table import StreamsTableDock
    os.makedirs(OUT, exist_ok=True)
    sufijo = f"{etapa}_{tema}"

    with open(os.path.join(raiz, "data", "examples", "cyclone.json"),
              encoding="utf-8") as fh:
        fs = Flowsheet.from_dict(json.load(fh))
    result = fsv.solve(fs)
    fsv.assign_stream_numbers(fs)

    class _Editor:
        pass
    editor = _Editor()
    editor.fs = fs
    win = QMainWindow()
    dock = StreamsTableDock(win, editor)
    dock.refresh()
    dock.setFloating(True)
    dock.resize(1100, 300)
    dock.show()
    for _ in range(3):
        app.processEvents()
    dock.grab().save(os.path.join(OUT, f"t_salida_corrientes_{sufijo}.png"))
    dock.close()

    dlg = solver_report._build_dialog(solver_report.build_report(result),
                                      result.summary())
    dlg.resize(620, 640)
    dlg.show()
    for _ in range(3):
        app.processEvents()
    dlg.grab().save(os.path.join(OUT, f"t_salida_informe_{sufijo}.png"))
    dlg.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etapa", choices=("antes", "despues"))
    ap.add_argument("tema", choices=("claro", "oscuro"))
    ap.add_argument("--codigo", default=None)
    a = ap.parse_args()
    main(a.etapa, a.tema, a.codigo)

#!/usr/bin/env python3
"""
tools/capturas_d4.py — capturas offscreen de D4 (centrífuga).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()),
sin estilos nuevos, el informe del solver y la sección «Propiedades» del
inspector de la corriente S-slurry del ejemplo `centrifuge`.  El mismo
guion sirve para «antes» y «después»: se le pasa el JSON del ejemplo.

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_d4.py despues claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_d4.py antes oscuro \
        --json /ruta/al/centrifuge_de_main.json

Salida: docs/capturas/d4_{informe,corriente}_<etapa>_<tema>.png
"""
import argparse
import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")


def _cargar(ruta_json):
    from flowsheet_model import Flowsheet
    if ruta_json:
        with open(ruta_json, encoding="utf-8") as fh:
            return Flowsheet.from_dict(json.load(fh))
    import examples_registry
    return examples_registry.load_example("centrifuge")


def main(etapa, tema, ruta_json=None):
    from PySide6.QtWidgets import QApplication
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
    from stream_inspector import StreamInspectorPanel
    os.makedirs(OUT, exist_ok=True)
    sufijo = f"{etapa}_{tema}"

    fs = _cargar(ruta_json)
    result = fsv.solve(fs)

    dlg = solver_report._build_dialog(solver_report.build_report(result),
                                      result.summary())
    dlg.resize(620, 640)
    dlg.show()
    for _ in range(3):
        app.processEvents()
    dlg.grab().save(os.path.join(OUT, f"d4_informe_{sufijo}.png"))
    dlg.close()

    s = next(x for x in fs.streams.values() if x.name == "S-slurry")
    panel = StreamInspectorPanel()
    panel.load_stream(s, fs)
    panel.resize(720, 760)
    panel.show()
    panel._switch_section("propiedades")
    for _ in range(3):
        app.processEvents()
    panel.grab().save(os.path.join(OUT, f"d4_corriente_{sufijo}.png"))
    panel.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etapa", choices=("antes", "despues"))
    ap.add_argument("tema", choices=("claro", "oscuro"))
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    main(a.etapa, a.tema, a.json)

#!/usr/bin/env python3
"""
tools/capturas_d4_3.py — capturas offscreen de D4.3 (inspector de corrientes).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()) la
sección «Propiedades» del inspector para dos corrientes ya resueltas:
`S-slurry` de `centrifuge` (agua + caliza, la que cambia) y `S-caldo` de
`dist_eth_az` (etanol + agua, todo en thermo_db: no debe cambiar).  El mismo guion sirve para
«antes» y «después»: se corre en el commit que corresponda.

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_d4_3.py despues claro

Salida: docs/capturas/d4_3_{slurry,caldo}_<etapa>_<tema>.png
"""
import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")
CORRIENTES = (("centrifuge", "S-slurry", "slurry"),
              ("dist_eth_az", "S-caldo", "caldo"))


def main(etapa, tema, out=OUT):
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
    import examples_registry
    import flowsheet_solver as fsv
    from stream_inspector import StreamInspectorPanel
    os.makedirs(out, exist_ok=True)

    for ejemplo, nombre, corto in CORRIENTES:
        fs = examples_registry.load_example(ejemplo)
        fsv.solve(fs)
        s = next(x for x in fs.streams.values() if x.name == nombre)
        panel = StreamInspectorPanel()
        panel.load_stream(s, fs)
        panel.resize(900, 760)
        panel.show()
        panel._switch_section("propiedades")
        for _ in range(3):
            app.processEvents()
        panel.grab().save(os.path.join(out, f"d4_3_{corto}_{etapa}_{tema}.png"))
        panel.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etapa", choices=("antes", "despues"))
    ap.add_argument("tema", choices=("claro", "oscuro"))
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    main(a.etapa, a.tema, a.out)

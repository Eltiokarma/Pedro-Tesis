#!/usr/bin/env python3
"""
tools/capturas_d3_1.py — capturas offscreen de D3.1 (Underwood con θ entre
los claves y base molar en FUG).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()) la
sección «Diagnóstico» del inspector de bloque para la columna T-101 de
`ethanol` (R_min recortado a 0 antes de D3.1) y de `ethylene_crk` (R_min
con la raíz equivocada).  El mismo guion sirve para «antes» y «después»:
se corre en el commit que corresponda (para «antes», desde una copia de
`main` con --out apuntando a docs/capturas de esta rama).

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_d3_1.py despues claro

Salida: docs/capturas/d3_1_<ejemplo>_<etapa>_<tema>.png
"""
import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")
COLUMNAS = (("ethanol", "T-101"), ("ethylene_crk", "T-101"))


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
    from block_inspector import BlockInspectorPanel
    os.makedirs(out, exist_ok=True)

    for ejemplo, nombre in COLUMNAS:
        fs = examples_registry.load_example(ejemplo)
        fsv.solve(fs)
        b = next(x for x in fs.blocks.values() if x.name == nombre)
        panel = BlockInspectorPanel()
        panel.load_block(b, fs, lambda: None)
        panel.resize(620, 2400)
        panel.show()
        panel._switch_section("diagnostico")
        for _ in range(3):
            app.processEvents()
        panel.grab().save(os.path.join(out, f"d3_1_{ejemplo}_{etapa}_{tema}.png"))
        panel.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etapa", choices=("antes", "despues"))
    ap.add_argument("tema", choices=("claro", "oscuro"))
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    main(a.etapa, a.tema, a.out)

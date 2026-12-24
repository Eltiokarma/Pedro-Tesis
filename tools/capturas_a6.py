#!/usr/bin/env python3
"""
tools/capturas_a6.py — capturas offscreen del inspector de la PSV (A6.1).

Reusa el flowsheet de tools/capturas_a3.py (vapor saturado a 10 bar
contra una PSV ajustada a 9 bar a, carga 1 500 kg/h, capacidad
2 000 kg/h; números de demostración) y guarda el inspector de la PSV en
«Diagnóstico» y en «Modo especial».  El mismo guion corre sobre main
(antes: sin área de orificio) y sobre la rama (después).

USO (un proceso por tema):
    QT_QPA_PLATFORM=offscreen python tools/capturas_a6.py despues claro

Salida: docs/capturas/a6_inspector_psv{,_especial}_<etapa>_<tema>.png y,
solo en «despues», a6_inspector_psv_aviso_despues_<tema>.png (capacidad
declarada 1 000 kg/h, menor que la carga).
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_ROOT, os.path.join(_ROOT, "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

OUT = os.path.join(_ROOT, "docs", "capturas")


def main(etapa, tema):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import tokens
    import flowsheet_solver as fsv
    from capturas_a3 import _flowsheet
    from block_inspector import BlockInspectorPanel
    os.makedirs(OUT, exist_ok=True)
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    fs = _flowsheet()
    fsv.solve(fs)
    sufijo = f"{etapa}_{tema}"
    panel = BlockInspectorPanel()
    panel.load_block(fs.blocks[2], fs, lambda: None)
    panel.resize(560, 1400)
    panel.show()
    for seccion, nombre in (("diagnostico", "a6_inspector_psv"),
                            ("especial", "a6_inspector_psv_especial")):
        panel._switch_section(seccion)
        app.processEvents(); app.processEvents()
        panel.grab().save(os.path.join(OUT, f"{nombre}_{sufijo}.png"))
    panel.close()
    if etapa != "despues":
        return
    # Aviso: capacidad declarada (1 000 kg/h) menor que la carga.
    fs.blocks[2].psv_capacity_kg_h = 1000.0
    fsv.solve(fs)
    panel = BlockInspectorPanel()
    panel.load_block(fs.blocks[2], fs, lambda: None)
    panel.resize(560, 1400)
    panel.show()
    panel._switch_section("diagnostico")
    app.processEvents(); app.processEvents()
    panel.grab().save(os.path.join(OUT, f"a6_inspector_psv_aviso_{sufijo}.png"))
    panel.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

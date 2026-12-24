#!/usr/bin/env python3
"""
tools/capturas_d2_2.py — capturas offscreen de la propuesta D2.2 (costo
fuera del rango de la correlación) sobre el ejemplo `axial_compressor`.

Captura el inspector de K-101 (sección «Identidad», donde están S y su
rango) y el diálogo «Resultado del solver», en tema claro y oscuro.
«Antes» se corre con CAPTURAS_CODIGO=<worktree de main> (S recortado a
3000 kW, sin aviso); «después», con el código de la rama.

USO (un proceso por tema):
    QT_QPA_PLATFORM=offscreen python tools/capturas_d2_2.py despues claro
Salida: docs/capturas/d2_2_{inspector,informe}_<etapa>_<tema>.png
"""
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
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    import examples_registry
    import flowsheet_solver as fsv
    import solver_report as sr
    from block_inspector import BlockInspectorPanel
    os.makedirs(OUT, exist_ok=True)
    suf = f"{etapa}_{tema}"
    fs = examples_registry.load_example("axial_compressor")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = fsv.solve(fs)
    k = next(b for b in fs.blocks.values() if b.name == "K-101")
    panel = BlockInspectorPanel()
    panel.load_block(k, fs, lambda: None)
    panel.resize(760, 700)
    panel.show()
    panel._switch_section("identidad")
    app.processEvents(); app.processEvents()
    panel.grab().save(os.path.join(OUT, f"d2_2_inspector_{suf}.png"))
    panel.close()
    dlg = sr._build_dialog(sr.build_report(res, []), res.summary())
    dlg.resize(620, 900)
    dlg.show()
    app.processEvents()
    # abre la tarjeta de «Conciencia física» (arranca colapsada)
    from PySide6.QtWidgets import QPushButton
    # la primera tarjeta es la de conciencia física
    btns = [b for b in dlg.findChildren(QPushButton)
            if b.text().startswith("▸ Ver")]
    if btns:
        btns[0].click()
    app.processEvents(); app.processEvents()
    dlg.grab().save(os.path.join(OUT, f"d2_2_informe_{suf}.png"))
    dlg.close()


if __name__ == "__main__":
    main(*sys.argv[1:3])

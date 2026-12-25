#!/usr/bin/env python3
"""
tools/capturas_henry.py — capturas offscreen de D3.6 (ley de Henry en el flash).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()),
sin estilos nuevos:
  · la sección «Composición» del inspector del destilado S-EtOH de
    `ethanol` (CO₂ 35,5 % → 1,9 %);
  · el informe del solver de `rxn_flash_col` (aviso de Henry fuera de rango).
El mismo guion sirve para «antes» y «después»: con --raiz se importan los
módulos de otra copia del repo (p. ej. la rama base) y las imágenes se
guardan igual en docs/capturas de esta copia.

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_henry.py despues claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_henry.py antes oscuro \
        --raiz /ruta/a/la/rama/base

Salida: docs/capturas/henry_{corriente,informe}_<etapa>_<tema>.png
"""
import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(_ROOT, "docs", "capturas")


def main(etapa, tema, raiz=None):
    sys.path.insert(0, os.path.abspath(raiz) if raiz else _ROOT)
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
    import solver_report
    from stream_inspector import StreamInspectorPanel
    os.makedirs(OUT, exist_ok=True)
    sufijo = f"{etapa}_{tema}"

    fs = examples_registry.load_example("ethanol")
    fsv.solve(fs)
    s = next(x for x in fs.streams.values() if x.name == "S-EtOH")
    panel = StreamInspectorPanel()
    panel.load_stream(s, fs)
    panel.resize(720, 760)
    panel.show()
    panel._switch_section("composicion")
    for _ in range(3):
        app.processEvents()
    panel.grab().save(os.path.join(OUT, f"henry_corriente_{sufijo}.png"))
    panel.close()

    fs = examples_registry.load_example("rxn_flash_col")
    result = fsv.solve(fs)
    dlg = solver_report._build_dialog(solver_report.build_report(result),
                                      result.summary())
    dlg.resize(620, 760)
    dlg.show()
    for _ in range(3):
        app.processEvents()
    # Se despliega la tarjeta «Conciencia física del solver», donde caen
    # los avisos, y se lleva a la vista.
    from PySide6.QtWidgets import QLabel, QPushButton, QScrollArea
    for btn in dlg.findChildren(QPushButton):
        card = btn.parentWidget()
        if btn.text().startswith("▸ Ver") and any(
                "Conciencia" in lbl.text() for lbl in card.findChildren(QLabel)):
            btn.click()
            for _ in range(3):
                app.processEvents()
            for area in dlg.findChildren(QScrollArea):
                area.ensureWidgetVisible(card, 0, 0)
    for _ in range(3):
        app.processEvents()
    dlg.grab().save(os.path.join(OUT, f"henry_informe_{sufijo}.png"))
    dlg.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etapa", choices=("antes", "despues"))
    ap.add_argument("tema", choices=("claro", "oscuro"))
    ap.add_argument("--raiz", default=None)
    a = ap.parse_args()
    main(a.etapa, a.tema, a.raiz)

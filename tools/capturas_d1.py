#!/usr/bin/env python3
"""
tools/capturas_d1.py — capturas offscreen de D1 (entalpía residual).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()),
sin estilos nuevos:
  · la sección «Propiedades» del inspector de S-3 del ejemplo `methanol`
    (gas de síntesis a 260 °C y 80 bar: cambia la «h específica»);
  · el informe del solver de `hda` (avisos [W-EOS-RESIDUAL] de S-2 y S-8).
El mismo guion sirve para «antes» y «después»: con --raiz se importan los
módulos de otra copia del repo (p. ej. la rama base) y las imágenes se
guardan igual en docs/capturas de esta copia.

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_d1.py despues claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_d1.py antes oscuro \
        --raiz /ruta/a/la/rama/base

Salida: docs/capturas/d1_{corriente,informe}_<etapa>_<tema>.png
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

    fs = examples_registry.load_example("methanol")
    fsv.solve(fs)
    s = next(x for x in fs.streams.values() if x.name == "S-3")
    panel = StreamInspectorPanel()
    panel.load_stream(s, fs)
    panel.resize(720, 760)
    panel.show()
    panel._switch_section("propiedades")
    for _ in range(3):
        app.processEvents()
    panel.grab().save(os.path.join(OUT, f"d1_corriente_{sufijo}.png"))
    panel.close()

    fs = examples_registry.load_example("hda")
    result = fsv.solve(fs)
    dlg = solver_report._build_dialog(solver_report.build_report(result),
                                      result.summary())
    dlg.resize(620, 760)
    dlg.show()
    for _ in range(3):
        app.processEvents()
    # Se despliega la tarjeta «Conciencia física del solver», donde caen
    # los avisos [W-EOS-RESIDUAL], y se lleva a la vista.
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
    dlg.grab().save(os.path.join(OUT, f"d1_informe_{sufijo}.png"))
    dlg.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etapa", choices=("antes", "despues"))
    ap.add_argument("tema", choices=("claro", "oscuro"))
    ap.add_argument("--raiz", default=None)
    a = ap.parse_args()
    main(a.etapa, a.tema, a.raiz)

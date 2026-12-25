#!/usr/bin/env python3
"""
tools/capturas_separador_vl.py — capturas offscreen del separador V-L
(auditoría solver 2, hallazgos 3 y 8).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()),
sin estilos nuevos, la sección «Propiedades» del inspector de la purga
S-purga del ejemplo `ammonia` (fase y entalpía).  El mismo guion sirve para
«antes» y «después»: para «antes» se corre una copia desde un checkout de
main con --out apuntando a docs/capturas de esta rama.

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_separador_vl.py despues claro
    QT_QPA_PLATFORM=offscreen python /ruta/main/tools/capturas_separador_vl.py \
        antes oscuro --out docs/capturas

Salida: docs/capturas/separador_vl_purga_<etapa>_<tema>.png
"""
import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


def main(etapa, tema, out):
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

    fs = examples_registry.load_example("ammonia")
    fsv.solve(fs)
    s = next(x for x in fs.streams.values() if x.name == "S-purga")
    panel = StreamInspectorPanel()
    panel.load_stream(s, fs)
    panel.resize(720, 760)
    panel.show()
    panel._switch_section("propiedades")
    for _ in range(3):
        app.processEvents()
    panel.grab().save(os.path.join(
        out, f"separador_vl_purga_{etapa}_{tema}.png"))
    panel.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etapa", choices=("antes", "despues"))
    ap.add_argument("tema", choices=("claro", "oscuro"))
    ap.add_argument("--out", default=os.path.join(_ROOT, "docs", "capturas"))
    a = ap.parse_args()
    main(a.etapa, a.tema, os.path.abspath(a.out))

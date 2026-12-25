#!/usr/bin/env python3
"""
tools/capturas_a4_auto.py — capturas offscreen de «makeup y alimentación
automáticos» (A4): inspector del desaireador DA-101 y de la caldera B-101
del ejemplo `lazo_vapor_lacteo`, en «Diagnóstico».

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()),
sin estilos nuevos.  Las capturas «antes» se toman corriendo este mismo
script dentro de un checkout de main anterior (copiado a su tools/), con
A4_AUTO_OUT apuntando a docs/capturas de esta rama.

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_a4_auto.py claro despues
    QT_QPA_PLATFORM=offscreen python tools/capturas_a4_auto.py oscuro despues

Salida: docs/capturas/a4_auto_inspector_<bloque>_<etiqueta>_<tema>.png
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.environ.get("A4_AUTO_OUT") or os.path.join(_ROOT, "docs",
                                                    "capturas")
INSPECTOR = (("DA-101", "desaireador", "diagnostico", 1100),
             ("B-101", "caldera", "diagnostico", 1100))


def main(tema, etiqueta):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    try:
        import pfd_fonts
        pfd_fonts.load_all()
    except Exception:
        pass
    import tokens
    import examples_registry
    import flowsheet_solver as fsv
    from block_inspector import BlockInspectorPanel
    os.makedirs(OUT, exist_ok=True)
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    fs = examples_registry.load_example("lazo_vapor_lacteo")
    fsv.solve(fs)
    for nombre, archivo, seccion, alto in INSPECTOR:
        b = next(x for x in fs.blocks.values() if x.name == nombre)
        panel = BlockInspectorPanel()
        panel.load_block(b, fs, lambda: None)
        panel.resize(600, alto)
        panel.show()
        panel._switch_section(seccion)
        app.processEvents()
        app.processEvents()
        panel.grab().save(os.path.join(
            OUT, f"a4_auto_inspector_{archivo}_{etiqueta}_{tema}.png"))
        panel.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

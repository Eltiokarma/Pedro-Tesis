#!/usr/bin/env python3
"""
tools/capturas_c3d.py — capturas de la tarea C3d (intercambiador distribuido
al importar el lienzo en el editor Qt de redes).

Renderiza en Qt offscreen el diálogo REAL `DynamicNetworkDialog`, importa el
lienzo sintético de dos líquidos (`synthetic_two_fluid_flowsheet`: tolueno por
los tubos de E-1, agua por la coraza) y guarda un PNG por pestaña en
`docs/capturas/`.  Se corre una vez sobre la base («antes», modelo agrupado) y
otra con C3d («despues», `dynamic-heat-exchanger/v1` distribuido):

    QT_QPA_PLATFORM=offscreen python tools/capturas_c3d.py --sufijo antes
    QT_QPA_PLATFORM=offscreen python tools/capturas_c3d.py --sufijo despues

Casos:
  C3d_supuestos          Pestaña «Supuestos» tras importar el lienzo.
  C3d_intercambiadores   Pestaña de intercambiadores tras importar el lienzo.
"""
import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

SALIDA = os.path.join(_ROOT, "docs", "capturas")


def _app():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    try:
        import pfd_fonts
        pfd_fonts.load_all()
    except Exception:
        pass
    return app


def _guardar(widget, nombre, sufijo, app):
    widget.show()
    for _ in range(3):
        app.processEvents()
    os.makedirs(SALIDA, exist_ok=True)
    ruta = os.path.join(SALIDA, f"{nombre}_{sufijo}.png")
    widget.grab().save(ruta)
    print("  ", os.path.relpath(ruta, _ROOT))
    return ruta


def _importado():
    from dynamic_network_dialog import DynamicNetworkDialog
    from dynamic_pfd_network_examples import synthetic_two_fluid_flowsheet
    dlg = DynamicNetworkDialog()
    dlg.resize(1280, 760)
    dlg.import_flowsheet(synthetic_two_fluid_flowsheet())
    return dlg


def _pestana(dlg, texto):
    indice = next((i for i in range(dlg.tabs.count()) if dlg.tabs.tabText(i) == texto), None)
    if indice is not None:
        dlg.tabs.setCurrentIndex(indice)


def cap_supuestos(app, sufijo):
    dlg = _importado()
    _pestana(dlg, "Supuestos")
    _guardar(dlg, "C3d_supuestos", sufijo, app)
    dlg.close()


def cap_intercambiadores(app, sufijo):
    dlg = _importado()
    _pestana(dlg, "Intercambiadores")
    _guardar(dlg, "C3d_intercambiadores", sufijo, app)
    dlg.close()


CASOS = {"supuestos": cap_supuestos, "intercambiadores": cap_intercambiadores}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--sufijo", required=True, choices=("antes", "despues"))
    ap.add_argument("--casos", default=",".join(CASOS))
    args = ap.parse_args()
    app = _app()
    for clave in args.casos.split(","):
        CASOS[clave.strip()](app, args.sufijo)


if __name__ == "__main__":
    main()

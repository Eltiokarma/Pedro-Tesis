#!/usr/bin/env python3
"""
tools/capturas_c3.py — capturas de la tarea C3 (editor Qt de redes).

Renderiza en Qt offscreen el diálogo REAL `DynamicNetworkDialog` y guarda un
PNG por caso en `docs/capturas/`.  Se corre una vez sobre el código previo
(«antes», commit e0dbcfc) y otra sobre el código con C3 («despues»):

    QT_QPA_PLATFORM=offscreen python tools/capturas_c3.py --sufijo antes
    QT_QPA_PLATFORM=offscreen python tools/capturas_c3.py --sufijo despues

Casos:
  C3_editor_v2   Diálogo recién abierto con el ejemplo v2 por defecto
                 (`coupled_recirculation`): el caso que ya funcionaba.
  C3_editor_v3   Intento de abrir el ejemplo multifluido
                 `oil_water_recirculation` (v3).  Antes: el mensaje que
                 muestra «Abrir caso» al fallar.  Después: pestaña Fluidos.
  C3_editor_pfd  Importar el lienzo `hydraulic` (ejemplo del repo resuelto
                 por el solver estacionario).  Antes no existía la acción:
                 se captura el diálogo tal cual, sin botón para importarlo.
"""
import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

SALIDA = os.path.join(_ROOT, "docs", "capturas")
EJEMPLO_PFD = "hydraulic"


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


def _dialogo():
    from dynamic_network_dialog import DynamicNetworkDialog
    return DynamicNetworkDialog()


def cap_v2(app, sufijo):
    dlg = _dialogo()
    _guardar(dlg, "C3_editor_v2", sufijo, app)
    dlg.close()


def cap_v3(app, sufijo):
    import json
    dlg = _dialogo()
    ruta = os.path.join(_ROOT, "data", "network_multifluid_examples", "oil_water_recirculation.json")
    caso = json.loads(open(ruta, encoding="utf-8").read())
    try:
        dlg.set_case(caso, input_path=ruta)
        indice = next((i for i in range(dlg.tabs.count()) if dlg.tabs.tabText(i) == "Fluidos"), None)
        if indice is not None:
            dlg.tabs.setCurrentIndex(indice)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        # Lo mismo que hace «Abrir caso» (`_load_case`) cuando falla.
        dlg.status_label.setText(str(exc))
    _guardar(dlg, "C3_editor_v3", sufijo, app)
    dlg.close()


def cap_pfd(app, sufijo):
    dlg = _dialogo()
    if hasattr(dlg, "import_flowsheet"):
        from export_examples import _headless_mocks
        _headless_mocks()
        import examples_registry as reg
        import flowsheet_solver as fsv
        fs = reg.load_example(EJEMPLO_PFD)
        fsv.solve(fs)
        dlg.import_flowsheet(fs)
        indice = next((i for i in range(dlg.tabs.count()) if dlg.tabs.tabText(i) == "Supuestos"), None)
        if indice is not None:
            dlg.tabs.setCurrentIndex(indice)
    _guardar(dlg, "C3_editor_pfd", sufijo, app)
    dlg.close()


CASOS = {"v2": cap_v2, "v3": cap_v3, "pfd": cap_pfd}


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

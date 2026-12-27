#!/usr/bin/env python3
"""
tools/capturas_c1b.py — capturas de la tarea C1b (calibración Qt con v3).

Renderiza en Qt offscreen los diálogos REALES y guarda un PNG por caso en
`docs/capturas/`.  Se corre una vez sobre la base (b963087, «antes») y otra
con C1b («despues»):

    QT_QPA_PLATFORM=offscreen python tools/capturas_c1b.py --sufijo antes
    QT_QPA_PLATFORM=offscreen python tools/capturas_c1b.py --sufijo despues

Casos:
  C1b_piloto_v3      Piloto del tanque con el ejemplo del circuito cerrado
                     (v3): estado del botón «Calibrar con ensayos…».
  C1b_estudio_v3     Diálogo de calibración con la demostración v3 del repo
                     (`data/calibration_examples/thermal_loop/study.json`).
  C1b_resultados_v3  El mismo estudio ajustado (`calibrate_study` real, ~11 s)
                     y la pestaña Parámetros.
  C1b_rechazo_v3     Estudio que pide parámetros del circuito con casos v1:
                     el mensaje que muestra el diálogo al rechazarlo.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

SALIDA = os.path.join(_ROOT, "docs", "capturas")
ESTUDIO_V3 = os.path.join(_ROOT, "data", "calibration_examples", "thermal_loop", "study.json")
ESTUDIO_V1 = os.path.join(_ROOT, "data", "calibration_examples", "study.json")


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


def cap_piloto(app, sufijo):
    from dynamic_tank_dialog import DynamicTankDialog
    dlg = DynamicTankDialog()
    dlg.thermal_loop_example_button.click()
    app.processEvents()
    dlg.calibration_button.setFocus()
    dlg.show()
    for _ in range(3):
        app.processEvents()
    from PySide6.QtWidgets import QScrollArea
    for area in dlg.findChildren(QScrollArea):
        if area.widget() is not None and area.widget().isAncestorOf(dlg.calibration_button):
            area.ensureWidgetVisible(dlg.calibration_button, 50, 120)
    _guardar(dlg, "C1b_piloto_v3", sufijo, app)
    dlg.close()


def _calibracion():
    from dynamic_calibration_dialog import DynamicCalibrationDialog
    return DynamicCalibrationDialog()


def cap_estudio(app, sufijo):
    dlg = _calibracion()
    dlg.set_study(ESTUDIO_V3)
    _guardar(dlg, "C1b_estudio_v3", sufijo, app)
    dlg.close()


def cap_resultados(app, sufijo):
    from dynamic_calibration import calibrate_study
    dlg = _calibracion()
    dlg.set_study(ESTUDIO_V3)
    # El mismo cálculo que corre el hilo del diálogo, aquí en primer plano.
    dlg._calibration_finished(calibrate_study(ESTUDIO_V3))
    dlg._set_busy(False)  # lo que hace `_worker_finished` al terminar el hilo
    dlg.tabs.setCurrentWidget(dlg.parameter_table)
    _guardar(dlg, "C1b_resultados_v3", sufijo, app)
    dlg.close()


def cap_rechazo(app, sufijo):
    """Parámetros del circuito (solo v3) pedidos sobre los casos v1 del repo."""
    origen = os.path.dirname(ESTUDIO_V1)
    with tempfile.TemporaryDirectory() as tmp:
        for nombre in os.listdir(origen):
            if nombre.endswith((".json", ".csv")):
                shutil.copy(os.path.join(origen, nombre), tmp)
        with open(ESTUDIO_V1, encoding="utf-8") as fh:
            estudio = json.load(fh)
        estudio["parameters"] = [
            {"path": "utility_loop.ua_ambient_W_K", "initial": 22.0, "lower": 2.0, "upper": 120.0}]
        ruta = os.path.join(tmp, "study.json")
        with open(ruta, "w", encoding="utf-8") as fh:
            json.dump(estudio, fh)
        dlg = _calibracion()
        try:
            dlg.set_study(ruta)
        except ValueError as exc:
            # Lo mismo que hace el hilo de lectura del diálogo al fallar.
            dlg._task_failed(f"{type(exc).__name__}: {exc}")
        _guardar(dlg, "C1b_rechazo_v3", sufijo, app)
        dlg.close()


CASOS = {"piloto": cap_piloto, "estudio": cap_estudio,
         "resultados": cap_resultados, "rechazo": cap_rechazo}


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

#!/usr/bin/env python3
"""
tools/capturas_d3_2_fix.py — capturas de D3.2 (informe del solver).

Renderiza en Qt offscreen el diálogo REAL del informe del solver
(`solver_report._build_dialog`, el mismo que abre `show_solver_report`)
para ejemplos del repo resueltos por el solver, en tema claro y oscuro, y
guarda un PNG por caso en `docs/capturas/`.  Se corre una vez sobre el
código previo («antes») y otra sobre el arreglado («despues»):

    QT_QPA_PLATFORM=offscreen python tools/capturas_d3_2_fix.py --sufijo antes
    QT_QPA_PLATFORM=offscreen python tools/capturas_d3_2_fix.py --sufijo despues

Casos:
  hda     corregido (S-2 pasa a líquido; la columna T-101 a 1,013 bar): ya
          no tiene corrientes líquidas rotuladas vapor, así que desaparecen
          los dos avisos [W-EOS-RESIDUAL] de S-2 y S-8.
  smr_eq  pendiente (vapor de alimentación bajo su saturación, decisión de
          Karma): con el detector en `warning` pasa de «convergido» a
          «convergido con advertencias» y lista el aviso `phase_saturation`
          de S-mix.

El alto del diálogo se agranda hasta que entran todas las tarjetas, para
que la captura muestre el informe completo sin barra de desplazamiento.
"""
import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

SALIDA = os.path.join(_ROOT, "docs", "capturas")
CASOS = ("hda", "smr_eq")
TEMAS = ("light", "dark")


def _app():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    try:
        import pfd_fonts
        pfd_fonts.load_all()
    except Exception:
        pass
    return app


def _tema(nombre):
    import tokens
    tokens.apply_preferences(theme=nombre)
    tokens._PrefsBus.emit()


def _resolver(clave):
    from export_examples import _headless_mocks
    _headless_mocks()
    import examples_registry as reg
    import flowsheet_solver as fsv
    import flowsheet_validation as fval
    fs = reg.load_example(clave)
    result = fsv.solve(fs)
    return result, fval.validate_all_streams(fs)


def _capturar(app, clave, tema, sufijo):
    from PySide6.QtWidgets import QScrollArea
    import solver_report as sr
    _tema(tema)
    result, sem = _resolver(clave)
    dlg = sr._build_dialog(sr.build_report(result, sem), result.summary())
    dlg.show()
    for _ in range(3):
        app.processEvents()
    scroll = dlg.findChild(QScrollArea)
    falta = scroll.widget().sizeHint().height() - scroll.viewport().height()
    if falta > 0:
        dlg.resize(dlg.width(), dlg.height() + falta)
        for _ in range(3):
            app.processEvents()
    os.makedirs(SALIDA, exist_ok=True)
    nombre = "claro" if tema == "light" else "oscuro"
    ruta = os.path.join(SALIDA, f"d3_2_fix_{clave}_{nombre}_{sufijo}.png")
    dlg.grab().save(ruta)
    print("  ", os.path.relpath(ruta, _ROOT))
    dlg.close()
    return ruta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--sufijo", required=True,
                    help="«antes» o «despues» (va en el nombre del PNG)")
    args = ap.parse_args(argv)
    app = _app()
    for clave in CASOS:
        for tema in TEMAS:
            _capturar(app, clave, tema, args.sufijo)
    _tema("light")
    return 0


if __name__ == "__main__":
    sys.exit(main())

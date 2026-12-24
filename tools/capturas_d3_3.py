#!/usr/bin/env python3
"""
tools/capturas_d3_3.py — capturas de D3.3 (Cp con fuente de CaO y oleato).

Renderiza en Qt offscreen el diálogo REAL del informe del solver
(`solver_report._build_dialog`) de los ejemplos `cement` y `soap`, en tema
claro y oscuro, y guarda `docs/capturas/d3_3_<ejemplo>_informe_<tema>_<sufijo>.png`.
Para el «antes» se corre con `--raiz` apuntando a un checkout de `main`
previo al cambio (el código se importa desde esa raíz; las capturas se
guardan siempre en este repo):

    QT_QPA_PLATFORM=offscreen python tools/capturas_d3_3.py --sufijo antes --raiz /ruta/a/main
    QT_QPA_PLATFORM=offscreen python tools/capturas_d3_3.py --sufijo despues
"""
import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SALIDA = os.path.join(_AQUI, "docs", "capturas")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sufijo", required=True)
    ap.add_argument("--raiz", default=_AQUI,
                    help="checkout cuyo código se renderiza (por defecto, este)")
    args = ap.parse_args()
    raiz = os.path.abspath(args.raiz)
    sys.path.insert(0, raiz)
    os.chdir(raiz)

    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    try:
        import pfd_fonts
        pfd_fonts.load_all()
    except Exception:
        pass
    import tokens
    from export_examples import _headless_mocks
    _headless_mocks()
    import examples_registry as reg
    import flowsheet_solver as fsv
    import solver_report as sr

    os.makedirs(SALIDA, exist_ok=True)
    for clave in ("cement", "soap"):
        fs = reg.load_example(clave)
        result = fsv.solve(fs)
        for tema in ("light", "dark"):
            tokens.apply_preferences(theme=tema)
            tokens._PrefsBus.emit()
            dlg = sr._build_dialog(sr.build_report(result), result.summary())
            dlg.show()
            for _ in range(3):
                app.processEvents()
            ruta = os.path.join(SALIDA, f"d3_3_{clave}_informe_{tema}_{args.sufijo}.png")
            dlg.grab().save(ruta)
            dlg.close()
            print("  ", os.path.relpath(ruta, _AQUI), result.overall_status)
    tokens.apply_preferences(theme="light")


if __name__ == "__main__":
    main()

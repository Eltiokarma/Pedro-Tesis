#!/usr/bin/env python3
"""
tools/capturas_flujo_caja.py — capturas offscreen del panel económico
(EconRichView) para la corrección del flujo de caja de Turton.

Renderiza con Qt offscreen (widget.grab()), sin estilos nuevos, los panes
Resumen, OPEX y Contabilidad del ejemplo `methanol`.  El mismo guion sirve
para «antes» y «después»: se corre desde la copia del repo que se quiere
fotografiar (para «antes», una copia de main) y se le pasa la carpeta de
salida.

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_flujo_caja.py despues claro
    QT_QPA_PLATFORM=offscreen python /copia/main/tools/capturas_flujo_caja.py \
        antes oscuro --out docs/capturas

Salida: <out>/flujo_caja_{resumen,opex,contabilidad}_<etapa>_<tema>.png
"""
import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

PANES = {"resumen": 0, "opex": 2, "contabilidad": 5}


def main(etapa, tema, out, clave="methanol"):
    import warnings
    warnings.filterwarnings("ignore")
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
    import examples_registry as reg
    import simulate_engine as se
    from econ_evidence import econ_metrics
    from econ_richview import EconRichView

    econ = se.simulate(reg.load_example(clave).to_dict(),
                       run_economics=True)["economics"]
    os.makedirs(out, exist_ok=True)
    for nombre, k in PANES.items():
        rv = EconRichView(econ_metrics(econ), project=clave)
        rv.resize(900, 820)
        rv.set_pane(k)
        rv.show()
        for _ in range(3):
            app.processEvents()
        # Solo para la foto: cada tabla se alarga hasta mostrar todas sus
        # filas (en el panel real la tabla tiene su altura por defecto y
        # se desplaza); sin esto las filas que cambian quedan fuera.
        from econ_widgets import FinancialTable
        for t in rv.findChildren(FinancialTable):
            n = t.model().rowCount()
            alto = t.horizontalHeader().height() + 2 * t.frameWidth()
            alto += sum(t.rowHeight(i) for i in range(n))
            t.setMinimumHeight(alto + 2)
        for _ in range(3):
            app.processEvents()
        ruta = os.path.join(out, f"flujo_caja_{nombre}_{etapa}_{tema}.png")
        rv.grab().save(ruta)
        rv.close()
        print(ruta)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("etapa", choices=["antes", "despues"])
    ap.add_argument("tema", choices=["claro", "oscuro"])
    ap.add_argument("--out", default=os.path.join(_ROOT, "docs", "capturas"))
    a = ap.parse_args()
    main(a.etapa, a.tema, a.out)

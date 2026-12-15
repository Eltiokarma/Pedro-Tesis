#!/usr/bin/env python3
"""
tools/capturas_frente_b.py — capturas del Frente B (Auditoría UI 3 §4.3).

Renderiza en Qt offscreen los widgets REALES que tocan los ítems B1–B8,
con datos de ejemplos del repo resueltos por el solver, y guarda un PNG
por ítem en `docs/capturas/`.  Se corre una vez sobre el código previo
(«antes») y otra sobre el arreglado («despues»):

    QT_QPA_PLATFORM=offscreen python tools/capturas_frente_b.py --sufijo antes
    QT_QPA_PLATFORM=offscreen python tools/capturas_frente_b.py --sufijo despues
    QT_QPA_PLATFORM=offscreen python tools/capturas_frente_b.py --sufijo despues --items B6,B7

Casos:
  B1, B5  AtomBalanceCard de R-101 (`sulfuric`) en un scroll: B1 al ancho
          de tarjeta del inspector por defecto (280 px, auditoría UI 3
          §3.2); B5 a 480 px, donde IN/OUT no se apilan y la captura
          compara solo la tipografía.
  B2      Tabla de etapas Wang-Henke (benceno/tolueno, N = 8, el mismo
          caso de tests/test_ciclo4_design.py).
  B3      Badge de correlación + tarjeta WHB de E-102 (`methanol`).
  B4      RigorousBlock de E-102 con el foco de teclado en el header.
  B6      Sección Termodinámica de TB-101 (`steam_turbine`), campos en
          estado «auto», en tema oscuro y claro.
  B7      Header del inspector de TB-101.
  B8      Popup del combo comercial de TB-101 (sección Ficha).
"""
import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

SALIDA = os.path.join(_ROOT, "docs", "capturas")
ANCHO_TARJETA = 280          # tarjeta del Diagnóstico, inspector por defecto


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
    fs = reg.load_example(clave)
    fsv.solve(fs)
    return fs


def _bloque(fs, nombre):
    return next(b for b in fs.blocks.values() if b.name == nombre)


def _host(widget, ancho, fondo="bg_elev", alto=None):
    """Monta `widget` sobre el fondo del cuerpo del inspector."""
    import tokens
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    host = QWidget()
    host.setStyleSheet(f"background:{tokens.TOK[fondo]};")
    lay = QVBoxLayout(host)
    lay.setContentsMargins(10, 10, 10, 10)
    lay.addWidget(widget)
    host.resize(ancho + 20, alto or (widget.sizeHint().height() + 20))
    return host


def _guardar(widget, nombre, sufijo, app):
    widget.show()
    for _ in range(3):
        app.processEvents()
    os.makedirs(SALIDA, exist_ok=True)
    ruta = os.path.join(SALIDA, f"{nombre}_{sufijo}.png")
    widget.grab().save(ruta)
    print("  ", os.path.relpath(ruta, _ROOT))
    return ruta


def _scroll_tarjeta(widget, ancho, alto):
    """Scroll como el del inspector: ancho útil fijo, la tarjeta adentro."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QScrollArea
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.setWidget(widget)
    sa.setFixedSize(ancho + 2, alto)
    return sa


# ─────────────────────────── casos ───────────────────────────

def cap_atomos(app, sufijo, nombre, ancho=ANCHO_TARJETA):
    """B1 / B5: tarjeta de balance de átomos (B1 al ancho de la tarjeta;
    B5 ancho, donde B1 no apila, para comparar solo la tipografía)."""
    import inspector_evidence as ev
    from book_table import AtomBalanceCard
    fs = _resolver("sulfuric")
    spec = ev.atom_balance_book_spec(_bloque(fs, "R-101"), fs)
    card = AtomBalanceCard(spec)
    sa = _scroll_tarjeta(card, ancho, 10)
    sa.show(); app.processEvents(); app.processEvents()
    alto = card.heightForWidth(ancho) if card.hasHeightForWidth() \
        else card.sizeHint().height()
    alto = max(alto, card.minimumSizeHint().height(), card.height())
    sa.setFixedSize(ancho + 2,
                    alto + 2 + sa.horizontalScrollBar().sizeHint().height())
    return _guardar(_host(sa, ancho + 2,
                          alto=sa.height() + 20), nombre, sufijo, app)


def cap_b2(app, sufijo):
    import types
    import distillation_wanghenke as wh
    import inspector_evidence as ev
    from book_table import BookTable
    comps = ["benzene", "toluene"]
    r = wh.wang_henke(comps, [0.5, 0.5], F=10.0 / 3600.0, T_feed_K=380.0,
                      P_bar=1.013, N=8, feed_stage=4, D_over_F=0.5,
                      R=1.8, max_iter=80)
    r["feed_stage"] = 4
    r["_comps"] = comps
    b = types.SimpleNamespace(_wh_result=r, column_LK="benzene",
                              column_HK="toluene", column_active=True)
    w = BookTable(ev.wh_stage_book_spec(b, None))
    return _guardar(_host(w, 460), "B2", sufijo, app)


def cap_b3(app, sufijo):
    from PySide6.QtWidgets import QFrame, QVBoxLayout
    import hx_inspector as hx
    fs = _resolver("methanol")
    b = _bloque(fs, "E-102")
    vm = hx.build_hx_viewmodel(b, fs)
    col = QFrame()
    lay = QVBoxLayout(col)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    lay.addWidget(hx.make_correlation_badges(b, None))
    lay.addWidget(hx.WHBSubcomponent(vm["whb"], None))
    return _guardar(_host(col, 400), "B3", sufijo, app)


def cap_b4(app, sufijo):
    from PySide6.QtCore import Qt
    import hx_inspector as hx
    fs = _resolver("methanol")
    vm = hx.build_hx_viewmodel(_bloque(fs, "E-102"), fs)
    rb = hx.RigorousBlock(vm)
    host = _host(rb, 334)
    host.show()
    host.activateWindow()
    app.processEvents()
    rb._hd.setFocus(Qt.TabFocusReason)
    app.processEvents()
    print("    foco en el header:", rb._hd.hasFocus(),
          "· tooltip:", repr(rb._hd.toolTip()))
    ruta = _guardar(host, "B4", sufijo, app)
    # El tooltip es una ventana aparte: se muestra, se graba y se pega
    # debajo de la captura del bloque.
    tip = rb._hd.toolTip()
    if tip:
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtWidgets import QApplication, QToolTip
        QToolTip.showText(rb._hd.mapToGlobal(rb._hd.rect().bottomLeft()),
                          tip, rb._hd)
        for _ in range(3):
            app.processEvents()
        tips = [w for w in QApplication.topLevelWidgets()
                if w.metaObject().className() == "QTipLabel"
                and w.isVisible()]
        if tips:
            a, t = QImage(ruta), tips[0].grab().toImage()
            out = QImage(max(a.width(), t.width() + 30),
                         a.height() + t.height() + 6, QImage.Format_ARGB32)
            out.fill(0)
            p = QPainter(out)
            p.drawImage(0, 0, a)
            p.drawImage(30, a.height() + 2, t)
            p.end()
            out.save(ruta)
        QToolTip.hideText()
    return ruta


def _panel(app, fs, b, seccion, ancho=520, alto=760):
    from block_inspector import BlockInspectorPanel
    panel = BlockInspectorPanel()
    panel.load_block(b, fs, lambda: None)
    panel.resize(ancho, alto)
    panel.show()
    panel._switch_section(seccion)
    for _ in range(3):
        app.processEvents()
    return panel


def cap_b6(app, sufijo):
    fs = _resolver("steam_turbine")
    b = _bloque(fs, "TB-101")
    rutas = []
    for tema in ("dark", "light"):
        _tema(tema)
        panel = _panel(app, fs, b, "termo")
        rutas.append(_guardar(panel, f"B6_{tema}", sufijo, app))
        panel.close()
    _tema("light")
    return rutas


def cap_b7(app, sufijo):
    fs = _resolver("steam_turbine")
    panel = _panel(app, fs, _bloque(fs, "TB-101"), "identidad")
    ruta = _guardar(panel._header, "B7", sufijo, app)
    panel.close()
    return ruta


def cap_b8(app, sufijo):
    from PySide6.QtWidgets import QApplication
    fs = _resolver("steam_turbine")
    b = _bloque(fs, "TB-101")
    b.equipo_comercial = ""
    panel = _panel(app, fs, b, "ficha", alto=900)
    cb = panel._extras["equipo_comercial"]
    cb.showPopup()
    for _ in range(3):
        app.processEvents()
    popup = cb.view().window()
    ruta = _guardar(popup, "B8", sufijo, app)
    cb.hidePopup()
    panel.close()
    return ruta


CASOS = {
    "B1": lambda app, s: cap_atomos(app, s, "B1"),
    "B2": cap_b2,
    "B3": cap_b3,
    "B4": cap_b4,
    "B5": lambda app, s: cap_atomos(app, s, "B5", ancho=480),
    "B6": cap_b6,
    "B7": cap_b7,
    "B8": cap_b8,
}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--sufijo", required=True,
                    help="«antes» o «despues» (va en el nombre del PNG)")
    ap.add_argument("--items", default=",".join(CASOS),
                    help="lista separada por comas (por defecto, todos)")
    args = ap.parse_args(argv)
    app = _app()
    _tema("light")
    for item in [i.strip().upper() for i in args.items.split(",") if i]:
        print(item)
        CASOS[item](app, args.sufijo)
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
tools/capturas_a3_3.py — capturas offscreen de A3.3 (desaireador).

Mismo método que tools/capturas_a3.py y tools/capturas_a3_4.py: Qt
offscreen (QT_QPA_PLATFORM=offscreen, widget.grab()), tema claro y oscuro,
un proceso por tema.  Corre sobre la base (antes: el desaireador no existe y
se dibuja como recipiente horizontal) y sobre la rama (después).

USO:
    QT_QPA_PLATFORM=offscreen python tools/capturas_a3_3.py antes claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_a3_3.py despues oscuro

Salida: docs/capturas/a3_3_{lienzo,paleta,glifos,inspector_da,
inspector_da_especial}_<etapa>_<tema>.png
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")
DA = "Deaerator — tray"


def _flowsheet():
    """Retorno de condensado + makeup + vapor de 3 bar a → desaireador a
    0,2 bar g → bomba BFW; venteo a la atmósfera.  Números de demostración
    (no publicados); el venteo de 0,5 % del vapor es un supuesto."""
    import equipment_costs as ec
    from flowsheet_model import Block, Flowsheet, Stream
    nuevo = DA in ec.EQUIPMENT_DATA
    fs = Flowsheet()
    b = {
        1: Block(id=1, name="TK-101", eq_type="Storage tank — cone roof",
                 S=10.0, x=0, y=120),
        2: Block(id=2, name="TK-102", eq_type="Storage tank — cone roof",
                 S=10.0, x=0, y=320),
        3: Block(id=3, name="DA-101" if nuevo else "V-101",
                 eq_type=DA if nuevo else "Vessel — horizontal", S=10.0,
                 x=300, y=220),
        4: Block(id=4, name="P-101", eq_type="Pump — centrifugal", S=1.0,
                 x=560, y=360),
        5: Block(id=5, name="ATM", eq_type="Ambient", S=0.0, x=320, y=0),
        6: Block(id=6, name="PCV-101", eq_type="Valve — pressure reducing",
                 S=1.0, x=600, y=220),
        7: Block(id=7, name="B-101", eq_type="Boiler — water tube", S=1.0,
                 x=860, y=220),
    }
    if nuevo:
        b[3].da_pressure_bar = 1.213
        b[3].da_vent_fraction = 0.005
    b[6].prv_set_pressure_bar = 3.0
    fs.blocks = b
    kw = dict(composition={"water": 1.0}, main_component="water",
              composition_locked=True)
    liq = dict(mass_flow_locked=True, temperature_locked=True,
               pressure_bar=3.0, pressure_locked=True, phase="liquid",
               phase_locked=True, **kw)
    p = (lambda n, o: n if nuevo else o)
    fs.streams = {
        10: Stream(id=10, name="Retorno", src=1, dst=3, src_port="salida",
                   dst_port=p("retorno", "alimentacion"),
                   mass_flow=5000 * 8.76, temperature=80.0, **liq),
        11: Stream(id=11, name="Makeup", src=2, dst=3, src_port="salida",
                   dst_port=p("makeup", "alimentacion_2"),
                   mass_flow=5000 * 8.76, temperature=15.0, **liq),
        12: Stream(id=12, name="Vapor-HP", src=7, dst=6, src_port="vapor_out",
                   dst_port="entrada",
                   temperature=179.886, temperature_locked=True,
                   pressure_bar=10.0, pressure_locked=True, phase="vapor",
                   phase_locked=True,
                   mass_flow=0.0 if nuevo else 1061 * 8.76,
                   mass_flow_locked=not nuevo, **kw),
        13: Stream(id=13, name="Vapor-DA", src=6, dst=3, src_port="salida",
                   dst_port=p("vapor_calentamiento", "entrada"),
                   phase="vapor", **kw),
        14: Stream(id=14, name="BFW", src=3, dst=4,
                   src_port=p("salida", "liquido"), dst_port="succion", **kw),
        15: Stream(id=15, name="Venteo", src=3, dst=5,
                   src_port="venteo", dst_port="entrada",
                   phase="vapor", **kw),
        16: Stream(id=16, name="BFW-caldera", src=4, dst=0,
                   src_port="descarga", **kw),
    }
    fs._next_id = 20
    return fs


def main(etapa, tema):
    from PySide6.QtWidgets import QApplication, QMenu
    app = QApplication.instance() or QApplication([])
    import tokens
    import flowsheet_solver as fsv
    import equipment_costs as ec
    from flowsheet_qt import FlowsheetMainWindow
    os.makedirs(OUT, exist_ok=True)
    sufijo = f"{etapa}_{tema}"

    win = FlowsheetMainWindow()
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    win._on_theme_changed()
    win.resize(1200, 700)
    win.show()
    win.fs = _flowsheet()
    fsv.solve(win.fs)
    win._rebuild_scene()
    app.processEvents()
    win.view.zoom_fit()
    app.processEvents()
    win.view.grab().save(os.path.join(OUT, f"a3_3_lienzo_{sufijo}.png"))

    pal = win._palette_widget
    menu = QMenu()
    pal._style_menu(menu)
    for et in pal._eq_types_for_palette("separador"):
        menu.addAction(pal._icon_for_eq_type(et), et)
    menu.adjustSize()
    menu.show()
    app.processEvents()
    menu.grab().save(os.path.join(OUT, f"a3_3_paleta_{sufijo}.png"))
    menu.close()

    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    from PySide6.QtCore import QRectF, Qt
    import editor_chrome as ech
    import pfd_fonts
    tipos = pal._eq_types_for_palette("separador")
    esc, celda = 1.6, 120
    img = QImage(int(celda * len(tipos)), 190, QImage.Format_ARGB32)
    img.fill(QColor(tokens.TOK["bg"]))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    for i, et in enumerate(tipos):
        isa = ech.isa_type_for_eq(et)
        w, h = ech.BLOCK_DIMS[isa]
        p.save()
        p.translate(i * celda + (celda - w * esc) / 2, 14 + (130 - h * esc) / 2)
        p.scale(esc, esc)
        ech.BlockGlyph.draw(p, isa, w, h, QColor(tokens.TOK["ink"]))
        p.restore()
        p.setPen(QColor(tokens.TOK["ink_mute"]))
        p.setFont(QFont(pfd_fonts.SANS, 8))
        p.drawText(QRectF(i * celda, 150, celda, 36),
                   Qt.AlignHCenter | Qt.TextWordWrap, et)
    p.end()
    img.save(os.path.join(OUT, f"a3_3_glifos_{sufijo}.png"))

    from block_inspector import BlockInspectorPanel
    panel = BlockInspectorPanel()
    panel.load_block(win.fs.blocks[3], win.fs, lambda: None)
    panel.resize(560, 900)
    panel.show()
    panel._switch_section("diagnostico")
    app.processEvents(); app.processEvents()
    panel.grab().save(os.path.join(OUT, f"a3_3_inspector_da_{sufijo}.png"))
    if DA in ec.EQUIPMENT_DATA:
        panel._switch_section("especial")
        app.processEvents(); app.processEvents()
        panel.grab().save(os.path.join(
            OUT, f"a3_3_inspector_da_especial_{sufijo}.png"))
    panel.close()
    win.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

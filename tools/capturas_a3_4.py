#!/usr/bin/env python3
"""
tools/capturas_a3_4.py — capturas offscreen de A3.4 (estación reductora:
válvula reductora PRV y desobrecalentador).

Mismo método que tools/capturas_a3.py: Qt offscreen (QT_QPA_PLATFORM=
offscreen, widget.grab()), tema claro y oscuro, un proceso por tema.  Corre
sobre la base (antes: los bloques no existen; la estación se arma con una
válvula de control y un mezclador) y sobre la rama (después).

USO:
    QT_QPA_PLATFORM=offscreen python tools/capturas_a3_4.py antes claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_a3_4.py despues oscuro

Salida: docs/capturas/a3_4_{lienzo,paleta,glifos,inspector_prv,
inspector_dsh,inspector_prv_especial,inspector_dsh_especial}_<etapa>_<tema>.png
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")
PRV = "Valve — pressure reducing"
DSH = "Attemperator — spray"


def _flowsheet():
    """Cabezal de 10 bar a → PRV a 4 bar a → DSH a T_sat + 5 K → PSV.

    Números de demostración (no de un caso publicado): 1 000 kg/h de vapor
    saturado y agua de inyección a 105 °C y 10 bar a."""
    import equipment_costs as ec
    from flowsheet_model import Block, Flowsheet, Stream
    nuevo = PRV in ec.EQUIPMENT_DATA
    fs = Flowsheet()
    b = {
        1: Block(id=1, name="B-101", eq_type="Boiler — water tube", S=1.0,
                 x=0, y=200),
        2: Block(id=2, name="PCV-101" if nuevo else "FV-101",
                 eq_type=PRV if nuevo else "Valve — control globe", S=1.0,
                 x=240, y=200),
        3: Block(id=3, name="DSH-101" if nuevo else "M-101",
                 eq_type=DSH if nuevo else "Mixer — inline", S=1.0,
                 x=480, y=200),
        4: Block(id=4, name="PSV-101", eq_type="Valve — relief", S=1.0,
                 x=720, y=200),
        5: Block(id=5, name="TK-101", eq_type="Storage tank — cone roof",
                 S=10.0, x=480, y=0),
    }
    if nuevo:
        b[2].prv_set_pressure_bar = 4.0
        b[3].dsh_sat_margin_K = 5.0
    else:
        b[2].P_op_bar = 4.0
    fs.blocks = b
    kw = dict(composition={"water": 1.0}, main_component="water",
              composition_locked=True)
    fs.streams = {
        10: Stream(id=10, name="S-1", src=1, dst=2, mass_flow=8760.0,
                   mass_flow_locked=True, temperature=179.886,
                   temperature_locked=True, pressure_bar=10.0,
                   pressure_locked=True, phase="vapor", phase_locked=True,
                   src_port="vapor_out",
                   dst_port="entrada" if nuevo else "alimentacion", **kw),
        11: Stream(id=11, name="S-2", src=2, dst=3,
                   src_port="salida" if nuevo else "producto",
                   dst_port="entrada" if nuevo else "alimentacion_1",
                   phase="vapor", **kw),
        12: Stream(id=12, name="S-agua", src=5, dst=3, src_port="salida",
                   dst_port="agua_in" if nuevo else "alimentacion_2",
                   mass_flow=0.0 if nuevo else 104.0,
                   mass_flow_locked=not nuevo, temperature=105.0,
                   temperature_locked=True, pressure_bar=10.0,
                   pressure_locked=True, phase="liquid", phase_locked=True,
                   **kw),
        13: Stream(id=13, name="S-3", src=3, dst=4, src_port="salida",
                   dst_port="entrada", phase="vapor", **kw),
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
    win.view.grab().save(os.path.join(OUT, f"a3_4_lienzo_{sufijo}.png"))

    pal = win._palette_widget
    menu = QMenu()
    pal._style_menu(menu)
    for et in pal._eq_types_for_palette("mezclador"):
        menu.addAction(pal._icon_for_eq_type(et), et)
    menu.adjustSize()
    menu.show()
    app.processEvents()
    menu.grab().save(os.path.join(OUT, f"a3_4_paleta_{sufijo}.png"))
    menu.close()

    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    from PySide6.QtCore import QRectF, Qt
    import editor_chrome as ech
    import pfd_fonts
    tipos = pal._eq_types_for_palette("mezclador")
    esc, celda = 2.0, 150
    img = QImage(int(celda * len(tipos)), 190, QImage.Format_ARGB32)
    img.fill(QColor(tokens.TOK["bg"]))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    for i, et in enumerate(tipos):
        isa = ech.isa_type_for_eq(et)
        w, h = ech.BLOCK_DIMS[isa]
        p.save()
        p.translate(i * celda + (celda - w * esc) / 2, 20 + (120 - h * esc) / 2)
        p.scale(esc, esc)
        ech.BlockGlyph.draw(p, isa, w, h, QColor(tokens.TOK["ink"]))
        p.restore()
        p.setPen(QColor(tokens.TOK["ink_mute"]))
        p.setFont(QFont(pfd_fonts.SANS, 8))
        p.drawText(QRectF(i * celda, 150, celda, 30),
                   Qt.AlignHCenter | Qt.TextWordWrap, et)
    p.end()
    img.save(os.path.join(OUT, f"a3_4_glifos_{sufijo}.png"))

    from block_inspector import BlockInspectorPanel
    nuevo = PRV in ec.EQUIPMENT_DATA
    for nombre, bid in (("inspector_prv", 2), ("inspector_dsh", 3)):
        panel = BlockInspectorPanel()
        panel.load_block(win.fs.blocks[bid], win.fs, lambda: None)
        panel.resize(560, 900)
        panel.show()
        panel._switch_section("diagnostico")
        app.processEvents(); app.processEvents()
        panel.grab().save(os.path.join(OUT, f"a3_4_{nombre}_{sufijo}.png"))
        if nuevo:
            panel._switch_section("especial")
            app.processEvents(); app.processEvents()
            panel.grab().save(os.path.join(
                OUT, f"a3_4_{nombre}_especial_{sufijo}.png"))
        panel.close()
    win.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

#!/usr/bin/env python3
"""
tools/capturas_a3.py — capturas offscreen de A3.7 (PSV) y A3.8 (mirilla).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab())
el lienzo, el menú de variantes de la paleta y el inspector de los
bloques del frente A3.7/A3.8, en tema claro y oscuro.  Sirve para las
capturas «antes» y «después» del PR: el mismo guion corre sobre main
(antes: la mirilla no existe y la válvula de alivio usa el glifo de
válvula genérica) y sobre la rama (después).

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_a3.py antes claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_a3.py despues oscuro

Salida: docs/capturas/a3_{lienzo,paleta,glifos,inspector_psv,inspector_mirilla}_
<etapa>_<tema>.png
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")
MIRILLA = "Sight glass — flow"


def _flowsheet():
    """Tanque → PSV (con paso y venteo) → mirilla → válvula de control.

    Vapor saturado a 10 bar contra una PSV ajustada a 9 bar (abre) para
    que el inspector muestre la descarga.  Números de demostración, no
    de un caso publicado."""
    import equipment_costs as ec
    from flowsheet_model import Block, Flowsheet, Stream
    hay_mirilla = MIRILLA in ec.EQUIPMENT_DATA
    fs = Flowsheet()
    b = {
        1: Block(id=1, name="TK-101", eq_type="Storage tank — cone roof",
                 S=10.0, x=0, y=200),
        2: Block(id=2, name="PSV-101", eq_type="Valve — relief", S=1.0,
                 x=260, y=200),
        3: Block(id=3, name="FG-101" if hay_mirilla else "FV-102",
                 eq_type=MIRILLA if hay_mirilla else "Valve — control globe",
                 S=1.0, x=500, y=200),
        4: Block(id=4, name="FV-101", eq_type="Valve — control globe",
                 S=1.0, x=740, y=200),
        5: Block(id=5, name="ATM", eq_type="Ambient", S=0.0, x=420,
                 y=420),
    }
    if hasattr(b[2], "psv_set_pressure_bar"):
        b[2].psv_set_pressure_bar = 9.0
        b[2].psv_capacity_kg_h = 2000.0
        b[2].psv_relief_load_kg_h = 1500.0
    fs.blocks = b
    kw = dict(composition={"water": 1.0}, main_component="water",
              composition_locked=True, phase="vapor")
    puertos_psv = hasattr(b[2], "psv_set_pressure_bar")
    fs.streams = {
        10: Stream(id=10, name="S-1", src=1, dst=2, mass_flow=43800.0,
                   mass_flow_locked=True, temperature=179.9,
                   temperature_locked=True, pressure_bar=10.0,
                   pressure_locked=True, phase_locked=True,
                   src_port="salida",
                   dst_port="entrada" if puertos_psv else "alimentacion",
                   **kw),
        11: Stream(id=11, name="S-2", src=2, dst=3,
                   src_port="salida" if puertos_psv else "producto",
                   dst_port="entrada" if hay_mirilla else "alimentacion",
                   **kw),
        12: Stream(id=12, name="S-3", src=3, dst=4,
                   src_port="salida" if hay_mirilla else "producto",
                   dst_port="alimentacion", **kw),
    }
    if puertos_psv:
        fs.streams[13] = Stream(id=13, name="S-alivio", src=2, dst=5,
                                src_port="venteo", dst_port="entrada",
                                **kw)
    fs._next_id = 20
    return fs


def main(etapa, tema):
    from PySide6.QtWidgets import QApplication, QMenu
    app = QApplication.instance() or QApplication([])
    import tokens
    import flowsheet_solver as fsv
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
    win.view.grab().save(os.path.join(OUT, f"a3_lienzo_{sufijo}.png"))

    # Menú de variantes del botón «mezclador» (válvulas y afines).
    pal = win._palette_widget
    menu = QMenu()
    pal._style_menu(menu)
    for et in pal._eq_types_for_palette("mezclador"):
        menu.addAction(pal._icon_for_eq_type(et), et)
    menu.adjustSize()
    menu.show()
    app.processEvents()
    menu.grab().save(os.path.join(OUT, f"a3_paleta_{sufijo}.png"))
    menu.close()

    # Glifos del grupo a escala 2× (misma pintura que el lienzo:
    # BlockGlyph con tinta y relleno del tema activo).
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
    img.save(os.path.join(OUT, f"a3_glifos_{sufijo}.png"))

    from block_inspector import BlockInspectorPanel
    import equipment_costs as ec
    objetivos = [("inspector_psv", 2)]
    if MIRILLA in ec.EQUIPMENT_DATA:
        objetivos.append(("inspector_mirilla", 3))
    for nombre, bid in objetivos:
        panel = BlockInspectorPanel()
        panel.load_block(win.fs.blocks[bid], win.fs, lambda: None)
        panel.resize(560, 900)
        panel.show()
        panel._switch_section("diagnostico")
        app.processEvents(); app.processEvents()
        panel.grab().save(os.path.join(OUT, f"a3_{nombre}_{sufijo}.png"))
        if nombre == "inspector_psv" and hasattr(
                win.fs.blocks[bid], "psv_set_pressure_bar"):
            panel._switch_section("especial")
            app.processEvents(); app.processEvents()
            panel.grab().save(os.path.join(
                OUT, f"a3_inspector_psv_especial_{sufijo}.png"))
        panel.close()
    win.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

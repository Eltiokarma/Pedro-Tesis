#!/usr/bin/env python3
"""
tools/capturas_a3_vapor.py — capturas offscreen de A3.1 (trampa de vapor)
y A3.2 (tanque flash de revaporizado).

Mismo método que tools/capturas_a3.py (A3.7/A3.8): Qt offscreen
(QT_QPA_PLATFORM=offscreen, widget.grab()) del lienzo, el menú de
variantes de la paleta, los glifos del grupo a 2× y el inspector del
bloque, en tema claro y oscuro.  «Antes» se corre con el mismo guion
sobre la rama base (el bloque no existe: el lienzo lo reemplaza por una
válvula de control y no hay inspector); «después», sobre la rama.

USO (un proceso por tema, para que los QSS nazcan con el tema activo;
para «antes», CAPTURAS_CODIGO=<worktree de la base>):
    QT_QPA_PLATFORM=offscreen python tools/capturas_a3_vapor.py trampa antes claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_a3_vapor.py trampa despues oscuro

Salida: docs/capturas/a3_1_* (trampa) o a3_2_* (flash):
{lienzo,paleta,glifos,inspector,inspector_especial}_<etapa>_<tema>.png
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# CAPTURAS_CODIGO: checkout cuyo código se renderiza (para «antes», un
# worktree de la rama base); las PNG van siempre a docs/capturas de este.
_ROOT = os.environ.get("CAPTURAS_CODIGO", _AQUI)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT_DEFAULT = os.path.join(_AQUI, "docs", "capturas")
TRAMPA = "Steam trap"
FLASH = "Flash tank — condensate"
GRUPO = {"trampa": "mezclador", "flash": "separador"}
PREFIJO = {"trampa": "a3_1", "flash": "a3_2"}


def _flowsheet(bloque):
    """Cadena de demostración (números elegidos, no de un caso publicado).

    trampa: V-101 (pote de condensado) → ST-101 fallada abierta (10 bar a,
    5 % de vapor, orificio 3 mm) → FG-101 mirilla → retorno; vapor
    retenido de vuelta al sistema.
    flash: ST-101 → V-102 tanque flash a 3 bar a → vapor flash y
    condensado."""
    import equipment_costs as ec
    from flowsheet_model import Block, Flowsheet, Stream
    hay = {TRAMPA: TRAMPA in ec.EQUIPMENT_DATA,
           FLASH: FLASH in ec.EQUIPMENT_DATA}
    fs = Flowsheet()
    kw = dict(composition={"water": 1.0}, main_component="water",
              composition_locked=True)
    b = {1: Block(id=1, name="V-101", eq_type="Vessel — vertical", S=1.0,
                  x=0, y=200)}
    if hay[TRAMPA]:
        b[2] = Block(id=2, name="ST-101", eq_type=TRAMPA, S=1.0, x=260,
                     y=200)
        if bloque == "trampa":
            b[2].trap_failed_open = True
            b[2].trap_orifice_mm = 3.0
        else:
            b[2].trap_back_pressure_bar = 6.0
    else:
        b[2] = Block(id=2, name="FV-101", eq_type="Valve — control globe",
                     S=1.0, x=260, y=200)
    if bloque == "trampa":
        b[3] = Block(id=3, name="FG-101", eq_type="Sight glass — flow",
                     S=1.0, x=500, y=200)
    elif hay[FLASH]:
        b[3] = Block(id=3, name="V-102", eq_type=FLASH, S=1.0, x=500,
                     y=200)
        b[3].flash_tank_pressure_bar = 3.0
    else:
        b[3] = Block(id=3, name="V-102", eq_type="Vessel — vertical",
                     S=1.0, x=500, y=200)
    fs.blocks = b
    trampa = hay[TRAMPA]
    fs.streams = {
        10: Stream(id=10, name="S-1", src=1, dst=2, mass_flow=8760.0,
                   mass_flow_locked=True, temperature=179.886,
                   temperature_locked=True, pressure_bar=10.0,
                   pressure_locked=True, phase="two_phase",
                   vapor_fraction=0.05, phase_locked=True,
                   src_port="liquido",
                   dst_port="entrada" if trampa else "alimentacion", **kw),
        11: Stream(id=11, name="S-2", src=2, dst=3,
                   src_port="descarga" if trampa else "producto",
                   dst_port=("entrada" if bloque == "trampa" or hay[FLASH]
                             else "alimentacion"), **kw),
    }
    if trampa:
        fs.streams[12] = Stream(id=12, name="S-vapor", src=2, dst=0,
                                src_port="vapor", **kw)
    if bloque == "trampa":
        fs.streams[13] = Stream(id=13, name="S-retorno", src=3, dst=0,
                                src_port="salida", **kw)
    else:
        fs.streams[13] = Stream(id=13, name="S-flash", src=3, dst=0,
                                src_port="vapor", **kw)
        fs.streams[14] = Stream(id=14, name="S-cond", src=3, dst=0,
                                src_port="liquido", **kw)
    fs._next_id = 20
    return fs


def main(bloque, etapa, tema, out=OUT_DEFAULT):
    from PySide6.QtWidgets import QApplication, QMenu
    app = QApplication.instance() or QApplication([])
    import tokens
    import flowsheet_solver as fsv
    import equipment_costs as ec
    from flowsheet_qt import FlowsheetMainWindow
    os.makedirs(out, exist_ok=True)
    pre = PREFIJO[bloque]
    sufijo = f"{etapa}_{tema}"
    eq_obj = TRAMPA if bloque == "trampa" else FLASH
    existe = eq_obj in ec.EQUIPMENT_DATA

    win = FlowsheetMainWindow()
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    win._on_theme_changed()
    win.resize(1200, 700)
    win.show()
    win.fs = _flowsheet(bloque)
    fsv.solve(win.fs)
    win._rebuild_scene()
    app.processEvents()
    win.view.zoom_fit()
    app.processEvents()
    win.view.grab().save(os.path.join(out, f"{pre}_lienzo_{sufijo}.png"))

    pal = win._palette_widget
    grupo = GRUPO[bloque]
    menu = QMenu()
    pal._style_menu(menu)
    for et in pal._eq_types_for_palette(grupo):
        menu.addAction(pal._icon_for_eq_type(et), et)
    menu.adjustSize()
    menu.show()
    app.processEvents()
    menu.grab().save(os.path.join(out, f"{pre}_paleta_{sufijo}.png"))
    menu.close()

    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    from PySide6.QtCore import QRectF, Qt
    import editor_chrome as ech
    import pfd_fonts
    tipos = pal._eq_types_for_palette(grupo)
    esc, celda = 2.0, 150
    img = QImage(int(celda * len(tipos)), 190, QImage.Format_ARGB32)
    img.fill(QColor(tokens.TOK["bg"]))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    for i, et in enumerate(tipos):
        isa = ech.isa_type_for_eq(et)
        w, h = ech.BLOCK_DIMS[isa]
        p.save()
        p.translate(i * celda + (celda - w * esc) / 2,
                    20 + (120 - h * esc) / 2)
        p.scale(esc, esc)
        ech.BlockGlyph.draw(p, isa, w, h, QColor(tokens.TOK["ink"]))
        p.restore()
        p.setPen(QColor(tokens.TOK["ink_mute"]))
        p.setFont(QFont(pfd_fonts.SANS, 8))
        p.drawText(QRectF(i * celda, 150, celda, 30),
                   Qt.AlignHCenter | Qt.TextWordWrap, et)
    p.end()
    img.save(os.path.join(out, f"{pre}_glifos_{sufijo}.png"))

    if existe:
        from block_inspector import BlockInspectorPanel
        bid = 2 if bloque == "trampa" else 3
        panel = BlockInspectorPanel()
        panel.load_block(win.fs.blocks[bid], win.fs, lambda: None)
        panel.resize(560, 900)
        panel.show()
        panel._switch_section("diagnostico")
        app.processEvents(); app.processEvents()
        panel.grab().save(os.path.join(out, f"{pre}_inspector_{sufijo}.png"))
        panel._switch_section("especial")
        app.processEvents(); app.processEvents()
        panel.grab().save(os.path.join(
            out, f"{pre}_inspector_especial_{sufijo}.png"))
        panel.close()
    win.close()


if __name__ == "__main__":
    main(*sys.argv[1:4], *(sys.argv[4:5] or []))

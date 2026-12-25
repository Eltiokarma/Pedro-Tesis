#!/usr/bin/env python3
"""
tools/capturas_a3_vapor.py — capturas offscreen de A3.1 (trampa de vapor),
A3.2 (tanque flash de revaporizado), A3.5 (purga de caldera con
recuperación: caldera → tanque flash → intercambiador de placas) y A3.6
(economizador de gases de chimenea).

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

Salida: docs/capturas/a3_1_* (trampa), a3_2_* (flash), a3_5_* (purga) o
a3_6_* (economizador):
{lienzo,paleta,glifos,inspector,inspector_especial}_<etapa>_<tema>.png
(A3.5 no agrega eq_type ni glifo: solo lienzo e inspector de la caldera).
«econ_rocio» (propuesta del rocío según el combustible): solo el
inspector, econ_rocio_{inspector,inspector_especial}_<etapa>_<tema>.png.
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
GRUPO = {"trampa": "mezclador", "flash": "separador", "purga": None,
         "economizador": "hx", "econ_rocio": None}
PREFIJO = {"trampa": "a3_1", "flash": "a3_2", "purga": "a3_5",
           "economizador": "a3_6", "econ_rocio": "econ_rocio"}
CALDERA = "Boiler — fire tube"
ECONOMIZADOR = "Heat exch. — economizer"


def _flowsheet_economizador():
    """A3.6 (números elegidos, no de un caso publicado): gas de chimenea
    de gas natural, 11 t/h a 250 °C → E-301 economizador con salida del gas
    a 150 °C; BFW 10 t/h a 105 °C y 11,5 bar a.  En la base (sin A3.6) el
    bloque es un intercambiador de tubo y coraza con los mismos puertos."""
    import equipment_costs as ec
    from flowsheet_model import Block, Flowsheet, Stream
    kgh = 8760.0 / 1000.0
    hay = ECONOMIZADOR in ec.EQUIPMENT_DATA
    fs = Flowsheet()
    b = Block(id=1, name="E-301",
              eq_type=ECONOMIZADOR if hay else "Heat exch. — fixed tube",
              S=50.0, x=200, y=200)
    b.econ_gas_out_C = 150.0
    fs.blocks = {1: b}
    gas = {"nitrogen": 0.72, "carbon dioxide": 0.15, "water": 0.11,
           "oxygen": 0.02}
    fijo = dict(mass_flow_locked=True, temperature_locked=True,
                pressure_locked=True, phase_locked=True,
                composition_locked=True)
    fs.streams = {
        1: Stream(id=1, name="S-gases", src=0, dst=1, dst_port="shell_in",
                  mass_flow=11000 * kgh, temperature=250.0,
                  pressure_bar=1.05, phase="vapor", composition=dict(gas),
                  main_component="nitrogen", **fijo),
        2: Stream(id=2, name="S-chimenea", src=1, dst=0,
                  src_port="shell_out", temperature=150.0,
                  temperature_locked=not hay),
        3: Stream(id=3, name="S-BFW", src=0, dst=1, dst_port="tube_in",
                  mass_flow=10000 * kgh, temperature=105.0,
                  pressure_bar=11.5, phase="liquid",
                  composition={"water": 1.0}, main_component="water",
                  **fijo),
        4: Stream(id=4, name="S-BFW-cal", src=1, dst=0,
                  src_port="tube_out", composition={"water": 1.0},
                  main_component="water"),
    }
    fs._next_id = 10
    return fs


def _flowsheet_purga():
    """A3.5 (números elegidos, no de un caso publicado): caldera B-101 a
    10 bar g con 10 t/h de alimentación y purga por TDS (250/3500 ppm) →
    V-201 tanque flash a 0,2 bar g (vapor flash al desaireador) → E-201
    placas que precalienta 2 t/h de reposición de 15 °C; drenaje a 25 °C.
    En la base (sin A3.5) los datos de purga no existen y la caldera no
    reparte el agua."""
    import steam_trap as tr
    from flowsheet_model import Block, Flowsheet, Stream
    kgh = 8760.0 / 1000.0
    kw = dict(composition={"water": 1.0}, main_component="water")
    fs = Flowsheet()
    b1 = Block(id=1, name="B-101", eq_type=CALDERA, S=1.0, x=0, y=200)
    b1.boiler_tds_feed_ppm, b1.boiler_tds_max_ppm = 250.0, 3500.0
    b2 = Block(id=2, name="V-201", eq_type=FLASH, S=1.0, x=200, y=280)
    b2.flash_tank_pressure_bar = 1.213
    b3 = Block(id=3, name="E-201", eq_type="Heat exch. — flat plate",
               S=1.0, x=380, y=360)
    fs.blocks = {1: b1, 2: b2, 3: b3}
    fijo = dict(mass_flow_locked=True, temperature_locked=True,
                pressure_locked=True, phase="liquid", phase_locked=True,
                composition_locked=True)
    fs.streams = {
        10: Stream(id=10, name="S-BFW", src=0, dst=1, dst_port="agua_in",
                   mass_flow=10000 * kgh, temperature=105.0,
                   pressure_bar=11.013, **fijo, **kw),
        11: Stream(id=11, name="S-vapor", src=1, dst=0,
                   src_port="vapor_out",
                   temperature=tr.saturation_T_C(11.013),
                   temperature_locked=True, phase="vapor",
                   phase_locked=True, **kw),
        12: Stream(id=12, name="S-purga", src=1, dst=2,
                   src_port="blowdown", dst_port="entrada", **kw),
        13: Stream(id=13, name="S-flash", src=2, dst=0, src_port="vapor",
                   **kw),
        14: Stream(id=14, name="S-cond", src=2, dst=3, src_port="liquido",
                   dst_port="tube_in", **kw),
        15: Stream(id=15, name="S-drenaje", src=3, dst=0,
                   src_port="tube_out", temperature=25.0,
                   temperature_locked=True, **kw),
        16: Stream(id=16, name="S-reposicion", src=0, dst=3,
                   dst_port="shell_in", mass_flow=2000 * kgh,
                   temperature=15.0, pressure_bar=3.0, **fijo, **kw),
        17: Stream(id=17, name="S-repos-cal", src=3, dst=0,
                   src_port="shell_out", **kw),
    }
    fs._next_id = 20
    return fs


def _flowsheet(bloque):
    """Cadena de demostración (números elegidos, no de un caso publicado).

    trampa: V-101 (pote de condensado) → ST-101 fallada abierta (10 bar a,
    5 % de vapor, orificio 3 mm) → FG-101 mirilla → retorno; vapor
    retenido de vuelta al sistema.
    flash: ST-101 → V-102 tanque flash a 3 bar a → vapor flash y
    condensado."""
    if bloque == "purga":
        return _flowsheet_purga()
    if bloque == "economizador":
        return _flowsheet_economizador()
    if bloque == "econ_rocio":
        # Propuesta econ-rocío: el mismo economizador con el combustible
        # declarado (gas natural).  En la base el campo no existe y el
        # bloque usa el límite fijo de 120 °C.
        fs = _flowsheet_economizador()
        fs.blocks[1].econ_fuel = "gas_natural"
        return fs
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
    eq_obj = {"trampa": TRAMPA, "flash": FLASH, "purga": CALDERA,
              "economizador": ECONOMIZADOR,
              "econ_rocio": ECONOMIZADOR}[bloque]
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
    if bloque != "econ_rocio":     # el lienzo no cambia
        win.view.grab().save(os.path.join(out, f"{pre}_lienzo_{sufijo}.png"))

    pal = win._palette_widget
    grupo = GRUPO[bloque]
    if grupo is None:          # A3.5: sin eq_type ni glifo nuevos
        _inspector(app, win, bloque, pre, sufijo, out, existe)
        win.close()
        return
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

    _inspector(app, win, bloque, pre, sufijo, out, existe)
    win.close()


def _inspector(app, win, bloque, pre, sufijo, out, existe):
    if not existe:
        return
    from block_inspector import BlockInspectorPanel
    bid = {"trampa": 2, "flash": 3, "purga": 1, "economizador": 1,
           "econ_rocio": 1}[bloque]
    panel = BlockInspectorPanel()
    panel.load_block(win.fs.blocks[bid], win.fs, lambda: None)
    # A3.5: la caldera tiene dos tarjetas (caldera y purga)
    panel.resize(560, 1300 if bloque in ("purga", "econ_rocio") else 900)
    panel.show()
    panel._switch_section("diagnostico")
    app.processEvents(); app.processEvents()
    panel.grab().save(os.path.join(out, f"{pre}_inspector_{sufijo}.png"))
    panel._switch_section("especial")
    app.processEvents(); app.processEvents()
    panel.grab().save(os.path.join(
        out, f"{pre}_inspector_especial_{sufijo}.png"))
    panel.close()


if __name__ == "__main__":
    main(*sys.argv[1:4], *(sys.argv[4:5] or []))

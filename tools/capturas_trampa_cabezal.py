#!/usr/bin/env python3
"""
tools/capturas_trampa_cabezal.py — capturas offscreen de la propuesta
«trampa fallada abierta que saca vapor del cabezal» (pendiente de Karma).

Flowsheet de prueba (números elegidos, no de un caso publicado): vapor a
10 bar a → HDR cabezal → usuario 4 t/h fijas y pierna de drenaje → ST-1
fallada abierta (orificio 6 mm) → retorno.  El caudal del vapor que entra
al cabezal y el de la pierna de drenaje quedan libres.

«Antes» con CAPTURAS_CODIGO=<worktree de main> (la fuga no se pide al
cabezal); «después» con la rama.  Un proceso por tema:
    QT_QPA_PLATFORM=offscreen python tools/capturas_trampa_cabezal.py despues claro
Salida: docs/capturas/trampa_cabezal_{lienzo,inspector}_<etapa>_<tema>.png
"""
import os
import sys
import warnings

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ROOT = os.environ.get("CAPTURAS_CODIGO", _AQUI)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
OUT = os.path.join(_AQUI, "docs", "capturas")


def _flowsheet():
    import steam_trap as tr
    from flowsheet_model import Block, Flowsheet, Stream
    kgh = tr.KGH_TO_TMA
    P = 10.0
    T = tr.saturation_T_C(P)
    fs = Flowsheet()
    b2 = Block(id=2, name="ST-1", eq_type="Steam trap", S=1.0, x=420, y=320)
    b2.trap_failed_open = True
    b2.trap_orifice_mm = 6.0
    fs.blocks = {1: Block(id=1, name="HDR", eq_type="Splitter — flow divider",
                          S=1.0, x=180, y=200), 2: b2}
    vap = dict(composition={"water": 1.0}, main_component="water",
               composition_locked=True, temperature=T,
               temperature_locked=True, pressure_bar=P, pressure_locked=True,
               phase="vapor", phase_locked=True)
    fs.streams = {
        10: Stream(id=10, name="S-vapor", src=0, dst=1,
                   dst_port="alimentacion", mass_flow=5000 * kgh, **vap),
        11: Stream(id=11, name="S-usuario", src=1, dst=0,
                   src_port="producto_1", mass_flow=4000 * kgh,
                   mass_flow_locked=True, **vap),
        12: Stream(id=12, name="S-a-trampa", src=1, dst=2,
                   src_port="producto_2", dst_port="entrada", **vap),
        13: Stream(id=13, name="S-desc", src=2, dst=0, src_port="descarga",
                   composition={"water": 1.0}, main_component="water"),
    }
    fs._next_id = 20
    return fs


def main(etapa, tema):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import tokens
    import flowsheet_solver as fsv
    from flowsheet_qt import FlowsheetMainWindow
    from block_inspector import BlockInspectorPanel
    os.makedirs(OUT, exist_ok=True)
    suf = f"{etapa}_{tema}"
    win = FlowsheetMainWindow()
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    win._on_theme_changed()
    win.resize(1200, 700)
    win.show()
    win.fs = _flowsheet()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fsv.solve(win.fs)
    win._rebuild_scene()
    app.processEvents()
    win.view.zoom_fit()
    app.processEvents()
    win.view.grab().save(os.path.join(OUT, f"trampa_cabezal_lienzo_{suf}.png"))
    panel = BlockInspectorPanel()
    panel.load_block(win.fs.blocks[2], win.fs, lambda: None)
    panel.resize(560, 1100)
    panel.show()
    panel._switch_section("diagnostico")
    app.processEvents(); app.processEvents()
    panel.grab().save(os.path.join(OUT,
                                   f"trampa_cabezal_inspector_{suf}.png"))
    panel.close()
    win.close()


if __name__ == "__main__":
    main(*sys.argv[1:3])

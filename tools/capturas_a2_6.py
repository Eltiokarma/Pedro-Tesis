#!/usr/bin/env python3
"""
tools/capturas_a2_6.py — capturas offscreen de A2.6 (servicios de vapor
por IF97).

Mismo método que tools/capturas_a3_3.py: Qt offscreen
(QT_QPA_PLATFORM=offscreen, widget.grab()), tema claro y oscuro, un
proceso por tema.  Un rehervidor kettle calienta etanol con 1000 kW de
vapor LP (5 barg) del lazo auto-generado; se captura el Diagnóstico del
inspector del bloque (tarjeta «HX — Utility / lazo cerrado»).  Corre sobre
la base (antes: 2200 kJ/kg fijos, suministro 150 °C y retorno 50 °C) y
sobre la rama (después: Δh IF97 a 6,013 bar a, vapor y condensado
saturados a 158,9 °C).  Números de demostración, no de un caso publicado.

USO:
    QT_QPA_PLATFORM=offscreen python tools/capturas_a2_6.py antes claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_a2_6.py despues oscuro

Salida: docs/capturas/a2_6_inspector_kettle_<etapa>_<tema>.png
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")


def _flowsheet():
    import flowsheet_model as fm
    import equipment_auxiliaries as aux
    fs = fm.Flowsheet()
    hid = fs.new_id()
    hx = fm.Block(id=hid, name="E-101", eq_type="Heat exch. — kettle reboiler",
                  S=50.0, x=300, y=200)
    hx.duty = 1000.0
    hx.duty_locked = True
    fs.blocks[hid] = hx
    kw = dict(mass_flow=100000, phase="liquid", composition={"ethanol": 1.0},
              main_component="ethanol")
    s1 = fm.Stream(id=fs.new_id(), name="P-in", src=0, dst=hid,
                   temperature=60.0, mass_flow_locked=True,
                   temperature_locked=True, composition_locked=True, **kw)
    fs.streams[s1.id] = s1
    s2 = fm.Stream(id=fs.new_id(), name="P-out", src=hid, dst=0, **kw)
    fs.streams[s2.id] = s2
    aux.instantiate_auxiliaries(fs, hx)
    return fs, hid


def main(etapa, tema):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import tokens
    import flowsheet_solver as fsv
    from flowsheet_qt import FlowsheetMainWindow
    from block_inspector import BlockInspectorPanel
    os.makedirs(OUT, exist_ok=True)
    sufijo = f"{etapa}_{tema}"

    win = FlowsheetMainWindow()
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    win._on_theme_changed()
    fs, hid = _flowsheet()
    win.fs = fs
    fsv.solve(win.fs)

    panel = BlockInspectorPanel()
    panel.load_block(win.fs.blocks[hid], win.fs, lambda: None)
    panel.resize(560, 1000)
    panel.show()
    panel._switch_section("diagnostico")
    app.processEvents(); app.processEvents()
    panel.grab().save(os.path.join(OUT, f"a2_6_inspector_kettle_{sufijo}.png"))
    panel.close()
    win.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

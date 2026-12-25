#!/usr/bin/env python3
"""
tools/capturas_mw_gases.py — capturas offscreen del inspector de
corrientes para la M media de mezclas con sólidos (docs/MASA_MOLAR_SOLIDOS.md §7).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab())
la sección «Propiedades» del inspector para dos corrientes:
  · gas de combustión con 2 % en masa de sílice (la S-fluegas de
    `cyclone`): la sílice ya cuenta en la M de la mezcla (antes faltaba,
    no está en thermo_db) y la ρ es la de gas ideal SIN el polvo, más el
    polvo como masa que viaja con el gas;
  · suspensión de caliza al 15 % en agua (S-slurry de `centrifuge`): la
    caliza entra en la M y en el flujo molar.
El mismo guion corre sobre la base (antes) y sobre la rama (después).

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_mw_gases.py antes claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_mw_gases.py despues oscuro

Salida: docs/capturas/mw_gases_inspector_{polvo,caliza}_<etapa>_<tema>.png
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

OUT = os.path.join(_ROOT, "docs", "capturas")


def _flowsheet():
    from flowsheet_model import Block, Flowsheet, Stream
    fs = Flowsheet()
    fs.blocks = {
        1: Block(id=1, name="CP-101", eq_type="Compressor — centrifugal", S=1.0),
        2: Block(id=2, name="CY-101", eq_type="Cyclone — gas/solid", S=1.0),
        3: Block(id=3, name="CF-100", eq_type="Centrifuge — disc stack", S=1.0),
        4: Block(id=4, name="CF-101", eq_type="Centrifuge — decanter", S=1.0),
    }
    fs.streams = {
        10: Stream(id=10, name="S-fluegas", src=1, dst=2, mass_flow=50000.0,
                   composition={"nitrogen": 0.80, "carbon dioxide": 0.18,
                                "silica": 0.02},
                   main_component="nitrogen",
                   temperature=185.0, pressure_bar=1.013, phase="gas"),
        11: Stream(id=11, name="S-slurry", src=3, dst=4, mass_flow=20000.0,
                   composition={"water": 0.85, "limestone": 0.15},
                   main_component="water",
                   temperature=25.0, pressure_bar=1.5, phase="liquid"),
    }
    fs._next_id = 20
    return fs


def main(etapa, tema):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import tokens
    tokens.apply_preferences(theme="light" if tema == "claro" else "dark")
    from stream_inspector import StreamInspectorPanel
    os.makedirs(OUT, exist_ok=True)
    fs = _flowsheet()
    for nombre, sid in (("polvo", 10), ("caliza", 11)):
        panel = StreamInspectorPanel()
        panel.load_stream(fs.streams[sid], fs)
        panel.resize(900, 760)
        panel.show()
        panel._switch_section("propiedades")
        app.processEvents(); app.processEvents()
        panel.grab().save(os.path.join(
            OUT, f"mw_gases_inspector_{nombre}_{etapa}_{tema}.png"))
        panel.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

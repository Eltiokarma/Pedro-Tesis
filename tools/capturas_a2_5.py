#!/usr/bin/env python3
"""
tools/capturas_a2_5.py — capturas offscreen de A2.5 (ρ, Cp y μ del agua
pura por IF97 / IAPWS 2008 en el inspector de corrientes).

Renderiza con Qt en offscreen (QT_QPA_PLATFORM=offscreen, widget.grab())
la sección «Propiedades» del inspector para dos corrientes:
  · vapor de agua pura a 60 bar y 450 °C (el S-steam de rankine), que
    cambia de gas ideal a IF97;
  · una mezcla vapor + metano a 25 bar y 400 °C, que no cambia;
  · agua líquida pura (BFW) a 60 bar y 120 °C: ρ, Cp y μ por IF97 y
    IAPWS 2008 (solo se muestran; la h sigue del modelo, A2.3).
El mismo guion corre sobre la base (antes) y sobre la rama (después).
Números de demostración, no de un caso publicado.

USO (un proceso por tema, para que los QSS nazcan con el tema activo):
    QT_QPA_PLATFORM=offscreen python tools/capturas_a2_5.py antes claro
    QT_QPA_PLATFORM=offscreen python tools/capturas_a2_5.py despues oscuro

Salida: docs/capturas/a2_5_inspector_{vapor,mezcla,liquido}_<etapa>_<tema>.png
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
        1: Block(id=1, name="B-101", eq_type="Boiler — water tube", S=1.0),
        2: Block(id=2, name="TUR-101", eq_type="Turbine — steam", S=1.0),
        3: Block(id=3, name="M-101", eq_type="Mixer — static", S=1.0),
        4: Block(id=4, name="R-101", eq_type="Reactor — PFR (tubular)", S=1.0),
    }
    fs.streams = {
        10: Stream(id=10, name="S-steam", src=1, dst=2, mass_flow=100.0,
                   composition={"water": 1.0}, main_component="water",
                   temperature=450.0, pressure_bar=60.0, phase="vapor"),
        11: Stream(id=11, name="S-mezcla", src=3, dst=4, mass_flow=100.0,
                   composition={"water": 0.75, "methane": 0.25},
                   temperature=400.0, pressure_bar=25.0, phase="gas"),
        12: Stream(id=12, name="S-bfw", src=2, dst=1, mass_flow=100.0,
                   composition={"water": 1.0}, main_component="water",
                   temperature=120.0, pressure_bar=60.0, phase="liquid"),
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
    for nombre, sid in (("vapor", 10), ("mezcla", 11), ("liquido", 12)):
        panel = StreamInspectorPanel()
        panel.load_stream(fs.streams[sid], fs)
        panel.resize(900, 760)
        panel.show()
        panel._switch_section("propiedades")
        app.processEvents(); app.processEvents()
        panel.grab().save(os.path.join(
            OUT, f"a2_5_inspector_{nombre}_{etapa}_{tema}.png"))
        panel.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

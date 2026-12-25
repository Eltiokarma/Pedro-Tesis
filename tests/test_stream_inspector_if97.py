"""A2.5: el inspector de corrientes muestra ρ, Cp (IF97) y μ (IAPWS 2008)
del agua pura, dice de dónde sale cada número y no cambia las mezclas."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import water_transport as wt  # noqa: E402


# ── inspector ──────────────────────────────────────────────────────────
def _seccion(stream):
    from PySide6.QtWidgets import QApplication, QLabel
    QApplication.instance() or QApplication([])
    import stream_inspector as si
    from flowsheet_model import Block, Flowsheet
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="A", eq_type="Vessel — vertical", S=1.0),
                 2: Block(id=2, name="B", eq_type="Vessel — vertical", S=1.0)}
    fs.streams = {stream.id: stream}
    panel = si.StreamInspectorPanel()
    panel.load_stream(stream, fs)
    sect = panel._sec_propiedades_calc()
    # Se copian texto, nombre y tooltip antes de que el panel se destruya.
    labels = [_Lbl(c.text(), c.objectName(), c.toolTip())
              for c in sect.findChildren(QLabel)]
    panel.deleteLater()
    fuentes = [c.text() for c in labels if c.objectName() == "prop_source"]
    return [c.text() for c in labels], fuentes, labels


class _Lbl:
    def __init__(self, text, name, tip):
        self._t, self._n, self._tip = text, name, tip

    def text(self):
        return self._t

    def objectName(self):
        return self._n

    def toolTip(self):
        return self._tip


def _stream(**kw):
    from flowsheet_model import Stream
    base = dict(id=10, name="S", src=1, dst=2, mass_flow=100.0)
    base.update(kw)
    return Stream(**base)


def _valor(textos, unidad):
    return float([t for t in textos if t.endswith(unidad)][0].split()[0])


def test_inspector_vapor_puro_usa_if97_y_iapws_2008():
    s = _stream(composition={"water": 1.0}, main_component="water",
                temperature=450.0, pressure_bar=60.0, phase="vapor")
    textos, fuentes, labels = _seccion(s)
    ref = wt.pure_water_display_properties({"water": 1.0}, "water", 450.0, 60.0, "vapor")
    assert _valor(textos, "kg/m³") == pytest.approx(ref["rho"], abs=5e-4)
    assert _valor(textos, "kJ/kg·K") == pytest.approx(ref["cp"], abs=5e-4)
    assert _valor(textos, "Pa·s") == pytest.approx(ref["mu"], rel=1e-3)
    # ρ, μ, caudal, Cp, h, en ese orden.
    assert fuentes == ["IF97", "IAPWS 2008", "IF97", "IF97", "IF97"]
    assert any(c.objectName() == "prop_source_note" for c in labels)
    tips = [c.toolTip() for c in labels if c.objectName() == "prop_source"]
    assert "R7-97" in tips[0] and "R12-08" in tips[1]


def test_inspector_liquido_puro_muestra_if97_pero_h_del_modelo():
    s = _stream(composition={"water": 1.0}, main_component="water",
                temperature=120.0, pressure_bar=60.0, phase="liquid")
    textos, fuentes, labels = _seccion(s)
    assert fuentes == ["IF97", "IAPWS 2008", "IF97", "IF97", "modelo"]
    nota = [c.text() for c in labels if c.objectName() == "prop_source_note"][0]
    assert "A2.3" in nota


def test_inspector_mezcla_no_cambia_numeros():
    """La mezcla no usa IF97: Cp y μ del modelo como antes de A2.5; desde
    D1.1 la ρ (y el caudal) de gas lleva el Z de Peng-Robinson (Z, ρ y
    caudal con etiqueta «PR»)."""
    import pressure_drop as pd
    import stream_enthalpy as se
    import thermo_db as td
    comp = {"water": 0.75, "methane": 0.25}
    s = _stream(composition=dict(comp), temperature=400.0, pressure_bar=25.0,
                phase="gas")
    textos, fuentes, labels = _seccion(s)
    assert fuentes == ["PR", "PR", "modelo", "PR", "modelo", "modelo"]
    assert not any(c.objectName() == "prop_source_note" for c in labels)
    mw = 1.0 / (0.75 / td.get("water").mw + 0.25 / td.get("methane").mw)
    z = se.vapor_residual(s)["Z"]
    rho = 25e5 * mw * 1e-3 / (z * 8.314 * 673.15)
    assert _valor(textos, "kg/m³") == pytest.approx(rho, abs=5e-4)
    assert _valor(textos, "kJ/kg·K") == pytest.approx(
        td.cp_mix_kJ_kg_K(comp, 400.0, "gas"), abs=5e-4)
    assert _valor(textos, "Pa·s") == pytest.approx(
        pd._viscosity_Pa_s(comp, 673.15, "gas"), rel=1e-3)

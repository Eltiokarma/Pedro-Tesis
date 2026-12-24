"""D4.3: el inspector de corrientes resuelve M, ρ y Cp con la misma fuente
que el solver (thermo_db → components.py → Cp manual) y no omite a nadie:
si un componente no tiene dato, la fila dice cuál y qué fracción quedó
fuera (antes, en `centrifuge`, saltaba la caliza y mostraba M = 18,02)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class _Lbl:
    def __init__(self, c):
        self.text, self.name, self.tip = c.text(), c.objectName(), c.toolTip()


def _seccion(stream, fs=None):
    """Textos de la sección «Propiedades», copiados antes de destruirla."""
    from PySide6.QtWidgets import QApplication, QLabel
    QApplication.instance() or QApplication([])
    import stream_inspector as si
    if fs is None:
        from flowsheet_model import Block, Flowsheet
        fs = Flowsheet()
        fs.blocks = {1: Block(id=1, name="A", eq_type="Vessel — vertical", S=1.0),
                     2: Block(id=2, name="B", eq_type="Vessel — vertical", S=1.0)}
        fs.streams = {stream.id: stream}
    panel = si.StreamInspectorPanel()
    panel.load_stream(stream, fs)
    sect = panel._sec_propiedades_calc()
    labels = [_Lbl(c) for c in sect.findChildren(QLabel)]
    panel.deleteLater()
    return labels


def _valor(labels, unidad):
    return float([c.text for c in labels if c.text.endswith(unidad)][0]
                 .split()[0].replace(",", ""))


def _gaps(labels):
    return [c.text for c in labels if c.name == "prop_gap"]


def _stream(**kw):
    from flowsheet_model import Stream
    base = dict(id=10, name="S", src=1, dst=2, mass_flow=100.0)
    base.update(kw)
    return Stream(**base)


@pytest.fixture(scope="module")
def slurry():
    import examples_registry
    import flowsheet_solver as fsv
    fs = examples_registry.load_example("centrifuge")
    fsv.solve(fs)
    s = next(x for x in fs.streams.values() if x.name == "S-slurry")
    return s, fs


def test_centrifuge_slurry_m_de_mezcla_incluye_la_caliza(slurry):
    s, fs = slurry
    assert s.composition == pytest.approx({"limestone": 0.15, "water": 0.85})
    # A mano: M_CaCO3 = 100,09 g/mol (components.py, «limestone»; no está
    # en thermo_db) y M_agua = 18,015 g/mol (thermo_db).
    #   M = 1 / (0,15/100,09 + 0,85/18,015) = 1 / 0,0486816 = 20,542 g/mol
    m_esperada = 1.0 / (0.15 / 100.09 + 0.85 / 18.015)
    assert m_esperada == pytest.approx(20.542, abs=1e-3)
    labels = _seccion(s, fs)
    assert _valor(labels, "g/mol") == pytest.approx(m_esperada, abs=5e-3)
    # El flujo molar sale de esa M: ṁ [kg/h] / M.
    mdot_kg_h = 30000.0 * 1000.0 / (8760.0 * 3600.0) * 3600.0
    assert _valor(labels, "kmol/h") == pytest.approx(mdot_kg_h / m_esperada,
                                                    abs=5e-3)
    # M completa: ninguna nota de faltante en M ni en flujo molar.
    assert not any(g.startswith("sin M") for g in _gaps(labels))


def test_centrifuge_slurry_cp_igual_al_del_solver(slurry):
    import stream_enthalpy as se
    import thermo_db as td
    s, fs = slurry
    labels = _seccion(s, fs)
    # Cp = 0,85·Cp_agua(thermo_db) + 0,15·0,840 (components.py, caliza).
    cp_esperado = 0.85 * td.cp_kJ_kg_K("water", s.temperature, "liquid") + 0.15 * 0.840
    assert se._resolve_cp(s) == pytest.approx(cp_esperado, abs=1e-9)
    assert _valor(labels, "kJ/kg·K") == pytest.approx(cp_esperado, abs=5e-4)
    assert not any(g.startswith("sin Cp") for g in _gaps(labels))


def test_centrifuge_slurry_rho_dice_que_falta_la_caliza(slurry):
    s, fs = slurry
    labels = _seccion(s, fs)
    gaps = _gaps(labels)
    # Ni thermo_db ni components.py tienen densidad para la caliza.
    assert "sin ρ: limestone (15.0 % en masa) · valor calculado con el resto" in gaps
    fuentes = {c.text for c in labels if c.name == "prop_source"}
    assert "parcial" in fuentes


def test_componente_sin_dato_se_avisa_y_no_se_omite():
    """Un componente que no está en ninguna base: M, ρ y Cp lo nombran con
    su fracción; la h del solver queda n/d y dice por qué."""
    import thermo_db as td
    s = _stream(composition={"water": 0.9, "unobtainium_d43": 0.1},
                main_component="water", temperature=40.0, pressure_bar=2.0,
                phase="liquid")
    assert td.get("unobtainium_d43") is None
    labels = _seccion(s)
    gaps = _gaps(labels)
    falta = "unobtainium_d43 (10.0 % en masa)"
    assert f"sin M: {falta} · valor calculado con el resto" in gaps
    assert f"sin ρ: {falta} · valor calculado con el resto" in gaps
    assert f"sin Cp: {falta} · valor calculado con el resto" in gaps
    assert f"sin Cp: {falta}" in gaps                 # fila de h (n/d)
    # El valor parcial es el de la masa con dato (agua), marcado «parcial».
    assert _valor(labels, "g/mol") == pytest.approx(td.get("water").mw, abs=5e-3)
    fuentes = [c.text for c in labels if c.name == "prop_source"]
    assert fuentes.count("parcial") >= 4
    assert any(c.text == "n/d" for c in labels)


def test_sin_ningun_dato_es_nd_con_aviso():
    s = _stream(composition={"unobtainium_d43": 1.0}, temperature=40.0,
                phase="liquid")
    labels = _seccion(s)
    assert not any(c.text.endswith("g/mol") for c in labels)
    assert "sin M: unobtainium_d43 (100.0 % en masa)" in _gaps(labels)


def test_mezcla_completa_no_cambia():
    """Todo en thermo_db: mismos números que antes de D4.3 y sin avisos."""
    import pressure_drop as pd
    import thermo_db as td
    comp = {"ethanol": 0.12, "water": 0.88}
    s = _stream(composition=dict(comp), temperature=30.0, pressure_bar=1.5,
                phase="liquid")
    labels = _seccion(s)
    assert _gaps(labels) == []
    assert "parcial" not in [c.text for c in labels if c.name == "prop_source"]
    mw = 1.0 / sum(w / td.get(c).mw for c, w in comp.items())
    assert _valor(labels, "g/mol") == pytest.approx(mw, abs=5e-3)
    assert _valor(labels, "kg/m³") == pytest.approx(
        pd._density_kg_m3(comp, 303.15, "liquid", 1.5e5), abs=5e-4)
    assert _valor(labels, "kJ/kg·K") == pytest.approx(
        td.cp_mix_kJ_kg_K(comp, 30.0, "liquid"), abs=5e-4)


def test_helpers_reportan_fuente_por_componente():
    import stream_inspector as si
    r = si.mix_molar_mass({"limestone": 0.15, "water": 0.85})
    assert r["sources"] == {"limestone": "components.py", "water": "thermo_db"}
    assert r["missing"] == []
    r = si.mix_liquid_density({"limestone": 0.15, "water": 0.85}, 25.0)
    assert r["missing"] == [("limestone", pytest.approx(0.15))]

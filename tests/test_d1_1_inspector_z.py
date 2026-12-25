"""D1.1: el inspector de corrientes calcula la densidad y el caudal
volumétrico de los gases con el Z de Peng-Robinson (el mismo estado de la
entalpía residual de D1) y dice de dónde sale Z; si PR no aplica, Z = 1 con
su etiqueta. Solo visualización: no mueve goldens.

S-3 de `methanol` (CO 35,4 %, H₂ 5,0 %, metanol 59,6 % en masa; 260 °C,
80 bar) se verifica contra un Peng-Robinson escrito aquí desde cero
(Peng y Robinson 1976, ec. 4–7 y 12–17; reglas de van der Waals con
k_ij = 0), con la cúbica resuelta por numpy.roots y no por eos.py.
"""
import math
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

R = 8.314462618  # J/(mol·K), CODATA 2018


def _z_pr_independiente(comp_masa, T_K, P_Pa):
    """Z de vapor de PR, sin importar eos.py (solo las constantes de
    thermo_db: Tc, Pc, ω y M)."""
    import thermo_db as td
    datos = []
    for nombre, w in comp_masa.items():
        c = td.get(nombre)
        datos.append((w / c.mw, c.tc_c + 273.15, c.pc_bar * 1e5, c.omega))
    n_tot = sum(d[0] for d in datos)
    y = [d[0] / n_tot for d in datos]
    a, b = [], []
    for _, Tc, Pc, w in datos:
        m = 0.37464 + 1.54226 * w - 0.26992 * w * w
        alfa = (1 + m * (1 - math.sqrt(T_K / Tc))) ** 2
        a.append(0.45724 * R**2 * Tc**2 / Pc * alfa)
        b.append(0.07780 * R * Tc / Pc)
    am = sum(y[i] * y[j] * math.sqrt(a[i] * a[j])
             for i in range(len(y)) for j in range(len(y)))
    bm = sum(yi * bi for yi, bi in zip(y, b))
    A = am * P_Pa / (R * T_K) ** 2
    B = bm * P_Pa / (R * T_K)
    raices = np.roots([1.0, -(1 - B), A - 3 * B * B - 2 * B,
                       -(A * B - B * B - B ** 3)])
    reales = [r.real for r in raices if abs(r.imag) < 1e-10 and r.real > B]
    return max(reales)


def _s3_methanol():
    import examples_registry
    import flowsheet_solver as fsv
    fs = examples_registry.load_example("methanol")
    fsv.solve(fs)
    return next(x for x in fs.streams.values() if x.name == "S-3"), fs


def _filas(stream, fs):
    """{etiqueta: (valor, fuente, tooltip de la fuente)} de «Propiedades»."""
    from PySide6.QtWidgets import QApplication, QFrame, QLabel
    QApplication.instance() or QApplication([])
    import stream_inspector as si
    panel = si.StreamInspectorPanel()
    panel.load_stream(stream, fs)
    sect = panel._sec_propiedades_calc()
    filas = {}
    for fr in sect.findChildren(QFrame):
        labs = [c for c in fr.findChildren(QLabel) if c.parent() is fr]
        if len(labs) < 2:
            continue
        fuente = [c for c in labs if c.objectName() == "prop_source"]
        filas.setdefault(labs[0].text(), (
            labs[1].text(),
            fuente[0].text() if fuente else None,
            fuente[0].toolTip() if fuente else ""))
    panel.deleteLater()
    return filas


def test_z_de_s3_methanol_contra_pr_independiente():
    import stream_inspector as si
    s, _ = _s3_methanol()
    assert (s.temperature, s.pressure_bar, s.phase) == (260.0, 80.0, "gas")
    z_ref = _z_pr_independiente(s.composition, s.temperature + 273.15,
                                s.pressure_bar * 1e5)
    z, (tag, tip) = si.gas_compressibility(s)
    assert z_ref == pytest.approx(0.976, abs=5e-4)      # lo que dice el roadmap
    assert z == pytest.approx(z_ref, rel=1e-9)
    assert tag == "PR" and "Peng-Robinson" in tip and "D1" in tip


def test_inspector_s3_rho_y_caudal_con_z_de_pr():
    s, fs = _s3_methanol()
    filas = _filas(s, fs)
    z_ref = _z_pr_independiente(s.composition, s.temperature + 273.15,
                                s.pressure_bar * 1e5)
    import stream_inspector as si
    mw = si.mix_molar_mass(s.composition)["value"]
    rho_ideal = s.pressure_bar * 1e5 * mw * 1e-3 / (8.314 * (s.temperature + 273.15))
    valor, tag, tip = filas["Factor Z"]
    assert float(valor) == pytest.approx(z_ref, abs=5e-5) and tag == "PR"
    valor, tag, tip = filas["Densidad ρ"]
    rho = float(valor.split()[0])
    assert rho == pytest.approx(rho_ideal / z_ref, abs=1e-3)
    assert rho == pytest.approx(33.003, abs=1e-3)       # antes 32,204 (Z = 1)
    assert tag == "PR" and "Z·R·T" in tip
    from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
    mdot = s.mass_flow * TM_TO_KG / SEC_PER_YEAR
    valor, tag, _ = filas["Caudal volumétrico"]
    q = float(valor.split()[0].replace(",", ""))
    assert q == pytest.approx(mdot / (rho_ideal / z_ref) * 3600, abs=0.01)
    assert tag == "PR"


def test_sin_constantes_de_pr_z_1_con_etiqueta():
    from flowsheet_model import Stream
    import stream_inspector as si
    s = Stream(id=10, name="S", src=1, dst=2, mass_flow=100.0,
               composition={"methane": 0.9, "glucose": 0.1},
               temperature=200.0, pressure_bar=20.0, phase="gas")
    z, (tag, tip) = si.gas_compressibility(s)
    assert z == 1.0 and tag == "Z = 1"
    assert "faltan Tc/Pc/ω de glucose" in tip
    from flowsheet_model import Block, Flowsheet
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="A", eq_type="Vessel — vertical", S=1.0),
                 2: Block(id=2, name="B", eq_type="Vessel — vertical", S=1.0)}
    fs.streams = {10: s}
    filas = _filas(s, fs)
    assert filas["Factor Z"][:2] == ("1.0000", "Z = 1")
    assert filas["Densidad ρ"][1] == "Z = 1"
    assert "gas ideal" in filas["Densidad ρ"][2]


def test_liquido_sin_fila_z():
    from flowsheet_model import Block, Flowsheet, Stream
    s = Stream(id=10, name="S", src=1, dst=2, mass_flow=100.0,
               composition={"methanol": 1.0}, main_component="methanol",
               temperature=25.0, pressure_bar=1.0, phase="liquid")
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="A", eq_type="Vessel — vertical", S=1.0),
                 2: Block(id=2, name="B", eq_type="Vessel — vertical", S=1.0)}
    fs.streams = {10: s}
    assert "Factor Z" not in _filas(s, fs)

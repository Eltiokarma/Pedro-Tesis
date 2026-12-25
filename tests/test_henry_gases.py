"""Gases sobre su Tc en el flash NRTL: ley de Henry, no Antoine extrapolado.

Hallazgos 4 y 10 de la auditoría del solver (2026-12-25):
  4. El CO₂ a 32 °C (> Tc = 31 °C) se trataba con Raoult y una Psat de
     Antoine extrapolada (75 bar): K = 69 en vez de ≈ 2 000.  En `ethanol`
     el líquido de V-101 llevaba 3,12 % de CO₂ en masa (304 t/a) y el
     destilado de T-101 35,5 %.
 10. El rocío del destilado VAPOR se calculaba sin los no condensables.

Referencia de las constantes: Sander (2015), Atmos. Chem. Phys. 15, 4399
(ver henry.py y docs/HENRY_GASES.md).
"""

import io
import json
import math
import os
import sys
import contextlib

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import henry  # noqa: E402
import nrtl  # noqa: E402

RHO_W_MOLAR = 55_345.0   # mol/m³, agua a 25 °C: 997,05 kg/m³ / 18,015 g/mol


def _sander_recommended_bar(T_K):
    """CO₂ en agua con los valores recomendados de Sander (2015), citados de
    memoria: Hcp = 3,3e-4 mol m⁻³ Pa⁻¹, d ln Hcp/d(1/T) = 2 400 K."""
    hcp = 3.3e-4 * math.exp(2400.0 * (1.0 / T_K - 1.0 / 298.15))
    return RHO_W_MOLAR / hcp / 1e5


def _carroll_1991_bar(T_K):
    """Carroll, Slupsky y Mather, J. Phys. Chem. Ref. Data 20, 1201 (1991),
    273–433 K, citada de memoria: ln(H/MPa) = −6,8346 + 1,2817e4/T
    − 3,7668e6/T² + 2,997e8/T³."""
    ln_h = (-6.8346 + 1.2817e4 / T_K - 3.7668e6 / T_K ** 2
            + 2.997e8 / T_K ** 3)
    return math.exp(ln_h) * 10.0


def test_constante_co2_a_30C_contra_sander_y_carroll():
    T = 303.15
    H = henry.henry_water_bar("co2", T)
    assert H == pytest.approx(1844.5, rel=1e-3)
    # La digitalización (thermo 0.6.1) difiere 3,6 % del valor recomendado
    # de Sander; Carroll 1991 coincide a 0,3 %.
    assert H == pytest.approx(_sander_recommended_bar(T), rel=0.05)
    assert H == pytest.approx(_carroll_1991_bar(T), rel=0.01)
    assert henry.henry_water_bar("carbon dioxide", T) == H


def test_K_co2_en_agua_a_30C_es_henry():
    """Flash agua/CO₂ a 30 °C y 1 atm: K_CO₂ = H/P (líquido ≈ agua pura)."""
    T, P = 303.15, 1.01325
    res = nrtl.flash_TP(["water", "co2"], [0.5, 0.5], T, P)
    assert res is not None
    assert res["henry"] == ["co2"]
    assert res["noncondensable"] == []
    K_co2 = res["K"][1]
    H = henry.henry_water_bar("co2", T)
    xw = res["x_water_solvent"]
    assert xw == pytest.approx(1.0)
    assert K_co2 == pytest.approx(H / P, rel=1e-6)
    assert K_co2 == pytest.approx(_sander_recommended_bar(T) / P, rel=0.05)
    # Raoult con Antoine extrapolado daba K ≈ 70: 26 veces menos.
    assert K_co2 > 1500
    # Solubilidad: x_CO₂ = y_CO₂·P/H.
    x_co2 = res["x"][1]
    assert x_co2 == pytest.approx(res["y"][1] * P / H, rel=1e-4)


def test_bajo_tc_sigue_raoult_sin_agua():
    """Bajo su Tc y sin solvente acuoso un gas sigue Raoult (gas licuado,
    separación de aire); en agua sigue Henry también bajo la Tc."""
    res = nrtl.flash_TP(["nitrogen", "oxygen"], [0.79, 0.21], 85.0, 1.5)
    assert res["henry"] == [] and res["noncondensable"] == []
    res = nrtl.flash_TP(["co2", "ethanol"], [0.5, 0.5], 288.15, 1.01325)
    assert res["henry"] == []
    res = nrtl.flash_TP(["water", "co2"], [0.5, 0.5], 293.15, 1.01325)
    assert res["henry"] == ["co2"]


def test_supercritico_sin_henry_es_no_condensable():
    """Amoníaco a 150 °C (Tc = 132 °C), sin constante en la tabla: no se
    extrapola su Antoine; va todo al vapor y el resultado lo declara."""
    assert not henry.has_henry("ammonia")
    res = nrtl.flash_TP(["water", "ammonia"], [0.8, 0.2], 423.15, 3.0)
    assert res is not None
    assert res["noncondensable"] == ["ammonia"]
    assert res["x"][1] < 1e-8


def test_solvente_sin_agua_no_disuelve_el_gas():
    """La constante es en agua: en un líquido sin agua el gas no se disuelve
    (cota baja declarada en henry.py)."""
    res = nrtl.flash_TP(["ethanol", "co2"], [0.9, 0.1], 305.15, 1.01325)
    assert res["henry"] == ["co2"]
    assert res["x_water_solvent"] == 0.0
    assert res["x"][1] < 1e-6


def test_avisos_del_flash():
    import flowsheet_solver as fsv
    ok = fsv._flash_gas_messages("V-1", {"henry": ["co2"],
                                         "x_water_solvent": 0.97,
                                         "noncondensable": []}, 305.15)
    assert len(ok) == 1 and ok[0].startswith("ℹ") and "Henry" in ok[0]
    hot = fsv._flash_gas_messages("V-1", {"henry": ["co2"],
                                          "x_water_solvent": 0.97,
                                          "noncondensable": []}, 360.0)
    assert hot[0].startswith("⚠") and "rango" in hot[0]
    org = fsv._flash_gas_messages("V-1", {"henry": ["co2"],
                                          "x_water_solvent": 0.5,
                                          "noncondensable": []}, 305.15)
    assert any(m.startswith("⚠") and "agua" in m for m in org)
    nc = fsv._flash_gas_messages("V-1", {"henry": [],
                                         "noncondensable": ["ammonia"]},
                                 423.15)
    assert nc[0].startswith("⚠") and "no condensable" in nc[0]


def _solve(name):
    import flowsheet_model as fm
    import flowsheet_solver as fsv
    with open(os.path.join(ROOT, "data", "examples", f"{name}.json"),
              encoding="utf-8") as fh:
        data = json.load(fh)
    fs = fm.Flowsheet.from_dict(data)
    with contextlib.redirect_stdout(io.StringIO()):
        res = fsv.solve(fs)
    return fs, res


def _stream(fs, name):
    return next(s for s in fs.streams.values() if s.name == name)


def _block(fs, name):
    return next(b for b in fs.blocks.values() if b.name == name)


def test_ethanol_V101_co2_disuelto_por_henry():
    fs, res = _solve("ethanol")
    d = _block(fs, "V-101")._flash_diagnostics
    i = d["names"].index("co2")
    assert d["T_K"] == pytest.approx(305.15)
    # K = H(32 °C)/(x'_agua·P) ≈ 1 941/(0,975·1,013) ≈ 1 960 (antes 69).
    assert 1800 < d["K"][i] < 2100
    liq = _stream(fs, "S-2")
    w_co2 = liq.composition["co2"]
    # Henry estimado en la auditoría: ≈ 0,115 % en masa (antes 3,12 %).
    assert w_co2 == pytest.approx(0.00115, rel=0.1)
    assert liq.mass_flow * w_co2 < 15.0          # t/a; antes 304
    dist = _stream(fs, "S-EtOH")
    assert dist.composition["co2"] < 0.03        # antes 0,355
    # Balance del CO₂ en V-101: entra = vapor + líquido.
    feed = next(s for s in fs.streams.values()
                if s.dst == _block(fs, "V-101").id)
    co2_in = feed.mass_flow * feed.composition["co2"]
    co2_out = sum(s.mass_flow * (s.composition or {}).get("co2", 0.0)
                  for s in fs.streams.values()
                  if s.src == _block(fs, "V-101").id)
    assert co2_out == pytest.approx(co2_in, rel=1e-9)


def test_destilado_vapor_rocio_con_no_condensables():
    """Hallazgo 10: el rocío del destilado vapor incluye los gases."""
    import flowsheet_solver as fsv
    fs, res = _solve("ethylene_crk")
    top = _stream(fs, "S-etileno")
    assert "vapor" in (top.src_port or "")
    y_full = fsv._mass_to_mol(top.composition)
    assert y_full.get("hydrogen", 0.0) > 0.3      # molar
    dew_full = nrtl.dew_point(list(y_full), list(y_full.values()),
                              top.pressure_bar, henry=True)
    y_cond = fsv._drop_noncondensables(y_full)
    dew_cond = nrtl.dew_point(list(y_cond), list(y_cond.values()),
                              top.pressure_bar)
    assert top.temperature == pytest.approx(dew_full[0] - 273.15, abs=0.05)
    assert dew_cond[0] - dew_full[0] > 10.0


def test_rocio_destilado_ethanol_auditoria():
    """Composición del destilado de `ethanol` antes del arreglo (auditoría,
    q4.py): sin CO₂ 351,4 K; con CO₂ ≈ 340,4 K."""
    import flowsheet_solver as fsv
    y = fsv._mass_to_mol({"water": 0.0005, "ethanol": 0.6445, "co2": 0.3551})
    full = nrtl.dew_point(list(y), list(y.values()), 1.013, henry=True)
    cond = fsv._drop_noncondensables(y)
    only = nrtl.dew_point(list(cond), list(cond.values()), 1.013)
    assert only[0] == pytest.approx(351.4, abs=0.2)
    assert full[0] == pytest.approx(340.4, abs=0.3)

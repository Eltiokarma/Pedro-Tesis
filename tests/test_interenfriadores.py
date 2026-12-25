"""
tests/test_interenfriadores.py — el calor de los interenfriadores de un
compresor multietapa se cobra (agua de enfriamiento) y se costea
(docs/A2_IF97_SOLVER.md, «Interenfriadores»).

Antes ``_q_intercool_kW`` solo entraba en el balance de energía del
compresor: ``compute_utilities_from_duties`` cobraba la electricidad pero
no el agua de los interenfriadores, y estos no tenían CAPEX (methanol
K-101: 529 kW; industrial K-101: 1,9 MW).
"""
import os
import sys
import warnings

import pytest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import capex
import equipment_ports as ep
import equipment_sizing as es
import examples_registry as reg
import flowsheet_export as fx
import flowsheet_solver as fsv

_CACHE = {}


def _resuelto(clave):
    if clave not in _CACHE:
        fs = reg.load_example(clave)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fsv.solve(fs)
            rows, summ = fx.compute_utilities_from_duties(fs)
        _CACHE[clave] = (fs, rows, {s[0]: s for s in summ})
    return _CACHE[clave]


@pytest.mark.parametrize("clave,comp,q_kW,n", [
    ("methanol", "K-101", 529.4, 3),
    ("industrial", "K-101", 1906.6, 3),
    ("ammonia", "K-101", 594.5, 3),
    ("gas_expander", "K-101", 571.5, 1),
    ("hda_full", "K-102", 354.9, 2),
])
def test_interenfriadores_se_cobran_con_agua(clave, comp, q_kW, n):
    fs, _, summ = _resuelto(clave)
    b = next(b for b in fs.blocks.values() if b.name == comp)
    ic = es.intercooler_units(fs, b)
    assert ic["Q_kW"] == pytest.approx(q_kW, abs=0.1)
    assert ic["n"] == n
    fila = summ[f"{comp} (interenfriadores ×{n})"]
    assert fila[1] == "cooling_water"
    assert fila[3] == pytest.approx(
        ep.utility_consumption("cooling_water", ic["Q_kW"]))
    # la electricidad del compresor sigue igual
    assert summ[comp][1] == "electricity"


def test_methanol_264_kt_de_agua():
    fs, _, summ = _resuelto("methanol")
    # 529,4 kW · 3 600 · 8 760 / (4,18 · 15 K... = Δh 63 kJ/kg) / 1 000
    assert summ["K-101 (interenfriadores ×3)"][3] == pytest.approx(
        529.4 * 3600 * 8760 / 63.0 / 1000, rel=1e-3)


def test_area_y_costo_de_los_interenfriadores():
    fs, _, _ = _resuelto("methanol")
    b = next(b for b in fs.blocks.values() if b.name == "K-101")
    ic = es.intercooler_units(fs, b)
    # gas 169,6 → 35 °C (máx. de succión 25 y 30 + 5 K) contra agua 30 → 45
    assert ic["T_hot_out_C"] == 35.0
    assert ic["dTlm"] == pytest.approx(
        ((169.6 - 45) - 5) / __import__("math").log((169.6 - 45) / 5), rel=1e-3)
    assert ic["area_m2"] == pytest.approx(
        ic["Q_each_kW"] * 1000 / (120 * ic["dTlm"]), rel=1e-9)
    cost = capex.intercooler_cost(fs, b)
    assert cost["n"] == 3 and cost["CBM"] > 0
    assert cost["area_cost_m2"] == ic["area_m2"]       # 39,5 m² > S_min 10
    con = capex.compute_fci(fs)["sum_cbm"]
    # sin los interenfriadores el ΣCBM baja exactamente su CBM
    rows = fx.collect_equipment_rows(fs)
    q = b._q_intercool_kW
    b._q_intercool_kW = 0.0
    try:
        sin = capex.compute_fci(fs)["sum_cbm"]
    finally:
        b._q_intercool_kW = q
    assert con - sin == pytest.approx(cost["CBM"], rel=1e-9)
    k101 = next(r for r in rows if r["Tag"] == "K-101")
    assert k101["Intercoolers N°"] == 3
    assert k101["Intercoolers CBM USD (2024)"] == pytest.approx(cost["CBM"])


def test_interenfriador_chico_se_costea_en_el_area_minima():
    """smr_eq K-101: 2,4 m² cada uno → se costea como 10 m² (S_min de
    Turton), sin extrapolar la correlación hacia áreas chicas."""
    fs, _, _ = _resuelto("smr_eq")
    b = next(b for b in fs.blocks.values() if b.name == "K-101")
    cost = capex.intercooler_cost(fs, b)
    assert cost["area_m2"] < 10.0
    assert cost["area_cost_m2"] == 10.0


def test_compresor_de_una_etapa_sin_interenfriador():
    fs, _, summ = _resuelto("blower")
    for b in fs.blocks.values():
        assert es.intercooler_units(fs, b) is None
    assert not any("interenfriadores" in k for k in summ)


def test_demanda_de_agua_para_la_torre_incluye_interenfriadores():
    fs, _, _ = _resuelto("methanol")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        agg = fx.aggregate_utility_demand(fs)
    b = next(b for b in fs.blocks.values() if b.name == "K-101")
    ic = es.intercooler_units(fs, b)
    assert agg["cooling_water"] >= ic["Q_kW"]

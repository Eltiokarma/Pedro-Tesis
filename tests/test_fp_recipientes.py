"""Factor de presión de recipientes, torres y reactores: Forma 2 de Turton.

Turton, Apéndice A, ec. A.2 (citada de memoria, ver docs/FP_RECIPIENTES.md):

    F_P,vessel = [ (P+1)·D / (2·(850 − 0,6·(P+1))) + 0,00315 ] / 0,0063

con P en barg y D en m, y F_P = 1 como mínimo (pared t_min = 6,3 mm).
Los valores esperados se calcularon a mano con D = 2 m.
"""
import math

import pytest

import equipment_costs as ec
import equipment_sizing as es


# ── Forma 2 a mano, D = 2 m ──────────────────────────────────────────
#  10 barg: 11·2 / (2·(850 − 6,6))  = 22 / 1686,8   = 0,013042
#           (0,013042 + 0,00315) / 0,0063 = 2,5702
#  50 barg: 51·2 / (2·(850 − 30,6)) = 102 / 1638,8  = 0,062241
#           (0,062241 + 0,00315) / 0,0063 = 10,3795
# 200 barg: 201·2 / (2·(850 − 120,6)) = 402 / 1458,8 = 0,275569
#           (0,275569 + 0,00315) / 0,0063 = 44,2411
@pytest.mark.parametrize("p_barg, fp_mano", [
    (10.0, 2.5702),
    (50.0, 10.3795),
    (200.0, 44.2411),
])
def test_forma2_reproducida_a_mano(p_barg, fp_mano):
    assert ec._fp_vessel_pressure(p_barg, 2.0) == pytest.approx(fp_mano,
                                                                abs=5e-4)


def test_forma2_minimo_1_y_vacio():
    # 1 barg, D = 1 m: t = 2·1/(2·848,8) + 0,00315 = 0,00433 m < t_min → 1
    assert ec._fp_vessel_pressure(1.0, 1.0) == 1.0
    # Vacío (P < −0,5 barg): 1,25 de Turton.
    assert ec._fp_vessel_pressure(-0.7, 2.0) == 1.25


def test_forma2_fuera_de_rango_marcada():
    """Sobre 0,385·S·E (pared delgada) se evalúa en el límite y se marca."""
    fp, fuera = ec._fp_vessel_detail(1999.0, 1.3)
    fp_lim, fuera_lim = ec._fp_vessel_detail(ec.FP_VESSEL_P_MAX_BARG, 1.3)
    assert fuera and not fuera_lim
    assert fp == pytest.approx(fp_lim)
    assert ec.FP_VESSEL_P_MAX_BARG == pytest.approx(0.385 * 850 - 1)


def test_bare_module_cost_usa_forma2_con_D_desde_volumen():
    """Recipiente vertical de 18 m³ a 199 barg (V-101 de `ammonia`):
    D = (4·18/(3π))^(1/3) = 1,969 m con L/D = 3 y FP ≈ 43, no 1,49."""
    r = ec.bare_module_cost("Vessel — vertical", 18.0,
                            P_op_bar=199.0 + 1.01325)
    D = (4 * 18.0 / (3 * math.pi)) ** (1 / 3)
    assert r["D_m"] == pytest.approx(D)
    assert "L/D = 3" in r["D_origen"]
    assert r["FP"] == pytest.approx(ec._fp_vessel_pressure(199.0, D))
    assert r["FP"] == pytest.approx(43.32, abs=0.01)
    assert r["FBM"] == pytest.approx(2.25 + 1.82 * r["FP"])
    assert not r["FP_fuera_rango"]


def test_diametro_declarado_manda():
    r = ec.bare_module_cost("Vessel — vertical", 18.0,
                            P_op_bar=50.0 + 1.01325, D_m=2.0)
    assert r["D_origen"] == "declarado"
    assert r["FP"] == pytest.approx(10.3795, abs=5e-4)


def test_torre_usa_la_altura_de_size_tower():
    """Torre: D = √(4V/(πH)) con la H de size_tower (N = 10, η = 0,7,
    0,6 m entre platos y 3 m de cabezal por omisión)."""
    H = es.tower_height_m(None)
    assert H == pytest.approx(10 / 0.7 * 0.6 + 3.0)
    r = ec.bare_module_cost("Tower (column shell)", 45.0,
                            P_op_bar=24.0 + 1.01325)
    assert r["D_m"] == pytest.approx(math.sqrt(4 * 45.0 / (math.pi * H)))


def test_reactor_a_2000_bar_marca_fuera_de_rango():
    r = ec.bare_module_cost("Reactor — autoclave", 5.0,
                            P_op_bar=2000.0)
    assert r["FP_fuera_rango"]


def test_otras_categorias_sin_cambio():
    """Los intercambiadores siguen con la Forma 1 (log-cuadrática)."""
    r = ec.bare_module_cost("Heat exch. — fixed tube", 100.0,
                            P_op_bar=50.0 + 1.01325)
    assert r.get("D_m") is None
    assert r["FP"] == pytest.approx(
        ec._fp_log_quadratic(50.0, "Heat exchangers"))

"""A6.1 — área de orificio requerida de la PSV para vapor (API 520 Parte I)
y elección del orificio normalizado de API 526.

Clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md):

· Reproducción publicada: Ejemplo 4 de API 520 Parte I, 7.ª ed. (vapor
  saturado, W = 69 615 kg/h, P1 = 12 236 kPa a, K_d = 0,975, K_b = K_c = 1).
  El estándar no se leyó directamente: el enunciado y el resultado
  (1 103 mm², orificio K) son los de su transcripción en fluids 1.3.1
  (API520_A_steam, docstring «Example 4 from [1] 7th edition, matches»).
  Aquí sale 1 099 mm² (−0,4 %) y el mismo orificio K; la diferencia es
  K_SH: para vapor saturado API pone K_SH = 1, fluids interpola su tabla
  de la 7.ª ed. a 592,5 K y obtiene 0,996.  Con ese K_SH el resultado
  coincide a 1e-5.
· Comparación entre simuladores: K_SH (tabla de la 10.ª ed.) y el área
  del caso sobrecalentado que fluids rotula «Example 4 from the 10th
  edition», ejecutando fluids 1.3.1 el 2026-12-24 (valores anotados aquí;
  fluids no es dependencia del repo).  Usa la misma tabla transcrita, así
  que prueba la interpolación, no los datos.
· Los demás casos (flowsheet con PSV) son números de prueba, no
  publicados.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import flowsheet_solver as fsv
import inspector_evidence as ie
import safety_valve as sv
from flowsheet_model import Block, Flowsheet, Stream

KGH = sv.KGH_TO_TMA


# ── tabla API 526 ─────────────────────────────────────────────────────
def test_orificios_api526():
    letras = [l for l, _ in sv.API526_ORIFICIOS]
    assert letras == list("DEFGHJKLMNPQRT")
    areas = [a for _, a in sv.API526_ORIFICIOS]
    assert areas == sorted(areas)
    assert dict(sv.API526_ORIFICIOS)["K"] == pytest.approx(1185.804)
    assert sv.orificio_api526(1185.0)[0] == "K"
    assert sv.orificio_api526(1186.0)[0] == "L"
    assert sv.orificio_api526(1.0)[0] == "D"
    assert sv.orificio_api526(26.0 * 645.16 + 1) is None


# ── K_N ───────────────────────────────────────────────────────────────
def test_k_n():
    assert sv.k_n(1000.0) == 1.0
    assert sv.k_n(10339.0) == 1.0
    # fluids 1.3.1: API520_N(12236e3) = 1.0114960771…; API redondea 1,01
    assert sv.k_n(12236.0) == pytest.approx(1.0114960771256918, rel=1e-12)
    with pytest.raises(ValueError):
        sv.k_n(23000.0)


# ── reproducción publicada: Ejemplo 4, API 520-I 7.ª ed. ──────────────
def test_ejemplo_4_api520_vapor_saturado():
    T_C = 592.5 - 273.15                    # bajo T_sat(12 236 kPa)
    assert T_C < sv.t_sat_c(12236.0)
    ksh = sv.k_sh(T_C, 12236.0)
    assert ksh == 1.0                       # saturado: K_SH = 1
    r = sv.area_vapor_api520(69615.0, 12236.0, ksh=ksh)
    publicado = 1103.47                     # mm² (transcripción de fluids)
    assert r["area_mm2"] == pytest.approx(publicado, rel=5e-3)
    assert r["area_mm2"] == pytest.approx(1099.0, abs=0.5)
    assert sv.orificio_api526(r["area_mm2"])[0] == "K"
    assert sv.orificio_api526(publicado)[0] == "K"
    # Toda la diferencia es K_SH (fluids interpola 0,99592 a 592,5 K).
    r2 = sv.area_vapor_api520(69615.0, 12236.0, ksh=0.99592)
    assert r2["area_mm2"] == pytest.approx(1103.4712423692733, rel=1e-5)


def test_forma_napier_usc_equivale_a_la_si():
    """190,5 es la constante 51,5 de Napier (lb/h, in², psia) pasada a
    kg/h, kPa y mm²: 645,16·6,894757/(0,45359237·51,5) = 190,4."""
    c = 645.16 * 6.894757 / (0.45359237 * 51.5)
    assert c == pytest.approx(190.5, abs=0.1)


# ── comparación ejecutada contra fluids 1.3.1 (tabla 10.ª ed.) ────────
@pytest.mark.parametrize("T_K, P_Pa, ksh_fluids", [
    (707.0389, 12236e3, 0.8551110999999998),
    (523.15, 1.1e6, 0.9515999999999999),
    (600.0, 1.1e6, 0.8797644),
    (700.0, 3e6, 0.817742),
    (850.0, 10e6, 0.7479640000000001),
])
def test_k_sh_tabla_10e_igual_a_fluids(T_K, P_Pa, ksh_fluids):
    assert sv.k_sh(T_K - 273.15, P_Pa / 1e3) == pytest.approx(
        ksh_fluids, abs=1e-9)


def test_ejemplo_sobrecalentado_10e_igual_a_fluids():
    ksh = sv.k_sh(707.0389 - 273.15, 12236.0)
    r = sv.area_vapor_api520(69615.0, 12236.0, ksh=ksh)
    assert r["area_mm2"] == pytest.approx(1285.1889319110735, rel=1e-9)
    assert sv.orificio_api526(r["area_mm2"])[0] == "L"


def test_k_sh_fuera_de_tabla():
    with pytest.raises(ValueError):
        sv.k_sh(700.0, 5000.0)
    assert sv.k_sh(180.0, 1000.0) == 1.0          # saturado


def test_capacidad_es_la_inversa_del_area():
    r = sv.area_vapor_api520(5000.0, 1500.0, ksh=0.9)
    w = sv.capacidad_vapor_api520(r["area_mm2"], 1500.0, ksh=0.9)
    assert w == pytest.approx(5000.0, rel=1e-12)


def test_presion_de_alivio_y_minimo_3_psi():
    pa = sv.presion_alivio_bar(11.013, 10.0)        # 10 bar g
    assert pa["P1_bar"] == pytest.approx(12.013) and not pa["minimo_3psi"]
    pa = sv.presion_alivio_bar(1.5, 10.0)           # 0,487 bar g
    assert pa["minimo_3psi"]
    assert pa["sobrepresion_bar"] == pytest.approx(0.20684)


# ── en un flowsheet ───────────────────────────────────────────────────
def _fs(load=1500.0, cap=2000.0, T=179.9, phase="vapor", P_set=9.0,
        P_in=10.0, bp=0.0, op=10.0):
    fs = Flowsheet()
    fs.blocks = {
        1: Block(id=1, name="PSV-1", eq_type="Valve — relief", S=1.0,
                 psv_set_pressure_bar=P_set, psv_capacity_kg_h=cap,
                 psv_relief_load_kg_h=load, psv_backpressure_bar=bp,
                 psv_overpressure_pct=op),
        2: Block(id=2, name="ATM", eq_type="Ambient", S=0.0),
    }
    kw = dict(composition={"water": 1.0}, main_component="water")
    fs.streams = {
        10: Stream(id=10, name="in", src=0, dst=1, mass_flow=4000 * KGH,
                   mass_flow_locked=True, temperature=T,
                   temperature_locked=True, pressure_bar=P_in,
                   pressure_locked=True, phase=phase, phase_locked=True,
                   composition_locked=True, dst_port="entrada", **kw),
        11: Stream(id=11, name="out", src=1, dst=0, src_port="salida",
                   **kw),
        12: Stream(id=12, name="vent", src=1, dst=2, src_port="venteo",
                   dst_port="entrada", **kw),
    }
    fsv.solve(fs)
    return fs


def test_sizing_vapor_saturado_elige_g():
    fs = _fs()
    d = sv.psv_sizing(fs.blocks[1], fs)
    # P1 = 9 + 0,1·(9 − 1,013) = 9,7987 bar a; A = 190,5·1500/(979,87·0,975)
    assert d["P1_bar"] == pytest.approx(9.7987)
    assert d["K_SH"] == 1.0 and d["K_N"] == 1.0
    assert d["area_mm2"] == pytest.approx(
        190.5 * 1500 / (979.87 * 0.975), rel=1e-9)
    assert d["orificio"] == "G"
    assert d["capacidad_orificio_kgh"] > 1500
    assert d["avisos"] == []


def test_sizing_capacidad_declarada_menor_advierte():
    fs = _fs(cap=1000.0)
    d = sv.psv_sizing(fs.blocks[1], fs)
    assert d["capacidad_insuficiente"]
    assert any("MENOR" in a for a in d["avisos"])
    # El inspector no repite el «EXCEDE» de psv_state con el «MENOR».
    m = ie.psv_metrics(fs.blocks[1], fs)
    assert sum("EXCEDE" in w or "MENOR" in w for w in m["warnings"]) == 1


def test_sizing_cerrada_tambien_advierte_capacidad():
    fs = _fs(cap=1000.0, P_in=8.0)
    m = ie.psv_metrics(fs.blocks[1], fs)
    assert any("MENOR" in w for w in m["warnings"])
    cap = next(x for x in m["metrics"] if x["key"] == "cap")
    assert cap["state"] == "danger"


def test_sizing_excede_orificio_t():
    fs = _fs(load=4000.0, cap=0.0, P_set=1.3, P_in=1.4)
    b = fs.blocks[1]
    b.psv_relief_load_kg_h = 200000.0
    d = sv.psv_sizing(b, fs)
    assert d["excede_T"] and d["orificio"] is None
    assert any("EXCEDE el orificio" in a for a in d["avisos"])
    m = ie.psv_metrics(b, fs)
    orif = next(x for x in m["metrics"] if x["key"] == "orif")
    assert orif["state"] == "danger" and orif["value"] == "> T"


def test_sizing_sobrecalentado_usa_k_sh():
    fs = _fs(T=300.0)
    d = sv.psv_sizing(fs.blocks[1], fs)
    assert d["sobrecalentado"] and d["K_SH"] < 1.0
    assert d["area_mm2"] > 190.5 * 1500 / (979.87 * 0.975)


def test_sizing_contrapresion_advierte():
    fs = _fs(bp=6.0)
    d = sv.psv_sizing(fs.blocks[1], fs)
    assert any("subcrítico" in a for a in d["avisos"])
    assert any("convencional" in a for a in d["avisos"])


def test_sizing_liquido_no_calcula():
    fs = _fs(phase="liquid", T=150.0)
    d = sv.psv_sizing(fs.blocks[1], fs)
    assert d["area_mm2"] is None
    assert any("no es vapor" in a for a in d["avisos"])


def test_sin_ajuste_no_dimensiona():
    fs = _fs(P_set=0.0)
    assert sv.psv_sizing(fs.blocks[1], fs) is None


def test_no_cambia_el_balance():
    """El dimensionamiento es solo evidencia: la descarga es la misma
    con o sin contrapresión/sobrepresión distintas."""
    a = _fs()
    b = _fs(bp=3.0, op=21.0)
    va = next(s for s in a.streams.values() if s.name == "vent").mass_flow
    vb = next(s for s in b.streams.values() if s.name == "vent").mass_flow
    assert va == vb == pytest.approx(1500 * KGH)


def test_campos_nuevos_se_guardan():
    fs = _fs(bp=2.5, op=21.0)
    fs2 = Flowsheet.from_dict(fs.to_dict())
    assert fs2.blocks[1].psv_backpressure_bar == 2.5
    assert fs2.blocks[1].psv_overpressure_pct == 21.0


def test_inspector_muestra_area_y_orificio():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from block_inspector import BlockInspectorPanel
    fs = _fs()
    txt = ie.psv_text(fs.blocks[1], fs)
    assert "Orificio API 526: G" in txt and "Área requerida" in txt
    m = ie.psv_metrics(fs.blocks[1], fs)
    keys = [x["key"] for x in m["metrics"]]
    assert {"areq", "orif"} <= set(keys) and keys[-1] == "src"
    panel = BlockInspectorPanel()
    panel.load_block(fs.blocks[1], fs, lambda: None)
    panel._switch_section("especial")
    app.processEvents()
    assert {"psv_overpressure_pct", "psv_backpressure_bar"} <= set(
        panel._fields)
    panel.close()

"""A3.1 — trampa de vapor como equipo de proceso.

«Steam trap» (tag ST): puertos entrada / descarga / vapor, modelo en
steam_trap.py.  En operación normal descarga el condensado a la
contrapresión y retiene el vapor; fallada abierta pierde vapor vivo por
el orificio según Napier.  La descarga revaporiza con la MISMA función de
entalpía del solver, así que Σ(ṁ·h) cierra exacto.

Clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md):
  · Napier frente a la fórmula del DOE Steam Tip Sheet #1: identidad
    algebraica (24,24 = 51,45·π/4·0,60) → «límite analítico».
  · Título de la descarga frente a tablas IF97 puras (h_f, h_fg):
    «comparación ejecutada»; la diferencia es el error e del líquido del
    modelo (A2.3 pendiente, docs/A2_IF97_SOLVER.md).
  · El resto son casos de prueba con números elegidos, no publicados.
"""
import math
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import equipment_ports as ep
import flowsheet_solver as fsv
import inspector_evidence as ie
import steam_tables as stt
import steam_trap as tr
from flowsheet_model import Block, Flowsheet, Stream
from stream_enthalpy import if97_reference_kJ_kg, stream_enthalpy_kW

KGH = tr.KGH_TO_TMA


def _fs(P=10.0, T=None, phase="liquid", vf=0.0, m_kgh=1000.0, vapor=True,
        failed=False, d_mm=0.0, coef=0.60, p_back=1.013,
        trap_type="termodinamica", comp=None):
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="ST-101", eq_type="Steam trap", S=1.0,
                          trap_type=trap_type, trap_failed_open=failed,
                          trap_orifice_mm=d_mm, trap_discharge_coef=coef,
                          trap_back_pressure_bar=p_back)}
    T = tr.saturation_T_C(P) if T is None else T
    comp = comp or {"water": 1.0}
    kw = dict(composition=dict(comp), main_component=max(comp, key=comp.get))
    fs.streams = {
        10: Stream(id=10, name="in", src=0, dst=1, mass_flow=m_kgh * KGH,
                   mass_flow_locked=True, temperature=T,
                   temperature_locked=True, pressure_bar=P,
                   pressure_locked=True, phase=phase, phase_locked=True,
                   vapor_fraction=vf, composition_locked=True,
                   dst_port="entrada", **kw),
        11: Stream(id=11, name="desc", src=1, dst=0, src_port="descarga",
                   **kw),
    }
    if vapor:
        fs.streams[12] = Stream(id=12, name="vap", src=1, dst=0,
                                src_port="vapor", **kw)
    return fs


def _s(fs, name):
    return next(s for s in fs.streams.values() if s.name == name)


def _kgh(fs, name):
    return _s(fs, name).mass_flow / KGH


def _warn(res):
    return [w for w in res.energy_warnings if "Trampa" in w]


def _dH(fs):
    h_in = sum(stream_enthalpy_kW(s) for s in fs.streams.values()
               if s.dst == 1)
    h_out = sum(stream_enthalpy_kW(s) for s in fs.streams.values()
                if s.src == 1)
    return h_out - h_in, h_in


# ── puertos y registros ───────────────────────────────────────────────
def test_puertos_y_tag():
    ports = ep.get_ports("Steam trap")
    assert set(ports) == {"entrada", "descarga", "vapor"}
    assert ep.get_port_kind("Steam trap", "entrada") == "process_in"
    assert ep.get_port_kind("Steam trap", "descarga") == "process_out"
    assert ep.get_port_kind("Steam trap", "vapor") == "process_out"
    assert ep.get_isa_prefix("Steam trap") == "ST"


# ── operación normal ──────────────────────────────────────────────────
def test_condensado_saturado_descarga_y_revaporiza():
    fs = _fs()
    res = fsv.solve(fs)
    assert res.success, res.mass_balance_errors + res.energy_balance_errors
    assert not _warn(res)
    assert _kgh(fs, "desc") == pytest.approx(1000.0)
    assert _kgh(fs, "vap") == pytest.approx(0.0, abs=1e-12)
    d = _s(fs, "desc")
    assert d.phase == "two_phase"
    assert d.pressure_bar == pytest.approx(1.013)
    assert d.temperature == pytest.approx(tr.saturation_T_C(1.013), abs=1e-9)
    dH, h_in = _dH(fs)
    assert abs(dH) <= 1e-12 * abs(h_in) + 1e-9


def test_titulo_de_la_descarga_frente_a_if97_puro():
    """Comparación ejecutada: β del balance del solver frente a
    (h_f(P₁) − h_f(P₂)) / h_fg(P₂) de IF97.  La diferencia en entalpía
    (Δβ·h_fg) es la diferencia de los errores e del líquido del modelo a
    10 y 1,013 bar (1,96 y 0,50 kJ/kg, docs/A2_IF97_SOLVER.md)."""
    fs = _fs(P=10.0)
    fsv.solve(fs)
    beta = _s(fs, "desc").vapor_fraction
    s1 = stt.saturation_properties(p_MPa=1.0)
    s2 = stt.saturation_properties(p_MPa=0.1013)
    beta_if97 = (s1["hf_kJ_kg"] - s2["hf_kJ_kg"]) / s2["hfg_kJ_kg"]
    assert beta_if97 == pytest.approx(0.1523, abs=5e-4)
    assert abs(beta - beta_if97) * s2["hfg_kJ_kg"] <= 0.004 * s2["hfg_kJ_kg"]
    assert beta < beta_if97          # el modelo subestima h_f(10 bar) más


def test_vapor_que_llega_se_retiene_por_el_puerto_vapor():
    fs = _fs(phase="two_phase", vf=0.10)
    res = fsv.solve(fs)
    assert not _warn(res)
    assert _kgh(fs, "vap") == pytest.approx(100.0)
    assert _kgh(fs, "desc") == pytest.approx(900.0)
    v = _s(fs, "vap")
    assert v.phase == "vapor" and v.pressure_bar == pytest.approx(10.0)
    dH, h_in = _dH(fs)
    assert abs(dH) <= 1e-12 * abs(h_in) + 1e-9


def test_vapor_sin_salida_vapor_atraviesa_y_advierte():
    fs = _fs(phase="two_phase", vf=0.10, vapor=False)
    res = fsv.solve(fs)
    assert _kgh(fs, "desc") == pytest.approx(1000.0)
    w = _warn(res)
    assert len(w) == 1 and "debería retener" in w[0]
    dH, h_in = _dH(fs)
    assert abs(dH) <= 1e-12 * abs(h_in) + 1e-9


# ── fallada abierta (Napier) ──────────────────────────────────────────
def test_napier_es_la_formula_del_doe_con_c_060():
    """Límite analítico: DOE Tip Sheet #1, W = 24,24·Pa·D² [lb/h, psia,
    in].  Orificio 1/8 in a 150 psig (164,7 psia): 62,4 lb/h."""
    d_in = 0.125
    p_psia = 164.7
    w_doe_lb_h = 24.24 * p_psia * d_in ** 2
    w = tr.napier_loss_kg_h(p_psia / tr.BAR_TO_PSI, d_in * 25.4, 0.60)
    # 51,45·π/4·0,60 = 24,245: el DOE redondea a 24,24 (2e-4)
    assert w / tr.LB_TO_KG == pytest.approx(w_doe_lb_h, rel=3e-4)
    assert w_doe_lb_h == pytest.approx(62.4, abs=0.05)
    # proporcional a P₁ y a d²
    assert tr.napier_loss_kg_h(20, 6, 0.6) == pytest.approx(
        8 * tr.napier_loss_kg_h(10, 3, 0.6))


def test_fallada_abierta_pierde_napier_del_vapor_que_llega():
    fs = _fs(phase="two_phase", vf=0.10, failed=True, d_mm=3.0)
    res = fsv.solve(fs)
    w_n = tr.napier_loss_kg_h(10.0, 3.0, 0.60)
    assert w_n == pytest.approx(22.25, abs=0.01)
    assert _kgh(fs, "desc") == pytest.approx(900.0 + w_n)
    assert _kgh(fs, "vap") == pytest.approx(100.0 - w_n)
    w = _warn(res)
    assert any("FALLADA ABIERTA" in x for x in w)
    assert res.overall_status == "warning"
    dH, h_in = _dH(fs)
    assert abs(dH) <= 1e-12 * abs(h_in) + 1e-9
    # la descarga lleva más vapor que en operación normal
    fs0 = _fs(phase="two_phase", vf=0.10)
    fsv.solve(fs0)
    assert _s(fs, "desc").vapor_fraction > _s(fs0, "desc").vapor_fraction


def test_fallada_abierta_sin_vapor_que_llegue_advierte_la_fuga_potencial():
    fs = _fs(failed=True, d_mm=3.0)
    res = fsv.solve(fs)
    st = tr.trap_state(fs.blocks[1], fs)
    assert st["napier_kgh"] == pytest.approx(22.25, abs=0.01)
    assert st["perdida_kgh"] == pytest.approx(0.0, abs=1e-12)
    assert any("declarar aguas arriba" in x for x in _warn(res))


def test_fallada_abierta_sin_orificio_advierte():
    fs = _fs(phase="two_phase", vf=0.1, failed=True, d_mm=0.0)
    res = fsv.solve(fs)
    assert any("sin diámetro" in x for x in _warn(res))
    assert _kgh(fs, "vap") == pytest.approx(100.0)


def test_flujo_no_critico_advierte():
    fs = _fs(P=2.0, failed=True, d_mm=3.0, phase="two_phase", vf=0.1,
             p_back=1.5)
    res = fsv.solve(fs)
    assert tr.CRITICAL_RATIO == pytest.approx(0.577, abs=1e-3)
    assert any("no es crítico" in x for x in _warn(res))


# ── fuera de su función ───────────────────────────────────────────────
def test_vapor_sobrecalentado_advierte():
    fs = _fs(T=250.0, phase="vapor", vf=1.0)
    res = fsv.solve(fs)
    assert any("sobrecalentado" in x for x in _warn(res))
    assert _kgh(fs, "vap") == pytest.approx(1000.0)


@pytest.mark.parametrize("tipo,avisa", [("termodinamica", True),
                                        ("flotador", True),
                                        ("termostatica", False)])
def test_liquido_subenfriado(tipo, avisa):
    fs = _fs(T=150.0, trap_type=tipo)
    res = fsv.solve(fs)
    assert any("subenfriado" in x for x in _warn(res)) is avisa
    d = _s(fs, "desc")
    # 150 °C a 1,013 bar: igual revaporiza (h > h_l a 1 atm)
    assert d.phase == "two_phase"
    dH, h_in = _dH(fs)
    assert abs(dH) <= 1e-12 * abs(h_in) + 1e-9


def test_liquido_que_no_revaporiza_sale_liquido():
    fs = _fs(T=80.0, trap_type="termostatica")
    fsv.solve(fs)
    d = _s(fs, "desc")
    assert d.phase == "liquid"
    assert d.temperature == pytest.approx(80.0, abs=1e-6)


def test_sin_presion_diferencial_advierte():
    fs = _fs(P=1.013, p_back=2.0)
    res = fsv.solve(fs)
    assert any("sin presión diferencial" in x for x in _warn(res))


def test_mezcla_no_agua_pura_no_aplica_el_modelo():
    fs = _fs(comp={"water": 0.9, "ethanol": 0.1}, T=120.0)
    res = fsv.solve(fs)
    assert any("no es agua pura" in x for x in _warn(res))


# ── idempotencia e inspector ──────────────────────────────────────────
def test_dos_solves_iguales():
    fs = _fs(phase="two_phase", vf=0.1, failed=True, d_mm=4.0)
    fsv.solve(fs)
    a = {s.name: (s.mass_flow, s.temperature, s.vapor_fraction)
         for s in fs.streams.values()}
    fsv.solve(fs)
    b = {s.name: (s.mass_flow, s.temperature, s.vapor_fraction)
         for s in fs.streams.values()}
    for k in a:
        assert a[k] == pytest.approx(b[k])


def test_evidencia_en_el_inspector():
    fs = _fs(phase="two_phase", vf=0.1, failed=True, d_mm=3.0)
    fsv.solve(fs)
    txt = ie.steam_trap_text(fs.blocks[1], fs)
    assert "FALLADA ABIERTA" in txt and "Napier" in txt and "IF97" in txt
    m = ie.steam_trap_metrics(fs.blocks[1], fs)
    keys = {x["key"] for x in m["metrics"]}
    assert {"P", "desc", "ret", "loss", "napier", "src"} <= keys
    assert m["status"][0]["text"] == "Fallada abierta"
    assert m["warnings"]
    # otros bloques no se confunden con una trampa
    assert ie.steam_trap_text(Block(id=9, name="V", eq_type="Valve — relief", S=0.0),
                              fs) is None


def test_h_ref_coherente():
    """El cero IF97 del solver es el de A2 (104,838 kJ/kg)."""
    assert if97_reference_kJ_kg() == pytest.approx(104.838, abs=1e-3)
    assert math.isclose(tr.saturation_T_C(1.0), 99.6059, abs_tol=1e-3)

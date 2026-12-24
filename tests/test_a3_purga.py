"""A3.5 — purga continua de caldera y recuperación de su calor.

La recuperación se arma componiendo bloques existentes: caldera (con el
modelo nuevo de purga, boiler_blowdown.py) → tanque flash (A3.2) →
intercambiador de placas (`Heat exch. — flat plate`) que precalienta el
agua de reposición.

Clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md):
  · f = TDS_F/TDS_B y ṁ_purga = F·ṁ_vapor/(B − F): identidad del balance
    de sólidos, «límite analítico».
  · Fracción de flash de la purga frente a tablas IF97 puras: «límite
    analítico» (no se pudo consultar el ejemplo resuelto del DOE ni de
    Spirax Sarco: la red de la sesión no alcanza esos sitios).
  · Calor al agua de reposición frente a IF97 puro (h_f − h a 25 °C):
    «comparación ejecutada» (el líquido del solver va por Cp, A2.3).
  · Σṁ, Σ(ṁ·h) y E_purga = E_flash + Q + E_drenaje: conservación,
    «límite analítico».
  · El resto son casos de prueba con números elegidos.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import boiler_blowdown as bb
import flowsheet_solver as fsv
import inspector_evidence as ie
import steam_tables as stt
import steam_trap as tr
from flowsheet_model import Block, Flowsheet, Stream
from stream_enthalpy import (if97_reference_kJ_kg, specific_enthalpy_kJ_kg,
                             stream_enthalpy_kW)

KGH = bb.KGH_TO_TMA
W = {"water": 1.0}
P_DOMO = 11.013          # 10 bar g
P_FLASH = 1.213          # 0,2 bar g (desaireador)


def _s(sid, name, src, dst, **kw):
    d = dict(id=sid, name=name, src=src, dst=dst, composition=dict(W),
             main_component="water")
    d.update(kw)
    return Stream(**d)


def _feed(sid, name, dst, port, m_kgh, T, P):
    return _s(sid, name, 0, dst, dst_port=port, mass_flow=m_kgh * KGH,
              mass_flow_locked=True, temperature=T, temperature_locked=True,
              pressure_bar=P, pressure_locked=True, phase="liquid",
              phase_locked=True, composition_locked=True)


def _fs(f=0.05, tds=None, recuperar=True, purga=True, vapor_fijo=False,
        m_bfw=10000.0, makeup=2000.0):
    fs = Flowsheet()
    b = Block(id=1, name="B-101", eq_type="Boiler — fire tube", S=1.0,
              boiler_blowdown_fraction=f)
    if tds:
        b.boiler_tds_feed_ppm, b.boiler_tds_max_ppm = tds
    fs.blocks = {1: b}
    T_sat = tr.saturation_T_C(P_DOMO)
    if vapor_fijo:
        bfw = _s(10, "bfw", 0, 1, dst_port="agua_in", temperature=105.0,
                 temperature_locked=True, pressure_bar=P_DOMO,
                 pressure_locked=True, phase="liquid", phase_locked=True,
                 composition_locked=True)
    else:
        bfw = _feed(10, "bfw", 1, "agua_in", m_bfw, 105.0, P_DOMO)
    vap = _s(11, "vapor", 1, 0, src_port="vapor_out", temperature=T_sat,
             temperature_locked=True, phase="vapor", phase_locked=True)
    if vapor_fijo:
        vap.mass_flow, vap.mass_flow_locked = 9500.0 * KGH, True
    fs.streams = {10: bfw, 11: vap}
    if not purga:
        return fs
    dst = 2 if recuperar else 0
    fs.streams[12] = _s(12, "purga", 1, dst, src_port="blowdown",
                        dst_port="entrada" if recuperar else "")
    if recuperar:
        fs.blocks[2] = Block(id=2, name="V-201",
                             eq_type="Flash tank — condensate", S=1.0,
                             flash_tank_pressure_bar=P_FLASH)
        fs.blocks[3] = Block(id=3, name="E-201",
                             eq_type="Heat exch. — flat plate", S=1.0)
        fs.streams[13] = _s(13, "flash", 2, 0, src_port="vapor")
        fs.streams[14] = _s(14, "cond", 2, 3, src_port="liquido",
                            dst_port="tube_in")
        fs.streams[15] = _s(15, "drenaje", 3, 0, src_port="tube_out",
                            temperature=25.0, temperature_locked=True)
        fs.streams[16] = _feed(16, "reposicion", 3, "shell_in", makeup,
                               15.0, 3.0)
        fs.streams[17] = _s(17, "reposicion_cal", 3, 0,
                            src_port="shell_out")
    return fs


def _st(fs, name):
    return next(s for s in fs.streams.values() if s.name == name)


def _kgh(fs, name):
    return _st(fs, name).mass_flow / KGH


def _warn(res):
    return [w for w in res.energy_warnings if "Purga de caldera" in w]


def _h_sum(fs, bid, out):
    key = "src" if out else "dst"
    return sum(stream_enthalpy_kW(s) for s in fs.streams.values()
               if getattr(s, key) == bid)


def test_fraccion_declarada_reparte_y_cierra():
    fs = _fs(f=0.05, recuperar=False)
    res = fsv.solve(fs)
    assert res.success, res.mass_balance_errors + res.energy_balance_errors
    assert not _warn(res)
    assert _kgh(fs, "purga") == pytest.approx(500.0)
    assert _kgh(fs, "vapor") == pytest.approx(9500.0)
    p = _st(fs, "purga")
    assert p.phase == "liquid"
    assert p.pressure_bar == pytest.approx(P_DOMO)
    assert p.temperature == pytest.approx(tr.saturation_T_C(P_DOMO),
                                          abs=1e-9)
    # el duty de la caldera es el balance Σ(ṁ·h) con la purga incluida
    b = fs.blocks[1]
    assert b.duty == pytest.approx(_h_sum(fs, 1, True) - _h_sum(fs, 1, False),
                                   rel=1e-12)


def test_fraccion_desde_tds_es_el_balance_de_solidos():
    """Límite analítico: F·ṁ_F = B·ṁ_purga (el vapor no lleva sólidos)
    ⇒ f = F/B y ṁ_purga = F·ṁ_vapor/(B − F) (forma de Spirax Sarco)."""
    F, B = 250.0, 3500.0
    fs = _fs(f=0.20, tds=(F, B), recuperar=False)   # el TDS manda
    fsv.solve(fs)
    m_F, m_bd, m_S = 10000.0, _kgh(fs, "purga"), _kgh(fs, "vapor")
    assert m_bd / m_F == pytest.approx(F / B, rel=1e-12)
    assert F * m_F == pytest.approx(B * m_bd, rel=1e-12)
    assert m_bd == pytest.approx(F * m_S / (B - F), rel=1e-12)
    st = bb.blowdown_state(fs.blocks[1], fs)
    assert st["origen"] == "tds"


def test_vapor_fijado_deduce_la_alimentacion():
    fs = _fs(f=0.05, recuperar=False, vapor_fijo=True)
    res = fsv.solve(fs)
    assert res.success, res.mass_balance_errors
    assert _kgh(fs, "vapor") == pytest.approx(9500.0)
    assert _kgh(fs, "bfw") == pytest.approx(9500.0 / 0.95)
    assert _kgh(fs, "purga") == pytest.approx(9500.0 * 0.05 / 0.95)


def test_recuperacion_flash_mas_placas_cierra():
    fs = _fs(f=0.05)
    res = fsv.solve(fs)
    assert res.success, res.mass_balance_errors + res.energy_balance_errors
    assert not _warn(res)
    # cada bloque conserva masa y Σ(ṁ·h) (el flash adiabático, las placas
    # sin duty externo)
    for bid in (2, 3):
        h_in, h_out = _h_sum(fs, bid, False), _h_sum(fs, bid, True)
        assert abs(h_out - h_in) <= 1e-9 * abs(h_in)
    assert _kgh(fs, "flash") + _kgh(fs, "cond") == pytest.approx(500.0)
    rc = bb.recovery_chain(fs.blocks[1], fs)
    assert [p["tipo"] for p in rc["pasos"]] == ["flash", "hx"]
    assert rc["T_ref"] == pytest.approx(15.0)
    assert rc["cierre"] <= 1e-12
    # el intercambiador le da al agua de reposición lo que pierde la purga
    q_frio = (stream_enthalpy_kW(_st(fs, "reposicion_cal"))
              - stream_enthalpy_kW(_st(fs, "reposicion")))
    assert rc["Q_hx"] == pytest.approx(q_frio, rel=1e-9)
    # drenaje a 25 °C con reposición a 15 °C: queda ṁ·Δh(15→25)
    assert 0.9 < rc["recuperado"] < 1.0


def test_flash_de_la_purga_frente_a_if97_puro():
    """Límite analítico: purga saturada a 10 bar g que revaporiza a
    0,2 bar g; IF97 puro: x = (h_f1 − h_f2)/h_fg2."""
    fs = _fs(f=0.05)
    fsv.solve(fs)
    x = _kgh(fs, "flash") / _kgh(fs, "purga")
    s1 = stt.saturation_properties(p_MPa=P_DOMO / 10)
    s2 = stt.saturation_properties(p_MPa=P_FLASH / 10)
    x_if97 = (s1["hf_kJ_kg"] - s2["hf_kJ_kg"]) / s2["hfg_kJ_kg"]
    assert x_if97 == pytest.approx(0.1520, abs=5e-4)
    # el error e del líquido (A2.3) queda bajo 0,4 % de h_fg
    assert abs(x - x_if97) * s2["hfg_kJ_kg"] <= 0.004 * s2["hfg_kJ_kg"]


def test_calor_al_agua_de_reposicion_frente_a_if97():
    """Comparación ejecutada: Q de las placas con IF97 puro del lado
    caliente (líquido saturado a 0,2 bar g → 25 °C)."""
    fs = _fs(f=0.05)
    fsv.solve(fs)
    rc = bb.recovery_chain(fs.blocks[1], fs)
    m = _st(fs, "cond").mass_flow * 1000.0 / (8760.0 * 3600.0)   # kg/s
    h1 = stt.saturation_properties(p_MPa=P_FLASH / 10)["hf_kJ_kg"]
    h2 = stt.properties_pT(P_FLASH / 10, 298.15)["h_kJ_kg"]
    q_if97 = m * (h1 - h2)
    assert rc["Q_hx"] == pytest.approx(q_if97, rel=0.01)


def test_energia_especifica_de_la_purga_frente_a_if97():
    fs = _fs(f=0.05, recuperar=False)
    fsv.solve(fs)
    st = bb.blowdown_state(fs.blocks[1], fs)
    h_if97 = (stt.saturation_properties(p_MPa=P_DOMO / 10)["hf_kJ_kg"]
              - if97_reference_kJ_kg())
    assert st["h_purga_if97"] == pytest.approx(h_if97)
    # A2.3: el líquido por Cp subestima ≤ 0,4 % de h_fg a 11 bar
    hfg = stt.saturation_properties(p_MPa=P_DOMO / 10)["hfg_kJ_kg"]
    assert abs(st["h_purga"] - h_if97) <= 0.004 * hfg


def test_sin_fraccion_la_caldera_es_la_de_siempre():
    fs = _fs(f=0.0, purga=False)
    fsv.solve(fs)
    assert bb.blowdown_state(fs.blocks[1], fs) is None
    assert _kgh(fs, "vapor") == pytest.approx(10000.0)


def test_purga_conectada_sin_fraccion_advierte():
    fs = _fs(f=0.0, recuperar=False)
    res = fsv.solve(fs)
    assert any("sin fracción" in w for w in _warn(res))
    assert not bb.is_active(fs.blocks[1], fs)


def test_tds_incoherente_advierte():
    fs = _fs(f=0.0, tds=(3000.0, 2500.0), recuperar=False)
    res = fsv.solve(fs)
    assert any("no supera" in w for w in _warn(res))


def test_fraccion_sin_corriente_de_purga_advierte():
    fs = _fs(f=0.05, purga=False)
    fsv.solve(fs)
    st = bb.blowdown_state(fs.blocks[1], fs)
    assert not st["modelo"]
    assert any("blowdown" in a for a in st["avisos"])


def test_dos_solves_iguales():
    fs = _fs(f=0.05)
    fsv.solve(fs)
    a = {s.name: (s.mass_flow, s.temperature) for s in fs.streams.values()}
    fsv.solve(fs)
    b = {s.name: (s.mass_flow, s.temperature) for s in fs.streams.values()}
    for k in a:
        assert a[k] == pytest.approx(b[k])


def test_evidencia_en_el_inspector():
    fs = _fs(f=0.0, tds=(250.0, 3500.0))
    fsv.solve(fs)
    txt = ie.boiler_blowdown_text(fs.blocks[1], fs)
    assert "TDS_F/TDS_B" in txt and "Recuperado" in txt and "Spirax" in txt
    m = ie.boiler_blowdown_metrics(fs.blocks[1], fs)
    assert {"f", "bd", "vap", "E", "fl", "hx", "rec", "src"} <= {
        x["key"] for x in m["metrics"]}
    assert m["status"][0]["text"] == "Recupera"
    # la tarjeta de la caldera sigue mostrando el vapor, no la purga
    assert "9,286" in ie.boiler_text(fs.blocks[1], fs).replace(" ", "") \
        or "9.3 t/h" in ie.boiler_text(fs.blocks[1], fs)
    assert ie.boiler_blowdown_text(fs.blocks[2], fs) is None


def test_inspector_ofrece_modo_especial_de_caldera():
    import block_inspector as bi
    assert bi._is_boiler("Boiler — water tube")
    assert "especial" in bi._sections_for("Boiler — fire tube")


def test_cruce_de_temperaturas_en_las_placas_advierte():
    fs = _fs(f=0.05)
    _st(fs, "drenaje").temperature = 10.0      # bajo la reposición (15 °C)
    fsv.solve(fs)
    rc = bb.recovery_chain(fs.blocks[1], fs)
    assert any("cruce de temperaturas" in a for a in rc["avisos"])
    assert "cruce" in ie.boiler_blowdown_text(fs.blocks[1], fs)
    fs = _fs(f=0.05)
    fsv.solve(fs)
    assert not bb.recovery_chain(fs.blocks[1], fs)["avisos"]

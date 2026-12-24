"""A3.2 — tanque flash de revaporizado.

«Flash tank — condensate» (tag V): condensado a alta presión → vapor
flash + condensado, los dos saturados a la presión del tanque.  Fracción
de flash x = (h_m − h_l)/(h_g − h_l) con la MISMA función de entalpía del
solver (flash_tank.py), así que Σ(ṁ·h) cierra exacto.

Clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md):
  · Fracción de flash frente a tablas IF97 puras (h_f, h_fg): «límite
    analítico» (no se pudo consultar un ejemplo resuelto publicado en la
    sesión que escribió esto; ver docs/A3_TRAMPA_FLASH.md).  La diferencia
    es el error e del líquido del modelo (A2.3 pendiente).
  · Trampa + tanque frente a un solo flash: identidad de dos expansiones
    isoentálpicas, «límite analítico».
  · El resto son casos de prueba con números elegidos.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import equipment_ports as ep
import flash_tank as ft
import flowsheet_solver as fsv
import inspector_evidence as ie
import steam_tables as stt
import steam_trap as tr
from flowsheet_model import Block, Flowsheet, Stream
from stream_enthalpy import stream_enthalpy_kW

KGH = ft.KGH_TO_TMA
EQ = "Flash tank — condensate"
W = {"water": 1.0}


def _in(sid, name, dst, P, T=None, phase="liquid", vf=0.0, m_kgh=1000.0,
        comp=None, port="entrada"):
    comp = comp or W
    return Stream(id=sid, name=name, src=0, dst=dst, mass_flow=m_kgh * KGH,
                  mass_flow_locked=True,
                  temperature=tr.saturation_T_C(P) if T is None else T,
                  temperature_locked=True, pressure_bar=P,
                  pressure_locked=True, phase=phase, phase_locked=True,
                  vapor_fraction=vf, composition=dict(comp),
                  composition_locked=True,
                  main_component=max(comp, key=comp.get), dst_port=port)


def _fs(P=8.013, Pt=1.013, vapor=True, liquido=True, **kw):
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="V-102", eq_type=EQ, S=1.0,
                          flash_tank_pressure_bar=Pt)}
    fs.streams = {10: _in(10, "in", 1, P, **kw)}
    if vapor:
        fs.streams[11] = Stream(id=11, name="vap", src=1, dst=0,
                                src_port="vapor", composition=dict(W),
                                main_component="water")
    if liquido:
        fs.streams[12] = Stream(id=12, name="liq", src=1, dst=0,
                                src_port="liquido", composition=dict(W),
                                main_component="water")
    return fs


def _s(fs, name):
    return next(s for s in fs.streams.values() if s.name == name)


def _kgh(fs, name):
    return _s(fs, name).mass_flow / KGH


def _warn(res):
    return [w for w in res.energy_warnings if "Tanque flash" in w]


def _closure(fs, bid=1):
    h_in = sum(stream_enthalpy_kW(s) for s in fs.streams.values()
               if s.dst == bid)
    h_out = sum(stream_enthalpy_kW(s) for s in fs.streams.values()
                if s.src == bid)
    return abs(h_out - h_in) / abs(h_in)


def test_puertos_y_tag():
    ports = ep.get_ports(EQ)
    assert {"entrada", "vapor", "liquido"} <= set(ports)
    assert ep.get_port_kind(EQ, "vapor") == "process_out"
    assert ep.get_port_kind(EQ, "liquido") == "process_out"
    assert ep.get_isa_prefix(EQ) == "V"


def test_condensado_saturado_revaporiza_y_cierra():
    fs = _fs()
    res = fsv.solve(fs)
    assert res.success, res.mass_balance_errors + res.energy_balance_errors
    assert not _warn(res)
    v, l = _s(fs, "vap"), _s(fs, "liq")
    assert v.phase == "vapor" and l.phase == "liquid"
    T_sat = tr.saturation_T_C(1.013)
    assert v.temperature == pytest.approx(T_sat, abs=1e-9)
    assert l.temperature == pytest.approx(T_sat, abs=1e-9)
    assert v.pressure_bar == l.pressure_bar == pytest.approx(1.013)
    assert _kgh(fs, "vap") + _kgh(fs, "liq") == pytest.approx(1000.0)
    assert _closure(fs) <= 1e-12


def test_fraccion_de_flash_frente_a_if97_puro():
    """Límite analítico: condensado saturado a 8,013 bar a (7 bar g) que
    revaporiza a 1,013 bar a.  IF97 puro: x = (h_f1 − h_f2)/h_fg2."""
    fs = _fs(P=8.013, Pt=1.013)
    fsv.solve(fs)
    x = _kgh(fs, "vap") / 1000.0
    s1 = stt.saturation_properties(p_MPa=0.8013)
    s2 = stt.saturation_properties(p_MPa=0.1013)
    x_if97 = (s1["hf_kJ_kg"] - s2["hf_kJ_kg"]) / s2["hfg_kJ_kg"]
    assert x_if97 == pytest.approx(0.1340, abs=5e-4)
    assert ft.if97_flash_fraction(8.013, 1.013) == pytest.approx(x_if97)
    # diferencia en entalpía ≤ 0,4 % de h_fg (error e del líquido, A2)
    assert abs(x - x_if97) <= 0.004
    assert abs(x - x_if97) * s2["hfg_kJ_kg"] == pytest.approx(1.2, abs=0.2)
    st = ft.flash_state(fs.blocks[1], fs)
    assert st["x_if97"] == pytest.approx(x_if97)


@pytest.mark.parametrize("P,Pt", [(10.0, 1.013), (20.0, 3.0), (40.0, 10.0)])
def test_fraccion_frente_a_if97_varias_presiones(P, Pt):
    fs = _fs(P=P, Pt=Pt)
    fsv.solve(fs)
    x = _kgh(fs, "vap") / 1000.0
    x_if97 = ft.if97_flash_fraction(P, Pt)
    assert abs(x - x_if97) <= 0.004
    assert _closure(fs) <= 1e-12


def test_entrada_bajo_saturacion_no_flashea_y_advierte():
    fs = _fs(T=90.0)
    res = fsv.solve(fs)
    assert any("no está por encima de la saturación" in w
               for w in _warn(res))
    assert _kgh(fs, "vap") == pytest.approx(0.0, abs=1e-12)
    assert _kgh(fs, "liq") == pytest.approx(1000.0)
    assert _s(fs, "liq").temperature == pytest.approx(90.0, abs=1e-6)
    assert _closure(fs) <= 1e-12


def test_entrada_vapor_sobrecalentado_advierte():
    fs = _fs(T=250.0, phase="vapor")
    res = fsv.solve(fs)
    assert any("no hay condensado" in w for w in _warn(res))
    assert _kgh(fs, "vap") == pytest.approx(1000.0)


def test_entrada_bifasica_de_una_trampa():
    fs = _fs(P=1.013, Pt=1.013, phase="two_phase", vf=0.15)
    res = fsv.solve(fs)
    assert not _warn(res)
    assert _kgh(fs, "vap") == pytest.approx(150.0, rel=1e-9)


def test_dos_entradas_se_mezclan():
    fs = _fs(P=10.0, Pt=1.013)
    fs.streams[13] = _in(13, "in2", 1, 4.0, m_kgh=500.0, port="entrada_2")
    res = fsv.solve(fs)
    assert not _warn(res)
    assert _kgh(fs, "vap") + _kgh(fs, "liq") == pytest.approx(1500.0)
    assert _closure(fs) <= 1e-12


def test_entrada_a_menor_presion_que_el_tanque_advierte():
    fs = _fs(P=2.0, Pt=3.0, T=150.0)
    res = fsv.solve(fs)
    assert any("por debajo del tanque" in w for w in _warn(res))


def test_sin_salida_de_vapor_advierte_y_conserva_masa():
    fs = _fs(vapor=False)
    res = fsv.solve(fs)
    assert any("sin salida «vapor»" in w for w in _warn(res))
    assert _kgh(fs, "liq") == pytest.approx(1000.0)
    assert _s(fs, "liq").phase == "two_phase"
    assert _closure(fs) <= 1e-12


def test_mezcla_no_agua_pura_no_aplica_el_modelo():
    fs = _fs(T=120.0, comp={"water": 0.9, "ethanol": 0.1})
    res = fsv.solve(fs)
    assert any("no es agua pura" in w for w in _warn(res))


def test_trampa_mas_tanque_igual_a_un_solo_flash():
    """Límite analítico: dos expansiones isoentálpicas (trampa 10 → 6 bar
    a, tanque 6 → 3 bar a) dejan el mismo vapor que una sola 10 → 3."""
    fs = Flowsheet()
    fs.blocks = {
        1: Block(id=1, name="ST-101", eq_type="Steam trap", S=1.0,
                 trap_back_pressure_bar=6.0),
        2: Block(id=2, name="V-102", eq_type=EQ, S=1.0,
                 flash_tank_pressure_bar=3.0),
    }
    kw = dict(composition=dict(W), main_component="water")
    fs.streams = {
        10: _in(10, "cond", 1, 10.0),
        11: Stream(id=11, name="desc", src=1, dst=2, src_port="descarga",
                   dst_port="entrada", **kw),
        12: Stream(id=12, name="vap", src=2, dst=0, src_port="vapor", **kw),
        13: Stream(id=13, name="liq", src=2, dst=0, src_port="liquido",
                   **kw),
    }
    res = fsv.solve(fs)
    assert res.success, res.mass_balance_errors + res.energy_balance_errors
    directo = _fs(P=10.0, Pt=3.0)
    fsv.solve(directo)
    assert _kgh(fs, "vap") == pytest.approx(_kgh(directo, "vap"), rel=1e-9)
    assert _s(fs, "desc").phase == "two_phase"


def test_dos_solves_iguales():
    fs = _fs(P=10.0, Pt=2.0)
    fsv.solve(fs)
    a = {s.name: (s.mass_flow, s.temperature) for s in fs.streams.values()}
    fsv.solve(fs)
    b = {s.name: (s.mass_flow, s.temperature) for s in fs.streams.values()}
    for k in a:
        assert a[k] == pytest.approx(b[k])


def test_evidencia_en_el_inspector():
    fs = _fs()
    fsv.solve(fs)
    txt = ie.flash_tank_text(fs.blocks[1], fs)
    assert "Fracción de flash" in txt and "IF97 puro" in txt
    m = ie.flash_tank_metrics(fs.blocks[1], fs)
    assert {"P", "x", "if97", "vap", "liq", "src"} <= {x["key"]
                                                      for x in m["metrics"]}
    assert m["status"][0]["text"] == "Revaporiza"
    assert ie.flash_tank_text(Block(id=9, name="V", eq_type="Vessel — vertical",
                                    S=1.0), fs) is None


def test_el_inspector_no_ofrece_flash_nrtl():
    import block_inspector as bi
    assert not bi._is_flash_vessel(EQ)
    assert "especial" in bi._sections_for(EQ)

"""Propuesta (pendiente de Karma): trampa fallada abierta que saca vapor
del cabezal.

Con la trampa fallada abierta, orificio declarado y una entrada de vapor
cuyo caudal no fijó el usuario, la pérdida de Napier es una DEMANDA: el
caudal de la entrada es W y se lleva aguas arriba (pasos 1-1 y cabezal),
como el desaireador con su vapor de calentamiento.

Clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md): conservación de
masa y energía, «límite analítico»; W de Napier con C = 0,60 (supuesto, el
implícito en el DOE Steam Tip Sheet #1).  Caudales y presiones: números
elegidos, no de un caso publicado.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import flowsheet_solver as fsv
import steam_trap as tr
from flowsheet_model import Block, Flowsheet, Stream
from stream_enthalpy import stream_enthalpy_kW

KGH = tr.KGH_TO_TMA
P = 10.0
D_MM = 6.0
W = {"water": 1.0}


def _fs(lock_vapor=False, mirilla=False, failed=True, lock_trap_in=False,
        d_mm=D_MM):
    """S-vapor → HDR (cabezal) → S-usuario 4 t/h y S-a-trampa → [FG] →
    ST-1 fallada → S-desc al retorno.  Con lock_vapor el cabezal recibe
    5 t/h fijas y el usuario queda libre."""
    T = tr.saturation_T_C(P)
    fs = Flowsheet()
    fs.blocks = {
        1: Block(id=1, name="HDR", eq_type="Splitter — flow divider", S=1.0),
        2: Block(id=2, name="ST-1", eq_type="Steam trap", S=1.0,
                 trap_failed_open=failed, trap_orifice_mm=d_mm),
    }
    if mirilla:
        fs.blocks[3] = Block(id=3, name="FG-1", eq_type="Sight glass — flow",
                             S=1.0)
    vap = dict(composition=dict(W), main_component="water",
               composition_locked=True, temperature=T,
               temperature_locked=True, pressure_bar=P, pressure_locked=True,
               phase="vapor", phase_locked=True)
    fs.streams = {
        10: Stream(id=10, name="S-vapor", src=0, dst=1,
                   dst_port="alimentacion", mass_flow=5000 * KGH,
                   mass_flow_locked=lock_vapor, **vap),
        11: Stream(id=11, name="S-usuario", src=1, dst=0,
                   src_port="producto_1", mass_flow=4000 * KGH,
                   mass_flow_locked=not lock_vapor, **vap),
        12: Stream(id=12, name="S-a-trampa", src=1, dst=3 if mirilla else 2,
                   src_port="producto_2",
                   dst_port="entrada", mass_flow=50 * KGH,
                   mass_flow_locked=lock_trap_in, **vap),
        13: Stream(id=13, name="S-desc", src=2, dst=0, src_port="descarga",
                   composition=dict(W), main_component="water"),
    }
    if mirilla:
        fs.streams[14] = Stream(id=14, name="S-mirilla", src=3, dst=2,
                                src_port="salida", dst_port="entrada", **vap)
    return fs


def _kgh(fs, name):
    return next(s for s in fs.streams.values()
                if s.name == name).mass_flow / KGH


def _w_napier():
    return tr.napier_loss_kg_h(P, D_MM, tr.DOE_DISCHARGE_COEF)


def _closure(fs, bid):
    ins = [s for s in fs.streams.values() if s.dst == bid]
    outs = [s for s in fs.streams.values() if s.src == bid]
    dm = sum(s.mass_flow for s in ins) - sum(s.mass_flow for s in outs)
    h_in = sum(stream_enthalpy_kW(s) for s in ins)
    dh = h_in - sum(stream_enthalpy_kW(s) for s in outs)
    return dm, dh, h_in


def test_la_fuga_sale_del_cabezal_como_demanda():
    fs = _fs()
    res = fsv.solve(fs)
    w = _w_napier()                                    # 89,0 kg/h
    assert w == pytest.approx(89.0, abs=0.05)
    assert _kgh(fs, "S-a-trampa") == pytest.approx(w, rel=1e-9)
    assert _kgh(fs, "S-vapor") == pytest.approx(4000.0 + w, rel=1e-9)
    assert _kgh(fs, "S-desc") == pytest.approx(w, rel=1e-9)
    assert not res.mass_balance_errors and not res.energy_balance_errors
    st = tr.trap_state(fs.blocks[2], fs)
    assert st["demanda"] and st["perdida_kgh"] == pytest.approx(w)
    msgs = [m for m in res.energy_warnings if "Trampa" in m]
    assert not any("declarar aguas arriba" in m for m in msgs)
    for bid in (1, 2):
        dm, dh, h_in = _closure(fs, bid)
        assert abs(dm) <= 1e-9 * 5000 * KGH
        assert abs(dh) <= 1e-12 * abs(h_in) + 1e-9


def test_cabezal_con_vapor_fijado_el_usuario_recibe_menos():
    fs = _fs(lock_vapor=True)
    res = fsv.solve(fs)
    w = _w_napier()
    assert _kgh(fs, "S-vapor") == pytest.approx(5000.0)
    assert _kgh(fs, "S-usuario") == pytest.approx(5000.0 - w, rel=1e-9)
    assert not res.mass_balance_errors
    dm, _, _ = _closure(fs, 1)
    assert abs(dm) <= 1e-9 * 5000 * KGH


def test_cruza_un_paso_1_1_hasta_el_cabezal():
    fs = _fs(mirilla=True)
    res = fsv.solve(fs)
    w = _w_napier()
    assert _kgh(fs, "S-a-trampa") == pytest.approx(w, rel=1e-9)
    assert _kgh(fs, "S-mirilla") == pytest.approx(w, rel=1e-9)
    assert _kgh(fs, "S-vapor") == pytest.approx(4000.0 + w, rel=1e-9)
    assert not res.mass_balance_errors


def test_entrada_fijada_por_el_usuario_sigue_como_antes():
    fs = _fs(lock_trap_in=True)
    res = fsv.solve(fs)
    assert _kgh(fs, "S-a-trampa") == pytest.approx(50.0)
    st = tr.trap_state(fs.blocks[2], fs)
    assert not st["demanda"]
    assert st["perdida_kgh"] == pytest.approx(50.0)
    assert any("declarar aguas arriba" in m for m in res.energy_warnings)


def test_trampa_sana_o_sin_orificio_no_demanda():
    for kw in (dict(failed=False), dict(d_mm=0.0)):
        fs = _fs(**kw)
        fsv.solve(fs)
        assert tr.leak_demand(fs.blocks[2], fs) is None


def test_dos_solves_iguales():
    fs = _fs()
    fsv.solve(fs)
    a = {s.name: s.mass_flow for s in fs.streams.values()}
    fsv.solve(fs)
    b = {s.name: s.mass_flow for s in fs.streams.values()}
    assert a == pytest.approx(b, rel=1e-12)

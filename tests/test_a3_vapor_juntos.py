"""A3.4 + A3.1 + A3.2 en un mismo flowsheet.

Las ramas de la estación reductora (PRV, A3.4) y de la trampa (A3.1) se
escribieron por separado y chocaban en las mismas líneas del solver
(propagación, lazo térmico y mensajes finales).  Esta prueba resuelve los
dos casos de referencia de cada una en UN solo flowsheet y exige los mismos
números que dan solos: ningún bloque pisa al otro.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(_TESTS.parent))
sys.path.insert(0, str(_TESTS))

import pytest

import flowsheet_solver as fsv
import test_a3_estacion_reductora as R
import test_a3_flash as F
import test_a3_trampa as T


def _sumar(fs, otro, k):
    for b in otro.blocks.values():
        b.id += k
        fs.blocks[b.id] = b
    for s in otro.streams.values():
        s.id += k
        s.src = s.src + k if s.src else 0
        s.dst = s.dst + k if s.dst else 0
        fs.streams[s.id] = s


def _juntos():
    fs = R._prv_fs(P_in=10.0, P_set=4.0)
    _sumar(fs, T._fs(P=10.0), 100)
    _sumar(fs, F._fs(), 200)
    return fs


def _solo(fs, name):
    fsv.solve(fs)
    return next(s for s in fs.streams.values() if s.name == name)


def test_prv_trampa_y_flash_juntos_dan_lo_mismo_que_solos():
    t_prv_sola = _solo(R._prv_fs(P_in=10.0, P_set=4.0), "out").temperature
    sola = _solo(T._fs(P=10.0), "desc")
    x_sola, m_sola = sola.vapor_fraction, sola.mass_flow
    vap_solo = _solo(F._fs(), "vap").mass_flow

    fs = _juntos()
    res = fsv.solve(fs)
    out = next(s for s in fs.streams.values() if s.name == "out")
    desc = next(s for s in fs.streams.values() if s.name == "desc")

    assert out.temperature == pytest.approx(t_prv_sola, abs=1e-6)
    assert out.temperature == pytest.approx(160.874, abs=1e-2)
    assert out.pressure_bar == pytest.approx(4.0)
    assert desc.vapor_fraction == pytest.approx(x_sola, abs=1e-9)
    assert desc.mass_flow == pytest.approx(m_sola, rel=1e-9)
    vap = fs.streams[211]   # «vap» del tanque (la trampa tiene otra «vap»)
    assert vap.mass_flow == pytest.approx(vap_solo, rel=1e-9)
    assert vap_solo > 0
    assert not res.energy_balance_errors

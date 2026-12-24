"""A3.6 — economizador de gases de chimenea.

«Heat exch. — economizer» (tag E): gas de combustión por fuera de los
tubos, agua de alimentación por dentro.  Con la T de salida del gas como
dato, la del agua sale del balance de entalpía con la MISMA función del
solver (economizer.py); avisa del rocío ácido y de la ebullición.

Clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md):
  · Σ(ṁ·h) entra = sale y Q del gas = Q del agua: conservación, «límite
    analítico».
  · Subida de T del agua frente a IF97 región 1 con el mismo Q:
    «comparación ejecutada» (el líquido del solver va por Cp, A2.3).
  · Umbral de ebullición: el agua sale saturada exactamente cuando
    h_out = h_l(P), «límite analítico».
  · No se pudo consultar el ejemplo resuelto del DOE (Steam Tip Sheet #3):
    la red de la sesión no alcanza energy.gov ni nrel.gov.
  · Gas, caudales y temperaturas: números elegidos, no de un caso
    publicado.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import economizer as eco
import equipment_ports as ep
import flowsheet_solver as fsv
import inspector_evidence as ie
import steam_tables as stt
import steam_trap as tr
from flowsheet_model import Block, Flowsheet, Stream
from stream_enthalpy import stream_enthalpy_kW

KGH = eco.KGH_TO_TMA
EQ = "Heat exch. — economizer"
GAS = {"nitrogen": 0.72, "carbon dioxide": 0.15, "water": 0.11,
       "oxygen": 0.02}
W = {"water": 1.0}
P_W = 11.5


def _fs(T_go=150.0, m_w=10000.0, T_wi=105.0, T_gi=250.0, dew=120.0,
        lock_out=False):
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="E-301", eq_type=EQ, S=50.0,
                          econ_gas_out_C=0.0 if lock_out else T_go,
                          econ_acid_dew_C=dew)}
    fs.streams = {
        1: Stream(id=1, name="gas", src=0, dst=1, dst_port="shell_in",
                  mass_flow=11000 * KGH, mass_flow_locked=True,
                  temperature=T_gi, temperature_locked=True,
                  pressure_bar=1.05, pressure_locked=True, phase="vapor",
                  phase_locked=True, composition=dict(GAS),
                  composition_locked=True, main_component="nitrogen"),
        2: Stream(id=2, name="gas_out", src=1, dst=0, src_port="shell_out",
                  temperature=T_go if lock_out else 25.0,
                  temperature_locked=lock_out),
        3: Stream(id=3, name="bfw", src=0, dst=1, dst_port="tube_in",
                  mass_flow=m_w * KGH, mass_flow_locked=True,
                  temperature=T_wi, temperature_locked=True,
                  pressure_bar=P_W, pressure_locked=True, phase="liquid",
                  phase_locked=True, composition=dict(W),
                  composition_locked=True, main_component="water"),
        4: Stream(id=4, name="bfw_out", src=1, dst=0, src_port="tube_out",
                  composition=dict(W), main_component="water"),
    }
    return fs


def _warn(res):
    return [w for w in res.energy_warnings if "Economizador" in w]


def _closure(fs):
    h_in = sum(stream_enthalpy_kW(fs.streams[i]) for i in (1, 3))
    h_out = sum(stream_enthalpy_kW(fs.streams[i]) for i in (2, 4))
    return abs(h_out - h_in) / abs(h_in)


def test_puertos_tag_y_lados():
    ports = ep.get_ports(EQ)
    assert set(ports) == {"shell_in", "shell_out", "tube_in", "tube_out"}
    assert ep.get_port_kind(EQ, "tube_in") == "process_in"
    assert ep.get_isa_prefix(EQ) == "E"
    # el solver lo trata como intercambiador de 4 puertos
    assert 1 in fsv._four_port_hx_ids(_fs())


def test_precalienta_bfw_y_cierra():
    fs = _fs()
    res = fsv.solve(fs)
    assert res.success, res.mass_balance_errors + res.energy_balance_errors
    out = fs.streams[4]
    assert out.phase == "liquid"
    assert fs.streams[2].temperature == pytest.approx(150.0)
    assert 105.0 < out.temperature < tr.saturation_T_C(P_W)
    assert out.mass_flow == pytest.approx(10000 * KGH)
    assert fs.streams[2].mass_flow == pytest.approx(11000 * KGH)
    assert _closure(fs) <= 1e-9
    st = eco.econ_state(fs.blocks[1], fs)
    q_agua = (stream_enthalpy_kW(out) - stream_enthalpy_kW(fs.streams[3]))
    assert st["Q_kW"] == pytest.approx(q_agua, rel=1e-9)
    assert not any("EBULLICIÓN" in w for w in _warn(res))
    assert not any("gas sale" in w for w in _warn(res))


def test_subida_del_agua_frente_a_if97():
    """Comparación ejecutada: con el mismo Q, T de salida del agua por
    IF97 región 1 (h(P, T_out) = h(P, T_in) + Q/ṁ)."""
    fs = _fs()
    fsv.solve(fs)
    st = eco.econ_state(fs.blocks[1], fs)
    m = 10000.0 / 3600.0
    h_in = stt.properties_pT(P_W / 10, 105.0 + 273.15)["h_kJ_kg"]
    target = h_in + st["Q_kW"] / m
    lo, hi = 105.0, 180.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if stt.properties_pT(P_W / 10, mid + 273.15)["h_kJ_kg"] < target:
            lo = mid
        else:
            hi = mid
    assert st["T_agua_out"] == pytest.approx(lo, abs=0.3)


def test_avisa_rocio_acido():
    fs = _fs(T_go=110.0)
    res = fsv.solve(fs)
    assert any("bajo el límite de rocío ácido declarado" in w
               for w in _warn(res))
    m = ie.economizer_metrics(fs.blocks[1], fs)
    assert any(s["text"] == "Bajo rocío ácido" for s in m["status"])


def test_avisa_extremo_frio_bajo_rocio_acido():
    fs = _fs(dew=150.0)
    res = fsv.solve(fs)
    assert any("el agua entra a 105.0 °C" in w for w in _warn(res))
    fs = _fs(dew=100.0)
    res = fsv.solve(fs)
    assert not any("rocío ácido" in w for w in _warn(res))


def test_vaporizante_sale_saturado_y_cierra():
    fs = _fs(T_go=110.0, m_w=1000.0)
    res = fsv.solve(fs)
    assert any("EBULLICIÓN" in w for w in _warn(res))
    out = fs.streams[4]
    assert out.phase == "two_phase"
    assert out.temperature == pytest.approx(tr.saturation_T_C(P_W),
                                            abs=1e-9)
    assert 0 < out.vapor_fraction < 1
    assert _closure(fs) <= 1e-12


def test_umbral_de_ebullicion_es_h_l():
    """Límite analítico: con el caudal de agua que deja h_out = h_l(P)
    exacto, el agua sale justo saturada; un poco menos de agua hierve."""
    fs = _fs()
    fsv.solve(fs)
    st = eco.econ_state(fs.blocks[1], fs)
    _, h_l, _ = tr.saturated_enthalpies(P_W)
    m_lim = st["Q_kW"] / (h_l - st["h_agua_in"]) * 3600.0    # kg/h
    fs = _fs(m_w=m_lim * 1.001)
    fsv.solve(fs)
    assert eco.econ_state(fs.blocks[1], fs)["fase_agua"] == "liquid"
    fs = _fs(m_w=m_lim * 0.999)
    fsv.solve(fs)
    assert eco.econ_state(fs.blocks[1], fs)["fase_agua"] == "two_phase"


def test_cruce_de_temperaturas_advierte():
    fs = _fs(T_go=100.0, T_wi=105.0, dew=90.0)
    res = fsv.solve(fs)
    assert any("cruce de temperaturas" in w for w in _warn(res))


def test_gas_que_no_se_enfria_advierte():
    fs = _fs(T_go=260.0)
    res = fsv.solve(fs)
    assert any("no recupera calor" in w for w in _warn(res))


def test_t_del_gas_fijada_en_la_corriente():
    fs = _fs(T_go=150.0, lock_out=True)
    fsv.solve(fs)
    st = eco.econ_state(fs.blocks[1], fs)
    assert st["spec"] == "corriente" and st["modelo"]
    ref = _fs(T_go=150.0)
    fsv.solve(ref)
    assert fs.streams[4].temperature == pytest.approx(
        ref.streams[4].temperature, abs=1e-9)


def test_dos_solves_iguales():
    fs = _fs()
    fsv.solve(fs)
    a = {s.name: (s.mass_flow, s.temperature) for s in fs.streams.values()}
    fsv.solve(fs)
    for s in fs.streams.values():
        assert (s.mass_flow, s.temperature) == pytest.approx(a[s.name])


def test_evidencia_en_el_inspector():
    fs = _fs()
    fsv.solve(fs)
    txt = ie.economizer_text(fs.blocks[1], fs)
    assert "Calor:" in txt and "Rocío ácido" in txt and "Aproximación" in txt
    m = ie.economizer_metrics(fs.blocks[1], fs)
    assert {"Q", "gas", "agua", "app", "src"} <= {x["key"]
                                                 for x in m["metrics"]}
    assert m["status"][0]["text"] == "Sin ebullición"
    assert ie.economizer_text(Block(id=9, name="E", eq_type="Heat exch. — "
                                    "fixed tube", S=1.0), fs) is None


def test_inspector_ofrece_modo_especial():
    import block_inspector as bi
    assert bi._is_economizer(EQ)
    assert "especial" in bi._sections_for(EQ)

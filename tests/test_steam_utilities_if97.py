"""
tests/test_steam_utilities_if97.py — servicios de vapor por IF97 (A2.6).

Cada sitio que usaba un calor latente fijo se compara con tablas
IAPWS-IF97 puras (``steam_tables``).  La h del solver difiere de IF97
pura en el error e del líquido del modelo de Cp (A2.3 pendiente):
≤ 0,30 % de h_fg a 41 bar a (docs/A2_IF97_SOLVER.md), así que la
tolerancia frente a IF97 pura es 0,4 %; frente a la h del solver, exacta.
"""
import os
import sys
import warnings

import pytest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import equipment_ports as ep
import equipment_sizing as es
import flowsheet_export as fx
import flowsheet_model as fm
import flowsheet_solver as fsv
import steam_tables as st
import steam_utilities as su
import stream_enthalpy as se
from flowsheet_model import SEC_PER_YEAR, TM_TO_KG

TOL_E = 4e-3              # error e del líquido del modelo, ≤ 0,37 % a 60 bar
W = {"water": 1.0}


def _hfg_if97(p_bar_a):
    return st.saturation_properties(p_MPa=p_bar_a / 10.0)["hfg_kJ_kg"]


def _solver_latent(p_bar_a):
    T = st.saturation_temperature_K(p_bar_a / 10.0) - 273.15
    return (se.specific_enthalpy_kJ_kg(W, T, "vapor", pressure_bar=p_bar_a)
            - se.specific_enthalpy_kJ_kg(W, T, "liquid", pressure_bar=p_bar_a))


# ── equipment_ports.UTILITIES: calefacción (antes 2200/2000/1700) ────

@pytest.mark.parametrize("key, p_g, T_sat_C", [
    ("steam_LP", 5.0, 158.92), ("steam_MP", 11.0, 188.01),
    ("steam_HP", 40.0, 251.85)])
def test_vapor_calefaccion_contra_if97(key, p_g, T_sat_C):
    u = ep.UTILITIES[key]
    p = p_g + 1.01325
    assert u["p_bar_g"] == p_g
    assert su.utility_pressure_bar_a(u) == pytest.approx(p, abs=1e-12)
    assert su.saturation_temperature_C(p) == pytest.approx(T_sat_C, abs=0.01)
    # misma h que el solver, exacto
    assert u["delta_h"] == pytest.approx(_solver_latent(p), rel=1e-12)
    # frente a IF97 puro, dentro del error e
    assert u["delta_h"] == pytest.approx(_hfg_if97(p), rel=TOL_E)
    assert u["delta_h"] > _hfg_if97(p)          # e > 0 en todo el rango


def test_valores_if97_publicables():
    """h_fg de IF97 puras a las presiones de los servicios (kJ/kg), los
    de la tabla de docs/A2_IF97_SOLVER.md §A2.6."""
    assert _hfg_if97(6.01325) == pytest.approx(2085.36, abs=0.01)
    assert _hfg_if97(12.01325) == pytest.approx(1985.09, abs=0.01)
    assert _hfg_if97(41.01325) == pytest.approx(1705.71, abs=0.01)


# ── equipment_ports.UTILITIES: generación (antes 1700/2000/2200) ─────

@pytest.mark.parametrize("key", ["bfw_to_steam_HP", "bfw_to_steam_MP",
                                 "bfw_to_steam_LP"])
def test_generacion_contra_if97(key):
    u = ep.UTILITIES[key]
    p = st.saturation_pressure_MPa(u["T_sat"] + 273.15) * 10.0
    assert su.utility_pressure_bar_a(u) == pytest.approx(p, rel=1e-12)
    assert u["delta_h"] == pytest.approx(_solver_latent(p), rel=1e-9)
    assert u["delta_h"] == pytest.approx(_hfg_if97(p), rel=TOL_E)


def test_servicios_sin_vapor_no_cambian():
    assert ep.UTILITIES["cooling_water"]["delta_h"] == 63.0
    assert ep.UTILITIES["fuel_gas"]["delta_h"] == 50_000
    assert su.utility_pressure_bar_a(ep.UTILITIES["cooling_water"]) is None


# ── equipment_ports.utility_consumption ─────────────────────────────

def test_consumo_vapor_calefaccion_contra_if97():
    Q = 1000.0                                   # kW
    t_a = ep.utility_consumption("steam_LP", Q)  # tm/año
    m = t_a * TM_TO_KG / SEC_PER_YEAR            # kg/s
    eff = ep.UTILITIES["steam_LP"]["efficiency"]
    assert m == pytest.approx(Q / (eff * _hfg_if97(6.01325)), rel=TOL_E)
    # antes: Q/(η·2200) → el consumo sube 5,43 %
    assert m / (Q / (eff * 2200.0)) == pytest.approx(1.0543, abs=5e-4)


def test_generacion_exportada_contra_if97():
    Q = 1000.0
    t_a = ep.utility_consumption("bfw_to_steam_HP", Q)
    m = t_a * TM_TO_KG / SEC_PER_YEAR
    eff = ep.UTILITIES["bfw_to_steam_HP"]["efficiency"]
    p = st.saturation_pressure_MPa(250 + 273.15) * 10.0
    assert m == pytest.approx(Q * eff / _hfg_if97(p), rel=TOL_E)


# ── equipment_sizing.size_whb ───────────────────────────────────────

def test_whb_caudal_contra_if97():
    fs = fm.Flowsheet()
    w = fm.Block(id=fs.new_id(), name="E-1",
                 eq_type="Heat exch. — WHB field erected", S=0.0,
                 heat_source="bfw_to_steam_HP", heat_source_locked=True)
    w.duty = -40000.0
    fs.blocks[w.id] = w
    S = es.size_whb(w, fs)                        # kg/h
    p = st.saturation_pressure_MPa(250 + 273.15) * 10.0
    assert S == pytest.approx(40000.0 * 3600.0 * 0.85 / _hfg_if97(p),
                              rel=TOL_E)
    d = w._whb_diagnostics
    assert d["p_bar_a"] == pytest.approx(p)
    assert d["delta_h_kJ_kg"] == pytest.approx(ep.UTILITIES["bfw_to_steam_HP"]["delta_h"])


# ── equipment_sizing.size_boiler_steam (antes |duty|/2100) ──────────

def _boiler(p_steam=10.0, T_steam=250.0, T_bfw=105.0, with_bfw=True,
            with_steam=True):
    fs = fm.Flowsheet()
    b = fm.Block(id=fs.new_id(), name="B-1", eq_type="Boiler — fire tube",
                 S=0.0)
    b.duty = 5000.0
    fs.blocks[b.id] = b
    kw = dict(composition=dict(W), main_component="water", mass_flow=50000)
    if with_bfw:
        s = fm.Stream(id=fs.new_id(), name="BFW", src=0, dst=b.id,
                      phase="liquid", temperature=T_bfw, pressure_bar=p_steam,
                      **kw)
        fs.streams[s.id] = s
    if with_steam:
        s = fm.Stream(id=fs.new_id(), name="Vapor", src=b.id, dst=0,
                      phase="vapor", temperature=T_steam,
                      pressure_bar=p_steam, **kw)
        fs.streams[s.id] = s
    return fs, b


def test_caldera_con_corrientes_contra_if97():
    fs, b = _boiler()
    S = es.size_boiler_steam(b, fs)               # kg/s
    h_g = st.properties_pT(1.0, 250 + 273.15)["h_kJ_kg"]
    h_f = st.properties_pT(1.0, 105 + 273.15)["h_kJ_kg"]
    assert S == pytest.approx(5000.0 / (h_g - h_f), rel=2e-3)
    # exacto con la h del solver de las mismas corrientes
    hv = se.specific_enthalpy_kJ_kg(W, 250.0, "vapor", pressure_bar=10.0)
    hl = se.specific_enthalpy_kJ_kg(W, 105.0, "liquid", pressure_bar=10.0)
    assert S == pytest.approx(5000.0 / (hv - hl), rel=1e-12)
    d = b._boiler_steam_diagnostics
    assert d["aviso"] == "" and "Vapor" in d["origen"]
    assert S / (5000.0 / 2100.0) == pytest.approx(0.8388, abs=5e-4)


def test_caldera_sin_alimentacion_supone_bfw_saturado_con_aviso():
    fs, b = _boiler(with_bfw=False)
    with pytest.warns(UserWarning, match="sin agua de alimentación"):
        S = es.size_boiler_steam(b, fs)
    assert S == pytest.approx(5000.0 / _hfg_if97(10.0), rel=TOL_E)
    assert "agua saturada" in b._boiler_steam_diagnostics["aviso"]


def test_caldera_sin_vapor_usa_servicio_declarado_con_aviso():
    fs, b = _boiler(with_bfw=False, with_steam=False)
    with pytest.warns(UserWarning, match="sin corriente de vapor"):
        S = es.size_boiler_steam(b, fs)
    # sin corrientes: T_avg 25 °C → steam_LP (5 barg)
    assert S == pytest.approx(5000.0 / _hfg_if97(6.01325), rel=TOL_E)
    assert "Steam LP" in b._boiler_steam_diagnostics["aviso"]


# ── flowsheet_export.auto_size_utility_blocks (antes Σ kW / 2200) ───

def test_auto_size_utility_blocks_contra_if97():
    fs = fm.Flowsheet()
    hx = fm.Block(id=fs.new_id(), name="E-1",
                  eq_type="Heat exch. — floating head", S=50.0,
                  heat_source="steam_MP", heat_source_locked=True)
    hx.duty = 3000.0
    fs.blocks[hx.id] = hx
    bo = fm.Block(id=fs.new_id(), name="B-1", eq_type="Boiler — water tube",
                  S=0.0)
    fs.blocks[bo.id] = bo
    sized = fx.auto_size_utility_blocks(fs)
    assert bo.id in sized
    assert bo.S == pytest.approx(3000.0 / _hfg_if97(12.01325), rel=TOL_E)


# ── flowsheet_solver.size_utility_streams: condensado saturado ──────

def test_lazo_vapor_cierra_con_h_del_solver():
    import equipment_auxiliaries as aux
    fs = fm.Flowsheet()
    hid = fs.new_id()
    hx = fm.Block(id=hid, name="E-101", eq_type="Heat exch. — kettle reboiler",
                  S=50.0)
    # 600 kW: el etanol sale a ~115 °C, bajo la T_sat del vapor LP menos el
    # acercamiento (con 1000 kW salía a 152 °C y la elección por
    # factibilidad le da vapor MP; docs/A2_IF97_SOLVER.md, «Servicio
    # factible»).
    hx.duty = 600.0
    hx.duty_locked = True
    fs.blocks[hid] = hx
    kw = dict(mass_flow=100000, phase="liquid", composition={"ethanol": 1.0},
              main_component="ethanol")
    s1 = fm.Stream(id=fs.new_id(), name="P-in", src=0, dst=hid,
                   temperature=60.0, mass_flow_locked=True,
                   temperature_locked=True, composition_locked=True, **kw)
    fs.streams[s1.id] = s1
    s2 = fm.Stream(id=fs.new_id(), name="P-out", src=hid, dst=0, **kw)
    fs.streams[s2.id] = s2
    aux.instantiate_auxiliaries(fs, hx)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fsv.solve(fs)
    sup = next(s for s in fs.streams.values()
               if getattr(s, "auto_aux", False) and s.dst == hid)
    ret = next(s for s in fs.streams.values()
               if getattr(s, "auto_aux", False) and s.src == hid)
    p = 6.01325
    T_sat = st.saturation_temperature_K(p / 10.0) - 273.15
    for s in (sup, ret):
        assert s.temperature == pytest.approx(T_sat, abs=1e-9)
        assert s.pressure_bar == pytest.approx(p)
    m = sup.mass_flow * TM_TO_KG / SEC_PER_YEAR
    dh = se._specific_stream_enthalpy(sup) - se._specific_stream_enthalpy(ret)
    eff = ep.UTILITIES["steam_LP"]["efficiency"]
    assert m * dh == pytest.approx(600.0 / eff, rel=1e-9)    # cierra exacto
    assert dh == pytest.approx(_hfg_if97(p), rel=TOL_E)

    import inspector_evidence as ev
    txt = ev.utility_aux_text(hx, fs)
    assert "Δh vapor" in txt and "IF97" in txt
    met = ev.utility_aux_metrics(hx, fs)
    assert any(x["key"] == "dh" for x in met["metrics"])


# ── equipment_sizing: ΔT_lm del HX calentado con vapor ──────────────

def test_lmtd_vapor_condensa_a_tsat_if97():
    fs = fm.Flowsheet()
    hx = fm.Block(id=fs.new_id(), name="E-1",
                  eq_type="Heat exch. — fixed tube", S=0.0,
                  heat_source="steam_MP", heat_source_locked=True)
    hx.duty = 2000.0
    fs.blocks[hx.id] = hx
    kw = dict(mass_flow=100000, phase="liquid", composition={"ethanol": 1.0},
              main_component="ethanol")
    fs.streams[1] = fm.Stream(id=1, name="in", src=0, dst=hx.id,
                              temperature=60.0, **kw)
    fs.streams[2] = fm.Stream(id=2, name="out", src=hx.id, dst=0,
                              temperature=150.0, **kw)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        _, d = es.size_heat_exchanger(hx, fs)
    T_sat = st.saturation_temperature_K(1.201325) - 273.15     # 188,01 °C
    assert d["T_h_in"] == pytest.approx(T_sat, abs=1e-9)
    assert d["T_h_out"] == pytest.approx(T_sat, abs=1e-9)

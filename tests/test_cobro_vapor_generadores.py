"""
tests/test_cobro_vapor_generadores.py — un bloque que GENERA vapor no paga
el servicio de vapor que produce (docs/A2_IF97_SOLVER.md, «Cobro de vapor
de los bloques que lo generan»).

Antes, ``compute_utilities_from_duties`` elegía el servicio por la T media
del bloque y le cobraba vapor a las calderas de boiler_ft (steam_MP) y
rankine (steam_HP), a la caldera F-301 de industrial (steam_MP) y al
generador de vapor GV-101 de nuclear (steam_MP).  Ahora: con combustión,
fuel gas; sin combustión, ningún servicio; si el combustible ya está en
opex_extras, el bloque lo declara con heat_source_locked y "".  Un
consumidor normal de vapor sigue cobrado igual.
"""
import os
import sys
import warnings

import pytest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import equipment_ports as ep
import examples_registry as reg
import flowsheet_export as fx
import flowsheet_model as fm
import flowsheet_solver as fsv
import steam_utilities as su

STEAM = ("steam_LP", "steam_MP", "steam_HP")


def _solved(clave):
    fs = reg.load_example(clave)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fsv.solve(fs)
    return fs


def _summary(fs):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        rows, summ = fx.compute_utilities_from_duties(fs)
    return rows, {s[0]: s for s in summ}


def _steam_rows(rows):
    names = {ep.UTILITIES[k]["name"] for k in STEAM}
    return [r for r in rows if any(r["name"].startswith(n) for n in names)]


def test_boiler_ft_caldera_paga_combustible_y_no_vapor():
    fs = _solved("boiler_ft")
    rows, summ = _summary(fs)
    b = summ["B-101"]
    assert b[1] == "fuel_gas"
    # 6 000 kW / (LHV 50 000 kJ/kg · η 0,85) · 8 760 h, en t/año
    assert b[3] == pytest.approx(ep.utility_consumption("fuel_gas", 6000.0))
    assert b[3] == pytest.approx(4452.1, rel=1e-4)
    assert _steam_rows(rows) == []          # el único bloque con duty


def test_rankine_caldera_sin_vapor_de_servicio():
    """B-101 declara su combustible en opex_extras («Combustible
    abstraído»): heat_source_locked con "" → ningún servicio automático."""
    fs = _solved("rankine")
    b = next(b for b in fs.blocks.values() if b.name == "B-101")
    assert b.duty > 0
    assert b.heat_source_locked and b.heat_source == ""
    rows, summ = _summary(fs)
    assert "B-101" not in summ
    assert _steam_rows(rows) == []
    assert any("Combustible" in ex["name"] for ex in fs.opex_extras)


def test_industrial_caldera_F301_sin_vapor_ni_doble_combustible():
    fs = _solved("industrial")
    rows, summ = _summary(fs)
    assert "F-301" not in summ
    # F-301 era el único bloque con vapor MP (los demás consumidores de
    # vapor reciben el de F-301 por corrientes dibujadas o usan LP)
    mp = ep.UTILITIES["steam_MP"]["name"]
    assert not any(r["name"].startswith(mp) for r in rows)
    assert not any(r["name"].startswith("Fuel gas") for r in rows)
    assert any("combustible boiler" in ex["name"] for ex in fs.opex_extras)


def test_nuclear_generador_de_vapor_sin_servicio():
    fs = _solved("nuclear")
    gv = next(b for b in fs.blocks.values() if b.name == "GV-101")
    assert gv.duty > 0
    assert su.is_steam_generator(gv, fs)
    rows, summ = _summary(fs)
    assert summ["GV-101"][1] == "(genera vapor)"
    assert summ["GV-101"][4] == 0.0
    assert _steam_rows(rows) == []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        agg = fx.aggregate_utility_demand(fs)
    assert not set(agg) & set(STEAM)


def test_autoselect_caldera_es_combustible():
    for eq in ep.BOILER_EQ_TYPES:
        for T in (50.0, 150.0, 240.0, 400.0):
            assert ep.autoselect_heat_source(eq, 1000.0, T) == "fuel_gas"
    # un HX cualquiera sigue eligiendo vapor por T
    assert ep.autoselect_heat_source("Heat exch. — floating head",
                                     1000.0, 150.0) == "steam_MP"


def _generador(eq_type, **blk):
    fs = fm.Flowsheet()
    bid = fs.new_id()
    b = fm.Block(id=bid, name="G-1", eq_type=eq_type, S=10.0, x=0, y=0, **blk)
    b.duty, b.duty_locked = 1000.0, True
    fs.blocks[bid] = b
    w = dict(composition={"water": 1.0}, main_component="water")
    s1 = fm.Stream(id=fs.new_id(), name="BFW", src=0, dst=bid, phase="liquid",
                   temperature=105.0, pressure_bar=12.0, mass_flow=1000.0,
                   mass_flow_locked=True, temperature_locked=True,
                   composition_locked=True, **w)
    s2 = fm.Stream(id=fs.new_id(), name="ST", src=bid, dst=0, phase="vapor",
                   temperature=190.0, pressure_bar=12.0, mass_flow=1000.0, **w)
    fs.streams[s1.id] = s1
    fs.streams[s2.id] = s2
    return fs, b


def test_horno_que_genera_vapor_paga_combustible():
    fs, b = _generador("Fired heater — non-reformer")
    assert su.steam_generator_utility(b, fs, "steam_MP") == "fuel_gas"
    _, summ = _summary(fs)
    assert summ["G-1"][1] == "fuel_gas"


def test_servicio_fijado_por_el_usuario_se_respeta():
    fs, b = _generador("Boiler — fire tube", heat_source="steam_MP",
                       heat_source_locked=True)
    _, summ = _summary(fs)
    assert summ["G-1"][1] == "steam_MP"


def test_consumidor_normal_de_vapor_sigue_cobrado_igual():
    """Rehervidor kettle que calienta etanol: no genera vapor → vapor LP,
    con el mismo consumo que utility_consumption (sin cambio)."""
    fs = fm.Flowsheet()
    bid = fs.new_id()
    hx = fm.Block(id=bid, name="E-101", eq_type="Heat exch. — kettle reboiler",
                  S=50.0, x=0, y=0)
    hx.duty, hx.duty_locked = 1000.0, True
    fs.blocks[bid] = hx
    kw = dict(mass_flow=100000, phase="liquid", composition={"ethanol": 1.0},
              main_component="ethanol")
    s1 = fm.Stream(id=fs.new_id(), name="P-in", src=0, dst=bid,
                   temperature=60.0, **kw)
    s2 = fm.Stream(id=fs.new_id(), name="P-out", src=bid, dst=0,
                   temperature=80.0, **kw)
    fs.streams[s1.id] = s1
    fs.streams[s2.id] = s2
    assert not su.is_steam_generator(hx, fs)
    rows, summ = _summary(fs)
    assert summ["E-101"][1] == "steam_LP"
    cons = ep.utility_consumption("steam_LP", 1000.0)
    assert summ["E-101"][3] == pytest.approx(cons)
    assert summ["E-101"][4] == pytest.approx(cons * ep.UTILITIES["steam_LP"]["price"])
    assert len(_steam_rows(rows)) == 1


def test_hda_full_rehervidor_sigue_con_vapor_LP():
    fs = _solved("hda_full")
    _, summ = _summary(fs)
    assert summ["E-105"][1] == "steam_LP"
    assert summ["E-105"][3] == pytest.approx(
        ep.utility_consumption("steam_LP", next(
            b for b in fs.blocks.values() if b.name == "E-105").duty))

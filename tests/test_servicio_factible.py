"""
tests/test_servicio_factible.py — el servicio de un bloque se elige por
factibilidad (docs/A2_IF97_SOLVER.md, «Servicio factible»).

Antes ``autoselect_heat_source`` comparaba la T media del proceso con
120/200/260 °C, por encima de las T_sat IF97 de los vapores LP/MP/HP (159,
188 y 252 °C), y elegía agua de enfriamiento con T media > 30 °C aunque la
salida quedara bajo su suministro.  Un cruce térmico con el servicio se
dimensionaba con ΔT_lm = 40 K de tabla y el estado quedaba ok.  Ahora:

· calentamiento: el vapor más bajo con T_sat ≥ T_salida + 10 K (supuesto),
  si no fuel_gas;
· enfriamiento: CW si T_salida ≥ 30 + 5 K (supuesto), si no refrigeración;
· un cruce con el servicio no se dimensiona y va a hx_warnings.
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
import examples_registry as reg
import flowsheet_export as fx
import flowsheet_model as fm
import flowsheet_solver as fsv

HX = "Heat exch. — floating head"
_CACHE = {}


def _resuelto(clave):
    if clave not in _CACHE:
        fs = reg.load_example(clave)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = fsv.solve(fs)
            _, summ = fx.compute_utilities_from_duties(fs)
        _CACHE[clave] = (fs, res, {s[0]: s for s in summ})
    return _CACHE[clave]


def test_T_sat_de_los_niveles_de_vapor_IF97():
    T = {k: ep.utility_service_temperature(k) for k in ep.STEAM_HEATING_LEVELS}
    assert T["steam_LP"] == pytest.approx(158.8, abs=0.2)    # 5 barg
    assert T["steam_MP"] == pytest.approx(187.9, abs=0.2)    # 11 barg
    assert T["steam_HP"] == pytest.approx(251.8, abs=0.2)    # 40 barg
    assert ep.utility_service_temperature("cooling_water") == 30.0


@pytest.mark.parametrize("T_out,esperado", [
    (100.0, "steam_LP"), (148.0, "steam_LP"), (150.0, "steam_MP"),
    (177.0, "steam_MP"), (180.0, "steam_HP"), (241.0, "steam_HP"),
    (245.0, "fuel_gas"), (350.0, "fuel_gas"),
])
def test_calentamiento_por_T_sat_mas_acercamiento(T_out, esperado):
    assert ep.autoselect_heat_source(HX, 100.0, 30.0, 25.0, T_out) == esperado


@pytest.mark.parametrize("T_out,esperado", [
    (80.0, "cooling_water"), (35.0, "cooling_water"),
    (34.0, "refrigeration"), (30.0, "refrigeration"), (4.0, "refrigeration"),
])
def test_enfriamiento_CW_solo_sobre_su_suministro(T_out, esperado):
    assert ep.autoselect_heat_source(HX, -100.0, 60.0, T_out, 90.0) == esperado


def test_sin_rango_usa_T_media():
    assert ep.autoselect_heat_source(HX, 100.0, 100.0) == "steam_LP"
    assert ep.autoselect_heat_source(HX, -100.0, 32.0) == "refrigeration"


@pytest.mark.parametrize("clave,bloque,antes,ahora", [
    ("hno3", "E-501", "steam_MP", "fuel_gas"),          # sale a 350 °C
    ("ethylene_crk", "E-101", "steam_HP", "fuel_gas"),  # sale a 400 °C
    ("hda", "E-101", "steam_MP", "steam_HP"),           # sale a 200 °C
    ("methanol", "E-101", "steam_MP", "steam_HP"),      # sale a 230 °C
    ("cdu", "E-101", "steam_LP", "steam_HP"),           # sale a 180 °C
    ("leche_gloria", "E-103", "cooling_water", "refrigeration"),  # 4 °C
    ("pasteurizer", "E-102", "cooling_water", "refrigeration"),   # 4 °C
    ("urea", "E-CO2-1", "cooling_water", "refrigeration"),        # 25 °C
])
def test_ejemplos_con_servicio_infactible(clave, bloque, antes, ahora):
    fs, _, summ = _resuelto(clave)
    b = next(b for b in fs.blocks.values() if b.name == bloque)
    T_min, T_max = ep.process_temperature_range(fs, b)
    if b.duty > 0:
        assert ep.utility_service_temperature(antes) < T_max
    else:
        assert T_min < ep.utility_service_temperature("cooling_water") + 5
    assert summ[bloque][1] == ahora


def test_mezcla_fria_de_entrada_no_limita_el_enfriamiento():
    """sulfuric R-102: entra agua a 25 °C, la salida queda a 70 °C → CW."""
    fs, _, summ = _resuelto("sulfuric")
    assert summ["R-102"][1] == "cooling_water"


def test_generador_de_vapor_sin_combustion_sigue_sin_servicio():
    """nuclear GV-101 saca vapor a 280 °C: la factibilidad le da fuel_gas,
    pero un generador sin combustión no paga servicio (#194)."""
    _, _, summ = _resuelto("nuclear")
    assert summ["GV-101"][1] == "(genera vapor)"


def test_ningun_servicio_automatico_cruza_en_los_ejemplos():
    for meta in reg.list_examples():
        fs, res, _ = _resuelto(meta["clave"])
        cruces = [w for w in res.hx_warnings if "(servicio)" in w]
        # el único cruce con servicio es el WHB E-FLEXIGAS de talara
        # (gas a 200 °C bajo la T_sat del vapor HP), previo a este cambio
        if meta["clave"] == "talara":
            assert all("E-FLEXIGAS" in w for w in cruces)
        else:
            assert not cruces, (meta["clave"], cruces)


def _hx_servicio_fijado(util):
    fs = fm.Flowsheet()
    bid = fs.new_id()
    b = fm.Block(id=bid, name="E-1", eq_type=HX, S=10.0, x=0, y=0,
                 heat_source=util, heat_source_locked=True)
    b.duty, b.duty_locked = 200.0, True
    fs.blocks[bid] = b
    kw = dict(mass_flow=20000, phase="liquid", composition={"toluene": 1.0},
              main_component="toluene", temperature_locked=True,
              mass_flow_locked=True, composition_locked=True)
    s1 = fm.Stream(id=fs.new_id(), name="P-in", src=0, dst=bid,
                   temperature=100.0, **kw)
    s2 = fm.Stream(id=fs.new_id(), name="P-out", src=bid, dst=0,
                   temperature=200.0, **kw)
    fs.streams[s1.id] = s1
    fs.streams[s2.id] = s2
    return fs, b


def test_cruce_con_servicio_fijado_no_inventa_dTlm_y_avisa():
    fs, b = _hx_servicio_fijado("steam_LP")      # 159 °C contra 200 °C
    A, diag = es.size_heat_exchanger(b, fs)
    assert A is None
    assert diag["data_source"] == "thermal_cross"
    assert diag["dTlm"] is None
    ws = fsv._check_heat_exchangers(fs)
    assert any("E-1 (servicio)" in w and "cruce térmico" in w for w in ws)


def test_servicio_fijado_factible_se_dimensiona():
    fs, b = _hx_servicio_fijado("steam_HP")      # 252 °C contra 200 °C
    A, diag = es.size_heat_exchanger(b, fs)
    assert A is not None and A > 0
    assert diag["data_source"] != "thermal_cross"
    assert not [w for w in fsv._check_heat_exchangers(fs) if "(servicio)" in w]

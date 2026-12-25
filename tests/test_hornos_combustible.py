"""
tests/test_hornos_combustible.py — todo equipo de fuego directo paga
combustible (docs/A2_IF97_SOLVER.md, «Hornos de proceso: combustible»).

Antes, ``autoselect_heat_source`` elegía el servicio de un horno por la T
media de sus corrientes y, bajo 260 °C, le cobraba vapor de calefacción:
bypass F-101 (steam_LP); feed_effluent, haber_rec y hen F-101 y talara
F-HTN, F-HTF y F-101 (steam_HP).  Ahora todo «Fired heater» (y toda
caldera, #194) con duty > 0 paga fuel_gas, con el precio, el LHV y el
rendimiento que ese servicio ya tenía.  Si el usuario fijó el servicio, se
respeta.
"""
import os
import sys
import warnings

import pytest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import econ_defaults
import equipment_ports as ep
import examples_registry as reg
import flowsheet_export as fx
import flowsheet_model as fm
import flowsheet_solver as fsv

STEAM = ("steam_LP", "steam_MP", "steam_HP")

# (ejemplo, horno, servicio que pagaba antes)
HORNOS_ANTES_CON_VAPOR = [
    ("bypass", "F-101", "steam_LP"),
    ("feed_effluent", "F-101", "steam_HP"),
    ("haber_rec", "F-101", "steam_HP"),
    ("hen", "F-101", "steam_HP"),
    ("talara", "F-HTN", "steam_HP"),
    ("talara", "F-HTF", "steam_HP"),
    ("talara", "F-101", "steam_HP"),
]

_CACHE = {}


def _resuelto(clave):
    if clave not in _CACHE:
        fs = reg.load_example(clave)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fsv.solve(fs)
            rows, summ = fx.compute_utilities_from_duties(fs)
        _CACHE[clave] = (fs, rows, {s[0]: s for s in summ})
    return _CACHE[clave]


@pytest.mark.parametrize("clave,horno,antes", HORNOS_ANTES_CON_VAPOR)
def test_horno_de_proceso_paga_combustible(clave, horno, antes):
    fs, _, summ = _resuelto(clave)
    b = next(b for b in fs.blocks.values() if b.name == horno)
    assert b.eq_type in ep.FIRED_EQ_TYPES
    assert b.duty > 0
    assert not b.heat_source_locked and not b.heat_source
    # con la regla vieja (T media < 260 °C → vapor) pagaba vapor; el cambio
    # es por tipo de equipo, no por T
    T = fx.block_avg_temperature(fs, b.id)
    assert T < 260.0
    assert antes in ep.STEAM_HEATING_LEVELS
    fila = summ[horno]
    assert fila[1] == "fuel_gas"
    # Q / (LHV 50 000 kJ/kg · η 0,85) · 8 760 h, en t/año
    esperado = b.duty * 3600 * 8760 / (50_000 * 0.85) / 1000
    assert fila[3] == pytest.approx(esperado, rel=1e-9)
    assert fila[3] == pytest.approx(ep.utility_consumption("fuel_gas", b.duty))
    assert fila[4] == pytest.approx(fila[3] * ep.UTILITIES["fuel_gas"]["price"])


def test_talara_F101_ya_no_paga_195_kt_de_vapor_HP():
    fs, rows, summ = _resuelto("talara")
    assert summ["F-101"][3] == pytest.approx(7458.6, rel=1e-4)   # t/año
    # el vapor HP que queda es de otros bloques (no hornos)
    hp = [s for s in summ.values() if s[1] == "steam_HP"]
    assert all(fs_b.eq_type not in ep.FIRED_EQ_TYPES
               for fs_b in fs.blocks.values()
               if fs_b.name in {s[0] for s in hp})
    assert sum(s[3] for s in hp) < 2000.0


@pytest.mark.parametrize("clave,antes", [("bypass", "steam_LP"),
                                         ("feed_effluent", "steam_HP"),
                                         ("haber_rec", "steam_HP"),
                                         ("hen", "steam_HP")])
def test_sin_fila_de_vapor_si_el_horno_era_su_unico_consumidor(clave, antes):
    _, rows, _ = _resuelto(clave)
    name = ep.UTILITIES[antes]["name"]
    assert not [r for r in rows if r["name"].startswith(name)]
    assert any(r["name"].startswith("Fuel gas") for r in rows)


def test_ningun_horno_de_los_ejemplos_paga_vapor():
    for meta in reg.list_examples():
        fs, _, summ = _resuelto(meta["clave"])
        for b in fs.blocks.values():
            if b.eq_type in ep.FIRED_EQ_TYPES and b.name in summ:
                assert summ[b.name][1] not in STEAM, (meta["clave"], b.name)


def test_autoselect_fuego_directo_es_combustible_a_toda_T():
    for eq in ep.FIRED_EQ_TYPES:
        for T in (25.0, 100.0, 150.0, 240.0, 400.0, 900.0):
            assert ep.autoselect_heat_source(eq, 500.0, T) == "fuel_gas"
        # con duty < 0 un horno no «enfría con combustible»
        assert ep.autoselect_heat_source(eq, -500.0, 80.0) == "cooling_water"
        assert ep.autoselect_heat_source(eq, 0.0, 300.0) == ""
    # un intercambiador sigue eligiendo por T
    assert ep.autoselect_heat_source("Heat exch. — U-tube", 500.0, 100.0) \
        == "steam_LP"


def _horno(**blk):
    fs = fm.Flowsheet()
    bid = fs.new_id()
    b = fm.Block(id=bid, name="F-1", eq_type="Fired heater — non-reformer",
                 S=1000.0, x=0, y=0, **blk)
    b.duty, b.duty_locked = 500.0, True
    fs.blocks[bid] = b
    kw = dict(mass_flow=50000, phase="liquid", composition={"toluene": 1.0},
              main_component="toluene")
    s1 = fm.Stream(id=fs.new_id(), name="P-in", src=0, dst=bid,
                   temperature=60.0, **kw)
    s2 = fm.Stream(id=fs.new_id(), name="P-out", src=bid, dst=0,
                   temperature=100.0, **kw)
    fs.streams[s1.id] = s1
    fs.streams[s2.id] = s2
    return fs, b


def _summ(fs):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        _, summ = fx.compute_utilities_from_duties(fs)
    return {s[0]: s for s in summ}


def test_horno_a_baja_T_paga_combustible():
    fs, _ = _horno()
    assert _summ(fs)["F-1"][1] == "fuel_gas"


def test_horno_con_servicio_fijado_por_el_usuario_se_respeta():
    fs, _ = _horno(heat_source="steam_MP", heat_source_locked=True)
    assert _summ(fs)["F-1"][1] == "steam_MP"
    fs, _ = _horno(heat_source="steam_HP")
    assert _summ(fs)["F-1"][1] == "steam_HP"
    # combustible declarado aparte (opex_extras): bloqueo con "" → sin fila
    fs, _ = _horno(heat_source="", heat_source_locked=True)
    assert "F-1" not in _summ(fs)


# Hornos cuyo combustible ya está en opex_extras: quedan con
# heat_source_locked y "" (patrón de #194) para no cobrarlo dos veces.
# Karma (2026-12-25) decidió el choque con D11 (#234): en ethane_pfr,
# ethylene_crk y glass el horno paga fuel_gas desde el duty y #234 quita la
# fila de opex_extras.  cement sigue abierto (¿la fila es de FH-101 o del
# calcinador R-101?) y conserva el bloqueo.
HORNOS_CON_COMBUSTIBLE_DECLARADO = [
    ("cement", "FH-101", "Combustible horno (coque + biomasa)"),
]


@pytest.mark.parametrize("clave,horno", [
    ("ethane_pfr", "F-101"),
    ("ethylene_crk", "F-101"),
    ("glass", "F-GLASS horno de fusión"),
])
def test_horno_D11_paga_combustible_desde_el_duty(clave, horno):
    fs, _, summ = _resuelto(clave)
    b = next(b for b in fs.blocks.values() if b.name == horno)
    assert not b.heat_source_locked and not b.heat_source
    assert summ[horno][1] == "fuel_gas"
    assert summ[horno][3] == pytest.approx(
        ep.utility_consumption("fuel_gas", b.duty))


@pytest.mark.parametrize("clave,horno,extra", HORNOS_CON_COMBUSTIBLE_DECLARADO)
def test_horno_con_combustible_en_opex_extras_no_se_cobra_doble(clave, horno,
                                                                extra):
    fs, rows, summ = _resuelto(clave)
    b = next(b for b in fs.blocks.values() if b.name == horno)
    assert b.duty > 0
    assert b.heat_source_locked and b.heat_source == ""
    assert horno not in summ
    assert any(ex["name"] == extra for ex in fs.opex_extras)
    # la fila automática de fuel gas, si queda, es solo de otros bloques
    fuel = sum(s[3] for s in summ.values() if s[1] == "fuel_gas")
    fila = [r for r in rows if r["name"].startswith("Fuel gas")]
    hi = econ_defaults.get_heat_integration_factor()
    if fuel:
        assert fila[0]["flowrate"] == pytest.approx(fuel * hi)
    else:
        assert not fila


# ── Torre de enfriamiento (commit aparte) ───────────────────────────

def test_torre_de_enfriamiento_no_paga_su_propia_agua():
    fs, rows, summ = _resuelto("cooling")
    ct = next(b for b in fs.blocks.values() if b.name == "CT-101")
    assert ct.eq_type in ep.COOLING_TOWER_EQ_TYPES
    assert ct.duty < 0
    assert summ["CT-101"][1] == "(suministra agua de enfriamiento)"
    assert summ["CT-101"][4] == 0.0
    cw = ep.UTILITIES["cooling_water"]["name"]
    assert not [r for r in rows if r["name"].startswith(cw)]
    # la bomba sigue pagando electricidad
    assert summ["P-101"][1] == "electricity"


def test_autoselect_torre_sin_servicio_y_cooler_normal_con_CW():
    for eq in ep.COOLING_TOWER_EQ_TYPES:
        assert ep.autoselect_heat_source(eq, -2000.0, 36.5) == ""
    assert ep.autoselect_heat_source("Heat exch. — floating head",
                                     -2000.0, 36.5) == "cooling_water"

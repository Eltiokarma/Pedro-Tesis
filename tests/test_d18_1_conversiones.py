"""D18.1: `sulfuric` y `talara` no declaran más conversión que el equilibrio."""
import pytest

import examples_registry as er
import flowsheet_solver as fsv
import reactions_db as rdb

CASOS = [
    # ejemplo, reactor, reacción, reactivo limitante, entrada, salida
    ("sulfuric", "R-101", "R006", "oxygen", "S-1", "S-conv"),
    ("talara", "R-SMR", "R003", "methane", "C20-CH4-k", "C-SMR-syngas"),
    ("talara", "R-WGS", "R002", "co", "C-SMR-syngas", "C-WGS-syngas"),
]


def _resuelve(clave):
    fs = er.load_example(clave)
    res = fsv.solve(fs)
    return fs, res, {s.name: s for s in fs.streams.values()}


@pytest.mark.parametrize("clave, reactor, rid, limitante, entra, sale", CASOS)
def test_la_conversion_no_pasa_el_equilibrio(clave, reactor, rid, limitante, entra, sale):
    fs, _, s = _resuelve(clave)
    b = next(b for b in fs.blocks.values() if b.name == reactor)
    moles, P = {}, s[sale].pressure_bar
    for x in fs.streams.values():
        if x.dst != b.id:
            continue
        for c, w in x.composition.items():
            if w > 0:
                f = rdb.formula_for(c) or c
                moles[f] = moles.get(f, 0) + x.mass_flow * w / rdb.component_for_mass(c).mw
    eq = rdb.equilibrium_conversion_gas(rid, moles, s[sale].temperature + 273.15, P)
    real = 1 - (s[sale].mass_flow * s[sale].composition[limitante]
                / (s[entra].mass_flow * s[entra].composition[limitante]))
    assert real == pytest.approx(b.reactor_conversion, abs=1e-4)
    assert real <= eq["conversion_lim"] + 0.01      # el margen del aviso


@pytest.mark.parametrize("clave", ["sulfuric", "talara"])
def test_ya_no_avisa_y_los_balances_cierran(clave):
    _, res, _ = _resuelve(clave)
    assert not [w for w in res.awareness_warnings if "[W-XEQ]" in w]
    assert not res.mass_balance_errors and not res.energy_balance_errors

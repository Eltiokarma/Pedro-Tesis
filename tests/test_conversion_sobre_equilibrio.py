"""D18 / QUI-11 — avisos de equilibrio: conversión declarada por encima del
equilibrio ([W-XEQ]) y K(T) sin corregir por ΔCp ([W-KEQ]).  Son advisory: no
cambian la conversión ni el estado del ejemplo."""
import pytest

import examples_registry as reg
import flowsheet_solver as solver
import reactions_db as rdb
import reactor_calorics as rc


def _solve(key, conversiones=None):
    fs = reg.load_example(key)
    for b in fs.blocks.values():
        b.reactor_conversion = (conversiones or {}).get(b.name, b.reactor_conversion)
    res = solver.solve(fs)
    return res, {s.name: s for s in fs.streams.values()}


def test_reactor_de_equilibrio_avisa_si_su_k_no_se_corrige():
    fs = reg.load_example("sulfuric")
    next(b for b in fs.blocks.values() if b.reactions == ["R006"]).reactor_mode = "equilibrium"
    res = solver.solve(fs)
    assert any("[W-KEQ] R-101" in w and "SO3" in w for w in res.awareness_warnings)


# ── QUI-11: conversión declarada sobre el equilibrio ────────────────────
def test_sulfuric_avisa_sin_cambiar_la_conversion():
    res, s = _solve("sulfuric", {"R-101": 0.95})   # la que declaraba antes de D18.1
    avisos = [w for w in res.awareness_warnings if "[W-XEQ]" in w]
    assert len(avisos) == 1 and "R-101" in avisos[0] and "R006" in avisos[0]
    assert "SO3" in avisos[0]                      # dice que su K va sin ΔCp
    assert res.overall_status == "ok" and not res.energy_balance_errors
    entra = s["S-1"].mass_flow * s["S-1"].composition["so2"]
    sale = s["S-conv"].mass_flow * s["S-conv"].composition["so2"]
    assert 1 - sale / entra == pytest.approx(0.944, abs=0.001)


def test_talara_avisa_en_reformador_y_wgs():
    """90 % y 98 % declarados; con las dos reacciones acopladas el CH4 tampoco
    pasa de 85 %, así que no es efecto de mirar R003 sola."""
    res, _ = _solve("talara", {"R-SMR": 0.90, "R-WGS": 0.98})
    avisos = [w for w in res.awareness_warnings if "[W-XEQ]" in w]
    assert [a.split()[1] for a in avisos] == ["R-SMR:", "R-WGS:"]


SO2 = {"so2": 0.45, "oxygen": 0.11, "nitrogen": 0.44}


@pytest.mark.parametrize("rid,comp,T,P,x", [
    ("R006", SO2, 770.0, 1.2, 0.85),                       # bajo el equilibrio
    ("R006", SO2, 1000.0, 1.2, 0.95),                      # T fuera del rango
    ("R006", SO2, 770.0, 100.0, 0.99999),                  # P sin gas ideal
    ("R028", {"hydrogen": 0.03, "chlorine": 0.97}, 673.15, 1.1, 1.0),  # K enorme
    ("R007", {"glucose": 0.2, "water": 0.8}, 303.0, 1.0, 0.99),        # irreversible
    ("R026", {"methanol": 0.5, "co": 0.5}, 458.0, 35.0, 0.95),         # líquido
    ("R033", {"nitric_oxide": 0.5, "oxygen": 0.5}, 313.0, 11.0, 0.995),  # sin K
])
def test_sin_falsos_positivos(rid, comp, T, P, x):
    assert rc.conversion_over_equilibrium(rdb.get(rid), comp, T, P, x) is None


@pytest.mark.parametrize("key", ["ammonia", "methanol", "acetic", "hda",
                                 "chloralkali_hcl", "ethanol", "urea"])
def test_ejemplos_stoich_sin_aviso(key):
    res, _ = _solve(key)
    assert not [w for w in res.awareness_warnings if "[W-XEQ]" in w or "[W-KEQ]" in w]

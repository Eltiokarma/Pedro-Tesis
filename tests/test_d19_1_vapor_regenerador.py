"""D19.1: el regenerador de gas_sweet paga su vapor (CAL-01)."""
import pytest

import equipment_ports as ep
import examples_registry as er
import flowsheet_export as fx
import flowsheet_solver as fsv
import simulate_engine as se


def _servicios(clave, cambio=None):
    fs = er.load_example(clave)
    blk = {b.name: b for b in fs.blocks.values()}
    if cambio:
        cambio(blk)
    fsv.solve(fs)
    return blk, {f[0]: f for f in fx.compute_utilities_from_duties(fs)[1]}


def test_el_regenerador_paga_vapor_segun_su_duty():
    blk, filas = _servicios("gas_sweet")
    q = blk["T-102"].duty
    assert q == pytest.approx(17472.5, abs=0.1)
    _, util, _, toneladas, usd = filas["T-102"]
    assert util == "steam_LP"
    # primera ley: ṁ = Q·t / (η·Δh), en t/año, con el latente IF97 a
    # 6,013 bar a (docs/A2_IF97_SOLVER.md)
    u = ep.UTILITIES["steam_LP"]
    assert toneladas == pytest.approx(
        q * 8760 * 3600 / (u["efficiency"] * 2086.7) / 1000,
        rel=1e-4)
    assert usd == pytest.approx(toneladas * u["price"])


def test_sin_servicio_declarado_la_torre_se_sigue_saltando():
    """El alcance de D19.1: solo se cobra lo que el ejemplo declara."""
    def quita(blk):
        blk["T-102"].heat_source = ""
    blk, filas = _servicios("gas_sweet", quita)
    assert blk["T-102"].duty > 17000
    assert "T-102" not in filas
    assert "T-101" not in filas


def test_un_recipiente_con_servicio_declarado_tambien_paga():
    def declara(blk):
        blk["V-102"].heat_source = "cooling_water"
    blk, filas = _servicios("gas_sweet", declara)
    assert blk["V-102"].duty < 0
    assert filas["V-102"][1] == "cooling_water"


def test_gas_sweet_es_inviable_con_su_vapor():
    fs = er.load_example("gas_sweet")
    e = se.simulate(fs.to_dict(), run_economics=True)["economics"]
    assert e["opex_usd_yr"]["cut"] == pytest.approx(3_522_538, rel=1e-3)
    assert e["veredicto"] == "INVIABLE"
    assert e["NPV_usd"] == pytest.approx(-7.358e6, abs=0.05e6)

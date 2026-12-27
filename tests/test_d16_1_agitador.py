"""D16.1: el agitador de `agitated_blend` paga la electricidad que consume."""
import pytest

import equipment_sizing as es
import examples_registry as er
import flowsheet_export as fexp
import flowsheet_solver as fsv


@pytest.fixture(scope="module")
def caso():
    fs = er.load_example("agitated_blend")
    res = fsv.solve(fs)
    return fs, res, next(b for b in fs.blocks.values() if b.name == "MX-101")


def test_la_potencia_es_la_del_dimensionador(caso):
    fs, _, b = caso
    ins = [s for s in fs.streams.values() if s.dst == b.id]
    v_m3 = (es._flow_kg_s(sum(s.mass_flow for s in ins))
            / es._rho_estimate(ins[0]) * es.AGITATOR_TAU_S)
    assert b.duty == pytest.approx(v_m3 * es.AGITATOR_KW_PER_M3, rel=0.01)


def test_se_cobra_como_electricidad_y_se_sigue_comprando_con_5_kW(caso):
    fs, _, b = caso
    fila = next(x for x in fexp.compute_utilities_from_duties(fs)[1] if x[0] == "MX-101")
    assert fila[1] == "electricity"
    assert fila[3] == pytest.approx(1.19 * 8760 / 0.85)
    assert fila[4] == pytest.approx(981.12)
    assert b.S == 5.0


def test_la_potencia_calienta_la_mezcla_y_el_balance_cierra(caso):
    fs, res, _ = caso
    s = {x.name: x for x in fs.streams.values()}
    assert res.overall_status == "ok" and not res.energy_balance_errors
    assert 0.05 < s["S-mezcla"].temperature - 25.0 < 0.15

"""D18.2: Cp de gas del CO según NIST (Chase 1998, Shomate)."""
import pytest

import examples_registry as er
import flowsheet_solver as fsv
import reactions_db as rdb
import stream_enthalpy as sent
import thermo_db as td

CO = {"A": 25.56759, "B": 6.096130, "C": 4.054656, "D": -2.671301, "E": 0.131021}


def _nist(T):
    t = T / 1000
    return CO["A"] + CO["B"]*t + CO["C"]*t*t + CO["D"]*t**3 + CO["E"]/t**2


@pytest.mark.parametrize("T", [298.15, 600.0, 1100.0, 1300.0])
def test_cp_del_co_es_el_de_nist(T):
    for nombre in ("co", "carbon_monoxide"):
        assert td.get(nombre).cp_J_mol_K(T, "gas") == pytest.approx(_nist(T), rel=1e-6)


def test_los_dos_tramos_empalman_en_1300_K():
    co = td.get("co")
    assert co.cp_J_mol_K(1300.0, "gas") == pytest.approx(
        co.cp_J_mol_K(1300.001, "gas"), rel=2e-3)


@pytest.mark.parametrize("T_C", [-150.0, 15.0, 24.0])
def test_bajo_298_K_hay_entalpia_con_el_cp_del_limite(T_C):
    """La tabla empieza en 298 K.  Sin retener el Cp, la entalpía daba None y
    el solver no resolvía T en acetic, methanol, smr_eq ni industrial."""
    co = td.get("co")
    assert co.cp_J_mol_K(T_C + 273.15, "gas") == pytest.approx(_nist(298.0), rel=1e-6)
    s = next(x for x in er.load_example("acetic").streams.values() if x.name == "S-CO")
    dh = sent._integral_cp(s, T_C, 24.0, "gas")
    assert dh == pytest.approx(_nist(298.0) / co.mw * (24.0 - T_C), rel=1e-6, abs=1e-9)


def test_la_integral_cruza_los_dos_limites():
    """De 200 a 1 400 K: tramo retenido, primer tramo y segundo tramo."""
    from scipy.integrate import quad
    co = td.get("co")
    s = next(x for x in er.load_example("acetic").streams.values() if x.name == "S-CO")
    num = quad(lambda T: co.cp_J_mol_K(T, "gas"), 200, 1400, points=[298, 1300])[0] / co.mw
    assert sent._integral_cp(s, 200 - 273.15, 1400 - 273.15, "gas") == pytest.approx(num, rel=1e-6)
    assert sent._integral_cp(s, 1400 - 273.15, 200 - 273.15, "gas") == pytest.approx(-num, rel=1e-6)


@pytest.mark.parametrize("rid, T, k_nist", [
    ("R003", 1100.0, 311.5), ("R002", 1100.0, 0.989),
    ("R002", 623.15, 21.26), ("R013", 1100.0, 315.0)])
def test_k_a_menos_de_2_por_ciento_de_nist(rid, T, k_nist):
    """Con el Cp anterior, R003 y R002 quedaban a 8 % y R013 a 18 %."""
    assert rdb.get(rid).keq_vant_hoff(T) == pytest.approx(k_nist, rel=0.02)


@pytest.mark.parametrize("clave", ["acetic", "methanol", "smr_eq", "talara", "industrial"])
def test_los_ejemplos_con_co_siguen_resolviendo(clave):
    res = fsv.solve(er.load_example(clave))
    assert res.overall_status != "error" and not res.energy_balance_errors


def test_el_gas_seco_de_smr_eq_es_el_efluente_sin_agua():
    fs = er.load_example("smr_eq")
    fsv.solve(fs)
    s = {x.name: x for x in fs.streams.values()}
    hot, seco = s["S-syngas-hot"], s["S-syngas"]
    for c in ("co", "co2", "hydrogen", "methane"):
        assert seco.mass_flow * seco.composition[c] == pytest.approx(
            hot.mass_flow * hot.composition[c], rel=1e-3)

"""Masa molar de especies que solo están en components.py (ROADMAP §8).

Antes, las conversiones masa↔mol del solver y la M media de
dimensionamiento leían M solo de thermo_db y usaban M = 1 g/mol en silencio
para la caliza, la sal, el almidón o los sólidos lácteos. Ahora hay una sola
cadena, ``thermo_db.mw_g_mol``: thermo_db → components.py → None con aviso
[W-PROP]. Ver docs/MASA_MOLAR_SOLIDOS.md.
"""
import pytest

import components
import equipment_sizing
import flowsheet_solver as F
import thermo_db


@pytest.fixture(autouse=True)
def _limpia_huecos():
    thermo_db.reset_property_gaps()
    yield
    thermo_db.reset_property_gaps()


def test_m_de_especie_solo_en_components():
    # La caliza no está en thermo_db; su M viene de components.py.
    assert thermo_db.get("limestone") is None
    assert thermo_db.molar_mass("limestone") == (100.09, "components.py")
    assert thermo_db.mw_g_mol("sodium_chloride") == components.get(
        "sodium_chloride").mw == 58.44
    # thermo_db gana cuando tiene el dato.
    assert thermo_db.molar_mass("water") == (18.015, "thermo_db")
    assert thermo_db.property_gaps() == []


def test_fraccion_molar_con_caliza_contra_calculo_a_mano():
    # 15 % en masa de CaCO₃ en agua (la S-slurry de `centrifuge`).
    # A mano: n_CaCO3 = 0,15/100,09 = 1,4987e-3 ; n_agua = 0,85/18,015 =
    # 4,7183e-2 ; x_CaCO3 = 1,4987e-3 / 4,8682e-2 = 0,030785.
    x = F._mass_to_mol({"water": 0.85, "limestone": 0.15})
    n_l, n_w = 0.15 / 100.09, 0.85 / 18.015
    assert x["limestone"] == pytest.approx(n_l / (n_l + n_w), rel=1e-12)
    assert x["limestone"] == pytest.approx(0.030785, abs=5e-6)
    # Con el M = 1 de antes daba 0,15/(0,15 + 0,0472) = 0,761: la caliza
    # «dominaba» en moles.
    assert x["limestone"] < 0.05
    # Ida y vuelta.
    w = F._mol_to_mass(x)
    assert w["limestone"] == pytest.approx(0.15, rel=1e-12)


def test_aviso_cuando_no_hay_m_en_ninguna_base():
    nombre = "especie_inventada_sin_m"
    assert thermo_db.molar_mass(nombre) == (None, None)
    x = F._mass_to_mol({"water": 0.5, nombre: 0.5})
    # Queda fuera de la composición molar: nunca M = 1.
    assert set(x) == {"water"}
    huecos = thermo_db.property_gaps()
    assert [(p, n) for p, n, _ in huecos] == [("M", nombre)]
    avisos = F._property_gap_warnings(thermo_db)
    assert len(avisos) == 1
    assert avisos[0].startswith("[W-PROP]") and nombre in avisos[0]


def test_m_media_de_dimensionamiento_excluye_solidos_del_gas():
    class _S:
        composition = {"air": 0.95, "silica": 0.05}
        main_component = "air"
    m = equipment_sizing._mw_avg_kg_per_mol(_S())
    mw_air = thermo_db.mw_g_mol("air")
    # La sílice tiene M (60,08, components.py), pero no se vaporiza: no
    # aporta moles al gas ideal y la M del gas es la del aire
    # (docs/MASA_MOLAR_SOLIDOS.md §7; antes, promedio aritmético con ella).
    assert thermo_db.mw_g_mol("silica") == 60.08
    assert m == pytest.approx(mw_air * 1e-3, rel=1e-12)
    assert thermo_db.property_gaps() == []


def test_solve_reinicia_huecos_y_ejemplo_sin_w_prop():
    import examples_registry
    thermo_db.report_property_gap("M", "resto_de_otra_corrida", "x")
    fs = examples_registry.load_example("centrifuge")
    res = F.solve(fs)
    assert not [w for w in res.awareness_warnings if "[W-PROP]" in w]


# ── Densidad (segundo commit): thermo_db → data/condensed_density.json ──

def test_densidad_de_solidos_con_fuente():
    import json, os
    rho, src = thermo_db.condensed_density("limestone", 25.0)
    assert (rho, src) == (2710.0, "condensed_density.json")
    # Correlación lineal de Choi y Okos para carbohidratos, a 20 °C.
    rho_s, _ = thermo_db.condensed_density("sucrose", 20.0)
    assert rho_s == pytest.approx(1599.1 - 0.31046 * 20.0, rel=1e-12)
    # Cada entrada del archivo dice su fuente y su estado.
    path = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "data", "condensed_density.json")
    tabla = json.load(open(path, encoding="utf-8"))
    for k, v in tabla.items():
        if k.startswith("_"):
            continue
        assert v.get("source") and v.get("status"), k
    # El agua sigue saliendo de thermo_db.
    assert thermo_db.condensed_density("water", 25.0)[1] == "thermo_db"


def test_densidad_de_suspension_con_caliza_contra_calculo_a_mano():
    import pressure_drop
    T_C = 25.0
    rho_w, _ = thermo_db.condensed_density("water", T_C)
    rho = pressure_drop._density_kg_m3({"water": 0.85, "limestone": 0.15},
                                       T_C + 273.15)
    assert rho == pytest.approx(1.0 / (0.85 / rho_w + 0.15 / 2710.0),
                                rel=1e-12)
    # Antes la caliza se omitía y daba la ρ del agua.
    assert rho > rho_w * 1.08
    assert thermo_db.property_gaps() == []


def test_aviso_cuando_no_hay_densidad():
    import pressure_drop
    # Crudo pseudo sin Tc/Pc ni entrada en condensed_density.json: antes,
    # 800 kg/m³ en silencio; ahora el mismo supuesto, pero con aviso.
    rho = pressure_drop._density_kg_m3({"crude_oil": 1.0}, 593.15)
    assert rho == pressure_drop.RHO_SIN_DATO == 800.0
    assert [(p, n) for p, n, _ in thermo_db.property_gaps()] == [
        ("ρ", "crude_oil")]
    avisos = F._property_gap_warnings(thermo_db)
    assert "densidad líquida" in avisos[0] and "condensed_density" in avisos[0]
    assert "supuesto de 800 kg/m³" in avisos[0]

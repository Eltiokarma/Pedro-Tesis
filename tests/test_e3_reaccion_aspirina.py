"""E3 — R036, la acetilación del ácido salicílico, por conversión declarada.

C7H6O3(s) + C4H6O3(l) → C9H8O4(s) + C2H4O2(l),  ΔH_rxn = -29,0 kJ/mol

El ΔH no se deriva de Capa 3 al vuelo: `ComponentThermo` no guarda entalpía de
formación de sólidos y dos de las cuatro especies lo son. Se calculó por Hess al
escribir la entrada, con tres ΔHf° publicados del NIST y uno derivado del calor
de hidrólisis de Nelander 1964. La cadena está en
`docs/E1_COMPONENTES_ASPIRINA.md` y estas pruebas la rehacen.

La reacción va en modo `stoich`, no en `batch`: el motor exige cinética Arrhenius
para el lote, no hay ninguna cinética en fase líquida validada en el repo, y no
se encontró ley de velocidad publicada para esta acetilación.
"""
import math

import pytest

import reactions_db as rdb
import thermo_db as tdb


# ── La reacción existe y dice lo que tiene que decir ─────────────────

def test_r036_existe_y_es_la_acetilacion():
    r = rdb.get("R036")
    assert r is not None
    assert "cetila" in r.name and "aspirina" in r.name.lower()
    stoich = {s.formula: s.nu for s in r.stoich}
    assert stoich == {"C7H6O3": -1, "C4H6O3": -1, "C9H8O4": 1, "C2H4O2": 1}
    assert r.delta_nu == 0
    assert r.category == "acilación"


def test_las_fases_distinguen_los_dos_solidos():
    """Los dos ácidos son sólidos y los dos acetilos líquidos: de ahí sale que
    el ΔH no se pueda derivar de Capa 3."""
    fases = {s.formula: s.phase for s in rdb.get("R036").stoich}
    assert fases == {"C7H6O3": "s", "C4H6O3": "l", "C9H8O4": "s", "C2H4O2": "l"}


def test_marcada_irreversible_y_sin_cinetica():
    """Irreversible para que el motor use conversión declarada, y sin cinética
    porque no la hay: esas dos juntas obligan al modo `stoich`."""
    r = rdb.get("R036")
    assert r.irreversible is True
    assert r.kinetics_available is False


def test_marcada_como_no_derivable_de_capa3():
    """Es la verdad del motor: no puede recomprobar este ΔH solo."""
    assert rdb.get("R036").derivable_capa3 is False


def test_rango_de_temperatura_acaba_antes_de_que_el_producto_se_destruya():
    """373 K: la aspirina funde a 135 °C y se descompone hacia 140."""
    r = rdb.get("R036")
    assert r.T_min_K == 298.0
    assert r.T_max_K == 373.0
    assert r.T_max_K < 135.0 + 273.15


def test_find_by_species_encuentra_la_reaccion():
    for especie in ("salicylic_acid", "acetylsalicylic_acid",
                    "acetic_anhydride", "acetic_acid"):
        ids = [x.id for x in rdb.find_by_species(especie)]
        assert "R036" in ids, especie


def test_las_cuatro_formulas_mapean_en_los_dos_sentidos():
    """Lo que dejó listo E1: sin esto el reactor no resuelve."""
    assert rdb.thermo_name("C7H6O3") == "salicylic_acid"
    assert rdb.thermo_name("C9H8O4") == "acetylsalicylic_acid"
    assert rdb.thermo_name("C4H6O3") == "acetic_anhydride"
    assert rdb.thermo_name("C2H4O2") == "acetic_acid"
    assert rdb.formula_for("salicylic_acid") == "C7H6O3"
    assert rdb.formula_for("acetylsalicylic_acid") == "C9H8O4"


# ── El ΔH declarado y su cadena ──────────────────────────────────────

def test_dh_declarada_es_la_del_ciclo_de_hess():
    """Las cuatro entalpías de formación, tres publicadas y una derivada."""
    dh_salicilico_sol = -592.1    # Sabbah y Le 1993, vía NIST
    dh_acetico_liq = -483.52      # Steele y Chirico 1997, vía NIST
    dh_anhidrido_liq = tdb.get("acetic_anhydride").dh_f_liq_kJ_mol
    dh_asa_sol = -762.59          # derivado en E1 del calor de hidrólisis

    assert dh_anhidrido_liq == pytest.approx(-625.0, abs=1e-9)
    hess = (dh_asa_sol + dh_acetico_liq) - (dh_salicilico_sol + dh_anhidrido_liq)
    assert hess == pytest.approx(-29.01, abs=0.05)

    declarada = rdb.get("R036").dh_rxn_298_kJ_mol
    assert declarada == pytest.approx(-29.0, abs=0.01)
    assert declarada == pytest.approx(hess, abs=0.05)


def test_la_reaccion_es_exotermica_en_todo_su_rango():
    """El signo es lo firme del cálculo, y concuerda con el límite industrial
    de no pasar de 90 °C en el reactor."""
    for T in (298.15, 333.15, 363.15, 373.0):
        dh = rdb.dh_rxn_kJ_mol("R036", T)
        assert dh is not None and dh < 0, T


def test_la_correccion_de_kirchhoff_opera():
    """Con el Cp sólido que cargó E1, ΔH(T) se aparta de ΔH(298): si los
    sólidos no tuvieran Cp condensado, devolvería siempre -29,0."""
    dh298 = rdb.dh_rxn_kJ_mol("R036", 298.15)
    dh363 = rdb.dh_rxn_kJ_mol("R036", 363.15)
    assert dh298 == pytest.approx(-29.0, abs=0.05)
    assert not math.isclose(dh363, dh298, abs_tol=0.5)
    assert dh363 < 0


# ── El reactor resuelve por conversión declarada ─────────────────────

def _alimentacion(razon_molar=2.05):
    """La receta del manual de 5 g: 2,05 mol de anhídrido por mol de ácido."""
    m_s = 1.0 * tdb.get("salicylic_acid").mw
    m_a = razon_molar * tdb.get("acetic_anhydride").mw
    total = m_s + m_a
    return {"salicylic_acid": m_s / total, "acetic_anhydride": m_a / total}


def test_reactor_estequiometrico_conserva_masa_y_da_duty_exotermico():
    comp = _alimentacion()
    res = rdb.solve_stoichiometric_reactor(
        ["R036"], comp, inlet_mass_kg_s=10.0, T_K=363.15, P_bar=1.0,
        conversion=0.85)
    assert res is not None
    out = res["outlet_composition"]
    assert out.get("acetylsalicylic_acid", 0) > 0
    assert out.get("acetic_acid", 0) > 0
    assert res["outlet_mass_kg_s"] == pytest.approx(10.0, rel=1e-3)
    assert res["duty_kW"] < 0
    assert res["heat_of_reaction_kJ_per_kg"] < 0
    assert res["unmapped"] == []


def test_la_conversion_declarada_se_aplica_al_reactivo_limitante():
    """Con el anhídrido en exceso, el limitante es el ácido salicílico."""
    comp = _alimentacion()
    res = rdb.solve_stoichiometric_reactor(
        ["R036"], comp, inlet_mass_kg_s=10.0, T_K=363.15, conversion=0.85)
    consumido = 1 - res["outlet_composition"]["salicylic_acid"] / comp["salicylic_acid"]
    assert consumido == pytest.approx(0.85, abs=0.01)


@pytest.mark.parametrize("conversion", [0.0, 0.5, 0.85, 1.0])
def test_mas_conversion_es_mas_producto(conversion):
    comp = _alimentacion()
    res = rdb.solve_stoichiometric_reactor(
        ["R036"], comp, inlet_mass_kg_s=10.0, T_K=363.15, conversion=conversion)
    producto = res["outlet_composition"].get("acetylsalicylic_acid", 0.0)
    if conversion == 0.0:
        assert producto == pytest.approx(0.0, abs=1e-9)
    else:
        assert producto > 0
    assert res["outlet_mass_kg_s"] == pytest.approx(10.0, rel=1e-3)


def test_el_acido_acetico_que_sale_es_el_de_la_estequiometria():
    """Un mol de ácido acético por mol de aspirina. Es el subproducto que en
    el laboratorio va al desagüe y en planta paga una columna."""
    comp = _alimentacion()
    res = rdb.solve_stoichiometric_reactor(
        ["R036"], comp, inlet_mass_kg_s=10.0, T_K=363.15, conversion=1.0)
    out = res["outlet_composition"]
    n_asa = out["acetylsalicylic_acid"] * 10.0 / tdb.get("acetylsalicylic_acid").mw
    n_ac = out["acetic_acid"] * 10.0 / tdb.get("acetic_acid").mw
    assert n_ac == pytest.approx(n_asa, rel=1e-3)


def test_sin_salicilico_no_hay_reaccion():
    res = rdb.solve_stoichiometric_reactor(
        ["R036"], {"acetic_anhydride": 1.0}, inlet_mass_kg_s=10.0,
        T_K=363.15, conversion=0.85)
    assert res is not None
    assert res["outlet_composition"].get("acetylsalicylic_acid", 0.0) == pytest.approx(0.0, abs=1e-9)

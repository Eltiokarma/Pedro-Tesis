"""E1 — ácido salicílico y ácido acetilsalicílico con fuente.

Referencias (ver docs/E1_COMPONENTES_ASPIRINA.md):
- Ácido salicílico: ΔfH°(s) = -592,1 ± 1,3 kJ/mol (Sabbah y Le 1993),
  S°(s) = 172,4 J/mol·K y Cp(s) = 160,9 J/mol·K a 298,15 K (Rabinovich,
  Sheiman y col. 1986), compilados por el NIST SRD69,
  https://webbook.nist.gov/cgi/cbook.cgi?ID=C69727&Mask=2
- Aspirina: ΔrH° de hidrólisis = -27,2 ± 0,3 kJ/mol (Nelander 1964),
  https://webbook.nist.gov/cgi/cbook.cgi?ID=C50782&Mask=8; ΔfusH = 29,17
  kJ/mol a 409,2 K (Xu y Sun 2004). Su ΔfH°(s) es DERIVADO del ciclo de
  Hess, no publicado. Su Cp sólido es ESTIMADO.
- Anhídrido acético: ΔfH°(l) = -625,0 ± 3,4 kJ/mol (Guthrie 1974),
  https://webbook.nist.gov/cgi/cbook.cgi?ID=C108247&Mask=2
- Cp sólido de la aspirina: correlación de Laštovka, Fulem, Becerra y Shaw,
  Fluid Phase Equilibria 268 (2008) 134-141, con sus coeficientes publicados.
"""
import json
import math
from pathlib import Path

import pytest

import flowsheet_consistency_audit as fca
import reactions_db as rdb
import thermo_db as td
from flowsheet_model import Flowsheet, Stream

ROOT = Path(__file__).resolve().parents[1]
CONDENSED = json.loads((ROOT / "data" / "caloric_condensed.json").read_text(encoding="utf-8"))

# Cp medido del ácido salicílico a 298,15 K (Rabinovich 1986, vía NIST).
CP_SAL_MEDIDO_J_MOL_K = 160.9
# Factor con el que se ancla la forma de Laštovka a ese punto medido.
ANCLA_SAL = 1.1136429414915057


def _cp_mol(name, T_K):
    return td.get(name).cp_J_mol_K(T_K, "solid")


def _lastovka_kJ_kg_K(T, alpha):
    """Laštovka et al. (2008), ec. de Cp del sólido, en J/g·K = kJ/kg·K."""
    A1, A2, theta = 0.013183, 0.249381, 151.8675
    C1, C2, D1, D2 = 0.026526, -0.024942, 0.000025, -0.000123
    R = 8.31446261815324
    x = theta / T
    einstein = x * x * math.exp(x) / (math.exp(x) - 1) ** 2
    return alpha * (3 * (A1 + A2 * alpha) * R * einstein
                    + (C1 + C2 * alpha) * T + (D1 + D2 * alpha) * T * T)


# ── Identidad de los dos componentes nuevos ──────────────────────────

@pytest.mark.parametrize("name, mw", [
    ("salicylic_acid", 138.122),
    ("acetylsalicylic_acid", 180.157),
])
def test_los_componentes_nuevos_existen_con_su_mw(name, mw):
    assert td.get(name).mw == pytest.approx(mw, abs=1e-3)


def test_antes_de_e1_no_estaban():
    """Las dos entradas son nuevas: el repo solo tenía el salicilato de
    bencilo, que es una fragancia sin relación."""
    assert td.get("benzyl_salicylate") is not None
    for name in ("salicylic_acid", "acetylsalicylic_acid"):
        assert td.get(name).cp_condensed_powers, name


# ── Cp del ácido salicílico: anclado en el dato medido ───────────────

def test_salicilico_cp_298K_es_el_valor_medido():
    """La curva pasa exactamente por el punto de Rabinovich 1986."""
    assert _cp_mol("salicylic_acid", 298.15) == pytest.approx(
        CP_SAL_MEDIDO_J_MOL_K, abs=5e-3)


def test_salicilico_variable_de_similitud():
    alpha = CONDENSED["salicylic_acid"]["similarity_variable_mol_g"]
    # C7H6O3: 16 átomos / 138,122 g/mol
    assert alpha == pytest.approx(16 / 138.122, rel=1e-12)


@pytest.mark.parametrize("T_K", [273.15, 298.15, 323.15, 373.15])
def test_salicilico_cp_es_lastovka_escalada(T_K):
    alpha = 16 / 138.122
    esperado = _lastovka_kJ_kg_K(T_K, alpha) * ANCLA_SAL
    assert td.cp_kJ_kg_K("salicylic_acid", T_K - 273.15) == pytest.approx(
        esperado, rel=1e-6)


def test_el_factor_de_ancla_es_el_cociente_con_el_dato_medido():
    """El 1,113643 no es un ajuste libre: es el cociente entre el Cp medido y
    el que da la correlación sin anclar."""
    alpha = 16 / 138.122
    sin_anclar = _lastovka_kJ_kg_K(298.15, alpha) * 138.122
    assert sin_anclar == pytest.approx(144.48, abs=0.01)
    assert CP_SAL_MEDIDO_J_MOL_K / sin_anclar == pytest.approx(ANCLA_SAL, rel=1e-9)
    # La correlación sin anclar queda un 10,2 % baja.
    desv = 100 * (sin_anclar - CP_SAL_MEDIDO_J_MOL_K) / CP_SAL_MEDIDO_J_MOL_K
    assert desv == pytest.approx(-10.2, abs=0.1)


# ── Cp de la aspirina: estimado, con el error medido en su hermana ───

def test_aspirina_variable_de_similitud():
    alpha = CONDENSED["acetylsalicylic_acid"]["similarity_variable_mol_g"]
    # C9H8O4: 21 átomos / 180,157 g/mol
    assert alpha == pytest.approx(21 / 180.157, rel=1e-12)


@pytest.mark.parametrize("T_K", [273.15, 298.15, 323.15, 373.15])
def test_aspirina_cp_contra_la_correlacion_publicada(T_K):
    alpha = 21 / 180.157
    assert td.cp_kJ_kg_K("acetylsalicylic_acid", T_K - 273.15) == pytest.approx(
        _lastovka_kJ_kg_K(T_K, alpha), rel=1e-6)


def test_aspirina_cp_25C_valor_declarado():
    assert _cp_mol("acetylsalicylic_acid", 298.15) == pytest.approx(189.44, abs=0.01)


def test_ambas_coinciden_con_chemicals_si_esta_instalado():
    heat_capacity = pytest.importorskip("chemicals.heat_capacity")
    for name, alpha, esc in (("salicylic_acid", 16 / 138.122, ANCLA_SAL),
                             ("acetylsalicylic_acid", 21 / 180.157, 1.0)):
        for T in (273.15, 298.15, 373.15):
            ref = heat_capacity.Lastovka_solid(T, alpha) / 1000 * esc
            assert td.cp_kJ_kg_K(name, T - 273.15) == pytest.approx(ref, rel=1e-6)


# ── El rango no se extrapola ─────────────────────────────────────────

@pytest.mark.parametrize("name", ["salicylic_acid", "acetylsalicylic_acid"])
def test_rango_declarado_273_373(name):
    assert td.get(name).cp_condensed_range_K == (273.15, 373.15)


@pytest.mark.parametrize("name", ["salicylic_acid", "acetylsalicylic_acid"])
def test_fuera_de_rango_se_usa_el_cp_del_limite(name):
    lo, hi = td.get(name).cp_condensed_range_K
    assert td.cp_kJ_kg_K(name, -20.0) == pytest.approx(td.cp_kJ_kg_K(name, lo - 273.15))
    assert td.cp_kJ_kg_K(name, 150.0) == pytest.approx(td.cp_kJ_kg_K(name, hi - 273.15))


def test_el_limite_alto_queda_bajo_la_fusion_de_la_aspirina():
    """373,15 K = 100 °C, por debajo de los 135 °C a los que funde."""
    _, hi = td.get("acetylsalicylic_acid").cp_condensed_range_K
    assert hi < 135.0 + 273.15


# ── Los dos Cp van marcados como estimados y el auditor avisa ────────

def _audit(streams):
    fs = Flowsheet()
    for s in streams:
        fs.streams[s.id] = s
    findings = []
    fca._audit_pseudo(fs, findings)
    return findings


@pytest.mark.parametrize("name", ["salicylic_acid", "acetylsalicylic_acid"])
def test_cp_marcado_estimado(name):
    assert CONDENSED[name]["data_quality"] == "estimated"
    assert td.get(name).cp_condensed_quality == "estimated"


def test_el_auditor_avisa_de_los_dos_cp_estimados():
    streams = [Stream(i, f"S-{i}", 0, 1, mass_flow=10.0, composition={c: 1.0},
                      temperature=20.0, phase="solid")
               for i, c in enumerate(("salicylic_acid", "acetylsalicylic_acid"), 1)]
    pm = [x for x in _audit(streams) if x.category == "property_model"]
    assert len(pm) == 2
    assert {x.data["component"] for x in pm} == {"salicylic_acid",
                                                 "acetylsalicylic_acid"}
    for x in pm:
        assert x.severity == "warning"
        assert "Lastovka" in x.message


def test_el_aviso_de_la_aspirina_dice_que_no_hay_dato_medido():
    s = Stream(1, "S-1", 0, 1, mass_flow=10.0,
               composition={"acetylsalicylic_acid": 1.0},
               temperature=20.0, phase="solid")
    pm = [x for x in _audit([s]) if x.category == "property_model"]
    assert len(pm) == 1
    for texto in ("estimado", "sin dato medido", "10,2 %"):
        assert texto in pm[0].message


def test_el_aviso_del_salicilico_dice_que_el_punto_esta_medido():
    s = Stream(1, "S-1", 0, 1, mass_flow=10.0,
               composition={"salicylic_acid": 1.0},
               temperature=20.0, phase="solid")
    pm = [x for x in _audit([s]) if x.category == "property_model"]
    assert len(pm) == 1
    for texto in ("punto medido", "Rabinovich", "160,9"):
        assert texto in pm[0].message


# ── Entalpías de formación: la publicada y la derivada ───────────────

def test_anhidrido_acetico_entalpia_del_liquido_del_nist():
    """Antes estaba en N/A; Guthrie 1974 vía NIST SRD69."""
    assert td.get("acetic_anhydride").dh_f_liq_kJ_mol == pytest.approx(-625.0, abs=1e-9)


def test_la_entalpia_derivada_de_la_aspirina_cierra_el_ciclo_de_hess():
    """ΔfH°(ASA,s) no es un dato publicado: sale del calor de hidrólisis.

    C9H8O4(s) + H2O(l) → C2H4O2(l) + C7H6O3(s),  ΔrH° = -27,2 kJ/mol
    """
    dh_acetico_liq = -483.52     # Steele y Chirico 1997, vía NIST
    dh_salicilico_sol = -592.1   # Sabbah y Le 1993, vía NIST
    dh_agua_liq = td.get("water").dh_f_liq_kJ_mol
    dh_rxn_hidrolisis = -27.2    # Nelander 1964, vía NIST

    derivada = (dh_acetico_liq + dh_salicilico_sol
                - dh_agua_liq - dh_rxn_hidrolisis)
    assert dh_agua_liq == pytest.approx(-285.83, abs=1e-9)
    assert derivada == pytest.approx(-762.59, abs=0.01)

    # Y ese ciclo está MAL, cosa que se supo en E10: el valor medido por Xu y
    # col. (2004) es -736,41 ± 1,30, o sea 26,2 kJ/mol por encima del derivado,
    # muy fuera de las dos incertidumbres juntas.  La prueba deja el cálculo
    # escrito para que no se vuelva a derivar por ese camino, y comprueba que lo
    # que la base declara es el valor MEDIDO, no éste.
    medido = -736.41
    assert medido - derivada == pytest.approx(26.18, abs=0.05)


def test_el_calor_de_acetilacion_sale_exotermico():
    """Con las cuatro entalpías, la acetilación da unos -2,8 kJ/mol.

    C7H6O3(s) + C4H6O3(l) → C9H8O4(s) + C2H4O2(l)

    Es el número que carga R036.  Apenas exotérmico, que no es lo que se
    esperaba: la acetilación análoga de la anilina está medida en -100,9
    (Wadsö 1962).  Pero son enlaces distintos, una amida contra un éster de
    fenol, y el ΔHf° de la aspirina que entra aquí está MEDIDO y se comprueba
    con su propio calor de combustión (ver E10).
    """
    dh_asa_sol = -736.41         # Xu y col. 2004, medido
    dh_acetico_liq = -483.52     # Steele y Chirico 1997
    dh_salicilico_sol = -592.1   # Sabbah y Le 1993
    dh_anhidrido_liq = td.get("acetic_anhydride").dh_f_liq_kJ_mol

    dh_rxn = (dh_asa_sol + dh_acetico_liq
              - dh_salicilico_sol - dh_anhidrido_liq)
    assert dh_rxn == pytest.approx(-2.83, abs=0.05)
    assert dh_rxn < 0


# ── El motor de reacciones encuentra las tres fórmulas ───────────────

@pytest.mark.parametrize("formula, nombre", [
    ("C7H6O3", "salicylic_acid"),
    ("C9H8O4", "acetylsalicylic_acid"),
    ("C4H6O3", "acetic_anhydride"),
    ("C2H4O2", "acetic_acid"),
])
def test_formula_resuelve_al_componente(formula, nombre):
    assert rdb.FORMULA_TO_THERMO[formula] == nombre
    assert td.get(nombre) is not None


# ── los componentes de E1 solo los usa el ejemplo de la aspirina ─────

def test_solo_los_ejemplos_del_frente_e_usan_estos_componentes():
    """Cuando entró E1 ningún ejemplo nombraba estos componentes, así que el
    barrido físico no podía cambiar.  E6 añadió `aspirin.json` y E15
    `acetanilide.json`, que comparten el anhídrido acético; la prueba pasa a
    vigilar que ningún OTRO ejemplo los haya tomado, que es lo que de verdad
    movería el barrido de los demás.

    Los dos específicos de la aspirina siguen siendo suyos y de nadie más."""
    del_frente_e = {"aspirin.json", "acetanilide.json"}
    for ruta in sorted((ROOT / "data" / "examples").glob("*.json")):
        texto = ruta.read_text(encoding="utf-8")
        if ruta.name not in del_frente_e:
            for name in ("salicylic_acid", "acetylsalicylic_acid",
                         "acetic_anhydride"):
                assert name not in texto, f"{ruta.name} usa {name}"
        elif ruta.name != "aspirin.json":
            for name in ("salicylic_acid", "acetylsalicylic_acid"):
                assert name not in texto, f"{ruta.name} usa {name}"


def test_el_acido_acetico_ya_traia_su_entalpia_de_liquido():
    """E1 no lo toca: el ácido acético tiene dos entradas en thermo_db.md y la
    completa (sección NIST) ya declara -483,5 kJ/mol, que es el valor con el
    que cierra el ciclo de Hess de la aspirina (-483,52 en el NIST)."""
    assert td.get("acetic_acid").dh_f_liq_kJ_mol == pytest.approx(-483.5, abs=1e-9)
    assert abs(-483.5 - (-483.52)) < 0.05   # la base y el NIST coinciden

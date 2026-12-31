"""E13 — R037, la acetilación de la anilina, con el ΔH medido.

Lo que hace distinta a esta entrada es que su calor de reacción está **medido**
(Wadsö 1962, −100,9 ± 0,3 kJ/mol) y no derivado. Por Hess con las cuatro
entalpías de formación de la base salen −99,2: 1,7 de diferencia, que cabe en
las incertidumbres. La comprobación vale en las dos direcciones, así que estas
pruebas la fijan: si alguien mueve una de las cuatro entalpías, la diferencia se
abre y la prueba lo dice.

También fijan la lectura de la etiqueta de fase del NIST («liquid phase»), que
se refiere al medio de la calorimetría y no al producto. Lo que lo demuestra es
que la diferencia con el Hess del sólido es 1,7 y no una entalpía de fusión
entera. Después de E10, una etiqueta del NIST que no dice lo que parece decir es
algo que se escribe, no algo que se recuerda.
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import reactions_db as rdb
import thermo_db as tdb

ROOT = Path(__file__).resolve().parents[1]
BASE = (ROOT / "data" / "reactions_db.md").read_text(encoding="utf-8")
DOC = (ROOT / "docs" / "E13_REACCION_ACETANILIDA.md").read_text(encoding="utf-8")

MEDIDO = -100.9          # Wadsö 1962, vía NIST
HESS = -99.20            # desde las cuatro entalpías de la base
DFUS_ACETANILIDA = 21.4  # Chen, Tang y col. 2005


def _plano(t):
    return " ".join(" ".join(ln.lstrip().lstrip(">").strip()
                             for ln in t.splitlines()).split())


# ── el motor la lee ──────────────────────────────────────────────────

def test_el_motor_lee_r037():
    assert rdb.get("R037") is not None


def test_la_estequiometria_es_la_del_laboratorio():
    r = rdb.get("R037")
    esperado = {("C6H7N", "l"): -1, ("C4H6O3", "l"): -1,
                ("C8H9NO", "s"): +1, ("C2H4O2", "l"): +1}
    visto = {(e.formula, e.phase): e.nu for e in r.stoich}
    assert visto == esperado


def test_las_cuatro_especies_tienen_componente():
    """Hizo falta añadir los alias C6H7N y C8H9NO; sin ellos no hay Cp y la
    corrección de Kirchhoff no opera."""
    esperado = {"C6H7N": "aniline", "C4H6O3": "acetic_anhydride",
                "C8H9NO": "acetanilide", "C2H4O2": "acetic_acid"}
    for e in rdb.get("R037").stoich:
        assert e.thermo_name == esperado[e.formula], e.formula
        assert rdb.component_for_mass(e.thermo_name) is not None, e.formula


# ── el número cargado es el medido ───────────────────────────────────

def test_el_valor_cargado_es_el_medido_y_no_el_de_hess():
    declarado = rdb.get("R037").dh_rxn_298_kJ_mol
    assert declarado == pytest.approx(MEDIDO, abs=0.01)
    assert declarado != pytest.approx(HESS, abs=0.5)


def test_hess_desde_la_base_sigue_dando_lo_mismo():
    """Si alguien mueve una de las cuatro entalpías, esto se cae."""
    an = tdb.get("aniline").dh_f_liq_kJ_mol
    anh = tdb.get("acetic_anhydride").dh_f_liq_kJ_mol
    ac = tdb.get("acetic_acid").dh_f_liq_kJ_mol
    ace = -209.4                       # Johnson 1975, Capa 3 no la parsea
    hess = (ace + ac) - (an + anh)
    assert hess == pytest.approx(HESS, abs=0.05)


def test_la_diferencia_entre_medido_y_hess_cabe_en_la_incertidumbre():
    """1,7 kJ/mol, contra el ±3,4 que pone el anhídrido él solo."""
    diferencia = abs(HESS - MEDIDO)
    assert diferencia == pytest.approx(1.7, abs=0.05)
    assert diferencia < 3.4


def test_la_diferencia_no_es_una_entalpia_de_fusion():
    """Es lo que demuestra que el valor medido corresponde al producto sólido,
    pese a la etiqueta «liquid phase» del NIST."""
    diferencia = abs(HESS - MEDIDO)
    assert diferencia < DFUS_ACETANILIDA / 4


# ── cómo se comporta ─────────────────────────────────────────────────

def test_la_correccion_de_kirchhoff_opera():
    dh298 = rdb.dh_rxn_kJ_mol("R037", 298.15)
    dh373 = rdb.dh_rxn_kJ_mol("R037", 373.15)
    assert dh298 == pytest.approx(MEDIDO, abs=0.05)
    assert abs(dh373 - dh298) > 1.0


def test_sigue_exotermica_en_todo_el_rango():
    for T in (298.15, 333.15, 363.15, 373.15):
        assert rdb.dh_rxn_kJ_mol("R037", T) < 0, T


def test_esta_marcada_irreversible():
    assert rdb.get("R037").irreversible is True


def test_es_mucho_mas_exotermica_que_la_de_la_aspirina():
    """La diferencia es química, amida contra éster de fenol, y conviene que
    quede fijada: fue la que casi lleva a 'arreglar' R036 por analogía."""
    r036 = rdb.get("R036").dh_rxn_298_kJ_mol
    r037 = rdb.get("R037").dh_rxn_298_kJ_mol
    assert r037 < r036
    assert abs(r037) > 30 * abs(r036)


# ── lo que tiene que seguir escrito ──────────────────────────────────

def test_la_entrada_cita_a_quien_lo_midio():
    t = _plano(BASE)
    assert "Wadsö" in t or "Wadso" in t


def test_la_entrada_explica_la_etiqueta_de_fase():
    t = _plano(BASE)
    assert "liquid phase" in t
    assert "21,4" in t


def test_el_documento_explica_por_que_es_mas_exotermica():
    t = _plano(DOC).lower()
    assert "amida" in t and "éster" in t


def test_el_documento_dice_que_falta_la_solubilidad():
    t = _plano(DOC).lower()
    assert "solubilidad" in t and "e14" in t

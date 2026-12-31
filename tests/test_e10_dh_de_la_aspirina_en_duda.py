"""E10 — que el aviso sobre el ΔH de la aspirina no se pierda.

El ΔfH°(s) de la aspirina es **derivado** de una entrada de «heat of hydrolysis»
del NIST, y el signo de ese tipo de entrada está en duda: en la de la
acetanilida, el signo tabulado es el de la reacción inversa a como está escrita
la ecuación, y ahí hay una medición de la acetilación que lo demuestra. Para la
aspirina no hay árbitro, así que quedan abiertas dos lecturas, −762,6 con R036 en
−29,0 kJ/mol o −817,0 con R036 en −83,4.

El número no se movió. Lo que sí se hizo fue dejarlo marcado en los cuatro
sitios donde alguien se lo puede encontrar. Estas pruebas vigilan que ese aviso
siga ahí, con las dos lecturas, porque un aviso que se borra en una limpieza de
documentación es peor que no haberlo escrito: el número se queda y la advertencia
no.

También vigilan lo que **no** está en duda, porque es la otra mitad del mensaje:
la reacción es exotérmica en las dos lecturas y el ejemplo resuelve por
conversión declarada, así que el rendimiento no se toca.
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import reactions_db as rdb

ROOT = Path(__file__).resolve().parents[1]

DONDE = {
    "la entrada R036": ROOT / "data" / "reactions_db.md",
    "la base de componentes": ROOT / "data" / "thermo_db.md",
    "el documento de E1": ROOT / "docs" / "E1_COMPONENTES_ASPIRINA.md",
    "el documento de E6": ROOT / "docs" / "E6_EJEMPLO_ASPIRINA.md",
    "el documento de E10": ROOT / "docs" / "E10_SIGNO_DE_LAS_HIDROLISIS_DEL_NIST.md",
}


def _texto(clave):
    return DONDE[clave].read_text(encoding="utf-8")


def _texto_plano(clave):
    """El texto con los saltos de línea colapsados, para buscar frases que el
    ajuste de línea de Markdown puede haber partido en dos."""
    return " ".join(_texto(clave).split())


@pytest.mark.parametrize("clave", sorted(DONDE))
def test_el_sitio_existe(clave):
    assert DONDE[clave].is_file(), f"falta {DONDE[clave]}"


@pytest.mark.parametrize("clave", sorted(DONDE))
def test_cada_sitio_trae_las_dos_lecturas(clave):
    """Las dos cifras juntas, para que nadie tenga que buscar la otra."""
    texto = _texto(clave).replace("\u2212", "-")   # el menos tipográfico
    assert "-29,0" in texto or "-29.0" in texto, clave
    assert "-83,4" in texto or "-83.4" in texto, clave
    assert "-762,6" in texto or "-762.6" in texto, clave
    assert "-817,0" in texto or "-817.0" in texto, clave


@pytest.mark.parametrize("clave", sorted(DONDE))
def test_cada_sitio_dice_que_esta_en_duda(clave):
    texto = _texto(clave).lower()
    assert "duda" in texto or "cuestión" in texto, clave


@pytest.mark.parametrize("clave", sorted(DONDE))
def test_cada_sitio_nombra_a_la_acetanilida_como_la_evidencia(clave):
    assert "acetanilida" in _texto(clave).lower(), clave


@pytest.mark.parametrize("clave", sorted(DONDE))
def test_cada_sitio_aclara_que_el_rendimiento_no_cambia(clave):
    """La otra mitad del mensaje: que nadie crea que el ejemplo entero está en
    duda. La conversión es declarada, así que el ΔH solo mueve el duty."""
    texto = _texto_plano(clave).lower()
    assert "conversión declarada" in texto or "conversion declarada" in texto, clave


def test_el_que_zanja_el_asunto_esta_citado_con_su_doi():
    """Sin el DOI, el aviso no dice cómo salir de la duda."""
    doi = "10.1023/B:JTAN.0000028027.37960.8A"
    citas = [c for c in DONDE if doi in _texto(c)]
    assert citas, f"ningún sitio cita el DOI {doi}"


def test_el_documento_de_e10_trae_los_numeros_de_la_acetanilida():
    """Los tres que hacen el argumento: la acetilación medida, el ciclo de Hess
    que coincide con ella, y la hidrólisis tabulada que no."""
    texto = _texto("el documento de E10").replace("\u2212", "-")
    for numero in ("-100,9", "-98,90", "+42,73", "-42,0"):
        assert numero in texto, numero


# ── lo que el motor sigue leyendo, sin cambios ───────────────────────

def test_el_numero_cargado_no_se_movio():
    """E10 marca, no corrige: el motor sigue leyendo -29,0."""
    r = rdb.get("R036")
    assert r is not None
    assert r.dh_rxn_298_kJ_mol == pytest.approx(-29.0, abs=1e-9)


def test_la_reaccion_sigue_siendo_exotermica_en_las_dos_lecturas():
    """El signo no está en duda, solo la magnitud: por eso la marca de
    irreversible y el tope de 90 °C del manual se sostienen igual."""
    r = rdb.get("R036")
    assert r.dh_rxn_298_kJ_mol < 0
    assert -83.4 < 0            # la otra lectura, por si alguien la carga
    assert r.irreversible is True

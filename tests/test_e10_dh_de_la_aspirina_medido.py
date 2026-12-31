"""E10 — que no se vuelva a derivar el ΔfH° de la aspirina.

E1 derivó ΔfH°(C9H8O4, s) = −762,59 kJ/mol de una entrada de «heat of
hydrolysis» del NIST (Nelander 1964), por falta de un valor publicado. Está mal
por 26,2 kJ/mol: Xu y col. (2004) lo **midieron** con bomba calorimétrica,
−736,41 ± 1,30, y midieron también el calor de combustión, −3945,26 ± 2,63, que
es lo que zanja el asunto. Solo el valor medido lo reproduce; los dos caminos
derivados, con un signo de la hidrólisis y con el otro, quedan 23 y 77 kJ/mol
fuera.

Con eso **R036 pasó de −29,0 a −2,8 kJ/mol**, casi termoneutra.

Estas pruebas vigilan dos cosas. Una, que el valor cargado sea el medido y que
esté citado con su DOI en los cinco sitios donde alguien se lo puede encontrar,
porque un número sin fuente se vuelve a derivar. Dos, que siga escrito lo que
**no** cambió: la reacción sigue exotérmica, así que la marca de irreversible se
sostiene, y el ejemplo resuelve por conversión declarada, así que el rendimiento
no se movió, solo el duty del reactor.

También queda fijado el hallazgo que levantó la liebre, el del signo de esas
entradas del NIST en el caso de la acetanilida, porque vale por sí solo aunque
apuntara en la dirección equivocada.
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import reactions_db as rdb
import thermo_db as tdb

ROOT = Path(__file__).resolve().parents[1]

DONDE = {
    "la entrada R036": ROOT / "data" / "reactions_db.md",
    "la base de componentes": ROOT / "data" / "thermo_db.md",
    "el documento de E1": ROOT / "docs" / "E1_COMPONENTES_ASPIRINA.md",
    "el documento de E6": ROOT / "docs" / "E6_EJEMPLO_ASPIRINA.md",
    "el documento de E10": ROOT / "docs" / "E10_SIGNO_DE_LAS_HIDROLISIS_DEL_NIST.md",
}

DOI = "10.1023/B:JTAN.0000028027.37960.8A"


def _texto(clave):
    return DONDE[clave].read_text(encoding="utf-8")


def _texto_plano(clave):
    """El texto con los saltos de línea colapsados, para buscar frases que el
    ajuste de línea de Markdown puede haber partido en dos.  Quita también la
    marca de cita («> ») del principio de cada línea, que si no se cuela en
    medio de una frase partida."""
    lineas = [ln.lstrip().lstrip(">").strip()
              for ln in _texto(clave).splitlines()]
    return " ".join(" ".join(lineas).split())


# ── el valor medido, donde alguien lo pueda encontrar ────────────────

@pytest.mark.parametrize("clave", sorted(DONDE))
def test_el_sitio_existe(clave):
    assert DONDE[clave].is_file(), f"falta {DONDE[clave]}"


@pytest.mark.parametrize("clave", sorted(DONDE))
def test_cada_sitio_trae_el_valor_medido(clave):
    t = _texto_plano(clave)
    assert "736,41" in t or "736.41" in t, f"{clave} no trae el valor medido"


@pytest.mark.parametrize("clave", sorted(DONDE))
def test_cada_sitio_dice_que_el_valor_esta_medido(clave):
    t = _texto_plano(clave).lower()
    assert "medido" in t or "mide" in t or "midieron" in t, \
        f"{clave} no dice que el valor está medido"


@pytest.mark.parametrize("clave", sorted(DONDE))
def test_cada_sitio_deja_escrito_el_valor_derivado_que_se_reemplazo(clave):
    """El camino viejo se conserva a propósito: es lo que impide recorrerlo
    otra vez."""
    t = _texto_plano(clave)
    assert "762,6" in t or "762.6" in t or "762,59" in t, \
        f"{clave} no deja rastro del valor derivado que se reemplazó"


@pytest.mark.parametrize("clave", sorted(DONDE))
def test_cada_sitio_cita_el_trabajo_con_su_doi(clave):
    t = _texto_plano(clave).upper()
    assert DOI.upper() in t, f"{clave} no cita el DOI del trabajo que lo midió"


# ── lo que decide: el calor de combustión ────────────────────────────

@pytest.mark.parametrize("clave", sorted(DONDE))
def test_cada_sitio_trae_el_calor_de_combustion_que_lo_zanja(clave):
    t = _texto_plano(clave)
    assert "3945,26" in t or "3945.26" in t, \
        f"{clave} no trae el calor de combustión medido, que es lo que decide"


def test_el_calor_de_combustion_solo_cuadra_con_el_valor_medido():
    """La cuenta que descarta los dos caminos derivados.

    C9H8O4 + 9 O2 → 9 CO2 + 4 H2O, con ΔfH° de referencia del CO₂ gas y del
    agua líquida."""
    co2, agua = -393.51, -285.83
    medido_hc = -3945.26

    def hc_desde(hf):
        return 9 * co2 + 4 * agua - hf

    assert hc_desde(-736.41) == pytest.approx(medido_hc, abs=4.0)
    assert abs(hc_desde(-762.59) - medido_hc) > 20.0   # Nelander tal cual
    assert abs(hc_desde(-816.97) - medido_hc) > 70.0   # con el signo invertido


def test_la_hipotesis_del_signo_invertido_queda_marcada_como_falsa():
    """Se probó y era falsa, y eso tiene que quedar escrito: el valor medido
    está del otro lado, no del que señalaba la analogía con la acetanilida."""
    t = _texto_plano("el documento de E10").lower()
    assert "falsa" in t or "no es eso" in t or "equivocada" in t


# ── el hallazgo de la acetanilida, que vale por sí solo ──────────────

def test_el_documento_de_e10_trae_los_numeros_de_la_acetanilida():
    t = _texto_plano("el documento de E10")
    for n in ("100,9", "42,0", "209,4"):
        assert n in t, f"falta {n} en el documento de E10"


def test_el_documento_de_e10_deja_la_regla_escrita():
    t = _texto_plano("el documento de E10").lower()
    assert "árbitro" in t or "arbitro" in t


# ── lo que el motor lee, y lo que no cambió ──────────────────────────

def test_el_motor_lee_el_numero_nuevo():
    r = rdb.get("R036")
    assert r is not None
    assert r.dh_rxn_298_kJ_mol == pytest.approx(-2.8, abs=0.01)


def test_hess_con_el_valor_medido_da_el_numero_cargado():
    dh_acetico_liq = -483.52
    dh_salicilico_sol = -592.1
    dh_anhidrido_liq = tdb.get("acetic_anhydride").dh_f_liq_kJ_mol
    hess = ((-736.41 + dh_acetico_liq)
            - (dh_salicilico_sol + dh_anhidrido_liq))
    assert hess == pytest.approx(rdb.get("R036").dh_rxn_298_kJ_mol, abs=0.05)


def test_la_reaccion_sigue_exotermica_en_todo_el_rango():
    """Es lo que sostiene la marca de irreversible."""
    for T in (298.15, 333.15, 363.15, 373.0):
        dh = rdb.dh_rxn_kJ_mol("R036", T)
        assert dh is not None and dh < 0, T


def test_la_marca_de_irreversible_sigue_puesta():
    assert rdb.get("R036").irreversible is True


@pytest.mark.parametrize("clave", ("el documento de E1", "el documento de E6",
                                   "el documento de E10", "la entrada R036"))
def test_cada_sitio_aclara_que_el_rendimiento_no_cambia(clave):
    t = _texto_plano(clave).lower()
    assert "conversión declarada" in t, \
        f"{clave} no aclara que el ejemplo resuelve por conversión declarada"

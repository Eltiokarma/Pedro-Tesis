"""E9 — que un veredicto sin precios declarados no se lea como un juicio.

Once ejemplos del catálogo no declaran precio de producto. Su VPN es capex más
gastos con signo menos, así que decir INVIABLE ahí no juzga el proceso: hace que
la misma palabra signifique cosas distintas según el ejemplo, y eso confunde a
quien lee.

Pero no son todos iguales. Dos de los once (`reformer_whb` y `steam_turbine`)
tienen una utilidad con costo **negativo**, vapor exportado, así que sí hay un
flujo de valor real; lo que pasa es que está contabilizado como ahorro y no como
venta. Ahí el veredicto se mantiene, porque juzga ese ahorro, y el aviso dice de
qué se trata.

Estas pruebas fijan las dos reglas y, sobre todo, que el aviso **no** aparezca
en los 56 ejemplos que sí declaran precios: un aviso que sale siempre deja de
leerse.
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import export_examples as ex
ex._headless_mocks()

import examples_registry as reg
import simulate_engine as se

ROOT = Path(__file__).resolve().parents[1]

# Los que siguen sin ningún ingreso ni ahorro: el veredicto no juzga nada.
# `salt_crystal` salió de la lista al ponerle precio con fuente (USGS, E9);
# `acetanilide` entró con E15, y tampoco declara precios.
SIN_JUICIO = {
    "acetanilide", "agitated_blend", "aspirin", "axial_compressor",
    "cw_natural", "gas_expander", "lazo_vapor_lacteo", "nuclear", "rankine",
}
# Los dos que viven de un ahorro de utilidades.
DE_AHORRO = {"reformer_whb", "steam_turbine"}


def _econ(clave):
    fs = reg.load_example(clave)
    return se.simulate(fs.to_dict(), run_economics=True)["economics"]


# ── la regla, caso por caso ──────────────────────────────────────────

@pytest.mark.parametrize("clave", sorted(SIN_JUICIO))
def test_los_que_no_declaran_nada_pierden_el_veredicto(clave):
    e = _econ(clave)
    assert e["veredicto"] == se.SIN_JUICIO
    assert e["veredicto_aviso"], "tiene que decir por qué"
    assert "precio de producto" in e["veredicto_aviso"]


@pytest.mark.parametrize("clave", sorted(DE_AHORRO))
def test_los_de_ahorro_conservan_el_veredicto_pero_lo_explican(clave):
    """Ahí hay un flujo de valor real, así que el veredicto significa algo;
    lo que no puede quedar implícito es que se juzga un ahorro."""
    e = _econ(clave)
    assert e["veredicto"] in ("VIABLE", "INVIABLE")
    assert e["veredicto_aviso"]
    assert "ahorro" in e["veredicto_aviso"]
    assert "retrofit" in e["veredicto_aviso"]


def test_reformer_whb_era_el_caso_mas_confuso():
    """VIABLE con cero ingresos declarados: es el que mejor muestra el
    problema, y el que más necesita el aviso."""
    e = _econ("reformer_whb")
    assert e["opex_usd_yr"]["revenue"] == pytest.approx(0.0, abs=1e-9)
    assert e["veredicto"] == "VIABLE"
    assert e["NPV_usd"] > 0
    assert e["veredicto_aviso"]


# ── y que no se dispare donde no toca ────────────────────────────────

def test_el_aviso_no_sale_en_los_que_si_declaran_precios():
    """Un aviso que sale siempre deja de leerse."""
    con_aviso = set()
    for d in reg.list_examples():
        clave = d["clave"]
        if se._veredicto_con_aviso("X", _econ(clave)["opex_usd_yr"])[1]:
            con_aviso.add(clave)
    assert con_aviso == SIN_JUICIO | DE_AHORRO
    assert len(con_aviso) == 11


@pytest.mark.parametrize("clave", ["methanol", "gas_sweet", "sugar",
                                   "salt_crystal"])
def test_los_que_declaran_precio_siguen_igual(clave):
    e = _econ(clave)
    assert e["opex_usd_yr"]["revenue"] > 0
    assert e["veredicto"] in ("VIABLE", "INVIABLE")
    assert e["veredicto_aviso"] is None


# ── la función, sin pasar por el motor entero ────────────────────────

def test_sin_ingresos_ni_ahorro():
    v, a = se._veredicto_con_aviso("INVIABLE", {"revenue": 0.0, "cut": 10.0})
    assert v == se.SIN_JUICIO
    assert "no juzga el proceso" in a


def test_sin_ingresos_pero_con_ahorro():
    v, a = se._veredicto_con_aviso("VIABLE", {"revenue": 0.0, "cut": -5000.0})
    assert v == "VIABLE"
    assert "5,000" in a or "5000" in a


def test_con_ingresos_no_toca_nada():
    v, a = se._veredicto_con_aviso("VIABLE", {"revenue": 1.0, "cut": -5000.0})
    assert (v, a) == ("VIABLE", None)


def test_un_ahorro_de_redondeo_no_cuenta_como_ahorro():
    """Un céntimo negativo por redondeo no convierte un caso sin ingresos en
    un caso de ahorro."""
    v, _ = se._veredicto_con_aviso("INVIABLE", {"revenue": 0.0, "cut": -0.01})
    assert v == se.SIN_JUICIO


def test_aguanta_valores_que_no_son_numeros():
    v, a = se._veredicto_con_aviso("VIABLE", {"revenue": None, "cut": "x"})
    assert v == se.SIN_JUICIO and a

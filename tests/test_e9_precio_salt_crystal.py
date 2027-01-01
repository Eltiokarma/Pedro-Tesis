"""E9 — el primer precio con fuente: `salt_crystal`.

De los once ejemplos sin precio de producto, éste es el que tenía la fuente más
limpia: la sal es un mineral que el USGS publica todos los años, gratis y con
método. El `Mineral Commodity Summaries` de febrero de 2026 da el valor unitario
medio f.o.b. mina y planta por TIPO de sal, y este diagrama es inequívocamente
uno de ellos: evapora salmuera y cristaliza, o sea sal de evaporación al vacío.

Se toma la columna de 2024, que la ficha no marca como estimada, y no la de
2025, que sí. 2024 es además el año base con el que el motor escala los costos
de capital.

Lo que importa de estas pruebas no es el número, sino que el número sea el de la
categoría que corresponde. Usar los 152,87 USD/t de la sal solar o los 52,95 de
la sal de roca sería barato y estaría mal: son otros procesos.

Y lo segundo: que el veredicto, ahora que significa algo, diga lo que de verdad
pasa. `salt_crystal` es un diagrama de UN SOLO PASO que tira el licor madre con
el 26,4 % de sal y recupera el 7,7 % del cloruro que entra. No puede pagar su
propia salmuera. Lo que lo hace inviable es el diseño, no el precio.
"""
import json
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
JSON = json.loads((ROOT / "data" / "examples" / "salt_crystal.json")
                  .read_text(encoding="utf-8"))

# USGS, Mineral Commodity Summaries, capítulo Salt, febrero de 2026.  Valor
# unitario medio f.o.b. mina y planta, a granel, en perdigones y envasada,
# columna de 2024 (la ficha no la marca como estimada), en USD por tonelada
# métrica.  La columna de 2025, que sí lleva la «e», daría 260 y 11.
USGS_VACIO_Y_PAILA = 259.69
USGS_SALMUERA = 10.56
USGS_SOLAR = 152.87
USGS_ROCA = 52.95

# OJO CON LA BASE DE LA SALMUERA.  El Minerals Yearbook del USGS dice que «los
# datos de producción y consumo de salmuera representan sólo el contenido de sal
# anhidra y no el peso del agua», y la comprobación cuadra: en 2019, 135 millones
# de dólares entre 17,9 millones de toneladas dan 7,54 USD/t contra los 7,56 de
# su tabla de valor unitario.  O sea que los 10,56 son por tonelada de SAL
# CONTENIDA.  Esta corriente lleva salmuera al 26 %, así que su precio por
# tonelada de SALMUERA es el publicado por la fracción.  Cobrar 10,56 por
# tonelada de salmuera cobraría también el agua: 105 600 USD/año en vez de
# 27 456.
FRACCION_NACL = 0.26
PRECIO_POR_TM_DE_SALMUERA = USGS_SALMUERA * FRACCION_NACL   # 2,7456
SAL_CONTENIDA_TM_ANO = 10000.0 * FRACCION_NACL              # 2 600


@pytest.fixture(scope="module")
def econ():
    fs = reg.load_example("salt_crystal")
    return se.simulate(fs.to_dict(), run_economics=True)["economics"]


def _corriente(nombre):
    return next(s for s in JSON["streams"].values() if s["name"] == nombre)


# ── el precio, y que sea el de la categoría correcta ─────────────────

def test_el_producto_lleva_el_precio_de_la_sal_de_evaporacion():
    s = _corriente("S-salt")
    assert s["role"] == "product"
    assert s["price_usd_per_tm"] == pytest.approx(USGS_VACIO_Y_PAILA, abs=1e-9)


def test_la_salmuera_lleva_el_precio_de_la_salmuera():
    s = _corriente("S-brine")
    assert s["role"] == "feed"
    assert s["price_usd_per_tm"] == pytest.approx(PRECIO_POR_TM_DE_SALMUERA,
                                                  abs=1e-9)


def test_la_salmuera_no_lleva_el_precio_en_crudo():
    """Guardia: 10,56 es por tonelada de sal contenida.  Ponerlo tal cual en una
    corriente de salmuera cobraría también el agua, que es casi tres cuartas
    partes de la corriente."""
    s = _corriente("S-brine")
    assert s["price_usd_per_tm"] != pytest.approx(USGS_SALMUERA, abs=1e-9)
    assert s["price_usd_per_tm"] < USGS_SALMUERA


def test_no_se_uso_el_precio_de_otro_tipo_de_sal():
    """Sería barato y estaría mal: la solar y la de roca son otros procesos."""
    precio = _corriente("S-salt")["price_usd_per_tm"]
    assert precio != pytest.approx(USGS_SOLAR, abs=1e-9)
    assert precio != pytest.approx(USGS_ROCA, abs=1e-9)


def test_la_fuente_queda_escrita_en_el_propio_ejemplo():
    """Un precio sin fuente es lo que E9 vino a arreglar."""
    notas = " ".join(JSON["_model_notes"])
    assert "USGS" in notas
    assert "Mineral Commodity Summaries" in notas
    assert "2026" in notas


def test_ninguna_otra_corriente_quedo_con_precio():
    con_precio = [s["name"] for s in JSON["streams"].values()
                  if s["price_usd_per_tm"]]
    assert sorted(con_precio) == ["S-brine", "S-salt"]


# ── el veredicto ya dice algo ────────────────────────────────────────

def test_el_aviso_de_sin_precios_desaparecio(econ):
    assert econ["veredicto_aviso"] is None
    assert econ["veredicto"] in ("VIABLE", "INVIABLE")


def test_los_ingresos_y_la_materia_prima_salen_de_los_precios(econ):
    o = econ["opex_usd_yr"]
    assert o["revenue"] == pytest.approx(200.24 * USGS_VACIO_Y_PAILA, rel=0.01)
    assert o["crm"] == pytest.approx(SAL_CONTENIDA_TM_ANO * USGS_SALMUERA,
                                     rel=0.01)


def test_si_paga_su_materia_prima(econ):
    """Con la base buena, los ingresos SÍ cubren la salmuera: 52 000 USD/año
    contra 27 456.  Lo contrario, que se afirmó en el PR #278, era un artefacto
    de cobrar el agua."""
    o = econ["opex_usd_yr"]
    assert o["revenue"] > o["crm"]


def test_lo_que_lo_hunde_es_la_mano_de_obra(econ):
    """El margen bruto sobre la materia prima es positivo pero minúsculo, y la
    mano de obra se lo come varias veces: un diagrama que vende 52 000 USD/año
    de sal paga 700 000 de operadores.  El problema es el tamaño, y el tamaño
    viene del diseño de un solo paso."""
    o = econ["opex_usd_yr"]
    assert o["col"] > 10 * (o["revenue"] - o["crm"])
    assert o["col"] > o["cut"]
    assert econ["veredicto"] == "INVIABLE"


def test_la_culpa_es_del_diseno_de_un_solo_paso(econ):
    """Recupera el 7,7 % del cloruro que entra porque tira el licor madre.
    Con el precio bueno, el veredicto señala eso y no el mercado."""
    fs = reg.load_example("salt_crystal")
    st = {s.name: s for s in fs.streams.values()}
    entra = st["S-brine"].mass_flow * st["S-brine"].composition["sodium_chloride"]
    sale = st["S-salt"].mass_flow * st["S-salt"].composition["sodium_chloride"]
    assert sale / entra == pytest.approx(0.077, abs=0.005)
    licor = st["S-mother"]
    assert licor.role == "waste"
    assert licor.composition["sodium_chloride"] > 0.25


def test_el_diagrama_fisico_no_se_movio():
    """Un precio no es una magnitud física: el golden no cambia."""
    golden = json.loads((ROOT / "data" / "examples" / "_golden.json")
                        .read_text(encoding="utf-8"))["salt_crystal"]
    assert golden["n_blocks"] == 4
    assert golden["n_streams"] == 7
    assert golden["sum_abs_mass_flow"] == pytest.approx(49285.714286, rel=1e-9)

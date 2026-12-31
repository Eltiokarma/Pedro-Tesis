"""E9 — el primer precio con fuente: `salt_crystal`.

De los once ejemplos sin precio de producto, éste es el que tenía la fuente más
limpia: la sal es un mineral que el USGS publica todos los años, gratis y con
método. El `Mineral Commodity Summaries` de febrero de 2026 da el valor unitario
medio f.o.b. planta para 2025 por TIPO de sal, y este diagrama es
inequívocamente uno de ellos: evapora salmuera y cristaliza, o sea sal de
evaporación al vacío.

Lo que importa de estas pruebas no es el número, sino que el número sea el de la
categoría que corresponde. Usar los 150 USD/t de la sal solar o los 54 de la sal
de roca sería barato y estaría mal: son otros procesos.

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

# USGS, Mineral Commodity Summaries, capítulo Salt, febrero de 2026.
# Valor unitario medio f.o.b. planta, 2025 estimado, en USD por tonelada métrica.
USGS_VACIO_Y_PAILA = 260.0
USGS_SALMUERA = 11.0
USGS_SOLAR = 150.0
USGS_ROCA = 54.0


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
    assert s["price_usd_per_tm"] == pytest.approx(USGS_SALMUERA, abs=1e-9)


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
    assert o["crm"] == pytest.approx(10000.0 * USGS_SALMUERA, rel=0.01)


def test_no_puede_pagar_ni_su_propia_salmuera(econ):
    """Es el hallazgo: los ingresos no cubren la materia prima, antes de
    contar utilidades ni mano de obra."""
    o = econ["opex_usd_yr"]
    assert o["revenue"] < o["crm"]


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

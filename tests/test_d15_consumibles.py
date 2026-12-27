"""D15: ningún costo declarado en ``opex_extras`` se pierde (PRE-03)."""
import json
import math
from pathlib import Path

import pandas as pd
import pytest

import examples_registry as er
import flowsheet_export as fexp
import simulate_engine as se
from flowsheet_model import Flowsheet

EJEMPLOS = Path(__file__).resolve().parents[1] / "data" / "examples"


def _json(clave):
    return json.loads((EJEMPLOS / f"{clave}.json").read_text(encoding="utf-8"))


def _con_fila(categoria, monto=1000.0):
    d = _json("mixer") if (EJEMPLOS / "mixer.json").exists() else _json("beer")
    d.setdefault("opex_extras", []).append({
        "name": "prueba", "flowrate": 1.0, "price_usd_per_unit": monto,
        "stream": categoria, "units": "tm", "time_basis": "year"})
    return d


def _categorias():
    """Las que ofrece el diálogo, leídas del código para no abrir Qt."""
    import ast
    fuente = (EJEMPLOS.parents[1] / "flowsheet_qt.py").read_text(encoding="utf-8")
    i = fuente.index("CATEGORIES = [", fuente.index("class OpexExtraRowDialog"))
    return ast.literal_eval(fuente[fuente.index("[", i):fuente.index("]", i) + 1])


@pytest.mark.parametrize("categoria", _categorias())
def test_cada_categoria_de_la_interfaz_llega_al_costo(categoria):
    con = se.simulate(_con_fila(categoria), run_economics=True)["economics"]
    sin = se.simulate(_con_fila(categoria, 0.0), run_economics=True)["economics"]
    costo = lambda e: sum(e["opex_usd_yr"][k] for k in ("crm", "cut", "cwt"))
    assert costo(con) - costo(sin) == pytest.approx(1000.0)
    assert con["NPV_usd"] < sin["NPV_usd"]


def test_los_consumibles_de_todos_los_ejemplos_se_suman():
    total, n = 0.0, 0
    for e in er.list_examples():
        fs = Flowsheet.from_dict(_json(e["clave"]))
        esperado = sum(x["flowrate"] * x["price_usd_per_unit"]
                       for x in fs.opex_extras if x["stream"] == "Consumables")
        assert fexp.categorize_opex(fs).get("consumibles", 0.0) == pytest.approx(esperado)
        total, n = total + esperado, n + bool(esperado)
    assert n == 26 and total > 2.5e6


def test_el_excel_y_simulate_clasifican_igual():
    fs = Flowsheet.from_dict(_json("sugar"))
    feeds = [s for s in fs.streams.values() if s.role == "feed"]
    prods = [s for s in fs.streams.values() if s.role == "product"]
    filas = pd.DataFrame(fexp._collect_pfd_opex_rows(fs, feeds, prods))
    filas.loc[len(filas)] = [math.nan] * filas.shape[1]     # fila vacía del Excel
    c = fexp.compute_turton_costing(fs, filas, None, None)
    o = fexp.categorize_opex(fs)
    for k in ("revenue", "crm", "cut", "cwt"):
        assert c[k] == pytest.approx(o[k])


def test_la_malla_de_hno3_se_repone_en_gramos_por_tonelada():
    """La fila tenía 25 t/año. Referencia: menos de 1 g de Pt por t de N a
    690 kPa (EP 0077121 B2, PDF p. 10)."""
    d = _json("hno3")
    fila = next(x for x in d["opex_extras"] if "Pt-Rh" in x["name"])
    nh3 = next(s for s in d["streams"].values() if s["name"] == "A1-NH3-liq")
    n_t = nh3["mass_flow"] * 14.007 / 17.031
    assert 0.5 < fila["flowrate"] * 1e6 / n_t <= 1.0


def test_water_treat_no_paga_desinfeccion():
    assert not [x for x in _json("water_treat")["opex_extras"]
                if "desinfecc" in x["name"]]

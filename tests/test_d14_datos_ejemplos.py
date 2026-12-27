"""D14: datos mal escritos que halló la auditoría de los ejemplos (D5).

Cada prueba comprueba la relación que el dato debe cumplir, no solo su valor.
Detalle y fuentes en ``docs/D14_DATOS_EJEMPLOS.md``.
"""
import json
from pathlib import Path

import pytest

import equipment_ports as ep
import examples_registry as er
import simulate_engine as se
from flowsheet_model import Flowsheet
import flowsheet_solver as fsv

EJEMPLOS = Path(__file__).resolve().parents[1] / "data" / "examples"


def _json(clave):
    return json.loads((EJEMPLOS / f"{clave}.json").read_text(encoding="utf-8"))


def _de(coleccion, nombre):
    return next(x for x in coleccion.values() if x["name"] == nombre)


def _fila(d, parte):
    return next(x for x in d["opex_extras"] if parte in x["name"])


def test_e103_de_industrial_tiene_un_area_que_corresponde_a_su_calor():
    """TAM-01: eran 31 583 kg/h de vapor escritos como m² (U = 1,2 W/m²·K)."""
    import equipment_sizing as es
    import stream_enthalpy as sent

    fs = Flowsheet.from_dict(_json("industrial"))
    fsv.solve(fs)
    b = next(b for b in fs.blocks.values() if b.name == "E-103")
    s = {x.name: x for x in fs.streams.values()}
    q_kw = sent.stream_enthalpy_kW(s["S-5"]) - sent.stream_enthalpy_kW(s["S-6"])
    u, lmtd, f = es._rigorous_lmtd_cross(fs, b, {"warnings": []})
    # El área está fijada: con el equilibrio de D18 pide 353 m², 6 % más.
    assert b.S == pytest.approx(q_kw * 1000 / (u * lmtd * f), rel=0.10)


def test_la_soda_de_chloralkali_se_cobra_por_su_contenido_seco():
    """PRE-06: 400 USD/t es precio de soda seca, no de solución al 32 %."""
    r = se.simulate(_json("chloralkali_hcl"))
    s = next(x for x in r["streams"] if x["name"] == "S-NaOH-32")
    precio = _de(_json("chloralkali_hcl")["streams"], "S-NaOH-32")["price_usd_per_tm"]
    assert precio / s["composition"]["sodium_hydroxide"] == pytest.approx(400, rel=0.01)


def test_ningun_ejemplo_compra_aire():
    """PRE-11: el aire atmosférico entra a 0 USD/t en todos los ejemplos."""
    caros = []
    for e in er.list_examples():
        for s in _json(e["clave"])["streams"].values():
            c = s.get("composition") or {}
            aire = c.get("nitrogen", 0) > 0.6 and c.get("oxygen", 0) > 0.15
            if s.get("role") == "feed" and aire and s.get("price_usd_per_tm"):
                caros.append((e["clave"], s["name"], s["price_usd_per_tm"]))
    assert caros == []


def test_penicillin_no_paga_aireacion():
    """PRE-24: el ejemplo compra el caldo ya fermentado."""
    assert not [x for x in _json("penicillin")["opex_extras"]
                if "ireaci" in x["name"]]


def test_la_celda_de_quimpac_paga_lo_que_consume():
    """COB-09: 174,5 kW todo el año, no un consumo por tonelada."""
    r = se.simulate(_json("quimpac"))
    kw = next(s for s in r["streams"] if s["name"] == "E-DC-electrolisis")["energy_kW"]
    fila = _fila(_json("quimpac"), "eléctrica celda")
    assert fila["flowrate"] == pytest.approx(kw * 8760, rel=1e-3)


@pytest.mark.parametrize("clave, corriente, minimo, maximo", [
    # DOE, Bandwidth Study… Seawater Desalination (2017), PDF p. 45, tabla 4-3
    ("desal", "product", 1.0, 2.0),
    # DOE, Energy-Water Nexus (2014), PDF p. 7: 1 000–2 500 kWh/Mgal
    ("water_treat", "feed", 0.26, 0.67),
])
def test_electricidad_por_metro_cubico_dentro_de_la_referencia(
        clave, corriente, minimo, maximo):
    """COB-11: eran 171 y 80 kWh/m³."""
    r = se.simulate(_json(clave))
    agua = sum(s["mass_flow"] for s in r["streams"] if s["role"] == corriente)
    fila = next(x for x in _json(clave)["opex_extras"] if "lectric" in x["name"].replace("é", "e"))
    assert minimo <= fila["flowrate"] / agua <= maximo


def test_smr_no_compra_vapor_mas_barato_que_el_que_vende():
    """COB-15: el vapor de 25 bar no puede valer menos que el de 11 barg."""
    s = _de(_json("smr_eq")["streams"], "S-vapor")
    assert s["price_usd_per_tm"] >= ep.UTILITIES["steam_MP"]["price"]


def test_la_caida_declarada_por_las_turbinas_cabe_en_su_entrada():
    """ALI-29: `nuclear` declaraba −69,9 bar con la entrada a 60 bar."""
    malas = []
    for e in er.list_examples():
        d = _json(e["clave"])
        turbinas = [b for b in d["blocks"].values()
                    if "urbine" in b["eq_type"] and b.get("delta_p_bar")]
        if not turbinas:
            continue
        fs = Flowsheet.from_dict(d)
        fsv.solve(fs)               # las presiones del JSON son previas a resolver
        for t in turbinas:
            b = next(x for x in fs.blocks.values() if x.name == t["name"])
            p = max(s.pressure_bar for s in fs.streams.values() if s.dst == b.id)
            if p + t["delta_p_bar"] < 0:
                malas.append((e["clave"], b.name, p, t["delta_p_bar"]))
    assert malas == []

"""OPEX doble entre opex_extras y los servicios calculados desde los duties
(auditoría 3, hallazgo 5).

Criterio (flowsheet_export, «Conciliación opex_extras»): un servicio cuyo
consumidor está dibujado lo cobra el solver desde el duty.  Un extra de
«Utilities» que declara ese mismo servicio con "utility" se omite del OPEX
con aviso; uno que solo lo sugiere por el nombre se informa (info); uno que
declara "complementa_duties" cubre un consumidor no dibujado y se cobra.
"""
import copy
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import examples_registry as reg  # noqa: E402
import flowsheet_export as fx  # noqa: E402
import flowsheet_solver as fsv  # noqa: E402
from flowsheet_consistency_audit import audit_flowsheet  # noqa: E402


def _solved(key):
    fs = reg.load_example(key)
    fsv.solve(fs)
    return fs


def _extra(name, flow, price, **kw):
    ex = {"name": name, "flowrate": flow, "price_usd_per_unit": price,
          "stream": "Utilities", "time_basis": "year", "units": "tm"}
    ex.update(kw)
    return ex


@pytest.fixture(scope="module")
def ethylene():
    return _solved("ethylene_crk")


def _cut(fs):
    return fx.categorize_opex(fs)["cut"]


def _findings(fs):
    return [f for f in audit_flowsheet(fs).findings
            if f.category == "opex_overlap"]


def test_ejemplos_corregidos_ya_no_cobran_el_horno_dos_veces(ethylene):
    # el ejemplo dejó de declarar «Gas natural (horno F-101)»: el gas del
    # horno lo cobra solo el duty de F-101 y R-101.
    assert ethylene.opex_extras == []
    rows = fx._collect_pfd_opex_rows(ethylene, [], [])
    fuel = [r for r in rows if "Fuel gas" in r["variable operating costs"]]
    assert len(fuel) == 1 and "(PFD-util" in fuel[0]["variable operating costs"]


def test_extra_declarado_que_repite_un_servicio_se_omite_con_aviso(ethylene):
    fs = copy.deepcopy(ethylene)
    base = _cut(fs)
    fs.opex_extras = [_extra("Gas del horno", 240.0, 180.0,
                             utility="fuel_gas")]
    assert _cut(fs) == pytest.approx(base)          # no se suma
    f = _findings(fs)
    assert len(f) == 1 and f[0].severity == "warning"
    assert "omitido" in f[0].message and "F-101" in f[0].message
    # la familia agrupa niveles: un extra «steam_MP» choca con el vapor HP
    # que paga E-101
    fs.opex_extras = [_extra("Vapor", 10.0, 25.0, utility="steam_MP")]
    assert _cut(fs) == pytest.approx(base)


def test_extra_inferido_por_nombre_se_cobra_y_se_informa(ethylene):
    fs = copy.deepcopy(ethylene)
    base = _cut(fs)
    fs.opex_extras = [_extra("Gas natural (horno F-101)", 240.0, 180.0)]
    assert _cut(fs) == pytest.approx(base + 240.0 * 180.0)
    f = _findings(fs)
    assert len(f) == 1 and f[0].severity == "info"


def test_complementa_duties_se_cobra_sin_hallazgo(ethylene):
    fs = copy.deepcopy(ethylene)
    base = _cut(fs)
    fs.opex_extras = [_extra("Energía eléctrica (iluminación)", 1000.0, 0.08,
                             complementa_duties="iluminación, no dibujada")]
    assert _cut(fs) == pytest.approx(base + 80.0)
    assert _findings(fs) == []


def test_servicio_que_el_solver_no_calcula_no_se_toca(ethylene):
    fs = copy.deepcopy(ethylene)
    base = _cut(fs)
    # refrigeración: ningún bloque de ethylene_crk la paga desde su duty
    fs.opex_extras = [_extra("Refrigerante", 10.0, 8.0,
                             utility="refrigeration"),
                      _extra("Catalizador", 1.0, 1000.0,
                             stream="Consumables", utility="fuel_gas")]
    assert _cut(fs) == pytest.approx(base + 80.0)
    assert _findings(fs) == []


def test_inferencia_de_familia():
    u = fx.opex_extra_utility
    assert u(_extra("Vapor MP (reboiler)", 1, 12)) == ("steam", False)
    assert u(_extra("Agua de enfriamiento (condensador)", 1, .05)) \
        == ("cooling_water", False)
    assert u(_extra("Energía eléctrica (compresores)", 1, .08)) \
        == ("electricity", False)
    assert u(_extra("Vapor AP recuperado (crédito WHB)", 1, -25)) \
        == ("steam_export", False)
    assert u(_extra("Tratamiento agua refrigeración", 1, 1)) == (None, False)
    assert u(_extra("x", 1, 1, utility="steam_HP")) == ("steam", True)


# Extras de los 66 ejemplos que el nombre señala como posible doble cobro y
# que quedan para Karma (ROADMAP §8): no se borran por inferencia.  rankine
# espera a #194, que toca su caldera.
PENDIENTES = {
    ("talara", "Energía eléctrica (cogen + red)"),
    ("talara", "Vapor proceso (cogen 606 t/h)"),
    ("leche_gloria", "Vapor de servicio (calderas)"),
    ("leche_gloria", "Energía eléctrica (homog + bombas + frío)"),
    ("desal", "Vapor proceso (calderas + economía multi-efecto)"),
    ("cement", "Combustible horno (coque + biomasa)"),
    ("rankine", "Agua de enfriamiento (condensador)"),
}


def test_barrido_de_los_66_ejemplos():
    """Ningún ejemplo declara un extra que se omita, y los que el nombre
    señala son exactamente los pendientes conocidos."""
    items = reg.list_examples()
    assert len(items) == 66
    found = set()
    for item in items:
        fs = reg.load_example(item["clave"])
        if not any(fx.opex_extra_utility(ex)[0] for ex in fs.opex_extras):
            continue          # sin extras de servicio: nada que conciliar
        fsv.solve(fs)
        for o in fx.opex_extra_overlaps(fs):
            assert not o["declared"], (item["clave"], o)
            found.add((item["clave"], o["name"]))
    assert found == PENDIENTES

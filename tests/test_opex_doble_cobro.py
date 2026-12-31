"""OPEX doble entre opex_extras y los servicios calculados desde los duties
(auditoría 3, hallazgo 5).

Criterio (flowsheet_export, «Conciliación opex_extras»): un servicio cuyo
consumidor está dibujado lo cobra el solver desde el duty.  Un extra de
«Utilities» que declara ese servicio con "utility" y su "consumidor", y cuyo
consumidor el solver cobra de verdad con ese servicio, se omite del OPEX con
aviso; si el consumidor no está cobrado (o no se declara), se cobra y se
informa (info), igual que si el servicio solo se infiere del nombre; uno que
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
                             utility="fuel_gas", consumidor="F-101")]
    assert _cut(fs) == pytest.approx(base)          # no se suma
    f = _findings(fs)
    assert len(f) == 1 and f[0].severity == "warning"
    assert "omitido" in f[0].message and "F-101" in f[0].message
    # la familia agrupa niveles: un extra «steam_MP» choca con el vapor LP
    # que paga el rehervidor T-101 (desde D13, E-101 calienta sobre la T_sat
    # de todo nivel de vapor y paga fuel_gas)
    fs.opex_extras = [_extra("Vapor", 10.0, 25.0, utility="steam_MP",
                             consumidor=["T-101"])]
    assert _cut(fs) == pytest.approx(base)


def test_extra_declarado_sin_consumidor_cobrado_no_se_omite(ethylene):
    fs = copy.deepcopy(ethylene)
    base = _cut(fs)
    # sin "consumidor": no se puede saber que repite → se cobra, info
    fs.opex_extras = [_extra("Gas", 240.0, 180.0, utility="fuel_gas")]
    assert _cut(fs) == pytest.approx(base + 240.0 * 180.0)
    f = _findings(fs)
    assert len(f) == 1 and f[0].severity == "info"
    # consumidor que el solver no cobra con vapor (E-103 paga agua):
    # se cobra aunque otros bloques sí paguen vapor
    fs.opex_extras = [_extra("Vapor", 10.0, 25.0, utility="steam_LP",
                             consumidor="E-103")]
    assert _cut(fs) == pytest.approx(base + 250.0)
    f = _findings(fs)
    assert len(f) == 1 and f[0].severity == "info" and "E-103" in f[0].message


def test_nombre_que_cita_un_bloque_no_cobrado_no_es_doble(ethylene):
    fs = copy.deepcopy(ethylene)
    # TK-102 no paga vapor: «Vapor (TK-102)» no repite nada
    fs.opex_extras = [_extra("Vapor de traceado (TK-102)", 10.0, 25.0)]
    assert _findings(fs) == []


def test_dist_eth_az_cobra_el_vapor_del_rehervidor_de_T101():
    """La torre T-101 (Tower sin column_active) no la cobra
    compute_utilities_from_duties: su rehervidor solo lo paga el extra.
    Con el extra quitado (versión anterior de este PR) el CUT lo perdía."""
    fs = _solved("dist_eth_az")
    t101 = next(b for b in fs.blocks.values() if b.name == "T-101")
    assert t101.duty > 50.0                       # 52,9 kW de rehervidor
    _rows, summary = fx.compute_utilities_from_duties(fs)
    assert "T-101" not in {e[0] for e in summary}
    rows = fx._collect_pfd_opex_rows(fs, [], [])
    names = [r["variable operating costs"] for r in rows]
    assert "Vapor MP (reboiler) (PFD)" in names
    reb = next(r for r in rows
               if r["variable operating costs"] == "Vapor MP (reboiler) (PFD)")
    # decisión de Karma (2026-12-27): 884 t/año de vapor MP, el duty de
    # T-101 (52,91 kW × 8760 h / (0,95 × Δh_IF97 a 12,013 bar a))
    assert reb["flowrate"] == pytest.approx(884.0)
    assert reb["price usd/units"] == pytest.approx(12.0)
    import equipment_ports as ep
    assert ep.utility_consumption("steam_MP", t101.duty) \
        == pytest.approx(884.0, abs=1.0)
    # aunque se le quite la marca y se declare como vapor de T-101, no se
    # omite: el solver no le cobra vapor a T-101
    fs.opex_extras[0].pop("complementa_duties")
    fs.opex_extras[0].update(utility="steam_MP", consumidor="T-101")
    assert not any(o["omit"] for o in fx.opex_extra_overlaps(fs))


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
    # ningún bloque de ethylene_crk genera electricidad (refrigeración ya no
    # sirve de muestra: la paga el condensador de T-101, D19.2)
    fs.opex_extras = [_extra("Generación", 10.0, 8.0,
                             utility="electricity_generated"),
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
# que quedan para Karma (ROADMAP §8): no se borran por inferencia.
PENDIENTES = {
    ("talara", "Energía eléctrica (cogen + red)"),
    ("talara", "Vapor proceso (cogen 606 t/h)"),
    ("leche_gloria", "Vapor de servicio (calderas)"),
    ("leche_gloria", "Energía eléctrica (homog + bombas + frío)"),
    ("desal", "Vapor proceso (calderas + economía multi-efecto)"),
    ("cement", "Combustible horno (coque + biomasa)"),
}


def test_barrido_de_todos_los_ejemplos():
    """Ningún ejemplo declara un extra que se omita, y los que el nombre
    señala son exactamente los pendientes conocidos."""
    items = reg.list_examples()
    assert len(items) == 68   # E6 añadió `aspirin`; E15, `acetanilide`
    found = set()
    for item in items:
        fs = reg.load_example(item["clave"])
        if not any(fx.opex_extra_utility(ex)[0] for ex in fs.opex_extras):
            continue          # sin extras de servicio: nada que conciliar
        fsv.solve(fs)
        for o in fx.opex_extra_overlaps(fs):
            assert not o["omit"], (item["clave"], o)
            found.add((item["clave"], o["name"]))
    assert found == PENDIENTES

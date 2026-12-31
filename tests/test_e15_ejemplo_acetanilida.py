"""E15 — el laboratorio de la acetanilida, de punta a punta.

Lo que distingue a este ejemplo del de la aspirina es **de dónde sale la
sobresaturación**. Aquí no hay cristalización por enfriamiento: la acetanilida
apenas se disuelve en agua (0,005429 kg por kg a 25 °C), así que la reacción
fabrica mucha más de la que el medio puede sostener y el sólido precipita por
dilución. Por eso el bloque declara la solubilidad como **escalar** y el ejemplo
no necesita la curva S(T), que sigue sin conseguirse (E14).

Esa es la decisión que estas pruebas vigilan, junto con el escalar mismo: sale
de 0,54 g por 100 g de disolución saturada (Holleman y Antusch 1894, compilado
en Seidell 1919), no de un número puesto a mano.

Encadena E12 (los componentes), E13 (la reacción R037), E7 (la torta del
cristalizador), E4 (el lavado) y E5 (el tope del secador).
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
import flowsheet_solver as fsv
import reactions_db as rdb
import thermo_db as tdb

ROOT = Path(__file__).resolve().parents[1]
JSON = json.loads((ROOT / "data" / "examples" / "acetanilide.json")
                  .read_text(encoding="utf-8"))
DOC = (ROOT / "docs" / "E15_EJEMPLO_ACETANILIDA.md").read_text(encoding="utf-8")

# 0,54 g por 100 g de DISOLUCION saturada → kg por kg de AGUA
SOL_25C = 0.54 / (100.0 - 0.54)
MW_ANI, MW_ACE = 93.13, 135.16


@pytest.fixture(scope="module")
def resuelto():
    fs = reg.load_example("acetanilide")
    res = fsv.solve(fs)
    return fs, res, {s.name: s for s in fs.streams.values()}


# ── el ejemplo existe y resuelve ─────────────────────────────────────

def test_el_registry_lo_carga():
    assert any(d["clave"] == "acetanilide" for d in reg.list_examples())


def test_resuelve_sin_error_de_masa(resuelto):
    _, res, _ = resuelto
    assert res.overall_status in ("ok", "warning")
    assert not res.mass_balance_errors


def test_no_deja_avisos_del_auditor_mas_alla_de_los_honestos(resuelto):
    """El Cp sólido de la acetanilida está marcado como estimado, así que
    `property_model` tiene que estar; lo demás, no."""
    _, res, _ = resuelto
    assert not res.awareness_warnings
    r = res.audit_report
    for cat in ("component_balance", "phase", "pseudo"):
        malos = [f for f in r.by_category(cat)
                 if f.severity in ("warning", "error")]
        assert not malos, f"{cat}: {[f.message[:60] for f in malos[:2]]}"
    assert not list(r.by_category("redundant_lock"))


def test_ocho_bloques_y_quince_corrientes():
    assert len(JSON["blocks"]) == 8
    assert len(JSON["streams"]) == 15


# ── la decisión de diseño: dilución, no enfriamiento ─────────────────

def test_el_cristalizador_declara_la_solubilidad_como_escalar():
    """Es lo que hace que el ejemplo no dependa de la curva S(T)."""
    cr = next(b for b in JSON["blocks"].values() if b["name"] == "CR-101")
    assert cr["crystallizer_solubility_kg_per_kg_solvent"] == \
        pytest.approx(SOL_25C, rel=1e-9)
    assert cr["crystallizer_solvent_component"] == "water"
    assert cr["solute_component"] == "acetanilide"


def test_el_escalar_sale_del_dato_publicado_y_no_de_la_mano():
    """0,54 g por 100 g de DISOLUCION saturada, no por 100 g de agua: la
    conversión es 0,54/(100 − 0,54)."""
    assert SOL_25C == pytest.approx(0.005429, abs=1e-6)
    # el error de leerlo como "por 100 g de agua" daría 0,0054, un 0,5 % menos
    assert SOL_25C != pytest.approx(0.0054, abs=1e-6)


def test_el_cristalizador_no_enfria_para_sobresaturar(resuelto):
    """La sobresaturación la crea la reacción, no el enfriamiento: en el crudo
    ya hay mucha más acetanilida que la que el agua puede sostener."""
    _, _, st = resuelto
    crudo = st["S-crudo"]
    agua = crudo.mass_flow * crudo.composition["water"]
    disuelta_max = SOL_25C * agua
    formada = crudo.mass_flow * crudo.composition["acetanilide"]
    assert formada > 50 * disuelta_max


def test_la_perdida_es_la_que_manda_el_escalar(resuelto):
    """Lo que se va con el licor madre es lo que el escalar dice que cabe
    disuelto en esa agua, no una recuperación inventada."""
    _, _, st = resuelto
    licor = st["S-licor-madre"]
    agua_licor = licor.mass_flow * licor.composition["water"]
    disuelta = licor.mass_flow * licor.composition["acetanilide"]
    assert disuelta / agua_licor == pytest.approx(SOL_25C, rel=0.02)


def test_el_filtro_no_inventa_perdidas():
    fl = next(b for b in JSON["blocks"].values() if b["name"] == "FL-101")
    assert fl["solids_recovery"] == 1.0
    assert fl["solid_components"] == ["acetanilide"]


# ── lo que sale ──────────────────────────────────────────────────────

def test_el_rendimiento_sobre_la_anilina(resuelto):
    """95 % de conversión por la recuperación del cristalizador."""
    _, _, st = resuelto
    p = st["S-acetanilida"]
    producido = p.mass_flow * p.composition["acetanilide"]
    teorico = 1000.0 / MW_ANI * MW_ACE
    assert producido / teorico == pytest.approx(0.9428, abs=0.002)


def test_la_pureza_del_producto(resuelto):
    _, _, st = resuelto
    p = st["S-acetanilida"]
    assert p.composition["acetanilide"] == pytest.approx(0.9918, abs=0.001)
    assert p.composition["water"] == pytest.approx(0.005, abs=1e-6)


def test_el_lavado_de_e4_desplaza_el_licor(resuelto):
    """El ácido acético cae de 6,5 % en la torta húmeda a 0,22 % en la
    escurrida: eso es el desplazamiento de E4, no una recuperación mágica."""
    _, _, st = resuelto
    humeda = st["S-torta-humeda"].composition["acetic_acid"]
    lavada = st["S-torta"].composition["acetic_acid"]
    assert humeda > 20 * lavada


def test_el_reactor_hay_que_enfriarlo(resuelto):
    """Es la diferencia de diseño con la aspirina: R037 es exotérmica de
    verdad (−100,9 kJ/mol), así que el duty es negativo."""
    fs, _, _ = resuelto
    r101 = next(b for b in fs.blocks.values() if b.name == "R-101")
    assert r101.duty < -5.0


def test_el_secador_queda_lejos_del_punto_de_fusion():
    """E5: 60 °C contra los 114,85 °C a los que funde, así que no avisa."""
    dr = next(b for b in JSON["blocks"].values() if b["name"] == "DR-101")
    assert dr["T_op_K"] == pytest.approx(333.15, abs=0.01)
    assert tdb.get("acetanilide").tm_c - (dr["T_op_K"] - 273.15) > 50.0


def test_usa_la_reaccion_de_e13():
    r = next(b for b in JSON["blocks"].values() if b["name"] == "R-101")
    assert r["reactions"] == ["R037"]
    assert r["reactor_mode"] == "stoich"
    assert r["reactor_conversion"] == 0.95
    assert rdb.get("R037") is not None


def test_todos_los_feeds_liquidos_entran_por_bomba():
    """El repo lo exige, y aquí los cuatro feeds son líquidos: la anilina
    funde a −6 °C, así que ninguno entra por faja."""
    bombas = [b for b in JSON["blocks"].values()
              if b["eq_type"] == "Pump — centrifugal"]
    assert len(bombas) == 4
    feeds = [s for s in JSON["streams"].values() if s["role"] == "feed"]
    assert len(feeds) == 4
    ids_bombas = {int(k) for k, b in JSON["blocks"].items()
                  if b["eq_type"] == "Pump — centrifugal"}
    for s in feeds:
        assert s["dst"] in ids_bombas, f"{s['name']} no entra por bomba"


# ── lo que el documento tiene que seguir diciendo ────────────────────

def test_el_documento_explica_que_no_es_por_enfriamiento():
    t = " ".join(DOC.split()).lower()
    assert "dilución" in t or "dilucion" in t
    assert "no es por enfriamiento" in t or "no por enfriamiento" in t


def test_el_documento_cita_las_tres_fuentes_del_escalar():
    t = " ".join(DOC.split())
    for quien in ("Holleman", "Seidell", "Rytting"):
        assert quien in t, f"falta {quien}"


def test_el_documento_dice_que_no_modela_la_hidrolisis_del_anhidrido():
    t = " ".join(DOC.split()).lower()
    assert "hidroliza" in t or "hidrólisis" in t

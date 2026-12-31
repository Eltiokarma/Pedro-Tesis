"""Frente E, tarea E6 — el ejemplo de la aspirina de punta a punta.

Seis bloques que encadenan todo lo que cargaron E1 a E5: la reacción R036 por
conversión declarada, la curva de solubilidad leída por el cristalizador, el
lavado de torta del filtro y el tope de temperatura del secador.

Lo que estas pruebas vigilan de verdad no es que el ejemplo «corra», sino tres
cosas que pueden romperse en silencio:

  1. Que el reparto del cristalizador lo fije la CURVA y no un escalar puesto a
     mano, y que el filtro no lo pise.  El motor trata como sólido todo el
     componente listado en `solid_components`, disuelto o no, así que la
     recuperación del filtro se derivó de la curva: si alguien la cambia por un
     número redondo, el filtro devuelve al producto la aspirina que la curva
     manda al licor madre y el rendimiento sube sin que nadie lo note.
  2. Que el lavado del filtro siga bajando la impureza de la torta.
  3. Que los avisos de `property_model` de E1 sigan saliendo.  Son correctos: el
     Cp sólido de la aspirina es estimado y su entalpía de formación derivada.
     Un ejemplo de la aspirina SIN esos avisos estaría mintiendo.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import examples_registry as reg
import flowsheet_solver as fsv
import thermo_db as td

CLAVE = "aspirin"


@pytest.fixture(scope="module")
def resuelto():
    fs = reg.load_example(CLAVE)
    res = fsv.solve(fs)
    return fs, res


def _por_nombre(fs):
    return {s.name: s for s in fs.streams.values()}


def _bloque(fs, nombre):
    for b in fs.blocks.values():
        if b.name == nombre:
            return b
    raise AssertionError(f"no está el bloque {nombre}")


# ── el ejemplo existe y está en el catálogo ──────────────────────────

def test_el_ejemplo_esta_en_el_manifest():
    claves = [e["clave"] for e in reg.list_examples()]
    assert CLAVE in claves
    meta = reg.get_metadata(CLAVE)
    assert meta["archivo"] == "aspirin.json"
    assert meta["categoria"] == "Química"


def test_tiene_el_tren_entero():
    """Seis bloques de proceso mas tres bombas de alimentacion.  Las bombas no
    son decoracion: el repo exige que todo feed liquido entre por un impulsor
    (`tests/test_examples_start.py`).  El acido salicilico es solido y va
    exento, por eso son tres y no cuatro."""
    fs = reg.load_example(CLAVE)
    assert len(fs.blocks) == 9
    nombres = sorted(b.name for b in fs.blocks.values())
    assert nombres == ["CR-101", "DR-101", "FL-101", "MX-101", "P-101",
                       "P-102", "P-103", "R-101", "TK-101"]


def test_todo_feed_liquido_entra_por_su_bomba():
    fs = reg.load_example(CLAVE)
    bombas = {b.id for b in fs.blocks.values() if b.eq_type.startswith("Pump")}
    assert len(bombas) == 3
    for s in fs.streams.values():
        if s.role == "feed" and s.phase == "liquid":
            assert s.dst in bombas, f"{s.name} no entra por una bomba"
            assert s.dst_port == "succion"


def test_cada_bloque_trae_el_modo_que_le_toca():
    fs = reg.load_example(CLAVE)
    assert _bloque(fs, "R-101").reactor_mode == "stoich"
    assert _bloque(fs, "R-101").reactions == ["R036"]
    assert _bloque(fs, "CR-101").crystallizer_active
    assert _bloque(fs, "FL-101").separator_active
    assert _bloque(fs, "DR-101").dryer_active


# ── resuelve, y cierra ───────────────────────────────────────────────

def test_resuelve_sin_errores_de_balance(resuelto):
    fs, res = resuelto
    assert res.success
    assert res.mass_balance_errors == []
    assert res.energy_balance_errors == []
    assert all(v == "ok" for v in res.block_status.values()), res.block_status


def test_el_auditor_no_tiene_nada_que_decir_salvo_los_datos_estimados(resuelto):
    """Cero avisos del auditor de conciencia y cero de consistencia que no sean
    `property_model`.  Los de `property_model` sí salen y tienen que salir."""
    fs, res = resuelto
    assert res.awareness_warnings == []
    otros = [w for w in res.consistency_warnings if "property_model" not in w]
    assert otros == [], otros


def test_los_avisos_de_dato_estimado_de_e1_siguen_saliendo(resuelto):
    """El Cp sólido de la aspirina es estimado y el del salicílico está anclado
    en un solo punto medido: el ejemplo tiene que arrastrar ese aviso."""
    fs, res = resuelto
    avisos = [w for w in res.consistency_warnings if "property_model" in w]
    assert avisos, "desaparecieron los avisos de Cp estimado"
    assert any("acetylsalicylic_acid" in w for w in avisos)
    assert any("Lastovka" in w or "Laštovka" in w for w in avisos)


# ── 1. el reparto lo manda la curva, y el filtro no lo pisa ──────────

def test_el_cristalizador_no_declara_escalar_y_lee_la_curva(resuelto):
    fs, _ = resuelto
    cr = _bloque(fs, "CR-101")
    assert cr.crystallizer_solubility_kg_per_kg_solvent is None, \
        "si declara el escalar deja de ejercitar la curva de E2"
    assert cr.crystallizer_solvent_component == "water"
    assert cr.solute_component == "acetylsalicylic_acid"
    assert cr.T_op_K > 0, "sin T_op_K el motor no puede evaluar la curva"


def test_la_curva_evaluada_a_la_t_del_cristalizador_esta_en_rango(resuelto):
    fs, _ = resuelto
    cr = _bloque(fs, "CR-101")
    s, registro, fuera = td.aqueous_solubility(
        "acetylsalicylic_acid", cr.T_op_K - 273.15, "water")
    assert s is not None
    assert not fuera, "el ejemplo no debe operar fuera del rango de la curva"
    assert registro["data_quality"] == "estimated"


def test_el_licor_madre_lleva_lo_que_dice_la_curva(resuelto):
    """Aspirina disuelta = S(T) por los kg de agua de la alimentación."""
    fs, _ = resuelto
    st = _por_nombre(fs)
    cr = _bloque(fs, "CR-101")
    s, _, _ = td.aqueous_solubility(
        "acetylsalicylic_acid", cr.T_op_K - 273.15, "water")
    alimentacion = st["S-templado"]
    agua = alimentacion.mass_flow * alimentacion.composition["water"]
    licor = st["S-licor-madre"]
    disuelta = licor.mass_flow * licor.composition["acetylsalicylic_acid"]
    assert disuelta == pytest.approx(s * agua, rel=1e-6)


def test_el_filtro_pierde_exactamente_lo_que_la_curva_dejo_disuelto(resuelto):
    """Ésta es la prueba que protege el ejemplo.

    `solids_recovery` no es un número redondo: se derivó de la curva para que el
    filtro reproduzca el reparto del cristalizador.  Si alguien lo cambia a 0,98
    o a 1,0, esta igualdad se rompe y el rendimiento deja de significar lo que
    dice el documento."""
    fs, _ = resuelto
    st = _por_nombre(fs)
    en_filtrado = (st["S-filtrado"].mass_flow
                   * st["S-filtrado"].composition["acetylsalicylic_acid"])
    disuelta = (st["S-licor-madre"].mass_flow
                * st["S-licor-madre"].composition["acetylsalicylic_acid"])
    assert en_filtrado == pytest.approx(disuelta, rel=1e-6)


def test_el_producto_lleva_los_cristales_que_conto_el_cristalizador(resuelto):
    fs, _ = resuelto
    st = _por_nombre(fs)
    cristales = (st["S-cristales"].mass_flow
                 * st["S-cristales"].composition["acetylsalicylic_acid"])
    producto = (st["S-aspirina"].mass_flow
                * st["S-aspirina"].composition["acetylsalicylic_acid"])
    assert producto == pytest.approx(cristales, rel=1e-6)


# ── 2. el lavado de torta de E4 hace algo ────────────────────────────

def test_el_filtro_declara_lavado_y_tiene_agua_conectada(resuelto):
    fs, _ = resuelto
    fl = _bloque(fs, "FL-101")
    assert 0 < fl.wash_efficiency <= 1
    lavado = [s for s in fs.streams.values()
              if s.dst == fl.id and s.dst_port == "util_in"]
    assert len(lavado) == 1, "el agua de lavado va al puerto util_in"
    assert lavado[0].composition == {"water": 1.0}


def test_el_lavado_deja_la_torta_casi_sin_impureza(resuelto):
    """El salicílico sin reaccionar y el ácido acético quedan por debajo del
    0,1 % en la torta, y al menos diez veces más diluidos que en el licor
    madre, que es lo que hace el desplazamiento de licor de E4."""
    fs, _ = resuelto
    st = _por_nombre(fs)
    torta = st["S-torta"].composition
    licor = st["S-licor-madre"].composition
    for impureza in ("salicylic_acid", "acetic_acid"):
        assert torta[impureza] < 1e-3, (impureza, torta[impureza])
        assert torta[impureza] < licor[impureza] / 10


def test_la_torta_sale_con_la_humedad_declarada(resuelto):
    fs, _ = resuelto
    st = _por_nombre(fs)
    fl = _bloque(fs, "FL-101")
    liquido = 1.0 - st["S-torta"].composition["acetylsalicylic_acid"]
    assert liquido == pytest.approx(fl.cake_moisture, rel=1e-6)


# ── 3. el secador de E5: humedad final y sin tocar la fusión ─────────

def test_el_secador_llega_a_la_humedad_final_declarada(resuelto):
    fs, _ = resuelto
    st = _por_nombre(fs)
    dr = _bloque(fs, "DR-101")
    assert st["S-aspirina"].composition["water"] == pytest.approx(
        dr.final_moisture, rel=1e-6)


def test_el_secador_trabaja_lejos_del_punto_de_fusion(resuelto):
    """125 °C es el umbral de E5 (135 de fusión menos 10 de margen)."""
    fs, res = resuelto
    dr = _bloque(fs, "DR-101")
    tm = td.get("acetylsalicylic_acid").tm_c
    assert tm == pytest.approx(135.0, abs=0.5)
    assert dr.T_op_K - 273.15 < tm - 10.0
    assert not [w for w in res.awareness_warnings if "funde" in w]


# ── el tanque de magma ───────────────────────────────────────────────

def test_el_tanque_de_magma_conserva_la_masa(resuelto):
    """TK-101 vuelve a juntar cristales y licor madre porque el bloque
    Crystallizer los descarga por puertos distintos."""
    fs, _ = resuelto
    st = _por_nombre(fs)
    entra = st["S-cristales"].mass_flow + st["S-licor-madre"].mass_flow
    assert st["S-magma"].mass_flow == pytest.approx(entra, rel=1e-9)


# ── la reacción de E3 ────────────────────────────────────────────────

def test_el_reactor_aplica_la_conversion_declarada_al_salicilico(resuelto):
    fs, _ = resuelto
    st = _por_nombre(fs)
    entra = st["S-salicilico"].mass_flow
    queda = st["S-crudo"].mass_flow * st["S-crudo"].composition["salicylic_acid"]
    conversion = 1.0 - queda / entra
    assert conversion == pytest.approx(_bloque(fs, "R-101").reactor_conversion,
                                       rel=1e-6)


def test_el_anhidrido_entra_en_exceso_como_manda_la_receta(resuelto):
    """2,05 moles de anhídrido por mol de salicílico, que es la receta del
    manual de laboratorio escalada."""
    fs, _ = resuelto
    st = _por_nombre(fs)
    n_sal = st["S-salicilico"].mass_flow / 138.122
    n_anh = st["S-anhidrido"].mass_flow / 102.089
    assert n_anh / n_sal == pytest.approx(2.05, rel=1e-3)


def test_el_rendimiento_global_es_el_producto_de_los_dos_pasos(resuelto):
    """94,06 % de lo teórico = 95 % de conversión por 99,01 % de cristalización.
    Es optimista frente al laboratorio real (60 a 75 %): el lavado desplaza licor
    pero no disuelve producto, y no se modela la hidrólisis de la aspirina."""
    fs, _ = resuelto
    st = _por_nombre(fs)
    teorico = st["S-salicilico"].mass_flow / 138.122 * 180.157
    producto = (st["S-aspirina"].mass_flow
                * st["S-aspirina"].composition["acetylsalicylic_acid"])
    assert producto / teorico == pytest.approx(0.9406, abs=5e-4)

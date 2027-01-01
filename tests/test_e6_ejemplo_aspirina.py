"""Frente E, tarea E6 — el ejemplo de la aspirina de punta a punta.

Cinco bloques de proceso y tres bombas que encadenan todo lo que cargaron E1 a
E5: la reacción R036 por conversión declarada, la curva de solubilidad leída por
el cristalizador, el lavado de torta del filtro y el tope de temperatura del
secador.  El sexto bloque de proceso, el tanque de magma, desapareció con E7,
que hizo que el cristalizador descargue la torta directamente.

Lo que estas pruebas vigilan de verdad no es que el ejemplo «corra», sino tres
cosas que pueden romperse en silencio:

  1. Que el reparto del producto lo fije la CURVA y no un escalar puesto a mano.
     Desde E7 el cristalizador descarga la torta y manda el licor madre directo a
     residuo, así que el filtro lleva `solids_recovery` en 1 y no inventa ninguna
     pérdida: toda la pérdida la calcula la curva.  Antes de E7, con el tanque de
     magma, todo el licor pasaba por el filtro y había que derivar su recuperación
     de la curva, porque el motor trata como sólido todo lo listado en
     `solid_components`, disuelto o no.  Si alguien devuelve el ejemplo a un
     escalar puesto a mano, o le pone al filtro una recuperación menor que 1, el
     rendimiento se mueve sin que nadie lo note.
  2. Que el lavado del filtro siga bajando la impureza de la torta.
  3. Que los avisos de `property_model` de E1 sigan saliendo.  Son correctos: el
     Cp sólido de la aspirina es estimado.  Su entalpía de formación ya no: desde
     E10 es el valor medido de Xu y col. 2004.  Un ejemplo de la aspirina SIN el
     aviso del Cp estaría mintiendo.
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
    """Cinco bloques de proceso mas tres bombas de alimentacion.  Las bombas no
    son decoracion: el repo exige que todo feed liquido entre por un impulsor
    (`tests/test_examples_start.py`).  El acido salicilico es solido y va
    exento, por eso son tres y no cuatro.  El tanque de magma que hacia falta
    antes de E7 ya no esta: el cristalizador descarga la torta directamente."""
    fs = reg.load_example(CLAVE)
    assert len(fs.blocks) == 8
    nombres = sorted(b.name for b in fs.blocks.values())
    assert nombres == ["CR-101", "DR-101", "FL-101", "MX-101", "P-101",
                       "P-102", "P-103", "R-101"]


def test_ya_no_hace_falta_el_tanque_de_magma():
    """E7: el cristalizador descarga torta, asi que el filtro recibe el magma
    directo y no hay que volver a juntar nada."""
    fs = reg.load_example(CLAVE)
    cr = _bloque(fs, "CR-101")
    assert cr.crystallizer_cake_moisture > 0
    salida = [s for s in fs.streams.values()
              if s.src == cr.id and s.src_port == "producto"]
    assert len(salida) == 1
    assert salida[0].dst == _bloque(fs, "FL-101").id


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


def test_lo_disuelto_es_lo_que_dice_la_curva(resuelto):
    """Aspirina disuelta = S(T) por los kg de agua de la alimentación.

    Parte de ese licor sale con la torta (E7), así que hay que sumar las dos
    corrientes para recuperar el total que calculó la curva."""
    fs, _ = resuelto
    st = _por_nombre(fs)
    cr = _bloque(fs, "CR-101")
    s, _, _ = td.aqueous_solubility(
        "acetylsalicylic_acid", cr.T_op_K - 273.15, "water")
    alimentacion = st["S-templado"]
    agua = alimentacion.mass_flow * alimentacion.composition["water"]
    assert _aspirina_disuelta_total(st) == pytest.approx(s * agua, rel=1e-6)


def test_toda_la_perdida_de_producto_la_explica_la_curva(resuelto):
    """Ésta es la prueba que protege el ejemplo.

    Lo que se forma en el reactor tiene que salir, o por el producto o disuelto
    en el licor madre, sin ningún tercer sumidero.  Si alguien baja la
    recuperación del filtro por debajo de 1, aparece una pérdida declarada que
    el documento no explica y esta igualdad se rompe."""
    fs, _ = resuelto
    st = _por_nombre(fs)
    formada = (st["S-templado"].mass_flow
               * st["S-templado"].composition["acetylsalicylic_acid"])
    disuelta = (st["S-licor-madre"].mass_flow
                * st["S-licor-madre"].composition["acetylsalicylic_acid"])
    producto = (st["S-aspirina"].mass_flow
                * st["S-aspirina"].composition["acetylsalicylic_acid"])
    assert disuelta + producto == pytest.approx(formada, rel=1e-9)


def test_el_filtrado_sale_sin_aspirina(resuelto):
    """Límite conocido, y por eso está escrito: el motor trata como sólido todo
    lo listado en `solid_components`, así que el licor que se escurre de la
    torta sale limpio.  Uno saturado de verdad se llevaría ~1,3 kg/h, un 0,1 %
    del producto, así que el rendimiento queda esa décima por encima."""
    fs, _ = resuelto
    st = _por_nombre(fs)
    assert "acetylsalicylic_acid" not in st["S-filtrado"].composition


def test_el_producto_lleva_la_aspirina_que_venia_en_la_torta(resuelto):
    fs, _ = resuelto
    st = _por_nombre(fs)
    en_torta = (st["S-torta-humeda"].mass_flow
                * st["S-torta-humeda"].composition["acetylsalicylic_acid"])
    producto = (st["S-aspirina"].mass_flow
                * st["S-aspirina"].composition["acetylsalicylic_acid"])
    assert producto == pytest.approx(en_torta, rel=1e-6)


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


# ── la torta que descarga el cristalizador (E7) ──────────────────────

def _fraccion_de_licor_en_la_torta(st):
    """Qué parte de la torta, en masa, es licor madre.

    No se puede leer como «todo lo que no es aspirina», porque el licor lleva
    aspirina disuelta y la composición la suma con la de los cristales.  El agua
    sí es trazador limpio: toda la que hay en la torta vino con el licor, y el
    licor de la torta tiene la misma composición que el que sale por el otro
    puerto, así que el cociente de sus fracciones de agua da la fracción de licor
    de la torta."""
    return (st["S-torta-humeda"].composition["water"]
            / st["S-licor-madre"].composition["water"])


def _aspirina_disuelta_total(st):
    """La aspirina que la curva dejó disuelta, juntando los dos destinos.

    El licor se reparte entre la torta y el licor madre, y como el reparto es
    proporcional, la aspirina disuelta sigue la misma proporción.  Se reconstruye
    desde el licor madre, con las MASAS de licor, no con las fracciones."""
    licor_en_torta = (_fraccion_de_licor_en_la_torta(st)
                      * st["S-torta-humeda"].mass_flow)
    licor_total = licor_en_torta + st["S-licor-madre"].mass_flow
    en_el_licor_madre = (st["S-licor-madre"].mass_flow
                         * st["S-licor-madre"].composition["acetylsalicylic_acid"])
    return en_el_licor_madre * licor_total / st["S-licor-madre"].mass_flow


def test_la_torta_sale_con_la_humedad_que_declara_el_cristalizador(resuelto):
    fs, _ = resuelto
    st = _por_nombre(fs)
    cr = _bloque(fs, "CR-101")
    assert _fraccion_de_licor_en_la_torta(st) == pytest.approx(
        cr.crystallizer_cake_moisture, rel=1e-6)
    assert st["S-torta-humeda"].phase == "liquid", \
        "una torta humeda no es un solido seco"


def test_el_licor_madre_no_pasa_por_el_filtro(resuelto):
    """Con E7 el licor madre va directo a residuo: la perdida de producto la
    calcula el cristalizador con la curva, no una recuperacion declarada."""
    fs, _ = resuelto
    st = _por_nombre(fs)
    assert st["S-licor-madre"].role == "waste"
    assert st["S-licor-madre"].dst == 0
    assert _bloque(fs, "FL-101").solids_recovery == 1.0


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
    """94,15 % de lo teórico = 95 % de conversión por 99,10 % de cristalización.
    Es optimista frente al laboratorio real (60 a 75 %): el lavado desplaza licor
    pero no disuelve producto, y no se modela la hidrólisis de la aspirina."""
    fs, _ = resuelto
    st = _por_nombre(fs)
    teorico = st["S-salicilico"].mass_flow / 138.122 * 180.157
    producto = (st["S-aspirina"].mass_flow
                * st["S-aspirina"].composition["acetylsalicylic_acid"])
    assert producto / teorico == pytest.approx(0.9415, abs=5e-4)

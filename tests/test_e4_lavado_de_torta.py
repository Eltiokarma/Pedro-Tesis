"""E4 — El lavado de torta: el solver lee el puerto que ya existía.

El puerto estaba en `equipment_ports` desde siempre (`util_in` en el filtro de
banda, `agua_lavado` en la centrífuga) y ningún solver lo leía: era geometría de
dibujo. Ahora `solve_separators` lo lee y modela el desplazamiento del licor
madre retenido entre los cristales.

Es el paso que en el laboratorio no se entiende: los dos lavados de 3 mL de agua
helada no son enjuagar por enjuagar, son desplazar las aguas madres (ácido
acético, catalizador y ácido salicílico sin reaccionar) que quedan atrapadas en
la torta. Y tienen que ir frías porque la aspirina se hidroliza en agua caliente.

Lo que el modelo NO hace: el lavado desplaza licor, no disuelve producto. La
pérdida real de sólido en el agua de lavado necesita la curva de solubilidad de
E2 y queda como E4.1.
"""
import pytest

import flowsheet_model as fm
import flowsheet_solver as solver


def filtro(con_lavado=True, eff=0.90, agua=50.0, puerto="util_in",
           eq_type="Filter — belt", recovery=0.95, moisture=0.30):
    fs = fm.Flowsheet()
    fs.blocks[1] = fm.Block(
        id=1, name="FL-101", eq_type=eq_type, S=1, separator_active=True,
        solids_recovery=recovery, cake_moisture=moisture, wash_efficiency=eff,
        solid_components=["acetylsalicylic_acid"])
    salida_torta = "solido" if "entrifuge" in eq_type else "producto"
    salida_madre = "liquido" if "entrifuge" in eq_type else "venteo"
    fs.streams = {
        2: fm.Stream(id=2, name="S-slurry", src=0, dst=1, role="feed",
                     mass_flow=100.0, dst_port="alimentacion",
                     composition={"acetylsalicylic_acid": 0.20, "acetic_acid": 0.30,
                                  "salicylic_acid": 0.02, "water": 0.48}),
        3: fm.Stream(id=3, name="S-torta", src=1, dst=0, src_port=salida_torta),
        4: fm.Stream(id=4, name="S-madre", src=1, dst=0, src_port=salida_madre),
    }
    if con_lavado:
        fs.streams[5] = fm.Stream(id=5, name="S-lavado", src=0, dst=1,
                                  mass_flow=agua, dst_port=puerto,
                                  composition={"water": 1.0})
    return fs


def resolver(fs):
    msgs = solver.solve_separators(fs)
    assert not any(m.startswith("❌") for m in msgs), msgs
    return msgs[0], fs.streams[3], fs.streams[4]


def impureza(torta):
    return torta.composition.get("salicylic_acid", 0.0)


# ── El lavado limpia la torta ────────────────────────────────────────

def test_el_lavado_desplaza_el_licor_madre_retenido():
    """Con 90 % de eficiencia, la impureza retenida baja diez veces."""
    _, sin_lavar, _ = resolver(filtro(con_lavado=False))
    _, lavada, _ = resolver(filtro())
    assert impureza(sin_lavar) == pytest.approx(0.0075, rel=1e-6)
    assert impureza(lavada) == pytest.approx(0.00075, rel=1e-6)
    assert impureza(sin_lavar) / impureza(lavada) == pytest.approx(10.0, rel=1e-6)


def test_el_lavado_no_cambia_ni_la_masa_ni_el_producto_de_la_torta():
    """Lo que cambia no es cuánto líquido retiene la torta, es de qué es ese
    líquido. La humedad y el sólido recuperado son los mismos."""
    _, sin_lavar, _ = resolver(filtro(con_lavado=False))
    _, lavada, _ = resolver(filtro())
    assert lavada.mass_flow == pytest.approx(sin_lavar.mass_flow, rel=1e-9)
    assert (lavada.composition["acetylsalicylic_acid"]
            == pytest.approx(sin_lavar.composition["acetylsalicylic_acid"], rel=1e-9))


@pytest.mark.parametrize("eff, factor", [(0.0, 1.0), (0.5, 2.0), (0.9, 10.0)])
def test_mas_eficiencia_limpia_mas(eff, factor):
    _, sin_lavar, _ = resolver(filtro(con_lavado=False))
    _, lavada, _ = resolver(filtro(eff=eff))
    assert impureza(sin_lavar) / impureza(lavada) == pytest.approx(factor, rel=1e-6)


def test_eficiencia_cero_deja_la_torta_como_sin_lavar():
    """Con η=0 el agua pasa de largo: sale entera con la madre."""
    _, sin_lavar, madre_seca = resolver(filtro(con_lavado=False))
    msg, lavada, madre = resolver(filtro(eff=0.0))
    assert impureza(lavada) == pytest.approx(impureza(sin_lavar), rel=1e-9)
    assert madre.mass_flow == pytest.approx(madre_seca.mass_flow + 50.0, rel=1e-9)


# ── El balance de masa cierra siempre ────────────────────────────────

@pytest.mark.parametrize("con_lavado, agua", [(False, 0.0), (True, 50.0),
                                               (True, 5.0), (True, 0.5)])
def test_el_balance_cierra_con_y_sin_lavado(con_lavado, agua):
    fs = filtro(con_lavado=con_lavado, agua=agua)
    _, torta, madre = resolver(fs)
    entra = 100.0 + (agua if con_lavado else 0.0)
    assert torta.mass_flow + madre.mass_flow == pytest.approx(entra, rel=1e-9)


def test_el_agua_sobrante_sale_con_la_madre():
    _, torta, madre = resolver(filtro(agua=50.0))
    # de los 50 kg, solo los que caben en la humedad de la torta se quedan
    agua_en_torta = torta.mass_flow * torta.composition.get("water", 0.0)
    assert agua_en_torta < 50.0
    assert madre.mass_flow > 73.0


# ── No se puede desplazar con agua que no hay ────────────────────────

def test_poca_agua_limita_el_desplazamiento_y_lo_dice():
    """Con menos agua que licor a desplazar, el lavado queda a medias y el
    mensaje lo avisa en vez de fingir que limpió."""
    msg, torta, _ = resolver(filtro(agua=5.0))
    assert "limitado por el agua de lavado disponible" in msg
    _, sin_lavar, _ = resolver(filtro(con_lavado=False))
    _, bien_lavada, _ = resolver(filtro(agua=50.0))
    assert impureza(bien_lavada) < impureza(torta) < impureza(sin_lavar)


def test_el_mensaje_da_la_razon_de_lavado_y_la_eficiencia():
    """Quien lea el informe tiene que poder juzgar si el lavado es creíble."""
    msg, _, _ = resolver(filtro(agua=50.0))
    assert "wash=50" in msg
    assert "ratio=" in msg and "eff=0.90" in msg
    assert "licor madre desplazado" in msg


def test_sin_lavado_el_mensaje_no_habla_de_lavado():
    """Regresión: un filtro sin agua de lavado informa como siempre."""
    msg, _, _ = resolver(filtro(con_lavado=False))
    assert "wash" not in msg
    assert msg.startswith("✓ Separator FL-101: cake=")


# ── El puerto correcto de cada equipo ────────────────────────────────

def test_la_centrifuga_lava_por_agua_lavado():
    msg, torta, _ = resolver(filtro(puerto="agua_lavado",
                                    eq_type="Centrifuge — disc stack"))
    assert "wash=50" in msg
    assert impureza(torta) == pytest.approx(0.00075, rel=1e-6)


def test_una_corriente_en_otro_puerto_no_es_agua_de_lavado():
    """Solo los dos puertos de lavado cuentan. Una corriente en `drenaje` no
    lava nada."""
    fs = filtro(con_lavado=True, puerto="drenaje")
    msg, torta, _ = resolver(fs)
    assert "wash" not in msg
    _, sin_lavar, _ = resolver(filtro(con_lavado=False))
    assert impureza(torta) == pytest.approx(impureza(sin_lavar), rel=1e-9)


# ── El fallo latente que E4 arregla de paso ──────────────────────────

def test_el_agua_de_lavado_ya_no_puede_tomarse_como_alimentacion():
    """Antes, `_pick_feed` no saltaba los puertos de lavado: si el agua se
    recorría primero, el filtro la tomaba como feed y separaba agua pura.
    Ahora el feed es siempre la alimentación."""
    fs = filtro(agua=50.0)
    # el agua de lavado es la corriente de id más alto, pero el feed tiene que
    # seguir siendo la suspensión
    _, torta, _ = resolver(fs)
    assert torta.composition.get("acetylsalicylic_acid", 0.0) > 0.5
    assert torta.mass_flow == pytest.approx(27.142857, rel=1e-5)


def test_la_eficiencia_sobrevive_al_guardar_y_abrir():
    """E6 la declara en el JSON del ejemplo, así que tiene que persistir.
    Hoy el inspector no la expone todavía (ver E4.2 en el roadmap)."""
    import json
    fs = fm.Flowsheet()
    fs.blocks[1] = fm.Block(id=1, name="FL-101", eq_type="Filter — belt", S=1,
                            separator_active=True, wash_efficiency=0.77)
    texto = json.dumps(fs.to_dict())
    assert "wash_efficiency" in texto
    assert fm.Flowsheet.from_dict(json.loads(texto)).blocks[1].wash_efficiency == 0.77


def test_sin_solidos_avisa_que_el_lavado_queda_fuera_del_balance():
    """Camino de pass-through: no se tocó, pero si hay agua de lavado
    conectada el aviso lo dice en vez de perder masa en silencio."""
    fs = filtro(agua=50.0)
    fs.blocks[1].solid_components = ["sodium_chloride"]   # no está en el feed
    msgs = solver.solve_separators(fs)
    assert "pass-through" in msgs[0]
    assert "NO entra en el balance" in msgs[0]


# ── el agua de lavado NO es la alimentación ──────────────────────────
# Añadido por la prueba de mutación de la auditoría (2027-01-01).  E4 arregló
# que `_pick_feed` pudiera tomar el agua de lavado como alimentación del
# separador, pero ninguna prueba lo cubría: quitarle el `skip_ports=_WASH_PORTS`
# a la llamada dejaba la suite entera en verde.
#
# Por qué se escapaba: `_pick_feed` devuelve la PRIMERA entrada con masa y
# composición, en el orden del diccionario de corrientes, y todas las fixturas
# de este archivo (y los dos ejemplos del catálogo) meten el agua de lavado
# DESPUÉS de la alimentación, así que la alimentación siempre gana por orden.
# El fallo solo aparece cuando el agua de lavado se declara primero, que es
# legítimo: el orden de las corrientes en el JSON no significa nada.

def filtro_con_el_lavado_declarado_primero(eff=0.90, agua=50.0,
                                           puerto="util_in"):
    """Igual que `filtro()`, pero el agua de lavado entra en el diccionario
    ANTES que la alimentación."""
    fs = fm.Flowsheet()
    fs.blocks[1] = fm.Block(
        id=1, name="FL-101", eq_type="Filter — belt", S=1, separator_active=True,
        solids_recovery=0.95, cake_moisture=0.30, wash_efficiency=eff,
        solid_components=["acetylsalicylic_acid"])
    fs.streams = {}
    fs.streams[5] = fm.Stream(id=5, name="S-lavado", src=0, dst=1,
                              mass_flow=agua, dst_port=puerto,
                              composition={"water": 1.0})
    fs.streams[2] = fm.Stream(id=2, name="S-slurry", src=0, dst=1, role="feed",
                              mass_flow=100.0, dst_port="alimentacion",
                              composition={"acetylsalicylic_acid": 0.20,
                                           "acetic_acid": 0.30,
                                           "salicylic_acid": 0.02,
                                           "water": 0.48})
    fs.streams[3] = fm.Stream(id=3, name="S-torta", src=1, dst=0,
                              src_port="producto")
    fs.streams[4] = fm.Stream(id=4, name="S-madre", src=1, dst=0,
                              src_port="venteo")
    return fs


@pytest.mark.parametrize("puerto", ["util_in", "agua_lavado"])
def test_el_agua_de_lavado_no_se_toma_como_alimentacion(puerto):
    """Aunque se declare antes que la alimentación.

    Sin el `skip_ports` de E4, `_pick_feed` tomaría las 50 unidades de agua
    pura como alimentación del filtro: no tendría sólidos, el separador saldría
    en pass-through y la torta se iría sin aspirina.
    """
    fs = filtro_con_el_lavado_declarado_primero(puerto=puerto)
    msg, torta, madre = resolver(fs)

    assert "pass-through" not in msg, (
        "el filtro tomó el agua de lavado como alimentación: no ve sólidos")
    # la torta lleva la aspirina que venía en el slurry, no agua sola
    assert torta.composition.get("acetylsalicylic_acid", 0.0) > 0, torta.composition
    assert torta.mass_flow > 0
    # y el balance sigue cerrando sobre las dos entradas
    assert torta.mass_flow + madre.mass_flow == pytest.approx(150.0, rel=1e-9)


def test_el_orden_de_las_corrientes_no_cambia_el_resultado():
    """Declarar el lavado primero o después tiene que dar lo mismo.

    Es la forma más corta de decir lo mismo que la prueba de arriba: el orden
    del diccionario de corrientes no es información del diagrama.
    """
    _, torta_a, madre_a = resolver(filtro())
    _, torta_b, madre_b = resolver(filtro_con_el_lavado_declarado_primero())
    assert torta_b.mass_flow == pytest.approx(torta_a.mass_flow, rel=1e-9)
    assert madre_b.mass_flow == pytest.approx(madre_a.mass_flow, rel=1e-9)
    for c, v in torta_a.composition.items():
        assert torta_b.composition.get(c, 0.0) == pytest.approx(v, rel=1e-9)

"""E7 — el cristalizador descarga una torta, no cristales secos.

Hasta E6, `solve_crystallizers` escribía `{soluto: m_xtal}` en el puerto de
producto: cristales puros y secos, con el licor madre aparte.  Una planta real
no hace eso.  Descarga el magma, y es el filtro de aguas abajo el que lo escurre
y lo lava.  Por eso el ejemplo de la aspirina necesitaba un tanque de magma
entre los dos bloques, que volvía a juntar lo que el motor acababa de separar.

`crystallizer_cake_moisture` arregla el fondo: la fracción de licor madre que
sale CON los cristales.  Por defecto vale 0, así que **ningún diagrama ya
guardado cambia** — eso es lo que vigila la primera prueba de aquí, y lo que
confirma `gate_examples.py` con sus 67/67.

Ojo con la semántica: la humedad es la fracción de LICOR de la descarga, no «todo
lo que no es el soluto».  El licor lleva soluto disuelto, y la composición de la
corriente lo suma con el de los cristales.
"""
import math

import pytest

import flowsheet_model as fm
import flowsheet_solver as solver


def cristalizador(humedad=None, escalar=0.05, fraccion=0.30, yield_=1.0,
                  soluto="sodium_chloride", disolvente="water"):
    """Un cristalizador con 1000 kg/h de alimentación sobresaturada."""
    fs = fm.Flowsheet()
    kwargs = dict(id=1, name="CR", eq_type="Crystallizer", S=1, T_op_K=295.0,
                  crystallizer_active=True, solute_component=soluto,
                  crystallizer_solvent_component=disolvente,
                  crystallizer_solubility_kg_per_kg_solvent=escalar,
                  crystal_yield=yield_)
    if humedad is not None:
        kwargs["crystallizer_cake_moisture"] = humedad
    fs.blocks[1] = fm.Block(**kwargs)
    fs.streams = {
        2: fm.Stream(id=2, name="feed", src=0, dst=1, role="feed",
                     mass_flow=1000,
                     composition={soluto: fraccion, disolvente: 1 - fraccion}),
        3: fm.Stream(id=3, name="torta", src=1, dst=0, src_port="producto"),
        4: fm.Stream(id=4, name="licor", src=1, dst=0, src_port="venteo"),
    }
    return fs


def sin_fallos(mensajes):
    assert not any(m.startswith("❌") for m in mensajes), mensajes
    return mensajes


def _licor_en_la_torta(fs):
    """Masa de licor que salió con la torta, usando el agua como trazador."""
    agua_torta = fs.streams[3].mass_flow * fs.streams[3].composition.get("water", 0.0)
    agua_licor = fs.streams[4].composition.get("water", 0.0)
    return agua_torta / agua_licor if agua_licor else 0.0


# ── Lo primero: por defecto no cambia nada ───────────────────────────

def test_por_defecto_la_descarga_sigue_siendo_cristales_secos():
    """La razón de ser del default en 0: ningún diagrama guardado se mueve."""
    fs = cristalizador()
    assert fs.blocks[1].crystallizer_cake_moisture == 0.0
    sin_fallos(solver.solve_crystallizers(fs))
    assert fs.streams[3].composition == {"sodium_chloride": pytest.approx(1.0)}
    assert fs.streams[3].phase == "solid"


def test_declarar_cero_es_lo_mismo_que_no_declarar_nada():
    seca = cristalizador()
    cero = cristalizador(humedad=0.0)
    sin_fallos(solver.solve_crystallizers(seca))
    sin_fallos(solver.solve_crystallizers(cero))
    for puerto in (3, 4):
        assert cero.streams[puerto].mass_flow == pytest.approx(
            seca.streams[puerto].mass_flow)
        assert cero.streams[puerto].phase == seca.streams[puerto].phase


# ── Con humedad declarada, la torta lleva licor ──────────────────────

def test_la_torta_sale_con_la_fraccion_de_licor_declarada():
    fs = cristalizador(humedad=0.25)
    sin_fallos(solver.solve_crystallizers(fs))
    torta = fs.streams[3]
    assert _licor_en_la_torta(fs) == pytest.approx(0.25 * torta.mass_flow,
                                                   rel=1e-9)


def test_la_torta_humeda_viaja_como_liquido():
    """Un sólido con licor encima no es un sólido seco; el motor lo lleva como
    `liquid`, la misma convención que el filtro de banda."""
    fs = cristalizador(humedad=0.25)
    sin_fallos(solver.solve_crystallizers(fs))
    assert fs.streams[3].phase == "liquid"
    assert fs.streams[4].phase == "liquid"


def test_la_torta_lleva_el_licor_con_su_composicion_entera():
    """No solo agua: el licor arrastra también lo que lleva disuelto."""
    fs = cristalizador(humedad=0.25)
    sin_fallos(solver.solve_crystallizers(fs))
    torta, licor = fs.streams[3], fs.streams[4]
    assert set(licor.composition) <= set(torta.composition)
    assert torta.composition["water"] > 0


def test_la_masa_se_conserva_con_y_sin_humedad():
    seca = cristalizador()
    humeda = cristalizador(humedad=0.25)
    for fs in (seca, humeda):
        sin_fallos(solver.solve_crystallizers(fs))
        salida = fs.streams[3].mass_flow + fs.streams[4].mass_flow
        assert salida == pytest.approx(fs.streams[2].mass_flow, rel=1e-9)


def test_el_soluto_total_no_cambia_al_mojar_la_torta():
    seca = cristalizador()
    humeda = cristalizador(humedad=0.25)
    totales = []
    for fs in (seca, humeda):
        sin_fallos(solver.solve_crystallizers(fs))
        totales.append(sum(
            s.mass_flow * s.composition.get("sodium_chloride", 0.0)
            for s in (fs.streams[3], fs.streams[4])))
    assert totales[0] == pytest.approx(totales[1], rel=1e-9)


def test_cuanta_mas_humedad_mas_pesa_la_torta():
    pesos = []
    for humedad in (0.0, 0.1, 0.25, 0.5):
        fs = cristalizador(humedad=humedad)
        sin_fallos(solver.solve_crystallizers(fs))
        pesos.append(fs.streams[3].mass_flow)
    assert pesos == sorted(pesos)
    assert pesos[0] < pesos[-1]


# ── Los bordes ───────────────────────────────────────────────────────

def test_si_no_alcanza_el_licor_se_lleva_todo_el_que_hay():
    """Con el 99 % de humedad pedida y poco licor, la torta se queda con todo el
    licor disponible en vez de inventarlo, y el licor madre sale en cero."""
    fs = cristalizador(humedad=0.99, escalar=0.0, fraccion=0.95)
    sin_fallos(solver.solve_crystallizers(fs))
    assert fs.streams[4].mass_flow == pytest.approx(0.0, abs=1e-9)
    assert fs.streams[3].mass_flow == pytest.approx(1000.0, rel=1e-9)


def test_sin_cristales_no_hay_torta_que_mojar():
    """Alimentación por debajo de la saturación: no cristaliza nada y la humedad
    no tiene sobre qué actuar."""
    fs = cristalizador(humedad=0.25, escalar=0.5, fraccion=0.10)
    sin_fallos(solver.solve_crystallizers(fs))
    assert fs.streams[3].mass_flow == pytest.approx(0.0, abs=1e-9)
    assert fs.streams[4].mass_flow == pytest.approx(1000.0, rel=1e-9)


@pytest.mark.parametrize("humedad", [-0.01, 1.0, 1.5, float("nan"),
                                     float("inf")])
def test_una_humedad_imposible_es_un_error(humedad):
    fs = cristalizador(humedad=humedad)
    mensajes = solver.solve_crystallizers(fs)
    assert any(m.startswith("❌") for m in mensajes), mensajes
    assert any("crystallizer_cake_moisture" in m for m in mensajes), mensajes


def test_el_mensaje_dice_cuanto_licor_se_lleva_la_torta():
    fs = cristalizador(humedad=0.25)
    mensajes = sin_fallos(solver.solve_crystallizers(fs))
    assert any("cake" in m and "mother liquor" in m for m in mensajes), mensajes


def test_sin_humedad_el_mensaje_no_habla_de_licor_arrastrado():
    fs = cristalizador()
    mensajes = sin_fallos(solver.solve_crystallizers(fs))
    assert not any("mother liquor" in m for m in mensajes), mensajes


# ── Convive con la curva de E2 ───────────────────────────────────────

def test_la_torta_humeda_funciona_con_la_curva_de_e2():
    """E2 decide cuánto cristaliza, E7 cuánto licor se lleva la torta: son dos
    cosas distintas y no se estorban."""
    fs = cristalizador(humedad=0.3, escalar=None, fraccion=0.05,
                       soluto="salicylic_acid")
    fs.blocks[1].T_op_K = 278.15
    mensajes = sin_fallos(solver.solve_crystallizers(fs))
    assert any("S(T) curve" in m for m in mensajes), mensajes
    assert _licor_en_la_torta(fs) == pytest.approx(
        0.3 * fs.streams[3].mass_flow, rel=1e-9)

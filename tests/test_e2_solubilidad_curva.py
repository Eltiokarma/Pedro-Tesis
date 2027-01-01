"""E2 — la solubilidad como curva de temperatura, leída por el cristalizador.

Antes, `crystallizer_solubility_kg_per_kg_solvent` era un escalar a una sola
temperatura: para enfriar de 90 a 0 °C no servía. Ahora, si el bloque no
declara ese escalar, el solver busca la curva S(T) del par soluto/disolvente en
`data/solubility_aqueous.json`.

Las dos curvas declaradas y su procedencia (ver docs/E2_SOLUBILIDAD_CURVA.md):
- Ácido salicílico en agua: ajuste propio de van't Hoff sobre tres puntos
  publicados de 0 a 40 °C (1,24; 2,48 y 4,14 g/L), 6,6 % en el peor punto.
- Aspirina en agua: entalpía de van't Hoff publicada de 22,9 kJ/mol anclada en
  un único punto medido, 2,20e-2 mol/dm3 a 298,15 K.
"""
import json
import math
from pathlib import Path

import pytest

import flowsheet_model as fm
import flowsheet_solver as solver
import thermo_db as td

ROOT = Path(__file__).resolve().parents[1]
CURVAS = json.loads((ROOT / "data" / "solubility_aqueous.json").read_text(encoding="utf-8"))


def cristalizador(soluto, T_op_K, escalar=None, fraccion=0.01, yield_=1.0,
                  disolvente="water"):
    fs = fm.Flowsheet()
    kwargs = dict(id=1, name="CR", eq_type="Crystallizer", S=1, T_op_K=T_op_K,
                  crystallizer_active=True, solute_component=soluto,
                  crystallizer_solvent_component=disolvente, crystal_yield=yield_)
    if escalar is not None:
        kwargs["crystallizer_solubility_kg_per_kg_solvent"] = escalar
    fs.blocks[1] = fm.Block(**kwargs)
    fs.streams = {
        2: fm.Stream(id=2, name="feed", src=0, dst=1, role="feed", mass_flow=1000,
                     composition={soluto: fraccion, disolvente: 1 - fraccion}),
        3: fm.Stream(id=3, name="xtal", src=1, dst=0, src_port="producto"),
        4: fm.Stream(id=4, name="mother", src=1, dst=0, src_port="venteo"),
    }
    return fs


def sin_fallos(mensajes):
    assert not any(m.startswith("❌") for m in mensajes), mensajes
    return mensajes


# ── La curva se encuentra y se usa ───────────────────────────────────

def test_sin_escalar_el_cristalizador_usa_la_curva():
    """A 0 °C el salicílico satura a 1,21e-3 kg/kg: todo lo que sobra cristaliza."""
    fs = cristalizador("salicylic_acid", 273.15)
    mensajes = sin_fallos(solver.solve_crystallizers(fs))
    S, _, _ = td.aqueous_solubility("salicylic_acid", 0.0)
    esperado = 1000 * 0.01 - S * 1000 * 0.99
    assert fs.streams[3].mass_flow == pytest.approx(esperado)
    assert fs.streams[3].phase == "solid"
    assert "S(T) curve" in mensajes[0]


def test_el_mensaje_nombra_la_calidad_del_dato():
    """Quien lee el informe tiene que ver que la curva es un ajuste."""
    fs = cristalizador("salicylic_acid", 273.15)
    mensajes = sin_fallos(solver.solve_crystallizers(fs))
    assert "fitted" in mensajes[0]
    assert "salicylic_acid" in mensajes[0] and "water" in mensajes[0]


def test_la_curva_de_la_aspirina_se_marca_estimada():
    fs = cristalizador("acetylsalicylic_acid", 273.15)
    mensajes = sin_fallos(solver.solve_crystallizers(fs))
    assert "estimated" in mensajes[0]


def test_enfriar_cristaliza_mas_que_no_enfriar():
    """Lo que hace útil la curva: el rendimiento depende de la temperatura."""
    frio = cristalizador("salicylic_acid", 273.15)
    tibio = cristalizador("salicylic_acid", 313.15)
    sin_fallos(solver.solve_crystallizers(frio))
    sin_fallos(solver.solve_crystallizers(tibio))
    assert frio.streams[3].mass_flow > tibio.streams[3].mass_flow


# ── Precedencia y compatibilidad ─────────────────────────────────────

def test_el_escalar_declarado_gana_a_la_curva():
    """Lo que declara el usuario manda sobre lo que infiere el motor."""
    fs = cristalizador("salicylic_acid", 273.15, escalar=0.005)
    mensajes = sin_fallos(solver.solve_crystallizers(fs))
    assert "S(T) curve" not in mensajes[0]
    assert "solubility=0.005 kg/kg" in mensajes[0]
    # 0,005 kg/kg sobre 990 kg de agua son 4,95 kg disueltos > 10 kg de soluto:
    # queda sobresaturación, pero menos que con la curva.
    concurva = cristalizador("salicylic_acid", 273.15)
    sin_fallos(solver.solve_crystallizers(concurva))
    assert fs.streams[3].mass_flow < concurva.streams[3].mass_flow


def test_un_soluto_sin_curva_conserva_el_modelo_empirico():
    """Regresión: la sal no tiene curva, así que sigue por el camino viejo."""
    fs = cristalizador("sodium_chloride", 295.0, fraccion=0.28)
    mensajes = sin_fallos(solver.solve_crystallizers(fs))
    assert "declared total-solute yield" in mensajes[0]
    assert fs.streams[3].mass_flow == pytest.approx(280.0)


def test_sin_temperatura_de_operacion_no_se_busca_curva():
    """Sin T_op_K no hay dónde evaluar la curva: se vuelve al modelo viejo y
    no se da error, para no romper un diagrama que ya funcionaba."""
    fs = cristalizador("salicylic_acid", 0.0)
    mensajes = sin_fallos(solver.solve_crystallizers(fs))
    assert "declared total-solute yield" in mensajes[0]


def test_una_curva_inferida_no_convierte_en_error_un_diagrama_que_funcionaba():
    """Si el disolvente de la curva no está en la alimentación, la curva se
    ignora en silencio. Un escalar declarado sí daría error, porque ahí el
    usuario afirmó algo que no se cumple."""
    fs = cristalizador("salicylic_acid", 273.15, disolvente="ethanol")
    mensajes = sin_fallos(solver.solve_crystallizers(fs))
    assert "declared total-solute yield" in mensajes[0]

    fs2 = cristalizador("salicylic_acid", 273.15, escalar=0.001,
                        disolvente="ethanol")
    fs2.streams[2].composition = {"salicylic_acid": 0.01, "water": 0.99}
    assert any(m.startswith("❌") for m in solver.solve_crystallizers(fs2))


# ── Fuera de rango: se mantiene en el límite y se dice ───────────────

def test_fuera_de_rango_se_mantiene_en_el_limite_y_lo_dice():
    """Extrapolar hacia arriba inventaría cristales que no existen."""
    fs = cristalizador("salicylic_acid", 333.15)   # 60 °C, fuera de 0 a 40
    mensajes = sin_fallos(solver.solve_crystallizers(fs))
    assert "held at the range limit" in mensajes[0]
    S_limite, _, _ = td.aqueous_solubility("salicylic_acid", 40.0)
    S_fuera, _, fuera = td.aqueous_solubility("salicylic_acid", 60.0)
    assert fuera is True
    assert S_fuera == pytest.approx(S_limite)


@pytest.mark.parametrize("name", ["salicylic_acid", "acetylsalicylic_acid"])
def test_rango_declarado_0_a_40(name):
    assert CURVAS[name]["water"]["range_K"] == [273.15, 313.15]


# ── Los números de las curvas son los que dice el fichero ────────────

@pytest.mark.parametrize("T_K, S_gL", [(273.15, 1.24), (298.15, 2.48), (313.15, 4.14)])
def test_el_ajuste_del_salicilico_reproduce_sus_puntos(T_K, S_gL):
    """Dentro del error que el propio fichero declara, 6,6 %."""
    S, registro, _ = td.aqueous_solubility("salicylic_acid", T_K - 273.15)
    error = 100 * abs(S * 1000 - S_gL) / S_gL
    assert error <= registro["worst_fit_error_pct"] + 0.01


def test_el_error_declarado_del_ajuste_es_el_real():
    registro = CURVAS["salicylic_acid"]["water"]
    peor = 0.0
    for T_K, S_gL in registro["fit_points_g_per_L"]:
        S, _, _ = td.aqueous_solubility("salicylic_acid", T_K - 273.15)
        peor = max(peor, 100 * abs(S * 1000 - S_gL) / S_gL)
    assert peor == pytest.approx(registro["worst_fit_error_pct"], abs=0.01)


def test_la_entalpia_de_disolucion_declarada_sale_de_la_pendiente():
    R = 8.31446261815324
    for name, esperada in (("salicylic_acid", 21.08), ("acetylsalicylic_acid", 22.9)):
        registro = CURVAS[name]["water"]
        assert registro["B"] * R / 1000 == pytest.approx(esperada, abs=0.01)
        assert registro["dh_sol_kJ_mol"] == pytest.approx(esperada, abs=0.01)


def test_la_aspirina_pasa_por_su_punto_ancla():
    registro = CURVAS["acetylsalicylic_acid"]["water"]
    ancla = registro["anchor_point"]
    S, _, _ = td.aqueous_solubility("acetylsalicylic_acid", ancla["T_K"] - 273.15)
    assert S * 1000 == pytest.approx(ancla["S_g_per_L"], rel=1e-6)


def test_la_aspirina_coteja_con_la_fuente_independiente():
    """A 20 °C la curva da 3,4 g/L; Sigma-Aldrich y la monografía FIP citan 3,0.
    La diferencia tiene que caber en la incertidumbre del ancla."""
    S, registro, _ = td.aqueous_solubility("acetylsalicylic_acid", 20.0)
    desv = 100 * (S * 1000 - 3.0) / 3.0
    assert 0 < desv <= registro["anchor_point"]["uncertainty_pct"] + 1


# ── Trazabilidad: toda curva dice de dónde sale y cuánto vale ────────

@pytest.mark.parametrize("name", ["salicylic_acid", "acetylsalicylic_acid"])
def test_toda_curva_declara_fuente_calidad_y_aviso(name):
    registro = CURVAS[name]["water"]
    assert registro["data_quality"] in ("", "fitted", "estimated")
    assert registro["source"].startswith(("http", "puntos", "ancla"))
    assert len(registro["data_quality_warning"]) > 80
    assert registro["unit_conversion"]


def test_el_aviso_de_la_aspirina_nombra_la_hidrolisis():
    """Es la causa de que su solubilidad no esté bien establecida: quien use
    esta curva tiene que saberlo."""
    aviso = CURVAS["acetylsalicylic_acid"]["water"]["data_quality_warning"]
    assert "hidroliza" in aviso
    assert "4,6" in aviso   # la dispersión de la literatura, de 3 a 4,6 g/L


def test_un_par_sin_curva_devuelve_nada_sin_romperse():
    assert td.aqueous_solubility("sodium_chloride", 25.0) == (None, None, False)
    assert td.aqueous_solubility("salicylic_acid", 25.0, "ethanol") == (None, None, False)
    assert td.solubility_curve("sucrose") is None


# ── por qué la pendiente es la de van't Hoff ─────────────────────────
# Añadido por la auditoría del Frente E (2027-01-01).  El mismo trabajo del que
# sale el ancla mide 11,1 ± 0,6 kJ/mol por calorimetría y dice que difiere
# significativamente de los 22,9 de van't Hoff que se cargaron.  La elección es
# correcta —son magnitudes distintas— pero no estaba escrita, y un lector que
# abra la fuente se encuentra el otro número sin explicación.

def test_queda_escrito_por_que_no_se_uso_la_entalpia_calorimetrica():
    import json
    import os
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    c = json.load(open(os.path.join(raiz, "data", "solubility_aqueous.json"),
                       encoding="utf-8"))["acetylsalicylic_acid"]["water"]
    aviso = c["data_quality_warning"]
    assert "11,1" in aviso, \
        "el aviso no menciona la entalpía calorimétrica del mismo trabajo"
    assert "van't Hoff" in aviso

    doc = open(os.path.join(raiz, "docs", "E2_SOLUBILIDAD_CURVA.md"),
               encoding="utf-8").read()
    assert "11,1" in doc and "calorim" in doc.lower(), \
        "E2 no explica por qué se eligió la pendiente de van't Hoff"


def test_la_pendiente_cargada_es_la_de_vant_hoff_no_la_calorimetrica():
    """B = ΔH/R con la de van't Hoff, no con la calorimétrica.

    Si alguien cambia B por la calorimétrica, el rendimiento del ejemplo
    `aspirin` baja de 94,15 a 93,80 % sin que el cambio se vea en ningún golden
    del catálogo, porque `aspirin` es el único que lee esta curva.
    """
    import json
    import os
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    c = json.load(open(os.path.join(raiz, "data", "solubility_aqueous.json"),
                       encoding="utf-8"))["acetylsalicylic_acid"]["water"]
    dh_vant_hoff = 22.9
    dh_calorimetrica = 11.1
    R = 8.314
    assert c["B"] == pytest.approx(dh_vant_hoff * 1000.0 / R, rel=1e-4)
    assert c["B"] != pytest.approx(dh_calorimetrica * 1000.0 / R, rel=1e-2)
    assert c["dh_sol_kJ_mol"] == pytest.approx(dh_vant_hoff, abs=0.05)

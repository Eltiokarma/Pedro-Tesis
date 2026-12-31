"""E12 — la acetanilida entra con fuente, y la anilina deja de estar sin ella.

La acetanilida es el caso contrario al de la aspirina: su entalpía de formación
tiene dos determinaciones independientes que caen a 0,1 kJ/mol una de otra, y su
Cp sólido tiene un punto medido y un valor medio medido sobre 100 grados. El Cp
que se carga sigue siendo la correlación de Laštovka, pero **anclada** a ese
punto medido, y el valor medio sirve de comprobación sobre un rango que el
anclaje no vio.

De la anilina solo se arregló la procedencia: declaraba 31,0 y 87,0 sin citar a
nadie, y pasa a los valores publicados de Hatton, Hildenbrand y col. (1962), que
se comprueban con el calor de combustión del mismo trabajo.

Estas pruebas vigilan los números y, sobre todo, que las fuentes no se caigan en
una limpieza de documentación: un número de Capa 3 sin fuente es lo que llevó al
error que arregló E10.
"""
import json
import math
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import thermo_db as td

ROOT = Path(__file__).resolve().parents[1]
CONDENSED = json.loads((ROOT / "data" / "caloric_condensed.json").read_text(encoding="utf-8"))
BASE = (ROOT / "data" / "thermo_db.md").read_text(encoding="utf-8")
DOC = (ROOT / "docs" / "E12_COMPONENTES_ACETANILIDA.md").read_text(encoding="utf-8")

CP_MEDIDO_298 = 179.3        # Nilsson y Wadsö 1986
CP_MEDIO_0_100 = 191.6       # Satoh y Sogabe 1941, valor medio
DHF_SOLIDO = -209.4          # Johnson 1975
MW = 135.16


def _texto_plano(t):
    return " ".join(" ".join(ln.lstrip().lstrip(">").strip()
                             for ln in t.splitlines()).split())


# ── los componentes existen y el motor los lee ───────────────────────

def test_la_acetanilida_esta_en_la_base():
    c = td.get("acetanilide")
    assert c is not None
    assert c.mw == pytest.approx(MW, abs=0.01)


def test_la_acetanilida_declara_su_punto_de_fusion():
    """Lo necesita el tope del secador de E5."""
    assert td.get("acetanilide").tm_c == pytest.approx(114.85, abs=0.01)


def test_la_anilina_sigue_estando():
    a = td.get("aniline")
    assert a is not None
    assert a.mw == pytest.approx(93.13, abs=0.01)


# ── el Cp: anclado a lo medido, y comprobado contra lo otro medido ───

def test_el_cp_pasa_exactamente_por_el_punto_medido():
    """El anclaje no es decorativo: a 298,15 K tiene que dar el dato."""
    cp = td.cp_kJ_kg_K("acetanilide", 25.0, "solid") * MW
    assert cp == pytest.approx(CP_MEDIDO_298, abs=0.05)


def test_la_curva_anclada_cuadra_con_el_valor_medio_medido():
    """La comprobación que vale: el promedio de 0 a 100 °C contra el valor
    medio que midieron Satoh y Sogabe, sobre un rango que el anclaje no vio."""
    puntos = [td.cp_kJ_kg_K("acetanilide", T_C, "solid") * MW
              for T_C in range(0, 101)]
    media = sum(puntos) / len(puntos)
    assert media == pytest.approx(193.8, abs=0.1)
    assert abs(media / CP_MEDIO_0_100 - 1) < 0.02      # 1,1 % real


def test_el_factor_de_anclaje_sale_de_los_dos_numeros_medidos():
    """Que nadie lo cambie por uno 'que ajusta mejor': sale de dividir el Cp
    medido entre lo que da la correlación cruda."""
    A1, A2, theta = 0.013183, 0.249381, 151.8675
    C1, C2, D1, D2 = 0.026526, -0.024942, 0.000025, -0.000123
    R = 8.31446261815324
    alpha = 19 / MW
    x = theta / 298.15
    einstein = x * x * math.exp(x) / (math.exp(x) - 1) ** 2
    cruda = alpha * (3*(A1 + A2*alpha)*R*einstein
                     + (C1 + C2*alpha)*298.15
                     + (D1 + D2*alpha)*298.15**2) * MW
    assert cruda == pytest.approx(165.8, abs=0.1)      # la correlación pura
    k = CP_MEDIDO_298 / cruda
    assert k == pytest.approx(1.081433, abs=1e-5)
    assert abs(1 / k - 1) == pytest.approx(0.0753, abs=0.001)


def test_la_variable_de_similitud_es_la_de_la_molecula():
    """C8H9NO: 19 átomos sobre 135,16 g/mol."""
    alpha = CONDENSED["acetanilide"]["similarity_variable_mol_g"]
    assert alpha == pytest.approx(19 / MW, rel=1e-12)


def test_la_entrada_sigue_marcada_como_estimada():
    """Anclada no es medida: el auditor tiene que seguir avisando."""
    e = CONDENSED["acetanilide"]
    assert e["data_quality"] == "estimated"
    assert "Lastovka" in e["source"]
    assert "Nilsson" in e["uncertainty"] and "Satoh" in e["uncertainty"]


def test_el_rango_del_cp_queda_debajo_de_la_fusion():
    lo, hi = CONDENSED["acetanilide"]["range_K"]
    assert (lo, hi) == (273.15, 373.15)
    assert hi < 388.0 - 10.0        # funde a 388 K


# ── las entalpías de formación, y que no pierdan la fuente ───────────

def test_la_entalpia_de_formacion_de_la_acetanilida_es_la_medida():
    t = _texto_plano(BASE)
    assert "dH_f_solid_298K = -209.4 kJ/mol" in BASE
    assert "Johnson" in t, "falta quién la midió"


def test_la_segunda_determinacion_esta_escrita():
    """Es lo que deja el valor fuera de discusión, así que no se borra."""
    t = _texto_plano(BASE)
    assert "209,5" in t and "Sato-Toshima" in t


def test_la_anilina_ya_cita_fuente():
    t = _texto_plano(BASE)
    assert "dH_f_liq_298K = 31.3 kJ/mol" in BASE
    assert "dH_f_gas_298K = 87.03 kJ/mol" in BASE
    assert "Hatton" in t, "la anilina sigue sin fuente"


def test_la_anilina_cuadra_con_su_calor_de_combustion():
    """C6H7N + 7,75 O2 → 6 CO2 + 3,5 H2O + 0,5 N2, contra los −3393,1 ± 1,0
    que midieron los mismos autores."""
    co2, agua = -393.51, -285.83
    hf = td.get("aniline").dh_f_liq_kJ_mol
    hc = 6 * co2 + 3.5 * agua - hf
    assert hc == pytest.approx(-3393.1, abs=1.5)


def test_la_diferencia_gas_liquido_es_una_vaporizacion_creible():
    a = td.get("aniline")
    dvap = a.dh_f_gas_kJ_mol - a.dh_f_liq_kJ_mol
    assert 50.0 < dvap < 60.0


# ── lo que falta, escrito donde se vea ───────────────────────────────

def test_el_documento_dice_que_falta_la_curva_de_solubilidad():
    t = _texto_plano(DOC).lower()
    assert "solubilidad" in t
    assert "no concuerdan" in t or "no cuadran" in t


def test_el_documento_trae_los_puntos_sueltos_con_su_fuente():
    t = _texto_plano(DOC)
    for n in ("0,47", "0,54", "0,69", "5,4"):
        assert n in t, f"falta el punto {n}"
    for quien in ("Seidell", "Holleman", "Greenish"):
        assert quien in t, f"falta la fuente {quien}"


def test_el_documento_cuantifica_por_que_no_sirven():
    """El factor tres entre tramos es la razón de no ajustar una curva."""
    t = _texto_plano(DOC)
    assert "11,05" in t and "36,85" in t


def test_la_base_avisa_de_que_no_hay_curva_de_solubilidad():
    t = _texto_plano(BASE)
    assert "no hay curva medida cargada" in t

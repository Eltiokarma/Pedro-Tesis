"""steam_tables.py (A1): consistencia interna y dominio. Los valores oficiales
de IAPWS-IF97 los verifica gate_steam_tables.py, que también se corre aquí."""
import pytest

import gate_steam_tables
import steam_tables as st


def test_gate_valores_oficiales_pasa():
    assert gate_steam_tables.main([]) == 0


@pytest.mark.parametrize("P", [1.01325, 4, 10, 40])
def test_saturacion_ida_y_vuelta(P):
    assert st.P_sat_bar(st.T_sat_C(P)) == pytest.approx(P, rel=1e-7)


def test_ebullicion_a_una_atmosfera():
    # 99,97 °C a 1 atm en IF97 (escala ITS-90), no 100 °C exactos.
    assert st.T_sat_C(1.01325) == pytest.approx(99.97, abs=0.01)


def test_vapor_humedo_interpola_en_masa():
    P, x = 7.0, 0.85
    hf, hg = st.liquido_saturado(P).h, st.vapor_saturado(P).h
    assert st.vapor_humedo(P, x).h == pytest.approx(hf + x * (hg - hf), rel=1e-9)
    assert st.calor_latente(P) == pytest.approx(hg - hf)


def test_fases_a_cada_lado_de_la_saturacion():
    P = 10.0
    ts = st.T_sat_C(P)
    assert st.estado_PT(P, ts - 5).h < st.liquido_saturado(P).h
    assert st.estado_PT(P, ts + 5).h > st.vapor_saturado(P).h


@pytest.mark.parametrize("llamada", [
    lambda: st.T_sat_C(0),
    lambda: st.T_sat_C(250),              # supercrítica
    lambda: st.P_sat_bar(400),
    lambda: st.vapor_humedo(5, 1.2),
    lambda: st.estado_PT(10, st.T_sat_C(10)),  # ambigua: falta el título
    lambda: st.estado_PT(10, float("nan")),
])
def test_fuera_de_dominio_avisa(llamada):
    with pytest.raises(ValueError):
        llamada()

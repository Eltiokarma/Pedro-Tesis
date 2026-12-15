"""Pruebas de steam_tables.py (IAPWS-IF97, regiones 1, 2 y 4).

Valores de referencia transcritos de IAPWS R7-97(2012),
https://iapws.org/technical-guidance/release/IF97-Rev (Tablas 5, 15, 35, 36
y punto de verificación de B23, sección 4). Criterio de la norma: el valor
calculado, redondeado a las 9 cifras publicadas, debe ser idéntico.
"""
import math

import pytest

import steam_tables as st

KEYS = ("v_m3_kg", "h_kJ_kg", "u_kJ_kg", "s_kJ_kg_K", "cp_kJ_kg_K", "w_m_s")

TABLE_5 = [  # región 1
    (3.0, 300.0, ("0.100215168e-2", "0.115331273e3", "0.112324818e3",
                  "0.392294792", "0.417301218e1", "0.150773921e4")),
    (80.0, 300.0, ("0.971180894e-3", "0.184142828e3", "0.106448356e3",
                   "0.368563852", "0.401008987e1", "0.163469054e4")),
    (3.0, 500.0, ("0.120241800e-2", "0.975542239e3", "0.971934985e3",
                  "0.258041912e1", "0.465580682e1", "0.124071337e4")),
]
TABLE_15 = [  # región 2
    (0.0035, 300.0, ("0.394913866e2", "0.254991145e4", "0.241169160e4",
                     "0.852238967e1", "0.191300162e1", "0.427920172e3")),
    (0.0035, 700.0, ("0.923015898e2", "0.333568375e4", "0.301262819e4",
                     "0.101749996e2", "0.208141274e1", "0.644289068e3")),
    (30.0, 700.0, ("0.542946619e-2", "0.263149474e4", "0.246861076e4",
                   "0.517540298e1", "0.103505092e2", "0.480386523e3")),
]
TABLE_35 = [(300.0, "0.353658941e-2"), (500.0, "0.263889776e1"), (600.0, "0.123443146e2")]
TABLE_36 = [(0.1, "0.372755919e3"), (1.0, "0.453035632e3"), (10.0, "0.584149488e3")]


def same_9(value, published):
    return f"{value:.8e}" == f"{float(published):.8e}"


PT_ROWS = [(p, T, k, pub, reg) for reg, table in ((1, TABLE_5), (2, TABLE_15))
           for p, T, vals in table for k, pub in zip(KEYS, vals)]


@pytest.mark.parametrize("p, T, key, published, reg", PT_ROWS)
def test_tablas_5_y_15(p, T, key, published, reg):
    props = st.properties_pT(p, T)
    assert props["region"] == reg
    assert same_9(props[key], published), (props[key], published)


@pytest.mark.parametrize("T, published", TABLE_35)
def test_tabla_35_presion_saturacion(T, published):
    assert same_9(st.saturation_pressure_MPa(T), published)


@pytest.mark.parametrize("p, published", TABLE_36)
def test_tabla_36_temperatura_saturacion(p, published):
    assert same_9(st.saturation_temperature_K(p), published)


def test_punto_verificacion_b23():
    assert same_9(st.b23_pressure_MPa(623.15), "0.165291643e2")
    assert same_9(st.b23_temperature_K(16.5291643), "0.623150000e3")


@pytest.mark.parametrize("call", [
    lambda: st.properties_pT(0.0, 300.0),
    lambda: st.properties_pT(-1.0, 300.0),
    lambda: st.properties_pT(101.0, 300.0),
    lambda: st.properties_pT(1.0, 273.0),
    lambda: st.properties_pT(1.0, 1073.2),          # región 5
    lambda: st.properties_pT(50.0, 700.0),          # región 3
    lambda: st.properties_pT(25.0, 640.0),          # región 3
    lambda: st.properties_pT(float("nan"), 300.0),
    lambda: st.properties_pT(1.0, float("inf")),
    lambda: st.properties_pT(True, 300.0),
    lambda: st.properties_pT(1.0, "300"),
    lambda: st.saturation_pressure_MPa(630.0),      # saturación en región 3
    lambda: st.saturation_pressure_MPa(False),
    lambda: st.saturation_temperature_K(20.0),
    lambda: st.saturation_temperature_K(1e-4),
    lambda: st.saturation_properties(),
    lambda: st.saturation_properties(p_MPa=1.0, T_K=400.0),
    lambda: st.properties_ph(50.0, 2000.0),         # región 3
    lambda: st.properties_ph(1.0, 1e5),
    lambda: st.properties_ps(1.0, -5.0),
])
def test_errores_de_dominio(call):
    with pytest.raises(ValueError):
        call()


def test_mensaje_en_espanol():
    with pytest.raises(ValueError, match="región 3"):
        st.region(50.0, 700.0)


@pytest.mark.parametrize("x", [-0.01, 1.01, float("nan"), True])
def test_titulo_fuera_de_rango(x):
    with pytest.raises(ValueError):
        st.properties_px(1.0, x)


@pytest.mark.parametrize("p", [0.01, 0.1, 1.0, 4.0, 10.0, 16.0])
def test_continuidad_frontera_1_4_2(p):
    sat = st.saturation_properties(p_MPa=p)
    Ts = sat["T_K"]
    liq = st.properties_pT(p, Ts * (1 - 1e-12))
    vap = st.properties_pT(p, Ts * (1 + 1e-12))
    assert liq["region"] == 1 and vap["region"] == 2
    assert liq["h_kJ_kg"] == pytest.approx(sat["hf_kJ_kg"], rel=1e-9)
    assert vap["h_kJ_kg"] == pytest.approx(sat["hg_kJ_kg"], rel=1e-9)
    assert st.properties_px(p, 0.0)["h_kJ_kg"] == pytest.approx(sat["hf_kJ_kg"], rel=1e-14)
    assert st.properties_px(p, 1.0)["s_kJ_kg_K"] == pytest.approx(sat["sg_kJ_kg_K"], rel=1e-14)


def test_ph_subenfriado_humedo_sobrecalentado():
    p = 1.0
    sub = st.properties_ph(p, st.properties_pT(p, 350.0)["h_kJ_kg"])
    assert sub["region"] == 1 and sub["quality"] is None
    assert sub["T_K"] == pytest.approx(350.0, rel=1e-12)
    sat = st.saturation_properties(p_MPa=p)
    wet = st.properties_ph(p, sat["hf_kJ_kg"] + 0.3 * sat["hfg_kJ_kg"])
    assert wet["region"] == 4 and wet["quality"] == pytest.approx(0.3, rel=1e-12)
    assert wet["T_K"] == sat["T_K"]
    sup = st.properties_ph(p, st.properties_pT(p, 600.0)["h_kJ_kg"])
    assert sup["region"] == 2 and sup["T_K"] == pytest.approx(600.0, rel=1e-12)
    # Por encima de p_sat(623.15 K) no hay región 4: 1 o 2 según h.
    high = st.properties_ph(40.0, st.properties_pT(40.0, 900.0)["h_kJ_kg"])
    assert high["region"] == 2 and high["T_K"] == pytest.approx(900.0, rel=1e-12)


def test_ps_ida_y_vuelta():
    for p, T in [(0.0005, 300.0), (0.1, 300.0), (5.0, 500.0), (5.0, 800.0),
                 (90.0, 600.0), (90.0, 1000.0)]:
        s = st.properties_pT(p, T)["s_kJ_kg_K"]
        assert st.properties_ps(p, s)["T_K"] == pytest.approx(T, rel=1e-9)


def test_identidades():
    for p, T in [(3.0, 300.0), (0.0035, 700.0), (30.0, 700.0), (0.5, 420.0)]:
        d = st.properties_pT(p, T)
        assert d["h_kJ_kg"] == pytest.approx(d["u_kJ_kg"] + 1000.0 * p * d["v_m3_kg"], rel=1e-12)
        dT = 1e-3
        num = (st.properties_pT(p, T + dT)["h_kJ_kg"] - st.properties_pT(p, T - dT)["h_kJ_kg"]) / (2 * dT)
        assert num == pytest.approx(d["cp_kJ_kg_K"], rel=1e-6)
    for T in (273.15, 300.0, 400.0, 500.0, 623.15):
        assert st.saturation_temperature_K(st.saturation_pressure_MPa(T)) == pytest.approx(T, rel=1e-9)


def test_fraccion_de_revaporizado_por_balance_de_entalpia():
    """Condensado saturado a 1 MPa que se expande a 0.1 MPa.

    A mano: f = (hf(1 MPa) - hf(0.1 MPa)) / hfg(0.1 MPa). Con valores
    calculados por IF97 y redondeados a mano (no son filas publicadas en
    R7-97): hf = 762.683 y 417.436 kJ/kg, hfg = 2257.51 kJ/kg,
    f = 345.247 / 2257.51 = 0.15293. Comprueba el balance, no la norma.
    """
    hf_hi = st.saturation_properties(p_MPa=1.0)["hf_kJ_kg"]
    low = st.saturation_properties(p_MPa=0.1)
    assert hf_hi == pytest.approx(762.683, abs=1e-3)
    assert low["hf_kJ_kg"] == pytest.approx(417.436, abs=1e-3)
    assert low["hfg_kJ_kg"] == pytest.approx(2257.51, abs=1e-2)
    flash = st.properties_ph(0.1, hf_hi)
    assert flash["region"] == 4
    assert flash["quality"] == pytest.approx(0.15293, abs=1e-5)


def test_cotejo_con_paquete_iapws():
    iapws97 = pytest.importorskip("iapws.iapws97")
    import numpy as np
    for T in np.linspace(273.15, 623.15, 12):
        ps = st.saturation_pressure_MPa(T)
        assert ps == pytest.approx(iapws97._PSat_T(T), rel=1e-12)
        for p in np.geomspace(ps, 100.0, 8):
            p = min(float(p), 100.0)
            mine, ref = st.properties_pT(p, float(T)), iapws97._Region1(float(T), p)
            for k, r in (("v_m3_kg", "v"), ("h_kJ_kg", "h"), ("s_kJ_kg_K", "s"), ("cp_kJ_kg_K", "cp")):
                assert mine[k] == pytest.approx(float(ref[r]), rel=1e-9)
    for T in np.linspace(300.0, 1073.15, 12):
        top = st.saturation_pressure_MPa(T) * 0.999 if T <= 623.15 else (
            st.b23_pressure_MPa(T) if T <= 863.15 else 100.0)
        for p in np.geomspace(1e-4, top, 8):
            p = min(float(p), float(top))
            mine, ref = st.properties_pT(p, float(T)), iapws97._Region2(float(T), p)
            for k, r in (("v_m3_kg", "v"), ("h_kJ_kg", "h"), ("s_kJ_kg_K", "s"), ("cp_kJ_kg_K", "cp")):
                assert mine[k] == pytest.approx(float(ref[r]), rel=1e-9)


def test_gate_reporta_exito(tmp_path):
    import gate_steam_tables as gate
    out = tmp_path / "gate.json"
    assert gate.main(["--out", str(out)]) == 0
    assert gate.main(["--out", str(out)]) == 2   # no sobrescribe sin --overwrite
    assert gate.main(["--out", str(out), "--overwrite"]) == 0


def test_ph_justo_sobre_p_sat_maxima():
    """Entre p_sat(623.15 K) y p_B23(623.15 K) (≈2e-11 MPa) no debe fallar."""
    p = st.P_SAT_MAX_MPA * (1 + 1e-13)
    assert st.properties_ph(p, 1500.0)["region"] == 1
    assert st.properties_ph(p, 2700.0)["region"] == 2

"""A5 — indicadores del lazo de vapor y comparador de medidas de ahorro.

Cada indicador se compara con un cálculo a mano hecho con las corrientes
del ejemplo `lazo_vapor_lacteo` (no con el propio módulo), y cada medida
con su signo y su orden de magnitud esperable.  Ver
docs/A5_AHORRO_VAPOR.md.
"""
import copy
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import steam_savings as ss  # noqa: E402

KGH = 8760.0 / 1000.0
PCI = 802.31 / 16.043 * 1000.0         # kJ/kg CH4, el mismo de A4


def _kgh(s):
    return s.mass_flow / KGH


@pytest.fixture(scope="module")
def base():
    import examples_registry as reg
    import flowsheet_solver as F
    fs = reg.load_example("lazo_vapor_lacteo")
    res = F.solve(fs)
    S = {s.name: s for s in fs.streams.values()}
    B = {b.name: b for b in fs.blocks.values()}
    return fs, res, S, B


@pytest.fixture(scope="module")
def comp(base):
    fs = base[0]
    antes = json.dumps(fs.to_dict(), sort_keys=True, default=str)
    c = ss.comparar(fs)
    despues = json.dumps(fs.to_dict(), sort_keys=True, default=str)
    return c, antes == despues


def _fila(comp, clave):
    return next(f for f in comp[0]["medidas"] if f["clave"] == clave)


def _pct(comp, clave):
    f = _fila(comp, clave)
    return 100.0 * f["dcombustible_kgh"] / comp[0]["base"]["ind"][
        "combustible_kgh"]


# ── indicadores contra cálculo a mano ──────────────────────────────────
def test_detecta_el_lazo(base):
    fs, res, S, B = base
    lz = ss.detectar_lazo(fs)
    assert lz["caldera"].name == "B-101"
    assert lz["economizador"].name == "E-108"
    assert [b.name for b in lz["desaireadores"]] == ["DA-101"]
    assert sorted(b.name for b in lz["tanques_flash"]) == ["V-201", "V-202"]
    assert [s.name for s in lz["makeup"]] == ["S-211 makeup"]


def test_sin_lazo_no_hay_indicadores():
    import examples_registry as reg
    import flowsheet_solver as F
    fs = reg.load_example("pasteurizer")
    F.solve(fs)
    assert ss.detectar_lazo(fs) is None
    assert ss.indicadores(fs) is None
    assert ss.comparar(fs)["base"] is None


def test_eficiencia_directa_a_mano(base):
    """η = Q_agua/(m_CH4·PCI); Q_agua por las entalpías de las corrientes
    (vapor + purga − alimentación antes del economizador) y m_CH4 por el
    carbono de los humos declarados.  El A4 da 94,2 %."""
    import stream_enthalpy as se
    fs, res, S, B = base
    H = se.stream_enthalpy_kW
    q = (H(S["S-101 vapor caldera"]) + H(S["S-219 purga"])
         - H(S["S-217 alimentación caldera"]))
    humos = S["S-220 gases de combustión"]
    w = humos.composition["carbon dioxide"]
    m_ch4_kg_s = humos.mass_flow * 1000 / (8760 * 3600) * w * 16.0425 \
        / 44.0095
    eta = q / (m_ch4_kg_s * PCI)
    ind = ss.indicadores(fs)
    assert ind["Q_agua_kW"] == pytest.approx(q, abs=0.01)
    assert ind["eta_directa"] == pytest.approx(eta, rel=1e-4)
    assert eta == pytest.approx(0.942, abs=0.001)


def test_eficiencia_por_chimenea_a_mano(base):
    """η = 1 − g·(h(150 °C) − h(25 °C))/PCI con g = M_CO2/(M_CH4·w_CO2).
    Como el caudal de humos del ejemplo salió de ese mismo balance, las dos
    η coinciden."""
    from stream_enthalpy import specific_enthalpy_kJ_kg as h
    fs, res, S, B = base
    comp = S["S-220 gases de combustión"].composition
    g = 44.0095 / (16.0425 * comp["carbon dioxide"])
    assert g == pytest.approx(20.70, abs=0.01)     # A4 §5
    eta = 1 - g * (h(comp, 150.0, "vapor") - h(comp, 25.0, "vapor")) / PCI
    ind = ss.indicadores(fs)
    assert ind["eta"] == pytest.approx(eta, rel=1e-9)
    assert ind["eta"] == pytest.approx(ind["eta_directa"], abs=1e-5)


def test_retorno_makeup_purga_y_flash_a_mano(base):
    fs, res, S, B = base
    ind = ss.indicadores(fs)
    vapor = _kgh(S["S-101 vapor caldera"])
    alim = _kgh(S["S-217 alimentación caldera"])
    assert ind["vapor_kgh"] == pytest.approx(vapor)
    assert ind["retorno_kgh"] == pytest.approx(_kgh(S["S-209 retorno al DA"]))
    assert ind["retorno_pct"] == pytest.approx(
        100 * _kgh(S["S-209 retorno al DA"]) / vapor)
    assert ind["makeup_pct"] == pytest.approx(
        100 * _kgh(S["S-211 makeup"]) / alim)
    assert ind["purga_pct"] == pytest.approx(5.0, abs=1e-9)
    assert ind["flash_recuperado_kgh"] == pytest.approx(
        _kgh(S["S-201 revaporizado"]))
    assert ind["flash_recuperado_kgh"] == pytest.approx(6.833, abs=1e-3)
    assert ind["flash_venteado_kgh"] == pytest.approx(
        _kgh(S["S-205 venteo V-202"]))


def test_costo_del_vapor_a_mano(base):
    """USD/t = (combustible·precio + kWh de bombas·precio + makeup·precio
    del agua)/vapor, con los precios de econ_defaults (perfil PE_2024)."""
    import econ_defaults as ed
    fs, res, S, B = base
    p = ed.get_utility_prices()
    ind = ss.indicadores(fs)
    comb_t = ind["combustible_kgh"] * KGH
    w = sum(abs(B[n].duty) for n in ("P-101", "P-102", "P-201"))
    kwh = w * 8760 / 0.85                 # η motor del servicio electricity
    total = (comb_t * p["fuel_gas"]["price"]
             + kwh * p["electricity"]["price"]
             + _kgh(S["S-211 makeup"]) * KGH * ss.PRECIO_AGUA_DEFAULT)
    assert ind["costo_total_usd_a"] == pytest.approx(total, rel=1e-9)
    assert ind["costo_vapor_usd_t"] == pytest.approx(
        total / (_kgh(S["S-101 vapor caldera"]) * KGH), rel=1e-9)
    # El combustible pesa ~98 %: el vapor cuesta ≈ precio/(t vapor por t gas)
    assert 14.0 < ind["costo_vapor_usd_t"] < 17.0


def test_eta_supuesta_sin_humos():
    import examples_registry as reg
    import flowsheet_solver as F
    fs = reg.load_example("boiler_ft")
    F.solve(fs)
    ind = ss.indicadores(fs)
    assert ind["eta"] == ss.ETA_SUPUESTA and ind["eta_supuesta"]
    assert any("supuesta" in a for a in ind["avisos"])


# ── comparador ─────────────────────────────────────────────────────────
def test_comparar_no_modifica_el_flowsheet(comp):
    assert comp[1]


def test_base_re_resuelto_y_cerrado(comp, base):
    """El base re-resuelto (con el lazo cerrado) sale con el mismo estado
    que el ejemplo tal cual."""
    rb = comp[0]["base"]
    assert rb["estado"] == base[1].overall_status
    assert rb["estado"] != "error"
    assert rb["cierre"]["residuo_masa_tma"] < 1e-5


def test_seis_medidas_y_estados(comp):
    est = {f["clave"]: f["estado_base"] for f in comp[0]["medidas"]}
    assert est == {"flash": "presente", "retorno": "ausente",
                   "trampas": "presente", "economizador": "presente",
                   "purga": "ausente", "aislamiento": "presente"}


def test_variantes_resuelven_y_cierran_masa(comp, base):
    """Ninguna variante queda en error ni con desbalance; solo la trampa
    fallada agrega avisos (los suyos)."""
    estado_base = base[1].overall_status
    for f in comp[0]["medidas"]:
        for k in ("sin", "con"):
            v = f.get(k)
            if not v:
                continue
            assert v["errores_masa"] == [], (f["clave"], k)
            assert v["cierre"]["residuo_masa_tma"] < 1e-4, (f["clave"], k)
            if f["clave"] == "trampas" and k == "sin":
                assert v["estado"] == "warning"    # la trampa fallada avisa
            else:
                assert v["estado"] == estado_base, (f["clave"], k)


@pytest.mark.parametrize("clave", ["flash", "retorno", "trampas",
                                   "economizador", "purga", "aislamiento"])
def test_cada_medida_ahorra(comp, clave):
    f = _fila(comp, clave)
    assert f["ahorro_usd_a"] > 0
    assert f["dcombustible_kgh"] > 0


@pytest.mark.parametrize("clave,lo,hi", [
    ("retorno", 1.0, 4.0),       # 15 % más de retorno a 108 °C
    ("economizador", 3.0, 6.0),  # humos 230 → 150 °C: η 90,5 → 94,2 %
    ("purga", 0.5, 3.0),         # purga 5 %: ~1–2 % del combustible
    ("aislamiento", 2.0, 15.0),  # 10 m desnudos por cabezal (supuesto)
])
def test_orden_de_magnitud_relativo(comp, clave, lo, hi):
    """Las que escalan con el lazo entero, en % del combustible (no
    dependen del tamaño de la planta)."""
    assert lo < _pct(comp, clave) < hi


def _h_vapor_sat(P_bar):
    import steam_tables as stt
    from stream_enthalpy import specific_enthalpy_kJ_kg as h
    T = stt.saturation_temperature_K(P_bar / 10.0) - 273.15
    return h({"water": 1.0}, T, "vapor", pressure_bar=P_bar)


def test_flash_y_trampa_cuestan_lo_que_cuesta_su_vapor(comp, base):
    """Revaporizado venteado y fuga de la trampa: el combustible extra es
    el de generar ese vapor desde makeup a 15 °C,
    m·(h_g(P) − h_l(15 °C))/(η·PCI).  No depende del tamaño del lazo."""
    from stream_enthalpy import specific_enthalpy_kJ_kg as h
    fs, res, S, B = base
    h15 = h({"water": 1.0}, 15.0, "liquid")
    eta = comp[0]["base"]["ind"]["eta"]
    casos = {
        "flash": (_kgh(S["S-202 revaporizado al LP"]), 2.013),
        "trampas": (24.24 * (11.013 * 14.503774) * (1 / 16) ** 2
                    * 0.45359237, 11.013),
    }
    for clave, (m, P) in casos.items():
        q = m / 3600 * (_h_vapor_sat(P) - h15)
        assert _fila(comp, clave)["dcombustible_kgh"] == pytest.approx(
            q / (eta * PCI) * 3600, rel=0.15), clave


def test_economizador_a_mano(comp, base):
    """Sin economizador: mismo vapor y makeup; combustible = Q_agua/(η·PCI)
    con η de la chimenea a 230 °C."""
    from stream_enthalpy import specific_enthalpy_kJ_kg as h
    fs, res, S, B = base
    f = _fila(comp, "economizador")
    sin, con = f["sin"]["ind"], f["con"]["ind"]
    assert sin["vapor_kgh"] == pytest.approx(con["vapor_kgh"], abs=1e-6)
    assert f["dmakeup_kgh"] == pytest.approx(0.0, abs=1e-6)
    comp_g = S["S-220 gases de combustión"].composition
    g = 44.0095 / (16.0425 * comp_g["carbon dioxide"])
    eta230 = 1 - g * (h(comp_g, 230.0, "vapor") - h(comp_g, 25.0, "vapor")) \
        / PCI
    assert sin["eta"] == pytest.approx(eta230, rel=1e-9)
    assert sin["combustible_kgh"] == pytest.approx(
        con["Q_agua_kW"] / (eta230 * PCI) * 3600, rel=1e-4)


def test_retorno_a_mano(comp, base):
    """95 % en vez de 80 % del condensado recogido (S-208): el makeup baja
    0,15·S-208 más la purga que ya no hace falta, y el combustible baja lo
    que cuesta calentar ese makeup de 15 °C a la T del retorno."""
    from stream_enthalpy import specific_enthalpy_kJ_kg as h
    fs, res, S, B = base
    f = _fila(comp, "retorno")
    sin, con = f["sin"]["ind"], f["con"]["ind"]
    m208 = _kgh(S["S-208 retorno"])
    d_purga = sin["purga_kgh"] - con["purga_kgh"]
    assert f["dmakeup_kgh"] == pytest.approx(0.15 * m208 + d_purga,
                                             rel=0.002)
    assert con["retorno_pct"] > sin["retorno_pct"] + 10
    T = S["S-208 retorno"].temperature
    W = {"water": 1.0}
    q = 0.15 * m208 / 3600 * (h(W, T, "liquid") - h(W, 15.0, "liquid"))
    assert f["dcombustible_kgh"] == pytest.approx(
        q / (con["eta"] * PCI) * 3600, rel=0.15)


def test_trampa_fallada_a_mano(comp):
    """La fuga es la de Napier/DOE #1: 24,24·P[psia]·D²[in] lb/h con
    D = 1/16 in a 11,013 bar a (≈ 6,9 kg/h).  El makeup sube la fuga más
    la purga extra que pide el vapor de más."""
    f = _fila(comp, "trampas")
    w_doe = 24.24 * (11.013 * 14.503774) * (1 / 16) ** 2 * 0.45359237
    assert w_doe == pytest.approx(6.86, abs=0.01)
    sin, con = f["sin"]["ind"], f["con"]["ind"]
    d_purga = sin["purga_kgh"] - con["purga_kgh"]
    assert f["dmakeup_kgh"] == pytest.approx(w_doe + d_purga, rel=0.01)
    assert sin["perdidas_agua_kgh"]["S-A5 descarga trampa fallada"] == \
        pytest.approx(w_doe, rel=1e-3)


def test_flash_a_mano(comp, base):
    """Sin recuperar, el revaporizado de V-201 se ventea: el makeup sube
    ese caudal (más la purga extra) y el vapor generado sube algo más que
    él (el vapor LP tiene que salir de la caldera)."""
    fs, res, S, B = base
    f = _fila(comp, "flash")
    sin, con = f["sin"]["ind"], f["con"]["ind"]
    m_fl = _kgh(S["S-202 revaporizado al LP"])
    d_purga = sin["purga_kgh"] - con["purga_kgh"]
    assert sin["flash_recuperado_kgh"] == pytest.approx(0.0, abs=1e-9)
    assert f["dmakeup_kgh"] == pytest.approx(m_fl + d_purga, rel=0.01)
    assert m_fl < f["dvapor_kgh"] < 1.3 * m_fl


def test_purga_a_mano(comp, base):
    """Flash al LP + placas: se recupera la energía de la purga sobre la T
    del drenaje (makeup + 20 K).  Δcombustible ≈ m_purga·(h_f(P_caldera)
    − h_l(T_drenaje))/(η·PCI)."""
    import steam_tables as stt
    from stream_enthalpy import specific_enthalpy_kJ_kg as h
    fs, res, S, B = base
    f = _fila(comp, "purga")
    sin, con = f["sin"]["ind"], f["con"]["ind"]
    W = {"water": 1.0}
    hf = h(W, stt.saturation_temperature_K(1.1013) - 273.15, "liquid")
    q = sin["purga_kgh"] / 3600 * (hf - h(W, 35.0, "liquid"))
    assert f["dcombustible_kgh"] == pytest.approx(
        q / (con["eta"] * PCI) * 3600, rel=0.10)
    assert con["flash_recuperado_kgh"] > sin["flash_recuperado_kgh"]


def test_aislamiento_por_correlacion(comp):
    f = _fila(comp, "aislamiento")
    assert f["modelo"].startswith("correlación")
    ais = f["aislamiento"]
    for t in ais["tramos"]:
        assert 0 < t["Q_aislado_kW"] < 0.15 * t["Q_desnudo_kW"]


# ── correlación de pérdidas de tubería ────────────────────────────────
@pytest.mark.parametrize("dn,psig,doe", [
    (25, 15, 140), (25, 150, 285), (50, 150, 480), (100, 150, 850),
    (100, 600, 1500), (300, 300, 2910),
])
def test_tuberia_desnuda_frente_a_la_tabla_del_doe(dn, psig, doe):
    """DOE Steam Tip Sheet #2, MMBtu/año por 100 ft de tubería desnuda
    (75 °F, sin viento, 8 760 h).  La tabla se cita DE MEMORIA, sin página:
    es una comparación de consistencia, no una verificación."""
    import steam_tables as stt
    P = (psig + 14.696) * 0.0689476
    T = stt.saturation_temperature_K(P / 10.0) - 273.15
    w_m = doe * 1e6 / 8760 * 0.29307107 / 30.48
    assert ss.perdida_desnuda_W_m(dn, T) == pytest.approx(w_m, rel=0.20)


def test_churchill_chu_a_mano():
    """Cilindro de 60,3 mm a 185,6 °C en aire a 23,9 °C (película a
    377,9 K): Ra y Nu calculados aparte con las propiedades de la tabla."""
    import math
    Tf = 0.5 * (185.6 + 23.9) + 273.15
    nu, k, pr = ss._aire(Tf)
    ra = 9.80665 / Tf * (185.6 - 23.9) * 0.0603 ** 3 / (nu * nu / pr)
    nu_d = (0.60 + 0.387 * ra ** (1 / 6)
            / (1 + (0.559 / pr) ** (9 / 16)) ** (8 / 27)) ** 2
    assert ss.h_conv_cilindro(0.0603, 185.6) == pytest.approx(
        nu_d * k / 0.0603, rel=1e-12)
    assert 1e5 < ra < 1e7 and 6 < nu_d * k / 0.0603 < 10
    assert math.isclose(ss.h_conv_cilindro(0.0603, 20.0), 0.0)


def test_aislado_reduce_cerca_del_90_por_ciento():
    """DOE #2 (de memoria): el aislamiento reduce la pérdida ~90 %."""
    for dn in (25, 50, 100):
        r = ss.perdida_aislada_W_m(dn, 185.6) / ss.perdida_desnuda_W_m(
            dn, 185.6)
        assert 0.03 < r < 0.12


def test_informe_de_texto(comp):
    txt = ss.informe_texto(comp[0], titulo="prueba")
    assert "## Indicadores del caso base" in txt
    assert "## Comparador" in txt
    for f in comp[0]["medidas"]:
        assert f["nombre"] in txt
    assert "correlación, no re-resuelto" in txt


def test_demanda_cruza_el_mismo_lado_de_un_intercambiador():
    """steam_station.propagate_demand_upstream (A5): el caudal pedido a la
    salida de carcasa de unas placas sube a su entrada de carcasa y sigue
    por la bomba hasta el makeup; el lado de tubos no se toca."""
    from flowsheet_model import Block, Flowsheet, Stream
    import steam_station as sst
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="E", eq_type="Heat exch. — flat plate",
                          S=1.0),
                 2: Block(id=2, name="P", eq_type="Pump — centrifugal",
                          S=1.0)}

    def st(i, src, sp, dst, dp, m, **kw):
        fs.streams[i] = Stream(id=i, name=f"s{i}", src=src, dst=dst,
                               src_port=sp, dst_port=dp, mass_flow=m,
                               composition={"water": 1.0},
                               main_component="water", **kw)
    st(10, 0, "", 2, "succion", 5.0)
    st(11, 2, "descarga", 1, "shell_in", 5.0)
    st(12, 1, "shell_out", 0, "", 5.0)
    st(13, 0, "", 1, "tube_in", 3.0, mass_flow_locked=True)
    st(14, 1, "tube_out", 0, "", 3.0)
    ch = sst.propagate_demand_upstream(fs, fs.streams[12], 7.0)
    assert {n for n, _ in ch} == {"s11", "s10"}
    assert fs.streams[10].mass_flow == 7.0
    assert fs.streams[13].mass_flow == 3.0
    # Un caudal fijado por el usuario detiene la propagación.
    fs.streams[10].mass_flow_locked = True
    sst.propagate_demand_upstream(fs, fs.streams[12], 9.0)
    assert fs.streams[11].mass_flow == 9.0 and fs.streams[10].mass_flow == 7.0

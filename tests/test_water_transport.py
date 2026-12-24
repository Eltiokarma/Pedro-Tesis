"""A2.5: viscosidad IAPWS 2008 y ρ, Cp, μ del agua pura en el inspector.

Clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md):
- Tabla 4 de IAPWS R12-08: reproducción publicada (μ̄2 = 1, entradas T y ρ).
- Paquete `iapws`: comparación ejecutada contra otra implementación de la
  misma norma (no es comparación entre simuladores).
- v y cp de IF97 ya los verifica gate_steam_tables.py (Tablas 5 y 15).
"""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import water_transport as wt  # noqa: E402

# IAPWS R12-08, Tabla 4: (T [K], ρ [kg/m³], μ [µPa·s]) con μ̄2 = 1.
TABLA_4 = [
    (298.15, 998.0, "889.735100"),
    (298.15, 1200.0, "1437.649467"),
    (373.15, 1000.0, "307.883622"),
    (433.15, 1.0, "14.538324"),
    (433.15, 1000.0, "217.685358"),
    (873.15, 1.0, "32.619287"),
    (873.15, 100.0, "35.802262"),
    (873.15, 600.0, "77.430195"),
    (1173.15, 1.0, "44.217245"),
    (1173.15, 100.0, "47.640433"),
    (1173.15, 400.0, "64.154608"),
]


@pytest.mark.parametrize("T_K, rho, publicado", TABLA_4)
def test_viscosidad_tabla_4_r12_08(T_K, rho, publicado):
    mu_uPa_s = wt.viscosity_Pa_s(T_K, rho) * 1e6
    assert f"{mu_uPa_s:.6f}" == publicado


def test_viscosidad_rechaza_estados_invalidos():
    for T_K, rho in ((0.0, 1.0), (300.0, 0.0), (float("nan"), 1.0)):
        with pytest.raises(ValueError):
            wt.viscosity_Pa_s(T_K, rho)


def test_cotejo_con_paquete_iapws():
    iapws97 = pytest.importorskip("iapws.iapws97")
    estados = [(0.1013, 298.15), (6.0, 393.15), (6.0, 723.15), (1.0, 453.15),
               (0.01, 400.0), (25.0, 700.0), (10.0, 1000.0)]
    for p_MPa, T_K in estados:
        ref = iapws97.IAPWS97(P=p_MPa, T=T_K)
        fase = "liquid" if ref.region == 1 else "vapor"
        got = wt.pure_water_display_properties(
            {"water": 1.0}, "", T_K - 273.15, p_MPa * 10.0, fase)
        assert got is not None
        assert got["rho"] == pytest.approx(ref.rho, rel=1e-9)
        assert got["cp"] == pytest.approx(ref.cp, rel=1e-9)
        assert got["mu"] == pytest.approx(ref.mu, rel=1e-9)


def test_vapor_bajo_saturacion_se_evalua_saturado_a_T():
    import steam_tables as st
    got = wt.pure_water_display_properties({"water": 1.0}, "", 200.0, 25.0, "vapor")
    sat = st.saturation_properties(T_K=473.15)
    assert got["rho"] == pytest.approx(1.0 / sat["vg_m3_kg"], rel=1e-12)
    assert "saturado" in got["state_note"]


@pytest.mark.parametrize("comp, T_C, p_bar, fase", [
    ({"water": 0.75, "methane": 0.25}, 400.0, 25.0, "gas"),   # mezcla
    ({"water": 1.0 - 2e-6, "methane": 2e-6}, 400.0, 25.0, "gas"),  # > 1 ppm
    ({"water": 1.0}, 150.0, 5.0, "two_phase"),                 # bifásica
    ({"water": 1.0}, 450.0, None, "vapor"),                    # sin presión
    ({"water": 1.0}, 900.0, 10.0, "vapor"),                    # T > 800 °C
    ({"water": 1.0}, 360.0, 200.0, "liquid"),                  # región 3
])
def test_fuera_de_agua_pura_o_dominio_conserva_el_modelo(comp, T_C, p_bar, fase):
    assert wt.pure_water_display_properties(comp, "", T_C, p_bar, fase) is None


def test_traza_bajo_1_ppm_cuenta_como_agua_pura():
    comp = {"water": 1.0 - 5e-7, "methane": 5e-7}
    assert wt.pure_water_display_properties(comp, "", 450.0, 60.0, "vapor") is not None

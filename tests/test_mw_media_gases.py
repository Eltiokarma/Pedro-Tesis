"""M media de mezclas gaseosas con fracciones másicas (docs/MASA_MOLAR_SOLIDOS.md §7).

Con fracciones MÁSICAS wᵢ, la masa molar media es M = Σwᵢ/Σ(wᵢ/Mᵢ)
(= Σyᵢ·Mᵢ con fracciones molares).  Antes la ρ de gas del dimensionamiento
y del ΔP de tuberías usaba Σwᵢ·Mᵢ.  Además el polvo no aporta moles al gas
ideal: viaja como masa sin presión parcial.  Una sola implementación:
``thermo_db.mixture_molar_mass`` / ``thermo_db.ideal_gas_density``.
"""
import math

import pytest

import components
import compressor_thermo
import equipment_sizing
import pressure_drop
import thermo_db

R = 8.314
M_H2, M_CH4 = 2.016, 16.04       # thermo_db (comprobado abajo)


@pytest.fixture(autouse=True)
def _limpia_huecos():
    thermo_db.reset_property_gaps()
    yield
    thermo_db.reset_property_gaps()


def test_h2_ch4_50_50_en_masa_contra_calculo_a_mano():
    assert thermo_db.mw_g_mol("hydrogen") == M_H2
    assert thermo_db.mw_g_mol("methane") == M_CH4
    comp = {"hydrogen": 0.5, "methane": 0.5}
    # A mano, por gramo de mezcla: n_H2 = 0,5/2,016 = 0,248016 mol ;
    # n_CH4 = 0,5/16,04 = 0,031172 ; M = 1/(0,248016 + 0,031172)
    # = 1/0,279188 = 3,58182 g/mol.
    m = thermo_db.mixture_molar_mass(comp)
    assert m == pytest.approx(1.0 / (0.5 / M_H2 + 0.5 / M_CH4), rel=1e-12)
    assert m == pytest.approx(3.58182, abs=5e-5)
    # Igual a Σyᵢ·Mᵢ con las fracciones molares.
    n = {"hydrogen": 0.5 / M_H2, "methane": 0.5 / M_CH4}
    y = {c: v / sum(n.values()) for c, v in n.items()}
    assert m == pytest.approx(y["hydrogen"] * M_H2 + y["methane"] * M_CH4,
                              rel=1e-12)
    # El promedio de antes, Σwᵢ·Mᵢ = 9,028 g/mol: +152 %.
    m_antes = 0.5 * M_H2 + 0.5 * M_CH4
    assert m_antes / m - 1.0 == pytest.approx(1.5205, abs=1e-3)


def test_rho_de_gas_y_delta_p_usan_la_m_correcta():
    comp = {"hydrogen": 0.5, "methane": 0.5}
    T_K, P_Pa = 300.0, 20e5
    m = 1.0 / (0.5 / M_H2 + 0.5 / M_CH4)
    rho_mano = P_Pa * m * 1e-3 / (R * T_K)
    assert pressure_drop._density_kg_m3(comp, T_K, "gas", P_Pa) == \
        pytest.approx(rho_mano, rel=1e-12)
    assert thermo_db.ideal_gas_density(comp, T_K, P_Pa) == \
        pytest.approx(rho_mano, rel=1e-12)

    class _S:
        composition = comp
        main_component = "hydrogen"
        phase = "gas"
        temperature = T_K - 273.15
        pressure_bar = P_Pa / 1e5
        mass_flow = 5000.0                       # t/a
        is_pipe = True
        pipe_length_m = 100.0
        pipe_diameter_m = 0.05
        pipe_K_local = 0.0
    assert equipment_sizing._rho_estimate(_S()) == pytest.approx(
        rho_mano, rel=1e-12)
    # ΔP compresible: la ρ de entrada (de la velocidad) es la de gas ideal
    # con la M correcta.
    res = pressure_drop.stream_pressure_drop(_S())
    m_kg_s = 5000.0 * 1000.0 / (8760 * 3600)
    area = math.pi * 0.05 ** 2 / 4
    assert m_kg_s / (rho_mano * area) == pytest.approx(res["velocity_in"],
                                                       rel=1e-12)


def test_solido_excluido_de_la_fase_gas():
    # Criterio: Tb ≥ 1000 °C (components.py marca 99999 a lo que no hierve)
    # o sin Tc y con ρ de condensado en data/condensed_density.json.
    assert thermo_db.is_nonvolatile("silica")            # Tb 99999
    assert thermo_db.is_nonvolatile("sodium_chloride")   # Tb 1465 °C
    assert thermo_db.is_nonvolatile("sucrose")           # se descompone
    for gas in ("nitrogen", "co2", "water", "methane", "crude_oil"):
        assert not thermo_db.is_nonvolatile(gas), gas
    comp = {"nitrogen": 0.80, "co2": 0.18, "silica": 0.02}
    m_n2, m_co2 = thermo_db.mw_g_mol("nitrogen"), thermo_db.mw_g_mol("co2")
    m_gas = 0.98 / (0.80 / m_n2 + 0.18 / m_co2)
    assert thermo_db.mixture_molar_mass(comp, gas_phase=True) == \
        pytest.approx(m_gas, rel=1e-12)
    # Sin gas_phase la sílice sí cuenta (M de la corriente entera, p. ej.
    # para el flujo molar).
    assert thermo_db.mixture_molar_mass(comp) == pytest.approx(
        1.0 / (0.80 / m_n2 + 0.18 / m_co2 + 0.02 / 60.08), rel=1e-12)
    # ρ: el polvo es masa sin presión parcial.  Sílice sin ρ de sólido: se
    # desprecia su volumen → ṁ/ρ = caudal del gas solo.
    T_K, P_Pa = 458.15, 101300.0
    rho_g = P_Pa * m_gas * 1e-3 / (R * T_K)
    rho = thermo_db.ideal_gas_density(comp, T_K, P_Pa)
    assert rho == pytest.approx(rho_g / 0.98, rel=1e-12)
    # Con ρ de sólido (caliza, 2710 kg/m³) entra su volumen.
    comp2 = {"nitrogen": 0.90, "limestone": 0.10}
    rho_g2 = P_Pa * m_n2 * 1e-3 / (R * T_K)
    assert thermo_db.ideal_gas_density(comp2, T_K, P_Pa) == pytest.approx(
        1.0 / (0.90 / rho_g2 + 0.10 / 2710.0), rel=1e-12)
    # Solo sólido: no hay gas.
    assert thermo_db.ideal_gas_density({"silica": 1.0}, T_K, P_Pa) is None
    assert thermo_db.property_gaps() == []


def test_misma_funcion_en_compresor_y_components():
    comp = {"hydrogen": 0.5, "methane": 0.5}
    m = thermo_db.mixture_molar_mass(comp)
    assert compressor_thermo.mixture_molecular_weight(comp) == m
    assert components.mw_mix(comp) == pytest.approx(m, rel=1e-12)
    # El compresor sigue siendo estricto: sin M de una especie, None.
    assert compressor_thermo.mixture_molecular_weight(
        {"hydrogen": 0.5, "especie_sin_m": 0.5}) is None


def test_no_queda_promedio_aritmetico_de_m_en_el_codigo():
    """Guarda: ningún módulo vuelve a sumar wᵢ·Mᵢ para la M media."""
    import pathlib
    import re
    raiz = pathlib.Path(__file__).resolve().parent.parent
    patron = re.compile(r"\+=\s*w\w*\s*\*\s*(mw|co\.mw|comp\.mw)\b")
    hallados = []
    for f in raiz.glob("*.py"):
        for i, linea in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if patron.search(linea):
                hallados.append(f"{f.name}:{i}: {linea.strip()}")
    assert hallados == []

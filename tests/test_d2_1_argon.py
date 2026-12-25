"""D2.1 — Cp de gas del argón en thermo_db y aire con Ar en `axial_compressor`.

Fuente: NIST Chemistry WebBook SRD 69, argón, Shomate de fase gas
(298–6000 K): A = 20,786 J/(mol·K) y B…E despreciables (Chase 1998,
NIST-JANAF, 4.ª ed.). Es 5/2·R: gas ideal monoatómico. Ver
docs/D2_COMPRESOR_AXIAL.md.
"""
import copy

import pytest

import examples_registry
import stream_enthalpy
import thermo_db
from flowsheet_model import SEC_PER_YEAR

CP_AR_NIST = 20.786            # J/(mol·K), A de la Shomate de NIST
R = 8.314462618                # J/(mol·K), CODATA 2018 (exacta en el SI)
X_AR_AIRE = 0.00934            # fracción molar, U.S. Standard Atmosphere 1976


@pytest.mark.parametrize("T_K", [100.0, 288.15, 298.15, 500.0, 1000.0,
                                 2500.0, 6000.0])
def test_cp_gas_del_argon_es_el_de_nist_a_toda_T(T_K):
    ar = thermo_db.get("argon")
    assert ar.cp_J_mol_K(T_K, "gas") == pytest.approx(CP_AR_NIST, abs=1e-12)


def test_cp_del_argon_es_cinco_medios_de_R():
    # El valor tabulado por NIST redondea 5/2·R = 20,78616 a 5 cifras.
    assert CP_AR_NIST == pytest.approx(2.5 * R, abs=2e-4)


def test_cp_masico_del_argon():
    # 20,786 / 39,948 = 0,52033 kJ/(kg·K)
    cp = thermo_db.cp_kJ_kg_K("argon", 25.0, phase="gas")
    assert cp == pytest.approx(CP_AR_NIST / 39.948, rel=1e-9)


def test_el_aire_del_axial_lleva_argon_en_su_fraccion_molar():
    fs = examples_registry.load_example("axial_compressor")
    feed = next(s for s in fs.streams.values() if s.name == "S-aire")
    w = feed.composition
    assert set(w) == {"nitrogen", "oxygen", "argon"}
    assert sum(w.values()) == pytest.approx(1.0, abs=1e-12)
    n = {k: v / thermo_db.get(k).mw for k, v in w.items()}
    x_ar = n["argon"] / sum(n.values())
    # Fracciones másicas redondeadas a 4 cifras: ±0,5e-4 en masa.
    assert x_ar == pytest.approx(X_AR_AIRE, abs=5e-5)
    # Masa molar del aire seco: 28,96 kg/kmol (antes 28,84 sin Ar).
    assert 1.0 / sum(w[k] / thermo_db.get(k).mw for k in w) == pytest.approx(
        28.96, abs=0.01)


def test_argon_puro_tiene_entalpia_sensible_cp_por_dT():
    """Sin Cp de gas, una corriente de Ar no tenía entalpía (None)."""
    fs = examples_registry.load_example("axial_compressor")
    s = copy.copy(next(x for x in fs.streams.values() if x.name == "S-aire"))
    s.composition = {"argon": 1.0}
    s.main_component = "argon"
    s.mass_flow = SEC_PER_YEAR / 1000.0   # t/a = 1 kg/s
    s.pressure_bar = 0.01   # H^R de PR (D1) aporta ~1,5e-5 relativo
    h = {}
    for T_C in (25.0, 225.0):
        s.temperature = T_C
        h[T_C] = stream_enthalpy.stream_enthalpy_kW(s)
        assert h[T_C] is not None
    esperado = 1.0 * CP_AR_NIST / 39.948 * 200.0
    assert h[225.0] - h[25.0] == pytest.approx(esperado, rel=5e-5)

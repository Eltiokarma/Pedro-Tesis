"""D3.3 — Cp con fuente para la cal viva (CaO) y el oleato de sodio.

Referencias (ver docs/D3_3_CP_SOLIDOS.md):
- CaO: NIST Chemistry WebBook SRD69, ecuación de Shomate de la fase sólida
  (Chase 1998, NIST-JANAF), 298-3200 K,
  https://webbook.nist.gov/cgi/cbook.cgi?ID=C1305788&Mask=2. La tabla de la
  WebBook da Cp = 42,09 J/mol·K a 298 K y 63,42 J/mol·K a 3200 K. La tabla
  JANAF Ca-029 da 53,735 J/mol·K a 1000 K.
- Oleato de sodio: sin dato medido. Correlación de Laštovka, Fulem, Becerra
  y Shaw, Fluid Phase Equilibria 268 (2008) 134-141 (variable de
  similitud), con sus coeficientes publicados.
"""
import json
import math
from pathlib import Path

import pytest

import flowsheet_consistency_audit as fca
import stream_enthalpy as se
import thermo_db as td
from flowsheet_model import Flowsheet, Stream, SEC_PER_YEAR, TM_TO_KG

ROOT = Path(__file__).resolve().parents[1]
CONDENSED = json.loads((ROOT / "data" / "caloric_condensed.json").read_text(encoding="utf-8"))
KG_S = SEC_PER_YEAR / TM_TO_KG   # 1 kg/s expresado en t/a

# Coeficientes de Shomate del CaO sólido publicados por la WebBook.
CAO = dict(A=49.95403, B=4.887916, C=-0.352056, D=0.046187, E=-0.825097,
           F=-652.9718, H=-635.0894)


def _cp_mol(name, T_K):
    return td.get(name).cp_J_mol_K(T_K, "solid")


# ── CaO ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("T_K, nist, tol", [
    (298.0, 42.09, 0.005),     # WebBook, tabla de Shomate, 4 cifras
    (298.15, 42.09, 0.015),    # la misma entrada (25 °C), redondeo de 0,15 K
    (3200.0, 63.42, 0.005),    # WebBook, tabla de Shomate, 4 cifras
])
def test_cao_cp_contra_tabla_nist_webbook(T_K, nist, tol):
    assert _cp_mol("quicklime", T_K) == pytest.approx(nist, abs=tol)


def test_cao_cp_1000K_contra_tabla_janaf():
    # El ajuste de Shomate frente a la tabla JANAF Ca-029: 53,711 vs 53,735.
    assert _cp_mol("quicklime", 1000.0) == pytest.approx(53.735, rel=1e-3)


def test_cao_potencias_reproducen_los_coeficientes_shomate():
    rec = CONDENSED["quicklime"]
    assert rec["shomate_J_mol_K"] == {k: CAO[k] for k in "ABCDE"}
    assert rec["range_K"] == [298, 3200]
    for T in (298.15, 500.0, 1173.15, 2500.0):
        t = T / 1000
        shomate = (CAO["A"] + CAO["B"]*t + CAO["C"]*t*t + CAO["D"]*t**3
                   + CAO["E"]/(t*t))
        assert _cp_mol("quicklime", T) == pytest.approx(shomate, rel=1e-12)


def test_cao_entalpia_sensible_igual_a_la_integral_de_shomate():
    # H(T) - H(298.15) con la forma integrada que publica la WebBook.
    def h(T):
        t = T / 1000
        return (CAO["A"]*t + CAO["B"]*t*t/2 + CAO["C"]*t**3/3
                + CAO["D"]*t**4/4 - CAO["E"]/t + CAO["F"] - CAO["H"])
    s = Stream(1, "cal", 0, 1, mass_flow=KG_S, composition={"quicklime": 1.0},
               temperature=900.0, phase="liquid")
    esperado = (h(1173.15) - h(298.15)) * 1000 / td.get("quicklime").mw   # kJ/kg
    assert se.stream_enthalpy_kW(s) == pytest.approx(esperado, rel=1e-9)


# ── Oleato de sodio ──────────────────────────────────────────────────

def _lastovka_kJ_kg_K(T, alpha):
    """Laštovka et al. (2008), ec. de Cp del sólido, en J/g·K = kJ/kg·K."""
    A1, A2, theta = 0.013183, 0.249381, 151.8675
    C1, C2, D1, D2 = 0.026526, -0.024942, 0.000025, -0.000123
    R = 8.31446261815324
    x = theta / T
    einstein = x * x * math.exp(x) / (math.exp(x) - 1) ** 2
    return alpha * (3 * (A1 + A2*alpha) * R * einstein
                    + (C1 + C2*alpha) * T + (D1 + D2*alpha) * T * T)


def test_oleato_variable_de_similitud():
    alpha = CONDENSED["sodium_oleate"]["similarity_variable_mol_g"]
    # C18H33NaO2: 54 átomos / 304,44 g/mol
    assert alpha == pytest.approx(54 / 304.44, rel=1e-12)


@pytest.mark.parametrize("T_C", [0.0, 25.0, 80.0, 100.0])
def test_oleato_cp_contra_la_correlacion_publicada(T_C):
    alpha = 54 / 304.44
    cp = td.cp_kJ_kg_K("sodium_oleate", T_C, "liquid")
    assert cp == pytest.approx(_lastovka_kJ_kg_K(T_C + 273.15, alpha), rel=1e-6)


def test_oleato_cp_25C_valor_declarado():
    # Valor que cita el doc: 1,468 kJ/kg·K a 25 °C (antes 2,05 sin fuente).
    assert td.cp_kJ_kg_K("sodium_oleate", 25.0) == pytest.approx(1.4676, abs=5e-4)


def test_oleato_coincide_con_chemicals_si_esta_instalado():
    heat_capacity = pytest.importorskip("chemicals.heat_capacity")
    alpha = 54 / 304.44
    for T in (273.15, 298.15, 353.15, 373.15):
        ref = heat_capacity.Lastovka_solid(T, alpha) / 1000   # J/kg·K → kJ/kg·K
        assert td.cp_kJ_kg_K("sodium_oleate", T - 273.15) == pytest.approx(ref, rel=1e-6)


# ── Fuera de rango: límite + aviso, sin extrapolar ───────────────────

@pytest.mark.parametrize("name, T_low_C, T_high_C", [
    ("quicklime", 10.0, 3000.0),
    ("sodium_oleate", -20.0, 150.0),
])
def test_fuera_de_rango_se_usa_el_cp_del_limite(name, T_low_C, T_high_C):
    lo, hi = td.get(name).cp_condensed_range_K
    assert td.cp_kJ_kg_K(name, T_low_C) == pytest.approx(td.cp_kJ_kg_K(name, lo - 273.15))
    assert td.cp_kJ_kg_K(name, T_high_C) == pytest.approx(td.cp_kJ_kg_K(name, hi - 273.15))


def test_fuera_de_rango_la_entalpia_sigue_y_es_continua():
    s = Stream(1, "jabon", 0, 1, mass_flow=KG_S,
               composition={"sodium_oleate": 1.0}, temperature=100.0, phase="liquid")
    h100 = se.stream_enthalpy_kW(s)
    s.temperature = 120.0
    h120 = se.stream_enthalpy_kW(s)
    cp_lim = td.cp_kJ_kg_K("sodium_oleate", 100.0)
    assert h120 - h100 == pytest.approx(cp_lim * 20.0, rel=1e-9)
    s.temperature = -10.0
    cp_low = td.cp_kJ_kg_K("sodium_oleate", 0.0)
    h0 = se.stream_enthalpy_kW(Stream(2, "j0", 0, 1, mass_flow=KG_S,
                                      composition={"sodium_oleate": 1.0},
                                      temperature=0.0, phase="liquid"))
    assert se.stream_enthalpy_kW(s) - h0 == pytest.approx(-10.0 * cp_low, rel=1e-9)


def _audit(streams):
    fs = Flowsheet()
    for s in streams:
        fs.streams[s.id] = s
    findings = []
    fca._audit_pseudo(fs, findings)
    return findings


def test_auditor_avisa_fuera_de_rango_y_no_dentro():
    fuera = Stream(1, "S-frio", 0, 1, mass_flow=10.0,
                   composition={"quicklime": 1.0}, temperature=10.0, phase="liquid")
    dentro = Stream(2, "S-ok", 0, 1, mass_flow=10.0,
                    composition={"quicklime": 1.0}, temperature=900.0, phase="liquid")
    f = _audit([fuera, dentro])
    rango = [x for x in f if x.category == "property_range"]
    assert [x.target_name for x in rango] == ["S-frio"]
    assert rango[0].severity == "warning"
    assert "sin extrapolar" in rango[0].message


def test_cao_con_fuente_medida_no_avisa_property_model():
    s = Stream(1, "S-1", 0, 1, mass_flow=10.0,
               composition={"quicklime": 1.0}, temperature=60.0, phase="liquid")
    assert [x for x in _audit([s]) if x.category == "property_model"] == []


def test_oleato_estimado_conserva_el_aviso():
    # Decisión de Karma (2026-12-24): el Cp del oleato es una estimación,
    # probablemente baja, y el ejemplo debe seguir avisando.
    assert CONDENSED["sodium_oleate"]["data_quality"] == "estimated"
    s = Stream(1, "S-1", 0, 1, mass_flow=10.0,
               composition={"sodium_oleate": 1.0}, temperature=60.0, phase="liquid")
    pm = [x for x in _audit([s]) if x.category == "property_model"]
    assert len(pm) == 1 and pm[0].severity == "warning"
    for texto in ("estimado", "sin dato medido", "Laštovka", "10–25 %"):
        assert texto in pm[0].message
    assert pm[0].data == {"component": "sodium_oleate", "cp_quality": "estimated"}


def test_aviso_de_cp_estimado_depende_de_la_marca_y_no_del_nombre(monkeypatch):
    # La marca de calidad del dato decide el aviso: sin ella el oleato no
    # avisa, y con ella avisa cualquier sólido (aquí el CaO).
    ole, cao = td.get("sodium_oleate"), td.get("quicklime")
    monkeypatch.setattr(ole, "cp_condensed_quality", "")
    monkeypatch.setattr(cao, "cp_condensed_quality", "estimated")
    monkeypatch.setattr(cao, "cp_condensed_quality_warning", "")
    streams = [Stream(i, f"S-{i}", 0, 1, mass_flow=10.0,
                      composition={c: 1.0}, temperature=60.0, phase="liquid")
               for i, c in enumerate(("quicklime", "sodium_oleate"), 1)]
    pm = [x for x in _audit(streams) if x.category == "property_model"]
    assert [x.data["component"] for x in pm] == ["quicklime"]
    assert "sin dato medido" in pm[0].message


def test_limestone_y_soap_siguen_como_estaban():
    # D3.3 no toma la decisión de Karma: siguen como `info` de material.
    streams = [Stream(i, f"S-{i}", 0, 1, mass_flow=10.0,
                      composition={c: 1.0}, temperature=60.0, phase="liquid")
               for i, c in enumerate(("limestone", "soap"), 1)]
    sev = {(x.data["component"], x.category, x.severity) for x in _audit(streams)}
    assert sev == {("limestone", "pseudo", "info"), ("soap", "pseudo", "info")}

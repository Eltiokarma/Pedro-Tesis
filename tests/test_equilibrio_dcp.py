"""D18 — K(T) con ΔCp integrado y su efecto en los ejemplos.

Referencia independiente: Shomate de NIST WebBook (Chase, 1998), con los
coeficientes que cita docs/auditoria_ejemplos_2026-12/QUIMICA.md (QUI-01).
"""
import math

import pytest

import examples_registry as reg
import flowsheet_solver as solver
import reactions_db as rdb

# A..G del tramo que contiene la T de cada caso.
SHOMATE = {
    "CH4": (-0.703029, 108.4773, -42.52157, 5.862788, 0.678565, -76.84376, 158.7163),
    "H2O": (30.09200, 6.832514, 6.793435, -2.534480, 0.082139, -250.8810, 223.3967),
    "CO": (25.56759, 6.096130, 4.054656, -2.671301, 0.131021, -118.0089, 227.3665),
    "CO2": (24.99735, 55.18696, -33.69137, 7.948387, -0.136638, -403.6075, 228.2431),
    "NH3": (19.99563, 49.77119, -15.37599, 1.921168, 0.189174, -53.30667, 203.8591),
    "N2": (19.50583, 19.88705, -8.598535, 1.369784, 0.527601, -4.935202, 212.3900),
}
H2_BAJO = (33.066178, -11.363417, 11.432816, -2.772874, -0.158558, -9.980797, 172.707974)
H2_ALTO = (18.563083, 12.257357, -2.859786, 0.268238, 1.977990, -1.147438, 156.288133)


def _k_nist(rid, T):
    def g(sp):
        a, b, c, d, e, f, s0 = (SHOMATE[sp] if sp != "H2"
                                else H2_ALTO if T > 1000 else H2_BAJO)
        t = T / 1000.0
        h = a*t + b*t*t/2 + c*t**3/3 + d*t**4/4 - e/t + f
        s = a*math.log(t) + b*t + c*t*t/2 + d*t**3/3 - e/(2*t*t) + s0
        return 1000 * h - T * s
    dg = sum(sp.nu * g(sp.formula) for sp in rdb.get(rid).stoich)
    return math.exp(-dg / (rdb.R_GAS * T))


# ── K(T) contra la referencia ───────────────────────────────────────────
@pytest.mark.parametrize("rid,T,publicado", [
    ("R003", 1100.0, 311.5), ("R002", 1100.0, 0.989), ("R004", 700.0, 8.75e-5)])
def test_k_cerca_de_nist(rid, T, publicado):
    """Holgura 10 %: es la diferencia entre los Cp del repo y Shomate, casi
    toda del polinomio del CO (docs/D18_EQUILIBRIO_DCP.md).  Antes el error
    era de 11, 1,7 y 3,7 veces."""
    nist = _k_nist(rid, T)
    assert nist == pytest.approx(publicado, rel=2e-3)
    assert rdb.keq_vant_hoff(rid, T) == pytest.approx(nist, rel=0.10)


def test_k_del_etano():
    """1,75 (ΔfH° y Cp tabulado de NIST) y 1,76 bar (Cp de TRC), QUI-01."""
    assert rdb.keq_vant_hoff("R011", 1100.0) == pytest.approx(1.755, rel=0.10)


def test_k_del_metanol():
    """NC-19: 1,80e-3 a 252 °C con Cp(T); la recta daba 3,53e-3."""
    assert rdb.keq_vant_hoff("R005", 525.15) == pytest.approx(1.80e-3, rel=0.10)


# ── Coherencia termodinámica ────────────────────────────────────────────
CORREGIDAS = ["R001", "R002", "R003", "R004", "R005", "R009", "R010",
              "R011", "R012", "R013", "R014", "R015", "R016"]


@pytest.mark.parametrize("rid", CORREGIDAS)
@pytest.mark.parametrize("T", [350.0, 700.0, 1100.0, 1495.0, 1900.0])
def test_vant_hoff_numerico(rid, T):
    """dlnK/dT = ΔH(T)/(R·T²), también con el Cp retenido sobre 1500 K."""
    r = rdb.get(rid)
    h = 0.01
    if not 1e-300 < r.keq_vant_hoff(T) < 1e300:
        pytest.skip("K fuera del rango representable")
    slope = (math.log(r.keq_vant_hoff(T + h))
             - math.log(r.keq_vant_hoff(T - h))) / (2 * h)
    assert slope == pytest.approx(
        1000 * r.dh_rxn_kJ_mol(T) / (rdb.R_GAS * T * T), rel=1e-5)


def test_en_298_no_cambia_nada():
    for rid in CORREGIDAS:
        r = rdb.get(rid)
        if r.irreversible:
            continue
        assert r.keq_vant_hoff(298.15) == pytest.approx(
            math.exp(r.vant_hoff_A + r.vant_hoff_B / 298.15), rel=1e-12)


def test_integrales_de_cp_por_tramos():
    """NO tiene Shomate con dos tramos (corte en 1200 K)."""
    import thermo_db as td
    no = td.get("nitric_oxide")
    n, dT = 40000, (1500.0 - 298.15) / 40000
    ts = [298.15 + (i + 0.5) * dT for i in range(n)]
    h, s = rdb._cp_gas_integrals(no, 1500.0)
    assert h == pytest.approx(sum(no.cp_J_mol_K(t, "gas") for t in ts) * dT, rel=1e-6)
    assert s == pytest.approx(sum(no.cp_J_mol_K(t, "gas") / t for t in ts) * dT, rel=1e-6)


# ── Qué NO se corrige, y que se note ────────────────────────────────────
@pytest.mark.parametrize("rid,motivo", [
    ("R006", "SO3"), ("R028", "Cl2"), ("R008", "no todas las especies son gas"),
    ("R021", "no todas las especies son gas"),
    ("R026", "no todas las especies son gas")])
def test_sin_correccion_queda_igual_y_avisa(rid, motivo):
    r = rdb.get(rid)
    assert r.keq_vant_hoff(500.0) == math.exp(r.vant_hoff_A + r.vant_hoff_B / 500.0)
    assert motivo in r.keq_cp_note(500.0)


def _wgs(**cambios):
    d = {"id": "X", "name": "WGS", "dh_rxn_298_kJ_mol": -41.154,
         "ds_rxn_298_J_mol_K": -42.03,
         "stoich": [{"formula": f, "phase": "g", "nu": n} for f, n in
                    (("CO", -1), ("H2O", -1), ("CO2", 1), ("H2", 1))]}
    r = rdb.reaction_from_dict(d)
    for k, v in cambios.items():
        setattr(r, k, v)
    return r


def test_recta_ajustada_a_otra_temperatura_no_se_corrige_dos_veces():
    """A y B tangentes a 700 K ya llevan el ΔCp hasta 700 K."""
    base = _wgs()
    assert base.keq_vant_hoff(700.0) == pytest.approx(rdb.keq_vant_hoff("R002", 700.0), rel=1e-3)
    B = -1000 * base.dh_rxn_kJ_mol(700.0) / rdb.R_GAS
    A = math.log(base.keq_vant_hoff(700.0)) - B / 700.0
    local = _wgs(vant_hoff_A=A, vant_hoff_B=B)
    assert local.keq_vant_hoff(700.0) == pytest.approx(base.keq_vant_hoff(700.0))
    assert "298 K" in local.keq_cp_note(700.0)


def test_cp_fuera_de_rango_se_retiene_y_avisa():
    r = rdb.get("R004")   # N2, H2 y NH3: sus Cp llegan a 1 500 K
    assert r.keq_cp_note(1400.0) is None
    assert "fuera de su rango" in r.keq_cp_note(1800.0)
    # Cp constante sobre 1500 K: ΔH es lineal, no sigue el polinomio.
    h = [r.dh_rxn_kJ_mol(T) for T in (1600.0, 1700.0, 1800.0)]
    assert h[1] - h[0] == pytest.approx(h[2] - h[1], rel=1e-9)


# ── Ejemplos ────────────────────────────────────────────────────────────
def _solve(key):
    fs = reg.load_example(key)
    res = solver.solve(fs)
    return res, {s.name: s for s in fs.streams.values()}


def test_smr_eq_conversion_y_syngas_cierra():
    res, s = _solve("smr_eq")
    hot, syn, agua = s["S-syngas-hot"], s["S-syngas"], s["S-condensado"]
    assert 1 - 4.370 * hot.composition["methane"] == pytest.approx(0.75, abs=0.01)
    assert not res.consistency_errors
    for c, x in hot.composition.items():
        sale = syn.mass_flow * syn.composition.get(c, 0) + agua.mass_flow * agua.composition.get(c, 0)
        assert sale == pytest.approx(hot.mass_flow * x, rel=1e-3)


def test_haber_rec_reciclo_en_estado_estacionario():
    """El gas del separador es el efluente del reactor menos el NH3 retirado,
    y el efluente no pasa del equilibrio de la referencia (QUI-01)."""
    res, s = _solve("haber_rec")
    rx, gas, nh3 = s["S-rx-out"], s["S-gases"], s["S-NH3"]
    assert not res.consistency_errors
    for c, x in rx.composition.items():
        quita = nh3.mass_flow if c == "ammonia" else 0.0
        assert gas.mass_flow * gas.composition[c] == pytest.approx(
            rx.mass_flow * x - quita, rel=1e-4)
    mw = {"ammonia": 17.031, "hydrogen": 2.016, "nitrogen": 28.014}
    n = {c: rx.composition[c] / mw[c] for c in mw}
    y = {c: v / sum(n.values()) for c, v in n.items()}
    q = y["ammonia"]**2 / (y["nitrogen"] * y["hydrogen"]**3 * 200.0**2)
    assert q == pytest.approx(_k_nist("R004", 700.0), rel=0.05)


def test_ethane_pfr_llega_cerca_del_equilibrio():
    _, s = _solve("ethane_pfr")
    assert 1 - s["S-cracked"].composition["ethane"] == pytest.approx(0.683, abs=0.02)

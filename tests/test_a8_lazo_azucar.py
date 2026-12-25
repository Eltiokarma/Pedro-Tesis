"""A8 — lazo de vapor del ingenio azucarero (`lazo_vapor_azucar`).

El proceso es el de `sugar` (que no se toca); el ejemplo le agrega la
caldera, los cabezales, la calandria de EV-101 con vapor vivo, el múltiple
efecto (vahos de cada efecto a la calandria del siguiente, sangría de vahos
1 al calentador de jugo y al tacho), trampas, mirillas, flash, retorno y
desaireador con makeup automático.  Se pide lo que exige el balance; no se
fija el duty de la caldera.  Ver docs/A8_AZUCAR.md.
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (ROOT, os.path.join(ROOT, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)

KGH = 8760.0 / 1000.0


def _solve(clave):
    import examples_registry as reg
    import flowsheet_solver as fsv
    fs = reg.load_example(clave)
    res = fsv.solve(fs)
    S = {s.name: s for s in fs.streams.values()}
    B = {b.name: b for b in fs.blocks.values()}
    return fs, res, S, B


@pytest.fixture(scope="module")
def lazo():
    return _solve("lazo_vapor_azucar")


def _kgh(s):
    return s.mass_flow / KGH


def test_ejemplo_resuelve_ok_sin_avisos(lazo):
    fs, res, S, B = lazo
    assert res.overall_status == "ok"
    assert not res.mass_balance_errors
    assert not res.energy_balance_errors
    assert not res.unresolved_streams
    assert not res.consistency_errors
    assert not res.consistency_warnings
    assert not res.energy_warnings
    assert not res.hx_warnings
    import solver_report
    rep = solver_report.build_report(res)
    assert dict((m[0], m[1]) for m in rep["metrics"])["Advertencias"] == "0"


def test_productos_iguales_a_sugar(lazo):
    """El producto de los cuatro factores es el de sugar: la meladura, el
    azúcar, la melaza y la cachaza no cambian."""
    _fs, _res, S, _B = lazo
    _fs0, res0, S0, _B0 = _solve("sugar")
    assert res0.overall_status == "ok"
    for n in ("S-miel-madre", "S-masa", "S-azucar", "S-melaza", "S-cachaza"):
        assert _kgh(S[n]) == pytest.approx(_kgh(S0[n]), rel=1e-9, abs=1e-6)
        for c, x in S0[n].composition.items():
            assert S[n].composition.get(c, 0.0) == pytest.approx(x, abs=1e-9)


def test_multiple_efecto_cierra(lazo):
    """Cada efecto produce el vapor que piden sus usuarios."""
    _fs, _res, S, _B = lazo
    m = {n: _kgh(s) for n, s in S.items()}
    prod1 = m["S-vahos 1"] + m["S-revaporizado V-201"]
    users1 = (m["S-vahos 1 a EV-102"] + m["S-vahos 1 a R-101"]
              + m["S-vahos 1 a EV-105"] + m["S-108 ramal PSV-201"])
    assert m["S-107 cabezal de vahos 1"] == pytest.approx(prod1, abs=1e-3)
    assert users1 == pytest.approx(prod1, abs=1e-3)
    # Vahos 2 y 3 entran directo a la calandria siguiente; el condensado
    # sale con el mismo caudal.
    assert m["S-condensado EV-103"] == pytest.approx(m["S-vahos 2"], abs=1e-3)
    assert m["S-condensado EV-104"] == pytest.approx(m["S-vahos 3"], abs=1e-3)
    # Los vahos son vapor de agua pura a la T y P de su efecto.
    for n, (T, P) in (("S-vahos 1", (110.0, 1.433)), ("S-vahos 2", (95.0, 0.846)),
                      ("S-vahos 3", (80.0, 0.474))):
        assert S[n].composition == {"water": 1.0}
        assert S[n].temperature == pytest.approx(T)
        assert S[n].pressure_bar == pytest.approx(P)


def test_balance_de_agua_del_lazo_vivo(lazo):
    """makeup = purga + venteo del DA + no retornado + revaporizado cedido a
    los vahos + PSV."""
    _fs, _res, S, _B = lazo
    m = {n: _kgh(s) for n, s in S.items()}
    perdidas = (m["S-219 purga"] + m["S-213 venteo DA"]
                + m["S-205 condensado no retornado"]
                + m["S-revaporizado V-201"]
                + sum(m[f"S-{n} venteo"] for n in ("PSV-101", "PSV-102",
                                                    "PSV-201")))
    assert m["S-211 makeup"] == pytest.approx(perdidas, abs=1e-3)
    # El condensado vegetal (vahos 1) sale del lazo por V-202.
    cv = (m["S-condensado EV-102"] + m["S-condensado R-101"]
          + m["S-condensado EV-105"])
    assert cv == pytest.approx(m["S-venteo V-202"]
                               + m["S-condensado vegetal a proceso"], abs=1e-3)
    # Las PSV no descargan en operación.
    for n in ("PSV-101", "PSV-102", "PSV-201"):
        assert m[f"S-{n} venteo"] == 0.0


def test_balance_de_energia(lazo):
    """Cada bloque cierra H_sal − H_ent − duty; el lazo vivo cierra salvo el
    trabajo de bombas, que el modelo de líquido no ve (A2.3)."""
    import a8_lazo_azucar as A
    from stream_enthalpy import stream_enthalpy_kW as H
    fs, _res, _S, _B = lazo
    for b in fs.blocks.values():
        ins = [s for s in fs.streams.values() if s.dst == b.id]
        outs = [s for s in fs.streams.values() if s.src == b.id]
        if not ins or not outs:
            continue
        hin = sum(H(s) or 0.0 for s in ins)
        hout = sum(H(s) or 0.0 for s in outs)
        bomba = b.eq_type.startswith("Pump")
        tol = abs(b.duty) + 0.1 if bomba else 0.1
        assert abs(hout - hin - b.duty) <= tol, b.name
    _agua, ent, sal, _q, ind = A.indicadores(fs)
    bombas = sum(v for k, v in ent.items() if k.startswith("bomba"))
    assert sum(ent.values()) - sum(sal.values()) == pytest.approx(bombas,
                                                                 abs=0.5)
    assert 0.90 < ind["eta PCI"] < 1.0


def test_ahorro_del_multiple_efecto(lazo):
    """Con la integración, el vapor vivo es una fracción del que pedirían
    las seis cargas por separado (indicadores básicos de A8, §6)."""
    import a8_lazo_azucar as A
    fs, _res, _S, _B = lazo
    _agua, _ent, _sal, q, ind = A.indicadores(fs)
    assert ind["economía 4 efectos"] > 2.0
    assert ind["vapor vivo a EV-101"] < ind["vapor vivo sin integración"]
    assert ind["ahorro de vapor vivo"] == pytest.approx(
        1.0 - ind["vapor vivo a EV-101"] * ind["Δh del vapor LP"] / 3600.0
        / ind["calor de proceso (6 cargas)"], rel=1e-9)


def test_cambio_no_proporcional_se_reporta():
    """Si una carga cambia sin volver a correr el script, el cabezal de
    vahos 1 queda descuadrado y el solver lo dice (no se tapa)."""
    import examples_registry as reg
    import flowsheet_solver as fsv
    fs = reg.load_example("lazo_vapor_azucar")
    S = {s.name: s for s in fs.streams.values()}
    for n in ("S-jugo", "S-jugo-b"):
        S[n].temperature = 45.0          # R-101 pide menos vapor
    res = fsv.solve(fs)
    assert res.overall_status == "error"
    assert any("MX-201" in e for e in res.mass_balance_errors)


def test_el_script_reproduce_el_json():
    """Los factores guardados en el JSON cierran los residuos del
    múltiple efecto (el script los calcula con fsolve)."""
    import a8_lazo_azucar as A
    import examples_registry as reg
    fs = reg.load_example("lazo_vapor_azucar")
    B = {b.name: b for b in fs.blocks.values()}
    cfs = [B[n].concentration_factor for n in A.EV4]
    prod, dem = A.demandas(cfs)
    for p, d in zip(prod, dem):
        assert p == pytest.approx(d, abs=1e-3)
    import numpy as np
    assert float(np.prod(cfs)) == pytest.approx(float(np.prod(
        A.sugar_factors())), rel=1e-11)


def test_inspector_cierra_en_usuarios_de_vapor(lazo):
    """El inspector reconoce el lado de calefacción del evaporador por
    puerto (los vahos de un efecto tienen role utility porque calientan el
    siguiente) y suma el calor de los servicios declarados: EV-102 y R-101
    muestran «cierra», no un falso error de balance."""
    import inspector_evidence as ev
    fs, _res, _S, B = lazo
    for n in ("EV-101", "EV-102", "EV-103", "EV-104", "R-101"):
        for fn in (ev.mass_balance_metrics, ev.energy_balance_metrics):
            m = fn(B[n], fs)
            assert m is not None, (n, fn.__name__)
            assert all(x["kind"] == "ok" for x in m["status"]), \
                (n, fn.__name__, m["status"])
    m = ev.energy_balance_metrics(B["EV-102"], fs)
    assert any(x["key"] == "Qs" for x in m["metrics"])
    assert "Q serv." in ev.energy_balance_text(B["EV-102"], fs)

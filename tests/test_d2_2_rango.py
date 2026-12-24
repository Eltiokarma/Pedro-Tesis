"""D2.2 (propuesta, pendiente de Karma) — costo fuera del rango de la
correlación.

Antes: el sizer del solver recortaba S al máximo de Turton sin avisar (el
axial pide 3489 kW y se costeaba uno de 3000 kW).  Ahora S queda en lo que
pide el sizer, el costo se escala desde el máximo con la regla de los seis
décimos y un aviso [W-SIZE-RANGE] (canal awareness, sin tocar el estado)
lo dice.  Bajo el mínimo se sigue costeando S_min, ahora con aviso.

Clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md): identidades de
la regla (límite analítico); el exponente 0,6 es el genérico de la regla
de los seis décimos (Turton, cap. 7, página no verificada en esta sesión).
"""
import math
import warnings

import pytest

import capex
import equipment_costs as ec
import examples_registry
import flowsheet_solver as F

AX = "Compressor — axial"


def _solve(key):
    fs = examples_registry.load_example(key)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = F.solve(fs)
    return fs, res


def test_seis_decimos_desde_el_maximo():
    s_max = ec.EQUIPMENT_DATA[AX]["S_max"]
    ref = ec.bare_module_cost(AX, s_max)
    up = ec.bare_module_cost(AX, 3489.0, scale_above_max=True)
    f = (3489.0 / s_max) ** 0.6
    assert up["CBM"] == pytest.approx(ref["CBM"] * f, rel=1e-12)
    assert up["Cp_target"] == pytest.approx(ref["Cp_target"] * f, rel=1e-12)
    assert up["FBM"] == ref["FBM"]
    assert up["seis_decimos"] and up["fuera_rango"]
    assert up["n_parallel_sugerido"] == 2


def test_continuo_en_el_maximo_y_sin_cambio_en_rango():
    s_max = ec.EQUIPMENT_DATA[AX]["S_max"]
    a = ec.bare_module_cost(AX, s_max, scale_above_max=True)["CBM"]
    b = ec.bare_module_cost(AX, s_max * (1 + 1e-6),
                            scale_above_max=True)["CBM"]
    assert b == pytest.approx(a, rel=1e-5)
    for S in (500.0, 2000.0):
        assert (ec.bare_module_cost(AX, S, scale_above_max=True)["CBM"]
                == ec.bare_module_cost(AX, S)["CBM"])


def test_parallel_units():
    assert ec.parallel_units(AX, 2999.0) == 1
    assert ec.parallel_units(AX, 3000.0) == 1
    assert ec.parallel_units(AX, 3489.0) == 2
    assert ec.parallel_units(AX, 9000.0) == 3
    assert ec.parallel_units("no existe", 1e9) == 1


def test_axial_ya_no_se_recorta_y_avisa():
    fs, res = _solve("axial_compressor")
    k = next(b for b in fs.blocks.values() if b.name == "K-101")
    assert not k.S_locked
    assert k.S == pytest.approx(3489.36, abs=0.05)       # antes: 3000
    w = [x for x in res.awareness_warnings if "[W-SIZE-RANGE] K-101" in x]
    assert len(w) == 1 and "seis décimos" in w[0] and "2 unidades" in w[0]
    assert res.overall_status == "ok"                    # estado sin cambio
    isbl = capex.compute_fci(fs)["sum_cbm"]
    s_max = ec.EQUIPMENT_DATA[AX]["S_max"]
    kw = dict(P_op_bar=capex._eff_p(fs, k), year_target=2024,
              material=capex._block_material(fs, k.id))
    escalado = ec.bare_module_cost(AX, k.S, scale_above_max=True, **kw)
    recortado = ec.bare_module_cost(AX, s_max, **kw)
    assert escalado["CBM"] / recortado["CBM"] == pytest.approx(
        (k.S / s_max) ** 0.6, rel=1e-12)
    # golden: 3 256 988,69 USD con el recorte; solo cambia K-101
    assert isbl - 3256988.69 == pytest.approx(
        (escalado["CBM"] - recortado["CBM"]) * k.n, abs=1.0)


def test_bajo_el_minimo_costea_s_min_y_avisa():
    fs, res = _solve("cyclone")
    cp = next(b for b in fs.blocks.values() if b.name == "CP-101")
    assert cp.S == ec.EQUIPMENT_DATA[cp.eq_type]["S_min"]
    w = [x for x in res.awareness_warnings if "[W-SIZE-RANGE] CP-101" in x]
    assert len(w) == 1 and "bajo el mínimo" in w[0]


def test_s_fijado_por_el_usuario_no_se_escala():
    """Un S fijado (S_locked) sigue con la extrapolación de siempre."""
    fs, res = _solve("hda_full")
    e = next(b for b in fs.blocks.values() if b.name == "E-101")
    assert e.S_locked and e.S > ec.EQUIPMENT_DATA[e.eq_type]["S_max"]
    assert not any("[W-SIZE-RANGE] E-101" in x
                   for x in res.awareness_warnings)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        log_q = ec.bare_module_cost(e.eq_type, e.S)["CBM"]
    assert math.isfinite(log_q)

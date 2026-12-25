"""D2 — Ejemplo dedicado al compresor axial (`axial_compressor`).

Adaptación documentada del ejemplo de diseño de Saravanamuttoo, Rogers,
Cohen y Straznicky, *Gas Turbine Theory*, cap. 5: aire a 1,01 bar y 288 K,
20 kg/s, relación de presión 4,15 y rendimiento politrópico 0,90, que da
T02 = 452,5 K (ΔT0 = 164,5 K). Ver docs/D2_COMPRESOR_AXIAL.md.

Un compresor axial no lleva interenfriadores: el solver no debe partirlo en
etapas enfriadas aunque la relación pase de 4.
"""
import copy
import math

import compressor_thermo as ct
import examples_registry
import flowsheet_solver as F

T02_K = 452.5           # fuente: ejemplo de diseño, T de salida
DT0_K = 164.5           # fuente: aumento total de temperatura
M_KG_S = 20.0           # fuente: caudal de aire
CP_AIRE = 1.005         # kJ/(kg·K), el que usa la fuente


def _solve():
    fs = examples_registry.load_example("axial_compressor")
    result = F.solve(fs)
    k = next(b for b in fs.blocks.values() if b.name == "K-101")
    out = next(s for s in fs.streams.values() if s.name == "S-aire-comb")
    return fs, result, k, out


def test_ejemplo_axial_sale_ok_y_es_axial():
    _, result, k, _ = _solve()
    assert k.eq_type == "Compressor — axial"
    assert result.overall_status == "ok"


def test_axial_comprime_en_una_sola_seccion_sin_interenfriado():
    _, _, k, out = _solve()
    assert k._n_stages == 1
    assert k._q_intercool_kW == 0.0
    # Con Cp(T) del catálogo la T sale 1,4 K por debajo de la fuente (que
    # usa Cp constante 1,005 y γ = 1,4).
    assert abs(out.temperature + 273.15 - T02_K) < 3.0
    assert abs(out.pressure_bar - 4.15 * 1.01) < 1e-6


def test_trabajo_del_gas_cuadra_con_la_fuente():
    _, _, k, _ = _solve()
    w_fuente = M_KG_S * CP_AIRE * DT0_K
    assert abs(k._gas_work_kW - w_fuente) / w_fuente < 0.01


def test_centrifugo_sigue_partiendo_en_etapas_enfriadas():
    """El cambio es solo para el axial: con la misma corriente, un
    centrífugo de relación 4,15 se sigue modelando en 2 etapas con
    interenfriado (la convención previa)."""
    fs, _, _, _ = _solve()
    feed = copy.copy(next(s for s in fs.streams.values()
                          if s.name == "S-aire"))
    res = ct.gas_machine_for_stream(
        feed, 4.15 * 1.01, 0.8785,
        max_ratio_per_stage=ct.max_ratio_per_stage_for(
            "Compressor — centrifugal"))
    assert res["n_stages"] == 2
    assert res["Q_intercool_kW"] > 0
    assert math.isinf(ct.max_ratio_per_stage_for("Compressor — axial"))

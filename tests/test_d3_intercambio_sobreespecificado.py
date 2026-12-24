"""D3 — feed_effluent y hen: intercambiadores proceso-proceso sin sobreespecificar.

Antes de D3 los dos ejemplos fijaban AMBAS temperaturas de salida de cada
intercambiador (con caudales iguales y el mismo fluido en las dos carcasas).
Con Cp(T) variable eso es una especificación de más: el calor que cede el
lado caliente no puede igualar al que recibe el frío, el solver avisaba
«cross-exchange no cierra energía (>5%)» y cargaba la diferencia a un
servicio de trim que el diagrama no tiene.

Un intercambiador de dos corrientes con entradas y caudales conocidos tiene
un solo grado de libertad: fijada la salida fría (objetivo de
precalentamiento), la salida caliente sale del balance de energía. Ver
docs/D3_EJEMPLOS_WARNING.md.
"""
import examples_registry
import flowsheet_solver as F


def _solve(key):
    fs = examples_registry.load_example(key)
    result = F.solve(fs)
    return fs, result


def _hx_heat(fs, block_name):
    block = next(b for b in fs.blocks.values() if b.name == block_name)
    ins = [s for s in fs.streams.values() if s.dst == block.id]
    outs = [s for s in fs.streams.values() if s.src == block.id]
    q_hot = q_cold = 0.0
    for s_in, s_out in F._pair_hx_streams(ins, outs):
        dq = F._stream_enthalpy_kW(s_in) - F._stream_enthalpy_kW(s_out)
        if dq > 0:
            q_hot += dq
        else:
            q_cold -= dq
    return block, q_hot, q_cold


def _stream(fs, name):
    return next(s for s in fs.streams.values() if s.name == name)


def test_feed_effluent_cierra_sin_trim():
    fs, result = _solve("feed_effluent")
    assert result.overall_status == "ok"
    assert not result.hx_warnings
    block, q_hot, q_cold = _hx_heat(fs, "E-101")
    assert q_cold > 0
    assert abs(q_hot - q_cold) / max(q_hot, q_cold) < 1e-3
    assert abs(block.duty) < 1e-6
    # La salida fría sigue siendo la especificación; la caliente se calcula.
    assert _stream(fs, "S-prehot").temperature_locked
    assert not _stream(fs, "S-product").temperature_locked
    assert 150.0 < _stream(fs, "S-product").temperature < 250.0


def test_hen_cierra_sin_trim_en_los_dos_intercambiadores():
    fs, result = _solve("hen")
    assert result.overall_status == "ok"
    assert not result.hx_warnings
    for name in ("E-101", "E-102"):
        block, q_hot, q_cold = _hx_heat(fs, name)
        assert q_cold > 0
        assert abs(q_hot - q_cold) / max(q_hot, q_cold) < 1e-3, name
        assert abs(block.duty) < 1e-6, name
    for name in ("S-c2", "S-c3"):
        assert _stream(fs, name).temperature_locked
    eff2, prod = _stream(fs, "S-eff2"), _stream(fs, "S-prod")
    assert not eff2.temperature_locked and not prod.temperature_locked
    # Contracorriente sin cruce: el efluente sale de E-102 más caliente que
    # la entrada fría de E-102 (110 °C) y de E-101 más caliente que 30 °C.
    assert eff2.temperature > 110.0
    assert prod.temperature > 30.0

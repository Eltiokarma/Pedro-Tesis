"""D3.7 — temperaturas que el solver calculaba mal y dejaban una fase imposible.

Tres causas, cada una con su caso mínimo (detalle en
docs/D3_EJEMPLOS_WARNING.md, sección «D3.7»):

1. Salida única con fase libre (mezclador, paso directo): la inversión de la
   entalpía mantenía la fase declarada.  Un mezclador que recibe vapor y
   declara la salida líquida metía el latente como calor sensible
   (`nested_recycle`: 289 °C a 1 atm).  Ahora la fase sale del balance.
2. Evaporador activo: ningún paso fijaba la T de sus salidas, que sin
   bloquear quedaban en T_REF = 25 °C (`double_effect`).  Ahora salen a la
   ebullición del concentrado a su P.
3. `sidedraw`: la columna era un splitter con 2600 kW fijos, sin
   condensador y con salidas líquidas.  Se corrige el ejemplo (productos a
   su T de burbuja, duty inferido) y el splitter con todas las T fijadas y
   duty libre ya no aplica la regla de reparto por igual entalpía.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import examples_registry
import flowsheet_solver as F
import nrtl
import steam_tables
from flowsheet_model import Block, Flowsheet, Stream

MEOH_W = {"methanol": 0.78, "water": 0.22}


def _mixer_fs(T_vap=113.6, vap_mass=51442.0, phase_locked=False):
    """Caso mínimo de `nested_recycle`: líquido frío + vapor recomprimido
    de metanol-agua a 1 atm en un mezclador con la salida declarada líquida."""
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="M-1", eq_type="Mixer — static", S=1.0)}
    fs.streams = {
        10: Stream(id=10, name="liq", src=0, dst=1, mass_flow=24300.0,
                   mass_flow_locked=True, temperature=30.0,
                   temperature_locked=True, pressure_bar=1.013,
                   pressure_locked=True, phase="liquid", phase_locked=True,
                   composition={"methanol": 0.5, "water": 0.5},
                   main_component="methanol", composition_locked=True),
        11: Stream(id=11, name="vap", src=0, dst=1, mass_flow=vap_mass,
                   mass_flow_locked=True, temperature=T_vap,
                   temperature_locked=True, pressure_bar=1.013,
                   pressure_locked=True, phase="vapor", phase_locked=True,
                   composition=dict(MEOH_W), main_component="methanol",
                   composition_locked=True),
        12: Stream(id=12, name="mix", src=1, dst=0, phase="liquid",
                   phase_locked=phase_locked, pressure_bar=1.013,
                   pressure_locked=True),
    }
    return fs


def _phase_findings(result):
    return {f.target_name for f in result.audit_report.by_category("phase_saturation")}


def test_mezclador_con_vapor_resuelve_la_fase_de_su_salida():
    fs = _mixer_fs()
    res = F.solve(fs)
    out = fs.streams[12]
    assert out.phase == "two_phase"
    assert 0.0 < out.vapor_fraction < 1.0
    # T entre la burbuja y el rocío de la mezcla a 1 atm (NRTL).
    T_bub, T_dew = (t - 273.15 for t in F._bubble_dew_K(out.composition, 1.013))
    assert T_bub - 1e-3 <= out.temperature <= T_dew + 1e-3
    # Adiabático: la entalpía se conserva exacta (antes también: lo que
    # cambia es en qué se gasta).
    h_in = sum(F._stream_enthalpy_kW(fs.streams[i]) for i in (10, 11))
    assert F._stream_enthalpy_kW(out) == pytest.approx(h_in, rel=1e-7)
    assert "mix" not in _phase_findings(res)


def test_mezclador_con_fase_fijada_respeta_la_declaracion():
    # Con la fase bloqueada por el usuario se invierte con fase fija, como
    # antes: el líquido queda por encima de su burbuja y el detector avisa.
    fs = _mixer_fs(phase_locked=True)
    res = F.solve(fs)
    out = fs.streams[12]
    assert out.phase == "liquid"
    assert out.temperature > 200.0
    assert "mix" in _phase_findings(res)


def test_mezcla_que_queda_liquida_no_cambia():
    # Poco vapor: la mezcla queda bajo su burbuja y la fase declarada vale.
    fs = _mixer_fs(vap_mass=200.0)
    F.solve(fs)
    out = fs.streams[12]
    assert out.phase == "liquid" and out.vapor_fraction == 0.0
    assert out.temperature < F._bubble_dew_K(out.composition, 1.013)[0] - 273.15


def test_mezcla_que_se_vaporiza_entera_queda_vapor():
    # Solo vapor muy sobrecalentado + un poco de líquido: sale vapor.
    fs = _mixer_fs(T_vap=300.0, vap_mass=200000.0)
    fs.streams[10].mass_flow = 500.0
    F.solve(fs)
    out = fs.streams[12]
    assert out.phase == "vapor" and out.vapor_fraction == 1.0
    assert out.temperature > F._bubble_dew_K(out.composition, 1.013)[1] - 273.15


def _evap_fs(T_locked=None, P=1.013):
    fs = Flowsheet()
    ev = Block(id=1, name="EV-1", eq_type="Evaporator — vertical", S=1.0)
    ev.evaporator_active = True
    ev.concentration_factor = 2.0
    ev.volatile_component = "water"
    fs.blocks = {1: ev}
    fs.streams = {
        10: Stream(id=10, name="feed", src=0, dst=1, dst_port="alimentacion",
                   mass_flow=40000.0, mass_flow_locked=True, temperature=60.0,
                   temperature_locked=True, pressure_bar=P, pressure_locked=True,
                   phase="liquid", composition={"sucrose": 0.12, "water": 0.88},
                   main_component="water", composition_locked=True),
        11: Stream(id=11, name="conc", src=1, dst=0, src_port="producto",
                   phase="liquid", pressure_bar=P, pressure_locked=True),
        12: Stream(id=12, name="vap", src=1, dst=0, src_port="venteo",
                   phase="vapor", pressure_bar=P, pressure_locked=True),
    }
    if T_locked is not None:
        for sid in (11, 12):
            fs.streams[sid].temperature = T_locked
            fs.streams[sid].temperature_locked = True
    return fs


@pytest.mark.parametrize("P", [1.013, 0.5])
def test_evaporador_sale_a_la_ebullicion_del_concentrado(P):
    fs = _evap_fs(P=P)
    res = F.solve(fs)
    conc, vap = fs.streams[11], fs.streams[12]
    x = F._mass_to_mol(conc.composition)
    names = list(x)
    T_bub = nrtl.bubble_point(names, [x[c] for c in names], P)[0] - 273.15
    assert conc.temperature == pytest.approx(T_bub, abs=1e-6)
    assert vap.temperature == pytest.approx(T_bub, abs=1e-6)
    # El soluto no volátil sube la ebullición sobre la Tsat del agua (IF97),
    # poco: sacarosa al 24 %.
    t_sat = steam_tables.saturation_temperature_K(P / 10.0) - 273.15
    assert 0.0 < conc.temperature - t_sat < 2.0
    # El duty libre lo infiere el balance y cierra.
    b = fs.blocks[1]
    assert b.duty == pytest.approx(F.infer_block_duty(fs, b), rel=1e-9)
    assert b.duty > 0
    assert _phase_findings(res) == set()


def test_evaporador_con_T_fijadas_no_se_toca():
    fs = _evap_fs(T_locked=55.0, P=0.16)
    F.solve(fs)
    assert fs.streams[11].temperature == 55.0
    assert fs.streams[12].temperature == 55.0


def test_splitter_con_T_fijadas_y_duty_libre_no_avisa_cambio_de_fase():
    # Separador por componentes (un splitter): cada producto a su T fijada.
    # El duty lo infiere el balance; antes, la regla de reparto por igual
    # entalpía específica avisaba un «cambio de fase parcial» inexistente.
    fs = examples_registry.load_example("sidedraw")
    res = F.solve(fs)
    assert not any("Se respeta la declaración" in w for w in res.energy_warnings)
    t101 = next(b for b in fs.blocks.values() if b.name == "T-101")
    assert t101.duty == pytest.approx(F.infer_block_duty(fs, t101), rel=1e-9)


def test_los_tres_ejemplos_quedan_ok_sin_fase_imposible():
    for key in ("sidedraw", "nested_recycle", "double_effect"):
        fs = examples_registry.load_example(key)
        res = F.solve(fs)
        assert res.overall_status == "ok", (key, res.overall_status)
        assert _phase_findings(res) == set(), key
        overrides = {w.split(":")[0].split()[-1] for w in res.awareness_warnings
                     if w.startswith("[W-T-OVERRIDE]")}
        # sidedraw y double_effect fijan ahora la T de su alimentación (70 y
        # 60 °C, las del JSON).  En nested_recycle quedan los dos avisos de
        # T inicial vieja de corrientes internas (S-mix 40 → 76 °C, S-rec-vap2
        # 80 → 114 °C): el JSON no se tocó.
        expected = {"S-mix", "S-rec-vap2"} if key == "nested_recycle" else set()
        assert overrides == expected, (key, overrides)


def test_sidedraw_productos_a_su_burbuja_y_columna_a_1_atm():
    fs = examples_registry.load_example("sidedraw")
    F.solve(fs)
    for name in ("S-top", "S-side", "S-bot"):
        s = next(x for x in fs.streams.values() if x.name == name)
        T_bub = F._bubble_dew_K(s.composition, s.pressure_bar)[0] - 273.15
        assert s.pressure_bar == pytest.approx(1.013)
        # Líquido saturado (redondeado hacia abajo a 0,1 °C).
        assert 0.0 <= T_bub - s.temperature < 0.1, (name, T_bub, s.temperature)
    feed = next(x for x in fs.streams.values() if x.name == "S-feed")
    assert feed.temperature == 70.0


def test_nested_recycle_mezcla_bifasica_y_flash_sin_cambio():
    fs = examples_registry.load_example("nested_recycle")
    F.solve(fs)
    by = {s.name: s for s in fs.streams.values()}
    assert by["S-mix"].phase == "two_phase"
    assert 70.0 < by["S-mix"].temperature < 80.0
    # R-101 (sin reacción) pasa el mismo estado.
    assert by["S-rxout"].temperature == pytest.approx(by["S-mix"].temperature, abs=1e-3)
    assert by["S-rxout"].vapor_fraction == pytest.approx(by["S-mix"].vapor_fraction, abs=1e-6)

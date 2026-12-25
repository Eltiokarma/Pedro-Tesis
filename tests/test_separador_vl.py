"""
tests/test_separador_vl.py — Separador V-L (mech_sep, knockout/condensador)
y truncamiento del flash.  Auditoría solver 2, hallazgos 3, 8 y 11.

  · Hallazgo 3: la fase de cada salida la da su puerto (vapor → gas,
    líquido → liquid) aunque la alimentación no declare fase; la
    alimentación sin fase recibe el reparto por componente que calculó el
    separador, así que un split isotérmico no inventa duty.
  · Hallazgo 8: sin P_op_bar declarada (1,0 = valor por defecto) el
    separador decide qué condensa a la P de la alimentación, también cuando
    esa P llega recién con el solver hidráulico.  Una P declarada se respeta.
  · Hallazgo 11: un flash con V/F < 0,5 % avisa pero conserva la fase
    minoritaria (antes la ponía en 0 y perdía el H₂ disuelto).

USO:
    python -m pytest tests/test_separador_vl.py -q
"""
import io
import contextlib
import json
import os
import sys
import unittest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import flowsheet_model as fm
import flowsheet_solver as fsv
from stream_enthalpy import stream_enthalpy_kW


def _example(name):
    with open(os.path.join(_PARENT, "data", "examples", f"{name}.json"),
              encoding="utf-8") as f:
        return fm.Flowsheet.from_dict(json.load(f))


def _solve(fs):
    with contextlib.redirect_stdout(io.StringIO()):
        return fsv.solve(fs)


def _by_name(items, name):
    return next(x for x in items.values() if x.name == name)


def _vl_fs(feed_comp, P_bar, T_C=30.0, P_op_bar=1.0, target="liquid",
           feed_phase="", feed_phase_locked=False):
    """V-L de un bloque: alimentación fija + salidas «liquido» y «vapor»."""
    fs = fm.Flowsheet()
    b = fm.Block(id=1, name="V-1", eq_type="Vessel — vertical", S=10.0)
    b.mech_sep_active = True
    b.mech_sep_efficiency = 0.97
    b.mech_sep_target_phase = target
    b.P_op_bar = P_op_bar
    b.T_op_K = T_C + 273.15
    fs.blocks[1] = b
    feed = fm.Stream(id=2, name="S-in", src=0, dst=1, mass_flow=10000.0,
                     composition=dict(feed_comp), temperature=T_C,
                     pressure_bar=P_bar, phase=feed_phase,
                     main_component=max(feed_comp, key=feed_comp.get))
    feed.mass_flow_locked = True
    feed.composition_locked = True
    feed.phase_locked = feed_phase_locked
    fs.streams[2] = feed
    liq = fm.Stream(id=3, name="S-liq", src=1, dst=0, src_port="liquido",
                    temperature=T_C, pressure_bar=P_bar)
    vap = fm.Stream(id=4, name="S-vap", src=1, dst=0, src_port="vapor",
                    temperature=T_C, pressure_bar=P_bar)
    fs.streams[3] = liq
    fs.streams[4] = vap
    return fs, b, feed, liq, vap


_NH3_LOOP = {"hydrogen": 0.15, "nitrogen": 0.702, "ammonia": 0.148}


class TestFaseDeSalidas(unittest.TestCase):
    """Hallazgo 3."""

    def test_purga_sale_como_gas_con_alimentacion_sin_fase(self):
        fs, b, feed, liq, vap = _vl_fs(_NH3_LOOP, 200.0, P_op_bar=200.0)
        fsv.solve_mechanical_separators(fs)
        self.assertEqual(liq.phase, "liquid")
        self.assertEqual(vap.phase, "gas")
        self.assertEqual(vap.vapor_fraction, 1.0)
        self.assertEqual(liq.vapor_fraction, 0.0)
        # La purga lleva el H₂ y el N₂; el líquido, el NH₃ condensado.
        self.assertGreater(vap.composition["nitrogen"], 0.8)
        self.assertAlmostEqual(liq.composition["ammonia"], 1.0, places=6)

    def test_alimentacion_sin_fase_recibe_el_reparto_del_separador(self):
        fs, b, feed, liq, vap = _vl_fs(_NH3_LOOP, 200.0, P_op_bar=200.0)
        fsv.solve_mechanical_separators(fs)
        self.assertEqual(feed.phase, "two_phase")
        alloc = feed.component_vapor_fractions
        self.assertEqual(alloc["hydrogen"], 1.0)
        self.assertEqual(alloc["nitrogen"], 1.0)
        self.assertAlmostEqual(alloc["ammonia"], 0.03, places=9)
        # Split isotérmico: Σ H salidas = H alimentación (sin duty inventado).
        h_in = stream_enthalpy_kW(feed)
        h_out = stream_enthalpy_kW(liq) + stream_enthalpy_kW(vap)
        self.assertAlmostEqual(h_out, h_in, delta=1e-6 * max(1.0, abs(h_in)))

    def test_fase_declarada_de_la_alimentacion_se_respeta(self):
        fs, b, feed, liq, vap = _vl_fs(_NH3_LOOP, 200.0, P_op_bar=200.0,
                                       feed_phase="gas",
                                       feed_phase_locked=True)
        fsv.solve_mechanical_separators(fs)
        self.assertEqual(feed.phase, "gas")
        self.assertEqual(feed.component_vapor_fractions, {})
        self.assertEqual(vap.phase, "gas")
        self.assertEqual(liq.phase, "liquid")

    def test_objetivo_vapor_deja_el_resto_como_liquido(self):
        fs, b, feed, liq, vap = _vl_fs(_NH3_LOOP, 200.0, P_op_bar=200.0,
                                       target="vapor")
        fsv.solve_mechanical_separators(fs)
        self.assertEqual(vap.phase, "gas")
        self.assertEqual(liq.phase, "liquid")

    def test_ammonia_purga_gas_y_sin_condensacion_ficticia(self):
        fs = _example("ammonia")
        res = _solve(fs)
        self.assertEqual(res.overall_status, "ok")
        purga = _by_name(fs.streams, "S-purga")
        self.assertEqual(purga.phase, "gas")
        # Como gas a 30 °C y 200 bar: ≈ +1,8 kW (antes −63,2 kW como líquido).
        self.assertGreater(stream_enthalpy_kW(purga), 0.0)
        self.assertAlmostEqual(_by_name(fs.blocks, "V-101").duty, 0.0,
                               delta=1e-6)
        # El enfriador ya no «condensa» H₂ y N₂: −570,7 kW (antes −635,7).
        self.assertAlmostEqual(_by_name(fs.blocks, "E-102").duty, -570.67,
                               delta=0.5)
        self.assertAlmostEqual(_by_name(fs.streams, "S-NH3").mass_flow,
                               1442.1, delta=0.5)

    def test_methanol_purga_gas(self):
        fs = _example("methanol")
        res = _solve(fs)
        self.assertEqual(res.overall_status, "ok")
        purge = _by_name(fs.streams, "S-purge")
        self.assertEqual(purge.phase, "gas")
        self.assertGreater(stream_enthalpy_kW(purge), 0.0)


class TestPresionDeOperacion(unittest.TestCase):
    """Hallazgo 8."""

    def test_sin_p_declarada_usa_la_de_la_alimentacion(self):
        fs, b, feed, liq, vap = _vl_fs(_NH3_LOOP, 200.0, P_op_bar=1.0)
        self.assertEqual(fsv._sep_operating_pressure(b, feed), 200.0)
        fsv.solve_mechanical_separators(fs)
        self.assertGreater(liq.mass_flow, 1400.0)

    def test_p_declarada_se_respeta(self):
        # A 5 bar declarados el NH₃ (Psat(30 °C) ≈ 11,7 bar) no condensa,
        # aunque la corriente venga a 200 bar.
        fs, b, feed, liq, vap = _vl_fs(_NH3_LOOP, 200.0, P_op_bar=5.0)
        self.assertEqual(fsv._sep_operating_pressure(b, feed), 5.0)
        msgs = fsv.solve_mechanical_separators(fs)
        self.assertEqual(liq.mass_flow, 0.0)
        self.assertEqual(vap.phase, "gas")
        self.assertTrue(any("pass-through" in m for m in msgs))

    def test_ammonia_sin_p_op_condensa_nh3_con_la_p_hidraulica(self):
        fs = _example("ammonia")
        _by_name(fs.blocks, "V-101").P_op_bar = 1.0
        res = _solve(fs)
        self.assertEqual(res.overall_status, "ok")
        self.assertAlmostEqual(_by_name(fs.streams, "S-4").pressure_bar,
                               200.0, delta=0.5)
        self.assertAlmostEqual(_by_name(fs.streams, "S-NH3").mass_flow,
                               1442.1, delta=0.5)
        self.assertFalse(any("V-101" in w and "pass-through" in w
                             for w in res.energy_warnings))


class TestFlashCasiMonofasico(unittest.TestCase):
    """Hallazgo 11."""

    def _fs(self):
        blocks = {"1": {"id": 1, "name": "V-1", "eq_type": "Vessel — vertical",
                        "S": 0.0, "x": 0.0, "y": 0.0, "flash_active": True,
                        "flash_T_K": 298.15, "flash_P_bar": 10.0}}
        streams = {
            "10": {"id": 10, "name": "F", "src": 0, "dst": 1,
                   "mass_flow": 10000.0, "role": "feed", "temperature": 25.0,
                   "pressure_bar": 10.0, "phase": "liquid",
                   "composition": {"water": 0.997, "hydrogen": 0.003},
                   "mass_flow_locked": True, "composition_locked": True,
                   "temperature_locked": True, "pressure_locked": True},
            "11": {"id": 11, "name": "V", "src": 1, "dst": 0,
                   "src_port": "vapor", "role": "product", "composition": {}},
            "12": {"id": 12, "name": "L", "src": 1, "dst": 0,
                   "src_port": "liquido", "role": "product",
                   "composition": {}},
        }
        return fm.Flowsheet.from_dict({"blocks": blocks, "streams": streams,
                                       "_next_id": 100})

    @staticmethod
    def _h2(fs, name):
        s = _by_name(fs.streams, name)
        return s.mass_flow * s.composition.get("hydrogen", 0.0)

    def test_solve_flashes_conserva_el_h2(self):
        fs = self._fs()
        msgs = fsv.solve_flashes(fs)
        self.assertTrue(any("single-phase" in m for m in msgs))
        h2_out = self._h2(fs, "V") + self._h2(fs, "L")
        self.assertAlmostEqual(h2_out, 30.0, delta=1e-6)
        m_out = sum(_by_name(fs.streams, n).mass_flow for n in ("V", "L"))
        self.assertAlmostEqual(m_out, 10000.0, delta=1e-6)
        self.assertGreater(_by_name(fs.streams, "V").mass_flow, 30.0)

    def test_solve_completo_coincide_con_el_flash(self):
        fs_flash = self._fs()
        fsv.solve_flashes(fs_flash)
        fs = self._fs()
        _solve(fs)
        self.assertAlmostEqual(_by_name(fs.streams, "V").mass_flow,
                               _by_name(fs_flash.streams, "V").mass_flow,
                               delta=1e-6)
        self.assertAlmostEqual(self._h2(fs, "V") + self._h2(fs, "L"), 30.0,
                               delta=1e-6)


if __name__ == "__main__":
    unittest.main()

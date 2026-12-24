"""Entalpía residual de Peng-Robinson en las corrientes (tarea D1).

Modelo de corriente: h = h_gi + peso(p)·H^R en la fase vapor de las
corrientes que no son agua pura (stream_enthalpy.vapor_residual); máquina
de gas real (compressor_thermo._real_gas_machine) y aviso del solver
[W-EOS-RESIDUAL]. La verificación de H^R y S^R está en
tests/test_eos_residual.py.
"""
import copy
import math
import os
import sys
import unittest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import eos
import stream_enthalpy as se


def _stream(comp, T_C, p_bar, phase="gas", beta=1.0):
    s = se._CompStream(comp, T_C, phase, beta, p_bar)
    s.mass_flow = 3600.0 * 8760.0 / 1000.0      # 1 kg/s en t/a
    return s


class TestCorriente(unittest.TestCase):
    def test_metano_a_80_bar(self):
        h80 = se.specific_enthalpy_kJ_kg({"methane": 1.0}, 26.85, "gas", 1.0, 80.0)
        h_gi = se.specific_enthalpy_kJ_kg({"methane": 1.0}, 26.85, "gas", 1.0)
        hr = eos.residual_enthalpy_J_mol(["methane"], [1.0], 26.85, 80.0) / 16.04
        self.assertAlmostEqual(h80 - h_gi, hr, places=9)
        self.assertLess(h80 - h_gi, -80.0)

    def test_rampa_de_presion(self):
        comp = {"methane": 1.0}
        h_gi = se.specific_enthalpy_kJ_kg(comp, 26.85, "gas", 1.0)
        for p in (1.013, 3.0, 5.0):
            self.assertEqual(se.specific_enthalpy_kJ_kg(comp, 26.85, "gas", 1.0, p), h_gi)
        full = eos.residual_enthalpy_J_mol(["methane"], [1.0], 26.85, 7.5) / 16.04
        half = se.specific_enthalpy_kJ_kg(comp, 26.85, "gas", 1.0, 7.5) - h_gi
        self.assertAlmostEqual(half, 0.5 * full, places=9)
        r = se.vapor_residual(_stream(comp, 26.85, 10.0))
        self.assertEqual((r["status"], r["peso"]), ("aplicado", 1.0))

    def test_liquido_y_agua_pura_sin_residual(self):
        self.assertIsNone(se.vapor_residual(_stream({"toluene": 1.0}, 50.0, 30.0, "liquid", 0.0)))
        self.assertIsNone(se.vapor_residual(_stream({"water": 1.0}, 300.0, 20.0)))
        # La mezcla con vapor de agua sí lo lleva (agua con PR).
        r = se.vapor_residual(_stream({"water": 0.7, "methane": 0.3}, 400.0, 25.0))
        self.assertEqual(r["status"], "aplicado")

    def test_dos_fases_solo_el_vapor(self):
        comp = {"methane": 0.5, "toluene": 0.5}
        from flowsheet_model import Stream
        s = Stream(1, "f", None, None)
        s.composition, s.temperature, s.pressure_bar = comp, 40.0, 30.0
        s.phase, s.vapor_fraction = "two_phase", 0.5
        s.component_vapor_fractions = {"methane": 1.0, "toluene": 0.0}
        r = se.vapor_residual(s)
        expected = eos.residual_enthalpy_J_mol(["methane"], [1.0], 40.0, 30.0) / 16.04 * 0.5
        self.assertAlmostEqual(r["h_kJ_kg"], expected, places=9)

    def test_sin_constantes_aviso_y_gas_ideal(self):
        comp = {"methane": 0.9, "glucose": 0.1}
        r = se.vapor_residual(_stream(comp, 200.0, 20.0))
        self.assertEqual((r["status"], r["faltan"]), ("sin_constantes", ("glucose",)))
        self.assertEqual(se.specific_enthalpy_kJ_kg(comp, 200.0, "gas", 1.0, 20.0),
                         se.specific_enthalpy_kJ_kg(comp, 200.0, "gas", 1.0))

    def test_rotulado_vapor_pero_liquido_para_pr(self):
        # Tolueno a 200 °C y 25 bar (S-2 de hda): p_sat ≈ 4 bar.
        r = se.vapor_residual(_stream({"toluene": 1.0}, 200.0, 25.0))
        self.assertEqual(r["status"], "fase_liquida")
        # Etileno supercrítico denso (ldpe): T > Tc, sí se aplica.
        r = se.vapor_residual(_stream({"ethylene": 1.0}, 25.0, 159.4))
        self.assertEqual(r["status"], "aplicado")

    def test_override_de_latente_conserva_modelo(self):
        s = _stream({"methane": 1.0}, 26.85, 80.0)
        s.delta_h_vap_override = 500.0
        self.assertIsNone(se.vapor_residual(s))

    def test_inversion_en_t(self):
        s = _stream({"methane": 0.3, "hydrogen": 0.7}, 150.0, 80.0)
        target = se.stream_enthalpy_kW(s)
        probe = copy.copy(s)
        probe.temperature = 20.0
        self.assertAlmostEqual(se.temperature_for_enthalpy(probe, target), 150.0, places=5)


class TestMaquina(unittest.TestCase):
    def _feed(self, p, comp=None):
        from flowsheet_model import Stream
        s = Stream(1, "f", None, None)
        s.composition = comp or {"methane": 1.0}
        s.temperature, s.pressure_bar = 26.85, p
        s.phase, s.vapor_fraction, s.mass_flow = "gas", 1.0, 1000.0
        return s

    def _cierre(self, feed, pout, res):
        out = copy.copy(feed)
        out.temperature, out.pressure_bar = res["T_out_C"], pout
        return (se.stream_enthalpy_kW(out) - se.stream_enthalpy_kW(feed)
                - res["W_gas_kW"] + res["Q_intercool_kW"])

    def test_primera_ley_con_gas_real(self):
        import compressor_thermo as ct
        for pin, pout in ((10.0, 80.0), (5.0, 9.9), (80.0, 10.0), (10.0, 9.9)):
            feed = self._feed(pin)
            res = ct.gas_machine_for_stream(feed, pout, 0.75)
            self.assertIn("Peng-Robinson", res["model"])
            self.assertLess(abs(self._cierre(feed, pout, res)), 1e-8)
        # Expansión 10 → 9,9 bar: entrega trabajo (la rampa evita el salto).
        res = ct.gas_machine_for_stream(self._feed(10.0), 9.9, 0.75)
        self.assertLess(res["W_gas_kW"], 0.0)

    def test_baja_presion_sigue_siendo_gas_ideal(self):
        import compressor_thermo as ct
        res = ct.gas_machine_for_stream(self._feed(1.013), 4.0, 0.75)
        self.assertTrue(res["model"].startswith("ideal gas"))

    def test_estado_isentropico(self):
        import compressor_thermo as ct
        feed = self._feed(20.0)
        res = ct.gas_machine_for_stream(feed, 60.0, 1.0, 1.0, max_ratio_per_stage=4.0)
        # Con η = 1, s(T_sal, 60 bar) = s(T_ent, 20 bar): integral(Cp/T)
        # − R ln(p2/p1) + S^R2 − S^R1 = 0.
        from scipy.integrate import quad
        out = copy.copy(feed)
        out.temperature, out.pressure_bar = res["T_out_C"], 60.0
        r_sp = 8.314 / 16.04
        ds = (quad(lambda t: se._resolve_cp(feed, t - 273.15) / t,
                   feed.temperature + 273.15, res["T_out_K"])[0]
              - r_sp * math.log(3.0)
              + se.vapor_residual(out)["s_kJ_kgK"] - se.vapor_residual(feed)["s_kJ_kgK"])
        self.assertLess(abs(ds), 1e-7)


class TestAvisoSolver(unittest.TestCase):
    def test_hda_avisa_corrientes_liquidas_rotuladas_vapor(self):
        from export_examples import _headless_mocks
        _headless_mocks()
        import examples_registry as reg
        import flowsheet_solver as fsv
        fs = reg.load_example("hda")
        res = fsv.solve(fs)
        avisos = [w for w in res.awareness_warnings if w.startswith("[W-EOS-RESIDUAL]")]
        self.assertEqual(sorted(w.split()[1] for w in avisos), ["S-2:", "S-8:"])
        self.assertEqual(res.overall_status, "ok")


if __name__ == "__main__":
    unittest.main()

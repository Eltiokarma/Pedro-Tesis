"""Entalpía residual de Peng-Robinson en las corrientes (tarea D1).

Modelo de corriente: h = h_gi + H^R a toda presión en la fase vapor de las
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

    def test_residual_a_toda_presion_y_continua(self):
        # Sin umbral ni peso: H^R entera a 1 atm, 5 y 10 bar, y h continua
        # en p (gas ideal = límite p → 0).
        comp = {"methane": 1.0}
        h_gi = se.specific_enthalpy_kJ_kg(comp, 26.85, "gas", 1.0)
        for p in (1.013, 5.0, 7.5, 10.0):
            hr = eos.residual_enthalpy_J_mol(["methane"], [1.0], 26.85, p) / 16.04
            h = se.specific_enthalpy_kJ_kg(comp, 26.85, "gas", 1.0, p)
            self.assertAlmostEqual(h - h_gi, hr, places=9)
            self.assertLess(hr, 0.0)
        self.assertLess(abs(se.specific_enthalpy_kJ_kg(comp, 26.85, "gas", 1.0, 1e-6)
                            - h_gi), 1e-5)
        # A T fija H^R es casi lineal en p a baja presión: el paso de
        # 0,01 bar alrededor de 5 y de 10 bar mueve h en ≈ dH^R/dp·0,01.
        for p in (5.0, 10.0):
            lo = se.specific_enthalpy_kJ_kg(comp, 26.85, "gas", 1.0, p - 0.005)
            hi = se.specific_enthalpy_kJ_kg(comp, 26.85, "gas", 1.0, p + 0.005)
            slope = (se.specific_enthalpy_kJ_kg(comp, 26.85, "gas", 1.0, 2 * p)
                     - h_gi) / (2 * p)
            self.assertAlmostEqual((hi - lo) / 0.01, slope, delta=0.1 * abs(slope))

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

    def test_pasos_chicos_cerca_de_5_y_10_bar(self):
        # El motivo de la antigua rampa 5–10 bar: con un escalón de H^R en
        # 10 bar, una expansión 10 → 9,9 bar de metano «consumía» trabajo.
        # Con H^R continua en p no hay salto: en compresiones y expansiones
        # de ±0,1 bar a ambos lados de 5 y de 10 bar el trabajo isentrópico
        # tiene el signo de Δp y vale v·Δp (v del gas real, Z de PR, en la
        # presión media) dentro del 0,1 %, y la primera ley cierra a 1e-8 kW.
        import compressor_thermo as ct
        mass = 1000.0 * 1000.0 / (3600.0 * 8760.0)          # kg/s
        for p0 in (5.0, 10.0):
            for pin, pout in ((p0 - 0.1, p0), (p0, p0 + 0.1),
                              (p0 + 0.1, p0), (p0, p0 - 0.1)):
                feed = self._feed(pin)
                res = ct.gas_machine_for_stream(feed, pout, 0.75)
                self.assertIn("Peng-Robinson", res["model"])
                self.assertLess(abs(self._cierre(feed, pout, res)), 1e-8)
                pm = 0.5 * (pin + pout)
                tm = 0.5 * (feed.temperature + res["T_isen_C"])
                z = se.vapor_residual(_stream({"methane": 1.0}, tm, pm))["Z"]
                v = z * 8.314 / 16.04 * (tm + 273.15) / (pm * 100.0)   # m³/kg
                w_s = res["W_isen_kW"] / mass                           # kJ/kg
                self.assertAlmostEqual(w_s / (v * (pout - pin) * 100.0), 1.0, delta=1e-3)
                if pout > pin:
                    self.assertGreater(res["W_gas_kW"], 0.0)
                    self.assertGreater(res["T_out_C"], feed.temperature)
                else:
                    self.assertLess(res["W_gas_kW"], 0.0)
                    self.assertLess(res["T_out_C"], feed.temperature)

    def test_baja_presion_tiende_al_gas_ideal(self):
        # A 1–4 bar la máquina ya lleva la residual, pero su efecto en el
        # trabajo es pequeño: < 1 % frente al camino de gas ideal.
        import compressor_thermo as ct
        res = ct.gas_machine_for_stream(self._feed(1.013), 4.0, 0.75)
        self.assertIn("Peng-Robinson", res["model"])
        real = ct._residual_applies
        try:
            ct._residual_applies = lambda *a: False
            ideal = ct.gas_machine_for_stream(self._feed(1.013), 4.0, 0.75)
        finally:
            ct._residual_applies = real
        self.assertTrue(ideal["model"].startswith("ideal gas"))
        self.assertAlmostEqual(res["W_gas_kW"] / ideal["W_gas_kW"], 1.0, delta=0.01)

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
        # D3.2 corrigió el ejemplo (S-2 líquido; T-101 a 1,013 bar): ya no
        # quedan corrientes líquidas rotuladas vapor.
        avisos = [w for w in res.awareness_warnings if w.startswith("[W-EOS-RESIDUAL]")]
        self.assertEqual(avisos, [])
        self.assertEqual(res.overall_status, "ok")
        # Con S-2 rotulada vapor otra vez (tolueno a 200 °C y 25 bar, sin
        # raíz de vapor en Peng-Robinson) el aviso vuelve.
        fs = reg.load_example("hda")
        next(s for s in fs.streams.values() if s.name == "S-2").phase = "vapor"
        res = fsv.solve(fs)
        avisos = [w for w in res.awareness_warnings if w.startswith("[W-EOS-RESIDUAL]")]
        self.assertEqual(sorted(w.split()[1] for w in avisos), ["S-2:"])


if __name__ == "__main__":
    unittest.main()

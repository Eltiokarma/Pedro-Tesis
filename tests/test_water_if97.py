"""Adaptador IF97 → base de entalpía del solver (tarea A2).

Los valores esperados salen de `steam_tables` (verificado 44/44 contra
IAPWS R7-97(2012) en `gate_steam_tables.py`) y de las tablas impresas de
IF97 donde se indica. Se comparan diferencias de entalpía, que no dependen
del cero de referencia.
"""
import os
import sys
import unittest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import steam_tables as st
import stream_enthalpy as se


def _h_liq(T_C):
    return se.specific_enthalpy_kJ_kg({"water": 1.0}, T_C, "liquid")


class TestCriterioAguaPura(unittest.TestCase):
    def test_agua_sola(self):
        self.assertEqual(se.pure_water_fraction({"water": 1.0}), 1.0)
        self.assertEqual(se.pure_water_fraction({}, "water"), 1.0)
        self.assertEqual(se.pure_water_fraction({"Water": 2.0}), 1.0)

    def test_tolerancia_un_ppm(self):
        self.assertIsNotNone(se.pure_water_fraction({"water": 1.0, "NaCl": 1e-6}))
        self.assertIsNone(se.pure_water_fraction({"water": 1.0, "NaCl": 2e-6}))

    def test_mezclas_y_casos_invalidos(self):
        self.assertIsNone(se.pure_water_fraction({"water": 0.5, "ethanol": 0.5}))
        self.assertIsNone(se.pure_water_fraction({"ethanol": 1.0}))
        self.assertIsNone(se.pure_water_fraction({}))
        self.assertIsNone(se.pure_water_fraction({"water": float("nan")}))
        self.assertIsNone(se.pure_water_fraction({"water": 0.0}))


H0 = st.saturation_properties(T_K=298.15)["hf_kJ_kg"]   # cero del solver en IF97


class TestVaporIF97(unittest.TestCase):
    def test_desfase_de_referencia(self):
        # Líquido saturado a 25 °C: h = 104,83 kJ/kg en tablas IF97.
        self.assertAlmostEqual(se.if97_reference_kJ_kg(), H0, places=12)
        self.assertAlmostEqual(H0, 104.83, delta=0.01)

    def test_vapor_es_if97_menos_desfase_constante(self):
        for p_bar, T in ((1.0, 150.0), (10.0, 300.0), (40.0, 400.0), (60.0, 450.0)):
            ref = st.properties_pT(p_bar / 10, T + 273.15)["h_kJ_kg"] - H0
            self.assertAlmostEqual(se.water_vapor_enthalpy_if97_kJ_kg(T, p_bar), ref, places=9)

    def test_hg_publicado_1_MPa(self):
        # h_g(1 MPa) = 2777,1 kJ/kg (tabla de saturación por presiones).
        T = st.saturation_temperature_K(1.0) - 273.15
        h = se.water_vapor_enthalpy_if97_kJ_kg(T, 10.0)
        self.assertAlmostEqual(h + H0, 2777.1, delta=0.1)

    def test_salto_de_fase_es_hfg_mas_error_del_liquido_del_modelo(self):
        # h_vap(T_sat) − h_liq,modelo(T_sat) = h_fg,IF97 + (h_f,IF97 − H0 − h_liq,modelo):
        # el segundo término es el desvío del líquido del modelo (Cp, sin
        # presión) frente al líquido saturado IF97: el Δh a presión constante
        # medido en A1 (<= 0,18 %) más v·(p_sat − p_sat,25 °C), ~1 kJ/kg a 10 bar.
        for p_bar in (1.0, 3.0, 10.0, 40.0):
            sat = st.saturation_properties(p_MPa=p_bar / 10)
            T = sat["T_K"] - 273.15
            jump = se.water_vapor_enthalpy_if97_kJ_kg(T, p_bar) - _h_liq(T)
            liquid_error = sat["hf_kJ_kg"] - H0 - _h_liq(T)
            self.assertAlmostEqual(jump, sat["hfg_kJ_kg"] + liquid_error, places=9)
            self.assertLess(abs(liquid_error), 0.006 * (sat["hf_kJ_kg"] - H0))
            self.assertLess(abs(liquid_error), 0.003 * sat["hfg_kJ_kg"])

    def test_cero_coherente_con_el_modelo_a_25C(self):
        # Vapor saturado a 25 °C: h_fg IF97 = 2441,7 kJ/kg; el modelo
        # anterior daba 2442,4 (ΔH_f gas − líquido). El cero no salta.
        h = se.water_vapor_enthalpy_if97_kJ_kg(25.0, 0.0317)
        self.assertAlmostEqual(h, 2441.7, delta=0.1)
        old = se.specific_enthalpy_kJ_kg({"water": 1.0}, 25.0, "vapor")
        self.assertLess(abs(h - old), 1.0)

    def test_vapor_bajo_su_saturacion_se_evalua_saturado_a_T(self):
        # 200 °C a 40 bar (T_sat = 250,4 °C): vapor saturado a 200 °C.
        h = se.water_vapor_enthalpy_if97_kJ_kg(200.0, 40.0)
        self.assertAlmostEqual(h + H0, st.saturation_properties(T_K=473.15)["hg_kJ_kg"],
                               places=9)

    def test_continuo_al_cruzar_la_saturacion(self):
        T_sat = st.saturation_temperature_K(4.0) - 273.15
        lo = se.water_vapor_enthalpy_if97_kJ_kg(T_sat - 1e-7, 40.0)
        hi = se.water_vapor_enthalpy_if97_kJ_kg(T_sat + 1e-7, 40.0)
        self.assertAlmostEqual(lo, hi, delta=1e-3)

    def test_fuera_de_dominio_devuelve_none(self):
        self.assertIsNone(se.water_vapor_enthalpy_if97_kJ_kg(400.0, 250.0))  # región 3
        self.assertIsNone(se.water_vapor_enthalpy_if97_kJ_kg(900.0, 1.0))    # región 5
        self.assertIsNone(se.water_vapor_enthalpy_if97_kJ_kg(-5.0, 1.0))
        self.assertIsNone(se.water_vapor_enthalpy_if97_kJ_kg(150.0, 0.0))
        self.assertIsNone(se.water_vapor_enthalpy_if97_kJ_kg(150.0, None))


if __name__ == "__main__":
    unittest.main(verbosity=2)

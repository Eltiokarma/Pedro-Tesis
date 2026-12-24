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


# ── Conexión al solver (A2): estados tomados de los ejemplos ──────────────
from flowsheet_model import SEC_PER_YEAR, TM_TO_KG, Stream  # noqa: E402

KG_S = SEC_PER_YEAR / TM_TO_KG   # 1 kg/s en t/a: H [kW] = h [kJ/kg]


def _stream(T, p, phase="vapor", x=0.0, comp=None):
    return Stream(1, "s", 0, 1, mass_flow=KG_S, composition=comp or {"water": 1.0},
                  phase=phase, vapor_fraction=x, temperature=T, pressure_bar=p)


class TestCorrientesDeAguaPura(unittest.TestCase):
    # Valores impresos: tablas de vapor de Çengel y Boles, Termodinámica,
    # Tablas A-5 y A-6 (redondeo a 0,1 kJ/kg; basadas en IAPWS-95, que
    # IF97 reproduce dentro de esa cifra).
    def test_rankine_60_bar_450C(self):
        h = se.stream_enthalpy_kW(_stream(450.0, 60.0))
        self.assertAlmostEqual(h + H0, 3302.9, delta=0.2)

    def test_steam_turbine_40_bar_400C(self):
        h = se.stream_enthalpy_kW(_stream(400.0, 40.0))
        self.assertAlmostEqual(h + H0, 3214.5, delta=0.2)

    def test_vapor_de_media_saturado_30_bar(self):
        # Ejemplo industrial: S-MP-steam a 30 bar saturado; h_g = 2803,2.
        T_sat = st.saturation_temperature_K(3.0) - 273.15
        h = se.stream_enthalpy_kW(_stream(T_sat, 30.0))
        self.assertAlmostEqual(h + H0, 2803.2, delta=0.1)

    def test_dos_fases_mezcla_liquido_del_modelo_y_vapor_if97(self):
        T_sat = st.saturation_temperature_K(0.01) - 273.15
        hg = st.saturation_properties(p_MPa=0.01)["hg_kJ_kg"] - H0
        h = se.stream_enthalpy_kW(_stream(T_sat, 0.1, "two_phase", 0.8))
        self.assertAlmostEqual(h, 0.2 * _h_liq(T_sat) + 0.8 * hg, places=6)

    def test_liquido_y_mezclas_no_cambian(self):
        # El líquido conserva el modelo de Cp (con o sin presión).
        self.assertEqual(se.stream_enthalpy_kW(_stream(80.0, 30.0, "liquid")), _h_liq(80.0))
        # Una mezcla (1 % de etanol) no usa IF97: sigue con el modelo
        # anterior más la entalpía residual de Peng-Robinson (D1).
        comp = {"water": 0.99, "ethanol": 0.01}
        s = _stream(200.0, 25.0, comp=comp)
        self.assertEqual(
            se.stream_enthalpy_kW(s),
            se.specific_enthalpy_kJ_kg(comp, 200.0, "vapor", 1.0)
            + se.vapor_residual(s)["h_kJ_kg"])

    def test_sin_presion_conserva_el_modelo_anterior(self):
        with_p = se.specific_enthalpy_kJ_kg({"water": 1.0}, 450.0, "vapor", 1.0, 60.0)
        without = se.specific_enthalpy_kJ_kg({"water": 1.0}, 450.0, "vapor", 1.0)
        self.assertAlmostEqual(with_p, se.stream_enthalpy_kW(_stream(450.0, 60.0)), places=9)
        self.assertGreater(without - with_p, 50.0)   # el gas ideal sobrestima a 60 bar

    def test_override_manual_de_latente_conserva_el_modelo_anterior(self):
        # Con ΔH_vap manual la h no depende de p (modelo anterior), y difiere de IF97.
        a, b = _stream(450.0, 60.0), _stream(450.0, 1.0)
        a.delta_h_vap_override = b.delta_h_vap_override = 2257.0
        self.assertEqual(se.stream_enthalpy_kW(a), se.stream_enthalpy_kW(b))
        self.assertGreater(abs(se.stream_enthalpy_kW(a)
                               - se.stream_enthalpy_kW(_stream(450.0, 60.0))), 1.0)

    def test_inversion_vuelve_a_la_rama_sobrecalentada(self):
        for T in (250.6, 300.0, 400.0):
            s = _stream(T, 40.0)
            target = se.stream_enthalpy_kW(s)
            s.temperature = 200.0
            self.assertAlmostEqual(se.temperature_for_enthalpy(s, target), T, places=6)


class TestMaquinasDeVapor(unittest.TestCase):
    def test_expansion_isentropica_rankine_contra_tabla(self):
        # 6 MPa, 450 °C: s = 6.7219 kJ/(kg K). A 10 kPa: s_f = 0.6492,
        # s_fg = 7.5010, h_f = 191.81, h_fg = 2392.1 → x_s = 0.8096,
        # Δh_s = 3302.9 − (191.81 + 0.8096·2392.1) = 1174.4 kJ/kg.
        from steam_expander import wet_steam_expander
        r = wet_steam_expander(_stream(450.0, 60.0), 0.1, 1.0, 1.0)
        self.assertAlmostEqual(r["isentropic_vapor_fraction"], 0.8096, delta=5e-4)
        self.assertAlmostEqual(-r["W_isen_kW"], 1174.4, delta=1.0)
        self.assertAlmostEqual(r["s_out_kJ_kgK"], r["s_in_kJ_kgK"], places=9)

    def test_expansion_real_cierra_primera_ley(self):
        from steam_expander import wet_steam_expander
        feed = _stream(400.0, 40.0)
        r = wet_steam_expander(feed, 4.0, 0.75, 0.95)
        out = _stream(r["T_out_C"], 4.0, r["phase"], r["vapor_fraction"])
        dh = se.stream_enthalpy_kW(out) - se.stream_enthalpy_kW(feed)
        self.assertAlmostEqual(dh, r["W_act_kW"] - r["Q_mechanical_loss_kW"], places=8)
        # Salida sobrecalentada: T_sat(4 bar) = 143.6 °C.
        self.assertEqual(r["phase"], "vapor")
        self.assertGreater(r["T_out_C"], 143.6)

    def test_compresor_de_vapor_isentropico_y_cierre(self):
        from compressor_thermo import gas_machine_for_stream
        feed = _stream(180.0, 1.0, "gas")
        r = gas_machine_for_stream(feed, 3.0, 1.0, 1.0)
        self.assertAlmostEqual(r["s_out_kJ_kgK"], r["s_in_kJ_kgK"], places=8)
        ref = st.properties_ps(0.3, st.properties_pT(0.1, 453.15)["s_kJ_kg_K"])
        self.assertAlmostEqual(r["T_out_K"], ref["T_K"], places=6)
        out = _stream(r["T_out_C"], 3.0, "vapor")
        self.assertAlmostEqual(se.stream_enthalpy_kW(out) - se.stream_enthalpy_kW(feed),
                               r["W_act_kW"], places=8)

    def test_interenfriador_no_condensa_y_baja_el_trabajo(self):
        """1 → 20 bar desde vapor saturado a 100 °C, en 3 etapas.

        A 2,7 bar T_sat = 130 °C: enfriar a 100 °C condensaría. Antes el
        vapor quedaba evaluado saturado a 1 bar y el trabajo salía 1,84
        veces el de una sola etapa. Interenfriar debe bajarlo.
        """
        from steam_expander import steam_compressor
        feed = _stream(100.0, 1.0, "vapor")
        tres = steam_compressor(feed, 20.0, max_ratio_per_stage=4.0)
        una = steam_compressor(feed, 20.0, max_ratio_per_stage=25.0)
        self.assertEqual((tres["n_stages"], una["n_stages"]), (3, 1))
        self.assertLess(tres["W_gas_kW"], una["W_gas_kW"])
        self.assertLess(tres["T_out_C"], una["T_out_C"])
        self.assertGreater(tres["Q_intercool_kW"], 0)
        out = _stream(tres["T_out_C"], 20.0, "vapor")
        self.assertAlmostEqual(
            se.stream_enthalpy_kW(out) - se.stream_enthalpy_kW(feed),
            tres["W_gas_kW"] - tres["Q_intercool_kW"], places=6)

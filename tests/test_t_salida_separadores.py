"""
tests/test_t_salida_separadores.py — T de salida de separadores mecánicos
y secadores (auditoría solver 2, hallazgo 2; auditoría solver 1, H3).

Antes las salidas de filtros, centrífugas, decantadores, ciclones y
secadores se quedaban en los 25 °C del reinicio, y las alimentaciones de
frontera sin lock también se pisaban con 25 °C.  Con una entrada caliente
el balance de energía del bloque perdía hasta el 100 % y el estado seguía
en `ok`.

Cubre, con solve() completo:
  · cada familia (filtro legacy, centrífuga, decantador, ciclón nuevo y
    legacy) con entrada caliente: salidas a la T de la entrada y energía
    cerrada;
  · locks de T respetados;
  · varias entradas: T de mezcla por entalpía;
  · secador con duty fijado (T común por balance) y sin duty (aviso);
  · alimentación de frontera sin lock: conserva su T declarada y el solve
    es idempotente.
"""
import os
import sys
import unittest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import flowsheet_model as fm
import flowsheet_solver as fsv
from stream_enthalpy import stream_enthalpy_kW


def _fs(eq_type, feeds, out_ports, **block_kw):
    """Un bloque, alimentaciones de frontera SIN lock de T y salidas libres.

    feeds: lista de (masa t/a, composición, T °C, fase)."""
    fs = fm.Flowsheet()
    b = fm.Block(id=1, name="X-1", eq_type=eq_type, S=10.0)
    for k, v in block_kw.items():
        setattr(b, k, v)
    fs.blocks[1] = b
    sid = 2
    for mass, comp, T, phase in feeds:
        s = fm.Stream(id=sid, name=f"S-in{sid}", src=0, dst=1,
                      mass_flow=mass, composition=dict(comp),
                      main_component=max(comp, key=comp.get),
                      temperature=T, phase=phase)
        s.mass_flow_locked = True
        s.composition_locked = True
        fs.streams[sid] = s
        sid += 1
    outs = {}
    for port in out_ports:
        s = fm.Stream(id=sid, name=f"S-{port}", src=1, dst=0, src_port=port)
        fs.streams[sid] = s
        outs[port] = s
        sid += 1
    return fs, b, outs


def _residual_kW(fs, b):
    ins = [s for s in fs.streams.values() if s.dst == b.id]
    outs = [s for s in fs.streams.values() if s.src == b.id and s.mass_flow > 0]
    h_in = sum(stream_enthalpy_kW(s) for s in ins)
    h_out = sum(stream_enthalpy_kW(s) for s in outs)
    return h_out - h_in - b.duty, max(abs(h_in), abs(h_out), 1.0)


def _no_energy_block_warning(test, res, b):
    test.assertFalse(
        [w for w in res.awareness_warnings
         if "W-ENERGY-BLOCK" in str(w) and f" {b.name}:" in str(w)])


class TestEntradaCaliente(unittest.TestCase):
    def _check(self, fs, b, outs, T_feed):
        res = fsv.solve(fs)
        live = [s for s in outs.values() if s.mass_flow > 0]
        self.assertGreaterEqual(len(live), 2)
        for s in live:
            self.assertAlmostEqual(s.temperature, T_feed, places=6, msg=s.name)
        resid, scale = _residual_kW(fs, b)
        self.assertLess(abs(resid), 1e-6 * scale, msg=f"resid={resid}")
        _no_energy_block_warning(self, res, b)
        return res

    def test_filtro_legacy(self):
        fs, b, outs = _fs(
            "Filter — belt",
            [(1000.0, {"sucrose": 0.4, "water": 0.6}, 70.0, "liquid")],
            ["producto", "venteo"],
            separator_active=True, solids_recovery=0.95, cake_moisture=0.1,
            solid_components=["sucrose"])
        self._check(fs, b, outs, 70.0)

    def test_centrifuga_mech_sep(self):
        fs, b, outs = _fs(
            "Centrifuge — disc stack",
            [(1000.0, {"silica": 0.15, "water": 0.85}, 60.0, "liquid")],
            ["solido", "liquido"],
            mech_sep_active=True, mech_sep_efficiency=0.92,
            mech_sep_target_phase="solid")
        self._check(fs, b, outs, 60.0)

    def test_decantador(self):
        fs, b, outs = _fs(
            "Decanter — gravity",
            [(1000.0, {"biodiesel": 0.5, "glycerin": 0.5}, 60.0, "liquid")],
            ["fase_pesada", "fase_liviana"],
            mech_sep_active=True, mech_sep_efficiency=0.95,
            mech_sep_target_phase="liquid")
        self._check(fs, b, outs, 60.0)

    def test_ciclon_mech_sep(self):
        fs, b, outs = _fs(
            "Cyclone — gas/solid",
            [(50000.0, {"nitrogen": 0.8, "carbon dioxide": 0.18,
                        "silica": 0.02}, 180.0, "gas")],
            ["producto", "venteo"],
            mech_sep_active=True, mech_sep_efficiency=0.9,
            mech_sep_target_phase="solid")
        self._check(fs, b, outs, 180.0)

    def test_ciclon_legacy(self):
        fs, b, outs = _fs(
            "Cyclone — gas/solid",
            [(1000.0, {"silica": 0.10, "nitrogen": 0.90}, 150.0, "gas")],
            ["producto", "venteo"],
            cyclone_active=True, collection_efficiency=0.92,
            solid_components=["silica"])
        self._check(fs, b, outs, 150.0)


class TestLocksYMezcla(unittest.TestCase):
    def test_lock_de_salida_respetado(self):
        fs, b, outs = _fs(
            "Decanter — gravity",
            [(1000.0, {"biodiesel": 0.5, "glycerin": 0.5}, 60.0, "liquid")],
            ["fase_pesada", "fase_liviana"],
            mech_sep_active=True, mech_sep_efficiency=0.95,
            mech_sep_target_phase="liquid")
        outs["fase_pesada"].temperature = 45.0
        outs["fase_pesada"].temperature_locked = True
        fsv.solve(fs)
        self.assertEqual(outs["fase_pesada"].temperature, 45.0)
        self.assertAlmostEqual(outs["fase_liviana"].temperature, 60.0, places=6)

    def test_dos_entradas_mezcla_por_entalpia(self):
        fs, b, outs = _fs(
            "Filter — belt",
            [(600.0, {"sucrose": 0.4, "water": 0.6}, 80.0, "liquid"),
             (400.0, {"sucrose": 0.4, "water": 0.6}, 30.0, "liquid")],
            ["producto", "venteo"],
            separator_active=True, solids_recovery=0.95, cake_moisture=0.1,
            solid_components=["sucrose"])
        # El solver de separadores toma una sola alimentación (hallazgo 7,
        # fuera de este cambio): aquí se prueba solo la T de mezcla.
        ins = [s for s in fs.streams.values() if s.dst == 1]
        h_in = sum(stream_enthalpy_kW(s) for s in ins)
        T_mix = fsv._common_temperature(ins, h_in, 80.0)
        self.assertTrue(30.0 < T_mix < 80.0)
        self.assertAlmostEqual(T_mix, 60.0, delta=0.5)   # misma Cp ≈ media másica
        probes = []
        for s in ins:
            p = fm.Stream(**{k: getattr(s, k) for k in
                             ("id", "name", "src", "dst", "mass_flow",
                              "composition", "main_component", "phase")})
            p.temperature = T_mix
            probes.append(p)
        self.assertAlmostEqual(sum(stream_enthalpy_kW(p) for p in probes),
                               h_in, delta=1e-6 * abs(h_in))


class TestSecador(unittest.TestCase):
    def _dryer(self, **kw):
        return _fs(
            "Dryer — drum",
            [(1000.0, {"sucrose": 0.6, "water": 0.4}, 60.0, "liquid")],
            ["producto", "venteo"],
            dryer_active=True, final_moisture=0.05,
            moisture_component="water", **kw)

    def test_con_duty_fijado_cierra_energia(self):
        # 368 t/a de agua evaporada piden ≈ 28 kW de latente; 35 kW la
        # evaporan y calientan producto y vapor por encima de la entrada.
        fs, b, outs = self._dryer(duty=35.0, duty_locked=True)
        res = fsv.solve(fs)
        T_dry = outs["producto"].temperature
        T_vap = outs["venteo"].temperature
        self.assertAlmostEqual(T_dry, T_vap, places=6)
        self.assertGreater(T_dry, 60.0)
        resid, scale = _residual_kW(fs, b)
        self.assertLess(abs(resid), 1e-6 * scale, msg=f"resid={resid}")
        _no_energy_block_warning(self, res, b)

    def test_duty_imposible_es_error(self):
        # 300 kW no caben en [-273, 1500] °C: error explícito, no 25 °C mudos.
        fs, b, outs = self._dryer(duty=300.0, duty_locked=True)
        res = fsv.solve(fs)
        self.assertTrue(any("X-1" in e and "duty=300.0" in e
                            for e in res.energy_balance_errors))
        self.assertEqual(res.overall_status, "error")

    def test_sin_duty_avisa(self):
        fs, b, outs = self._dryer()
        res = fsv.solve(fs)
        self.assertAlmostEqual(outs["producto"].temperature, 60.0, places=6)
        self.assertAlmostEqual(outs["venteo"].temperature, 60.0, places=6)
        self.assertTrue(any("Dryer X-1" in w and "calor de secado" in w
                            for w in res.energy_warnings))


class TestAlimentacionDeFrontera(unittest.TestCase):
    def test_t_declarada_sin_lock_se_conserva_e_idempotente(self):
        fs, b, outs = _fs(
            "Centrifuge — disc stack",
            [(1000.0, {"limestone": 0.15, "water": 0.85}, 45.0, "liquid")],
            ["solido", "liquido"],
            mech_sep_active=True, mech_sep_efficiency=0.92,
            mech_sep_target_phase="solid")
        feed = fs.streams[2]
        self.assertFalse(feed.temperature_locked)
        fsv.solve(fs)
        first = {s.name: s.temperature for s in fs.streams.values()}
        fsv.solve(fs)
        second = {s.name: s.temperature for s in fs.streams.values()}
        self.assertEqual(feed.temperature, 45.0)
        self.assertEqual(first, second)

    def test_corriente_interna_sin_lock_se_recalcula(self):
        # Una salida con T vieja (no frontera) vuelve a calcularse.
        fs, b, outs = _fs(
            "Centrifuge — disc stack",
            [(1000.0, {"limestone": 0.15, "water": 0.85}, 45.0, "liquid")],
            ["solido", "liquido"],
            mech_sep_active=True, mech_sep_efficiency=0.92,
            mech_sep_target_phase="solid")
        outs["liquido"].temperature = 99.0
        fsv.solve(fs)
        self.assertAlmostEqual(outs["liquido"].temperature, 45.0, places=6)


if __name__ == "__main__":
    unittest.main()

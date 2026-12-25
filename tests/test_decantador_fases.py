"""
tests/test_decantador_fases.py — El decantador líquido-líquido manda cada
fase por la salida que le corresponde, aunque la hoja no declare puertos.

Antes: sin puertos fase_pesada/fase_liviana, `_pick_outs_by_port` tomaba
la primera salida declarada como fase pesada.  En `solvent_rec` eso sacaba
1 746 t/a de agua pura por «S-hexano» y 58 254 t/a de hexano por «S-agua»,
con estado ok y sin aviso (auditoría del solver, hallazgo 1).

Criterio ahora (`_assign_decanter_outlets`):
  1. puerto de fase, si lo hay (manda sobre el nombre);
  2. si no, el componente que nombra la corriente o su componente principal
     declarado;
  3. si nada decide, orden de declaración con aviso ⚠ (estado warning).

También cubre el reparto de componentes de densidad intermedia (hallazgo 9):
la trioleína sigue al FAME y no a la glicerina.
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


def _decanter(outlets, feed_comp=None, eq_type="Decanter — gravity"):
    """Hoja mínima: alimentación fija → decantador → salidas.
    `outlets` = lista de (nombre, puerto, componente principal declarado)."""
    feed_comp = feed_comp or {"hexane": 0.97, "water": 0.03}
    fs = fm.Flowsheet()
    b = fm.Block(id=1, name="D-1", eq_type=eq_type, S=10.0)
    b.mech_sep_active = True
    b.mech_sep_efficiency = 0.97
    b.mech_sep_target_phase = "liquid"
    fs.blocks[1] = b
    feed = fm.Stream(id=2, name="S-in", src=0, dst=1, mass_flow=60000.0,
                     composition=dict(feed_comp),
                     main_component=max(feed_comp, key=feed_comp.get))
    feed.mass_flow_locked = True
    feed.composition_locked = True
    fs.streams[2] = feed
    outs = {}
    for i, (name, port, main) in enumerate(outlets):
        s = fm.Stream(id=3 + i, name=name, src=1, dst=0, src_port=port,
                      main_component=main)
        s._main_declared = main
        fs.streams[3 + i] = s
        outs[name] = s
    return fs, outs


def _solve_example(key):
    path = os.path.join(_PARENT, "data", "examples", f"{key}.json")
    with open(path, encoding="utf-8") as fh:
        fs = fm.Flowsheet.from_dict(json.load(fh))
    with contextlib.redirect_stdout(io.StringIO()):
        res = fsv.solve(fs)
    return fs, res, {s.name: s for s in fs.streams.values()}


class TestSolventRec(unittest.TestCase):
    """El ejemplo real que tenía las fases cambiadas."""

    @classmethod
    def setUpClass(cls):
        cls.fs, cls.res, cls.s = _solve_example("solvent_rec")

    def test_s_hexano_es_la_fase_organica(self):
        hx = self.s["S-hexano"]
        self.assertAlmostEqual(hx.mass_flow, 58254.0, delta=1.0)
        self.assertGreater(hx.composition.get("hexane", 0.0), 0.99)
        self.assertEqual(hx.main_component, "hexane")

    def test_s_agua_es_la_fase_acuosa(self):
        ag = self.s["S-agua"]
        self.assertAlmostEqual(ag.mass_flow, 1746.0, delta=1.0)
        self.assertAlmostEqual(ag.composition.get("water", 0.0), 1.0,
                               places=6)
        self.assertNotIn("hexane", ag.composition)

    def test_sin_aviso_porque_los_nombres_deciden(self):
        self.assertEqual(self.res.overall_status, "ok")
        self.assertFalse(any("Decanter CF-101" in m
                             for m in self.res.energy_warnings))


class TestSalidasAlReves(unittest.TestCase):
    def test_sin_puertos_liviana_declarada_primero(self):
        # La salida acuosa se declara primero: con el criterio viejo se
        # llevaba el hexano.
        fs, o = _decanter([("S-agua", "", ""), ("S-hexano", "", "")])
        msgs = fsv.solve_mechanical_separators(fs)
        self.assertGreater(o["S-hexano"].composition["hexane"], 0.99)
        self.assertAlmostEqual(o["S-agua"].composition["water"], 1.0)
        self.assertTrue(any(m.startswith("✓") and "nombre" in m
                            for m in msgs), msgs)

    def test_sin_puertos_por_componente_principal_declarado(self):
        # Nombres sin pista: decide el componente principal declarado.
        fs, o = _decanter([("S-1", "", "water"), ("S-2", "", "hexane")])
        fsv.solve_mechanical_separators(fs)
        self.assertGreater(o["S-2"].composition["hexane"], 0.99)
        self.assertAlmostEqual(o["S-1"].composition["water"], 1.0)

    def test_una_salida_con_pista_la_otra_por_exclusion(self):
        fs, o = _decanter([("S-resto", "", ""), ("S-agua", "", "")])
        msgs = fsv.solve_mechanical_separators(fs)
        self.assertAlmostEqual(o["S-agua"].composition["water"], 1.0)
        self.assertGreater(o["S-resto"].composition["hexane"], 0.99)
        self.assertFalse(any(m.startswith("⚠") for m in msgs))

    def test_puerto_manda_sobre_el_nombre(self):
        # Puertos explícitos: se respetan aunque el nombre diga otra cosa.
        fs, o = _decanter([("S-hexano", "fase_pesada", ""),
                           ("S-agua", "fase_liviana", "")])
        fsv.solve_mechanical_separators(fs)
        self.assertAlmostEqual(o["S-hexano"].composition["water"], 1.0)

    def test_sin_pistas_avisa_y_no_es_silencioso(self):
        fs, o = _decanter([("S-1", "", ""), ("S-2", "", "")])
        msgs = fsv.solve_mechanical_separators(fs)
        avisos = [m for m in msgs if m.startswith("⚠")]
        self.assertEqual(len(avisos), 1, msgs)
        self.assertIn("orden de declaración", avisos[0])
        # la masa se conserva igual
        self.assertAlmostEqual(o["S-1"].mass_flow + o["S-2"].mass_flow,
                               60000.0, delta=1e-6)

    def test_pistas_contradictorias_avisan(self):
        # Nombre dice hexano, principal declarado dice agua → ambiguo.
        fs, o = _decanter([("S-hexano", "", "water"), ("S-2", "", "")])
        msgs = fsv.solve_mechanical_separators(fs)
        self.assertTrue(any(m.startswith("⚠") and "contradictorias" in m
                            for m in msgs), msgs)

    def test_ambiguo_degrada_el_estado_a_warning(self):
        fs, o = _decanter([("S-1", "", ""), ("S-2", "", "")])
        with contextlib.redirect_stdout(io.StringIO()):
            res = fsv.solve(fs)
        self.assertEqual(res.overall_status, "warning")
        self.assertTrue(any("Decanter D-1" in m
                            for m in res.energy_warnings))


class TestDensidadIntermedia(unittest.TestCase):
    def test_trioleina_sigue_al_fame(self):
        # Biodiésel crudo a 60 °C: la trioleína (900 kg/m³) está sobre la
        # media de la alimentación (881) pero es miscible con el FAME (848),
        # no con la glicerina (1 230).
        fs, res, s = _solve_example("biodiesel")
        gly = s["S-glycerin"]
        self.assertNotIn("triolein", gly.composition)
        self.assertGreater(gly.composition.get("glycerin", 0.0), 0.999)
        self.assertGreater(s["S-bio-wet"].composition.get("triolein", 0.0),
                           0.009)
        self.assertEqual(res.overall_status, "ok")

    def test_split_por_densidad_dos_componentes_sin_cambio(self):
        dens = {"water": 997.0, "benzene": 874.0}
        h, l, _ = fsv._split_by_density({"water": 600.0, "benzene": 400.0},
                                        dens)
        self.assertEqual((h, l), ({"water"}, {"benzene"}))


if __name__ == "__main__":
    unittest.main()

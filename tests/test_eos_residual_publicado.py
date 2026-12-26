"""H^R de Peng-Robinson frente a datos publicados del NIST WebBook (D1.3).

Clasificación: comparación con datos publicados. NIST usa una ecuación
multiparámetro de referencia por fluido, no Peng-Robinson, así que NO es una
reproducción de PR. Detalle, citas y URL en docs/D1_ENTALPIA_RESIDUAL.md §4.2.

El criterio se fijó antes de calcular (commit 0bb9bef):
C1 |PR − NIST| ≤ 10 % de |H^R NIST|;  C2 |PR − NIST| ≤ 0,10·R·T.
Los estados que no cumplen C1 están declarados en ``NO_CUMPLEN_C1``: la
tolerancia no se ensancha para taparlos.
"""

import unittest

import eos

# WebBook, SRD 69 (consulta 2026-12-25, Digits=8): especie del repo, T [K],
# p [bar], h(T, p→0) y h(T, p) [kJ/mol], fase vapor o supercrítica.
_NIST = [
    ("butane",   500.0,  50.0, 61.789474, 56.961803),
    ("propane",  400.0,  40.0, 36.423280, 32.891486),
    ("ethylene", 350.0,  50.0, 20.897482, 19.048695),
    ("ammonia",  500.0, 100.0, 36.728301, 34.127017),
    ("methanol", 550.0,  50.0, 48.216813, 44.988857),
    ("methane",  300.0,  80.0, 14.680180, 13.395928),
    ("co2",      400.0,  50.0, 26.307652, 25.146019),
    ("nitrogen", 300.0,  80.0, 8.7238826, 8.2736489),
    ("hydrogen", 500.0,  80.0, 13.807420, 13.926920),
]

C1_REL = 0.10
C2_RT = 0.10
NO_CUMPLEN_C1 = {"methanol", "methane", "co2", "nitrogen", "hydrogen"}


def _comparar():
    for name, T, p, h0, h in _NIST:
        ref = (h - h0) * 1e3
        pr = eos.residual_enthalpy_J_mol([name], [1.0], T - 273.15, p)
        yield name, T, ref, pr


class TestResidualContraNIST(unittest.TestCase):
    def test_signo(self):
        for name, _T, ref, pr in _comparar():
            self.assertGreater(ref * pr, 0.0, name)

    def test_c1_relativo(self):
        fallan = {name for name, _T, ref, pr in _comparar()
                  if abs(pr - ref) > C1_REL * abs(ref)}
        self.assertEqual(fallan, NO_CUMPLEN_C1)

    def test_c2_absoluto(self):
        for name, T, ref, pr in _comparar():
            self.assertLessEqual(abs(pr - ref), C2_RT * eos.R * T, name)


if __name__ == "__main__":
    unittest.main()

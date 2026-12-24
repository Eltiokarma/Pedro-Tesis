"""Entalpía y entropía residuales de Peng-Robinson en eos.py (tarea D1).

Clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md):
  · Identidades termodinámicas (caso límite analítico): H^R contra la
    derivada de ln φ en T y S^R contra (H^R − G^R)/T, con φ del código del
    flash, que es independiente de la fórmula de H^R.
  · Comparación entre simuladores (ejecutada): backend PR de CoolProp
    8.1.0 con sus mismas Tc, pc y ω (valores copiados abajo). La única
    diferencia de modelo es R: el repo usa 8,314 y CoolProp 8,314462618
    J/mol·K, lo que explica el 7e-5 relativo; la tolerancia es 2e-4.
"""
import math
import os
import sys
import unittest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import eos

# Constantes que usa CoolProp 8.1.0 (PropsSI 'Tcrit', 'pcrit', 'acentric').
_COOLPROP = {
    "methane": (190.564, 4599200.0, 0.01142),
    "nitrogen": (126.192, 3395800.0, 0.0372),
    "co2": (304.1282, 7377298.4, 0.22394),
    "hydrogen": (33.1443, 1296357.6, -0.219),
}

# H^R [J/mol] y S^R a (T, ρ) [J/mol·K] del backend PR de CoolProp 8.1.0
# (PropsSI 'Hmolar_residual' y 'Smolar_residual', k_ij = 0).
_COOLPROP_PR = [
    ("methane", 300.0, 80e5, -1427.8205, -2.14014),
    ("methane", 500.0, 80e5, -508.6087, -0.88527),
    ("nitrogen", 300.0, 80e5, -526.5780, -1.43935),
    ("co2", 400.0, 50e5, -1305.3123, -1.53166),
    ("hydrogen", 500.0, 80e5, 45.7596, -0.27143),
]


class TestIdentidades(unittest.TestCase):
    """H^R = −R·T²·Σ y_i ∂ln φ_i/∂T y S^R = (H^R − R·T·Σ y_i ln φ_i)/T."""

    CASOS = [
        ([_COOLPROP["methane"]], [1.0], 300.0, 80e5),
        ([eos._eos_consts(n) for n in ("co", "hydrogen", "methanol")],
         [0.226, 0.443, 0.332], 533.15, 80e5),            # S-3 de methanol
        ([eos._eos_consts(n) for n in ("ammonia", "hydrogen", "nitrogen")],
         [0.333, 0.497, 0.170], 313.15, 200e5),           # S-gases de haber_rec
    ]

    def _sum_ln_phi(self, props, y, T, P):
        phi = eos.fugacity_coeff_mix(props, y, T, P, "vapor")
        return sum(yi / sum(y) * math.log(f) for yi, f in zip(y, phi))

    def test_entalpia_contra_derivada_de_ln_phi(self):
        for props, y, T, P in self.CASOS:
            h = 1e-2                       # K; error de truncado ~1e-9
            d = (self._sum_ln_phi(props, y, T + h, P)
                 - self._sum_ln_phi(props, y, T - h, P)) / (2 * h)
            expected = -eos.R * T * T * d
            got = eos.residual_enthalpy_mix(props, y, T, P)
            self.assertAlmostEqual(got / expected, 1.0, delta=1e-6)

    def test_entropia_contra_energia_de_gibbs(self):
        for props, y, T, P in self.CASOS:
            st = eos.residual_state_mix(props, y, T, P)
            g_r = eos.R * T * self._sum_ln_phi(props, y, T, P)
            self.assertAlmostEqual(st["S_R"], (st["H_R"] - g_r) / T, delta=1e-9 * abs(st["H_R"]))

    def test_gas_ideal_en_el_limite_de_baja_presion(self):
        props = [_COOLPROP["methane"]]
        self.assertLess(abs(eos.residual_enthalpy_mix(props, [1.0], 300.0, 1.0)), 1e-3)


class TestCoolPropPR(unittest.TestCase):
    def test_puros(self):
        for name, T, P, h_ref, s_ref in _COOLPROP_PR:
            st = eos.residual_state_mix([_COOLPROP[name]], [1.0], T, P)
            self.assertAlmostEqual(st["H_R"] / h_ref, 1.0, delta=2e-4, msg=name)
            s_t_rho = st["S_R"] - eos.R * math.log(st["Z"])   # CoolProp: a (T, ρ)
            self.assertAlmostEqual(s_t_rho / s_ref, 1.0, delta=2e-4, msg=name)

    def test_mezclas(self):
        # Metano/hidrógeno 0,3/0,7 a 500 K y 80 bar: −56,1441 J/mol;
        # metano/CO2 0,6/0,4 a 350 K y 50 bar: −1030,1001 J/mol.
        m = eos.residual_enthalpy_mix(
            [_COOLPROP["methane"], _COOLPROP["hydrogen"]], [0.3, 0.7], 500.0, 80e5)
        self.assertAlmostEqual(m / -56.1441, 1.0, delta=3e-4)
        m = eos.residual_enthalpy_mix(
            [_COOLPROP["methane"], _COOLPROP["co2"]], [0.6, 0.4], 350.0, 50e5)
        self.assertAlmostEqual(m / -1030.1001, 1.0, delta=2e-4)

    def test_sin_constantes_devuelve_none(self):
        self.assertIsNone(eos.residual_enthalpy_J_mol(["glucose"], [1.0], 100.0, 20.0))


if __name__ == "__main__":
    unittest.main()

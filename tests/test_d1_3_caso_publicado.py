"""Casos publicados de entalpía residual con Peng-Robinson (tarea D1.3).

Clase de evidencia (docs/VERIFICACION_SOLVER_TRANSITORIO.md): reproducción
publicada de una propiedad calculada con PR. Verifica la implementación de
eos.py; no es validación experimental. La última clase es otra pregunta:
el error del modelo PR frente a ecuaciones de referencia.

Fuentes (abiertas el 2026-12-25):

  A. Sandler y Furst, *Chemical, Biochemical, and Engineering
     Thermodynamics*, 6.ª ed., Table 6.4-4 (oxígeno con PR, ec. 6.4-29 para
     H − H^gi y 6.4-30 para S − S^gi). Se leyó en el repositorio de material
     del libro que mantiene el autor, no en el impreso:
     https://github.com/emfurst/cbet6e, commit 6fcde0a, archivos
     code/ch6/PR_properties_table_O2_example.ipynb y
     code/ch6/output/Table_6.4-4.csv. Aquí van 3 de sus 11 temperaturas con
     los decimales de la tabla (Z 4; H y S 2).
  B. Smith, Van Ness y Abbott, *Introduction to Chemical Engineering
     Thermodynamics*, Example 13.5 y Table 13.7 (n-butano, 500 K, 50 bar).
     FUENTE SECUNDARIA: transcripción de las pruebas de
     https://github.com/RickyKimani/zfactor, commit 0d2360d, archivo
     cubic/residual_test.go; Tc, Pc y ω de substance/table.go. No se abrió
     el libro: no se da página ni edición.

Tolerancias, fijadas por el redondeo de cada fuente y no por el resultado:

  A. Medio dígito impreso; en las diferencias entre dos celdas, dos veces
     medio dígito. A y B de PR no dependen de R (solo de Tr, Pr y ω), así
     que Z debe coincidir y H^R y S^R difieren por el cociente exacto
     8,31446261815324/8,314, que se aplica de forma explícita.
  B. El libro redondea Tr = 1,176, Pr = 1,317 y Z a cuatro cifras (lo dice
     la transcripción). Propagar ±0,0005 en Tr y Pr y ±0,00005 en Z por la
     fórmula de PR da como cota 0,14 % en Z, 0,29 % en H^R y 0,31 % en S^R.
"""
import math
import os
import sys
import unittest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import eos

# --- A. Oxígeno, Sandler y Furst, Table 6.4-4 ------------------------------
O2 = (154.6, 5.046e6, 0.021)            # Table 6.6-1, según el cuaderno
R_LIBRO = 8.31446261815324              # J/(mol·K), según el cuaderno
RAZON_R = R_LIBRO / eos.R

# T [°C]: (p [bar], Z, H [J/mol], S [J/(mol·K)]); H = S = 0 en el gas ideal a
# 25 °C y 1 bar, de modo que H a 25 °C es directamente H^R.
TABLA_6_4_4 = {
    -100: [
        (1, 0.9945, -3668.51, -15.93),
        (2, 0.9889, -3690.94, -21.77),
        (5, 0.9722, -3759.17, -29.65),
        (10, 0.9439, -3876.15, -35.85),
        (20, 0.8856, -4124.05, -42.58),
        (30, 0.8245, -4394.59, -47.03),
        (40, 0.7602, -4694.47, -50.66),
        (50, 0.6921, -5033.31, -53.97),
        (60, 0.6202, -5424.07, -57.22),
        (70, 0.5470, -5876.53, -60.59),
        (80, 0.4832, -6362.26, -63.96),
        (90, 0.4443, -6785.05, -66.86),
        (100, 0.4296, -7091.91, -69.01),
    ],
    25: [
        (1, 0.9991, -9.45, -0.02),
        (2, 0.9982, -18.88, -5.81),
        (5, 0.9954, -47.12, -13.50),
        (10, 0.9910, -93.96, -19.38),
        (20, 0.9825, -186.70, -25.38),
        (30, 0.9745, -278.10, -28.99),
        (40, 0.9671, -368.02, -31.61),
        (50, 0.9603, -456.33, -33.70),
        (60, 0.9540, -542.90, -35.44),
        (70, 0.9484, -627.61, -36.94),
        (80, 0.9433, -710.34, -38.27),
        (90, 0.9387, -791.00, -39.46),
        (100, 0.9348, -869.48, -40.55),
    ],
    150: [
        (1, 0.9999, 3723.39, 10.42),
        (2, 0.9998, 3718.71, 4.65),
        (5, 0.9996, 3704.72, -3.00),
        (10, 0.9992, 3681.64, -8.81),
        (20, 0.9987, 3636.36, -14.68),
        (30, 0.9983, 3592.22, -18.15),
        (40, 0.9981, 3549.24, -20.64),
        (50, 0.9981, 3507.41, -22.59),
        (60, 0.9983, 3466.73, -24.20),
        (70, 0.9987, 3427.19, -25.57),
        (80, 0.9993, 3388.78, -26.77),
        (90, 1.0001, 3351.50, -27.84),
        (100, 1.0010, 3315.32, -28.80),
    ],
}

# --- B. n-Butano, Smith, Van Ness y Abbott, Table 13.7 (vía zfactor) --------
BUTANO = (425.1, 37.96e5, 0.200)
T_BUT, P_BUT = 500.0, 50e5
# Ecuación: (Z, H^R [J/mol], S^R [J/(mol·K)])
TABLA_13_7 = {
    "vdW": (0.6608, -3937.0, -5.424),
    "RK": (0.6850, -4505.0, -6.546),
    "SRK": (0.7222, -4824.0, -7.413),
    "PR": (0.6907, -4988.0, -7.426),
}
TOL_B = (1.4e-3, 2.9e-3, 3.1e-3)        # relativas, en Z, H^R y S^R


def _pr(consts, T_K, P_Pa):
    return eos.residual_state_mix([consts], [1.0], T_K, P_Pa, "vapor")


class TestOxigenoSandlerFurst(unittest.TestCase):
    """Reproducción publicada: 39 estados, 1–100 bar, de −100 a 150 °C."""

    def _filas(self):
        for t_c, filas in TABLA_6_4_4.items():
            for p, z, h, s in filas:
                yield t_c + 273.15, p * 1e5, z, h, s, filas[0]

    def test_z(self):
        for T, P, z, _h, _s, _ref in self._filas():
            with self.subTest(T=T, P=P):
                self.assertLessEqual(abs(_pr(O2, T, P)["Z"] - z), 0.5e-4 + 1e-9)

    def test_h_residual_directa_a_25_C(self):
        T = 298.15
        for p, _z, h, _s in TABLA_6_4_4[25]:
            with self.subTest(p=p):
                hr = _pr(O2, T, p * 1e5)["H_R"] * RAZON_R
                self.assertLessEqual(abs(hr - h), 0.005 + 1e-9)

    def test_h_y_s_entre_presiones_a_T_constante(self):
        # H(T,p) − H(T,1 bar) = H^R(p) − H^R(1 bar): el Cp de gas ideal del
        # libro se cancela. En S queda además −R·ln(p/1 bar).
        for T, P, _z, h, s, (_p0, _z0, h0, s0) in self._filas():
            with self.subTest(T=T, P=P):
                a, b = _pr(O2, T, P), _pr(O2, T, 1e5)
                self.assertLessEqual(
                    abs((a["H_R"] - b["H_R"]) * RAZON_R - (h - h0)), 0.01 + 1e-9)
                self.assertLessEqual(
                    abs((a["S_R"] - b["S_R"]) * RAZON_R
                        - (s - s0 + R_LIBRO * math.log(P / 1e5))), 0.01 + 1e-9)

    def test_constantes_del_repo(self):
        # Segundo renglón: con Tc, Pc y ω de thermo_db cambia el dato de
        # entrada, no la ecuación. Se acota el efecto, no se pide el redondeo.
        repo = eos._eos_consts("oxygen")
        self.assertNotEqual(repo, O2)
        for p, _z, h, _s in TABLA_6_4_4[25]:
            hr = _pr(repo, 298.15, p * 1e5)["H_R"]
            self.assertLess(abs(hr / h - 1.0), 2e-3)


class TestButanoSmithVanNess(unittest.TestCase):
    """Reproducción publicada, leída en una fuente secundaria."""

    def _compara(self, valores, publicados):
        for v, pub, tol in zip(valores, publicados, TOL_B):
            self.assertLess(abs(v / pub - 1.0), tol)

    def test_pr_del_repo(self):
        st = _pr(BUTANO, T_BUT, P_BUT)
        self._compara((st["Z"], st["H_R"], st["S_R"]), TABLA_13_7["PR"])

    def test_pr_con_tr_y_pr_redondeados(self):
        # Con Tr = 1,176 y Pr = 1,317 la diferencia baja a la quinta parte o
        # menos: el resto de la discrepancia era el redondeo del libro.
        st = _pr((T_BUT / 1.176, P_BUT / 1.317, 0.2), T_BUT, P_BUT)
        for v, pub in zip((st["Z"], st["H_R"], st["S_R"]), TABLA_13_7["PR"]):
            self.assertLess(abs(v / pub - 1.0), 2e-4)

    def test_la_transcripcion_es_coherente_en_las_cuatro_ecuaciones(self):
        # Las otras ecuaciones no se comparan con PR: cada una se resuelve
        # aparte, sin eos.py, con la cúbica genérica. Un dígito mal copiado
        # en el estado, en las constantes o en la tabla rompería alguna fila.
        r2 = math.sqrt(2.0)
        Tc, Pc, w = BUTANO
        Tr, Pr = T_BUT / Tc, P_BUT / Pc

        def soave(m):
            raiz = 1.0 + m * (1.0 - math.sqrt(Tr))
            return raiz * raiz, -m * math.sqrt(Tr) / raiz

        # σ, ε, Ω, Ψ, (α, d ln α/d ln Tr)
        ecuaciones = {
            "vdW": (0.0, 0.0, 1 / 8, 27 / 64, (1.0, 0.0)),
            "RK": (1.0, 0.0, 0.08664, 0.42748, (Tr ** -0.5, -0.5)),
            "SRK": (1.0, 0.0, 0.08664, 0.42748,
                    soave(0.480 + 1.574 * w - 0.176 * w * w)),
            "PR": (1 + r2, 1 - r2, 0.07780, 0.45724,
                   soave(0.37464 + 1.54226 * w - 0.26992 * w * w)),
        }
        for nombre, (sig, eps, om, psi, (alfa, dln)) in ecuaciones.items():
            with self.subTest(ecuacion=nombre):
                beta, q = om * Pr / Tr, psi * alfa / (om * Tr)

                def f(z):
                    return (1 + beta - q * beta * (z - beta)
                            / ((z + eps * beta) * (z + sig * beta)) - z)

                lo, hi = 0.5, 1.0            # raíz de vapor, por bisección
                self.assertGreater(f(lo) * -f(hi), 0.0)
                for _ in range(80):
                    mid = 0.5 * (lo + hi)
                    lo, hi = (mid, hi) if f(lo) * f(mid) > 0 else (lo, mid)
                z = 0.5 * (lo + hi)
                integ = (beta / z if sig == eps else
                         math.log((z + sig * beta) / (z + eps * beta)) / (sig - eps))
                hr = 8.314 * T_BUT * (z - 1 + (dln - 1) * q * integ)
                sr = 8.314 * (math.log(z - beta) + dln * q * integ)
                self._compara((z, hr, sr), TABLA_13_7[nombre])

    def test_constantes_del_repo(self):
        repo = eos._eos_consts("butane")
        st = _pr(repo, T_BUT, P_BUT)
        self._compara((st["Z"], st["H_R"], st["S_R"]), TABLA_13_7["PR"])


class TestErrorDelModelo(unittest.TestCase):
    """Cuánto se aparta PR de la ecuación de referencia. No es un fallo.

    H^R [J/mol] de CoolProp 8.1.0 (PropsSI 'Hmolar_residual'): n-butano con
    Bücker y Wagner (2006); oxígeno con Schmidt y Wagner (1985) y Stewart
    et al. (1991), según las claves que informa CoolProp. El error esperado
    es el medido el 2026-12-25; la prueba lo congela, no lo justifica.
    """

    CASOS = [
        (BUTANO, 500.0, 50e5, -4827.670, +3.25),
        (O2, 173.15, 50e5, -1322.918, +4.84),
        (O2, 173.15, 100e5, -3559.459, -3.20),
        (O2, 298.15, 50e5, -391.237, +16.63),
        (O2, 298.15, 100e5, -764.203, +13.77),
        (O2, 423.15, 100e5, -342.434, +20.53),
    ]

    def test_desviacion_documentada(self):
        for consts, T, P, ref, error in self.CASOS:
            with self.subTest(T=T, P=P):
                hr = _pr(consts, T, P)["H_R"]
                self.assertAlmostEqual(100.0 * (hr / ref - 1.0), error, delta=0.01)


if __name__ == "__main__":
    unittest.main()

"""D3.1 — Underwood: raíz θ entre los claves y base molar en FUG.

Qué se prueba:
  1. La raíz θ de `underwood()` cae siempre en (α_HK, α_LK), también con
     ligeros no clave muy volátiles (el CO₂ de `ethanol`, α ≈ 312) y con
     pesados no clave, para q entre 0 y 1.
  2. Límite analítico: binario con q = 1, Underwood da exactamente la
     fórmula cerrada R_min = [x_D/z − α(1−x_D)/(1−z)]/(α−1).
  3. Ejemplo publicado (datos citados de memoria, ver la nota del test):
     Wankat, *Separation Process Engineering*, ejemplos 7-1 y 7-2.
  4. Componente intermedio que distribuye: dos raíces entre los claves y
     el sistema lineal de Underwood clase 2.
  5. Fracciones másicas contra molares con M muy distintas: design_column
     convierte a moles antes de Underwood/Kirkbride.
  6. Ejemplos del catálogo: las columnas ya no recortan R_min a 0 y el
     destilado cumple la spec de los claves.
"""
import math
import os
import random
import sys

import pytest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

import distillation_fug as fug


def _F(alphas, z, q):
    return lambda th: sum(a * zi / (a - th) for a, zi in zip(alphas, z)) - (1 - q)


def _biseccion_propia(f, lo, hi):
    """Bisección del test (no la del módulo), con f(lo) < 0 < f(hi)."""
    for _ in range(300):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ──────────────────────────────────────────────────────────────────────
# 1. La raíz queda entre los claves
# ──────────────────────────────────────────────────────────────────────

def test_ethanol_co2_raiz_entre_claves():
    """Los α y z con que el solver llamaba a Underwood en `ethanol` antes
    de D3.1 (orden: agua = HK, etanol = LK, CO₂ ligero no clave).  La
    versión vieja devolvía θ = 199,8 y R_min recortado a 0."""
    alphas = [1.0, 1.6123293814109363, 311.63264632801975]
    z = [0.9047, 0.0627, 0.0326]
    x_D = [0.0011, 0.6442, 0.3547]
    theta, rmin = fug.underwood(alphas, z, 0.918, x_D, i_LK=1, i_HK=0)
    assert 1.0 < theta < 1.6123293814109363
    assert abs(_F(alphas, z, 0.918)(theta)) < 1e-9
    assert rmin > 0


@pytest.mark.parametrize("seed", range(40))
def test_raiz_siempre_dentro_de_los_claves(seed):
    rnd = random.Random(seed)
    a_LK = 1.0 + rnd.uniform(0.05, 4.0)
    alphas = [1.0, a_LK]
    # ligeros no clave (hasta 3, algunos muy volátiles) y pesados no clave
    for _ in range(rnd.randint(0, 3)):
        alphas.append(a_LK * rnd.uniform(1.2, 300.0))
    for _ in range(rnd.randint(0, 2)):
        alphas.append(rnd.uniform(0.01, 0.9))
    z = [rnd.uniform(0.01, 1.0) for _ in alphas]
    s = sum(z)
    z = [zi / s for zi in z]
    q = rnd.choice([0.0, 1.0, rnd.uniform(0.0, 1.0)])
    x_D = [zi for zi in z]   # la segunda ecuación no afecta a la raíz
    res = fug.underwood(alphas, z, q, x_D, i_LK=1, i_HK=0)
    assert res is not None
    theta, _ = res
    assert 1.0 < theta < a_LK, (alphas, z, q, theta)
    assert abs(_F(alphas, z, q)(theta)) < 1e-7


def test_claves_por_defecto_sin_indices():
    """Sin i_LK/i_HK: HK = α más cercano a 1 y LK = el menor α > α_HK."""
    alphas = [1.0, 2.0, 50.0, 0.3]
    z = [0.3, 0.3, 0.1, 0.3]
    theta, _ = fug.underwood(alphas, z, 1.0, [0.02, 0.6, 0.38, 0.0])
    assert 1.0 < theta < 2.0


# ──────────────────────────────────────────────────────────────────────
# 2. Límite analítico binario
# ──────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("alpha,z,xD", [
    (2.5, 0.5, 0.95), (1.3, 0.2, 0.8), (6.0, 0.05, 0.99), (1.61, 0.024, 0.61),
])
def test_binario_q1_igual_a_formula_cerrada(alpha, z, xD):
    """Con q = 1 y dos componentes, R_min de Underwood se reduce a la
    fórmula binaria cerrada (límite analítico; Seader, Henley y Roper,
    §9.3)."""
    theta, rmin = fug.underwood([alpha, 1.0], [z, 1 - z], 1.0, [xD, 1 - xD])
    cerrada = (xD / z - alpha * (1 - xD) / (1 - z)) / (alpha - 1)
    assert 1.0 < theta < alpha
    assert rmin == pytest.approx(max(cerrada, 0.0), rel=1e-9, abs=1e-9)


# ──────────────────────────────────────────────────────────────────────
# 3. Ejemplo publicado
# ──────────────────────────────────────────────────────────────────────

def test_wankat_ejemplo_7_2_benceno_tolueno_cumeno():
    """Wankat, *Separation Process Engineering*, 3.ª ed., cap. 7,
    ejemplos 7-1 (Fenske) y 7-2 (Underwood).  DATOS CITADOS DE MEMORIA:
    no se pudo abrir el libro en esta sesión (sin red a la editorial), así
    que la página no está verificada.  Datos: 100 kmol/h de líquido
    saturado (q = 1), benceno 0,40, tolueno 0,30, cumeno 0,30; α respecto
    al tolueno: 2,25 / 1,0 / 0,21; LK = tolueno (95 % al destilado),
    HK = cumeno (95 % al fondo); caso en que el benceno (ligero no clave)
    va todo al destilado.

    Control de que los datos recordados son los del libro: Fenske da
    N_min = 3,77, el valor del ejemplo 7-1.  El θ y el R_min se comparan
    con una bisección propia del test, no con el valor impreso (que no se
    pudo verificar).  Clasificación (VERIFICACION_SOLVER_TRANSITORIO.md):
    reproducción de un caso publicado con datos de memoria, pendiente de
    cotejar el resultado impreso.
    """
    alphas = [2.25, 1.0, 0.21]
    z = [0.40, 0.30, 0.30]
    d = [40.0, 0.95 * 30.0, 0.05 * 30.0]          # kmol/h al destilado
    D = sum(d)
    x_D = [di / D for di in d]

    # Ejemplo 7-1: Fenske con α_LK,HK = 1/0,21
    n_min = fug.fenske(1.0 / 0.21, 0.95 * 30 / D, 0.05 * 30 / 30.0,
                       0.05 * 30 / D, 0.95 * 30 / 30.0)
    assert n_min == pytest.approx(3.77, abs=0.005)

    theta, rmin = fug.underwood(alphas, z, 1.0, x_D, i_LK=1, i_HK=2)
    th_ref = _biseccion_propia(_F(alphas, z, 1.0), 0.21 + 1e-9, 1.0 - 1e-9)
    rmin_ref = sum(a * x / (a - th_ref) for a, x in zip(alphas, x_D)) - 1
    assert 0.21 < theta < 1.0
    assert theta == pytest.approx(th_ref, abs=1e-9)
    assert theta == pytest.approx(0.2820, abs=5e-4)
    assert rmin == pytest.approx(rmin_ref, abs=1e-9)
    assert rmin == pytest.approx(0.158, abs=1e-3)
    # La raíz que buscaba el código anterior (entre α_HK y α_max, cruzando
    # el polo del LK) es la de (1, 2,25): no sirve para R_min.
    th_mala = _biseccion_propia(_F(alphas, z, 1.0), 1.0 + 1e-9, 2.25 - 1e-9)
    assert th_mala > 1.0


# ──────────────────────────────────────────────────────────────────────
# 4. Intermedio que distribuye (Underwood clase 2)
# ──────────────────────────────────────────────────────────────────────

def test_intermedio_distribuido_dos_raices_y_sistema_lineal():
    alphas = [4.0, 2.0, 1.5, 1.0, 0.5]       # LNK, LK, intermedio, HK, HNK
    z = [0.1, 0.25, 0.2, 0.25, 0.2]
    q = 1.0
    roots = fug.underwood_roots(alphas, z, q, alpha_LK=2.0, alpha_HK=1.0)
    assert len(roots) == 2
    assert 1.0 < roots[0] < 1.5 < roots[1] < 2.0
    # x_D de los no intermedios (base D de referencia = 1); el del
    # intermedio es la incógnita.
    x_D = [0.1, 0.24, 0.0, 0.01, 0.0]
    theta, rmin = fug.underwood(alphas, z, q, x_D, i_LK=1, i_HK=3)
    assert theta == pytest.approx(roots[1])
    # Comprobación independiente: con las dos raíces, V es el mismo
    fixed = [0, 1, 3, 4]
    A = [[alphas[2] / (alphas[2] - th), -1.0] for th in roots]
    b = [-sum(alphas[i] * x_D[i] / (alphas[i] - th) for i in fixed) for th in roots]
    det = A[0][0] * A[1][1] - A[0][1] * A[1][0]
    d_int = (b[0] * A[1][1] - A[0][1] * b[1]) / det
    V = (A[0][0] * b[1] - b[0] * A[1][0]) / det
    assert 0.0 <= d_int <= z[2]
    D = sum(x_D[i] for i in fixed) + d_int
    assert rmin == pytest.approx(V / D - 1.0, rel=1e-9)


# ──────────────────────────────────────────────────────────────────────
# 5. Másicas contra molares
# ──────────────────────────────────────────────────────────────────────

def _w_to_x(w_LK, M_LK, M_HK):
    a, b = w_LK / M_LK, (1 - w_LK) / M_HK
    return a / (a + b)


def test_design_column_convierte_a_moles_antes_de_underwood():
    """Etanol (46,07) / agua (18,015): 50 % en masa = 28 % molar.  Con
    q = 0,5 design_column usa Underwood; su R_min tiene que ser el de
    Underwood con fracciones MOLARES, y distinto del que daría con las
    másicas."""
    pytest.importorskip("thermo_db")
    M_E, M_W = 46.07, 18.015
    w_F, w_D, w_B, q = 0.50, 0.80, 0.02, 0.5
    res = fug.design_column(
        feed_composition={"ethanol": w_F, "water": 1 - w_F},
        F=1000.0, T_K=360.0, P_bar=1.013,
        light_key="ethanol", heavy_key="water",
        x_D_LK=w_D, x_B_LK=w_B, R_factor=1.5, q=q,
        T_top_K=352.0, T_bot_K=372.0)
    assert res is not None and res.get("R_min") is not None
    a = res["alpha_avg"]
    zF, xD = _w_to_x(w_F, M_E, M_W), _w_to_x(w_D, M_E, M_W)
    assert res["z_mol"]["ethanol"] == pytest.approx(zF, rel=1e-9)
    assert res["x_D_LK_mol"] == pytest.approx(xD, rel=1e-9)
    _, rmin_mol = fug.underwood([a, 1.0], [zF, 1 - zF], q, [xD, 1 - xD])
    _, rmin_mas = fug.underwood([a, 1.0], [w_F, 1 - w_F], q, [w_D, 1 - w_D])
    assert res["R_min"] == pytest.approx(rmin_mol, rel=1e-9)
    assert abs(rmin_mol - rmin_mas) / rmin_mol > 0.2
    assert 1.0 < res["theta"] < a


def test_formula_binaria_q1_en_moles():
    """Binario con q = 1: R_min por la fórmula cerrada con x molares."""
    pytest.importorskip("thermo_db")
    M_B, M_T = 78.11, 92.14
    w_F, w_D = 0.50, 0.95
    res = fug.design_column(
        feed_composition={"benzene": w_F, "toluene": 1 - w_F},
        F=1000.0, T_K=370.0, P_bar=1.013,
        light_key="benzene", heavy_key="toluene",
        x_D_LK=w_D, x_B_LK=0.05, R_factor=1.5, q=1.0)
    a = res["alpha_avg"]
    z, x = _w_to_x(w_F, M_B, M_T), _w_to_x(w_D, M_B, M_T)
    esperado = (x / z - a * (1 - x) / (1 - z)) / (a - 1)
    assert res["R_min"] == pytest.approx(esperado, rel=1e-9)


def test_fenske_igual_en_masa_y_en_moles():
    """El cociente de Fenske no depende de la base: las M se cancelan."""
    M_LK, M_HK = 2.016, 30.07      # H2 / etano: M muy distintas
    wD, wB = 0.30, 0.001
    n_mas = fug.fenske(2.0, wD, wB, 1 - wD, 1 - wB)
    xD, xB = _w_to_x(wD, M_LK, M_HK), _w_to_x(wB, M_LK, M_HK)
    n_mol = fug.fenske(2.0, xD, xB, 1 - xD, 1 - xB)
    assert n_mas == pytest.approx(n_mol, rel=1e-12)


def test_latente_excluye_supercriticos():
    """El ΔH_vap del destilado no le da latente al CO₂ por encima de Tc."""
    pytest.importorskip("thermo_db")
    con = fug._latent_kJ_kg({"ethanol": 0.6, "co2": 0.4}, 351.0)
    sin = fug._latent_kJ_kg({"ethanol": 1.0}, 351.0)
    assert con == pytest.approx(0.6 * sin, rel=1e-9)


# ──────────────────────────────────────────────────────────────────────
# 6. Ejemplos del catálogo
# ──────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("clave,LK,HK,spec", [
    ("ethanol", "ethanol", "water", 0.80),
    ("rxn_flash_col", "ethanol", "water", 0.85),
    ("ethylene_crk", "ethylene", "ethane", 0.98),
])
def test_ejemplos_columna_con_ligero_no_clave(clave, LK, HK, spec):
    import examples_registry as reg
    import flowsheet_solver as fsv
    fs = reg.load_example(clave)
    res = fsv.solve(fs)
    col = next(b for b in fs.blocks.values() if getattr(b, "column_active", False))
    assert col._column_R is not None and col._column_R > 0
    assert not any("R_min" in w and "imposible" in w for w in res.energy_warnings)
    dist = next(s for s in fs.streams.values()
                if s.src == col.id and "vapor" in (s.src_port or "").lower())
    x = dist.composition
    assert x[LK] / (x[LK] + x[HK]) == pytest.approx(spec, abs=0.01)
    # Cierre de la columna por primera ley: Q_reb + Q_cond = ΔH corrientes
    from stream_enthalpy import stream_enthalpy_kW
    ins = [s for s in fs.streams.values() if s.dst == col.id]
    outs = [s for s in fs.streams.values() if s.src == col.id]
    dH = sum(stream_enthalpy_kW(s) for s in outs) - sum(stream_enthalpy_kW(s) for s in ins)
    assert col.duty + col._Q_cond_kW == pytest.approx(dH, abs=1e-6)

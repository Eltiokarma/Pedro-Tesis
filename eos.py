"""
EOS — Ecuación de estado cúbica Peng-Robinson (1976).

Fundación EOS del repo (PR-1).  Módulo ESTRICTAMENTE ADITIVO: no toca el VLE
por modelo de actividad (nrtl.py + Antoine).  La integración al flash (φ-φ) es
un PR aparte (PR-2); aquí solo se provee — y se valida — la maquinaria PR pura.

Trazabilidad
------------
- Peng, D.Y. & Robinson, D.B. "A New Two-Constant Equation of State".
  Ind. Eng. Chem. Fundam. 15(1):59-64 (1976).
- Expresión del coeficiente de fugacidad: Smith, Van Ness & Abbott,
  "Introduction to Chemical Engineering Thermodynamics", 7ª ed., Cap. 14.

- Entalpía y entropía residuales (tarea D1): Peng y Robinson (1976), ec. 13;
  verificadas contra la identidad H^R = −R·T²·Σ y_i·(∂ln φ_i/∂T)_P,y y contra
  el backend PR de CoolProp (docs/D1_ENTALPIA_RESIDUAL.md).

Unidades internas (SI): T [K], P [Pa], V [m³/mol], R = 8.314 J/mol·K.
Los wrappers que leen thermo_db convierten desde tc_c [°C] y pc_bar [bar].

Limitación documentada
----------------------
PR sin volume-translation subestima la densidad del líquido y es pobre para
compuestos polares/asociativos (agua, ácidos, alcoholes).  Para esos casos,
NRTL+Antoine sigue siendo el camino.  El EOS gana en gases / no-condensables
y a alta presión, donde Antoine no aplica (y donde el repo hoy devuelve
1e-10 "no-volátil", mandando gases supercríticos 100% al líquido).
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

R = 8.314  # J/mol·K  (== thermo_db.R_GAS)

_SQRT2 = math.sqrt(2.0)


# ============================================================
# Cúbica: raíces reales (Cardano / método trigonométrico)
# ============================================================

def _cbrt(v: float) -> float:
    """Raíz cúbica real con signo (math.cbrt es 3.11+, pero esto es portable)."""
    return math.copysign(abs(v) ** (1.0 / 3.0), v)


def _cubic_real_roots(b: float, c: float, d: float) -> List[float]:
    """Raíces reales del cúbico mónico  z³ + b·z² + c·z + d = 0.

    Sustitución deprimida z = t − b/3 → t³ + p·t + q = 0, y resolución
    analítica por el discriminante (Cardano para 1 raíz real; método
    trigonométrico para 3 raíces reales).
    """
    p = c - b * b / 3.0
    q = 2.0 * b ** 3 / 27.0 - b * c / 3.0 + d
    shift = -b / 3.0
    disc = (q * q) / 4.0 + (p ** 3) / 27.0

    if disc > 1e-14:
        # Una raíz real.
        sq = math.sqrt(disc)
        u = _cbrt(-q / 2.0 + sq)
        v = _cbrt(-q / 2.0 - sq)
        return [u + v + shift]

    if disc < -1e-14:
        # Tres raíces reales distintas (método trigonométrico).
        r3 = math.sqrt(-(p ** 3) / 27.0)
        cosarg = max(-1.0, min(1.0, (-q / 2.0) / r3))
        phi = math.acos(cosarg)
        m = 2.0 * math.sqrt(-p / 3.0)
        return [m * math.cos((phi + 2.0 * math.pi * k) / 3.0) + shift
                for k in range(3)]

    # disc ≈ 0: raíz múltiple.
    if abs(p) < 1e-14:
        return [shift]
    u = _cbrt(-q / 2.0)
    return [2.0 * u + shift, -u + shift]


def z_roots(A: float, B: float) -> List[float]:
    """Raíces reales físicas de la cúbica PR en Z (factor de compresibilidad):

        Z³ − (1−B)·Z² + (A − 3B² − 2B)·Z − (A·B − B² − B³) = 0

    Filtra reales con Z > B (requisito de ln(Z−B)) y ordena ascendente.
    Líquido = menor raíz física, vapor = mayor.  Si el sistema es monofásico
    (una sola raíz real) devuelve esa única raíz; no inventa una segunda.
    """
    b2 = -(1.0 - B)
    b1 = (A - 3.0 * B * B - 2.0 * B)
    b0 = -(A * B - B * B - B ** 3)
    raw = _cubic_real_roots(b2, b1, b0)
    # Físicas: Z real > B (volumen positivo, argumento de log válido).
    phys = sorted(z for z in raw if z > B + 1e-12)
    return phys


# ============================================================
# Parámetros PR puros
# ============================================================

def pr_a_b(Tc_K: float, Pc_Pa: float, omega: float,
           T_K: float) -> Tuple[float, float]:
    """Parámetros PR del componente puro a temperatura T.

    Devuelve (a(T) [Pa·m⁶/mol²], b [m³/mol]).
    """
    b = 0.07780 * R * Tc_K / Pc_Pa
    kappa = 0.37464 + 1.54226 * omega - 0.26992 * omega * omega
    alpha = (1.0 + kappa * (1.0 - math.sqrt(T_K / Tc_K))) ** 2
    a = 0.45724 * R * R * Tc_K * Tc_K / Pc_Pa * alpha
    return a, b


def _ln_phi_from_Z(Z: float, A: float, B: float) -> float:
    """ln φ puro a partir de una raíz Z y de (A, B)."""
    return (
        (Z - 1.0)
        - math.log(Z - B)
        - A / (2.0 * _SQRT2 * B)
        * math.log((Z + (1.0 + _SQRT2) * B) / (Z + (1.0 - _SQRT2) * B))
    )


def _AB(a: float, b: float, T_K: float, P_Pa: float) -> Tuple[float, float]:
    A = a * P_Pa / (R * T_K) ** 2
    B = b * P_Pa / (R * T_K)
    return A, B


def fugacity_coeff_pure(T_K: float, P_Pa: float, Tc_K: float, Pc_Pa: float,
                        omega: float, phase: str) -> Optional[float]:
    """Coeficiente de fugacidad φ del componente puro a (T, P).

    phase ∈ {'liquid', 'vapor'}.  Elige la raíz Z correspondiente (líquido =
    menor, vapor = mayor).  Si sólo hay una raíz, se devuelve su fugacidad
    para ambas fases de prueba: el valor Z por sí solo no prueba estabilidad.
    Devuelve None si no hay raíz física.
    """
    if (phase not in ("liquid", "vapor")
            or any(not math.isfinite(v) or v <= 0 for v in (T_K, P_Pa, Tc_K, Pc_Pa))
            or not math.isfinite(omega)):
        return None
    a, b = pr_a_b(Tc_K, Pc_Pa, omega, T_K)
    A, B = _AB(a, b, T_K, P_Pa)
    roots = z_roots(A, B)
    if not roots:
        return None

    if len(roots) == 1:
        z = roots[0]
        return math.exp(_ln_phi_from_Z(z, A, B))

    z = roots[0] if phase == "liquid" else roots[-1]
    return math.exp(_ln_phi_from_Z(z, A, B))


# ============================================================
# Presión de saturación pura (igualdad de fugacidad líq = vap)
# ============================================================

def psat_pr(Tc_K: float, Pc_Pa: float, omega: float, T_K: float,
            tol: float = 1e-8, max_iter: int = 100) -> Optional[float]:
    """Presión de saturación [Pa] del componente puro por igualdad de
    fugacidad líquido = vapor.

    Semilla de Wilson  P0 = Pc·exp(5.373·(1+ω)·(1 − Tc/T))  y punto fijo
    P ← P·(φ_liq/φ_vap), que converge dentro de la ventana bifásica (tres
    raíces Z).  Fallback de bisección sobre ln(φ_liq/φ_vap) si el punto fijo
    cae fuera de la ventana.

    Devuelve None si T ≥ Tc (supercrítico: NO existe Psat; correcto, no se
    fuerza), o si no converge a una raíz física.
    """
    if T_K >= Tc_K:
        return None

    a, b = pr_a_b(Tc_K, Pc_Pa, omega, T_K)
    Tr = T_K / Tc_K

    def g(P: float) -> Optional[float]:
        """ln(φ_liq/φ_vap) en P; None si no hay ventana bifásica (≥2 raíces)."""
        A, B = _AB(a, b, T_K, P)
        roots = z_roots(A, B)
        if len(roots) < 2:
            return None
        zL, zV = roots[0], roots[-1]
        return _ln_phi_from_Z(zL, A, B) - _ln_phi_from_Z(zV, A, B)

    # --- Punto fijo desde la semilla de Wilson ---
    P = Pc_Pa * math.exp(5.373 * (1.0 + omega) * (1.0 - 1.0 / Tr))
    P = min(max(P, 1.0), Pc_Pa)
    for _ in range(max_iter):
        A, B = _AB(a, b, T_K, P)
        roots = z_roots(A, B)
        if len(roots) >= 2:
            zL, zV = roots[0], roots[-1]
            lnphiL = _ln_phi_from_Z(zL, A, B)
            lnphiV = _ln_phi_from_Z(zV, A, B)
            ratio = math.exp(lnphiL - lnphiV)
            if abs(lnphiL - lnphiV) < tol:
                return P
            P_new = P * ratio
            if P_new <= 0 or not math.isfinite(P_new):
                break
            P = P_new
        else:
            break  # fuera de ventana bifásica → ir a bisección

    # --- Fallback: bisección sobre g(P) escaneando la ventana bifásica ---
    lo, hi = 1.0, Pc_Pa
    n_scan = 400
    prev_P = None
    prev_g = None
    for i in range(1, n_scan + 1):
        Pi = lo * (hi / lo) ** (i / n_scan)  # malla log
        gi = g(Pi)
        if gi is None:
            prev_P, prev_g = None, None
            continue
        if prev_g is not None and prev_g * gi <= 0:
            a_lo, a_hi = prev_P, Pi
            for _ in range(200):
                mid = math.sqrt(a_lo * a_hi)
                gm = g(mid)
                if gm is None:
                    break
                if abs(gm) < tol:
                    return mid
                g_lo = g(a_lo)
                if g_lo is None:
                    break
                if g_lo * gm <= 0:
                    a_hi = mid
                else:
                    a_lo = mid
            return math.sqrt(a_lo * a_hi)
        prev_P, prev_g = Pi, gi

    return None


# ============================================================
# Mezcla — reglas de van der Waals de un fluido (kij = 0 por defecto)
# ============================================================

def mix_a_b(a_list: Sequence[float], b_list: Sequence[float],
            x: Sequence[float],
            kij: Optional[Sequence[Sequence[float]]] = None
            ) -> Tuple[float, float]:
    """Reglas de mezcla vdW de un fluido:

        a_mix = Σ_i Σ_j  x_i·x_j·√(a_i·a_j)·(1 − k_ij)
        b_mix = Σ_i  x_i·b_i

    kij = None → todos 0 (no hay binarios EOS en el repo).
    """
    n = len(a_list)
    a_mix = 0.0
    for i in range(n):
        for j in range(n):
            k = 0.0 if kij is None else kij[i][j]
            a_mix += x[i] * x[j] * math.sqrt(a_list[i] * a_list[j]) * (1.0 - k)
    b_mix = sum(x[i] * b_list[i] for i in range(n))
    return a_mix, b_mix


def fugacity_coeff_mix(comps_props: Sequence[Tuple[float, float, float]],
                       x: Sequence[float], T_K: float, P_Pa: float,
                       phase: str,
                       kij: Optional[Sequence[Sequence[float]]] = None
                       ) -> Optional[List[float]]:
    """Coeficientes de fugacidad φ_i en mezcla (regla vdW de un fluido).

    comps_props = lista de (Tc_K, Pc_Pa, omega).  phase ∈ {'liquid','vapor'}.
    Fórmula PR multicomponente estándar:

        ln φ_i = (b_i/b_m)·(Z−1) − ln(Z−B)
                 − A/(2√2·B)·[ 2·Σ_j x_j·a_ij / a_m − b_i/b_m ]
                   · ln[ (Z+(1+√2)B) / (Z+(1−√2)B) ]

    con a_ij = √(a_i·a_j)·(1−k_ij).  Devuelve None si no hay raíz física
    para la fase pedida.
    """
    n = len(comps_props)
    if (n < 1 or n != len(x) or phase not in ("liquid", "vapor")
            or not math.isfinite(T_K) or T_K <= 0
            or not math.isfinite(P_Pa) or P_Pa <= 0
            or any(not math.isfinite(xi) or xi < 0 for xi in x)
            or sum(x) <= 0):
        return None
    total = sum(x)
    x = [xi / total for xi in x]
    a_list: List[float] = []
    b_list: List[float] = []
    for (Tc_K, Pc_Pa, omega) in comps_props:
        a_i, b_i = pr_a_b(Tc_K, Pc_Pa, omega, T_K)
        a_list.append(a_i)
        b_list.append(b_i)

    a_m, b_m = mix_a_b(a_list, b_list, x, kij)
    A = a_m * P_Pa / (R * T_K) ** 2
    B = b_m * P_Pa / (R * T_K)

    roots = z_roots(A, B)
    if not roots:
        return None
    if len(roots) == 1:
        Z = roots[0]
        # A single root is a valid trial phase.  Zc=0.307 is NOT a phase
        # stability criterion (a compressed gas can have Z<Zc).  During
        # flash iterations the incipient phase must be allowed to evolve.
    else:
        Z = roots[0] if phase == "liquid" else roots[-1]

    term_log = math.log((Z + (1.0 + _SQRT2) * B) / (Z + (1.0 - _SQRT2) * B))
    out: List[float] = []
    for i in range(n):
        sum_aij = 0.0
        for j in range(n):
            k = 0.0 if kij is None else kij[i][j]
            sum_aij += x[j] * math.sqrt(a_list[i] * a_list[j]) * (1.0 - k)
        bi_bm = b_list[i] / b_m
        ln_phi = (
            bi_bm * (Z - 1.0)
            - math.log(Z - B)
            - A / (2.0 * _SQRT2 * B)
            * (2.0 * sum_aij / a_m - bi_bm)
            * term_log
        )
        out.append(math.exp(ln_phi))
    return out


# ============================================================
# Entalpía residual (tarea D1 del roadmap)
# ============================================================

def _pr_a_dadT(Tc_K: float, Pc_Pa: float, omega: float,
               T_K: float) -> Tuple[float, float, float]:
    """(a(T), da/dT, b) del componente puro en PR.

    a = a_c·α, α = [1 + κ(1 − √Tr)]², dα/dT = −κ·√α / √(T·Tc).
    """
    a, b = pr_a_b(Tc_K, Pc_Pa, omega, T_K)
    kappa = 0.37464 + 1.54226 * omega - 0.26992 * omega * omega
    sqrt_alpha = 1.0 + kappa * (1.0 - math.sqrt(T_K / Tc_K))
    a_c = a / (sqrt_alpha * sqrt_alpha)
    dadT = -a_c * kappa * sqrt_alpha / math.sqrt(T_K * Tc_K)
    return a, dadT, b


def residual_state_mix(comps_props: Sequence[Tuple[float, float, float]],
                       y: Sequence[float], T_K: float, P_Pa: float,
                       phase: str = "vapor",
                       kij: Optional[Sequence[Sequence[float]]] = None
                       ) -> Optional[dict]:
    """Propiedades residuales de PR de una mezcla a (T, P).

    Reglas de van der Waals de un fluido (k_ij = 0 por defecto, como el
    flash) y la raíz de la fase pedida (vapor = mayor Z):

        H^R = R·T·(Z − 1) + (T·da_m/dT − a_m)/(2√2·b_m) · L
        S^R = R·ln(Z − B) + (da_m/dT)/(2√2·b_m) · L
        L   = ln[(Z + (1+√2)·B) / (Z + (1−√2)·B)]

    (Peng y Robinson 1976, ec. 13 para H^R; S^R por la misma integral
    de ∂P/∂T a V constante.) Devuelve {"H_R" [J/mol], "S_R" [J/mol·K],
    "Z", "n_roots", "V_over_b"} o None si las entradas no son válidas o
    no hay raíz física.
    """
    n = len(comps_props)
    if (n < 1 or n != len(y) or phase not in ("liquid", "vapor")
            or not math.isfinite(T_K) or T_K <= 0
            or not math.isfinite(P_Pa) or P_Pa <= 0
            or any(not math.isfinite(v) or v < 0 for v in y) or sum(y) <= 0
            or any(not all(math.isfinite(c) for c in props)
                   or props[0] <= 0 or props[1] <= 0 for props in comps_props)):
        return None
    total = sum(y)
    x = [v / total for v in y]
    terms = [_pr_a_dadT(Tc, Pc, w, T_K) for (Tc, Pc, w) in comps_props]
    a_m = dadT_m = 0.0
    for i in range(n):
        ai, dai, _ = terms[i]
        for j in range(n):
            aj, daj, _ = terms[j]
            k = 0.0 if kij is None else kij[i][j]
            root = math.sqrt(ai * aj)
            a_m += x[i] * x[j] * root * (1.0 - k)
            dadT_m += x[i] * x[j] * (1.0 - k) * 0.5 * (dai * aj + ai * daj) / root
    b_m = sum(x[i] * terms[i][2] for i in range(n))
    A = a_m * P_Pa / (R * T_K) ** 2
    B = b_m * P_Pa / (R * T_K)
    roots = z_roots(A, B)
    if not roots:
        return None
    Z = roots[0] if (phase == "liquid" and len(roots) > 1) else roots[-1]
    term_log = math.log((Z + (1.0 + _SQRT2) * B) / (Z + (1.0 - _SQRT2) * B))
    coef = 1.0 / (2.0 * _SQRT2 * b_m)
    return {
        "H_R": R * T_K * (Z - 1.0) + (T_K * dadT_m - a_m) * coef * term_log,
        "S_R": R * math.log(Z - B) + dadT_m * coef * term_log,
        "Z": Z, "n_roots": len(roots), "V_over_b": Z / B,
    }


def residual_enthalpy_mix(comps_props: Sequence[Tuple[float, float, float]],
                          y: Sequence[float], T_K: float, P_Pa: float,
                          phase: str = "vapor",
                          kij: Optional[Sequence[Sequence[float]]] = None
                          ) -> Optional[float]:
    """Entalpía residual H^R = H(T,P) − H^gi(T,P) de una mezcla [J/mol].

    Ver ``residual_state_mix``. None si no hay raíz física.
    """
    state = residual_state_mix(comps_props, y, T_K, P_Pa, phase, kij)
    return None if state is None else state["H_R"]


def residual_enthalpy_pure(T_K: float, P_Pa: float, Tc_K: float, Pc_Pa: float,
                           omega: float, phase: str = "vapor") -> Optional[float]:
    """H^R [J/mol] del componente puro (caso de un componente de la mezcla)."""
    return residual_enthalpy_mix([(Tc_K, Pc_Pa, omega)], [1.0], T_K, P_Pa, phase)


# ============================================================
# Wrappers de conveniencia que leen thermo_db
# ============================================================

def _eos_consts(name: str) -> Optional[Tuple[float, float, float]]:
    """(Tc_K, Pc_Pa, omega) desde thermo_db, o None si falta data EOS."""
    try:
        import thermo_db as _td
    except ImportError:
        return None
    c = _td.get(name)
    if c is None:
        return None
    if c.tc_c is None or c.pc_bar is None or c.omega is None:
        return None
    if (c.tc_c <= -273.15 or c.pc_bar <= 0
            or not all(math.isfinite(v) for v in (c.tc_c, c.pc_bar, c.omega))):
        return None
    return (c.tc_c + 273.15, c.pc_bar * 1e5, c.omega)


def psat_bar(name: str, T_C: float) -> Optional[float]:
    """Psat [bar] de un compuesto de thermo_db a T_C [°C], vía Peng-Robinson.

    None si falta data EOS (tc_c/pc_bar/omega) o si T_C ≥ Tc (supercrítico).
    """
    consts = _eos_consts(name)
    if consts is None:
        return None
    Tc_K, Pc_Pa, omega = consts
    P = psat_pr(Tc_K, Pc_Pa, omega, T_C + 273.15)
    if P is None:
        return None
    return P / 1e5  # Pa → bar


def residual_enthalpy_J_mol(names: Sequence[str], y_mol: Sequence[float],
                            T_C: float, P_bar: float,
                            phase: str = "vapor") -> Optional[float]:
    """H^R [J/mol] de una mezcla de thermo_db a (T_C [°C], P_bar [bar]).

    None si algún componente con fracción positiva carece de
    tc_c/pc_bar/omega: el que llama decide el aviso; aquí no se inventan
    constantes.
    """
    props, fractions = [], []
    for name, y in zip(names, y_mol):
        if y <= 0:
            continue
        consts = _eos_consts(name)
        if consts is None:
            return None
        props.append(consts)
        fractions.append(y)
    if not props:
        return None
    return residual_enthalpy_mix(props, fractions, T_C + 273.15, P_bar * 1e5, phase)


# ============================================================
# Flash isotérmico φ-φ (Peng-Robinson)
# ============================================================

def _rachford_rice(z: Sequence[float], K: Sequence[float],
                   tol: float = 1e-12, max_iter: int = 200) -> float:
    """Resuelve  Σ z_i·(K_i−1)/(1 + V·(K_i−1)) = 0  por bisección en V∈(0,1).

    g(V) es monótona decreciente.  Devuelve V=0 si g(0)<0 (todo líquido,
    bubble) ó V=1 si g(1)>0 (todo vapor, dew); de lo contrario la raíz en
    (0,1).  (Rachford & Rice, Trans. AIME 195 (1952).)
    """
    n = len(z)

    def g(V: float) -> float:
        return sum(z[i] * (K[i] - 1.0) / ((1.0 - V) + V * K[i])
                   for i in range(n))

    if g(0.0) < 0.0:
        return 0.0
    if g(1.0) > 0.0:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        gm = g(mid)
        if abs(gm) < tol:
            return mid
        if gm > 0.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def flash_TP_eos(names: Sequence[str], z_mol: Sequence[float],
                 T_K: float, P_bar: float,
                 max_iter: int = 60, tol: float = 1e-8) -> Optional[dict]:
    """Flash isotérmico φ-φ con Peng-Robinson.  MISMA firma/return que
    nrtl.flash_TP.  K_i = φ_i^L(x) / φ_i^V(y), iterado por sustitución
    sucesiva (guess inicial de Wilson 1969; PR 1976; Rachford-Rice 1952).

    Returns dict {'V_frac','x','y','K','iterations'} (x,y en orden de `names`,
    fracciones MOLARES) o None si:
      · algún componente carece de tc_c/pc_bar/omega, o
      · no converge / no hay solución bifásica física.
    """
    n = len(names)
    if (n < 1 or n != len(z_mol) or max_iter < 1
            or not math.isfinite(T_K) or T_K <= 0
            or not math.isfinite(P_bar) or P_bar <= 0
            or any(not math.isfinite(zi) or zi < 0 for zi in z_mol)
            or sum(z_mol) <= 0):
        return None
    consts = [_eos_consts(nm) for nm in names]
    if any(c is None for c in consts):
        return None
    comps_props = [(c[0], c[1], c[2]) for c in consts]  # (Tc_K, Pc_Pa, omega)
    P_Pa = P_bar * 1e5

    s = sum(z_mol) or 1.0
    z = [zi / s for zi in z_mol]

    # (1) Guess inicial de Wilson.
    K = [math.exp(max(-60.0, min(60.0, math.log(Pc / P_Pa)
                               + 5.373 * (1.0 + w) * (1.0 - Tc / T_K))))
         for (Tc, Pc, w) in comps_props]
    initial_V = _rachford_rice(z, K)

    def _edge(V: float, it: int) -> dict:
        """Devuelve el borde single-phase (V=0 ó 1) con x=z ó y=z."""
        if V <= 1e-6:
            x = list(z)
            yraw = [K[i] * x[i] for i in range(n)]
            sy = sum(yraw) or 1.0
            return dict(V_frac=0.0, x=x, y=[v / sy for v in yraw],
                        K=list(K), iterations=it)
        xraw = [z[i] / K[i] for i in range(n)]
        sx = sum(xraw) or 1.0
        return dict(V_frac=1.0, x=[v / sx for v in xraw], y=list(z),
                    K=list(K), iterations=it)

    it = 0
    for it in range(1, max_iter + 1):
        # (2) Rachford-Rice por V.
        V = _rachford_rice(z, K)
        # Wilson only initializes K; a single-phase Wilson guess is not
        # proof of a stable phase.  Refine its normalized incipient phase
        # with fugacities as well as interior two-phase guesses.
        # (3) Composiciones de fase.
        x = [z[i] / ((1.0 - V) + V * K[i]) for i in range(n)]
        y = [K[i] * x[i] for i in range(n)]
        sx, sy = sum(x), sum(y)
        if sx <= 0 or sy <= 0:
            return None
        x = [xi / sx for xi in x]
        y = [yi / sy for yi in y]
        # (4) K nuevos por igualdad de fugacidad (vdW, kij=0).
        phiL = fugacity_coeff_mix(comps_props, x, T_K, P_Pa, "liquid")
        phiV = fugacity_coeff_mix(comps_props, y, T_K, P_Pa, "vapor")
        if phiL is None or phiV is None:
            return None
        K_new = [phiL[i] / phiV[i] for i in range(n)]
        if any(not math.isfinite(k) or k <= 0 for k in K_new):
            return None
        max_dk = max(abs(K_new[i] - K[i]) / max(K[i], 1e-12)
                     for i in range(n))
        K = K_new
        # (5) Convergencia.
        if max_dk < tol:
            break
    else:
        return None

    # Identical phase compositions are the trivial single-phase fixed
    # point, not a 50/50 equilibrium split (RR is then identically zero).
    if max(abs(math.log(k)) for k in K) < tol:
        # For a pure subcritical fluid use PR saturation, not Wilson.
        if n == 1 and T_K < comps_props[0][0]:
            psat = psat_pr(*comps_props[0], T_K)
            if psat is not None:
                return _edge(0.0 if P_Pa > psat else 1.0, it)
        return _edge(0.0 if initial_V < 0.5 else 1.0, it)

    V = _rachford_rice(z, K)
    if V <= 1e-6 or V >= 1.0 - 1e-6:
        return _edge(V, it)
    x = [z[i] / ((1.0 - V) + V * K[i]) for i in range(n)]
    y = [K[i] * x[i] for i in range(n)]
    sx, sy = sum(x), sum(y)
    if sx <= 0 or sy <= 0:
        return None
    x = [xi / sx for xi in x]
    y = [yi / sy for yi in y]

    # Validación de conservación: z_i ≈ (1−V)·x_i + V·y_i.
    for i in range(n):
        if abs(z[i] - ((1.0 - V) * x[i] + V * y[i])) > 1e-6:
            return None

    return dict(V_frac=V, x=x, y=y, K=K, iterations=it)

"""
NRTL — Coeficientes de actividad para mezclas líquidas no ideales (Capa 6).

Carga lazy desde data/nrtl_db.md (10 pares binarios) y provee:

    gamma(names, x_vec, T_K)               → coef de actividad por componente
    activity_coeff_binary(names, x, T_K)   → atajo binario
    bubble_point(names, x_vec, P_bar)      → (T_bub_K, y_vec)
    dew_point(names, y_vec, P_bar)         → (T_dew_K, x_vec)
    flash_TP(names, z_vec, T_K, P_bar)     → {'V_frac', 'x', 'y'}
    find_azeotrope(names, P_bar)           → {'x_az', 'T_az_K', 'kind'} | None
    has_params(name1, name2)               → bool

NRTL binario:
    ln γ₁ = x₂² [ τ₂₁ (G₂₁/(x₁+x₂G₂₁))² + τ₁₂ G₁₂/(x₂+x₁G₁₂)² ]
    G_ij  = exp(-α_ij · τ_ij)
    τ_ij  = A_ij/T + B_ij

Pᵢ_sat(T) se obtiene del antoine de Capa 1 (compounds_db / thermo_db).
"""

import math
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_NRTL_PATH = Path(__file__).parent / "data" / "nrtl_db.md"


# ============================================================
# Parser de parámetros NRTL
# ============================================================

# Cache de parámetros: {(name1, name2): {A12, B12, A21, B21, alpha, T_min, T_max}}
_PARAMS: Optional[Dict[Tuple[str, str], dict]] = None


def _parse_nrtl_db() -> Dict[Tuple[str, str], dict]:
    """Lee data/nrtl_db.md y extrae los parámetros NRTL para cada par."""
    if not _NRTL_PATH.is_file():
        return {}
    text = _NRTL_PATH.read_text(encoding="utf-8")
    out: Dict[Tuple[str, str], dict] = {}
    # Cada sección de par empieza con '## name1-name2' (con opcional
    # nota inline después, e.g. '## water-benzene  *(LLE — ...)*').
    # El regex captura los 2 nombres y deja el resto del header como
    # parte del body (no se parsea).
    sections = re.split(r"^## ([a-z_]+)-([a-z_]+)\b", text, flags=re.MULTILINE)
    # sections[0] = preamble; después tuplas (name1, name2, body)
    for i in range(1, len(sections), 3):
        if i + 2 > len(sections):
            break
        name1 = sections[i].strip()
        name2 = sections[i+1].strip()
        body = sections[i+2]
        params = _parse_pair_body(body)
        if params is None:
            continue
        out[(name1, name2)] = params
    return out


def _parse_pair_body(body: str) -> Optional[dict]:
    """Extrae A_12, B_12, A_21, B_21, alpha del cuerpo de una sección."""
    p = {}
    for key, label in [('A_12', 'A_12'), ('B_12', 'B_12'),
                        ('A_21', 'A_21'), ('B_21', 'B_21')]:
        # Patron: '| A_12 (...) | -55.171 | ...'
        m = re.search(rf"\|\s*{re.escape(label)}\s*[^|]*\|\s*([+-]?[\d.eE+-]+)",
                       body)
        if m is None:
            return None
        try:
            p[key] = float(m.group(1))
        except ValueError:
            return None
    # alpha (puede aparecer como '| α_12 = α_21 | 0.3031 | — |')
    m = re.search(r"\|\s*α_12[^|]*\|\s*([+-]?[\d.eE+-]+)", body)
    if m is None:
        return None
    p['alpha'] = float(m.group(1))
    # Rango T válido (opcional)
    m = re.search(r"Rango T válido:\*\*\s*(\d+)-(\d+)\s*K", body)
    if m:
        p['T_min_K'] = float(m.group(1))
        p['T_max_K'] = float(m.group(2))
    else:
        p['T_min_K'] = 273.0
        p['T_max_K'] = 500.0
    return p


def _ensure_loaded() -> Dict[Tuple[str, str], dict]:
    global _PARAMS
    if _PARAMS is None:
        _PARAMS = _parse_nrtl_db()
    return _PARAMS


def has_params(name1: str, name2: str) -> bool:
    """True si hay parámetros NRTL para el par (en cualquier orden)."""
    p = _ensure_loaded()
    return (name1, name2) in p or (name2, name1) in p


def _get_pair(name_i: str, name_j: str) -> Optional[dict]:
    """Devuelve params para i,j respetando dirección.
    Si el .md tiene (1=i, 2=j), retorna {A12, B12, A21, B21, alpha} directo.
    Si tiene (1=j, 2=i), swap (A12↔A21, B12↔B21)."""
    p = _ensure_loaded()
    if (name_i, name_j) in p:
        return p[(name_i, name_j)]
    if (name_j, name_i) in p:
        # Swap: lo que era 1→2 ahora es 2→1
        d = p[(name_j, name_i)]
        return {'A_12': d['A_21'], 'B_12': d['B_21'],
                'A_21': d['A_12'], 'B_21': d['B_12'],
                'alpha': d['alpha'],
                'T_min_K': d['T_min_K'], 'T_max_K': d['T_max_K']}
    return None


# ============================================================
# NRTL multicomponente
# ============================================================

def gamma(names: List[str], x_vec: List[float], T_K: float) -> List[float]:
    """Coeficientes de actividad NRTL para mezcla multicomponente.

    Implementa la forma estándar NRTL multicomponente:
        ln γᵢ = [Σⱼ xⱼ τⱼᵢ Gⱼᵢ] / [Σₖ xₖ Gₖᵢ]
              + Σⱼ (xⱼ Gᵢⱼ / Σₖ xₖ Gₖⱼ) · (τᵢⱼ − Σₘ xₘ τₘⱼ Gₘⱼ / Σₖ xₖ Gₖⱼ)

    Args:
        names: lista de nombres canónicos thermo_db, e.g. ['ethanol','water']
        x_vec: fracciones molares (deben sumar ~1)
        T_K:   temperatura

    Returns:
        list de coef de actividad γᵢ, mismo orden que `names`.
        Si falta un par binario, devuelve None (caller debe decidir
        fallback a Raoult ideal γᵢ = 1).
    """
    n = len(names)
    if n != len(x_vec) or n < 1:
        return None
    # Exact ideal limit.  Reactor/recycle phase checks often contain only
    # gases with no binary NRTL parameters; allocating and summing dense
    # zero matrices thousands of times adds no thermodynamic information.
    params = _ensure_loaded()
    if not any((names[i], names[j]) in params or (names[j], names[i]) in params
               for i in range(n) for j in range(i + 1, n)):
        return [1.0] * n
    # Construir matrices τ y G (n×n).  Para pares sin NRTL, asumimos
    # γ ≈ 1 (Raoult ideal): τ=0, G=1.  Esto degrada graciosamente
    # cuando algún componente no tiene par binario en el catálogo
    # — en vez de retornar None, devuelve γ_NRTL para los pares
    # conocidos y γ=1 para los desconocidos.
    tau = [[0.0]*n for _ in range(n)]
    G   = [[1.0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                tau[i][j] = 0.0
                G[i][j]   = 1.0
                continue
            pair = _get_pair(names[i], names[j])
            if pair is None:
                # Sin par NRTL: τ=0, G=1 (asume Raoult para este par)
                continue
            # _get_pair retorna A_12, A_21 con convención 1=i, 2=j
            # τ_ij usa A_12 (dirección i→j)
            tau[i][j] = pair['A_12'] / T_K + pair['B_12']
            G[i][j]   = math.exp(-pair['alpha'] * tau[i][j])

    # Pre-cálculos comunes
    # S_k[j] = Σ_k x_k · G_kj
    S = [sum(x_vec[k] * G[k][j] for k in range(n)) for j in range(n)]
    # C_j = Σ_m x_m · τ_mj · G_mj
    C = [sum(x_vec[m] * tau[m][j] * G[m][j] for m in range(n)) for j in range(n)]

    ln_gamma = [0.0] * n
    for i in range(n):
        # Primer término: C_i / S_i
        if S[i] <= 0:
            return None
        t1 = C[i] / S[i]
        # Segundo término: Σ_j (x_j G_ij / S_j) · (τ_ij - C_j / S_j)
        t2 = 0.0
        for j in range(n):
            if S[j] <= 0:
                return None
            t2 += (x_vec[j] * G[i][j] / S[j]) * (tau[i][j] - C[j] / S[j])
        ln_gamma[i] = t1 + t2

    # Cap para no overflow
    return [math.exp(max(min(lg, 30.0), -30.0)) for lg in ln_gamma]


def activity_coeff_binary(names: List[str], x1: float, T_K: float) -> Optional[Tuple[float, float]]:
    """Coef de actividad binario para componente 1 (concentración x1) y 2.

    Atajo más simple que gamma() para uso interactivo y plots.
    """
    if len(names) != 2:
        return None
    res = gamma(names, [x1, 1.0 - x1], T_K)
    if res is None:
        return None
    return (res[0], res[1])


# ============================================================
# Presión de saturación (Antoine) — wrapper
# ============================================================

def _Psat_bar(comp_name: str, T_K: float) -> Optional[float]:
    """Presión de saturación en bar para componente a T_K, usando
    Antoine de thermo_db.

    Without Antoine, known EOS volatiles use Peng-Robinson below Tc.
    Above Tc, failed EOS roots and unknown identities return None: absent
    saturation data must not turn a volatile such as chlorine into a salt.
    Known nonvolatile/pseudo records without EOS retain the legacy 1e-10
    screening approximation for their negligible vapor contribution.
    """
    try:
        import thermo_db as _td
    except ImportError:
        return None
    if not math.isfinite(T_K) or T_K <= 0:
        return None
    c = _td.get(comp_name)
    if c is None:
        # Some explicitly nonvolatile process pseudocomponents live only in
        # the legacy registry (e.g. NaOH / milk solids). Unknown identities
        # still fail; do not silently manufacture a nonvolatile component.
        from components import get as legacy_get
        legacy = legacy_get(comp_name)
        if legacy is not None and legacy.dh_vap == 0 and legacy.tb_c > 1000:
            return 1e-10
        return None
    T_C = T_K - 273.15
    p_kpa = c.vapor_pressure_kPa(T_C)
    if p_kpa is None or p_kpa <= 0:
        eos_known = (c.tc_c is not None and c.pc_bar is not None and c.omega is not None
                     and math.isfinite(c.tc_c) and c.tc_c > -273.15
                     and math.isfinite(c.pc_bar) and c.pc_bar > 0
                     and math.isfinite(c.omega))
        if eos_known:
            if T_C >= c.tc_c:
                return None
            from eos import psat_bar
            value = psat_bar(comp_name, T_C)
            return value if value is not None and math.isfinite(value) and value > 0 else None
        # Explicit known pseudo/nonvolatile record without EOS parameters.
        return 1e-10
    return p_kpa / 100.0   # kPa → bar


# ============================================================
# Gases sobre su Tc: ley de Henry o no condensables
# ============================================================

# Presión de referencia (bar) que se asigna a un supercrítico sin constante
# de Henry, o a un gas con Henry en un líquido sin agua: K = P_NC/P ≫ 1, es
# decir, prácticamente nada queda en el líquido (no condensable).
_P_NONCONDENSABLE_BAR = 1e10


def _gas_kinds(names: List[str], x: List[float], T_K: float,
               noncond_without_henry: bool) -> List[str]:
    """Modelo de cada componente en la fase líquida.

    - 'henry': gas con constante de Henry en agua (henry.py) que está sobre
      su Tc, o bajo su Tc pero disuelto en un solvente acuoso (agua ≥ 50 %
      molar de los componentes que no son gases con Henry).  Bajo la Tc un
      gas diluido en agua también sigue Henry: los datos de Sander son a
      25 °C, bajo la Tc del CO₂ (31 °C).
    - 'noncond': sobre su Tc, sin constante de Henry y
      `noncond_without_henry` (flash): no condensable.
    - 'raoult': el resto (Psat de Antoine o PR), incluido un gas licuado o
      disuelto en un solvente no acuoso bajo su Tc (p. ej. N₂/O₂ en la
      separación de aire).
    """
    import henry as _henry
    n = len(names)
    has_h = [_henry.has_henry(nm) for nm in names]
    solv = sum(x[i] for i in range(n) if not has_h[i])
    xw = sum(x[i] for i in range(n)
             if not has_h[i] and _henry.is_water(names[i]))
    aqueous = solv > 0 and xw / solv >= 0.5
    kinds = ["raoult"] * n
    for i, nm in enumerate(names):
        supercrit = _henry.is_supercritical(nm, T_K)
        if has_h[i] and (supercrit or aqueous):
            kinds[i] = "henry"
        elif supercrit and noncond_without_henry:
            kinds[i] = "noncond"
    return kinds


def _reference_pressures(names: List[str], x: List[float], T_K: float,
                         noncond_without_henry: bool, use_henry: bool = True,
                         kinds: Optional[List[str]] = None):
    """Presión de referencia p_i de cada componente para K_i = γ_i p_i / P.

    - 'raoult': p_i = Psat_i (Antoine o PR).
    - 'henry': p_i = H_i,agua(T) / x'_agua, γ_i = 1 (convención asimétrica);
      x'_agua es la fracción molar de agua entre los componentes 'raoult'.
      Sin agua en el líquido, el gas queda como no condensable.
    - 'noncond': p_i = _P_NONCONDENSABLE_BAR.
    Los modelos salen de `_gas_kinds` salvo que se pasen en `kinds` (el
    flash los fija una vez con z para no cambiarlos entre iteraciones).

    `use_henry=False` (por omisión en bubble/dew): todo por Raoult, como
    antes.  En bubble/dew la T de cada iteración cruza la Tc de los gases y
    el salto Psat → H rompe el Newton (visto en `ethylene_crk`); se activa
    solo donde se probó (rocío del destilado vapor).  Ver docs/HENRY_GASES.md.

    Devuelve (p_ref, kinds, x_water) o None si falta una Psat.
    """
    import henry as _henry
    n = len(names)
    if kinds is None:
        kinds = (_gas_kinds(names, x, T_K, noncond_without_henry)
                 if use_henry else ["raoult"] * n)
    solv = sum(x[i] for i in range(n) if kinds[i] == "raoult")
    xw = sum(x[i] for i in range(n)
             if kinds[i] == "raoult" and _henry.is_water(names[i]))
    x_water = xw / solv if solv > 0 else 0.0
    p_ref: List[float] = []
    for i, nm in enumerate(names):
        if kinds[i] == "raoult":
            p = _Psat_bar(nm, T_K)
            if p is None:
                return None
        elif kinds[i] == "henry":
            H = _henry.henry_water_bar(nm, T_K)
            if H is None or x_water <= H / _P_NONCONDENSABLE_BAR:
                p = _P_NONCONDENSABLE_BAR
            else:
                p = H / x_water
        else:
            p = _P_NONCONDENSABLE_BAR
        p_ref.append(p)
    return p_ref, kinds, x_water


def _K_values(g: List[float], p_ref: List[float], kinds: List[str],
              P_bar: float) -> List[float]:
    """K_i = γ_i p_i / P para Raoult; p_i / P para Henry y no condensables."""
    return [(g[i] if kinds[i] == "raoult" else 1.0) * p_ref[i] / P_bar
            for i in range(len(p_ref))]


# ============================================================
# Punto de burbuja y rocío
# ============================================================

# Límites del barrido de temperatura en el Newton de bubble/dew point.
# El piso era 200 K, lo que excluía sistemas criogénicos (N₂/O₂ hierven
# a ~80–95 K).  Se baja a 40 K para admitir destilación criogénica
# (separación de aire) sin afectar el rango ambiental.
_T_FLOOR_K = 40.0
_T_CEIL_K  = 700.0


def _estimate_T_init(names: List[str], default: float = 350.0) -> float:
    """Semilla de temperatura para el Newton, promediando los puntos de
    ebullición (Tb) de los componentes.  Para mezclas ambientales da ~Tb
    normal (cerca del default); para criogénicas arranca cerca de ~85 K en
    vez de 350 K, evitando que el solver tenga que cruzar todo el rango
    (y choque contra el piso) antes de converger."""
    try:
        import thermo_db as _td
    except ImportError:
        return default
    tbs = []
    for nm in names:
        c = _td.get(nm)
        if c is not None and getattr(c, "tb_c", 0.0):
            tbs.append(c.tb_c + 273.15)
    if not tbs:
        return default
    T0 = sum(tbs) / len(tbs)
    # Acotar al rango válido del solver con un pequeño margen.
    return min(max(T0, _T_FLOOR_K + 10.0), _T_CEIL_K - 10.0)


def bubble_point(names: List[str], x_vec: List[float], P_bar: float,
                  T_init_K: Optional[float] = None, tol: float = 1e-4,
                  max_iter: int = 60, henry: bool = False
                  ) -> Optional[Tuple[float, List[float]]]:
    """Punto de burbuja: dada composición líquida x y P, encontrar T_bub
    tal que Σᵢ xᵢ·γᵢ(T,x)·Pᵢ_sat(T) = P, y luego yᵢ = xᵢ·γᵢ·Pᵢ_sat/P.

    Newton-Raphson sobre T.

    T_init_K None → se estima desde los Tb de los componentes (admite
    sistemas criogénicos sin tener que pasar una semilla explícita).

    henry=True: los gases sobre su Tc con constante de Henry usan
    p = H_agua/x'_agua en vez de Psat (ver `_reference_pressures`).

    Returns: (T_bub_K, y_vec) o None si no converge / falta data.
    """
    n = len(names)
    if n != len(x_vec):
        return None
    s = sum(x_vec)
    if s <= 0:
        return None
    x = [xi / s for xi in x_vec]   # renormalizar

    T = _estimate_T_init(names) if T_init_K is None else T_init_K
    for it in range(max_iter):
        g = gamma(names, x, T)
        if g is None:
            return None
        ref = _reference_pressures(names, x, T, noncond_without_henry=False,
                                   use_henry=henry)
        if ref is None:
            return None
        K = _K_values(g, ref[0], ref[1], 1.0)   # γᵢ·pᵢ (Henry: pᵢ)
        # Función residual: f(T) = Σ xᵢ γᵢ Pᵢ_sat - P
        psum = sum(x[i] * K[i] for i in range(n))
        f = psum - P_bar
        if abs(f) < tol * P_bar:
            y = [x[i] * K[i] / P_bar for i in range(n)]
            return (T, y)
        # Derivada numérica (Newton)
        dT = 0.05
        g2 = gamma(names, x, T + dT)
        ref2 = _reference_pressures(names, x, T + dT, noncond_without_henry=False,
                                    use_henry=henry)
        if g2 is None or ref2 is None:
            return None
        K2 = _K_values(g2, ref2[0], ref2[1], 1.0)
        f2 = sum(x[i] * K2[i] for i in range(n)) - P_bar
        df = (f2 - f) / dT
        if abs(df) < 1e-12:
            return None
        T_new = T - f / df
        # Damping para evitar T negativa o explosiva
        if T_new < _T_FLOOR_K:
            T_new = 0.5 * (T + _T_FLOOR_K)
        if T_new > _T_CEIL_K:
            T_new = 0.5 * (T + _T_CEIL_K)
        T = T_new
    return None


def dew_point(names: List[str], y_vec: List[float], P_bar: float,
              T_init_K: Optional[float] = None, tol: float = 1e-4,
              max_iter: int = 60, henry: bool = False
              ) -> Optional[Tuple[float, List[float]]]:
    """Punto de rocío: dada composición vapor y y P, encontrar T_dew
    tal que Σᵢ yᵢ·P / (γᵢ·Pᵢ_sat) = 1, con xᵢ correspondiente.

    Resuelto iterativamente: γᵢ depende de xᵢ que depende de γᵢ.
    Fixed-point con damping.

    T_init_K None → se estima desde los Tb de los componentes (admite
    sistemas criogénicos).

    henry=True: los gases sobre su Tc con constante de Henry usan
    p = H_agua/x'_agua en vez de Psat (ver `_reference_pressures`).
    """
    n = len(names)
    if n != len(y_vec):
        return None
    s = sum(y_vec)
    if s <= 0:
        return None
    y = [yi / s for yi in y_vec]
    # Estimación inicial: x = y (mezcla ideal)
    x = list(y)
    T = _estimate_T_init(names) if T_init_K is None else T_init_K

    for it in range(max_iter):
        g = gamma(names, x, T)
        if g is None:
            return None
        ref = _reference_pressures(names, x, T, noncond_without_henry=False,
                                   use_henry=henry)
        if ref is None:
            return None
        K = _K_values(g, ref[0], ref[1], 1.0)   # γᵢ·pᵢ (Henry: pᵢ)
        # Calcular xᵢ asumiendo γ y Psat actuales: xᵢ = yᵢ·P/(γᵢ·Pᵢ_sat)
        x_new = [y[i] * P_bar / K[i] for i in range(n)]
        s_x = sum(x_new)
        # Si suma ≈ 1, T es correcta; si > 1, T baja; si < 1, T sube.
        if abs(s_x - 1.0) < tol:
            # Re-normalizar x y devolver
            x_norm = [xi / s_x for xi in x_new]
            return (T, x_norm)
        # Adjust T: Newton-like sobre log(Σx-1)
        dT = 0.05
        g2 = gamma(names, x, T + dT)
        ref2 = _reference_pressures(names, x, T + dT, noncond_without_henry=False,
                                    use_henry=henry)
        if g2 is None or ref2 is None:
            return None
        K2 = _K_values(g2, ref2[0], ref2[1], 1.0)
        s_x2 = sum(y[i] * P_bar / K2[i] for i in range(n))
        df = (s_x2 - s_x) / dT
        if abs(df) < 1e-12:
            return None
        T_new = T - (s_x - 1.0) / df
        if T_new < _T_FLOOR_K: T_new = 0.5 * (T + _T_FLOOR_K)
        if T_new > _T_CEIL_K:  T_new = 0.5 * (T + _T_CEIL_K)
        T = T_new
        # Update x para próxima iteración (damped)
        x = [0.5 * (xi + xni / s_x) for xi, xni in zip(x, x_new)]
    return None


# ============================================================
# Flash isotérmico (TP)
# ============================================================

def flash_TP(names: List[str], z_vec: List[float], T_K: float, P_bar: float,
              max_iter: int = 80, tol: float = 1e-6) -> Optional[Dict]:
    """Flash isotérmico: dada composición global z, T y P, calcular
    fracción vapor V/F y composiciones x (líquido) y y (vapor).

    Resuelve Rachford-Rice:
        Σᵢ zᵢ·(Kᵢ−1) / (1 + V·(Kᵢ−1)) = 0

    donde Kᵢ = γᵢ(T,x)·Pᵢ_sat(T) / P.  Un gas con T ≥ Tc no tiene Psat:
    con constante de Henry en agua (henry.py, Sander 2015) Kᵢ = H/(x'_agua·P);
    sin ella queda como no condensable (Kᵢ = 1e10/P).  Nunca se extrapola
    Antoine sobre la Tc.  Bajo su Tc, un gas con constante de Henry disuelto
    en un solvente acuoso también sigue Henry (ver `_gas_kinds`).

    Iteramos: dados Kᵢ → resolver R-R por V → x,y → recalcular γ → nuevo K.

    Returns: dict {'V_frac', 'x', 'y', 'K', 'iterations', 'henry',
    'noncondensable', 'x_water_solvent'} o None.
    """
    n = len(names)
    if (n < 1 or n != len(z_vec) or not math.isfinite(T_K) or T_K <= 0
            or not math.isfinite(P_bar) or P_bar <= 0 or max_iter < 1
            or any(not math.isfinite(zi) or zi < 0 for zi in z_vec)
            or sum(z_vec) <= 0):
        return None
    z = [zi / sum(z_vec) for zi in z_vec]   # renormalizar

    # Estimación inicial: K_i ≈ Pᵢ_sat(T) / P  (Raoult ideal).  Los gases
    # sobre su Tc no tienen Psat: Henry en agua o no condensables.
    ref = _reference_pressures(names, z, T_K, noncond_without_henry=True)
    if ref is None:
        return None
    p_ref, kinds, _xw = ref
    K = _K_values([1.0] * n, p_ref, kinds, P_bar)

    V = 0.5
    for it in range(max_iter):
        # Resolver Rachford-Rice por V
        V_new = _solve_rr(z, K)
        if V_new is None:
            return None
        V = V_new
        # Calcular x e y
        x = [z[i] / ((1 - V) + V * K[i]) for i in range(n)]
        y = [K[i] * x[i] for i in range(n)]
        # Normalizar
        sx = sum(x); sy = sum(y)
        if sx <= 0 or sy <= 0:
            return None
        x = [xi / sx for xi in x]
        y = [yi / sy for yi in y]
        # Recalcular γ y K
        g = gamma(names, x, T_K)
        if g is None:
            return None
        if "henry" in kinds:   # H_mezcla depende de x'_agua del líquido
            ref = _reference_pressures(names, x, T_K, noncond_without_henry=True,
                                       kinds=kinds)
            if ref is None:
                return None
            p_ref = ref[0]
        K_new = _K_values(g, p_ref, kinds, P_bar)
        # Check convergencia
        max_dk = max(abs(K_new[i] - K[i]) / max(K[i], 1e-12)
                      for i in range(n))
        K = K_new
        if max_dk < tol:
            break
    else:
        # A material balance alone is not a flash solution: the phases
        # must also satisfy equality of fugacities (the K fixed point).
        return None
    # Use the CONVERGED K for all returned quantities, not the previous
    # iterate.  This also preserves z = (1-V)x + Vy at a phase boundary.
    V = _solve_rr(z, K)
    if V is None:
        return None
    x = [z[i] / ((1.0 - V) + V * K[i]) for i in range(n)]
    y = [K[i] * x[i] for i in range(n)]
    sx, sy = sum(x), sum(y)
    if sx <= 0 or sy <= 0:
        return None
    x = [xi / sx for xi in x]
    y = [yi / sy for yi in y]
    # Gases tratados por Henry o como no condensables (para avisos).
    extra = dict(
        henry=[names[i] for i in range(n) if kinds[i] == "henry"],
        noncondensable=[names[i] for i in range(n) if kinds[i] == "noncond"],
        x_water_solvent=_reference_pressures(
            names, x, T_K, noncond_without_henry=True,
            kinds=kinds)[2] if "henry" in kinds else None,
    )
    # Si V < 0: todo líquido; V > 1: todo vapor
    if V < 0:
        return dict(V_frac=0.0, x=z, y=[0.0]*n, K=K, iterations=it+1, **extra)
    if V > 1:
        return dict(V_frac=1.0, x=[0.0]*n, y=z, K=K, iterations=it+1, **extra)
    return dict(V_frac=V, x=x, y=y, K=K, iterations=it+1, **extra)


def _solve_rr(z: List[float], K: List[float]) -> Optional[float]:
    """Bisección sobre la ecuación Rachford-Rice
        F(V) = Σᵢ zᵢ(Kᵢ−1)/(1 + V(Kᵢ−1)) = 0
    en V ∈ [0, 1]."""
    n = len(z)
    def F(V):
        try:
            return sum(z[i] * (K[i] - 1) / ((1 - V) + V * K[i])
                       for i in range(n))
        except ZeroDivisionError:
            return float('nan')
    F0, F1 = F(0.0), F(1.0)
    if F0 <= 0:
        return 0.0
    if F1 >= 0:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        Fm = F(mid)
        if abs(Fm) < 1e-10:
            return mid
        if Fm > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ============================================================
# Flash heterogéneo LLE (líquido-líquido)
# ============================================================
#
# Para sistemas con inmiscibilidad parcial (water-benzene, water-CHX,
# water-toluene), una mezcla puede separar en dos fases líquidas α y β.
# Condiciones de equilibrio:
#   1) Iso-actividad por componente:  x_iα · γ_iα = x_iβ · γ_iβ ∀i
#   2) Balance global:  z = L_α·x_α + L_β·x_β,  L_α + L_β = 1
#   3) Σ x_iα = Σ x_iβ = 1
#
# Resuelto por iteración alternada (successive substitution con
# acceleration cuando converge lento):
#   a) dadas xα, xβ → calcular γα, γβ
#   b) actualizar K_LL_i = γ_iα / γ_iβ (split coefficient)
#   c) resolver Rachford-Rice-LLE para fracción de fase α: L_α
#   d) recalcular xα, xβ desde L_α y K_LL
#   e) repeat hasta convergencia
#
# Si converge a una sola fase (Lα ~ 0 ó 1), retornar single-phase.

def flash_LLE(names: List[str], z_vec: List[float], T_K: float,
               max_iter: int = 100, tol: float = 1e-6,
               x_alpha_init: Optional[List[float]] = None,
               x_beta_init:  Optional[List[float]] = None) -> Optional[Dict]:
    """Flash líquido-líquido isotérmico (binario sólido, multicomp
    experimental).  Detecta si una mezcla z se separa en 2 fases
    líquidas a T_K.

    Returns:
      dict {'two_phase', 'L_alpha', 'x_alpha', 'x_beta', 'iterations'}
        two_phase: bool
        L_alpha:   fracción molar de la fase α (0 < L < 1)
        x_alpha:   composición de la fase rica-1
        x_beta:    composición de la fase rica-2
      Si single-phase, two_phase=False y x_alpha = z.
      None si falta data o no converge.
    """
    n = len(names)
    if (n < 2 or n != len(z_vec) or max_iter < 1
            or not math.isfinite(T_K) or T_K <= 0
            or any(not math.isfinite(zi) or zi < 0 for zi in z_vec)):
        return None
    s = sum(z_vec)
    if s <= 0:
        return None
    z = [zi / s for zi in z_vec]
    # Verificar que los pares tengan parámetros
    for i in range(n):
        for j in range(i+1, n):
            if not has_params(names[i], names[j]):
                return None

    # Initial guess: separación máxima (composiciones casi puras).
    # Esto evita que el solver se quede atrapado en single-phase.
    if x_alpha_init is None:
        # Fase α: rica en componente 0
        x_alpha = [0.99 if i == 0 else 0.01/(n-1) for i in range(n)]
    else:
        x_alpha = list(x_alpha_init)
    if x_beta_init is None:
        # Fase β: rica en componente 1 (o el 2do dominante)
        major_other = max(range(n), key=lambda i: z[i] if i != 0 else -1)
        x_beta = [0.99 if i == major_other else 0.01/(n-1) for i in range(n)]
    else:
        x_beta = list(x_beta_init)

    L_alpha = 0.5    # fracción inicial de la fase α
    for it in range(max_iter):
        g_alpha = gamma(names, x_alpha, T_K)
        g_beta  = gamma(names, x_beta, T_K)
        if g_alpha is None or g_beta is None:
            return None
        # K_LL_i = γ_iα / γ_iβ  → ratio de fugacidades líquido en cada fase
        # En equilibrio: x_iα·γ_iα = x_iβ·γ_iβ → x_iβ = x_iα · K_LL_i
        K_LL = [g_alpha[i] / g_beta[i] for i in range(n)]
        # Rachford-Rice para LLE:
        #   z_i = L_α · x_iα + (1-L_α) · x_iβ
        #   x_iα = z_i / (L_α + (1-L_α) K_LL_i)
        #   x_iβ = K_LL_i x_iα
        # The ordinary RR variable is the fraction of the SECOND phase,
        # beta=1-L_alpha.  Inverting K here swapped the phases on every
        # iteration and returned an unconverged 100-iteration oscillation.
        beta_new = _solve_rr_LLE(z, K_LL)
        L_new = None if beta_new is None else 1.0 - beta_new
        if L_new is None:
            return None
        # Convergencia trivial: L→0 o L→1 indica single-phase
        if L_new < 1e-5:
            return dict(two_phase=False, L_alpha=0.0,
                         x_alpha=list(z), x_beta=list(z),
                         iterations=it+1)
        if L_new > 1 - 1e-5:
            return dict(two_phase=False, L_alpha=1.0,
                         x_alpha=list(z), x_beta=list(z),
                         iterations=it+1)
        # Calcular xα, xβ desde z y K_LL
        x_alpha_new = [z[i] / (L_new + (1 - L_new) * K_LL[i]) for i in range(n)]
        x_beta_new  = [K_LL[i] * x_alpha_new[i] for i in range(n)]
        # Renormalizar (Rachford-Rice no garantiza Σ=1 exacto)
        s_a = sum(x_alpha_new)
        s_b = sum(x_beta_new)
        if s_a <= 0 or s_b <= 0:
            return None
        x_alpha_new = [xi / s_a for xi in x_alpha_new]
        x_beta_new  = [xi / s_b for xi in x_beta_new]
        # Check convergencia
        max_dx = max(abs(x_alpha_new[i] - x_alpha[i])
                      for i in range(n))
        max_dx = max(max_dx, max(abs(x_beta_new[i] - x_beta[i])
                                   for i in range(n)))
        x_alpha = x_alpha_new
        x_beta  = x_beta_new
        L_alpha = L_new
        if max_dx < tol:
            ga = gamma(names, x_alpha, T_K)
            gb = gamma(names, x_beta, T_K)
            if ga is None or gb is None:
                return None
            residual = max((abs(math.log(x_alpha[i] * ga[i] /
                                         (x_beta[i] * gb[i])))
                            for i in range(n) if z[i] > 0), default=0.0)
            if residual < tol:
                break
    else:
        return None
    return dict(
        two_phase=True,
        L_alpha=L_alpha,
        x_alpha=x_alpha,
        x_beta=x_beta,
        iterations=it+1,
    )


def _solve_rr_LLE(z: List[float], K_LL: List[float]) -> Optional[float]:
    """Rachford-Rice for the SECOND liquid fraction (1-L_alpha).

    K_LL = x_beta/x_alpha, hence denominator = (1-beta)+beta*K_LL.
    """
    n = len(z)
    def F(L):
        try:
            return sum(z[i] * (K_LL[i] - 1) / ((1 - L) + L * K_LL[i])
                       for i in range(n))
        except ZeroDivisionError:
            return float('nan')
    F0, F1 = F(0.0), F(1.0)
    if F0 <= 0:
        return 0.0
    if F1 >= 0:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        Fm = F(mid)
        if abs(Fm) < 1e-12:
            return mid
        if Fm > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ============================================================
# Búsqueda de azeotropo
# ============================================================

def find_azeotrope(names: List[str], P_bar: float,
                    n_scan: int = 50) -> Optional[Dict]:
    """Para mezcla binaria, busca azeotropo escaneando T-x-y.

    Un azeotropo es un punto donde xᵢ = yᵢ ∀i.  Para binarias: x₁ = y₁.
    Equivalente: α (volatilidad relativa) = 1 en ese punto.

    Retorna {'x_az', 'T_az_K', 'kind': 'positive'|'negative'|None} o None
    si no hay azeotropo.

    Solo para n=2 (binario).
    """
    if len(names) != 2:
        return None
    xs = [i / n_scan for i in range(1, n_scan)]
    table = []
    for x in xs:
        res = bubble_point(names, [x, 1 - x], P_bar)
        if res is None:
            continue
        T, y = res
        # y[0] - x[0] cambia de signo en azeotropo
        table.append((x, T, y[0]))
    if not table:
        return None
    # Buscar cambio de signo en (y - x)
    for i in range(len(table) - 1):
        x1, T1, y1 = table[i]
        x2, T2, y2 = table[i+1]
        d1 = y1 - x1
        d2 = y2 - x2
        if d1 * d2 < 0:
            # Hay azeotropo entre x1 y x2 — interpolación lineal
            frac = abs(d1) / (abs(d1) + abs(d2))
            x_az = x1 + frac * (x2 - x1)
            T_az = T1 + frac * (T2 - T1)
            # Determinar tipo: positivo si T_az < T_pure de ambos
            T_pure_1 = bubble_point(names, [1.0, 0.0], P_bar)
            T_pure_2 = bubble_point(names, [0.0, 1.0], P_bar)
            kind = "unknown"
            if T_pure_1 and T_pure_2:
                T_min_pure = min(T_pure_1[0], T_pure_2[0])
                if T_az < T_min_pure:
                    kind = "positive"     # min-boiling
                else:
                    kind = "negative"     # max-boiling
            return {'x_az': x_az, 'T_az_K': T_az, 'kind': kind}
    return None

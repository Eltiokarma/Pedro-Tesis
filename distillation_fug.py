"""
DISTILLATION_FUG — Diseño shortcut de columnas de destilación.

Implementa el método clásico Fenske-Underwood-Gilliland-Kirkbride
para diseño preliminar de columnas binarias y multicomponente.

API:
    fenske(alpha_avg, x_D_LK, x_D_HK, x_B_LK, x_B_HK) → N_min
    underwood(alphas, z, q, x_D, i_LK, i_HK)           → (θ, R_min)
    gilliland(N_min, R, R_min)                         → N
    kirkbride(alphas, x_F, x_D, x_B, N)                → N_feed (rectif)

    design_column(feed_composition, F, T_K, P_bar,
                   light_key, heavy_key,
                   x_D_LK, x_B_LK,
                   R_factor=1.3, q=1.0)              → dict completo

Hipótesis FUG:
    · Solo binarios y multicomponentes con 2 key components
    · Volatilidad relativa α aproximadamente constante (promedio
      geométrico tope-fondo)
    · Para sistemas no-ideales (NRTL), α se calcula con γ·P_sat
    · No-adiabático (Q_reb y Q_cond se computan separados)
    · Reflujo total entre etapas

Validación: tests vs casos clásicos de Henley-Seader, Perry.
"""

import math
from typing import Dict, List, Optional, Tuple


# ============================================================
# Fenske — Número mínimo de etapas
# ============================================================

def fenske(alpha_avg: float,
           x_D_LK: float, x_B_LK: float,
           x_D_HK: float, x_B_HK: float) -> Optional[float]:
    """Número mínimo de etapas (incluyendo el reboiler como etapa).

    N_min = log[ (x_D_LK/x_D_HK) · (x_B_HK/x_B_LK) ] / log(α_avg)

    Args:
        alpha_avg: volatilidad relativa promedio LK/HK
        x_D_LK, x_B_LK: fracciones del componente LIGHT KEY en tope y fondo
        x_D_HK, x_B_HK: fracciones del componente HEAVY KEY en tope y fondo

    Returns:
        N_min (número mínimo de etapas, incl. reboiler).
        None si α ≤ 1 (no se puede separar) o specs inválidas.
    """
    if alpha_avg <= 1.0001:
        return None
    if min(x_D_LK, x_B_LK, x_D_HK, x_B_HK) <= 0:
        return None
    ratio = (x_D_LK / x_D_HK) * (x_B_HK / x_B_LK)
    if ratio <= 1.0:
        return None
    return math.log(ratio) / math.log(alpha_avg)


# ============================================================
# Underwood — Reflujo mínimo
# ============================================================

def _underwood_root(F, lo_pole: float, hi_pole: float) -> Optional[float]:
    """Raíz de F(θ) en el intervalo abierto (lo_pole, hi_pole).

    Entre dos polos consecutivos con zᵢ > 0, F va de −∞ (θ → lo_pole⁺) a
    +∞ (θ → hi_pole⁻) y es estrictamente creciente
    (dF/dθ = Σ αᵢzᵢ/(αᵢ−θ)² > 0): hay exactamente una raíz y la
    bisección la encuentra sin salir del intervalo.
    """
    width = hi_pole - lo_pole
    if width <= 0:
        return None
    # Margen relativo pequeño: suficiente para que el polo domine el signo.
    for frac in (1e-9, 1e-7, 1e-5, 1e-3):
        lo = lo_pole + frac * width
        hi = hi_pole - frac * width
        F_lo, F_hi = F(lo), F(hi)
        if F_lo < 0 < F_hi:
            break
    else:
        return None
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        Fm = F(mid)
        if Fm == 0.0 or (hi - lo) < 1e-14 * max(1.0, abs(mid)):
            return mid
        if Fm < 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def underwood_roots(alphas: List[float], z: List[float], q: float,
                    alpha_LK: float, alpha_HK: float) -> List[float]:
    """Todas las raíces θ de la primera ecuación de Underwood que caen
    entre α_HK y α_LK, una por cada intervalo entre volatilidades
    consecutivas (Underwood 1948; Seader, Henley y Roper, *Separation
    Process Principles*, §9.3, caso de componentes que distribuyen).

    Con claves adyacentes (ningún α entre α_HK y α_LK) devuelve una sola
    raíz, α_HK < θ < α_LK.  Con m componentes intermedios devuelve m+1.
    """
    if alpha_LK <= alpha_HK:
        return []
    n = len(alphas)

    def F(theta):
        s = 0.0
        for i in range(n):
            d = alphas[i] - theta
            if d == 0.0:
                return float("inf")
            s += alphas[i] * z[i] / d
        return s - (1.0 - q)

    poles = sorted({alphas[i] for i in range(n)
                    if z[i] > 0 and alpha_HK - 1e-12 <= alphas[i] <= alpha_LK + 1e-12})
    if len(poles) < 2:
        return []
    roots = []
    for a_lo, a_hi in zip(poles[:-1], poles[1:]):
        r = _underwood_root(F, a_lo, a_hi)
        if r is None:
            return []
        roots.append(r)
    return roots


def underwood(alphas: List[float], z: List[float], q: float,
              x_D: List[float],
              i_LK: Optional[int] = None,
              i_HK: Optional[int] = None) -> Optional[Tuple[float, float]]:
    """Reflujo mínimo por Underwood (multicomponente), en base MOLAR.

    Paso 1: encontrar θ con α_HK < θ < α_LK que satisface
        Σᵢ (αᵢ · zᵢ) / (αᵢ − θ) = 1 − q
    Paso 2: con θ, calcular R_min:
        R_min + 1 = Σᵢ (αᵢ · x_D,i) / (αᵢ − θ)

    La raíz se busca **solo** entre las volatilidades de los claves
    (Underwood 1948; Seader, Henley y Roper, *Separation Process
    Principles*, §9.3; Wankat, *Separation Process Engineering*, cap. 7).
    Un ligero no clave (α > α_LK) agrega otra raíz por encima de α_LK
    que no sirve: hasta D3.1 la bisección buscaba en (α_HK, α_max) y la
    devolvía (CO₂ en `ethanol`, H₂ en `ethylene_crk`).

    Si hay componentes intermedios (α_HK < αᵢ < α_LK, que distribuyen),
    hay una raíz en cada subintervalo y la segunda ecuación se escribe
    para todas: queda un sistema lineal en R_min + 1 y en los x_D de los
    intermedios (Seader, Henley y Roper, §9.3, «Class 2»).  Se resuelve
    ese sistema; los x_D de los intermedios que vienen en `x_D` se toman
    como estimación y se reemplazan.

    Args:
        alphas: volatilidades relativas (al HK) de todos los componentes
        z: fracciones MOLARES en el feed
        q: factor de feed (1.0 = sat líquido, 0.0 = sat vapor), molar
        x_D: fracciones MOLARES en el destilado
        i_LK, i_HK: índices de los claves.  Si faltan: HK = el α más
            cercano a 1 (convención α_HK = 1) y LK = el menor α > α_HK.

    Returns: (θ, R_min) o None si no converge.  Con intermedios, θ es la
        raíz más cercana a α_LK.
    """
    n = len(alphas)
    if n != len(z) or n != len(x_D) or n < 2:
        return None
    if i_HK is None:
        i_HK = min(range(n), key=lambda i: abs(alphas[i] - 1.0))
    a_HK = alphas[i_HK]
    if i_LK is None:
        above = [i for i in range(n) if alphas[i] > a_HK and z[i] > 0]
        if not above:
            return None
        i_LK = min(above, key=lambda i: alphas[i])
    a_LK = alphas[i_LK]
    if a_HK <= 0 or a_LK <= a_HK:
        return None
    if z[i_LK] <= 0 or z[i_HK] <= 0:
        return None

    roots = underwood_roots(alphas, z, q, a_LK, a_HK)
    if not roots:
        return None
    inter = [i for i in range(n)
             if i not in (i_LK, i_HK) and z[i] > 0 and a_HK < alphas[i] < a_LK]

    if not inter:
        theta = roots[0]
        try:
            R_min_plus_1 = sum(alphas[i] * x_D[i] / (alphas[i] - theta)
                               for i in range(n))
        except ZeroDivisionError:
            return None
    else:
        # Sistema lineal: para cada raíz θ_j
        #   Σ_{i fijo} αᵢ dᵢ/(αᵢ−θ_j) + Σ_k α_k d_k/(α_k−θ_j) − V = 0
        # incógnitas: V (= (R_min+1)·D) y d_k de los intermedios.  Base:
        # dᵢ = x_D,i para los no intermedios (D de referencia = 1).
        m = len(inter)
        if len(roots) != m + 1:
            return None
        A = []
        b = []
        fixed = [i for i in range(n) if i not in inter]
        for th in roots:
            row = [alphas[k] / (alphas[k] - th) for k in inter] + [-1.0]
            A.append(row)
            b.append(-sum(alphas[i] * x_D[i] / (alphas[i] - th) for i in fixed))
        sol = _solve_linear(A, b)
        if sol is None:
            return None
        d_k = sol[:m]
        V = sol[m]
        # Los intermedios no pueden ir al destilado más de lo que entra
        # ni en cantidad negativa: si la solución sale de [0, z·D/F] el
        # componente no distribuye y Underwood clase 2 no aplica tal cual.
        D_tot = sum(x_D[i] for i in fixed) + sum(d_k)
        if D_tot <= 0 or any(d < -1e-9 for d in d_k):
            return None
        R_min_plus_1 = V / D_tot
        theta = roots[-1]
    R_min = R_min_plus_1 - 1.0
    if R_min < 0:
        R_min = 0.0
    return (theta, R_min)


def _solve_linear(A: List[List[float]], b: List[float]) -> Optional[List[float]]:
    """Eliminación gaussiana con pivoteo parcial (sistemas chicos)."""
    n = len(A)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-300:
            return None
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            for k in range(c, n + 1):
                M[r][k] -= f * M[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (M[r][n] - sum(M[r][k] * x[k] for k in range(r + 1, n))) / M[r][r]
    return x


# ============================================================
# Gilliland — Número real de etapas dado R/R_min
# ============================================================

def gilliland(N_min: float, R: float, R_min: float) -> Optional[float]:
    """Correlación de Gilliland (Eduljee 1975 fit) para encontrar
    N real dado N_min, R y R_min.

        X = (R - R_min) / (R + 1)
        Y = 1 - exp[(1 + 54.4·X) / (11 + 117.2·X) · (X - 1) / sqrt(X)]
        Y = (N - N_min) / (N + 1)
        → N = (N_min + Y) / (1 - Y)

    Args:
        N_min: número mínimo de etapas (Fenske)
        R:     reflux ratio de diseño
        R_min: reflux mínimo (Underwood)

    Returns: N real, o None si R <= R_min (imposible).
    """
    if R <= R_min:
        return None
    if N_min <= 0:
        return None
    X = (R - R_min) / (R + 1.0)
    if X <= 0:
        return None
    # Eduljee 1975 simplificada
    Y = 0.75 * (1 - X ** 0.5668)
    # alternativa Gilliland clásica más precisa:
    # if X < 0.0001: Y = 0
    # else: Y = 1 - math.exp(((1 + 54.4*X)/(11 + 117.2*X)) * (X-1)/math.sqrt(X))
    if Y >= 1:
        return None
    N = (N_min + Y) / (1.0 - Y)
    return N


# ============================================================
# Kirkbride — Posición del feed (etapa óptima)
# ============================================================

def kirkbride(z_LK: float, z_HK: float,
              x_D_LK: float, x_B_HK: float,
              N: float, B_over_D: float) -> Optional[float]:
    """Correlación Kirkbride para posición óptima del feed.

        N_R / N_S = [ (z_HK / z_LK) · (x_B_HK / x_D_LK)² · (B/D) ]^0.206

    Returns: N_rectificación (etapas arriba del feed; el resto = N_stripping).
    """
    if N <= 0 or z_LK <= 0 or x_D_LK <= 0:
        return None
    try:
        ratio = (z_HK / z_LK) * ((x_B_HK / x_D_LK) ** 2) * B_over_D
    except ZeroDivisionError:
        return None
    NR_over_NS = ratio ** 0.206
    # N = N_R + N_S → N_R = N · ratio / (1 + ratio)
    N_R = N * NR_over_NS / (1.0 + NR_over_NS)
    return N_R


# ============================================================
# Helper: volatilidad relativa con NRTL
# ============================================================

def relative_volatility(LK: str, HK: str, x_vec: Dict[str, float],
                        T_K: float, P_bar: float) -> Optional[float]:
    """α_LK_HK = (γ_LK · P_LK_sat) / (γ_HK · P_HK_sat) usando NRTL.

    Si NRTL no tiene parámetros, fallback a Raoult (γ=1).
    """
    try:
        import nrtl
        import thermo_db as _td
    except ImportError:
        return None
    comp_LK = _td.get(LK)
    comp_HK = _td.get(HK)
    # Si falta thermo_db para el LK: asumir no-volátil (P_LK = 0).
    # Si falta para el HK: no podemos calcular α (división por 0).
    if comp_HK is None:
        return None
    T_C = T_K - 273.15
    P_HK = comp_HK.vapor_pressure_kPa(T_C)
    if P_HK is None or P_HK <= 0:
        return None
    if comp_LK is None:
        # LK no en thermo_db: tratar como no-volátil
        P_LK = 1e-10
    else:
        P_LK = comp_LK.vapor_pressure_kPa(T_C)
        if P_LK is None or P_LK <= 0:
            P_LK = 1e-10
    P_LK /= 100.0   # kPa → bar
    P_HK /= 100.0
    # γ via NRTL si hay parámetros, sino Raoult ideal (γ=1).
    # x_vec debe venir en fracciones MOLARES (D3.1).  Los dos claves
    # entran siempre aunque estén diluidos: hasta D3.1 un clave con
    # x ≤ 0,001 (el LK en el fondo) quedaba fuera y α caía a Raoult
    # (etanol en agua: α = 2,2 en vez de ≈ 11 a dilución infinita).
    names_present = [n for n in x_vec.keys()
                     if x_vec[n] > 0.001 or (n in (LK, HK) and x_vec[n] > 0)]
    x_list = [x_vec[n] for n in names_present]
    s = sum(x_list)
    if s > 0:
        x_list = [x / s for x in x_list]
    g = None
    if all(nrtl.has_params(LK, n) or n == LK for n in names_present) and \
       all(nrtl.has_params(HK, n) or n == HK for n in names_present):
        g_full = nrtl.gamma(names_present, x_list, T_K)
        if g_full is not None:
            try:
                idx_LK = names_present.index(LK)
                idx_HK = names_present.index(HK)
                gamma_LK = g_full[idx_LK]
                gamma_HK = g_full[idx_HK]
                g = (gamma_LK, gamma_HK)
            except ValueError:
                pass
    if g is None:
        # Raoult ideal
        gamma_LK = gamma_HK = 1.0
    else:
        gamma_LK, gamma_HK = g
    return (gamma_LK * P_LK) / (gamma_HK * P_HK)


# ============================================================
# Base molar (D3.1)
# ============================================================

def _molar_mass(comp: str) -> Optional[float]:
    """Masa molar (g/mol) de `thermo_db`, la misma fuente que usa el
    solver para pasar de masa a moles (`flowsheet_solver._mass_to_mol`).
    None si el componente no está o no tiene M."""
    try:
        import thermo_db as _td
    except ImportError:
        return None
    co = _td.get(comp)
    if co is None or not co.mw or co.mw <= 0:
        return None
    return float(co.mw)


def _mass_to_mol_fracs(w: Dict[str, float],
                       mw: Dict[str, float]) -> Dict[str, float]:
    """Fracciones másicas → molares con las M de `mw`. Normaliza."""
    n = {c: wi / mw[c] for c, wi in w.items() if wi > 0}
    tot = sum(n.values())
    return {c: v / tot for c, v in n.items()} if tot > 0 else {}


def _binary_mass_to_mol(x_LK_mass: float, M_LK: float, M_HK: float) -> float:
    """Fracción másica del LK en una mezcla LK/HK → fracción molar."""
    a = x_LK_mass / M_LK
    b = (1.0 - x_LK_mass) / M_HK
    return a / (a + b) if (a + b) > 0 else 0.0


def _latent_kJ_kg(w: Dict[str, float], T_K: float) -> Optional[float]:
    """ΔH_vap de una mezcla (kJ/kg), ponderado por fracción másica.

    Los componentes por encima de su Tc (CO₂ a 78 °C, H₂…) no condensan:
    aportan latente 0 pero su masa cuenta en el denominador (sí viajan en
    el vapor).  Los que no tienen ΔH_vap en `thermo_db` (sólidos
    disueltos, glucosa) quedan fuera del promedio.  None si no hay ningún
    dato."""
    try:
        import thermo_db as _td
    except ImportError:
        return None
    T_C = T_K - 273.15
    num = 0.0
    den = 0.0
    any_data = False
    for c, wi in w.items():
        if wi <= 0:
            continue
        co = _td.get(c)
        if co is None or not co.mw or co.mw <= 0:
            continue
        if co.tc_c is not None and T_C >= co.tc_c:
            den += wi          # supercrítico: viaja en el vapor, no condensa
            continue
        dh = co.delta_h_vap_kJ_mol(T_C)
        if dh is None:
            continue
        num += wi * dh / co.mw * 1000.0
        den += wi
        any_data = True
    if not any_data or den <= 0:
        return None
    return num / den


# ============================================================
# Diseño completo de columna shortcut
# ============================================================

def design_column(feed_composition: Dict[str, float],
                   F: float,
                   T_K: float, P_bar: float,
                   light_key: str, heavy_key: str,
                   x_D_LK: float, x_B_LK: float,
                   R_factor: float = 1.3,
                   q: float = 1.0,
                   T_top_K: Optional[float] = None,
                   T_bot_K: Optional[float] = None) -> Optional[Dict]:
    """Diseño shortcut completo de una columna binaria/multicomponente.

    Args:
        feed_composition: {comp_name: mass_fraction} del feed
        F:                caudal del feed (mass o molar, mismo basis salida)
        T_K, P_bar:       T y P de operación (T se usa para α si T_top/T_bot
                          no se dan)
        light_key:        nombre del LK (más volátil de los keys)
        heavy_key:        nombre del HK
        x_D_LK:           pureza objetivo de LK en destilado (mass frac)
        x_B_LK:           fracción objetivo de LK en fondo (recovery=1-x_B)
        R_factor:         ratio R/R_min (default 1.3, típico industrial)
        q:                factor de feed (1=líquido sat, 0=vapor sat)
        T_top_K, T_bot_K: opcional, T en tope y fondo para mejor α_avg
                          (si None, usa T_K para ambos)

    Returns dict con:
        N_min, N, N_feed
        R_min, R
        alpha_avg, alpha_top, alpha_bot
        D, B  (caudales destilado y fondo, mismo basis que F)
        x_D, x_B  (composiciones, mass fractions multi-componente)
        Q_cond, Q_reb  (kW si F en kg/s, sino caudal·ΔH_vap)
        warnings (lista de strings)
        theta (raíz de Underwood si se usó), z_mol, x_D_LK_mol, x_B_LK_mol

    Base (D3.1): las entradas y las salidas de caudal y composición son
    MÁSICAS, como en el resto del solver.  Fenske, Underwood y Kirkbride
    trabajan en base MOLAR: la composición del feed y las specs se
    convierten con la M de `thermo_db` antes de usarlas.  Fenske no
    cambia (su cociente es el mismo en masa y en moles); Underwood, la
    fórmula binaria y Kirkbride sí.  R es L/D en el tope, igual en masa
    y en moles con condensador total (L y D tienen la misma composición),
    así que Gilliland y los duties no necesitan conversión.

    None si specs imposibles (α≤1, etc).
    """
    warnings_list = []
    # Verificar keys en el feed
    if light_key not in feed_composition or heavy_key not in feed_composition:
        return None
    z_LK = feed_composition[light_key]
    z_HK = feed_composition[heavy_key]
    if z_LK <= 0 or z_HK <= 0:
        return None

    # Balance global por LK:
    #   F · z_LK = D · x_D_LK + B · x_B_LK
    #   F = D + B
    # 2 eqs, 2 unknowns
    #   D = F · (z_LK - x_B_LK) / (x_D_LK - x_B_LK)
    #   B = F - D
    if abs(x_D_LK - x_B_LK) < 1e-6:
        return None
    D = F * (z_LK - x_B_LK) / (x_D_LK - x_B_LK)
    B = F - D
    if D <= 0 or B <= 0:
        return None

    # Balance por HK (con el assumption de separación perfecta entre keys):
    #   F · z_HK = D · x_D_HK + B · x_B_HK
    # Como x_D_HK = 1 - x_D_LK - x_(otros_D) y idem para B:
    # Para FUG binario simplificado: x_D_HK = 1 - x_D_LK, x_B_HK = 1 - x_B_LK
    x_D_HK = 1.0 - x_D_LK
    x_B_HK = 1.0 - x_B_LK

    # ---- Base molar (D3.1) ----
    # Hasta D3.1 Underwood, la fórmula binaria y Kirkbride recibían las
    # fracciones másicas como si fueran molares.
    mw = {}
    mw_missing = []
    for c in feed_composition:
        m = _molar_mass(c)
        if m is None:
            mw_missing.append(c)
            m = 1.0     # mismo fallback que flowsheet_solver._mass_to_mol
        mw[c] = m
    if mw_missing:
        warnings_list.append(
            "⚠ M no disponible en thermo_db para "
            + ", ".join(sorted(mw_missing))
            + ": se usa M = 1 g/mol en la conversión a moles (FUG).")
    z_mol = _mass_to_mol_fracs(feed_composition, mw)
    M_LK, M_HK = mw[light_key], mw[heavy_key]
    z_LK_mol = z_mol.get(light_key, 0.0)
    z_HK_mol = z_mol.get(heavy_key, 0.0)
    x_D_LK_mol = _binary_mass_to_mol(x_D_LK, M_LK, M_HK)
    x_B_LK_mol = _binary_mass_to_mol(x_B_LK, M_LK, M_HK)
    x_D_HK_mol = 1.0 - x_D_LK_mol
    x_B_HK_mol = 1.0 - x_B_LK_mol

    # ---- Volatilidad relativa α_LK/HK ----
    T_t = T_top_K if T_top_K is not None else T_K
    T_b = T_bot_K if T_bot_K is not None else T_K
    # Volatilidad a las composiciones de tope/fondo
    # γ de NRTL con fracciones MOLARES (D3.1; antes recibía las másicas).
    x_top = {light_key: x_D_LK_mol, heavy_key: x_D_HK_mol}
    x_bot = {light_key: x_B_LK_mol, heavy_key: x_B_HK_mol}
    alpha_top = relative_volatility(light_key, heavy_key, x_top, T_t, P_bar)
    alpha_bot = relative_volatility(light_key, heavy_key, x_bot, T_b, P_bar)
    if alpha_top is None or alpha_bot is None:
        return None
    # Promedio geométrico
    alpha_avg = math.sqrt(alpha_top * alpha_bot)
    if alpha_avg <= 1.0001:
        warnings_list.append(
            f"⚠ α_LK/HK ≈ {alpha_avg:.3f} ≤ 1 — la separación NO es factible "
            f"con destilación simple (puede haber azeotropo o componentes "
            f"con volatilidades casi iguales).")
        return dict(alpha_avg=alpha_avg, alpha_top=alpha_top,
                     alpha_bot=alpha_bot, warnings=warnings_list)

    # CRITICAL: detectar AZEOTROPO pasado.  Si α_top < 1, significa
    # que la composición pedida en el destilado está MÁS ALLÁ del
    # azeotropo (volatilidad invertida cerca del tope).  El método
    # FUG da un N "razonable" pero la columna físicamente NO puede
    # operar — destilación simple no pasa el azeo.
    if alpha_top < 1.0:
        warnings_list.append(
            f"⚠ AZEOTROPO PASADO: α en tope = {alpha_top:.3f} < 1. "
            f"La composición pedida (x_D_LK={x_D_LK} en masa) está más allá del "
            f"azeotropo eth-water (~0.89 molar, 95.6 % en masa) o similar. Destilación simple NO "
            f"puede alcanzar esta pureza. Usar destilación azeotrópica/"
            f"extractiva con un tercer componente."
        )
    if alpha_bot < 1.0:
        warnings_list.append(
            f"⚠ AZEOTROPO en FONDO: α en fondo = {alpha_bot:.3f} < 1. "
            f"La composición pedida en fondo es no-alcanzable.")

    # ---- Fenske: N_min ----
    # En moles (D3.1).  El cociente de Fenske es el mismo en masa: las M
    # de LK y HK se cancelan entre tope y fondo.
    N_min = fenske(alpha_avg, x_D_LK_mol, x_B_LK_mol, x_D_HK_mol, x_B_HK_mol)
    if N_min is None:
        return dict(warnings=warnings_list + ["Fenske falló"])

    # ---- Underwood: R_min ----
    # Fórmula binaria correcta (Henley-Seader / Turton 5ª §11.4)
    # para feed saturated liquid q=1:
    #
    #   R_min = (1/(α-1)) · [ x_D / z_F − α·(1-x_D) / (1-z_F) ]
    #
    # expresada en términos del componente ligero (LK), donde x_D y
    # z_F son fracciones del LK en distillate y feed respectivamente.
    # (Instrucciones §5.1: la versión "simplificada" anterior mezclaba
    # x_D_LK, x_D_HK, z_LK, z_HK incorrectamente.)
    #
    # Para feed no saturado (q≠1) y para multicomp usar underwood(...)
    # multicomponente — siempre correcto para 2+ componentes.
    R_min_bin = (1.0 / (alpha_avg - 1.0)) * (
        x_D_LK_mol / z_LK_mol
        - alpha_avg * (1.0 - x_D_LK_mol) / (1.0 - z_LK_mol)
    )
    if R_min_bin < 0:
        R_min_bin = 0.05    # caso límite: separación trivial

    # ---- Underwood multicomp real + q dinámico ----
    # design_column hardcodeaba R_min binario; para feeds con 3+ componentes
    # (z≥0.001) eso subestima R_min, y la fórmula binaria asume q=1 (sat liq).
    # Acá usamos underwood() real (bisección sobre θ) cuando:
    #   · hay 3+ componentes significativos (multicomp real), o
    #   · el feed NO es líquido saturado (q ≠ 1) — la fórmula binaria no
    #     captura la dependencia con q.
    # NOTE (dilema P1.1 vs Test D): "mantener binario actual" se respeta para
    # el caso estándar q≈1 binario (R_min_bin exacto); para q≠1 binario el
    # binario es inválido (asume q=1) → Underwood real (Henley-Seader §9.3).
    R_min_used = R_min_bin
    n_signif = sum(1 for c, zc in feed_composition.items() if zc >= 0.001)
    underwood_multicomp = False
    underwood_fallback = False
    theta_uw = None
    fh_est = None
    alphas_dict = None
    is_multicomp = n_signif >= 3
    use_underwood = is_multicomp or (abs(q - 1.0) > 1e-3)
    if use_underwood:
        # α_c/HK por componente (promedio geom tope-fondo, igual que LK/HK).
        # Para no-keys usamos la composición del feed como x_vec representativa
        # (no conocemos x por etapa); el promedio tope-fondo captura el efecto
        # de T sobre P_sat. NOTE: aproximación estándar de shortcut multicomp.
        z_dict = {c: zc for c, zc in feed_composition.items() if zc >= 0.001}
        alphas_dict = {light_key: alpha_avg, heavy_key: 1.0}
        for c in z_dict:
            if c in (light_key, heavy_key):
                continue
            a_t = relative_volatility(c, heavy_key, z_mol, T_t, P_bar)
            a_b = relative_volatility(c, heavy_key, z_mol, T_b, P_bar)
            if a_t is None or a_b is None or a_t <= 1e-9 or a_b <= 1e-9:
                alphas_dict[c] = 0.0   # P_sat≈0 → no-volátil, 100% al fondo
            else:
                alphas_dict[c] = math.sqrt(a_t * a_b)
        # x_D estimado: Fenske-Hengstebeck para multicomp; directo si binario.
        # FH reparte cada componente con dᵢ/bᵢ, que es el mismo en masa y
        # en moles: se corre en masa (las specs son másicas) y el
        # resultado se pasa a moles para Underwood.
        if is_multicomp:
            fh_est = fenske_hengstebeck(alphas_dict, z_dict, N_min,
                                        light_key, heavy_key, x_D_LK, x_B_LK)
            x_D_est = (_mass_to_mol_fracs(fh_est["x_D"], mw)
                       if fh_est else None)
        else:
            x_D_est = {light_key: x_D_LK_mol, heavy_key: x_D_HK_mol}
        # Listas para underwood: solo componentes volátiles (α>0).  Los
        # no-volátiles (α=0) aportan término 0 y se excluyen (van al fondo).
        comps_uw = [c for c in z_dict if alphas_dict.get(c, 0.0) > 1e-9]
        if x_D_est is not None and len(comps_uw) >= 2:
            alphas_list = [alphas_dict[c] for c in comps_uw]
            z_list = [z_mol.get(c, 0.0) for c in comps_uw]
            xD_list = [x_D_est.get(c, 0.0) for c in comps_uw]
            uw = underwood(alphas_list, z_list, q, xD_list,
                           i_LK=comps_uw.index(light_key),
                           i_HK=comps_uw.index(heavy_key))
            if uw is not None and uw[1] is not None and uw[1] >= 0:
                theta_uw = uw[0]
                R_min_used = uw[1]
                underwood_multicomp = is_multicomp
            elif is_multicomp:
                underwood_fallback = True
                warnings_list.append(
                    "Underwood multicomp no convergió, usando aprox binaria")
        elif is_multicomp:
            underwood_fallback = True
            warnings_list.append(
                "Underwood multicomp no convergió, usando aprox binaria")

    # ---- R real = R_factor × R_min ----
    R = R_factor * R_min_used

    # ---- Gilliland: N real ----
    N = gilliland(N_min, R, R_min_used)
    if N is None:
        warnings_list.append(
            f"⚠ R={R:.3f} ≤ R_min={R_min_used:.3f}: imposible.  "
            f"Aumentar R_factor (>{R_min_used/R_factor:.2f} requerido).")
        N = N_min * 2    # fallback heurístico

    # ---- Kirkbride: posición del feed ----
    # Kirkbride en moles: B/D molar con la composición binaria de claves
    # de cada producto (la misma aproximación que x_D_HK = 1 − x_D_LK).
    M_D = 1.0 / (x_D_LK / M_LK + x_D_HK / M_HK)
    M_B = 1.0 / (x_B_LK / M_LK + x_B_HK / M_HK)
    B_over_D_mol = (B / M_B) / (D / M_D)
    N_feed = kirkbride(z_LK_mol, z_HK_mol, x_D_LK_mol, x_B_HK_mol, N,
                       B_over_D_mol)
    if N_feed is None:
        N_feed = N / 2    # fallback medio

    # ---- Estimación duties Q_cond, Q_reb ----
    # Q_cond = −(R + 1) · D · ΔH_vap(destilado, T_tope)
    # Q_reb  = −Q_cond − F·(1−q)·ΔH_vap(feed, T_feed)
    #   (balance global con productos saturados: el vapor que trae el
    #   feed ya no lo tiene que generar el rehervidor).
    # Revisado en D3.1: antes ΔH_vap se promediaba con la composición del
    # FEED a T_feed (no la del destilado, como decía el comentario), se
    # le daba un ΔH_vap extrapolado a gases por encima de su Tc (CO₂, H₂)
    # y el término del feed vapor se SUMABA al rehervidor.  Con el R_min
    # corregido esos errores pasaban a dominar el duty.
    x_D_mass_est = {light_key: x_D_LK, heavy_key: x_D_HK}
    x_B_mass_est = {light_key: x_B_LK, heavy_key: x_B_HK}
    if fh_est:
        x_D_mass_est = fh_est["x_D"]
        x_B_mass_est = fh_est["x_B"]
    dh_D = _latent_kJ_kg(x_D_mass_est, T_t)
    dh_F = _latent_kJ_kg(feed_composition, T_K)
    dh_avg_kJ_kg = dh_D if dh_D is not None else 800.0  # default histórico

    # Q en kW si F en kg/s (mass basis)
    # Si F está en tm/año, convertir
    # F [tm/año] · 1000 / (8760·3600) = kg/s
    F_kg_s = F * 1000.0 / (8760 * 3600)
    D_kg_s = D * 1000.0 / (8760 * 3600)
    # V vapor en tope = D·(R+1)  (R = L/D es el mismo en masa y en moles)
    V_kg_s = D_kg_s * (R + 1.0)
    Q_cond_kW = -V_kg_s * dh_avg_kJ_kg     # negativo: extrae calor
    Q_reb_kW = -Q_cond_kW - F_kg_s * (1.0 - q) * (
        dh_F if dh_F is not None else dh_avg_kJ_kg)

    return dict(
        # Etapas
        N_min=N_min,
        N=N,
        N_feed=N_feed,    # contando desde tope; rectificación = N_feed
        # Reflujos
        R_min=R_min_used,
        R_min_bin=R_min_bin,
        R=R,
        R_factor=R_factor,
        # Feed / método
        q=q,
        n_signif_comps=n_signif,
        underwood_multicomp=underwood_multicomp,
        underwood_fallback=underwood_fallback,
        theta=theta_uw,
        alphas=dict(alphas_dict) if alphas_dict else None,
        # Base molar usada por Underwood/Kirkbride (D3.1)
        z_mol=z_mol,
        x_D_LK_mol=x_D_LK_mol,
        x_B_LK_mol=x_B_LK_mol,
        # Volatilidad
        alpha_avg=alpha_avg,
        alpha_top=alpha_top,
        alpha_bot=alpha_bot,
        # Caudales
        F=F, D=D, B=B,
        # Composiciones
        x_D={light_key: x_D_LK, heavy_key: x_D_HK},
        x_B={light_key: x_B_LK, heavy_key: x_B_HK},
        # Duties
        Q_cond_kW=Q_cond_kW,
        Q_reb_kW=Q_reb_kW,
        dh_vap_avg_kJ_kg=dh_avg_kJ_kg,
        # Warnings
        warnings=warnings_list,
    )


# ============================================================
# Fenske-Hengstebeck — Distribución multicomponente
# ============================================================

def fenske_hengstebeck(alphas_to_HK: Dict[str, float],
                       z: Dict[str, float],
                       N_min: float,
                       LK: str, HK: str,
                       x_D_LK: float, x_B_LK: float) -> Dict[str, Dict[str, float]]:
    """Distribución de todos los componentes entre destilado y fondo
    usando Fenske-Hengstebeck.

    Para los KEYS (LK, HK): las specs del user determinan la fracción
    en cada producto (vía balance de materia).
    Para los NO-KEYS: la fracción se calcula desde
        log10(d_i/b_i) = log10(d_HK/b_HK) + N_min · log10(α_i,HK)

    Args:
        alphas_to_HK: {comp: α_i_to_HK}  (α_HK = 1.0 por convención)
        z:           {comp: mol_frac feed}
        N_min:       (from Fenske on keys)
        LK, HK:      nombres de los key components
        x_D_LK, x_B_LK: composición de LK en distillate y bottoms

    Returns:
        {'x_D': {comp: frac}, 'x_B': {comp: frac},
         'D_over_F': float, 'B_over_F': float}
    """
    # Balance overall de LK: F·z_LK = D·x_D_LK + B·x_B_LK, F=D+B
    #   → D/F = (z_LK - x_B_LK) / (x_D_LK - x_B_LK)
    z_LK = z[LK]
    if abs(x_D_LK - x_B_LK) < 1e-9:
        return None
    D_over_F = (z_LK - x_B_LK) / (x_D_LK - x_B_LK)
    B_over_F = 1.0 - D_over_F
    if D_over_F <= 0 or B_over_F <= 0:
        return None
    # Para HK: idéntico balance.  Necesitamos x_D_HK, x_B_HK.
    # Asumimos que el resto del HK no se "pierde": x_B_HK = ?
    # Si solo damos x_D_LK, x_B_LK, el HK queda determinado por balance:
    #   z_HK = D_over_F · x_D_HK + B_over_F · x_B_HK
    # Pero faltan x_D_HK y x_B_HK individualmente.  Usamos Hengstebeck:
    # ratio d_HK/b_HK se obtiene del LK por Fenske inverso:
    # (d_LK/b_LK) / (d_HK/b_HK) = α_LK_HK ^ N_min
    # → d_HK/b_HK = (d_LK/b_LK) / α_LK_HK^N_min
    alpha_LK = alphas_to_HK.get(LK, 1.0)
    d_LK = D_over_F * x_D_LK
    b_LK = B_over_F * x_B_LK
    if b_LK <= 0 or d_LK <= 0:
        return None
    ratio_LK = d_LK / b_LK
    ratio_HK = ratio_LK / (alpha_LK ** N_min)
    # Componentes no-keys: ratio_i = α_i^N_min · ratio_HK
    d_i = {}
    b_i = {}
    for c, alpha in alphas_to_HK.items():
        if c == LK:
            d_i[c] = d_LK
            b_i[c] = b_LK
            continue
        r_i = (alpha ** N_min) * ratio_HK
        # d_i + b_i = z_i (en feed basis F=1)
        # d_i / b_i = r_i  →  d_i = r_i·b_i  →  b_i·(r_i+1) = z_i
        z_i = z.get(c, 0.0)
        if z_i <= 0:
            d_i[c] = 0.0
            b_i[c] = 0.0
            continue
        b_i[c] = z_i / (1 + r_i)
        d_i[c] = r_i * b_i[c]

    # Normalizar dentro de cada producto (D y B)
    total_D = sum(d_i.values())
    total_B = sum(b_i.values())
    x_D_dict = {c: d / total_D for c, d in d_i.items() if total_D > 0}
    x_B_dict = {c: b / total_B for c, b in b_i.items() if total_B > 0}
    return dict(
        x_D=x_D_dict,
        x_B=x_B_dict,
        D_over_F=total_D,        # = D/F real recalculado
        B_over_F=total_B,
    )


# ============================================================
# McCabe-Thiele — Solver riguroso binario stage-by-stage
# ============================================================
# Para sistema binario con NRTL: traza la línea de operación de
# rectificación + stripping, y avanza etapa por etapa desde x_D
# hasta x_B contando los saltos.  Devuelve N entero + tabla con
# composiciones (x, y, T) por etapa.

def mccabe_thiele(LK: str, HK: str,
                   z_LK: float, x_D_LK: float, x_B_LK: float,
                   R: float, q: float, P_bar: float,
                   max_stages: int = 200) -> Optional[Dict]:
    """Solver McCabe-Thiele binario con curva de equilibrio NRTL.

    Args:
        LK, HK:       componentes
        z_LK:         frac mol feed LK
        x_D_LK:       frac mol distillate LK (mayor que z)
        x_B_LK:       frac mol bottoms LK (menor que z)
        R:            reflux ratio operativo
        q:            factor de feed (1=sat liq, 0=sat vap)
        P_bar:        presión columna
        max_stages:   límite máximo (default 200, para evitar bucles
                      en specs imposibles)

    Returns:
        dict {N, N_feed, stages: list of (x_LK, y_LK, T_K)} o None.
        N: etapas reales incluyendo reboiler
        N_feed: etapa óptima del feed (1 = tope)
        stages: tabla detallada del perfil de la columna
    """
    if not (x_B_LK < z_LK < x_D_LK):
        return None
    if R <= 0:
        return None
    # Línea de operación rectificación: y = (R/(R+1))·x + x_D/(R+1)
    m_rect = R / (R + 1.0)
    b_rect = x_D_LK / (R + 1.0)
    # q-line: y = (q/(q-1))·x − z/(q-1)  si q≠1
    # Intersección rect-line y q-line:
    #   x_int = (b_rect + z_LK / (q-1)) / (q/(q-1) - m_rect)
    # Caso q=1 (líquido sat): q-line vertical en x = z. Intersección
    # rect-line a x=z: y = m_rect·z + b_rect.
    if abs(q - 1.0) < 1e-6:
        x_int = z_LK
        y_int = m_rect * z_LK + b_rect
    else:
        m_q = q / (q - 1.0)
        b_q = -z_LK / (q - 1.0)
        # m_rect·x + b_rect = m_q·x + b_q → x = (b_q - b_rect)/(m_rect - m_q)
        if abs(m_rect - m_q) < 1e-9:
            return None
        x_int = (b_q - b_rect) / (m_rect - m_q)
        y_int = m_rect * x_int + b_rect
    # Línea de stripping: pasa por (x_int, y_int) y (x_B, x_B)
    if abs(x_int - x_B_LK) < 1e-9:
        return None
    m_strip = (y_int - x_B_LK) / (x_int - x_B_LK)
    b_strip = x_B_LK - m_strip * x_B_LK
    # Avanzar etapa por etapa desde (x_D, x_D) bajando por la curva de eq
    try:
        import nrtl
    except ImportError:
        return None
    stages = []
    x = x_D_LK
    y = x_D_LK   # tope: y_top = x_D (condensador total)
    N_feed = None
    for step in range(max_stages):
        # Etapa actual: dado y, encontrar x_equilibrium (curva NRTL inversa)
        # Resolvemos: P_bar · y = γ_LK(x) · P_LK_sat(T_bub) · x_LK donde
        # T_bub se ajusta a la composición x.
        # Approach: dado y_LK = y, buscar x_LK tal que el bubble_point
        # de [x_LK, 1-x_LK] dé y_LK = y.  Bisección.
        if not (0 < y < 1):
            return None
        x_new = _find_x_from_y_eq(LK, HK, y, P_bar)
        if x_new is None:
            return None
        # Get T de la etapa para tabla
        T_stage = nrtl.bubble_point([LK, HK], [x_new, 1-x_new], P_bar)
        T_stage_K = T_stage[0] if T_stage else None
        stages.append((x_new, y, T_stage_K))
        x = x_new
        # ¿Llegamos al fondo?
        if x <= x_B_LK + 1e-4:
            break
        # ¿Cambio de sección? Si x cae debajo de x_int, pasar a stripping
        # y registrar N_feed si no se hizo antes.
        if N_feed is None and x < x_int:
            N_feed = len(stages)
        # Próximo y desde la línea de operación apropiada
        if x >= x_int:
            y = m_rect * x + b_rect
        else:
            y = m_strip * x + b_strip
    else:
        # No llegó al x_B → specs imposibles (probable azeo)
        return dict(N=max_stages, N_feed=N_feed or max_stages,
                     stages=stages, converged=False)
    return dict(
        N=len(stages),
        N_feed=N_feed or len(stages),
        stages=stages,
        converged=True,
    )


def _find_x_from_y_eq(LK: str, HK: str, y_LK: float,
                       P_bar: float) -> Optional[float]:
    """Inversa de y(x) en la curva VLE: dado y_LK, encontrar x_LK
    tal que en equilibrio yL_K(x_LK) = y_LK.

    Usa bubble_point + bisección.  Asume que la curva es monotónica
    en x ∈ [x_B, x_D] (cierto fuera del azeotropo)."""
    try:
        import nrtl
    except ImportError:
        return None
    # f(x) = y_predicted(x) - y_LK
    def y_at_x(x):
        if not (0 < x < 1):
            return None
        bp = nrtl.bubble_point([LK, HK], [x, 1 - x], P_bar)
        if bp is None:
            return None
        return bp[1][0]   # y_LK

    # Bisección en x ∈ (0.001, 0.999)
    lo, hi = 0.001, 0.999
    y_lo = y_at_x(lo); y_hi = y_at_x(hi)
    if y_lo is None or y_hi is None:
        return None
    # y_LK creciente con x_LK (normal) o puede no ser monótona si azeo
    # Asegurar que y_LK esté en el rango
    if y_LK <= y_lo:
        return lo
    if y_LK >= y_hi:
        return hi
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        y_mid = y_at_x(mid)
        if y_mid is None:
            return None
        if abs(y_mid - y_LK) < 1e-5:
            return mid
        if y_mid < y_LK:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)

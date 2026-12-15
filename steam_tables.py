"""Tablas de vapor IAPWS-IF97 para agua pura: regiones 1, 2 y 4.

Fuente: IAPWS R7-97(2012), «Revised Release on the IAPWS Industrial
Formulation 1997 for the Thermodynamic Properties of Water and Steam»,
https://iapws.org/technical-guidance/release/IF97-Rev (PDF descargado el
2026-12-15, sha256 c92f887e989cbf074af1fa982083dc54195d57691eab4fbc950ef6098d4cf1f4).

Ecuaciones implementadas (numeración del documento):
- Ec. (1)       R = 0.461526 kJ/(kg K).
- Ecs. (5), (6) frontera B23 (Tabla 1), solo para delimitar el dominio.
- Ec. (7)       región 1, energía de Gibbs adimensional (Tabla 2, Tabla 3).
- Ecs. (15)-(17) región 2, partes de gas ideal y residual (Tablas 10, 11, 12).
- Ecs. (29)-(31) región 4, línea de saturación (Tabla 34).

Los coeficientes se transcribieron de la fuente primaria y NO se ajustaron;
`gate_steam_tables.py` los coteja contra las Tablas 5, 15, 35, 36 y el punto
de verificación de B23.

Dominio (fuera de él se lanza ValueError; no se extrapola):
- Región 1: 273.15 K <= T <= 623.15 K y p_sat(T) <= p <= 100 MPa.
- Región 2: 273.15 K <= T <= 623.15 K y 0 < p <= p_sat(T);
            623.15 K < T <= 863.15 K y 0 < p <= p_B23(T);
            863.15 K < T <= 1073.15 K y 0 < p <= 100 MPa.
- Región 4: 273.15 K <= T <= 623.15 K (p_sat hasta 16.529 MPa).
  La saturación entre 623.15 K y el punto crítico pertenece a la región 3.
- Regiones 3 y 5: no implementadas.

Sobre la línea de saturación exacta (p == p_sat(T)) `properties_pT` entrega
líquido (región 1); para estados bifásicos use `properties_px`,
`properties_ph` o `properties_ps`.

`properties_ph` y `properties_ps` invierten numéricamente (brentq) las
ecuaciones directas; no usan las ecuaciones inversas (backward) de IF97.

Unidades: p en MPa, T en K, v en m3/kg, u y h en kJ/kg, s y cp en
kJ/(kg K), w en m/s.
"""
from __future__ import annotations

import math
import numbers

from scipy.optimize import brentq

R_KJ_KG_K = 0.461526          # Ec. (1)
T_MIN_K = 273.15
T_R1_MAX_K = 623.15
T_B23_MAX_K = 863.15
T_R2_MAX_K = 1073.15
P_MAX_MPA = 100.0

# --- Tabla 1: frontera B23, Ecs. (5) y (6) ---------------------------------
_B23_N = (0.34805185628969e3, -0.11671859879975e1, 0.10192970039326e-2,
          0.57254459862746e3, 0.13918839778870e2)

# --- Tabla 2: región 1, Ec. (7) -------------------------------------------
_R1_I = (0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 2, 2, 2,
         2, 2, 3, 3, 3, 4, 4, 4, 5, 8, 8, 21, 23, 29, 30, 31, 32)
_R1_J = (-2, -1, 0, 1, 2, 3, 4, 5, -9, -7, -1, 0, 1, 3, -3, 0, 1,
         3, 17, -4, 0, 6, -5, -2, 10, -8, -11, -6, -29, -31, -38, -39, -40, -41)
_R1_N = (0.14632971213167, -0.84548187169114, -0.37563603672040e1,
         0.33855169168385e1, -0.95791963387872, 0.15772038513228,
         -0.16616417199501e-1, 0.81214629983568e-3, 0.28319080123804e-3,
         -0.60706301565874e-3, -0.18990068218419e-1, -0.32529748770505e-1,
         -0.21841717175414e-1, -0.52838357969930e-4, -0.47184321073267e-3,
         -0.30001780793026e-3, 0.47661393906987e-4, -0.44141845330846e-5,
         -0.72694996297594e-15, -0.31679644845054e-4, -0.28270797985312e-5,
         -0.85205128120103e-9, -0.22425281908000e-5, -0.65171222895601e-6,
         -0.14341729937924e-12, -0.40516996860117e-6, -0.12734301741641e-8,
         -0.17424871230634e-9, -0.68762131295531e-18, 0.14478307828521e-19,
         0.26335781662795e-22, -0.11947622640071e-22, 0.18228094581404e-23,
         -0.93537087292458e-25)

# --- Tabla 10: región 2, parte de gas ideal, Ec. (16) ----------------------
_R2_J0 = (0, 1, -5, -4, -3, -2, -1, 2, 3)
_R2_N0 = (-0.96927686500217e1, 0.10086655968018e2, -0.56087911283020e-2,
          0.71452738081455e-1, -0.40710498223928, 0.14240819171444e1,
          -0.43839511319450e1, -0.28408632460772, 0.21268463753307e-1)

# --- Tabla 11: región 2, parte residual, Ec. (17) -------------------------
_R2_I = (1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 5, 6, 6, 6,
         7, 7, 7, 8, 8, 9, 10, 10, 10, 16, 16, 18, 20, 20, 20, 21, 22, 23,
         24, 24, 24)
_R2_J = (0, 1, 2, 3, 6, 1, 2, 4, 7, 36, 0, 1, 3, 6, 35, 1, 2, 3, 7, 3, 16,
         35, 0, 11, 25, 8, 36, 13, 4, 10, 14, 29, 50, 57, 20, 35, 48, 21,
         53, 39, 26, 40, 58)
_R2_N = (-0.17731742473213e-2, -0.17834862292358e-1, -0.45996013696365e-1,
         -0.57581259083432e-1, -0.50325278727930e-1, -0.33032641670203e-4,
         -0.18948987516315e-3, -0.39392777243355e-2, -0.43797295650573e-1,
         -0.26674547914087e-4, 0.20481737692309e-7, 0.43870667284435e-6,
         -0.32277677238570e-4, -0.15033924542148e-2, -0.40668253562649e-1,
         -0.78847309559367e-9, 0.12790717852285e-7, 0.48225372718507e-6,
         0.22922076337661e-5, -0.16714766451061e-10, -0.21171472321355e-2,
         -0.23895741934104e2, -0.59059564324270e-17, -0.12621808899101e-5,
         -0.38946842435739e-1, 0.11256211360459e-10, -0.82311340897998e1,
         0.19809712802088e-7, 0.10406965210174e-18, -0.10234747095929e-12,
         -0.10018179379511e-8, -0.80882908646985e-10, 0.10693031879409,
         -0.33662250574171, 0.89185845355421e-24, 0.30629316876232e-12,
         -0.42002467698208e-5, -0.59056029685639e-25, 0.37826947613457e-5,
         -0.12768608934681e-14, 0.73087610595061e-28, 0.55414715350778e-16,
         -0.94369707241210e-6)

# --- Tabla 34: región 4, Ecs. (29)-(31) ------------------------------------
_R4_N = (0.11670521452767e4, -0.72421316703206e6, -0.17073846940092e2,
         0.12020824702470e5, -0.32325550322333e7, 0.14915108613530e2,
         -0.48232657361591e4, 0.40511340542057e6, -0.23855557567849,
         0.65017534844798e3)


# --- Validación de entradas -------------------------------------------------
def _real(value, name):
    """Devuelve float finito o lanza ValueError (rechaza bool, NaN, inf)."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise ValueError(f"{name} debe ser un número real, no {type(value).__name__}")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} debe ser finito (se recibió {value})")
    return value


def _check_T(T_K, lo=T_MIN_K, hi=T_R2_MAX_K, what="IF97 (regiones 1, 2 y 4)"):
    T_K = _real(T_K, "T_K")
    if not lo <= T_K <= hi:
        raise ValueError(f"T = {T_K} K fuera del dominio de {what}: "
                         f"{lo} K <= T <= {hi} K")
    return T_K


def _check_p(p_MPa):
    p_MPa = _real(p_MPa, "p_MPa")
    if p_MPa <= 0.0:
        raise ValueError(f"p = {p_MPa} MPa: la presión debe ser positiva")
    if p_MPa > P_MAX_MPA:
        raise ValueError(f"p = {p_MPa} MPa fuera del dominio IF97 implementado "
                         f"(p <= {P_MAX_MPA} MPa)")
    return p_MPa


# --- Región 4: saturación ---------------------------------------------------
def _psat(T_K):
    n = _R4_N
    th = T_K + n[8] / (T_K - n[9])
    A = th * th + n[0] * th + n[1]
    B = n[2] * th * th + n[3] * th + n[4]
    C = n[5] * th * th + n[6] * th + n[7]
    return (2.0 * C / (-B + math.sqrt(B * B - 4.0 * A * C))) ** 4


def _tsat(p_MPa):
    n = _R4_N
    be = p_MPa ** 0.25
    E = be * be + n[2] * be + n[5]
    F = n[0] * be * be + n[3] * be + n[6]
    G = n[1] * be * be + n[4] * be + n[7]
    D = 2.0 * G / (-F - math.sqrt(F * F - 4.0 * E * G))
    return (n[9] + D - math.sqrt((n[9] + D) ** 2 - 4.0 * (n[8] + n[9] * D))) / 2.0


P_SAT_MIN_MPA = _psat(T_MIN_K)       # ~611.2 Pa (Ec. (30) a 273.15 K)
P_SAT_MAX_MPA = _psat(T_R1_MAX_K)    # ~16.529 MPa (límite regiones 1/2/3/4)


def saturation_pressure_MPa(T_K):
    """p_sat [MPa] por la Ec. (30), para 273.15 K <= T <= 623.15 K."""
    T_K = _check_T(T_K, hi=T_R1_MAX_K, what="la saturación implementada (región 4)")
    return _psat(T_K)


def saturation_temperature_K(p_MPa):
    """T_sat [K] por la Ec. (31), para p_sat(273.15 K) <= p <= p_sat(623.15 K)."""
    p_MPa = _real(p_MPa, "p_MPa")
    if not P_SAT_MIN_MPA <= p_MPa <= P_SAT_MAX_MPA:
        raise ValueError(
            f"p = {p_MPa} MPa fuera de la saturación implementada (región 4): "
            f"{P_SAT_MIN_MPA:.9g} MPa <= p <= {P_SAT_MAX_MPA:.9g} MPa")
    return _tsat(p_MPa)


# --- Frontera B23 ------------------------------------------------------------
def b23_pressure_MPa(T_K):
    """Presión de la frontera 2-3, Ec. (5). Solo delimita el dominio."""
    T_K = _check_T(T_K, lo=T_R1_MAX_K, hi=T_B23_MAX_K, what="la frontera B23")
    n = _B23_N
    return n[0] + n[1] * T_K + n[2] * T_K * T_K


def b23_temperature_K(p_MPa):
    """Temperatura de la frontera 2-3, Ec. (6). Solo delimita el dominio."""
    p_MPa = _real(p_MPa, "p_MPa")
    n = _B23_N
    if not n[0] + n[1] * T_R1_MAX_K + n[2] * T_R1_MAX_K ** 2 <= p_MPa <= P_MAX_MPA:
        raise ValueError(f"p = {p_MPa} MPa fuera de la frontera B23 "
                         "(16.5292 MPa <= p <= 100 MPa)")
    return n[3] + math.sqrt((p_MPa - n[4]) / n[2])


# --- Ecuaciones fundamentales -----------------------------------------------
def _region1(p_MPa, T_K):
    pi = p_MPa / 16.53
    tau = 1386.0 / T_K
    a, b = 7.1 - pi, tau - 1.222
    g = gp = gpp = gt = gtt = gpt = 0.0
    for I, J, n in zip(_R1_I, _R1_J, _R1_N):
        aI = a ** I
        bJ = b ** J
        g += n * aI * bJ
        if I:
            aI1 = a ** (I - 1)
            gp -= n * I * aI1 * bJ
            if I > 1:
                gpp += n * I * (I - 1) * a ** (I - 2) * bJ
            if J:
                gpt -= n * I * aI1 * J * b ** (J - 1)
        if J:
            gt += n * aI * J * b ** (J - 1)
            if J != 1:
                gtt += n * aI * J * (J - 1) * b ** (J - 2)
    RT = R_KJ_KG_K * T_K
    v = RT * pi * gp / (p_MPa * 1000.0)
    w2 = 1000.0 * RT * gp * gp / ((gp - tau * gpt) ** 2 / (tau * tau * gtt) - gpp)
    return {"v_m3_kg": v,
            "u_kJ_kg": RT * (tau * gt - pi * gp),
            "h_kJ_kg": RT * tau * gt,
            "s_kJ_kg_K": R_KJ_KG_K * (tau * gt - g),
            "cp_kJ_kg_K": -R_KJ_KG_K * tau * tau * gtt,
            "w_m_s": math.sqrt(w2)}


def _region2(p_MPa, T_K):
    pi = p_MPa
    tau = 540.0 / T_K
    g0 = math.log(pi)
    g0t = g0tt = 0.0
    for J, n in zip(_R2_J0, _R2_N0):
        g0 += n * tau ** J
        if J:
            g0t += n * J * tau ** (J - 1)
            if J != 1:
                g0tt += n * J * (J - 1) * tau ** (J - 2)
    g0p = 1.0 / pi
    gr = grp = grpp = grt = grtt = grpt = 0.0
    b = tau - 0.5
    for I, J, n in zip(_R2_I, _R2_J, _R2_N):
        pI = pi ** I
        pI1 = pi ** (I - 1)
        bJ = b ** J
        gr += n * pI * bJ
        grp += n * I * pI1 * bJ
        if I > 1:
            grpp += n * I * (I - 1) * pi ** (I - 2) * bJ
        if J:
            bJ1 = b ** (J - 1)
            grt += n * pI * J * bJ1
            grpt += n * I * pI1 * J * bJ1
            if J != 1:
                grtt += n * pI * J * (J - 1) * b ** (J - 2)
    RT = R_KJ_KG_K * T_K
    gtt = g0tt + grtt
    w2 = 1000.0 * RT * (1.0 + 2.0 * pi * grp + pi * pi * grp * grp) / (
        (1.0 - pi * pi * grpp)
        + (1.0 + pi * grp - tau * pi * grpt) ** 2 / (tau * tau * gtt))
    return {"v_m3_kg": RT * pi * (g0p + grp) / (p_MPa * 1000.0),
            "u_kJ_kg": RT * (tau * (g0t + grt) - pi * (g0p + grp)),
            "h_kJ_kg": RT * tau * (g0t + grt),
            "s_kJ_kg_K": R_KJ_KG_K * (tau * (g0t + grt) - (g0 + gr)),
            "cp_kJ_kg_K": -R_KJ_KG_K * tau * tau * gtt,
            "w_m_s": math.sqrt(w2)}


# --- Clasificación ------------------------------------------------------------
def region(p_MPa, T_K):
    """Región IF97 (1 o 2) del estado (p, T); ValueError fuera del dominio.

    Sobre la saturación exacta devuelve 1 (líquido). Las regiones 3 y 5 no
    están implementadas y producen ValueError.
    """
    p_MPa = _check_p(p_MPa)
    T_K = _check_T(T_K)
    if T_K <= T_R1_MAX_K:
        return 1 if p_MPa >= _psat(T_K) else 2
    if T_K <= T_B23_MAX_K:
        n = _B23_N
        if p_MPa > n[0] + n[1] * T_K + n[2] * T_K * T_K:
            raise ValueError(f"(p = {p_MPa} MPa, T = {T_K} K) está en la región 3 "
                             "de IF97, que no está implementada")
        return 2
    return 2


def properties_pT(p_MPa, T_K):
    """Propiedades de una fase a (p, T): v, u, h, s, cp, w y región."""
    reg = region(p_MPa, T_K)
    props = (_region1 if reg == 1 else _region2)(float(p_MPa), float(T_K))
    props.update(p_MPa=float(p_MPa), T_K=float(T_K), region=reg)
    return props


def saturation_properties(p_MPa=None, T_K=None):
    """Líquido y vapor saturados dados p_MPa o T_K (exactamente uno).

    Devuelve T_K, p_MPa, vf, vg [m3/kg], uf, ug, hf, hg, hfg [kJ/kg],
    sf, sg [kJ/(kg K)]. Líquido por región 1 y vapor por región 2 evaluadas
    sobre la línea de la Ec. (30)/(31).
    """
    if (p_MPa is None) == (T_K is None):
        raise ValueError("indique exactamente uno de p_MPa o T_K")
    if T_K is not None:
        T_K = _check_T(T_K, hi=T_R1_MAX_K, what="la saturación implementada (región 4)")
        p_MPa = _psat(T_K)
    else:
        T_K = saturation_temperature_K(p_MPa)
        p_MPa = float(p_MPa)
    liq = _region1(p_MPa, T_K)
    vap = _region2(p_MPa, T_K)
    return {"T_K": T_K, "p_MPa": p_MPa,
            "vf_m3_kg": liq["v_m3_kg"], "vg_m3_kg": vap["v_m3_kg"],
            "uf_kJ_kg": liq["u_kJ_kg"], "ug_kJ_kg": vap["u_kJ_kg"],
            "hf_kJ_kg": liq["h_kJ_kg"], "hg_kJ_kg": vap["h_kJ_kg"],
            "hfg_kJ_kg": vap["h_kJ_kg"] - liq["h_kJ_kg"],
            "sf_kJ_kg_K": liq["s_kJ_kg_K"], "sg_kJ_kg_K": vap["s_kJ_kg_K"]}


def _two_phase(sat, x):
    mix = {}
    for key in ("v_m3_kg", "u_kJ_kg", "h_kJ_kg", "s_kJ_kg_K"):
        base = key.split("_", 1)
        f = sat[base[0] + "f_" + base[1]]
        g = sat[base[0] + "g_" + base[1]]
        mix[key] = f + x * (g - f)
    mix.update(p_MPa=sat["p_MPa"], T_K=sat["T_K"], quality=x, region=4,
               phase="mezcla_saturada")
    return mix


def properties_px(p_MPa, x):
    """Mezcla saturada a presión p y título (fracción másica de vapor) x."""
    x = _real(x, "x")
    if not 0.0 <= x <= 1.0:
        raise ValueError(f"título x = {x} fuera de [0, 1]")
    return _two_phase(saturation_properties(p_MPa=p_MPa), x)


def _single_phase(p_MPa, T_K, reg):
    props = (_region1 if reg == 1 else _region2)(p_MPa, T_K)
    props.update(p_MPa=p_MPa, T_K=T_K, region=reg, quality=None,
                 phase="liquido_subenfriado" if reg == 1 else "vapor_sobrecalentado")
    return props


def _solve_T(p_MPa, key, target, reg, lo, hi):
    f = (_region1 if reg == 1 else _region2)
    T = brentq(lambda t: f(p_MPa, t)[key] - target, lo, hi,
               xtol=1e-13, rtol=4.0 * 2.220446049250313e-16, maxiter=200)
    return _single_phase(p_MPa, T, reg)


def _properties_p_prop(p_MPa, value, key, label):
    p_MPa = _check_p(p_MPa)
    value = _real(value, label)
    if p_MPa < P_SAT_MIN_MPA:
        # Solo vapor (región 2) existe por encima de 273.15 K.
        lo, hi = _region2(p_MPa, T_MIN_K)[key], _region2(p_MPa, T_R2_MAX_K)[key]
        if not lo <= value <= hi:
            raise ValueError(f"{label} = {value} fuera del dominio de la región 2 "
                             f"a p = {p_MPa} MPa ({lo:.6g} a {hi:.6g})")
        return _solve_T(p_MPa, key, value, 2, T_MIN_K, T_R2_MAX_K)
    if p_MPa <= P_SAT_MAX_MPA:
        Ts = _tsat(p_MPa)
        f_low = _region1(p_MPa, T_MIN_K)[key]
        sat = saturation_properties(p_MPa=p_MPa)
        sf = sat[key.split("_", 1)[0] + "f_" + key.split("_", 1)[1]]
        sg = sat[key.split("_", 1)[0] + "g_" + key.split("_", 1)[1]]
        g_high = _region2(p_MPa, T_R2_MAX_K)[key]
        if value < f_low or value > g_high:
            raise ValueError(f"{label} = {value} fuera del dominio IF97 implementado "
                             f"a p = {p_MPa} MPa ({f_low:.6g} a {g_high:.6g})")
        if value < sf:
            return _solve_T(p_MPa, key, value, 1, T_MIN_K, Ts)
        if value > sg:
            return _solve_T(p_MPa, key, value, 2, Ts, T_R2_MAX_K)
        return _two_phase(sat, (value - sf) / (sg - sf))
    # Supercrítico en presión de saturación: región 1, (región 3) o región 2.
    f_low = _region1(p_MPa, T_MIN_K)[key]
    f_high = _region1(p_MPa, T_R1_MAX_K)[key]
    # Entre p_sat(623.15 K) y p_B23(623.15 K) hay ~2e-11 MPa de diferencia
    # numérica entre las Ecs. (30) y (5): ahí la frontera 2-3 es 623.15 K.
    n = _B23_N
    if p_MPa <= n[0] + n[1] * T_R1_MAX_K + n[2] * T_R1_MAX_K ** 2:
        Tb = T_R1_MAX_K
    else:
        Tb = b23_temperature_K(p_MPa)
    g_low = _region2(p_MPa, Tb)[key]
    g_high = _region2(p_MPa, T_R2_MAX_K)[key]
    if f_low <= value <= f_high:
        return _solve_T(p_MPa, key, value, 1, T_MIN_K, T_R1_MAX_K)
    if g_low <= value <= g_high:
        return _solve_T(p_MPa, key, value, 2, Tb, T_R2_MAX_K)
    if f_high < value < g_low:
        raise ValueError(f"{label} = {value} a p = {p_MPa} MPa cae en la región 3 "
                         "de IF97, que no está implementada")
    raise ValueError(f"{label} = {value} fuera del dominio IF97 implementado "
                     f"a p = {p_MPa} MPa ({f_low:.6g} a {g_high:.6g})")


def properties_ph(p_MPa, h_kJ_kg):
    """Estado a (p, h): T_K, título (None si una fase), región y propiedades.

    Inversión numérica (brentq) de las ecuaciones directas; no usa las
    ecuaciones inversas de IF97.
    """
    return _properties_p_prop(p_MPa, h_kJ_kg, "h_kJ_kg", "h_kJ_kg")


def properties_ps(p_MPa, s_kJ_kg_K):
    """Estado a (p, s): T_K, título (None si una fase), región y propiedades.

    Inversión numérica (brentq) de las ecuaciones directas; no usa las
    ecuaciones inversas de IF97.
    """
    return _properties_p_prop(p_MPa, s_kJ_kg_K, "s_kJ_kg_K", "s_kJ_kg_K")

"""boiler_blowdown.py — purga continua de caldera y su recuperación de
calor (roadmap A3.5).

Qué hace
--------
Las calderas del catálogo (``"Boiler — fire tube"``, ``"Boiler — water
tube"``) ya tenían el puerto ``blowdown`` pero el solver no sabía repartir
el agua de alimentación entre vapor y purga.  Con una fracción de purga
declarada, este módulo lo hace:

    f        = ṁ_purga / ṁ_alimentación                  (agua de caldera)
    ṁ_purga  = f · ṁ_F,     ṁ_vapor = (1 − f) · ṁ_F

y la purga sale como líquido saturado a la presión del domo (la del vapor
de salida), a T_sat de IAPWS-IF97.  La caldera sigue siendo el calentador
de siempre: su duty sale del balance Σ(ṁ·h) de la MISMA función de
entalpía del solver (``stream_enthalpy``), ahora con la purga incluida.

La fracción se declara de dos maneras:

  · ``boiler_blowdown_fraction`` (0–1, de la alimentación): supuesto del
    usuario.
  · ``boiler_tds_feed_ppm`` y ``boiler_tds_max_ppm`` (sólidos disueltos
    del agua de alimentación y máximo admitido en la caldera): balance de
    sólidos con vapor sin sólidos, F·ṁ_F = B·ṁ_purga, de donde
    f = F/B y ṁ_purga = F·ṁ_vapor/(B − F) (la forma de los manuales de
    vapor, p. ej. Spirax Sarco, *The Steam and Condensate Loop*, módulo
    de control de TDS; página no verificada en la sesión que escribió
    esto).  Si están los dos TDS, mandan sobre la fracción declarada.

Recuperación (A3.5 se arma COMPONIENDO bloques que ya existen): la purga
va a un tanque flash (``"Flash tank — condensate"``, A3.2) cuyo vapor
flash sale al desaireador, y el condensado del tanque a un intercambiador
de placas (``"Heat exch. — flat plate"``) que precalienta el agua de
reposición antes de ir al drenaje.  ``recovery_chain`` sigue la purga
aguas abajo y suma, con la misma entalpía del solver, lo que se lleva el
vapor flash, lo que entrega cada intercambiador y lo que se va al drenaje:

    E_purga = E_flash + Σ Q_intercambiador + E_drenaje     (exacto)

con E = H − ṁ·h_l(T_ref) y T_ref la del agua de reposición que entra al
intercambiador (el límite de lo recuperable; 25 °C si no hay
intercambiador), así que «recuperado» = 1 − E_drenaje/E_purga.

Supuestos (no son datos publicados)
-----------------------------------
  · El TDS no entra como especie: la purga sigue siendo agua pura para el
    modelo de entalpía (unos miles de ppm cambian h en menos que el error
    del modelo de líquido, A2.3).  Es un dato del bloque.
  · Purga continua estacionaria (la de fondo, intermitente, no se modela).
  · Presión del domo = la del vapor de salida (sin pérdida de carga
    interna).
"""
from __future__ import annotations

from typing import Dict, List, Optional

import steam_trap as _trap

BOILER_EQ_TYPES = ("Boiler — fire tube", "Boiler — water tube")
KGH_TO_TMA = _trap.KGH_TO_TMA

PUERTO_AGUA = "agua_in"
PUERTO_VAPOR = "vapor_out"
PUERTO_PURGA = "blowdown"
PUERTO_COMBUSTIBLE = "combustible"
PUERTO_CHIMENEA = "chimenea"

_FUENTE = ("balance de agua y de sólidos (F·ṁ_F = B·ṁ_purga) · purga "
           "saturada a T_sat IF97 (IAPWS R7-97) · h del solver")


def is_boiler(block) -> bool:
    return (getattr(block, "eq_type", "") or "") in BOILER_EQ_TYPES


def blowdown_fraction(block):
    """(f, origen) de la purga, o (None, motivo).

    origen: "tds" si sale de los dos TDS, "declarada" si es el dato
    directo."""
    tds_f = float(getattr(block, "boiler_tds_feed_ppm", 0.0) or 0.0)
    tds_b = float(getattr(block, "boiler_tds_max_ppm", 0.0) or 0.0)
    if tds_f > 0 and tds_b > 0:
        if tds_b <= tds_f:
            return None, (f"TDS máximo de caldera ({tds_b:g} ppm) no supera "
                          f"el de la alimentación ({tds_f:g} ppm): no hay "
                          f"purga que concentre")
        return tds_f / tds_b, "tds"
    f = float(getattr(block, "boiler_blowdown_fraction", 0.0) or 0.0)
    if f <= 0:
        return None, "sin fracción de purga declarada"
    if f >= 1:
        return None, (f"fracción de purga {f:g} ≥ 1: no queda agua para "
                      f"vapor")
    return f, "declarada"


def identify_streams(fs, block):
    """(alimentación, vapor | None, purga | None) por puerto.

    Alimentación: las entradas por «agua_in»; sin puertos, las entradas
    de agua que no llegan por «combustible»."""
    ins = _trap._mass_streams(fs, block, outgoing=False)
    outs = _trap._mass_streams(fs, block, outgoing=True)
    feeds = [s for s in ins if (s.dst_port or "") == PUERTO_AGUA]
    if not feeds:
        feeds = [s for s in ins
                 if (s.dst_port or "") != PUERTO_COMBUSTIBLE
                 and (s.main_component or "") == "water"]
    purga = next((s for s in outs if (s.src_port or "") == PUERTO_PURGA),
                 None)
    vapor = next((s for s in outs if (s.src_port or "") == PUERTO_VAPOR),
                 None)
    if vapor is None:
        vapor = next((s for s in outs if s is not purga
                      and (s.src_port or "") != PUERTO_CHIMENEA
                      and (s.phase or "") in ("vapor", "gas")), None)
    return feeds, vapor, purga


def is_active(block, fs) -> bool:
    """Caldera con fracción de purga y una corriente en «blowdown»."""
    if not is_boiler(block):
        return False
    f, _ = blowdown_fraction(block)
    if f is None:
        return False
    return identify_streams(fs, block)[2] is not None


def _h_kW(s):
    import stream_enthalpy as se
    try:
        return se.stream_enthalpy_kW(s)
    except Exception:
        return None


def blowdown_state(block, fs) -> Optional[Dict]:
    """Estado de la purga con las corrientes actuales, o None.

    None si no es caldera o no hay ni fracción ni corriente de purga
    (caldera de siempre, sin tarjeta)."""
    from flowsheet_solver import _is_mass_locked
    if not is_boiler(block):
        return None
    feeds, vapor, purga = identify_streams(fs, block)
    f, origen = blowdown_fraction(block)
    if f is None and purga is None:
        return None
    avisos: List[str] = []
    tds_f = float(getattr(block, "boiler_tds_feed_ppm", 0.0) or 0.0)
    tds_b = float(getattr(block, "boiler_tds_max_ppm", 0.0) or 0.0)
    base = {"f": f, "origen": origen, "tds_feed": tds_f, "tds_max": tds_b,
            "streams_feed": feeds, "stream_vapor": vapor,
            "stream_purga": purga, "avisos": avisos, "modelo": False}
    if f is None:
        avisos.append(f"{origen}: la purga «{purga.name}» no se calcula "
                      f"(declarar la fracción o los dos TDS)")
        return base
    if purga is None:
        avisos.append("fracción de purga declarada pero sin corriente en el "
                      "puerto «blowdown»: no se reparte el agua")
        return base
    import stream_enthalpy as se
    if any(se.pure_water_fraction(s.composition, s.main_component) is None
           for s in feeds):
        avisos.append("el agua de alimentación no es agua pura (> 1 ppm de "
                      "otras especies como corriente): el modelo de purga "
                      "(IF97) no se aplica; el TDS va como dato del bloque")
        return base
    m_F = sum(float(s.mass_flow or 0.0) for s in feeds)
    sentido = "adelante"
    if m_F <= 0:
        # Vapor fijado por el usuario: la alimentación se deduce después
        # por el balance genérico; aquí solo la purga.
        if vapor is not None and _is_mass_locked(vapor) \
                and float(vapor.mass_flow or 0.0) > 0:
            m_F = vapor.mass_flow / (1.0 - f)
            sentido = "desde el vapor"
        else:
            return None
    p_vap = float(getattr(vapor, "pressure_bar", 0.0) or 0.0) if vapor \
        else 0.0
    p_feed = max((float(s.pressure_bar or 0.0) for s in feeds), default=0.0)
    p_drum = p_vap if p_vap > 0 else p_feed
    sat = _trap.saturated_enthalpies(p_drum) if p_drum > 0 else None
    if sat is None:
        avisos.append(f"P del domo {p_drum:.3f} bar a fuera de la saturación "
                      f"IF97 implementada")
        return base
    T_sat, h_l, _h_g = sat
    if vapor is None:
        avisos.append("sin salida de vapor («vapor_out») conectada")
    m_bd = f * m_F
    m_S = m_F - m_bd
    from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
    H_bd = m_bd * TM_TO_KG / SEC_PER_YEAR * h_l          # kW sobre 25 °C
    # Referencia IF97 pura de la energía específica de la purga
    h_if97 = None
    try:
        import steam_tables as st
        h_if97 = (st.saturation_properties(p_MPa=p_drum / 10.0)["hf_kJ_kg"]
                  - se.if97_reference_kJ_kg())
    except Exception:
        h_if97 = None
    base.update({
        "modelo": True, "sentido": sentido, "m_F": m_F,
        "m_F_kgh": m_F / KGH_TO_TMA, "m_purga": m_bd,
        "m_purga_kgh": m_bd / KGH_TO_TMA, "m_vapor": m_S,
        "m_vapor_kgh": m_S / KGH_TO_TMA, "P_domo": p_drum, "T_sat": T_sat,
        "h_purga": h_l, "h_purga_if97": h_if97, "H_purga_kW": H_bd,
    })
    return base


def apply_blowdown(block, fs, st=None) -> bool:
    """Escribe el reparto vapor/purga y el estado de la purga."""
    from flowsheet_solver import (_is_mass_locked, _is_temp_locked,
                                  _is_comp_locked, _is_pressure_locked,
                                  _is_phase_locked)
    st = st if st is not None else blowdown_state(block, fs)
    if st is None or not st["modelo"]:
        return False
    set_ = _trap._set
    changed = False
    bd, vap = st["stream_purga"], st["stream_vapor"]
    changed |= set_(bd, "mass_flow", max(0.0, st["m_purga"]),
                    _is_mass_locked(bd))
    changed |= set_(bd, "pressure_bar", st["P_domo"], _is_pressure_locked(bd))
    changed |= set_(bd, "phase", "liquid", _is_phase_locked(bd))
    changed |= set_(bd, "vapor_fraction", 0.0, _is_phase_locked(bd))
    changed |= set_(bd, "temperature", st["T_sat"], _is_temp_locked(bd))
    if not _is_comp_locked(bd):
        if bd.composition != {"water": 1.0}:
            bd.composition = {"water": 1.0}
            changed = True
        if bd.main_component != "water":
            bd.main_component = "water"
    if vap is not None and st["sentido"] == "adelante":
        changed |= set_(vap, "mass_flow", max(0.0, st["m_vapor"]),
                        _is_mass_locked(vap))
    return changed


# ──────────────────────────────────────────────────────────────────────
# Recuperación aguas abajo (flash + intercambiador, bloques existentes)
# ──────────────────────────────────────────────────────────────────────
def _hx_same_side_out(fs, hx, s_in):
    """Salida del mismo lado de un intercambiador de 4 puertos."""
    p = (s_in.dst_port or "")
    if p.endswith("_in"):
        want = p[:-3] + "_out"
        return next((s for s in fs.streams.values()
                     if s.src == hx.id and (s.src_port or "") == want), None)
    return None


def _kW_per_tma():
    from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
    return TM_TO_KG / SEC_PER_YEAR


def recovery_chain(block, fs, st=None) -> Optional[Dict]:
    """Sigue la purga aguas abajo: tanques flash e intercambiadores.

    Energías en kW sobre una referencia T_ref: la entrada fría del primer
    intercambiador de la cadena (el agua de reposición, que es el límite
    de lo recuperable) o 25 °C si no hay intercambiador.  Con la misma
    entalpía del solver y masa conservada:

        E_purga = E_flash + Σ Q_hx + E_drenaje,   E = H − ṁ·h_l(T_ref)

    Devuelve None si la purga no llega a ningún equipo de recuperación."""
    import flash_tank as _ft
    import stream_enthalpy as se
    st = st if st is not None else blowdown_state(block, fs)
    if st is None or not st["modelo"]:
        return None
    s = st["stream_purga"]
    if _h_kW(s) is None:
        return None
    pasos = []
    seen = set()
    while s is not None and s.dst and s.id not in seen:
        seen.add(s.id)
        b = fs.blocks.get(s.dst)
        if b is None:
            break
        if _ft.is_flash_tank(b):
            ins, vap, liq = _ft.identify_streams(fs, b)
            if len(ins) != 1:
                break       # otra corriente se mezcla: deja de ser la purga
            pasos.append({"tipo": "flash", "bloque": b.name, "stream": vap})
            s = liq
            continue
        if "heat exch" in (b.eq_type or "").lower():
            out = _hx_same_side_out(fs, b, s)
            if out is None:
                break
            frio = next((x for x in fs.streams.values()
                         if x.dst == b.id and x is not s), None)
            pasos.append({"tipo": "hx", "bloque": b.name, "s_in": s,
                          "s_out": out, "stream": frio})
            s = out
            continue
        break
    if not pasos:
        return None
    frio = next((p["stream"] for p in pasos
                 if p["tipo"] == "hx" and p["stream"] is not None), None)
    T_ref = float(frio.temperature) if frio is not None else 25.0
    h_ref = se.specific_enthalpy_kJ_kg({"water": 1.0}, T_ref, "liquid",
                                       pressure_bar=1.013) or 0.0
    k = _kW_per_tma()

    def E(x):
        if x is None:
            return 0.0
        h = _h_kW(x)
        return (h or 0.0) - x.mass_flow * k * h_ref

    E0 = E(st["stream_purga"])
    if E0 <= 0:
        return None
    E_flash = Q_hx = 0.0
    filas = []
    avisos: List[str] = []
    for p in pasos:
        if p["tipo"] == "flash":
            e = E(p["stream"])
            E_flash += e
            filas.append({"tipo": "flash", "bloque": p["bloque"], "kW": e,
                          "stream": p["stream"].name if p["stream"] else "—",
                          "m_kgh": (p["stream"].mass_flow / KGH_TO_TMA
                                    if p["stream"] is not None else 0.0)})
        else:
            q = (_h_kW(p["s_in"]) or 0.0) - (_h_kW(p["s_out"]) or 0.0)
            Q_hx += q
            fr = p["stream"]
            fr_out = (_hx_same_side_out(fs, fs.blocks[fr.dst], fr)
                      if fr is not None else None)
            if fr is not None and (
                    p["s_out"].temperature < fr.temperature - 1e-6
                    or (fr_out is not None and fr_out.temperature
                        > p["s_in"].temperature + 1e-6)):
                avisos.append(
                    f"{p['bloque']}: cruce de temperaturas (la purga sale a "
                    f"{p['s_out'].temperature:.1f} °C y el agua fría entra a "
                    f"{fr.temperature:.1f} °C): imposible en un "
                    f"intercambiador real, revisar la T de drenaje")
            filas.append({"tipo": "hx", "bloque": p["bloque"], "kW": q,
                          "stream": p["stream"].name if p["stream"] else "—"})
    E_dren = E(s)
    rec = E_flash + Q_hx
    return {"pasos": filas, "T_ref": T_ref, "E_purga": E0,
            "E_flash": E_flash, "Q_hx": Q_hx, "E_drenaje": E_dren,
            "stream_drenaje": s, "recuperado": rec / E0, "avisos": avisos,
            "cierre": abs(E0 - rec - E_dren) / E0}


def solve_boiler_blowdowns(fs) -> List[str]:
    msgs = []
    for b in fs.blocks.values():
        if not is_boiler(b):
            continue
        st = blowdown_state(b, fs)
        if st is None:
            continue
        apply_blowdown(b, fs, st)
        if st["modelo"]:
            fuente = "TDS" if st["origen"] == "tds" else "declarada"
            msgs.append(
                f"✓ Purga {b.name}: {st['f'] * 100:.2f} % de la alimentación "
                f"({fuente}), {st['m_purga_kgh']:,.0f} kg/h saturada a "
                f"{st['P_domo']:.2f} bar a")
        for aviso in st["avisos"]:
            msgs.append(f"⚠ Purga de caldera {b.name}: {aviso}")
    return msgs

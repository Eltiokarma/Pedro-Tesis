"""heat_charging.py — qué calor de bloque se cobra y cuál se avisa (D19).

Todo calor externo se cobra o se avisa ([W-CALOR]).  Un recipiente, una
torre sin columna activa, un divisor o un flash separan corrientes: su duty
sale de las T y las fases declaradas y puede no ser un servicio real.

  · Si el usuario declara el servicio (``heat_source``) o fija el duty
    (``duty_locked``), ese calor se cobra.
  · Si no, no se cobra y se avisa.  Cuando el bloque entra y sale a la misma
    T, el calor viene de una fase o un reparto que no cuadra: cobrarlo
    taparía ese error.

El condensador de una columna activa (``_Q_cond_kW``) no es un bloque ni
está en su duty, que es solo el rehervidor: se cobra aparte.
"""
from __future__ import annotations

from typing import List, Optional

TOL_KW = 1.0        # debajo de esto no se avisa
TOL_T_K = 0.5       # misma temperatura


def servicio_declarado(block) -> bool:
    return bool(getattr(block, "duty_locked", False)
                or getattr(block, "heat_source", ""))


def solo_separa(block) -> bool:
    """Divisor, flash, recipiente o torre sin columna: no tiene superficie
    de intercambio propia."""
    if getattr(block, "splitter_active", False) \
            or getattr(block, "flash_active", False):
        return True
    return (("Vessel" in block.eq_type or "Tower" in block.eq_type)
            and not getattr(block, "column_active", False))


def separa_sin_servicio(block) -> bool:
    """Solo separa y nadie declaró su servicio: no se cobra."""
    return solo_separa(block) and not servicio_declarado(block)


def _proceso(fs, block, extremo):
    return [s for s in fs.streams.values()
            if getattr(s, extremo) == block.id and s.mass_flow > 0
            and getattr(s, "stream_kind", "mass") == "mass"
            and not getattr(s, "auto_aux", False)]


def column_condenser(fs, block) -> Optional[dict]:
    """Condensador de una columna activa: dict(Q_kW, T_C, utility) o None.

    Q es el que calcula el solver (parcial si el destilado sale vapor: solo
    condensa el reflujo, así que no repite el condensador de producto que
    esté dibujado).  T es la del tope, y con ella se elige el servicio."""
    import equipment_ports as ep
    if not getattr(block, "column_active", False):
        return None
    q = -float(getattr(block, "_Q_cond_kW", 0.0) or 0.0)
    outs = _proceso(fs, block, "src")
    if q <= 0 or not outs:
        return None
    T = min(s.temperature for s in outs)
    return dict(Q_kW=q, T_C=T,
                utility=ep.autoselect_heat_source("", -q, T, T, T))


def heat_warnings(fs) -> List[str]:
    from flowsheet_solver import is_cross_exchange
    declarados = " ".join(
        str(ex.get("complementa_duties", "") or "")
        for ex in (getattr(fs, "opex_extras", None) or []))
    warns = []
    for b in fs.blocks.values():
        cond = column_condenser(fs, b)
        if cond is not None and cond["Q_kW"] >= TOL_KW:
            warns.append(
                f"[W-CALOR] {b.name}: su condensador retira "
                f"{cond['Q_kW']:.4g} kW y se cobra como {cond['utility']}, "
                f"pero no está dibujado y su costo no entra en el CAPEX.")
        q = float(b.duty or 0.0)
        if abs(q) < TOL_KW or not solo_separa(b) \
                or getattr(b, "heat_source_locked", False) \
                or is_cross_exchange(fs, b) \
                or (b.name and b.name in declarados):
            continue
        if servicio_declarado(b):
            warns.append(
                f"[W-CALOR] {b.name}: {'recibe' if q > 0 else 'cede'} "
                f"{abs(q):.4g} kW, que se cobran, pero el bloque no tiene "
                f"superficie de intercambio. Si su intercambiador no está "
                f"dibujado, falta su costo en el CAPEX.")
            continue
        ins, outs = _proceso(fs, b, "dst"), _proceso(fs, b, "src")
        ts = [s.temperature for s in ins + outs]
        que = f"{'pide' if q > 0 else 'cede'} {abs(q):.4g} kW que nadie cobra"
        if ts and max(ts) - min(ts) <= TOL_T_K:
            por = ("Entra y sale a la misma temperatura, así que ese calor "
                   "viene de una fase o un reparto que no cuadra entre "
                   "corrientes; revisarlos, no agregar un servicio.")
        elif any((s.composition or {}).get("mdea", 0) > 0
                 for s in ins + outs) and q > 0:
            por = ("El motor no modela el calor que se libera al absorber "
                   "CO2/H2S en la amina, que es lo que la calienta; no es "
                   "un servicio.")
        else:
            por = ("Dibujar el intercambiador, declarar el servicio del "
                   "bloque o revisar las temperaturas y fases.")
        warns.append(f"[W-CALOR] {b.name}: {que}. {por}")
    return warns

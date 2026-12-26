"""valve_energy.py — energía de las válvulas de proceso (roadmap D17).

Una válvula estrangula: no tiene chaqueta ni eje, así que la primera ley
deja Σ(ṁ·h) de salida = Σ(ṁ·h) de entrada (isentálpica) y duty 0.  La T de
salida la calcula el solver invirtiendo ``stream_enthalpy`` (el camino de
siempre de ``_solve_energy_iteration`` cuando la T de salida es libre).

Este módulo solo dice qué bloque es una válvula y avisa ([W-VALVULA])
cuando el estado de salida no se puede dar por bueno:

  · la T de salida está fijada y no conserva la entalpía: el solver respeta
    el dato, no lo cierra con calor externo y aquí se dice cuánto falta;
  · la salida se declara sin vapor, pero a su T y P el propio modelo de
    fases lo da: la evaporación no está calculada y la T no es de equilibrio;
  · el usuario fijó un duty: entra en el balance, pero no se cobra ningún
    servicio (el calor va en un intercambiador explícito).
"""
from __future__ import annotations

from typing import List

# Debajo de esto la diferencia es residuo numérico de la inversión de T.
TOL_KW = 0.01
TOL_REL = 1e-3


def is_valve(block) -> bool:
    """Válvulas del catálogo: control, 3 vías, reductora y de alivio."""
    return (getattr(block, "eq_type", "") or "").startswith("Valve")


def valve_warnings(fs) -> List[str]:
    from flowsheet_solver import _infer_phase_from_TP
    from stream_enthalpy import resolved_vapor_fraction, stream_enthalpy_kW
    warns = []
    for b in fs.blocks.values():
        if not is_valve(b):
            continue
        ins, outs = (
            [s for s in fs.streams.values()
             if getattr(s, end) == b.id and s.mass_flow > 0
             and getattr(s, "stream_kind", "mass") == "mass"
             and not getattr(s, "auto_aux", False)]
            for end in ("dst", "src"))
        if not ins or not outs:
            continue
        duty = float(b.duty or 0.0)
        if duty:
            warns.append(
                f"[W-VALVULA] {b.name}: duty fijado en {duty:+.4g} kW. Una "
                f"válvula es adiabática: no se cobra ningún servicio por ese "
                f"calor; dibujar un intercambiador.")
        h_in = [stream_enthalpy_kW(s) for s in ins]
        h_out = [stream_enthalpy_kW(s) for s in outs]
        if None in h_in or None in h_out:
            warns.append(
                f"[W-VALVULA] {b.name}: sin propiedades para calcular la "
                f"entalpía; la T de salida es la declarada, no un resultado.")
            continue
        gap = sum(h_out) - sum(h_in) - duty
        if abs(gap) > max(TOL_KW, TOL_REL * abs(sum(h_in))):
            warns.append(
                f"[W-VALVULA] {b.name}: la T fijada en la salida no conserva "
                f"la entalpía ({gap:+.4g} kW). Ese calor no existe y no se "
                f"cobra; liberar la T de salida o revisar su fase.")
        p_in = min(s.pressure_bar for s in ins)
        for s in outs:
            if s.pressure_bar >= p_in or resolved_vapor_fraction(s) != 0.0:
                continue
            phase, _ = _infer_phase_from_TP(
                s.composition, s.temperature + 273.15, s.pressure_bar)
            if phase in ("two_phase", "vapor"):
                comp = s.composition
                limite = (" El CO2/H2S disuelto está unido químicamente a la "
                          "amina y esa química no se modela."
                          if comp.get("mdea", 0) > 0
                          and (comp.get("co2", 0) > 0 or comp.get("h2s", 0) > 0)
                          else "")
                warns.append(
                    f"[W-VALVULA] {b.name}: {s.name} sale sin vapor, pero a "
                    f"{s.temperature:.1f} °C y {s.pressure_bar:.3g} bar el "
                    f"modelo de fases da vapor. La evaporación no está "
                    f"calculada: esa T es la de la corriente sin evaporar, no "
                    f"un equilibrio (evaporar la enfría). La entalpía sí se "
                    f"conserva.{limite}")
    return warns

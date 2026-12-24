"""D4 — Centrífuga: entalpía resoluble en todas sus corrientes.

Antes de D4 el ejemplo `centrifuge` escribía el CaCO₃ como
`'calcium carbonate'` (con espacio). Ese nombre no existe ni en
`components.py` ni en `thermo_db`, así que `stream_enthalpy_kW` devolvía
`None` en las cuatro corrientes, el auditor avisaba `[thermo_missing]` y el
balance de energía del ejemplo no se verificaba. El CaCO₃ del catálogo
calórico se llama `limestone` (`components.py`, «Caliza (CaCO₃)»), el mismo
nombre al que `reactions_db.py` traduce la fórmula `CaCO3` y el que usa
`cement`. Ver docs/D4_CENTRIFUGA.md.

La segunda prueba es la red de seguridad para todos los ejemplos: un nombre
de componente que no resuelve en el catálogo calórico deja la entalpía sin
calcular sin que nada falle de forma visible.
"""
import glob
import json
import os

import components
import examples_registry
import flowsheet_solver as F
import thermo_db
from stream_enthalpy import stream_enthalpy_kW

_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "data", "examples")


def test_centrifuge_todas_las_corrientes_tienen_entalpia():
    fs = examples_registry.load_example("centrifuge")
    result = F.solve(fs)
    for s in fs.streams.values():
        assert stream_enthalpy_kW(s) is not None, s.name
    thermo_missing = [w for w in result.consistency_warnings
                      if "[thermo_missing]" in w]
    assert thermo_missing == []
    assert result.overall_status == "ok"


def test_centrifuge_separa_lo_mismo_que_antes():
    """El cambio de nombre no toca la separación: 15 % de CaCO₃ en
    30 000 t/a, η = 0,92 hacia la torta (seca: mech_sep_cake_moisture = 0)."""
    fs = examples_registry.load_example("centrifuge")
    F.solve(fs)
    by = {s.name: s for s in fs.streams.values()}
    assert abs(by["S-cake"].mass_flow - 30000 * 0.15 * 0.92) < 1e-6
    assert by["S-cake"].composition == {"limestone": 1.0}
    assert abs(by["S-centrate"].mass_flow - (30000 - 4140)) < 1e-6


def _nombres_de_componentes(d):
    names = set()
    for s in d.get("streams", {}).values():
        names |= set((s.get("composition") or {}).keys())
        if s.get("main_component"):
            names.add(s["main_component"])
    for b in d.get("blocks", {}).values():
        names |= set(b.get("solid_components") or [])
        for f in ("moisture_component", "solute_component",
                  "volatile_component", "column_LK", "column_HK"):
            if b.get(f):
                names.add(b[f])
    return names


def test_todos_los_componentes_de_los_ejemplos_resuelven():
    sin_resolver = {}
    for path in sorted(glob.glob(os.path.join(_DATA, "*.json"))):
        key = os.path.basename(path)[:-5]
        if key.startswith("_") or key == "manifest":
            continue
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        for name in _nombres_de_componentes(d):
            if thermo_db.get(name) is None and components.get(name) is None:
                sin_resolver.setdefault(name, []).append(key)
    assert sin_resolver == {}

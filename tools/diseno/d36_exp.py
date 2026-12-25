"""D3.6: variantes de especificación medidas con el solver de la rama D3.2,
sin escribir ningún JSON (se modifica el dict en memoria)."""
import json, sys, copy
import flowsheet_solver, export_examples
from flowsheet_model import Flowsheet, SEC_PER_YEAR, TM_TO_KG

def load(key):
    return json.load(open(f"data/examples/{key}.json", encoding="utf-8"))

def S(d, name):
    return next(s for s in d["streams"].values() if s["name"] == name)

def B(d, name):
    return next(b for b in d["blocks"].values() if b["name"] == name)

def run(d, show=(), label=""):
    fs = Flowsheet.from_dict(copy.deepcopy(d))
    r = flowsheet_solver.solve(fs)
    g = export_examples.golden(fs, r)
    ps = [f.message.split(":")[0] for f in r.audit_report.by_category("phase_saturation")]
    other = [w for w in r.consistency_warnings if "phase_saturation" not in w] + list(r.energy_warnings) + list(r.hx_warnings)
    bn = {b.id: b.name for b in fs.blocks.values()}
    print(f"--- {label}: status={r.overall_status} phase_sat={ps}")
    for w in other:
        print("    W:", str(w)[:230])
    for s in fs.streams.values():
        if s.name in show:
            comp = {k: round(v, 4) for k, v in (s.composition or {}).items() if v > 1e-6}
            print(f"    {s.name:16s} m={s.mass_flow:.5g} T={s.temperature:.2f} P={s.pressure_bar:.3f} ph={s.phase} vf={s.vapor_fraction:.3f} comp={comp}")
    print("    duties:", {b.name: round(b.duty, 2) for b in fs.blocks.values() if abs(b.duty) > 1e-3})
    return g, fs, r

def gdiff(g0, g1):
    return {k: (g0.get(k), g1.get(k)) for k in sorted(set(g0) | set(g1)) if g0.get(k) != g1.get(k)}

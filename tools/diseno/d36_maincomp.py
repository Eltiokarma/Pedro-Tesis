import json, copy
import examples_registry, flowsheet_solver
from flowsheet_consistency_audit import saturation_phase_check
keys = [e["clave"] for e in json.load(open("data/examples/manifest.json"))["examples"]]
n_eval = 0; hits = []
for key in keys:
    fs = examples_registry.load_example(key); flowsheet_solver.solve(fs)
    for s in fs.streams.values():
        if s.composition or not s.main_component or s.mass_flow <= 0: continue
        p = copy.copy(s); p.composition = {s.main_component: 1.0}
        f, why = saturation_phase_check(p)
        n_eval += 1
        if f is not None: hits.append((key, s.name, s.phase, s.temperature, s.pressure_bar, f.message[:160]))
print("corrientes sin composición con main_component:", n_eval)
for h in hits: print(h)

import os, sys, runpy
sys.argv = ["x", "/dev/null", "agitated_blend"]  # carga el parche sin barrer
ns = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "a23_proto.py"))
import stream_enthalpy as se, examples_registry, flowsheet_solver
for key in ["lazo_vapor_lacteo", "industrial", "cw_natural", "water_treat", "hydraulic", "rankine", "boiler_ft"]:
    W = {}
    for flag in (False, True):
        se._A23_ON = flag
        fs = examples_registry.load_example(key); r = flowsheet_solver.solve(fs)
        W[flag] = set(r.awareness_warnings) | set(r.energy_warnings) | set(r.consistency_warnings) | set(r.hx_warnings)
        if flag:
            for b in fs.blocks.values():
                ins = [s for s in fs.streams.values() if s.dst == b.id]; outs = [s for s in fs.streams.values() if s.src == b.id]
                if ins and outs and all(s.mass_flow > 0 for s in ins + outs):
                    a, c = sum(s.mass_flow for s in ins), sum(s.mass_flow for s in outs)
                    if abs(a - c) / max(a, c) > 1e-5: print("   masa", key, b.name, a, c)
    print("==", key)
    for w in sorted(W[True] - W[False]): print("   +", w[:260])
    for w in sorted(W[False] - W[True]): print("   -", w[:260])

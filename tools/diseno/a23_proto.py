"""A2.3, prototipo SIN tocar archivos: parchea en memoria la rama líquida del
agua pura de stream_enthalpy._specific_stream_enthalpy para usar IF97 región 1
(h = h_IF97(max(p, psat(T)), T) − H_REF; sin presión: líquido saturado a T) y
compara el golden de cada ejemplo con y sin el parche."""
import json, sys, inspect
import examples_registry, flowsheet_solver, export_examples
import stream_enthalpy as se
import steam_tables as st

se._A23_ON = False
HREF = se.if97_reference_kJ_kg()

def _a23_hl(probe, T_C, pressure):
    T_K = T_C + 273.15
    if not (273.15 <= T_K <= st.T_R1_MAX_K):
        return None
    ps = st.saturation_pressure_MPa(T_K)
    p = ps if pressure is None else max(float(pressure) / 10.0, ps)
    if p > ps:
        return st.properties_pT(p, T_K)["h_kJ_kg"] - HREF
    return st.saturation_properties(T_K=T_K)["hf_kJ_kg"] - HREF
se._a23_hl = _a23_hl

src = inspect.getsource(se._specific_stream_enthalpy)
old = "hl = _liquid_enthalpy(probe, s.temperature) if beta < 1 else 0.0"
assert old in src
new = ("hl = (_a23_hl(probe, s.temperature, pressure) if (_A23_ON and beta < 1 and pure_water "
       "and _is_water(probe.main_component)) else None)\n"
       "        if hl is None:\n"
       "            hl = _liquid_enthalpy(probe, s.temperature) if beta < 1 else 0.0")
exec(src.replace(old, new), se.__dict__)

keys = sys.argv[2:] or [e["clave"] for e in json.load(open("data/examples/manifest.json"))["examples"]]
out = {}
for key in keys:
    res = {}
    for flag in (False, True):
        se._A23_ON = flag
        fs = examples_registry.load_example(key)
        r = flowsheet_solver.solve(fs)
        g = export_examples.golden(fs, r)
        duties = {b.name: float(b.duty or 0) for b in fs.blocks.values()}
        temps = {s.name: s.temperature for s in fs.streams.values()}
        flows = {s.name: s.mass_flow for s in fs.streams.values()}
        res[flag] = (g, duties, temps, flows)
    (g0, d0, t0, f0), (g1, d1, t1, f1) = res[False], res[True]
    diff = {k: (g0.get(k), g1.get(k)) for k in set(g0) | set(g1) if g0.get(k) != g1.get(k)}
    dd = {b: (d0[b], d1[b]) for b in d0 if abs(d0[b] - d1.get(b, 0)) > 1e-6}
    dt = {s: (t0[s], t1[s]) for s in t0 if abs(t0[s] - t1.get(s, 0)) > 1e-6}
    df = {s: (f0[s], f1[s]) for s in f0 if abs(f0[s] - f1.get(s, 0)) > 1e-9 * max(1, abs(f0[s]))}
    out[key] = dict(golden=diff, duty=dd, T=dt, m=df)
    print(key, len(diff), "claves", flush=True)
json.dump(out, open(sys.argv[1], "w"), indent=1, default=str)

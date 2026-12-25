"""Bombas y válvulas de agua pura líquida en los 66 ejemplos: trabajo W del
solver frente a ṁ·Δh isotérmico IF97 y ΔT que daría cerrar el balance."""
import json
import examples_registry, flowsheet_solver
import stream_enthalpy as se, steam_tables as st
from flowsheet_model import SEC_PER_YEAR, TM_TO_KG
keys = [e["clave"] for e in json.load(open("data/examples/manifest.json"))["examples"]]
def h(T, p):
    T_K = T + 273.15; ps = st.saturation_pressure_MPa(T_K)
    return st.properties_pT(max(p / 10, ps), T_K)["h_kJ_kg"] if p / 10 > ps else st.saturation_properties(T_K=T_K)["hf_kJ_kg"]
for key in keys:
    fs = examples_registry.load_example(key); flowsheet_solver.solve(fs)
    for b in fs.blocks.values():
        el = b.eq_type.lower()
        if not any(k in el for k in ("pump", "valve", "filter", "tank", "vessel", "splitter", "psv")): continue
        ins = [s for s in fs.streams.values() if s.dst == b.id]; outs = [s for s in fs.streams.values() if s.src == b.id]
        if len(ins) != 1 or len(outs) != 1: continue
        a, c = ins[0], outs[0]
        if a.mass_flow <= 0 or se.resolved_vapor_fraction(a) != 0 or se.resolved_vapor_fraction(c) != 0: continue
        if se.pure_water_fraction(a.composition, a.main_component) is None: continue
        if abs(a.pressure_bar - c.pressure_bar) < 1e-6: continue
        m = a.mass_flow * TM_TO_KG / SEC_PER_YEAR
        dh = h(c.temperature, c.pressure_bar) - h(a.temperature, a.pressure_bar)
        W = float(b.duty or 0)
        cp = st.properties_pT(max(c.pressure_bar / 10, 0.1), c.temperature + 273.15)["cp_kJ_kg_K"]
        print(f"{key:18s} {b.name:10s} {b.eq_type[:24]:24s} p {a.pressure_bar:.2f}->{c.pressure_bar:.2f} T {a.temperature:.2f}->{c.temperature:.2f} lockT_out={c.temperature_locked} m={m:.4g} W={W:.4f} mΔh_IF97={m*dh:.4f} kW  resto={W-m*dh:.4f} kW  ΔT_cierre={(W-m*dh)/(m*cp):.4f} K")

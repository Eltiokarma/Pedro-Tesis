"""A2.3, medición estática: h del líquido de agua pura con el modelo (Cp) y con
IF97 región 1, sobre las corrientes resueltas de los 66 ejemplos.  No toca el
solver: resuelve cada ejemplo con main y solo evalúa h después."""
import json, sys, math
import examples_registry, flowsheet_solver
import stream_enthalpy as se
import steam_tables as st
from flowsheet_model import SEC_PER_YEAR, TM_TO_KG

HREF = se.if97_reference_kJ_kg()

def h_if97_liq(T_C, p_bar):
    """h IF97 región 1 a max(p, psat(T)) − H_REF; None fuera de dominio."""
    T_K = T_C + 273.15
    if not (273.15 <= T_K <= st.T_R1_MAX_K):
        return None
    ps = st.saturation_pressure_MPa(T_K)
    p = max((p_bar or 0) / 10.0, ps)
    return st.properties_pT(p, T_K)["h_kJ_kg"] - HREF if p > ps else st.saturation_properties(T_K=T_K)["hf_kJ_kg"] - HREF

keys = [e["clave"] for e in json.load(open("data/examples/manifest.json"))["examples"]]
rows = []
for key in keys:
    fs = examples_registry.load_example(key)
    flowsheet_solver.solve(fs)
    bn = {b.id: b.name for b in fs.blocks.values()}
    for s in fs.streams.values():
        if s.mass_flow <= 0 or s.delta_h_vap_override > 0:
            continue
        if se.pure_water_fraction(s.composition, s.main_component) is None:
            continue
        beta = se.resolved_vapor_fraction(s)
        if beta is None or beta >= 1:
            continue
        probe = se._CompStream({"water": 1.0}, s.temperature, "liquid", 0.0)
        probe.main_component = "water"
        hm = se._liquid_enthalpy(probe, s.temperature)
        hi = h_if97_liq(s.temperature, s.pressure_bar)
        mdot = s.mass_flow * TM_TO_KG / SEC_PER_YEAR
        rows.append(dict(ej=key, s=s.name, src=bn.get(s.src, "-"), dst=bn.get(s.dst, "-"),
                         T=s.temperature, p=s.pressure_bar, beta=beta, m_kg_s=mdot,
                         hm=hm, hi=hi, dh=None if hi is None else hi - hm,
                         dkW=None if hi is None else (1 - beta) * mdot * (hi - hm)))
json.dump(rows, open(sys.argv[1], "w"), indent=1)
print(len(rows), "corrientes líquidas de agua pura en", len({r['ej'] for r in rows}), "ejemplos")

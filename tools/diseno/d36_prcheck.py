"""Para cada corriente que marca phase_saturation: ¿qué dice un flash PR
(el mismo eos.flash_TP_eos del solver) a su T y P?"""
import sys; import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from d36_exp import *
import eos, thermo_db as td, steam_tables as st
cases = {"haber_rec": ["S-mix", "S-gases", "S-recycle"],
         "industrial": ["S-2", "S-3", "S-V201-vapor", "S-recycle"],
         "hno3": ["A8-gas-cool", "A9b-gas-NOx"],
         "smr_eq": ["S-mix"]}
for key, names in cases.items():
    fs = Flowsheet.from_dict(load(key)); flowsheet_solver.solve(fs)
    for s in fs.streams.values():
        if s.name not in names: continue
        comp = {k: v for k, v in s.composition.items() if v > 0}
        ns = list(comp); mw = [td.get(c).mw for c in ns]
        zm = [comp[c] / mw[i] for i, c in enumerate(ns)]; zt = sum(zm); z = [x / zt for x in zm]
        res = eos.flash_TP_eos(ns, z, s.temperature + 273.15, s.pressure_bar)
        Vm = None
        if res:
            V = res["V_frac"]
            Lmass = sum((1 - V) * res["x"][i] * mw[i] for i in range(len(ns)))
            Vmass = sum(V * res["y"][i] * mw[i] for i in range(len(ns)))
            Vm = Vmass / (Lmass + Vmass)
            liq = {ns[i]: round((1 - V) * res["x"][i] * mw[i] / (z[i] * mw[i]), 4) for i in range(len(ns))}
        ymol = {c: round(z[i], 5) for i, c in enumerate(ns)}
        print(f"{key:10s} {s.name:14s} T={s.temperature:.1f} P={s.pressure_bar:.1f} y={ymol} PR: V/F_masa={Vm if Vm is None else round(Vm,4)} fracción de cada especie al líquido={liq if res else None}")

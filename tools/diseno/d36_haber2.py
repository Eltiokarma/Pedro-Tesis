import sys; import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from d36_exp import *
import d36_exp
for mi in (200, 1000):
    d = load("haber_rec")
    v = B(d, "V-101"); v["flash_active"] = True; v["flash_T_K"] = 313.15; v["flash_P_bar"] = 200.0
    for n in ("S-gases", "S-NH3"):
        S(d, n)["composition_locked"] = False
    S(d, "S-NH3")["mass_flow_locked"] = False
    fs = Flowsheet.from_dict(copy.deepcopy(d))
    r = flowsheet_solver.solve(fs, max_iter=mi)
    print(mi, r.overall_status, r.iterations, r.energy_balance_errors, {s.name: round(s.mass_flow,2) for s in fs.streams.values() if s.name in ("S-NH3","S-gases","S-recycle","S-purge")})

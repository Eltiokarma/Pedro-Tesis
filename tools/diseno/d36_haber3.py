import sys; import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from d36_exp import *
d0 = load("haber_rec"); fs0 = Flowsheet.from_dict(copy.deepcopy(d0)); r0 = flowsheet_solver.solve(fs0); g0 = export_examples.golden(fs0, r0)
for Tsep in (313.15, 263.15):
    for mi in (60, 100, 400, 1000):
        d = load("haber_rec")
        v = B(d, "V-101"); v["flash_active"] = True; v["flash_T_K"] = Tsep; v["flash_P_bar"] = 200.0
        for n in ("S-gases", "S-NH3"): S(d, n)["composition_locked"] = False
        S(d, "S-NH3")["mass_flow_locked"] = False
        if Tsep != 313.15:
            for n in ("S-gases", "S-NH3", "S-purge", "S-recycle"): S(d, n)["temperature"] = Tsep - 273.15
        fs = Flowsheet.from_dict(d); r = flowsheet_solver.solve(fs, max_iter=mi)
        print(Tsep - 273.15, mi, r.overall_status)
        if r.overall_status != "error":
            for k, v in gdiff(g0, export_examples.golden(fs, r)).items(): print("     ", k, v)
            print("     ps:", [f.message.split(':')[0] for f in r.audit_report.by_category('phase_saturation')])
            break

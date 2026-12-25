import sys; import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from d36_exp import *
show = ("S-mix", "S-rx-out", "S-NH3", "S-gases", "S-purge", "S-recycle")
d0 = load("haber_rec"); g0, _, _ = run(d0, show, "H0 base")
for Tsep in (313.15, 263.15):
    d = load("haber_rec")
    v = B(d, "V-101"); v["flash_active"] = True; v["flash_T_K"] = Tsep; v["flash_P_bar"] = 200.0
    for n in ("S-gases", "S-NH3"):
        S(d, n)["composition_locked"] = False
    S(d, "S-NH3")["mass_flow_locked"] = False
    if Tsep != 313.15:
        for n in ("S-gases", "S-NH3", "S-purge", "S-recycle"):
            S(d, n)["temperature"] = Tsep - 273.15
    g1, fs, r = run(d, show, f"H1 flash V-101 a {Tsep-273.15:.0f} °C, 200 bar")
    for k, v in gdiff(g0, g1).items(): print("      ", k, v)
print("ERRORS:", r.energy_balance_errors, r.mass_balance_errors, r.consistency_errors)
import eos
print("flash method:", flowsheet_solver._flash_method(["hydrogen","nitrogen","ammonia"], 313.15))

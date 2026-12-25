import sys; import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from d36_exp import *
import steam_tables as st, thermo_db as td
which = sys.argv[1]

def report(g0, g1):
    for k, v in gdiff(g0, g1).items():
        print("      ", k, v)

def psat_w(T_C):
    return st.saturation_pressure_MPa(T_C + 273.15) * 10

def dalton_water_cvf(comp, T_C, P):
    """Fracción del agua que queda en el vapor para que y_w·P = Psat IF97."""
    mol = {c: w / td.get(c).mw for c, w in comp.items() if w > 0}
    nw = mol["water"]; nn = sum(v for c, v in mol.items() if c != "water")
    y = psat_w(T_C) / P
    nwv = y / (1 - y) * nn
    return min(1.0, nwv / nw)

if which == "industrial":
    show = ("S-2", "S-2g", "S-2w", "S-3", "S-V201-vapor", "S-crude", "S-MeOH", "S-water", "S-recycle")
    d0 = load("industrial"); g0, _, _ = run(d0, show, "I0 base")
    d = load("industrial")
    ids = [int(k) for k in d["streams"]] + [int(k) for k in d["blocks"]]
    nid = max(ids + [d["_next_id"]]) + 1
    v201 = B(d, "V-201"); m101 = B(d, "M-101")
    v101 = copy.deepcopy(v201); v101.update(id=nid, name="V-101", flash_T_K=313.15, flash_P_bar=80.0)
    d["blocks"][str(nid)] = v101
    s2 = S(d, "S-2"); s2["dst"] = nid; s2["dst_port"] = "alimentacion"
    tmpl = S(d, "S-V201-vapor")
    g = copy.deepcopy(tmpl); g.update(id=nid + 1, name="S-2g", src=nid, src_port="vapor", dst=m101["id"], dst_port="entrada1", composition={}, composition_locked=False, mass_flow=0.0, mass_flow_locked=False, temperature=40.0, temperature_locked=True, pressure_bar=80.0, phase="vapor", role="internal")
    w = copy.deepcopy(S(d, "S-water")); w.update(id=nid + 2, name="S-2w", src=nid, src_port="liquido", dst=0, dst_port="entrada", composition={}, composition_locked=False, mass_flow=0.0, mass_flow_locked=False, temperature=40.0, temperature_locked=True, pressure_bar=80.0, phase="liquid", role="waste")
    d["streams"][str(nid + 1)] = g; d["streams"][str(nid + 2)] = w
    d["_next_id"] = nid + 3
    g1, fs, r = run(d, show, "I1 separador de condensado V-101 tras E-101 (flash 40 °C, 80 bar)")
    report(g0, g1)
    print("ERR:", r.mass_balance_errors, r.energy_balance_errors)
    for w in r.energy_warnings: print("EW:", w[:300])
    t = B(d, "T-201"); print("T-201:", {k: t.get(k) for k in ("column_LK","column_HK","column_x_D_LK","column_x_B_LK","column_R_factor","column_method")})

    for xd in (0.995, 0.999):
        d2 = copy.deepcopy(d)
        B(d2, "T-201")["column_x_D_LK"] = xd
        s2 = S(d2, "S-2"); s2["phase"] = "two_phase"; s2["phase_locked"] = True
        cvw = dalton_water_cvf({"co": 0.85334, "hydrogen": 0.12591, "methane": 0.00977, "water": 0.01098}, 40.0, 80.0)
        s2["component_vapor_fractions"] = {"co": 1.0, "hydrogen": 1.0, "methane": 1.0, "water": round(cvw, 4)}
        g2, fs2, r2 = run(d2, show, f"I2 = I1 + T-201 x_D_LK={xd} + S-2 bifásica (agua en vapor {cvw:.4f}, Dalton)")
        report(g0, g2)
        print("UNRES:", r2.unresolved_streams, [(rs.converged, getattr(rs,'iterations',None)) for rs in r2.recycle_solutions])
        fs3 = Flowsheet.from_dict(copy.deepcopy(d2)); r3 = flowsheet_solver.solve(fs3, max_iter=1000)
        print("max_iter=1000:", r3.overall_status, [w[:150] for w in r3.consistency_warnings if 'phase_sat' not in w], r3.energy_warnings[:2])
        print("ERR:", r2.mass_balance_errors, r2.energy_balance_errors, r2.consistency_errors, r2.component_warnings[:3], r2.success)


if which == "hno3":
    show = ("A8-gas-cool", "A9-condensado-agua", "A9b-gas-NOx", "A11-NOx-ox", "A13b-HNO3-producto", "A14-tail-gas")
    d0 = load("hno3"); g0, fs0, _ = run(d0, show, "N0 base")
    a8 = next(s for s in fs0.streams.values() if s.name == "A8-gas-cool")
    cv = dalton_water_cvf(a8.composition, 50.0, 4.5)
    print("   agua que queda en el vapor de V-201 (Dalton, IF97):", round(cv, 5), " al líquido:", round(1 - cv, 5))
    for label, mode in (("N1 reparto por Dalton/IF97", "dalton"), ("N2 flash PR en V-201", "flash")):
        d = load("hno3")
        v = B(d, "V-201")
        if mode == "dalton":
            v["component_recoveries"] = {"liquido_fondo": {"water": round(1 - cv, 4)}}
            S(d, "A8-gas-cool")["component_vapor_fractions"]["water"] = round(cv, 4)
        else:
            v["component_recovery_active"] = False; v["flash_active"] = True; v["flash_T_K"] = 323.15; v["flash_P_bar"] = 4.5
        for it in range(2):
            g1, fs, r = run(d, show if it else (), f"{label} (pasada {it})")
            a11 = next(s for s in fs.streams.values() if s.name == "A11-NOx-ox")
            cv11 = dalton_water_cvf(a11.composition, 40.0, 11.0)
            S(d, "A11-NOx-ox")["component_vapor_fractions"]["water"] = round(cv11, 4)
            print("   A11 agua en vapor (Dalton):", round(cv11, 4))
        report(g0, g1)

if which == "smr_eq":
    show = ("S-vapor", "S-CH4-k", "S-mix", "S-precal")
    d0 = load("smr_eq"); g0, _, _ = run(d0, show, "S0 base")
    for Tv in (224.0, 250.0, 300.0, 350.0):
        d = load("smr_eq")
        S(d, "S-vapor")["temperature"] = Tv
        S(d, "S-mix")["temperature_locked"] = False
        g1, fs, r = run(d, show, f"S1 S-vapor a {Tv} °C, S-mix libre")
        report(g0, g1)
    d = load("smr_eq"); S(d, "S-vapor")["temperature"] = 300.0
    g1, fs, r = run(d, show, "S2 S-vapor a 300 °C, S-mix sigue fijada en 171,9 °C")
    report(g0, g1)

if which == "boiler_ft":
    show = ("S-bfw", "S-bfw-p", "S-steam")
    d0 = load("boiler_ft"); g0, _, _ = run(d0, show, "B0 base")
    tsat10 = st.saturation_temperature_K(1.0013) - 273.15
    variants = {
        "B1 S-steam saturado a 10,013 bar, duty fijo 6 MW": lambda d: S(d, "S-steam").update(temperature=round(tsat10, 2)),
        "B2 saturado a 10,013 bar, duty libre": lambda d: (S(d, "S-steam").update(temperature=round(tsat10, 2)), B(d, "B-101").update(duty_locked=False)),
        "B3 saturado a 10,013 bar, duty fijo, caudal libre": lambda d: (S(d, "S-steam").update(temperature=round(tsat10, 2)), S(d, "S-bfw").update(mass_flow_locked=False)),
        "B4 P de vapor 5,48 bar (ΔP bomba 4,47), duty libre": lambda d: (B(d, "P-101").update(delta_p_bar=round(psat_w(155.3) - 1.013, 3)), B(d, "B-101").update(duty_locked=False)),
        "B5 = B2 + S-bfw a 1,3 bar (desaireador) y ΔP 8,713": lambda d: (S(d, "S-steam").update(temperature=round(tsat10, 2)), B(d, "B-101").update(duty_locked=False), S(d, "S-bfw").update(pressure_bar=1.3, pressure_locked=True), B(d, "P-101").update(delta_p_bar=8.713)),
    }
    print("   Tsat(10,013 bar) =", tsat10, " psat(155,3) =", psat_w(155.3), " psat(105) =", psat_w(105))
    for label, f in variants.items():
        d = load("boiler_ft"); f(d)
        g1, fs, r = run(d, show, label)
        report(g0, g1)

if which == "boiler_ft2":
    import stream_enthalpy as se
    show = ("S-bfw", "S-bfw-p", "S-steam")
    d0 = load("boiler_ft"); g0, _, _ = run(d0, (), "B0 base")
    tsat10 = round(st.saturation_temperature_K(1.0013) - 273.15, 2)
    hv = se.specific_enthalpy_kJ_kg({"water": 1.0}, tsat10, "vapor", pressure_bar=10.013)
    hl = se.specific_enthalpy_kJ_kg({"water": 1.0}, 105.0, "liquid", pressure_bar=10.013)
    m_kg_s = 6000.0 / (hv - hl); m_ta = m_kg_s * SEC_PER_YEAR / TM_TO_KG
    print("   hv", hv, "hl", hl, "m", m_kg_s, "kg/s =", m_ta, "t/a")
    def bfw13(d):
        S(d, "S-bfw").update(pressure_bar=1.3, pressure_locked=True, pressure_lock_origin="user"); B(d, "P-101").update(delta_p_bar=8.713)
    for label, extra in (("B5' saturado 10 bar, duty libre, BFW 1,3 bar", lambda d: B(d, "B-101").update(duty_locked=False)),
                         ("B6 saturado 10 bar, duty 6 MW fijo, caudal 6000/Δh", lambda d: S(d, "S-bfw").update(mass_flow=round(m_ta, 1)))):
        d = load("boiler_ft"); S(d, "S-steam").update(temperature=tsat10); bfw13(d); extra(d)
        g1, fs, r = run(d, show, label); report(g0, g1)

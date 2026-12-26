# Equilibrio, fases y separaciones en química e hidrocarburos

Parte de la [auditoría unida de los 66 ejemplos](README.md). Estado medido en `main` `f47d5c8`, 2026-12-25.

37 hallazgos: 12 de gravedad alta, 19 media y 6 baja. Salen de 61 hallazgos de los PR #208 y #206.
Las claves como `[F8.1-10]` están en [FUENTES.md](FUENTES.md).

## Cómo reproducir

Desde la raíz del repo, con `QT_QPA_PLATFORM=offscreen`. Cada fragmento se guarda en un archivo y se corre con `PYTHONPATH=. python archivo.py`. Si dice «con el preludio X», antes del fragmento va ese bloque.

**Preludio 6.3** (fragmentos de #206, grupo 3):

```python
import json, copy, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se, equipment_ports as ep
from CoolProp.CoolProp import PropsSI as P
def L(k): return json.load(open(f"data/examples/{k}.json"))
def B(d, n): return next(b for b in d["blocks"].values() if b["name"] == n)
def S(d, n): return next(s for s in d["streams"].values() if s["name"] == n)
def R(d):
    r = se.simulate(copy.deepcopy(d), run_economics=True); e = r["economics"]; o = e["opex_usd_yr"]
    return r, {"ISBL": round(r["costing"]["isbl_usd"]/1e6, 2), "ingresos": round(o["revenue"]/1e6, 2),
               "materias": round(o["crm"]/1e6, 2), "CUT": round(o["cut"]/1e6, 3),
               "VPN": round(e["NPV_usd"]/1e6, 2), "v": e["veredicto"]}   # millones de USD
def bl(r, *n): return {b["name"]: round(b["duty_kW"], 1) for b in r["blocks"] if b["name"] in n}
def st(r, n): return next(s for s in r["streams"] if s["name"] == n)
def ut(r, *n): return [(u[0], u[1], round(u[3]), round(u[4])) for u in r["costing"]["utilities_summary"] if u[0] in n]
def cbm(r, *n): return {e["Tag"]: (e["Size S"], round(e["CBM USD (2024)"])) for e in r["costing"]["equipment"] if e["Tag"] in n}
```

**Preludio 8.1** (fragmentos de #208, grupo 1):

```python
import warnings; warnings.simplefilter('ignore')
import examples_registry as er, simulate_engine as se
def sim(k, mod=None):
    d = er.load_example(k).to_dict()
    if mod: mod(d)
    r = se.simulate(d, run_economics=True)
    return r, {s['name']: s for s in r['streams']}, {b['name']: b for b in r['blocks']}, {u[0]: u for u in r['costing']['utilities_summary']}
def val(d, lista, nombre, campo, v):
    L = d[lista]; L = L.values() if isinstance(L, dict) else L
    for x in L:
        if x['name'] == nombre: x[campo] = v
```

**Preludio 8.2** (fragmentos de #208, grupo 2):

```python
import sys, json, math, warnings; sys.path.insert(0, "."); warnings.simplefilter("ignore")
import flowsheet_model as fm, flowsheet_solver as fsv, simulate_engine as se
def L(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
T_A = 31536.0  # t/año por kg/s

# NIST WebBook, Shomate (Chase 1998): A..G en el rango que incluye T
S = {"CH4": (-0.703029,108.4773,-42.52157,5.862788,0.678565,-76.84376,158.7163),
     "H2O": (30.09200,6.832514,6.793435,-2.534480,0.082139,-250.8810,223.3967),
     "CO": (25.56759,6.096130,4.054656,-2.671301,0.131021,-118.0089,227.3665),
     "H2lo": (33.066178,-11.363417,11.432816,-2.772874,-0.158558,-9.980797,172.707974),
     "H2": (18.563083,12.257357,-2.859786,0.268238,1.977990,-1.147438,156.288133),
     "CO2": (24.99735,55.18696,-33.69137,7.948387,-0.136638,-403.6075,228.2431),
     "NH3": (19.99563,49.77119,-15.37599,1.921168,0.189174,-53.30667,203.8591),
     "N2": (19.50583,19.88705,-8.598535,1.369784,0.527601,-4.935202,212.3900)}
def G(c, T):
    A,B,C,D,E,F,g = S[c]; t = T/1000
    H = A*t+B*t*t/2+C*t**3/3+D*t**4/4-E/t+F
    s = A*math.log(t)+B*t+C*t*t/2+D*t**3/3-E/(2*t*t)+g
    return H*1000-T*s
def K(nu, T): return math.exp(-sum(n*G(c, T) for c, n in nu.items())/8.314462618/T)
```

**Preludio 8.3** (fragmentos de #208, grupo 3):

```python
import warnings; warnings.filterwarnings("ignore")
import examples_registry as er, simulate_engine as si, flowsheet_solver as fsv
import flowsheet_export as fx, equipment_ports as ep, equipment_costs as ec, stream_enthalpy as se
def L(k):                       # resuelve; devuelve flowsheet, corrientes y bloques por nombre
    fs = er.load_example(k); fsv.solve(fs)
    return fs, {s.name: s for s in fs.streams.values()}, {b.name: b for b in fs.blocks.values()}
def U(fs):                      # servicios cobrados: nombre -> (servicio, consumo/año, USD/año sin HI)
    return {x[0]: (x[1], round(x[3], 1), round(x[4])) for x in fx.compute_utilities_from_duties(fs)[1]}
def ECO(k, f=None):             # economía, con un cambio opcional: f(dict, bloques, corrientes)
    d = er.load_example(k).to_dict()
    if f: f(d, {b["name"]: b for b in d["blocks"].values()}, {s["name"]: s for s in d["streams"].values()})
    r = si.simulate(d, run_economics=True); e = r["economics"]
    return dict(ISBL=round(r["summary"]["ISBL"]/1e6, 2), NPV=round(e["NPV_usd"]/1e6, 2),
                **{a: round(v/1e6, 3) for a, v in e["opex_usd_yr"].items()})
```

**Preludio 8.4** (fragmentos de #208, grupo 4):

```python
import examples_registry as er, flowsheet_solver as fsv, stream_enthalpy as se, simulate_engine as sim
def R(k):
    fs=er.load_example(k); r=fsv.solve(fs)
    return fs,r,{b.name:b for b in fs.blocks.values()},{s.name:s for s in fs.streams.values()}
def H(fs,b):
    h=se.stream_enthalpy_kW
    return sum(h(s) for s in fs.streams.values() if s.src==b.id)-sum(h(s) for s in fs.streams.values() if s.dst==b.id)
def E(k): return sim.simulate(er.load_example(k).to_dict(),run_economics=True)
def U(k): return {u['name']:round(u['flowrate'],1) for u in E(k)['costing']['utilities']}
```

## Hallazgos

### QUI-01 · Los reactores de equilibrio usan una K sin ΔCp y dan conversiones falsas
- **Gravedad:** alta (#208 G2-01 alta; #208 G2-02 alta; #208 G2-03 alta; #208 G5-17 media; #206 G2-01 alta)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `smr_eq`, `haber_rec`, `ethane_pfr`, `ethylene_crk`
- **Dónde:** R-101 de los cuatro ejemplos: R003 (reformado) y R002 (desplazamiento de agua, WGS) a 1 100 K; R004 (amoníaco) a 700 K; R011 (craqueo de etano) a 1 100 K. Corrientes S-syngas-hot, S-rx-out y S-cracked.
- **Actual y esperado:**

  | Ejemplo | Magnitud | Actual | Esperado |
  |---|---|---|---|
  | `smr_eq` | K_p de R003, 1 100 K | 27,3 | 311,5 (11 veces más) |
  | `smr_eq` | K de R002, 1 100 K | 0,574 | 0,989 (1,7 veces más) |
  | `smr_eq` | Conversión de CH₄ (25 bar, H₂O/CH₄ = 3,0) | 48,6 % | 75,0 % |
  | `smr_eq` | CH₄ en gas seco | 19,2 % molar | 7,0 % molar |
  | `smr_eq` | H₂ producido | 210 t/a | 323 t/a |
  | `haber_rec` | K_p de R004, 700 K | 3,22·10⁻⁴ bar⁻² | 8,75·10⁻⁵ bar⁻² (3,7 veces menos) |
  | `haber_rec` | NH₃ en S-rx-out (200 bar) | 40,8 % molar | como máximo 32,3 % con fugacidades de Peng-Robinson; 29,9 % como gas ideal |
  | `haber_rec` | NH₃ neto del reactor | 971 t/a | como máximo 425 t/a; 259 como gas ideal |
  | `ethane_pfr` | K_p de R011, 1 100 K | 0,697 bar | 1,75 bar |
  | `ethane_pfr` | Conversión de etano (2 bar) | 50,8 % | 68,2 % con el mismo PFR; equilibrio, 68,3–68,4 % |
  | `ethylene_crk` | Conversión de etano (1 100 K, 2 bar) | 50,8 % | 68,3–68,4 % |

- **Fuente:** ecuación de Shomate de NIST WebBook [F8.2-1], que los dos documentos usan. Para el etano, #206 usa ΔfH° y la tabla de Cp del NIST, con la entropía del paquete `chemicals`; #208 usa Cp de TRC. Los datos TRC/CRC de `thermo` dan 75,3 % para `smr_eq`. En `haber_rec` el límite se calcula con la misma entrada, a 700 K y 200 bar.
- **Causa:** `Reaction.keq_vant_hoff` (`reactions_db.py`) usa ln K = A + B/T, que supone ΔCp = 0, y lo aplica a 400–800 K de la referencia de 298 K. Su docstring avisa que «error crece a alta T» y `data/reactions_db.md` reserva esa forma para un rango estrecho cerca de 298 K. La forma que integra Cp (`Keq_DIPPR`) no existe en ningún `.py` del repo. El calor de reacción sí se corrige con ΔCp (`dh_rxn_kJ_mol`), así que K y ΔH no concuerdan. El signo del error depende de la reacción: subestima las endotérmicas (reformado y craqueo) y sobrestima el amoníaco, que es exotérmico.
- **Efecto / Nota:** se mueven composiciones, duty, reciclo e ingresos.
  - En `haber_rec` el efluente está al otro lado del equilibrio (Q/K = 3,7): el NH₃ se descompondría. Las 950 t/a de S-NH3 no se alcanzan en un paso con esa entrada, y el «95 % de conversión» de `docs/ANALISIS_GRUPO2` descansa en esto. Con otra composición de reciclo (D3.6) el límite cambia. Como contraste, un caso simulado del DOE con inertes da 14,8 % molar de NH₃ a la salida del convertidor (776,9 °F, 3 626 psi; informe *Evaluation of Alternative Technologies*, 2007, PDF 103, impresa 98); no es el equilibrio.
  - En `ethane_pfr` la conversión no la fija la cinética: con 50 L el reactor llega al límite de la K equivocada. El «49 % de etano sin convertir» del documento del grupo es un artefacto de esa K.
  - En `smr_eq`, S-syngas tiene masa y composición fijadas a mano: corregir la K obliga a rehacerlas.
  - **Difieren:** #208 G5-17 da Kp = 1,94 bar y 70 % para la misma reacción, a la misma T y P, que #208 G2-03 (1,76 y 68,4 %) y #206 G2-01 (1,75 y 68,3 %). Se sostiene 1,75–1,76. El fragmento de G5-17 deja que `thermo` elija el Cp por omisión, y elige `HEOS_FIT`, que vale hasta 675 K para el etano y 450 K para el etileno; a 1 100 K está extrapolado. Da 65 200 J/mol para calentar el etileno de 298 a 1 100 K, contra 60 242 con TRC. El Cp del etileno a 1 100 K es 119,2 J/(mol·K) con ese ajuste, 98,0 con TRC y 97,9 con Shomate de NIST (corrido para esta unión). La conclusión de G5-17 no cambia: la K del repo queda 2,5 veces por debajo, no casi tres.
Reproducción de #208 G2-01, con el preludio 8.2:

```python
from scipy.optimize import fsolve
import reactions_db as r
K1, K2 = K({"CH4":-1,"H2O":-1,"CO":1,"H2":3}, 1100), K({"CO":-1,"H2O":-1,"CO2":1,"H2":1}, 1100)
print("K SMR, WGS a 1100 K: repo", r.keq_vant_hoff("R003",1100), r.keq_vant_hoff("R002",1100), "| NIST", K1, K2)
def n(a, b): return [1000/16.043-a, 3370/18.015-a-b, a-b, 3*a+b, b]
def f(v):
    y = [max(q, 1e-9)/sum(n(*v)) for q in n(*v)]
    return [math.log(y[2]*y[3]**3*625/(y[0]*y[1])/K1), math.log(y[4]*y[3]/(y[2]*y[1])/K2)]
a, b = fsolve(f, [46, 18]); m = n(a, b)
fs, B, s = L("smr_eq"); w = s["S-syngas-hot"].composition
d = {"methane":16.043,"co":28.01,"hydrogen":2.016,"co2":44.01}; x = {c: w[c]/d[c] for c in d}
print("actual: X CH4 =", 1-w["methane"]*4370/1000, " CH4 seco =", x["methane"]/sum(x.values()))
print("NIST:   X CH4 =", a/m[0] if 0 else a/(1000/16.043), " CH4 seco =", m[0]/(m[0]+m[2]+m[3]+m[4]), " H2 t/a =", m[3]*2.016, "(actual", w["hydrogen"]*4370, ")")
```

Salida en `main` `f47d5c8`:

```text
K SMR, WGS a 1100 K: repo 27.349050679209057 0.5739104999902485 | NIST 311.5363454381296 0.9886325329545559
actual: X CH4 = 0.48642238431317897  CH4 seco = 0.19197508936818183
NIST:   X CH4 = 0.7497417896602163  CH4 seco = 0.07012156851976195  H2 t/a = 322.81624714954785 (actual 210.46803465075328 )
```

Reproducción de #208 G2-02, con el preludio 8.2:

```python
from scipy.optimize import brentq
from thermo import ChemicalConstantsPackage, PRMIX
import reactions_db as r
S["H2"] = S["H2lo"]; T = 700.0; K0 = K({"N2":-1,"H2":-3,"NH3":2}, T)
print("K a 700 K: repo", r.keq_vant_hoff("R004", T), "| NIST", K0)
c, _ = ChemicalConstantsPackage.from_IDs(["hydrogen","nitrogen","ammonia"])
def phi(y):
    e = PRMIX(T=T, P=2e7, Tcs=c.Tcs, Pcs=c.Pcs, omegas=c.omegas, zs=y); return e.phis_g if hasattr(e, "phis_g") else e.phis_l
fs, B, s = L("haber_rec"); w = s["S-precal"].composition; o = s["S-rx-out"].composition
h, n, a = w["hydrogen"]/2.016, w["nitrogen"]/28.014, w["ammonia"]/17.031
def m(x): return [h-3*x, n-x, a+2*x]
def f(x, real):
    y = [q/sum(m(x)) for q in m(x)]; p = phi(y) if real else [1, 1, 1]
    return math.log(y[2]**2/(y[1]*y[0]**3)/200**2*p[2]**2/(p[1]*p[0]**3)/K0)
ya = o["ammonia"]/17.031/(o["ammonia"]/17.031+o["hydrogen"]/2.016+o["nitrogen"]/28.014)
print("actual: y NH3 salida =", ya, " NH3 neto t/a =", 6000*(o["ammonia"]-w["ammonia"]))
for real in (False, True):
    x = brentq(f, 0, h/3*.999, args=(real,)); print("equilibrio", "PR" if real else "ideal", "y NH3 =", m(x)[2]/sum(m(x)), " NH3 neto t/a =", 6000*2*x*17.031)
```

Salida en `main` `f47d5c8`:

```text
K a 700 K: repo 0.0003221156227529572 | NIST 8.753716564674885e-05
actual: y NH3 salida = 0.40819551261766185  NH3 neto t/a = 971.4034469405649
equilibrio ideal y NH3 = 0.298780658674389  NH3 neto t/a = 258.66474014746893
equilibrio PR y NH3 = 0.3228049959283019  NH3 neto t/a = 425.2745280365403
```

Reproducción de #208 G2-03, con el preludio 8.2:

```python
import reactions_db as r
from chemicals.reaction import Hfg, S0g
from thermo import HeatCapacityGas
T = 1100.0
def G(cas):
    cp = HeatCapacityGas(CASRN=cas); cp.method = "TRCIG"
    return (Hfg(cas) or 0)+cp.T_dependent_property_integral(298.15, T)-T*(S0g(cas)+cp.T_dependent_property_integral_over_T(298.15, T))
Ki = math.exp(-(G("74-85-1")+G("1333-74-0")-G("74-84-0"))/8.314462618/T); Kr = r.keq_vant_hoff("R011", T)
fs, B, s = L("ethane_pfr"); X = lambda K: math.sqrt(K/(K+2.0))
print("K repo", Kr, "| indep", Ki); print("X actual", 1-s["S-cracked"].composition["ethane"], "| X eq con K repo", X(Kr), "| X eq con K indep", X(Ki))
r.Reaction.keq_vant_hoff = lambda self, T: Ki
fs, B, s = L("ethane_pfr"); print("X del mismo PFR con K indep", 1-s["S-cracked"].composition["ethane"])
```

Salida en `main` `f47d5c8`:

```text
K repo 0.697403651351643 | indep 1.7584393158173381
X actual 0.5083908280037042 | X eq con K repo 0.5084744531289641 | X eq con K indep 0.6840060159233022
X del mismo PFR con K indep 0.6817163367704395
```

Reproducción de #208 G5-17:

```python
import math, examples_registry as er, flowsheet_solver as fsv, reactions_db as rdb
from thermo import Chemical
from chemicals import Hfg, S0g, CAS_from_any as cas
T = 1100.0; H = S = 0
for n, nu in {"ethane": -1, "ethylene": 1, "hydrogen": 1}.items():
    g = Chemical(n, T=400).HeatCapacityGas
    H += nu*(Hfg(cas(n)) + g.T_dependent_property_integral(298.15, T))
    S += nu*(S0g(cas(n)) + g.T_dependent_property_integral_over_T(298.15, T))
x = lambda K: math.sqrt(K/2/(1 + K/2))
Kr, Ki = rdb.get("R011").keq_vant_hoff(T), math.exp(-(H - T*S)/8.314/T)
fs = er.load_example("ethylene_crk"); fsv.solve(fs)
c = [s for s in fs.streams.values() if s.name == "S-cracked"][0]
print("modelo", round(1 - c.composition["ethane"], 3), " repo", round(Kr, 3), round(x(Kr), 3), " independiente", round(Ki, 2), round(x(Ki), 3))
```

Salida en `main` `f47d5c8`:

```text
modelo 0.508  repo 0.697 0.508  independiente 1.94 0.702
```

Reproducción de #206 G2-01:

```python
import math, reactions_db as rdb, eos
from scipy.optimize import brentq, fsolve
import numpy as np
from chemicals import S0g
# Shomate de NIST WebBook (Chase 1998), rango que contiene T: A, B, C, D, E, F, G
SH = {"CH4": (-0.703029,108.4773,-42.52157,5.862788,0.678565,-76.84376,158.7163),
 "H2O": (30.09200,6.832514,6.793435,-2.534480,0.082139,-250.8810,223.3967),
 "CO": (25.56759,6.096130,4.054656,-2.671301,0.131021,-118.0089,227.3665),
 "CO2": (24.99735,55.18696,-33.69137,7.948387,-0.136638,-403.6075,228.2431),
 "N2": (19.50583,19.88705,-8.598535,1.369784,0.527601,-4.935202,212.3900),
 "NH3": (19.99563,49.77119,-15.37599,1.921168,0.189174,-53.30667,203.8591),
 "C2H4": (-6.387880,184.4019,-112.9718,28.49593,0.315540,48.17332,163.1568)}
H2 = [(33.066178,-11.363417,11.432816,-2.772874,-0.158558,-9.980797,172.707974),   # < 1000 K
      (18.563083,12.257357,-2.859786,0.268238,1.977990,-1.147438,156.288133)]       # > 1000 K
TC = [298.15,300,400,500,600,700,800,900,1000,1100]                                 # C2H6, Gurvich
CC = [52.49,52.71,65.46,77.94,89.19,99.14,107.94,115.71,122.55,128.55]
def G(s, T):
    if s == "C2H6":
        x = np.linspace(298.15, T, 4001); c = np.interp(x, TC, CC); f = lambda y: float(((y[1:]+y[:-1])/2*np.diff(x)).sum())
        return -84000 + f(c) - T*(S0g("74-84-0") + f(c/x))
    A,B,C,D,E,F,g = H2[T > 1000] if s == "H2" else SH[s]; t = T/1000
    return 1000*(A*t+B*t*t/2+C*t**3/3+D*t**4/4-E/t+F) - T*(A*math.log(t)+B*t+C*t*t/2+D*t**3/3-E/2/t/t+g)
R = {"R003": (1100, {"CH4":-1,"H2O":-1,"CO":1,"H2":3}), "R002": (1100, {"CO":-1,"H2O":-1,"CO2":1,"H2":1}),
     "R011": (1100, {"C2H6":-1,"C2H4":1,"H2":1}), "R004": (700, {"N2":-1,"H2":-3,"NH3":2})}
Kr = {i: rdb.get(i).keq_vant_hoff(float(T)) for i, (T, _) in R.items()}
Kn = {i: math.exp(-sum(v*G(s, T) for s, v in nu.items())/8.314462/T) for i, (T, nu) in R.items()}
for i in R: print(i, f"K repo {Kr[i]:.4g}   K NIST {Kn[i]:.4g}")
def smr(k3, k2, P=25., n0=1000/16.043, w0=3370/18.015):
    def f(z):
        a, b = z; N = n0+w0+2*a
        return ((a-b)*(3*a+b)**3*P**2/N**2 - k3*(n0-a)*(w0-a-b), b*(3*a+b) - k2*(a-b)*(w0-a-b))
    a, b = fsolve(f, (30, 14)); return f"X_CH4 {a/n0:.3f}, CH4 seco {(n0-a)/(n0+3*a+b):.3f}, H2 {(3*a+b)*2.016:.0f} t/a"
pr = [eos._eos_consts(n) for n in ("ammonia", "hydrogen", "nitrogen")]
def nh3(K, real):
    def f(y):
        v = [y, .75*(1-y), .25*(1-y)]; p = eos.fugacity_coeff_mix(pr, v, 700., 200e5, "vapor") if real else [1]*3
        return (v[0]*p[0])**2/(v[2]*p[2]*(v[1]*p[1])**3*200**2) - K
    return brentq(f, .01, .9)
for n, K in (("repo", Kr), ("NIST", Kn)):
    print(n, "| SMR:", smr(K["R003"], K["R002"]), f"| etano X {math.sqrt(K['R011']/(K['R011']+2)):.3f}",
          f"| NH3 y ideal {nh3(K['R004'],0):.3f}, y PR {nh3(K['R004'],1):.3f}")
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
M = dict(ammonia=17.031, hydrogen=2.016, nitrogen=28.014)
c = run("haber_rec")[2]["S-rx-out"].composition; n = {k: c[k]/M[k] for k in M}; y = {k: v/sum(n.values()) for k, v in n.items()}
print(f"haber_rec S-rx-out y_NH3 {y['ammonia']:.3f}, Q/K_NIST {y['ammonia']**2/(y['nitrogen']*y['hydrogen']**3*200**2)/Kn['R004']:.2f}")
print("smr_eq X_CH4", round(1-4.370*run("smr_eq")[2]["S-syngas-hot"].composition["methane"], 3),
      "| ethane_pfr X", round(1-run("ethane_pfr")[2]["S-cracked"].composition["ethane"], 3))
```

Salida en `main` `f47d5c8`:

```text
R003 K repo 27.35   K NIST 311.5
R002 K repo 0.5739   K NIST 0.9886
R011 K repo 0.6974   K NIST 1.749
R004 K repo 0.0003221   K NIST 8.754e-05
repo | SMR: X_CH4 0.487, CH4 seco 0.192, H2 210 t/a | etano X 0.508 | NH3 y ideal 0.408, y PR 0.438
NIST | SMR: X_CH4 0.750, CH4 seco 0.070, H2 323 t/a | etano X 0.683 | NH3 y ideal 0.299, y PR 0.323
haber_rec S-rx-out y_NH3 0.408, Q/K_NIST 3.68
smr_eq X_CH4 0.486 | ethane_pfr X 0.508
```

### QUI-02 · El separador de `ammonia` condensa amoníaco que a 30 °C no puede condensar
- **Gravedad:** alta (#208 G1-03 alta; #206 G1-01 alta)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige. #233 trata la fase de las salidas de ese separador, pero el NH₃ condensado sigue en 1 442,1 t/a; #232 pasa el E-102 a refrigeración porque sale a 30 °C, sin enfriar más
- **Ejemplos:** `ammonia`
- **Dónde:** V-101 a 30 °C y 200 bar; S-4, S-NH3 y S-purga.
- **Actual:** el gas entra con 8,08 % molar de NH₃. V-101 saca 1 442,1 t/a de NH₃ líquido, el 97 % de lo que entra, y deja la purga con 0,26 % molar.
- **Esperado:** 0 t/a a 30 °C con Peng-Robinson: la mezcla está por encima de su punto de rocío. La saturación da 12,9 % molar (`thermo`, kij = 0, con Poynting) o entre 11,7 y 12,8 % (tres variantes de SRK y PR), más que el 8,08 % disponible. Aun con la cota ideal, Psat/P = 11,67/200 = 5,83 % molar, el máximo recuperable es 29,6 %. Para condensar hace falta frío: se recupera el 34 % a 0 °C y el 68 % a −20 °C (flash del repo), y el 79 % a −30 °C (`thermo`).
- **Fuente:** flash Peng-Robinson del propio repo (`eos.flash_TP_eos`), cálculo independiente con `thermo` y presión de saturación del NH₃ a 303,15 K, 11,665 bar, de NIST WebBook (tabla de saturación, `webbook.nist.gov/cgi/fluid.cgi`, ID C7664417).
- **Efecto / Nota:** los 1,08 M USD/a de venta de NH₃ dependen de esa separación. El reparto es una eficiencia fija de 0,97 (`mech_sep_efficiency`), sin equilibrio. Falta el enfriamiento con refrigeración, que tampoco se cobra, o la producción está muy sobrestimada. D3.6 (PR #197) trata el caso de `haber_rec`, un gas con NH₃ de más; `ammonia` no está en esa lista.
  - **Difieren:** #208 G1-03 da 0,31 % molar de NH₃ en la purga y #206 G1-01 da 0,26 %. Se sostiene 0,26 %: es lo que imprimen el fragmento de #208 y la composición de S-purga (0,52 % en masa). El 79 % y el 68 % no se contradicen: son temperaturas distintas (−30 y −20 °C).
Reproducción de #208 G1-03, con el preludio 8.1:

```python
from CoolProp.CoolProp import PropsSI
r, S, B, U = sim('ammonia')
M = dict(hydrogen=2.016, nitrogen=28.014, ammonia=17.031)
def y(s):
    n = {k: v / M[k] for k, v in s['composition'].items()}; return n['ammonia'] / sum(n.values())
z = y(S['S-4']); ps = PropsSI('P', 'T', 303.15, 'Q', 0, 'Ammonia') / 1e5; ysat = ps / 200
print('NH3 entra', z, ' purga', y(S['S-purga']), ' minimo ideal en el gas', ysat)
print('recuperado', S['S-NH3']['mass_flow'] / (S['S-4']['mass_flow'] * S['S-4']['composition']['ammonia']))
print('maximo ideal', (z - ysat) / (1 - ysat) / z)
# Peng-Robinson (paquete thermo, kij = 0) con Poynting
import math
from thermo.eos_mix import PRMIX
from CoolProp.CoolProp import PropsSI
Tc, Pc, om = [33.2, 126.2, 405.4], [13.0e5, 34.0e5, 113.3e5], [-.216, .038, .253]
P, z = 200e5, 0.0808546
for T in (303.15, 243.15):
    ps = PropsSI('P', 'T', T, 'Q', 0, 'Ammonia'); vl = 0.017031 / PropsSI('D', 'T', T, 'Q', 0, 'Ammonia')
    fs = math.exp(PRMIX(Tcs=Tc, Pcs=Pc, omegas=om, zs=[0, 0, 1.], T=T, P=ps*.999).lnphis_g[2]); y = ps / P
    for i in range(300):
        e = PRMIX(Tcs=Tc, Pcs=Pc, omegas=om, zs=[.75*(1-y), .25*(1-y), y], T=T, P=P)
        ph = e.lnphis_g if hasattr(e, 'lnphis_g') else e.lnphis_l
        y = .5*y + .5*min(.9, ps*fs*math.exp(vl*(P-ps)/8.314/T) / (math.exp(ph[2])*P))
    print(round(T-273.15), 'C: NH3 en gas saturado', round(y, 4), ' recuperacion', round(max(0, (z-y)/(1-y)/z), 3))
```

Salida en `main` `f47d5c8`:

```text
NH3 entra 0.08084098243120653  purga 0.0026315873787134984  minimo ideal en el gas 0.05832680314897638
recuperado 0.97
maximo ideal 0.2957497105514244
30 C: NH3 en gas saturado 0.1292  recuperacion 0
-30 C: NH3 en gas saturado 0.0184  recuperacion 0.787
```

Reproducción de #206 G1-01:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import eos
M={'hydrogen':2.016,'nitrogen':28.014,'ammonia':17.031}
s,b,_=caso('ammonia'); w=s['S-4'].composition; n={k:w[k]/M[k] for k in M}; t=sum(n.values())
z=[n[k]/t for k in M]; print('z NH3 = %.4f' % z[2], '| S-NH3 = %.1f t/a' % s['S-NH3'].mass_flow)
for T in (30,20,0,-20):
    R=eos.flash_TP_eos(list(M),z,T+273.15,200.0)
    rec=1-R['V_frac']*R['y'][2]/z[2]
    print(T,'C  V=%.4f  NH3 condensado=%.0f %%' % (R['V_frac'],100*rec))
```

Salida en `main` `f47d5c8`:

```text
z NH3 = 0.0808 | S-NH3 = 1442.1 t/a
30 C  V=1.0000  NH3 condensado=0 %
20 C  V=1.0000  NH3 condensado=0 %
0 C  V=0.9717  NH3 condensado=34 %
-20 C  V=0.9446  NH3 condensado=68 %
```

### QUI-03 · El flash de `ethanol` disuelve unas 25 veces el CO₂ posible y ese CO₂ se vende como etanol
- **Gravedad:** alta (#208 G1-01 alta; #208 G1-02 alta; #206 G1-02 alta)
- **Estado en main:** vigente
- **PR abierto:** #223 lo corrige con la ley de Henry: el CO₂ en S-2 baja a 0,111 % (10,5 t/a) y S-EtOH a 558,2 t/a con 1,9 % de CO₂; quedan unos 10 000 USD/a de CO₂ cobrado como etanol. #224 cambia la cifra sin corregir: S-EtOH pasa a 987,9 t/a con 30,8 % de CO₂ y 13,4 % de agua
- **Ejemplos:** `ethanol`
- **Dónde:** V-101, S-2, S-4, S-vap y S-EtOH.
- **Actual:** S-2 (32 °C, 1,013 bar) lleva 3,12 % de CO₂ en masa: 304 de las 539 t/a que da la fermentación siguen en el líquido (34,6 g por kg de agua). Llegan a la columna y salen con el producto. S-EtOH = 856,4 t/a, líquido a 45 °C y 1,013 bar, con etanol 64,45 %, CO₂ 35,51 % y agua 0,05 % en masa. Todo se cobra a 950 USD/t: 813 537 USD/a.
- **Esperado:** cerca de 1,2 g de CO₂ por kg de agua a 32 °C, unas 12 t/a en las 9 756 t/a de S-2; el resto sale por S-CO2. El ingreso por CO₂ a precio de etanol debe ser 0: las 551,9 t/a de etanol valen unos 524 000 USD/a.
- **Fuente:** constantes de Henry del CO₂ en NIST WebBook, compiladas por Sander: 0,034–0,035 mol/(kg·bar) y 2 400 K [F8.1-9]; solubilidad de 0,1257 g por 100 mL a 30 °C y 1 atm [F8.1-2]. Son valores para agua pura; el etanol al 5,8 % los cambia poco frente a un factor 25.
- **Efecto / Nota:** el ingreso está inflado en unos 289 000 USD/a: el 36 % de la venta de S-EtOH y el 35 % del ingreso total. V-101 trata el CO₂ con Raoult: x = 1/75 da ese orden. El PR #223 lo confirma desde el código: K = 69, porque la Psat sale de una ecuación de Antoine extrapolada sobre la temperatura crítica. `D3_EJEMPLOS_WARNING.md` nombra el CO₂ solo como causa del fallo de Underwood (D3.1).
Reproducción de #208 G1-01, con el preludio 8.1:

```python
r, S, B, U = sim('ethanol')
s = S['S-EtOH']; c = s['composition']
print(s['mass_flow'], {k: round(v, 4) for k, v in c.items()})
print('etanol sin CO2 (masa):', c['ethanol'] / (c['ethanol'] + c['water']))
print('USD/a por CO2 y agua:', 950 * s['mass_flow'] * (1 - c['ethanol']))
from thermo import *
from thermo.unifac import UNIFAC
c, p = ChemicalConstantsPackage.from_IDs(['ethanol', 'water'])
from scipy.optimize import brentq
def al(x):
    def f(T):
        g = UNIFAC.from_subgroups(T=T, xs=[x, 1-x], chemgroups=c.UNIFAC_groups).gammas(); ps = [v(T) for v in p.VaporPressures]
        return x*g[0]*ps[0] + (1-x)*g[1]*ps[1] - 101325, g[0]*ps[0]/(g[1]*ps[1])
    T = brentq(lambda T: f(T)[0], 330, 380); return f(T)[1], T
x = brentq(lambda x: al(x)[0] - 1, .6, .99); print('azeotropo UNIFAC x =', x, 'masa', x*46.07/(x*46.07+(1-x)*18.015), 'T C', al(x)[1]-273.15)
```

Salida en `main` `f47d5c8`:

```text
856.3545743655596 {'water': 0.0005, 'ethanol': 0.6445, 'co2': 0.3551, 'glucose': 0.0}
etanol sin CO2 (masa): 0.999288609987714
USD/a por CO2 y agua: 289234.8301282679
azeotropo UNIFAC x = 0.8921604574095173 masa 0.954867019523899 T C 78.1538084982513
```

Reproducción de #208 G1-02, con el preludio 8.1:

```python
r, S, B, U = sim('ethanol')
s = S['S-2']; w = s['composition']['co2']
print('CO2 en S-2: %.3f %% = %.0f t/a; veces la solubilidad: %.1f' % (100*w, w*s['mass_flow'], w/0.001257))
print('CO2 en S-CO2 (t/a):', S['S-CO2']['composition']['co2'] * S['S-CO2']['mass_flow'])
```

Salida en `main` `f47d5c8`:

```text
CO2 en S-2: 3.117 % = 304 t/a; veces la solubilidad: 24.8
CO2 en S-CO2 (t/a): 235.31173166479797
```

Reproducción de #206 G1-02:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import math
s,_,_=caso('ethanol'); p,l,g=s['S-EtOH'],s['S-2'].composition,s['S-CO2'].composition
co2=p.mass_flow*p.composition['co2']; print('CO2 en S-EtOH: %.0f t/a = %.1f %%' % (co2,100*p.composition['co2']))
print('cobrado como etanol: %.0f USD/a de %.0f' % (co2*p.price_usd_per_tm,p.mass_flow*p.price_usd_per_tm))
kH=0.034*math.exp(2400*(1/305.15-1/298.15)); M={'co2':44.01,'water':18.015,'ethanol':46.069}
y=g['co2']/M['co2']/sum(g[k]/M[k] for k in M)
print('CO2 disuelto en S-2: modelo %.1f g/kg agua; Henry %.2f g/kg agua' % (1000*l['co2']/l['water'],kH*1.013*y*44.01))
```

Salida en `main` `f47d5c8`:

```text
CO2 en S-EtOH: 304 t/a = 35.5 %
cobrado como etanol: 288862 USD/a de 813537
CO2 disuelto en S-2: modelo 34.6 g/kg agua; Henry 1.19 g/kg agua
```

### QUI-04 · La columna de `ethanol` supera el azeótropo etanol-agua
- **Gravedad:** alta (#208 G1-01 alta; #206 G1-03 alta)
- **Estado en main:** vigente
- **PR abierto:** #224 lo corrige en este ejemplo: con Underwood entre los claves, S-EtOH baja a 80,7 % de etanol sin contar el CO₂ y T-101 pide 220 kW. El modelo sigue con volatilidad constante y no conoce el azeótropo. #223 no lo corrige: sigue en 99,93 %
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #226.
- **Ejemplos:** `ethanol`
- **Dónde:** T-101 y S-EtOH.
- **Actual:** sin contar el CO₂, S-EtOH es 99,93 % de etanol en masa, con R = 0 y 17,1 kW en el rehervidor.
- **Esperado:** por destilación simple a 1 atm no se pasa del azeótropo, 95,6 % en masa.
- **Fuente:** dato medido, 95,6 % y 78,17 °C [F8.1-1]; UNIFAC da 95,5 % y 78,15 °C; el NRTL del propio repo (`nrtl.find_azeotrope`) da 96,45 % a 1,013 bar.
- **Efecto / Nota:** la columna FUG usa volatilidad relativa constante y por eso no ve el azeótropo. R = 0 por la raíz de Underwood ya es D3.1, pero arreglar θ no corrige por sí solo la violación del azeótropo.
  - **Difieren:** los límites de 95,6 y 96,45 % no son un error de ninguno de los dos: uno es el dato medido y el otro lo predice el NRTL del repo, 0,85 puntos por encima. Como límite físico vale 95,6 %; 96,45 % sirve para mostrar la contradicción interna. El producto supera los dos.

Fragmento de #208 G1-01 omitido: está en QUI-03, e incluye el azeótropo con UNIFAC.
Reproducción de #206 G1-03:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import nrtl
s,b,_=caso('ethanol'); c=s['S-EtOH'].composition
print('etanol/(etanol+agua) en S-EtOH: %.2f %% masa' % (100*c['ethanol']/(c['ethanol']+c['water'])), '| Q T-101 = %.1f kW' % b['T-101'].duty)
x=nrtl.find_azeotrope(['ethanol','water'],1.013)['x_az']
print('azeotropo NRTL del repo: %.2f %% masa' % (100*x*46.069/(x*46.069+(1-x)*18.015)))
```

Salida en `main` `f47d5c8`:

```text
etanol/(etanol+agua) en S-EtOH: 99.93 % masa | Q T-101 = 17.1 kW
azeotropo NRTL del repo: 96.45 % masa
```

### QUI-05 · `solvent_rec` vende agua como hexano y tira el hexano como residuo
- **Gravedad:** alta (#208 G2-04 alta; #206 G3-03 alta)
- **Estado en main:** vigente
- **PR abierto:** #231 lo corrige: S-hexano pasa a 58 254 t/a con 99,9 % de hexano y S-agua a 1 746 t/a de agua. #230 y #232 cambian la cifra del VPN (−2,06 y −3,35 M USD) sin tocar la causa
- **Ejemplos:** `solvent_rec`
- **Dónde:** CF-101 (centrífuga decantadora), S-hexano y S-agua.
- **Actual:** S-hexano (producto, 820 USD/t) son 1 746 t/a de agua al 100 %. S-agua (residuo, 0 USD/t) son 58 254 t/a con 99,9 % de hexano. Se venden 1,43 M USD/a de agua. El solver da `ok`, sin avisos.
- **Esperado:** S-hexano con la fase liviana (hexano) y S-agua con la pesada (agua, 997 kg/m³). El ingreso sería del orden de 47,8 M USD/a con el precio del ejemplo.
- **Fuente:** balance por componente y contradicción interna: nombres, `main_component` de S-hexano declarado en el JSON (`hexane`), papel y precio.
- **Efecto / Nota:** ninguna de las dos corrientes declara puerto de salida en el JSON, y `_sep_liquid_liquid` (`flowsheet_solver.py`) asigna la fase pesada a la primera. Se parece a los BUG 1 y 2 de `BUGS_ENCONTRADOS_EJEMPLOS.md` (salidas asignadas por orden), en otro equipo. Al declarar los puertos en memoria, el ingreso pasa a 47,77 M USD/a y el VPN de −0,36 a +198,9 M USD. Ese VPN tampoco es representativo: la alimentación vale 0 USD/t y falta el costo del solvente.
  - **Difieren** solo en apariencia: #206 G3-03 dice que el `main_component` de S-hexano es `hexane` y la salida de #208 G2-04 muestra `water`. Lo primero es lo declarado en el JSON; lo segundo, lo que deja el solver después de resolver.
Reproducción de #208 G2-04, con el preludio 8.2:

```python
fs, B, s = L("solvent_rec")
for n in ("S-hexano", "S-agua"): print(n, s[n].role, round(s[n].mass_flow,1), "t/a", {k: round(v,4) for k, v in s[n].composition.items()}, "USD/t", s[n].price_usd_per_tm, "main =", s[n].main_component)
print("ingresos", se._economics(fs, None)["opex_usd_yr"]["revenue"])
```

Salida en `main` `f47d5c8`:

```text
S-hexano product 1746.0 t/a {'water': 1.0} USD/t 820.0 main = water
S-agua waste 58254.0 t/a {'hexane': 0.9991, 'water': 0.0009} USD/t 0.0 main = hexane
ingresos 1431720.0
```

Reproducción de #206 G3-03, con el preludio 6.3:

```python
d = L("solvent_rec"); r, x = R(d); print(x)
for n in ("S-hexano", "S-agua"):
    s = st(r, n); print(n, s["role"], round(s["mass_flow"]), "t/a", {c: round(w, 4) for c, w in s["composition"].items()}, S(d, n)["price_usd_per_tm"], "USD/t", "puerto:", repr(S(d, n).get("src_port")))
```

Salida en `main` `f47d5c8`:

```text
{'ISBL': 1.23, 'ingresos': 1.43, 'materias': 0.0, 'CUT': 0.114, 'VPN': -0.36, 'v': 'INVIABLE'}
S-hexano product 1746 t/a {'water': 1.0} 820.0 USD/t puerto: ''
S-agua waste 58254 t/a {'hexane': 0.9991, 'water': 0.0009} 0.0 USD/t puerto: ''
```

### QUI-06 · `dist_eth_az` llega casi al azeótropo sin reflujo ni rehervidor
- **Gravedad:** alta (#208 G2-06 alta; #206 G2-04 alta)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige. #234 toca el caso y lo agrava: quita de `opex_extras` el vapor MP del rehervidor (60 000 USD/a) y el agua del condensador (4 000), y como el calor de T-101 no se cobra, el ejemplo se queda sin costo de rehervidor
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #223.
- **Ejemplos:** `dist_eth_az`
- **Dónde:** T-101, E-102 (condensador), E-103 (`kettle reboiler`) y S-vap-tope.
- **Actual:** todo el vapor de tope (1 242 t/a) sale como destilado: R ≈ 0. E-102 retira 40,5 kW, lo justo para condensar y enfriar el producto. E-103, de tipo rehervidor, tiene duty −63,9 kW: enfría el fondo de 100 a 45 °C y se cobra con agua de enfriamiento. T-101 recibe 52,9 kW netos, que no se cobran.
- **Esperado:** para pasar de 12 a 95,6 % en masa hace falta R_min ≈ 3,43. El condensador necesita al menos 159 kW con R_min y unos 188 kW con 1,2·R_min; el calor de T-101 subiría de 53 a unos 176 kW con R_min.
- **Fuente:** pinch tangente (x ≈ 0,84) sobre el equilibrio NRTL del repo y calores latentes de CoolProp, con caudal molar constante y alimentación en su punto de burbuja (entra a 85 °C, algo subenfriada). Orden de magnitud: 3,88 MJ por litro de etanol en una planta pequeña con cerveza de 7–13 % [F8.2-2], unos 185 kW a este caudal.
- **Efecto / Nota:** las composiciones están fijadas a mano y nada detecta la falta de reflujo. `opex_extras` declara 5 000 t/a de vapor MP para el rehervidor, del orden de 300 kW, y agua para el condensador. Por eso el OPEX no hereda el error, pero el balance, el duty y el tamaño y costo de E-102 sí. El producto (x = 0,895 molar) queda a dos puntos del azeótropo del NRTL del repo (0,914, a 78,2 °C). El 95,6 % en masa coincide, además, con el azeótropo medido (QUI-04).
  - **Difieren:** los 159–160 kW de #206 y los 188 kW de #208 usan el mismo R_min. El primero es el mínimo, sin subenfriar el destilado; el segundo toma 1,2·R_min e incluye enfriarlo hasta 40 °C. Son compatibles.
Reproducción de #208 G2-06, con el preludio 8.2:

```python
import nrtl, numpy as np, CoolProp.CoolProp as CP
fs, B, s = L("dist_eth_az"); D = s["S-distillate"].mass_flow/T_A
h = lambda f, T, Q: CP.PropsSI("H", "T", T+273.15, "Q", Q, f)/1e3
lat = .956*(h("Ethanol",78,1)-h("Ethanol",78,0))+.044*(h("Water",78,1)-h("Water",78,0))
sub = D*(.956*(h("Ethanol",78,0)-h("Ethanol",40,0))+.044*(h("Water",78,0)-h("Water",40,0)))
print("E-102 actual", B["E-102"].duty, "| condensar solo D y subenfriar", -(D*lat+sub), "=> R =", (-B["E-102"].duty-sub)/(D*lat)-1)
x = lambda w: w/46.069/(w/46.069+(1-w)/18.015); xF, xD = x(.12), x(.956); Rm = 0
for z in np.linspace(xF, xD-.002, 400):
    y = nrtl.bubble_point(["ethanol","water"], [z, 1-z], 1.013)[1][0]
    if y < xD: Rm = max(Rm, (xD-y)/(y-z))
print("Rmin (NRTL, tangente)", Rm, "| condensador a 1,2 Rmin [kW]", D*lat*(1.2*Rm+1)+sub)
print("referencia SDSU 3,88 MJ/L etanol [kW]", D*.956/.789*3880)
```

Salida en `main` `f47d5c8`:

```text
E-102 actual -40.52498803076712 | condensar solo D y subenfriar -40.216523611500065 => R = 0.008563087208040443
Rmin (NRTL, tangente) 3.4284753656744402 | condensador a 1,2 Rmin [kW] 188.41952147206086
referencia SDSU 3,88 MJ/L etanol [kW] 185.15165720436826
```

Reproducción de #206 G2-04:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import nrtl, numpy as np
from CoolProp.CoolProp import PropsSI
fs, B, S = run("dist_eth_az"); print({n: round(b.duty, 1) for n, b in B.items()}, "tope", S["S-vap-tope"].mass_flow, "destilado", S["S-distillate"].mass_flow)
N = ["ethanol", "water"]; x = lambda w: w/46.069/(w/46.069+(1-w)/18.015); xF, xD = x(.12), x(.956)
az = nrtl.find_azeotrope(N, 1.013)
m, xp = max(((xD-nrtl.bubble_point(N, [z, 1-z], 1.013)[1][0])/(xD-z), z) for z in np.linspace(xF, xD-.003, 250))
R = m/(1-m); D = 1242e6/(xD*46.069+(1-xD)*18.015)/31.536e6
L = sum(f*(PropsSI("Hmolar","T",351.3,"Q",1,s)-PropsSI("Hmolar","T",351.3,"Q",0,s))/1000 for s, f in (("Ethanol", xD), ("Water", 1-xD)))
print(f"xD {xD:.3f}, azeotropo {az['x_az']:.3f}, pinch x {xp:.2f}, Rmin {R:.2f}, latente {L:.1f} kJ/mol")
print(f"condensador minimo {(R+1)*D*L:.0f} kW; T-101 con Rmin {B['T-101'].duty+R*D*L:.0f} kW")
```

Salida en `main` `f47d5c8`:

```text
{'P-101': 0.0, 'E-101': 67.4, 'T-101': 52.9, 'E-102': -40.5, 'E-103': -63.9} tope 1242 destilado 1242
xD 0.895, azeotropo 0.914, pinch x 0.84, Rmin 3.43, latente 39.4 kJ/mol
condensador minimo 159 kW; T-101 con Rmin 176 kW
```

### QUI-07 · En `hda_full` la caldera de recuperación E-102 cede 72 kW donde hay 5,4 MW
- **Gravedad:** alta (#208 G3-05 alta; #206 G3-06 alta)
- **Estado en main:** cambió: el defecto sigue igual; el VPN es hoy −0,87 M USD (antes −0,53)
- **PR abierto:** #226 lo corrige: infiere la fase de S-5-hot y reparte los no condensables. E-102 pasa a −5 448,5 kW, V-101 a +98,4 kW y el VPN a +7,26 M USD, VIABLE. #220, #224, #230 y #232 cambian la cifra del VPN sin corregir la causa: −8,48, −0,81, −37,45 y −1,42 M USD
- **Ejemplos:** `hda_full`
- **Dónde:** S-5-hot, S-5, E-102 (caldera de recuperación), E-102T y V-101.
- **Actual:** E-102 enfría 180 131 t/a (5,71 kg/s) de 503,7 a 200 °C con −71,8 kW y genera 961 t/a de vapor MP (24 026 USD/a). V-101, un separador, carga −5 242 kW que no se cobran.
- **Esperado:** −5 449 kW con la entalpía del repo y la corriente en fase vapor; −5 404 kW sumando Cp de gas ideal de CoolProp. Con ese duty salen unas 73 000 t/a de vapor MP (1,82 M USD/a).
- **Fuente:** entalpías del propio motor, Cp y Psat de CoolProp. S-5-hot es vapor: a 28,5 bar las presiones parciales del tolueno (1,2 bar) y del benceno (2,5 bar) están muy por debajo de sus Psat a 200 °C (7,5 y 14,4 bar), y Σ(p/Psat) = 0,33, menor que 1.
- **Efecto / Nota:** hay dos causas. S-5-hot tiene `phase=""` y se evalúa como líquido (1 578 kJ/kg), con H₂ y CH₄ incluidos; es la misma causa de QUI-13. Además S-5 declara 8,8 % de vapor cuando V-101 separa 48,8 % de gas en masa. Al corregir solo S-5-hot, el VPN pasa de −0,87 a +7,64 M USD y el veredicto a VIABLE (al auditar, de −0,53 a +7,97). Ese VPN es orientativo: con un solo cambio E-102T queda en +2 000 kW, así que las dos corrientes se corrigen juntas. El cambio de veredicto depende también de otros PR: la misma corrección deja el VPN en +0,02 M USD con #220 y en −25,31 M USD con #230, que sigue INVIABLE. `D1_ENTALPIA_RESIDUAL.md` anota que S-5-hot se evalúa como líquido, sin tratarlo como error; el PR #194 menciona el síntoma de E-102 y el #197 corrigió S-9 y S-10, no estas corrientes.
Reproducción de #208 G3-05, con el preludio 8.3:

```python
import copy, CoolProp.CoolProp as CP
fs, s, b = L("hda_full"); x = s["S-5-hot"]; print(repr(x.phase), se.resolved_vapor_fraction(x), b["E-102"].duty, U(fs)["E-102"])
v = copy.copy(x); v.phase = "vapor"; v.vapor_fraction = 1.0
print("repo, vapor:", se.stream_enthalpy_kW(v) - se.stream_enthalpy_kW(s["S-4b"]))
T = s["S-4b"].temperature; m = x.mass_flow/8760/3.6; q = 0
for c in ("toluene", "benzene", "hydrogen", "methane"):
    q += m*x.composition[c]*sum(CP.PropsSI("CP0MASS", "T", 473.15+(T-200)*(i+.5)/200, "P", 1e5, c.capitalize()) for i in range(200))/200*(T-200)/1000
print("CoolProp gas ideal:", -q); print("vapor en V-101:", s["S-gas-recic"].mass_flow/s["S-5"].mass_flow, "declarado", s["S-5"].vapor_fraction)
```

Salida en `main` `f47d5c8`:

```text
'' 0.0 -71.77028549300485 ('bfw_to_steam_MP', 961.0, -24026)
repo, vapor: -5448.53819114409
CoolProp gas ideal: -5404.327480597674
vapor en V-101: 0.48779970380268517 declarado 0.088
```

Reproducción de #206 G3-06, con el preludio 6.3:

```python
d = L("hda_full"); r, x = R(d); print(x); print(bl(r, "E-102", "E-102T", "V-101"), "fase:", repr(st(r, "S-5-hot")["phase"]), "servicios", ut(r, "E-102", "E-102T", "V-101"))
MW = dict(toluene=92.14, benzene=78.11, hydrogen=2.016, methane=16.04); c = st(r, "S-5-hot")["composition"]
n = {k: c[k]/MW[k] for k in MW}; t = sum(n.values())
print("suma p/Psat a 200 C:", round(sum(n[k]/t*28.5e5/P("P","T",473.15,"Q",0,k) for k in ("toluene", "benzene")), 2))
print("gas en V-101:", round(st(r, "S-gas-recic")["mass_flow"]/st(r, "S-5")["mass_flow"], 3), " declarado en S-5:", S(d, "S-5")["vapor_fraction"])
S(d, "S-5-hot").update(phase="vapor", phase_locked=True, vapor_fraction=1.0)
r, x = R(d); print("S-5-hot vapor", x, bl(r, "E-102", "E-102T", "V-101"), ut(r, "E-102"))
```

Salida en `main` `f47d5c8`:

```text
{'ISBL': 28.83, 'ingresos': 66.59, 'materias': 49.81, 'CUT': 1.873, 'VPN': -0.87, 'v': 'INVIABLE'}
{'E-102': -71.8, 'V-101': -5241.8, 'E-102T': -3376.4} fase: '' servicios [('E-102', 'bfw_to_steam_MP', 961, -24026), ('E-102T', 'cooling_water', 1690150, 507045)]
suma p/Psat a 200 C: 0.33
gas en V-101: 0.488  declarado en S-5: 0.088
S-5-hot vapor {'ISBL': 28.83, 'ingresos': 66.59, 'materias': 49.81, 'CUT': -0.009, 'VPN': 7.64, 'v': 'VIABLE'} {'E-102': -5448.5, 'V-101': -5241.8, 'E-102T': 2000.3} [('E-102', 'bfw_to_steam_MP', 72959, -1823975)]
```

### QUI-08 · El ciclón de `cyclone` pierde 73 kW: recibe gas a 71 °C y lo entrega a 25 °C sin duty
- **Gravedad:** alta (#208 G5-01 alta; #206 G1-08 media). Se mantiene alta: el ejemplo solo tiene dos equipos de proceso y se pierde casi todo el trabajo de uno en el otro
- **Estado en main:** vigente
- **PR abierto:** #225 lo corrige: las dos salidas quedan a la temperatura de entrada y ΔH = 0. Como también respeta los 180 °C de la alimentación, esa temperatura es 247,1 °C
- **Ejemplos:** `cyclone`
- **Dónde:** CY-101, S-fg-c, S-cleangas y S-dust.
- **Actual:** el gas entra al ciclón a 71,1 °C y sale a 25,0 °C con `duty` = 0. Desaparecen 73,3 kW, casi todo el trabajo de CP-101 (77 kW).
- **Esperado:** en un ciclón adiabático las salidas conservan la entalpía de la entrada (ΔH = 0): salen a la temperatura de entrada, 71,1 °C con la alimentación que hoy usa el solver.
- **Fuente:** primera ley.
- **Efecto / Nota:** el solver lo avisa como `[W-ENERGY-BLOCK]` (−54 %), pero el estado global sigue en `ok`. La temperatura de la alimentación tiene su propio error (QUI-15) y corregirla no arregla este: con S-fluegas fijada a 180 °C, el ciclón recibe gas a 247,1 °C y sus salidas siguen a 25 °C.
Reproducción de #208 G5-01:

```python
import examples_registry as er, flowsheet_solver as fsv, stream_enthalpy as se
fs = er.load_example("cyclone"); r = fsv.solve(fs)
S = {s.name: s for s in fs.streams.values()}
for s in S.values(): print(s.name, round(s.temperature, 2), "C")
h = se.stream_enthalpy_kW
print("dH CY-101 =", round(h(S["S-cleangas"]) + h(S["S-dust"]) - h(S["S-fg-c"]), 2), "kW;", r.overall_status)
```

Salida en `main` `f47d5c8`:

```text
S-fluegas 25.0 C
S-fg-c 71.14 C
S-cleangas 25.0 C
S-dust 25.0 C
dH CY-101 = -73.3 kW; ok
```

Reproducción de #206 G1-08:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import json
print({s['name']:s['temperature'] for s in json.load(open('data/examples/cyclone.json'))['streams'].values()})
print({s['name']:s['temperature'] for s in json.load(open('data/examples/decanter.json'))['streams'].values()})
for k in ('cyclone','decanter'):
    s,b,fs=caso(k); print(k,{n:round(t.temperature,1) for n,t in s.items()})
fs=r.load_example('cyclone'); R=f.solve(fs); print(R.overall_status,[m for m in R.awareness_warnings if 'ENERGY' in m])
```

Salida en `main` `f47d5c8`:

```text
{'S-fluegas': 180, 'S-fg-c': 185, 'S-cleangas': 185, 'S-dust': 185}
{'S-mix': 40, 'S-mix-p': 40, 'S-water': 40, 'S-oil': 40}
cyclone {'S-fluegas': 25.0, 'S-fg-c': 71.1, 'S-cleangas': 25.0, 'S-dust': 25.0}
decanter {'S-mix': 25.0, 'S-mix-p': 25.0, 'S-water': 25.0, 'S-oil': 25.0}
ok ['[W-ENERGY-BLOCK] CY-101: cierre de energía resid=-73 kW (escala 135, -54%) — Ts de corrientes no cierran el balance']
```

### QUI-09 · El reactor de `ldpe`, que es exotérmico, consume vapor
- **Gravedad:** alta (#208 G5-02 alta; #206 G5-01 alta)
- **Estado en main:** vigente
- **PR abierto:** #226 lo corrige: el etileno sobre su temperatura crítica pasa a evaluarse como gas y quedan R-101 = −19,7 kW y V-101 = −6,8 kW
- **Ejemplos:** `ldpe`
- **Dónde:** R-101 y V-101; S-mix y S-polymer-letdown.
- **Actual:** R-101 = +32,6 kW, servido con 632 t/a de vapor HP (17 688 USD/a antes del factor de integración). V-101 = −59,0 kW.
- **Esperado:** hay que enfriar el reactor. Con el etileno como gas, el mismo motor da −19,7 kW en R-101 y −6,8 kW en V-101; con entalpías de CoolProp a 2 000 bar salen unos −21 y −6 kW.
- **Fuente:** cálculo con CoolProp y primera ley. La polimerización libera unos 94 kJ/mol [F8.5-1], casi el valor que ya usa R027 (−93). La ecuación del etileno en CoolProp vale hasta 3 000 bar y 450 K (177 °C): a 200–250 °C se extrapola y los kW son indicativos. El signo no depende de eso: para anular el duty, el etileno necesitaría un Cp medio de unos 12 kJ/(kg·K) entre 150 y 250 °C.
- **Efecto / Nota:** S-mix se declara `two_phase` con fracción de vapor 0, así que el etileno (Tc = 9,2 °C) recibe el Cp de líquido extrapolado hasta 250 °C: 2 794 kJ/kg, contra 118 kJ/kg del mismo etileno a 150 °C. El gas del motor da 441 kJ/kg y CoolProp a 2 000 bar, 412. `docs/D1_ENTALPIA_RESIDUAL.md` §5 registra el +32,56 y lo atribuye a que PR es indicativa a 2 000 bar, sin notar el signo.
  - **Difieren:** en R-101, −19,7 kW (gas del motor) contra −21,3 (CoolProp): son dos modelos de entalpía y coinciden en el signo y el orden. Calentar el etileno de 150 a 250 °C cuesta 262 kJ/kg según CoolProp; los 412 kJ/kg de #208 parten de 25 °C y 1 atm. En la temperatura crítica, #208 escribe 9,9 °C y #206, 9,2 °C: CoolProp da 9,2 °C.
Reproducción de #208 G5-02:

```python
import examples_registry as er, flowsheet_solver as fsv, stream_enthalpy as se
for fase in ("two_phase", "gas"):
    fs = er.load_example("ldpe")
    for s in fs.streams.values():
        if s.name in ("S-mix", "S-polymer-letdown"): s.phase = fase
    fsv.solve(fs)
    print(fase, {b.name: round(b.duty, 1) for b in fs.blocks.values() if b.name in ("R-101", "V-101")})
print([round(se.specific_enthalpy_kJ_kg({"ethylene": 1.0}, 250.0, f)) for f in ("liquid", "gas")])
from CoolProp.CoolProp import PropsSI as P
print(round((P("H","T",523.15,"P",2e8,"Ethylene") - P("H","T",298.15,"P",101325,"Ethylene"))/1e3), "kJ/kg CoolProp")
```

Salida en `main` `f47d5c8`:

```text
two_phase {'R-101': 32.6, 'V-101': -59.0}
gas {'R-101': -19.7, 'V-101': -6.8}
[2794, 441]
412 kJ/kg CoolProp
```

Reproducción de #206 G5-01:

```python
import examples_registry as er, flowsheet_solver as fz, CoolProp.CoolProp as CP
from copy import copy
fs=er.load_example('ldpe'); fz.solve(fs)
B={b.name:b for b in fs.blocks.values()}; S={s.name:s for s in fs.streams.values()}
print('motor kW: R-101 %.1f  V-101 %.1f'%(B['R-101'].duty,B['V-101'].duty))
for n in ('S-eth-reactor-feed','S-mix'):
    p=copy(S[n]); f=p.composition['ethylene']; p.composition={'ethylene':1.0}; p.main_component='ethylene'
    print(n,p.temperature,'C  h etileno motor %.0f kJ/kg'%(fz._stream_enthalpy_kW(p)*31536/p.mass_flow))
h=lambda t,p:CP.PropsSI('H','T',t+273.15,'P',p*1e5,'Ethylene')/1e3
print('CoolProp h(250)-h(150) a 2000 bar: %.0f kJ/kg'%(h(250,2000)-h(150,2000)))
m=1e6/31536e3; q=m*B['R-101'].heat_of_reaction
HPE=610.3   # h del PE a 250 C segun el motor
print('R-101 corregido %.1f kW'%(.7*m*(h(250,2000)-h(150,2000))+.3*m*(h(25,1.013)+HPE-h(150,2000))+q))
print('V-101 corregido %.1f kW'%(.7*m*(h(200,200)-h(250,2000))+.3*m*(461.6-HPE)))
```

Salida en `main` `f47d5c8`:

```text
motor kW: R-101 32.6  V-101 -59.0
S-eth-reactor-feed 150 C  h etileno motor 118 kJ/kg
S-mix 250 C  h etileno motor 2794 kJ/kg
CoolProp h(250)-h(150) a 2000 bar: 262 kJ/kg
R-101 corregido -21.3 kW
V-101 corregido -6.1 kW
```

### QUI-10 · En `urea` el NH₃ y el CO₂ supercríticos se evalúan como líquidos y falsean el calor del reactor
- **Gravedad:** alta (#208 G5-03 alta; #206 G5-02 alta)
- **Estado en main:** vigente
- **PR abierto:** #226 lo corrige en parte: el CO₂ pasa de 3 208 a 362 kJ/kg, pero el NH₃ pasa de 743 a 1 880 (CoolProp: 1 245), y quedan R-101 = +22,6, E-R101 = −28,8 y V-101 = +16,0 kW. #232 lo corrige en parte: R-101 deja el vapor LP y toma HP (1 066 t/a, 29 861 USD/a), con el mismo duty
- **Ejemplos:** `urea`
- **Dónde:** R-101, E-R101 y V-101; S-rxn (185 °C, 150 bar).
- **Actual:** R-101 = +55,0 kW (874 t/a de vapor LP, 17 487 USD/a antes de integración), E-R101 = −45,8 kW y V-101 = +0,8 kW. Entre 185 y 100 °C la corriente cede 630 kJ/kg: un Cp medio de 7,4 kJ/(kg·K), por encima del agua líquida.
- **Esperado:** R-101 ≈ +14 kW, E-R101 ≈ −21 kW y V-101 ≈ +14 kW. Si se corrige además el calor de R031 (QUI-28), R-101 queda cerca de +4 kW: casi autotérmico.
- **Fuente:** CoolProp con componentes puros, sin calor de mezcla ni carbamato, y primera ley con las entalpías de urea y agua del motor. A 150 bar, el CO₂ gana 347 kJ/kg entre 25 y 185 °C, no 3 208; el NH₃ va al revés, 1 245 y no 743. En la práctica, cuando el carbamato y la urea se forman en el mismo recipiente, suele sobrar calor [F8.5-2].
- **Efecto / Nota:** S-rxn está sobre el punto crítico del CO₂ (31,0 °C) y del NH₃ (132,4 °C), y el motor extrapola el Cp de líquido. Solo el CO₂ agrega unos 47 kW a R-101. Además, el vapor LP del repo (5 barg) condensa a 159 °C y no puede calentar un reactor a 185 °C: el servicio se elige con la temperatura media entre entrada y salida (105 °C). La nota del ejemplo dice que no modela el carbamato y ROADMAP §8 pregunta si extender la entalpía residual al líquido; aquí la falla es previa.
Reproducción de #208 G5-03:

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx, stream_enthalpy as se
from CoolProp.CoolProp import PropsSI as P
fs = er.load_example("urea"); fsv.solve(fs)
print({b.name: round(b.duty, 1) for b in fs.blocks.values() if b.name in ("R-101", "E-R101")})
print([u for u in fx.compute_utilities_from_duties(fs)[1] if u[0] == "R-101"])
S = {s.name: s for s in fs.streams.values()}; a = S["S-rxn"]; kgs = a.mass_flow*1000/31536000
dh = (se.stream_enthalpy_kW(a) - se.stream_enthalpy_kW(S["S-urea-cooled"]))/kgs
print("Cp medio", round(dh/85, 2), "kJ/kgK"); corr = 0
for esp, cp in (("co2", "CO2"), ("ammonia", "Ammonia")):
    mod = se.specific_enthalpy_kJ_kg({esp: 1.0}, 185.0, "liquid")
    ref = (P("H","T",458.15,"P",150e5,cp) - P("H","T",298.15,"P",150e5,cp))/1e3
    corr += a.composition[esp]*(ref - mod)*kgs; print(esp, round(mod), "modelo;", round(ref), "CoolProp")
print("R-101 corregido", round([b.duty for b in fs.blocks.values() if b.name == "R-101"][0] + corr, 1), "kW")
print("Tsat 6,013 bar:", round(P("T","P",6.013e5,"Q",0,"Water") - 273.15, 1), "C")
```

Salida en `main` `f47d5c8`:

```text
{'R-101': 55.0, 'E-R101': -45.8}
[('R-101', 'steam_LP', 'tm', 874.3563211154477, 17487.126422308953)]
Cp medio 7.41 kJ/kgK
co2 3208 modelo; 347 CoolProp
ammonia 743 modelo; 1245 CoolProp
R-101 corregido 14.4 kW
Tsat 6,013 bar: 158.9 C
```

Reproducción de #206 G5-02:

```python
import examples_registry as er, flowsheet_solver as fz, CoolProp.CoolProp as CP
from copy import copy
fs=er.load_example('urea'); fz.solve(fs)
B={b.name:b for b in fs.blocks.values()}; S={s.name:s for s in fs.streams.values()}
print('motor kW:',{n:round(B[n].duty,1) for n in ('R-101','E-R101','V-101')})
def hm(n,c):
    p=copy(S[n]); p.composition={c:1.0}; p.main_component=c
    return fz._stream_enthalpy_kW(p)*31536/p.mass_flow
H=lambda f,t,p:CP.PropsSI('H','T',t+273.15,'P',p*1e5,f)/1e3
x=S['S-rxn'].composition; m=S['S-rxn'].mass_flow/31536
for c,f in (('co2','CO2'),('ammonia','Ammonia')):
    print(c,'h(185 C)-h(25 C): motor %.0f  CoolProp %.0f kJ/kg'%(hm('S-rxn',c),H(f,185,150)-H(f,25,150)))
gas=lambda t,p,t0,p0: sum(m*x[c]*(H(f,t,p)-H(f,t0,p0)) for c,f in (('co2','CO2'),('ammonia','Ammonia')))
sol=lambda n: sum(m*x[c]*hm(n,c) for c in ('urea','water'))
q=m*B['R-101'].heat_of_reaction
print('corregido kW: R-101 %.1f  E-R101 %.1f  V-101 %.1f'%(gas(185,150,25,150)+sol('S-rxn')+q,
      gas(100,150,185,150)+sol('S-urea-cooled')-sol('S-rxn'), gas(100,20,100,150)))
```

Salida en `main` `f47d5c8`:

```text
motor kW: {'R-101': 55.0, 'E-R101': -45.8, 'V-101': 0.8}
co2 h(185 C)-h(25 C): motor 3208  CoolProp 347 kJ/kg
ammonia h(185 C)-h(25 C): motor 743  CoolProp 1245 kJ/kg
corregido kW: R-101 14.4  E-R101 -21.3  V-101 13.7
```

### QUI-11 · El convertidor de `sulfuric` supera la conversión de equilibrio
- **Gravedad:** alta (#208 G5-04 alta; #206 G5-03 alta)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `sulfuric`
- **Dónde:** R-101, S-1 y S-conv.
- **Actual:** conversión de SO₂ de 94,4 % en un solo paso, con salida a 500 °C y 1,2 bar. El gas trae 29,7 % molar de SO₂ y O₂/SO₂ = 0,497, bajo el 0,5 estequiométrico. S-1 entra a 80 °C, sin precalentador.
- **Esperado:** como máximo 89,3–89,4 % a 500 °C con esa alimentación. La K que ya trae R006 da 89,5 %. El cociente de reacción de la salida, 27 300 bar⁻¹, es ocho veces Kp (3 420 bar⁻¹). Para sostener 94,4 % en un paso hay que salir cerca de 450 °C.
- **Fuente:** dos cálculos independientes: ΔHf, S° y Cp de `chemicals`/`thermo` (89,4 %) y Shomate de NIST WebBook para SO₂, SO₃ y O₂ (89,3 %). La ficha de R006 del repo pone entrada cerca de 680 K (407 °C), cuatro lechos con enfriamiento intermedio y conversión global sobre 99,7 %.
- **Efecto / Nota:** el modo `stoich` impone la conversión sin compararla con el equilibrio. `_model_notes` declara la absorción y la separación, no esto; `AUDITORIA_HARDCODEO_2026.md` conectó R006 con conversión fija.
Reproducción de #208 G5-04:

```python
import math, examples_registry as er, flowsheet_solver as fsv, reactions_db as rdb
from thermo import Chemical
from chemicals import Hfg, S0g, CAS_from_any as cas
def Kp(st, T):
    H = S = 0
    for n, nu in st.items():
        g = Chemical(n, T=400).HeatCapacityGas
        H += nu*(Hfg(cas(n)) + g.T_dependent_property_integral(298.15, T))
        S += nu*(S0g(cas(n)) + g.T_dependent_property_integral_over_T(298.15, T))
    return math.exp(-(H - T*S)/8.314/T)
fs = er.load_example("sulfuric"); fsv.solve(fs); S = {s.name: s for s in fs.streams.values()}
MW = {"so2": 64.066, "oxygen": 31.998, "nitrogen": 28.013}
a, b = S["S-1"], S["S-conv"]; n = {k: a.composition[k]*a.mass_flow/MW[k] for k in MW}
x = 1 - b.composition["so2"]*b.mass_flow/MW["so2"]/n["so2"]
def Q(x):
    o = n["oxygen"] - n["so2"]*x/2; t = n["so2"]*(1 - x) + n["so2"]*x + o + n["nitrogen"]
    return (x/(1 - x))**2/(o/t*b.pressure_bar)
def xeq(K):
    lo, hi = 0.0, 0.99
    for _ in range(100):
        m = (lo + hi)/2; lo, hi = (m, hi) if Q(m) < K else (lo, m)
    return lo
K = Kp({"sulfur dioxide": -2, "oxygen": -1, "sulfur trioxide": 2}, 773.15)
print("x =", round(x, 4), " Q =", round(Q(x)), " Kp =", round(K), " x_eq =", round(xeq(K), 4),
      " x_eq con K de R006 =", round(xeq(rdb.get("R006").keq_vant_hoff(773.15)), 4), " O2/SO2 =", round(n["oxygen"]/n["so2"], 3))
```

Salida en `main` `f47d5c8`:

```text
x = 0.9438  Q = 27328  Kp = 3417  x_eq = 0.8935  x_eq con K de R006 = 0.8946  O2/SO2 = 0.497
```

Reproducción de #206 G5-03:

```python
import math, examples_registry as er, flowsheet_solver as fz, reactions_db as rdb
fs=er.load_example('sulfuric'); fz.solve(fs); S={s.name:s for s in fs.streams.values()}
a,b=S['S-1'],S['S-conv']; x=a.composition
n={'so2':x['so2']/64.064,'oxygen':x['oxygen']/31.999,'nitrogen':x['nitrogen']/28.013}; t=sum(n.values())
print('S-1 %.0f C, SO2 %.1f %% mol, O2/SO2 %.3f'%(a.temperature,100*n['so2']/t,n['oxygen']/n['so2']))
print('conversion %.1f %% a %.0f C'%(100*(1-b.composition['so2']/x['so2']),b.temperature))
def G(c,H0,T):                       # Shomate NIST (Chase 1998)
    A,B,C,D,E,F,g,H=c; u=T/1000
    h=A*u+B*u*u/2+C*u**3/3+D*u**4/4-E/u+F-H
    s=A*math.log(u)+B*u+C*u*u/2+D*u**3/3-E/(2*u*u)+g
    return H0+h-T*s/1000
so2=(21.43049,74.35094,-57.75217,16.35534,.086731,-305.7688,254.8872,-296.8422)
so3=(24.02503,119.4607,-94.38686,26.96237,-.117517,-407.8526,253.5186,-395.7654)
o2=(30.03235,8.772972,-3.988133,.788313,-.741599,-11.32468,236.1663,0.)
def xeq(T,P=1.2):
    K=math.exp(-1000*(G(so3,-395.77,T)-G(so2,-296.84,T)-.5*G(o2,0,T))/8.314462/T)
    lo,hi=0,.99
    for _ in range(80):
        z=(lo+hi)/2; e=n['so2']*z; N=t-e/2
        if e/(n['so2']-e)/math.sqrt((n['oxygen']-e/2)/N*P)>K: hi=z
        else: lo=z
    return lo
print('equilibrio NIST:',{T:round(100*xeq(T+273.15),1) for T in (450,500)},'%')
o=rdb.solve_equilibrium_reactor_from_composition(rxn_ids=['R006'],inlet_composition=x,inlet_mass_kg_s=a.mass_flow/31536,T_K=773.15,P_bar=1.2)
print('equilibrio del repo a 500 C: %.1f %%'%(100*(1-o['outlet_composition']['so2']/x['so2'])))
print([l.strip() for l in rdb.get('R006').comments.replace('. ','.\n').split('\n') if 'lechos' in l])
```

Salida en `main` `f47d5c8`:

```text
S-1 80 C, SO2 29.7 % mol, O2/SO2 0.497
conversion 94.4 % a 500 C
equilibrio NIST: {450: 94.4, 500: 89.3} %
equilibrio del repo a 500 C: 89.5 %
['Industrial: 4 lechos catalíticos V2O5/K2SO4 con enfriamiento entre etapas, T entrada ~680 K, T salida ~880 K.']
```

### QUI-12 · «Líquido» a 180 °C en `acetic` que sería todo vapor
- **Gravedad:** alta (#208 G5-08 alta; #206 G5-05 alta)
- **Estado en main:** vigente
- **PR abierto:** #226 cambia la cifra: E-101 baja de 12,2 a 10,1 kW y M-101 de 8,9 a 5,8 kW porque el CO se evalúa como gas, pero S-2 sigue declarada líquida
- **Ejemplos:** `acetic`
- **Dónde:** S-1, S-2, S-3 y E-101.
- **Actual:** S-2 (180 °C, 35 bar, 49,8 % molar de CO y 50,2 % de metanol) está declarada `liquid`. S-1, su entrada a E-101, está a la misma presión y a 111 °C como `two_phase`: calentarla la haría condensar. E-101 = 12,2 kW.
- **Esperado:** S-2 en fase gas. Llevar el metanol a ese estado pide unos 26 kW más que los contados entre M-101 y E-101. S-3, también declarada líquida, da 3,8 % de vapor. La alternativa real es alimentar metanol líquido y CO por separado.
- **Fuente:** flash Peng-Robinson con `thermo` (vapor al 100 %) y, aparte, CoolProp con Dalton: la presión parcial del metanol sería 17,6 bar aun con todo evaporado, por debajo de su saturación a 180 °C, 27,2 bar.
- **Efecto / Nota:** el auditor del solver solo emite un `info`: «verificación de fase no confiable» (fuera del rango de Antoine). No está en la tabla de `D3_EJEMPLOS_WARNING.md` ni en el PR #197.
Reproducción de #208 G5-08:

```python
import examples_registry as er, flowsheet_solver as fsv
from thermo import ChemicalConstantsPackage as CP, PRMIX, CEOSGas, CEOSLiquid, FlashVL
fs = er.load_example("acetic"); fsv.solve(fs); S = {s.name: s for s in fs.streams.values()}
N = {"co": "carbon monoxide", "methanol": "methanol", "acetic_acid": "acetic acid"}
for k in ("S-2", "S-3"):
    s = S[k]; ids = list(s.composition); C, p = CP.from_IDs([N[i] for i in ids])
    z = [s.composition[i]/m for i, m in zip(ids, C.MWs)]; t = sum(z); z = [v/t for v in z]
    kw = dict(eos_kwargs=dict(Tcs=C.Tcs, Pcs=C.Pcs, omegas=C.omegas), HeatCapacityGases=p.HeatCapacityGases)
    f = FlashVL(C, p, liquid=CEOSLiquid(PRMIX, **kw), gas=CEOSGas(PRMIX, **kw))
    r = f.flash(T=s.temperature + 273.15, P=s.pressure_bar*1e5, zs=z)
    print(k, "declarada", s.phase, "-> PR:", r.phase, "V/F =", round(r.VF, 3), dict(zip(ids, [round(v, 3) for v in z])))
```

Salida en `main` `f47d5c8`:

```text
S-2 declarada liquid -> PR: V V/F = 1.0 {'co': 0.498, 'methanol': 0.502}
S-3 declarada liquid -> PR: VL V/F = 0.038 {'co': 0.047, 'methanol': 0.055, 'acetic_acid': 0.897}
```

Reproducción de #206 G5-05:

```python
import examples_registry as er, flowsheet_solver as fz, CoolProp.CoolProp as CP
from copy import copy
fs=er.load_example('acetic'); fz.solve(fs); S={s.name:s for s in fs.streams.values()}
for n in ('S-1','S-2'): s=S[n]; print(n,round(s.temperature,1),'C',s.pressure_bar,'bar',s.phase)
s=S['S-2']; c=s.composition; nm,nc=c['methanol']/32.042,c['co']/28.010; y=nm/(nm+nc)
print('y metanol %.3f  p parcial %.1f bar  Psat(180 C) %.1f bar'%(y,y*35,CP.PropsSI('P','T',453.15,'Q',0,'Methanol')/1e5))
p=copy(s); p.composition={'methanol':1.0}; p.main_component='methanol'; hm=fz._stream_enthalpy_kW(p)*31536/p.mass_flow
hv=(CP.PropsSI('H','T',453.15,'P',y*35e5,'Methanol')-CP.PropsSI('H','T',298.15,'P',35e5,'Methanol'))/1e3
print('h metanol: motor %.0f, vapor %.0f kJ/kg -> faltan %.1f kW'%(hm,hv,(hv-hm)*s.mass_flow*c['methanol']/31536))
print('E-101 motor %.1f kW'%[b.duty for b in fs.blocks.values() if b.name=='E-101'][0])
```

Salida en `main` `f47d5c8`:

```text
S-1 111.3 C 35.0 bar two_phase
S-2 180 C 35.0 bar liquid
y metanol 0.502  p parcial 17.6 bar  Psat(180 C) 27.2 bar
h metanol: motor 503, vapor 1336 kJ/kg -> faltan 26.4 kW
E-101 motor 12.2 kW
```

### QUI-13 · Gas a 200 °C con la fase vacía se evalúa como líquido y reparte mal el calor recuperado
- **Gravedad:** media (#208 G1-05 alta; #208 G2-07 media; #208 G5-10 media). Baja de alta a media porque el total de cada tren casi no cambia y ningún veredicto se mueve; en `methanol`, el VPN baja de 10,58 a 10,11 M USD al corregirlo. El caso de `hda_full`, que sí cambia el veredicto, está en QUI-07
- **Estado en main:** vigente
- **PR abierto:** #226 lo corrige en `ethane_pfr`, `haber_rec`, `sulfuric` y `ethylene_crk`, y también el E-101 de `smr_eq` (el E-101T queda en −245,4 kW por el cambio de otra corriente). En `methanol` lo corrige en parte: E-102 baja a −134,7 kW (1 803 t/a), no a −65,7, porque su flash NRTL da S-4-hot bifásica. #233 cambia el E-102T de `methanol` a −192,2 kW por la fase de otra corriente, sin tocar el E-102
- **Ejemplos:** `methanol`, `smr_eq`, `ethane_pfr`, `haber_rec`, `sulfuric`, `ethylene_crk`
- **Dónde:** la corriente entre la caldera de recuperación y su enfriador final: S-4-hot, S-syngas-cool-hot, S-product-hot, S-fresh-cool-hot, S-cool-hot y S-quench-hot.
- **Actual y esperado:**

  | Ejemplo | Equipos | Actual, kW | Con fase gas, kW | Vapor exportado, t/a |
  |---|---|---|---|---|
  | `methanol` | E-102 / E-102T | −291,9 / −235,1 | −65,7 / −461,3 | 3 908 → 879 |
  | `smr_eq` | E-101 / E-101T | −298,7 / −156,2 | −239,2 / −215,7 | 4 000 → 3 203 |
  | `ethane_pfr` | E-102 / E-102T | −10,3 / −21,8 | −19,5 / −12,5 | |
  | `haber_rec` | E-102 / E-102T | −5,7 / −9,6 | −1,9 / −13,4 | |
  | `sulfuric` | E-101 / E-101T | −15,0 / −10,3 | −18,3 / −7,0 | 201 → 245 |
  | `ethylene_crk` | E-102 / E-102T | −62,7 / −21,8 | −71,9 / −12,5 | 839 → 963 |

- **Fuente:** el propio motor con la fase fijada en «gas». En `methanol`, el calor sensible con gas ideal de CoolProp es 59 kW; a 200 °C el metanol tiene 26,6 bar de presión parcial y su Psat es 40,3 bar, así que es todo vapor. En `ethane_pfr`, CoolProp da 19,4 y 12,4 kW.
- **Efecto / Nota:** `resolved_vapor_fraction` toma `(s.phase or "liquid")`. El caso más grave es `methanol`: la caldera «genera» 4,4 veces el vapor posible (97 705 USD/a en lugar de 21 985) y a E-102T le falta agua de enfriamiento. `smr_eq` vende un 25 % de vapor de más; en `sulfuric` y `ethylene_crk` el error va al revés y se exporta de menos. `D1_ENTALPIA_RESIDUAL.md` ya dice que S-4-hot se evalúa como líquido, sin tratarlo como error.
  - #208 G2-07 señalaba el mismo patrón, sin medirlo, en `cement` y `cdu`. En `main` esas corrientes también tienen la fase vacía, pero son cal (S-lime-cooling) y cortes de diésel y residuo (S-diesel-hot y S-residuo-hot) a 200 °C: no son gases, y tratarlos como condensados no produce este error.
Reproducción de #208 G1-05, con el preludio 8.1:

```python
def gas(d): val(d, 'streams', 'S-4-hot', 'phase', 'gas'); val(d, 'streams', 'S-4-hot', 'phase_locked', True)
for m in (None, gas):
    r, S, B, U = sim('methanol', m)
    print('gas' if m else 'actual', B['E-102']['duty_kW'], B['E-102T']['duty_kW'], U['E-102'][3:])
from CoolProp.CoolProp import PropsSI
f = 14000e3 / (8760*3600); w = dict(CarbonMonoxide=.354, Hydrogen=.05, Methanol=.596)
cp = lambda x, T: PropsSI('CP0MASS', 'T', T, 'P', 1e4, x) / 1000
print('sensible gas ideal kW:', f * sum(w[k] * sum(cp(k, 473.65 + i) for i in range(60)) for k in w))
print('Psat MeOH 200 C, bar:', PropsSI('P', 'T', 473.15, 'Q', 0, 'Methanol') / 1e5)
```

Salida en `main` `f47d5c8`:

```text
actual -291.86274224464955 -235.0962122438333 [3908.2070923847614, -97705.17730961903]
gas -65.67323630275524 -461.28571818572755 [879.4017555113052, -21985.04388778263]
sensible gas ideal kW: 59.03480740706876
Psat MeOH 200 C, bar: 40.27021329959131
```

Reproducción de #208 G2-07, con el preludio 8.2:

```python
import stream_enthalpy as sh
for k, n, q in (("smr_eq","S-syngas-cool-hot",("E-101","E-101T")), ("ethane_pfr","S-product-hot",("E-102","E-102T")), ("haber_rec","S-fresh-cool-hot",("E-102","E-102T"))):
    for ph in ("", "gas"):
        fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json")))
        x = [z for z in fs.streams.values() if z.name == n][0]; x.phase = ph; x.phase_locked = bool(ph); fsv.solve(fs)
        print(k, n, "fase", repr(ph), "calidad usada", sh.resolved_vapor_fraction(x), {b.name: round(b.duty,2) for b in fs.blocks.values() if b.name in q})
import CoolProp.CoolProp as CP
fs, B, s = L("ethane_pfr"); w = s["S-quench"].composition; M = {"ethylene":28.054,"hydrogen":2.016,"ethane":30.07}; N = sum(w[c]/M[c] for c in w)
h = lambda T: sum(w[c]*CP.PropsSI("H","T",T+273.15,"P",2e5*w[c]/M[c]/N,c.capitalize())/1e3 for c in w)
print("ethane_pfr con CoolProp: E-102", 1000/T_A*(h(200)-h(400)), "E-102T", 1000/T_A*(h(40)-h(200)))
```

Salida en `main` `f47d5c8`:

```text
smr_eq S-syngas-cool-hot fase '' calidad usada 0.0 {'E-101': -298.72, 'E-101T': -156.21}
smr_eq S-syngas-cool-hot fase 'gas' calidad usada 1.0 {'E-101': -239.22, 'E-101T': -215.71}
ethane_pfr S-product-hot fase '' calidad usada 0.0 {'E-102': -10.26, 'E-102T': -21.78}
ethane_pfr S-product-hot fase 'gas' calidad usada 1.0 {'E-102': -19.52, 'E-102T': -12.51}
haber_rec S-fresh-cool-hot fase '' calidad usada 0.0 {'E-102': -5.68, 'E-102T': -9.65}
haber_rec S-fresh-cool-hot fase 'gas' calidad usada 1.0 {'E-102': -1.89, 'E-102T': -13.44}
ethane_pfr con CoolProp: E-102 -19.40122551492962 E-102T -12.352204561580743
```

Reproducción de #208 G5-10:

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx
for k, n, tren in (("sulfuric", "S-cool-hot", ("E-101", "E-101T")), ("ethylene_crk", "S-quench-hot", ("E-102", "E-102T"))):
    for fase in ("", "gas"):
        fs = er.load_example(k)
        for s in fs.streams.values():
            if s.name == n: s.phase = fase
        fsv.solve(fs)
        print(k, repr(fase), [(b.name, round(b.duty, 1)) for b in fs.blocks.values() if b.name in tren],
              [round(u[3]) for u in fx.compute_utilities_from_duties(fs)[1] if u[0] == tren[0]], "t/ano vapor")
```

Salida en `main` `f47d5c8`:

```text
sulfuric '' [('E-101', -15.0), ('E-101T', -10.3)] [201] t/ano vapor
sulfuric 'gas' [('E-101', -18.3), ('E-101T', -7.0)] [245] t/ano vapor
ethylene_crk '' [('E-102', -62.7), ('E-102T', -21.8)] [839] t/ano vapor
ethylene_crk 'gas' [('E-102', -71.9), ('E-102T', -12.5)] [963] t/ano vapor
```

### QUI-14 · Las purgas de H₂, N₂ y CO salen como líquidas a 30–40 °C
- **Gravedad:** media (#208 G1-08 alta; #206 G1-16 baja). Es más que un rótulo, porque carga de más el E-102 de `ammonia`, pero no cambia el veredicto
- **Estado en main:** vigente
- **PR abierto:** #233 lo corrige: las dos purgas salen como gas y el E-102 de `ammonia` baja a −570,7 kW
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #226.
- **Ejemplos:** `ammonia`, `methanol`
- **Dónde:** S-purga (30 °C, 200 bar) y S-4 en `ammonia`; S-purge (40 °C, 80 bar) en `methanol`.
- **Actual:** S-purga (99,5 % en masa de H₂ + N₂) y S-purge (93 % de CO + H₂) salen del solver con fase `liquid`. En `ammonia`, S-4 queda además sin fase. El detector de fases no avisa.
- **Esperado:** `gas`. Las temperaturas críticas son −240 °C (H₂), −147 °C (N₂) y −140 °C (CO): a esas temperaturas son gases a cualquier presión.
- **Fuente:** temperaturas críticas de CoolProp.
- **Efecto / Nota:** con S-4 y S-purga en «gas», el E-102 de `ammonia` pasa de −635,7 a −512,2 kW y V-101 de 0 a −58,5 kW. La suma es −570,7 kW: el enfriador carga hoy unos 65 kW de más según el propio motor. Un cálculo a mano con gas ideal y todo el NH₃ condensado da −545,6 kW, y de ahí salen los 90 kW de más que cita #208. Las dos cifras dependen de que el NH₃ condense, y eso no ocurre a 30 °C (QUI-02). Ninguna de las dos corrientes está en la tabla de D3.2.
  - **Difieren** en la gravedad: #206 lo trató como etiqueta y #208 midió el efecto en el calor. Se sostiene que hay efecto.
Reproducción de #208 G1-08, con el preludio 8.1:

```python
from CoolProp.CoolProp import PropsSI
for k, s in (('ammonia', 'S-purga'), ('methanol', 'S-purge')):
    r, S, B, U = sim(k); x = S[s]
    print(k, s, x['phase'], x['temperature_C'], x['pressure_bar'], {a: round(b, 4) for a, b in x['composition'].items()})
print('Tc K:', [round(PropsSI('Tcrit', f), 1) for f in ('Hydrogen', 'Nitrogen', 'CarbonMonoxide')])
def gas(d):
    for s in ('S-4', 'S-purga'): val(d, 'streams', s, 'phase', 'gas'); val(d, 'streams', s, 'phase_locked', True)
for m in (None, gas):
    r, S, B, U = sim('ammonia', m); print(B['E-102']['duty_kW'], B['V-101']['duty_kW'])
f = 10000e3 / (8760*3600); cp = lambda x, T: PropsSI('CP0MASS', 'T', T, 'P', 1e4, x) / 1000
L = (PropsSI('H','T',303.15,'Q',1,'Ammonia') - PropsSI('H','T',303.15,'Q',0,'Ammonia')) / 1000
w = dict(Hydrogen=.1496, Nitrogen=.7017, Ammonia=.1487)
print('E-102 a mano:', f * (sum(w[k] * sum(cp(k, 303.65 + i) for i in range(470)) for k in w) + w['Ammonia'] * L))
```

Salida en `main` `f47d5c8`:

```text
ammonia S-purga liquid 30.0 200.0 {'hydrogen': 0.1748, 'nitrogen': 0.82, 'ammonia': 0.0052}
methanol S-purge liquid 40.0 80.0 {'co': 0.816, 'hydrogen': 0.1153, 'methanol': 0.0687}
Tc K: [33.1, 126.2, 132.9]
-635.6927318668436 7.105427357601002e-15
-512.197296979474 -58.477189507763335
E-102 a mano: 545.5772095202427
```

Reproducción de #206 G1-16:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import CoolProp.CoolProp as CP
for k,n in (('methanol','S-purge'),('ammonia','S-purga')):
    t=caso(k)[0][n]; print(k,n,'fase:',t.phase,t.temperature,'C',{a:round(v,3) for a,v in t.composition.items()})
print({g:round(CP.PropsSI('Tcrit',g)-273.15,1) for g in ('Hydrogen','Nitrogen','CarbonMonoxide')},'C = T criticas')
```

Salida en `main` `f47d5c8`:

```text
methanol S-purge fase: liquid 40 C {'co': 0.816, 'hydrogen': 0.115, 'methanol': 0.069}
ammonia S-purga fase: liquid 30 C {'hydrogen': 0.175, 'nitrogen': 0.82, 'ammonia': 0.005}
{'Hydrogen': -240.0, 'Nitrogen': -147.0, 'CarbonMonoxide': -140.3} C = T criticas
```

### QUI-15 · `cyclone` y `decanter` pierden la temperatura declarada de su alimentación
- **Gravedad:** media (#206 G1-08 media; #208 G5-01 alta). #208 G5-01 lo menciona como agregado de la pérdida de energía del ciclón (QUI-08)
- **Estado en main:** vigente
- **PR abierto:** #225 lo corrige: S-fluegas queda a 180 °C y las corrientes de `decanter` a 40 °C
- **Ejemplos:** `cyclone`, `decanter`
- **Dónde:** S-fluegas; S-mix y las corrientes que siguen.
- **Actual:** los gases de combustión de `cyclone` se resuelven a 25 °C aunque el JSON declara 180 °C. `decanter` pasa de 40 a 25 °C en sus cuatro corrientes. El estado es `ok`.
- **Esperado:** S-fluegas a 180 °C y S-mix a 40 °C.
- **Fuente:** contradicción interna con el valor declarado en el JSON.
- **Efecto / Nota:** las alimentaciones no tienen `temperature_locked` y solo queda el aviso `W-T-OVERRIDE`. Con S-fluegas fijada a 180 °C, el compresor pasa de 77 a 117 kW y descarga a 247,1 °C, por encima de los 185 °C que declara el ejemplo.

Fragmento de #206 G1-08 omitido: está en QUI-08. Fragmento de #208 G5-01 omitido: está en QUI-08.

### QUI-16 · El absorbedor de `gas_sweet` pide calor en vez de liberarlo
- **Gravedad:** media (#208 G3-10 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige. #226 cambia la cifra: T-101 pasa a +3 520 kW y T-102 de 12 293 a 15 390 kW
- **Ejemplos:** `gas_sweet`
- **Actual:** T-101 tiene duty +3 584 kW.
- **Esperado:** 0 kW, columna adiabática. La absorción libera calor, y eso es lo que calienta la amina de 42 a
  55 °C. El ejemplo suma 4 167 kW de desorción en T-102 (`heat_of_reaction` = 50 kJ/kg), pero no descuenta el calor
  equivalente en T-101. Si la desorción absorbe calor, la absorción lo libera (ley de Hess).
- `AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` dice que el calor de absorción/desorción queda fuera. No es exacto:
  está solo en la mitad del ciclo.
- **Nota sobre el costo:** en `main`, los 3 584 kW de T-101 no aparecen en el resumen de servicios, así que el error no llega al OPEX.
Reproducción de #208 G3-10, con el preludio 8.3:

```python
fs, s, b = L("gas_sweet")
for n in ("T-101", "T-102"):
    dH = sum(se.stream_enthalpy_kW(x) for x in s.values() if x.src == b[n].id) - sum(se.stream_enthalpy_kW(x) for x in s.values() if x.dst == b[n].id)
    print(n, "duty", b[n].duty, "ΔH", dH, "término de reacción", b[n].duty - dH, b[n].heat_of_reaction)
```

Salida en `main` `f47d5c8`:

```text
T-101 duty 3583.9545871453784 ΔH 3583.9545871453784 término de reacción 0.0 0.0
T-102 duty 12293.163636866506 ΔH 8126.517576810951 término de reacción 4166.646060055555 50.0
```

### QUI-17 · La columna de metanol de `industrial` no separa el agua
- **Gravedad:** media (#208 G3-21 media; #206 G3-08 media)
- **Estado en main:** vigente
- **PR abierto:** #224 lo corrige en parte: el fondo sube a 77,2 t/a con 0,5 % de metanol y cumple su especificación, pero el destilado queda en 0,983 molar con 470 t/a de agua y el rehervidor sigue en 230 kW
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #226.
- **Ejemplos:** `industrial`
- **Dónde:** T-201, S-degassed, S-vap, S-bot y S-MeOH.
- **Actual:** entra metanol al 98,84 % en masa y sale destilado al 98,84 %, con 1,14 % de agua. Por el fondo van 2,9 t/a de 47 926, con 13,4 % de metanol. De las 546 t/a de agua que entran, 544 salen con el metanol. El rehervidor usa 231 kW y S-vap se declara líquido a 65 °C.
- **Esperado:** cumplir su propia especificación (`column_x_D_LK` = 0,99; `column_x_B_LK` = 0,005), que se aplica como fracción molar: hoy da 0,980 y 0,080. Evaporar ese destilado una sola vez, sin reflujo, exige 1 642 kW a 1,5 bar, y el ejemplo declara además un factor de reflujo de 1,4. La saturación del metanol a esa presión es 74,8 °C, no 65 °C.
- **Fuente:** balance por componente y propiedades del metanol en CoolProp. Como referencia comercial, el metanol pide mínimo 99,85 % en base seca y máximo 0,1 % de agua [F8.3-6].
- **Efecto / Nota:** o la columna separa y cuesta varios MW, o sobra. El solver no avisa. `AUDITORIA_MOTOR_2026-11.md` solo dice que la columna shortcut incluye los calores de condensador y rehervidor.
Reproducción de #208 G3-21, con el preludio 8.3:

```python
fs, s, b = L("industrial"); t = b["T-201"]; print(t.column_x_D_LK, t.column_x_B_LK, t.duty)
for n in ("S-degassed", "S-vap", "S-bot", "S-MeOH"):
    w = s[n].composition; me, wa = w["methanol"]/32.042, w["water"]/18.015; print(n, round(s[n].mass_flow, 1), "agua t/a", round(s[n].mass_flow*w["water"], 1), "masa MeOH", round(w["methanol"], 4), "molar", round(me/(me+wa), 4))
```

Salida en `main` `f47d5c8`:

```text
0.99 0.005 231.50978130513934
S-degassed 47926.0 agua t/a 546.5 masa MeOH 0.9884 molar 0.9799
S-vap 47923.1 agua t/a 544.0 masa MeOH 0.9884 molar 0.98
S-bot 2.9 agua t/a 2.5 masa MeOH 0.1343 molar 0.0802
S-MeOH 47923.1 agua t/a 544.0 masa MeOH 0.9884 molar 0.98
```

Reproducción de #206 G3-08, con el preludio 6.3:

```python
d = L("industrial"); r, x = R(d); print(bl(r, "T-201", "E-201"), "x_D declarado", B(d, "T-201")["column_x_D_LK"])
for n in ("S-degassed", "S-vap", "S-bot"):
    s = st(r, n); c = s["composition"]; print(n, round(s["mass_flow"], 1), "t/a", s["phase"], round(s["temperature_C"], 1), "C, MeOH masa", round(c["methanol"], 4), " molar", round(c["methanol"]/32.04/sum(c.get(k, 0)/M for k, M in (("methanol", 32.04), ("water", 18.015), ("methane", 16.04))), 3))
h = lambda q: P("H", "P", 1.5e5, "Q", q, "Methanol")
print("kW para evaporar el destilado:", round(st(r, "S-vap")["mass_flow"]*1e3/8760/3600*(h(1)-h(0))/1e3), " Tsat", round(P("T", "P", 1.5e5, "Q", 0, "Methanol")-273.15, 1))
```

Salida en `main` `f47d5c8`:

```text
{'T-201': 231.5, 'E-201': -104.2} x_D declarado 0.99
S-degassed 47926.0 t/a liquid 40.0 C, MeOH masa 0.9884  molar 0.98
S-vap 47923.1 t/a liquid 65.0 C, MeOH masa 0.9884  molar 0.98
S-bot 2.9 t/a liquid 96.4 C, MeOH masa 0.1343  molar 0.08
kW para evaporar el destilado: 1642  Tsat 74.8
```

### QUI-18 · El decantador de `biodiesel` reparte al revés el aceite y el metanol
- **Gravedad:** media (#208 G1-14 media)
- **Estado en main:** vigente
- **PR abierto:** #231 lo corrige en parte: la trioleína pasa al éster (0,97 % de S-biodiesel) y la glicerina sale pura; el metanol sigue entero con el éster (2,18 %)
- **Ejemplos:** `biodiesel`
- **Ejemplo y equipo o corriente:** biodiesel; V-101, S-bio-wet, S-glycerin.
- **Valor actual:** El 95 % de la trioleína sin reaccionar sale con la glicerina (8,85 % de S-glycerin) y todo el metanol en exceso sale con el éster (2,20 % de S-biodiesel).
- **Valor esperado y sustento:** La trioleína es apolar: con UNIFAC a 60 °C su coeficiente de actividad a dilución infinita es muchos órdenes mayor en glicerina que en oleato de metilo, así que debe quedarse en el éster. El metanol también prefiere la glicerina (UNIFAC: 0,65 contra 3,3 en el éster) y, cuando hay poco, la mayor parte va a esa fase [F8.1-5]. El producto que se vende a 1 350 USD/t tampoco cumple EN 14214: metanol 2,20 % contra 0,20 % máximo y glicerina 0,50 % contra 0,02 % máximo [F8.1-6]. Falta lavado o recuperación de metanol.
- **Estado:** confirmado.
Reproducción de #208 G1-14, con el preludio 8.1:

```python
r, S, B, U = sim('biodiesel')
for s in ('S-bio-wet', 'S-biodiesel', 'S-glycerin'): print(s, {k: round(v, 4) for k, v in S[s]['composition'].items()})
from thermo.unifac import UNIFAC
G = dict(triolein={1: 3, 2: 41, 3: 1, 6: 3, 22: 3}, methyl_oleate={1: 2, 2: 13, 6: 1, 22: 1}, glycerin={2: 2, 3: 1, 14: 3}, methanol={15: 1})
for sol in ('triolein', 'methanol'):
    g = {b: UNIFAC.from_subgroups(T=333.15, xs=[1e-9, 1 - 1e-9], chemgroups=[G[sol], G[b]]).gammas()[0] for b in ('glycerin', 'methyl_oleate')}
    print('gamma infinito de', sol, g)
```

Salida en `main` `f47d5c8`:

```text
S-bio-wet {'triolein': 0.0005, 'methanol': 0.022, 'methyl_oleate': 0.9725, 'glycerin': 0.005}
S-biodiesel {'triolein': 0.0005, 'methanol': 0.022, 'methyl_oleate': 0.9725, 'glycerin': 0.005}
S-glycerin {'triolein': 0.0885, 'glycerin': 0.9115}
gamma infinito de triolein {'glycerin': 56200408396.902275, 'methyl_oleate': 0.43320378244196867}
gamma infinito de methanol {'glycerin': 0.6521225312787148, 'methyl_oleate': 3.3383981854544595}
```

### QUI-19 · La purga de `hda` sale sin benceno a 50 °C
- **Gravedad:** media (#208 G1-15 media; #206 G1-13 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige. #224 cambia la cifra: recalcula la purga fijada (1 828 → 1 809 t/a, H₂ 0,1590), que sigue sin aromáticos
- **Ejemplos:** `hda`
- **Dónde:** V-101, S-purga-H2, S-6 y TK-102.
- **Actual:** S-purga-H2 tiene composición fijada (H₂ 0,1574 y CH₄ 0,8426 en masa): cero aromáticos. S-6 no lleva metano.
- **Esperado:** 1,55 % molar de benceno en el gas: unas 289 t/a de benceno y 32 t/a de tolueno se irían con la purga, casi el 4 % del producto. En el líquido, cerca de 2,7 % molar de metano.
- **Fuente:** flash Peng-Robinson de S-5 a 50 °C y 25 bar hecho dos veces, con `eos.py` del repo y con `thermo` (kij de ChemSep): los dos dan 289 t/a. La Psat del benceno a 50 °C es 0,362 bar (NIST WebBook, tabla de saturación, ID C71432); el Peng-Robinson del repo da 0,371.
- **Efecto / Nota:** el ingreso está inflado en unos 231 000 USD/a. `AUDITORIA_HARDCODEO_2026.md` ya lista estas composiciones fijadas como deuda, sin cuantificarla.
  - **Difieren:** #206 da unos 330 000 USD/a y #208, 231 000. #206 valora el benceno perdido a 1 150 USD/t; #208 descuenta los 350 USD/t a los que el ejemplo vende la purga. Para el efecto en el ingreso se sostiene la cifra neta, 231 000.
Reproducción de #208 G1-15, con el preludio 8.1:

```python
from thermo import ChemicalConstantsPackage, CEOSGas, CEOSLiquid, PRMIX, FlashVL
from thermo.interaction_parameters import IPDB
r, S, B, U = sim('hda'); print(S['S-purga-H2']['composition'])
ids = ['hydrogen', 'methane', 'benzene', 'toluene']; w = [S['S-5']['composition'][i] for i in ids]
c, p = ChemicalConstantsPackage.from_IDs(ids); n = [a / m for a, m in zip(w, c.MWs)]; z = [a / sum(n) for a in n]
kw = dict(Tcs=c.Tcs, Pcs=c.Pcs, omegas=c.omegas, kijs=IPDB.get_ip_asymmetric_matrix('ChemSep PR', c.CASs, 'kij'))
f = FlashVL(c, p, liquid=CEOSLiquid(PRMIX, kw, HeatCapacityGases=p.HeatCapacityGases), gas=CEOSGas(PRMIX, kw, HeatCapacityGases=p.HeatCapacityGases)).flash(T=323.15, P=25e5, zs=z)
N = S['S-5']['mass_flow'] * sum(n); print('y =', f.gas.zs, 'benceno y tolueno en gas, t/a:', [N * f.VF * f.gas.zs[i] * c.MWs[i] for i in (2, 3)])
```

Salida en `main` `f47d5c8`:

```text
{'hydrogen': 0.1574, 'methane': 0.8426}
y = [0.59414923754162, 0.3889113033085863, 0.01548335392340398, 0.0014561052263897666] benceno y tolueno en gas, t/a: [289.5188553912811, 32.11651883021539]
```

Reproducción de #206 G1-13:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import eos
M={'toluene':92.141,'hydrogen':2.016,'benzene':78.114,'methane':16.043}
s,_,_=caso('hda'); a=s['S-5']; n={k:a.mass_flow*a.composition[k]/M[k] for k in M}; t=sum(n.values())
R=eos.flash_TP_eos(list(M),[n[k]/t for k in M],323.15,25.0)
print('benceno en el gas: modelo',s['S-purga-H2'].composition.get('benzene',0),'| flash PR y = %.4f' % R['y'][2],'= %.0f t/a' % (t*R['V_frac']*R['y'][2]*M['benzene']))
print('metano disuelto en el liquido: modelo',s['S-6'].composition.get('methane',0),'| flash PR x = %.4f' % R['x'][3])
print('p sat benceno 50 C (PR del repo) = %.3f bar' % eos.psat_bar('benzene',50.0))
```

Salida en `main` `f47d5c8`:

```text
benceno en el gas: modelo 0 | flash PR y = 0.0155 = 289 t/a
metano disuelto en el liquido: modelo 0 | flash PR x = 0.0269
p sat benceno 50 C (PR del repo) = 0.371 bar
```

### QUI-20 · El separador entrega el líquido más caliente que su alimentación
- **Gravedad:** media (#208 G1-16 media; #206 G1-12 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige: las temperaturas siguen fijadas. #226 cambia la cifra de V-101 (+16,0 kW en `hda` y +15,8 en `methanol`), que pasa a ser el calor de calentar el líquido; #224 la mueve a −95,6 kW en `hda`
- **Ejemplos:** `hda`, `methanol`
- **Dónde:** V-101 en los dos; S-5 y S-6 en `hda`, S-4 y S-5 en `methanol`.
- **Actual:** en `hda` entra S-5 a 50 °C y sale S-6 a 80 °C, con el recipiente cediendo 96,4 kW. En `methanol` entra S-4 a 40 °C y sale S-5 a 60 °C, con solo +13,6 kW. En los dos, el gas sale a la temperatura de entrada.
- **Esperado:** las dos fases salen a la misma temperatura, igual a la de entrada si no hay calentamiento ni caída de presión: 50 °C y 40 °C.
- **Fuente:** termodinámica del separador líquido-vapor.
- **Efecto / Nota:** son temperaturas fijadas en el JSON (S-6 con `temperature_locked`). En `hda`, calentar el líquido y a la vez retirar calor es contradictorio: los 96 kW son carga que le falta a E-102 (−527,6 kW, contra −641,8 a mano con todo el aromático condensado a 50 °C). El PR #226 lo respalda: al evaluar los gases como gas, E-102 pasa a −639,8 kW. El PR #197 tocó S-2, S-7 y S-8 de `hda`, no S-6.
Reproducción de #208 G1-16, con el preludio 8.1:

```python
from CoolProp.CoolProp import PropsSI
for k, e, l, g in (('hda', 'S-5', 'S-6', 'S-purga-H2'), ('methanol', 'S-4', 'S-5', 'S-purge')):
    r, S, B, U = sim(k); print(k, 'entra', S[e]['temperature_C'], 'liquido', S[l]['temperature_C'], 'gas', S[g]['temperature_C'], 'kW', round(B['V-101']['duty_kW'], 1), 'E-102', round(B['E-102']['duty_kW'], 1))
f = 11407e3 / (8760*3600); w = dict(Toluene=.1872, Hydrogen=.0253, Benzene=.6533, Methane=.1342)
cp = lambda x, T: PropsSI('CP0MASS', 'T', T, 'P', 1e3, x) / 1000
L = lambda x: (PropsSI('H','T',323.15,'Q',1,x) - PropsSI('H','T',323.15,'Q',0,x)) / 1000
print('hda E-102 a mano kW:', f * (sum(w[k] * sum(cp(k, 323.65 + i) for i in range(570)) for k in w) + w['Toluene'] * L('Toluene') + w['Benzene'] * L('Benzene')))
```

Salida en `main` `f47d5c8`:

```text
hda entra 50.0 liquido 80.0 gas 50.0 kW -96.4 E-102 -527.6
methanol entra 40.0 liquido 60.0 gas 40.0 kW 13.6 E-102 -291.9
hda E-102 a mano kW: 641.7542943684005
```

Reproducción de #206 G1-12:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
for k,e,o in (('hda','S-5','S-6'),('methanol','S-4','S-5')):
    s,b,_=caso(k); print(k,'V-101: entra',e,s[e].temperature,'C; sale liquido',o,s[o].temperature,'C; duty = %.1f kW' % b['V-101'].duty)
```

Salida en `main` `f47d5c8`:

```text
hda V-101: entra S-5 50 C; sale liquido S-6 80 C; duty = -96.4 kW
methanol V-101: entra S-4 40 C; sale liquido S-5 60 C; duty = 13.6 kW
```

### QUI-21 · El horno de `cdu` vaporiza el crudo entero, incluido el residuo
- **Gravedad:** media (#208 G1-18 media; #206 G1-15 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `cdu`
- **Dónde:** F-101, S-3 y T-101.
- **Actual:** S-3 (100 000 t/a, 360 °C, 1,013 bar) está fijada como `vapor` al 100 %. F-101 = 2 168 kW y T-101 = −1 107 kW.
- **Esperado:** corriente bifásica, con cerca del 70 % vaporizado. Con 72 %, F-101 baja a 1 998 kW (−8 %) y T-101 pasa a −937 kW.
- **Fuente:** contradicción interna: el ejemplo saca 32 000 t/a de residuo líquido a 350 °C, y `components.py` describe el residuo como «>360 °C, no se vaporiza», con temperatura de ebullición de 450 °C. En una CDU el crudo sale del horno parcialmente vaporizado, con 3–5 % de sobreflash [F8.1-8].
- **Efecto / Nota:** el horno carga la vaporización del residuo, que luego T-101 devuelve. La fracción exacta exige la curva TBP del crudo, que el ejemplo no trae.
  - **Difieren:** el residuo es el 32 % según #208 y el 28 % según #206. Las dos cifras son correctas y miden cosas distintas: 32 % es el caudal de la corriente S-residuo, que lleva 82 % de residuo atmosférico y 18 % de diésel; 28 % es el residuo atmosférico puro sumado en todos los productos. De ahí el 70 % y el 72 %; ninguno es una curva de vaporización.
Reproducción de #208 G1-18, con el preludio 8.1:

```python
r, S, B, U = sim('cdu')
for s in ('S-3', 'S-nafta-v', 'S-kero-h', 'S-diesel-h', 'S-res-h'): print(s, S[s]['phase'], S[s]['temperature_C'], S[s]['mass_flow'])
print('F-101', B['F-101']['duty_kW'], 'T-101', B['T-101']['duty_kW'])
```

Salida en `main` `f47d5c8`:

```text
S-3 vapor 360.0 100000.0
S-nafta-v two_phase 130.0 22000.0
S-kero-h two_phase 215.0 18000.0
S-diesel-h liquid 290.0 28000.0
S-res-h liquid 350.0 32000.0
F-101 2167.744799594115 T-101 -1106.7779406706072
```

Reproducción de #206 G1-15:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import components as c
s,b,_=caso('cdu'); t=s['S-3']; print('S-3',t.temperature,'C',t.phase,t.vapor_fraction,'| Tb residuo =',c.get('atmospheric_residue').tb_c,'C')
print('fraccion de residuo en productos: %.2f' % (sum(s[n].mass_flow*s[n].composition.get('atmospheric_residue',0) for n in ('S-nafta','S-kero','S-diesel','S-residuo'))/1e5))
print('F-101 %.0f kW, T-101 %.0f kW' % (b['F-101'].duty,b['T-101'].duty))
fs=r.load_example('cdu')
for q in fs.streams.values():
    if q.name=='S-3': q.phase,q.vapor_fraction='two_phase',0.72
f.solve(fs); print('con 72 % vaporizado:',{q.name:round(q.duty) for q in fs.blocks.values() if q.name in ('F-101','T-101')})
```

Salida en `main` `f47d5c8`:

```text
S-3 360 C vapor 0.0 | Tb residuo = 450.0 C
fraccion de residuo en productos: 0.28
F-101 2168 kW, T-101 -1107 kW
con 72 % vaporizado: {'F-101': 1998, 'T-101': -937}
```

### QUI-22 · La mezcla de `nested_recycle` queda líquida a 289 °C y debería ser bifásica a 78 °C
- **Gravedad:** media (#208 G1-21 media)
- **Estado en main:** vigente
- **PR abierto:** #216 lo corrige: S-mix queda `two_phase` a 76,0 °C, con título 0,625. #226 cambia la cifra sin corregir: líquida a 234,8 °C
- **Ejemplos:** `nested_recycle`
- **Ejemplo y equipo o corriente:** nested_recycle; M-101, S-mix, S-rxout.
- **Valor actual:** S-mix y S-rxout: `liquid` a 289,3 °C y 1,013 bar.
- **Valor esperado y sustento:** Balance adiabático con UNIFAC y vapor ideal (`thermo`) sobre las tres entradas: 77,6 °C y 64 % molar en vapor. La burbuja de esa mezcla es 72,1 °C y el rocío 82,9 °C.
- **Estado:** confirmado, ya conocido (D3.7, PR #197); aquí se añade el valor esperado.
Reproducción de #208 G1-21, con el preludio 8.1:

```python
from thermo import ChemicalConstantsPackage, GibbsExcessLiquid, IdealGas, FlashVL
from thermo.unifac import UNIFAC
r, S, B, U = sim('nested_recycle'); print(S['S-mix']['phase'], S['S-mix']['temperature_C'])
c, p = ChemicalConstantsPackage.from_IDs(['methanol', 'water'])
g = UNIFAC.from_subgroups(T=330, xs=[.5, .5], chemgroups=c.UNIFAC_groups)
l = GibbsExcessLiquid(VaporPressures=p.VaporPressures, HeatCapacityGases=p.HeatCapacityGases, VolumeLiquids=p.VolumeLiquids, EnthalpyVaporizations=p.EnthalpyVaporizations, GibbsExcessModel=g, equilibrium_basis='Psat', caloric_basis='Psat', T=330, P=1e5, zs=[.5, .5])
f = FlashVL(c, p, liquid=l, gas=IdealGas(HeatCapacityGases=p.HeatCapacityGases)); P = 101325
def mol(s):
    n = [s['composition'][k] / m for k, m in zip(('methanol', 'water'), c.MWs)]; return [x / sum(n) for x in n], sum(n) * s['mass_flow']
H = N = 0
for s, kw in (('S-fresh-p', dict(T=298.15)), ('S-rec-vap2', dict(T=273.15 + S['S-rec-vap2']['temperature_C'])), ('S-rec-liq', dict(VF=0))):
    z, n = mol(S[s]); H += n * f.flash(P=P, zs=z, **kw).H(); N += n
z, n = mol(S['S-mix']); m = f.flash(H=H / N, P=P, zs=z); print('T', m.T - 273.15, 'fraccion vapor', m.VF)
print('burbuja y rocio', f.flash(P=P, VF=0, zs=z).T - 273.15, f.flash(P=P, VF=1, zs=z).T - 273.15)
```

Salida en `main` `f47d5c8`:

```text
liquid 289.3276164866984
T 77.5566218215609 fraccion vapor 0.638241656325383
burbuja y rocio 72.09489270589035 82.92148547638345
```

### QUI-23 · Reactores sin reacción en `parallel`, `pfr` y `nested_recycle`
- **Gravedad:** media (#208 G1-24 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno. #230 mueve el VPN de los tres por el flujo de caja (−31,3, −40,7 y −24,9 M USD), y #192, #205 y #220 mueven menos el de alguno, sin relación con el defecto
- **Ejemplos:** `parallel`, `pfr`, `nested_recycle`
- **Ejemplo y equipo o corriente:** parallel, pfr, nested_recycle; R-101 y R-102; R-101; R-101.
- **Valor actual:** La composición de salida es igual a la de entrada y el calor es 0. `parallel` compra etanol a 400 USD/t y vende el mismo etanol a 450; `pfr` compra etilenglicol a 500 y lo vende a 520.
- **Valor esperado y sustento:** Un ejemplo titulado «Reactor PFR tubular» o «2 CSTR en paralelo» debería tener una reacción, o decir que solo demuestra la división y el volumen de equipo. No encontré esa aclaración en el JSON, en el manifest ni en los `ANALISIS_GRUPO`. Su economía (NPV −29,0 y −40,4 M USD) no significa nada.
- **Estado:** confirmado.
Reproducción de #208 G1-24, con el preludio 8.1:

```python
for k, L in (('parallel', (('S-a', 'S-a2'), ('S-b', 'S-b2'))), ('pfr', (('S-feed-p', 'S-out'),)), ('nested_recycle', (('S-mix', 'S-rxout'),))):
    d = er.load_example(k).to_dict(); L2 = d['blocks']; L2 = L2.values() if isinstance(L2, dict) else L2
    r, S, B, U = sim(k)
    print(k, [(b['name'], b.get('reactions')) for b in L2 if b['name'].startswith('R-')], [S[a]['composition'] == S[b]['composition'] for a, b in L], round(r['economics']['NPV_usd']))
```

Salida en `main` `f47d5c8`:

```text
parallel [('R-101', []), ('R-102', [])] [True, True] -29029673
pfr [('R-101', [])] [True] -40428886
nested_recycle [('R-101', [])] [True] -18920119
```

### QUI-24 · El producto de `rxn_flash_col` es «vapor» a 78 °C, unos 14 K por debajo de su punto de rocío
- **Gravedad:** media (#208 G2-15 media; #206 G2-08 media)
- **Estado en main:** vigente
- **PR abierto:** #224 lo corrige casi por completo: el destilado sube a 66,5 % molar de etanol y su rocío baja a 78,4 °C, contra los 78 fijados. #223 no lo corrige: la presión parcial del agua sube a 0,724 bar
- **Ejemplos:** `rxn_flash_col`
- **Dónde:** T-101, S-etanol.
- **Actual:** vapor a 78 °C (fijada) y 1,013 bar, con 49,1 % de etanol en masa; en moles, 28,1 % de etanol, 70,1 % de agua y 1,8 % de CO₂. La presión parcial del agua es 0,711 bar, contra una saturación de 0,437 bar a 78 °C.
- **Esperado:** rocío a 91,6–92,0 °C. A 78 °C la corriente sería sobre todo líquida.
- **Fuente:** NRTL del repo y saturación del agua con CoolProp y con IF97, que coinciden.
- **Efecto / Nota:** 78 °C es la temperatura de tope de una columna que llega cerca del azeótropo, y esta no llega. El detector `phase_saturation` no resuelve esta mezcla, y no está en la tabla de `docs/D3_EJEMPLOS_WARNING.md` ni en el PR #197. El R_min = 0 de esta columna sí es conocido (D3.1), y corregirlo cambia la composición.
  - **Difieren:** #208 da rocío a 91,6 °C y #206, 92,0 °C: el primero descuenta la presión parcial del CO₂ y el segundo la ignora. La mejor cifra es 91,6 °C. Sobre el agua, #208 escribe 71 % molar y #206, 70 %: se sostiene 70,1 %; el 0,71 es su presión parcial en bar.
Reproducción de #208 G2-15, con el preludio 8.2:

```python
import CoolProp.CoolProp as CP
fs, B, s = L("rxn_flash_col"); x = s["S-etanol"]; M = {"ethanol":46.069,"water":18.015,"co2":44.01,"glucose":180.16}
n = {c: v/M[c] for c, v in x.composition.items()}; y = n["water"]/sum(n.values())
print("S-etanol", x.phase, x.temperature, "C; p_agua =", y*x.pressure_bar, "bar > Psat agua =", CP.PropsSI("P","T",x.temperature+273.15,"Q",0,"Water")/1e5, "bar")
import nrtl; e = n["ethanol"]/(n["ethanol"]+n["water"]); print("rocio etanol-agua (NRTL, sin CO2)", nrtl.dew_point(["ethanol","water"], [e, 1-e], 1.013*(1-n["co2"]/sum(n.values())))[0]-273.15, "C")
```

Salida en `main` `f47d5c8`:

```text
S-etanol vapor 78 C; p_agua = 0.7105774366197563 bar > Psat agua = 0.4370296757597162 bar
rocio etanol-agua (NRTL, sin CO2) 91.57026361871027 C
```

Reproducción de #206 G2-08:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import nrtl, steam_tables as st
s = run("rxn_flash_col")[2]["S-etanol"]; M = dict(ethanol=46.069, water=18.015, co2=44.01)
n = {k: s.composition[k]/M[k] for k in M}; y = {k: v/sum(n.values()) for k, v in n.items()}
print(s.phase, s.temperature, s.pressure_bar, {k: round(v, 3) for k, v in y.items()})
print(f"p agua {y['water']*s.pressure_bar:.3f} bar; Psat(78 C) {st._psat(351.15)*10:.3f} bar")
e = y["ethanol"]/(y["ethanol"]+y["water"]); print("rocio sin CO2:", round(nrtl.dew_point(["ethanol", "water"], [e, 1-e], 1.013)[0]-273.15, 1), "C")
```

Salida en `main` `f47d5c8`:

```text
vapor 78 1.013 {'ethanol': 0.281, 'water': 0.701, 'co2': 0.018}
p agua 0.711 bar; Psat(78 C) 0.437 bar
rocio sin CO2: 92.0 C
```

### QUI-25 · Solo el 57 % del etanol de `rxn_flash_col` llega al producto, y se paga como si fuera puro
- **Gravedad:** media (#206 G2-09 media)
- **Estado en main:** vigente
- **PR abierto:** #224 lo corrige en parte: el producto se concentra y el precio por etanol contenido baja a 1 109 USD/t, pero el reparto del etanol no cambia. #223 cambia la cifra: 55,6 % al producto y 34,4 % al venteo
- **Ejemplos:** `rxn_flash_col`
- **Dónde:** V-101, S-fermentado, S-etanol, S-CO2-vapor y S-agua.
- **Actual:** S-fermentado trae 821,7 t/a de etanol. Salen 468,0 (57 %) en S-etanol, 270,9 (33 %) en el venteo S-CO2-vapor y 82,7 (10 %) en S-agua. S-etanol, con 49,1 % de etanol en masa, se vende a 900 USD/t.
- **Esperado:** que el etanol no se vaya con el CO₂ y que el precio siga al contenido. S-etanol cuesta lo mismo por tonelada que el producto al 95,6 % de `dist_eth_az`: por etanol contenido son 1 833 contra 941 USD/t. Al precio de `dist_eth_az`, los ingresos serían 440 600 USD/a en vez de 857 782, por debajo de los 800 000 de materia prima.
- **Fuente:** balance por componente y comparación entre ejemplos del repo.
- **Efecto / Nota:** V-101 hace el flash a 87 °C para sacar el CO₂ y se lleva agua y etanol: el venteo es solo 40 % CO₂. El CO₂ se separaría a la temperatura del fermentador (30 °C), antes de calentar. Además, S-etanol es vapor y va a un tanque de 300 m³ sin condensador. El análisis de julio ya dice que el ejemplo «pierde etanol en ambos wastes» y que el producto sale a la mitad de pureza; lo nuevo es la cuantía, la causa y el precio por contenido.
Reproducción de #206 G2-09:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
S = run("rxn_flash_col")[2]; e = lambda n: S[n].mass_flow*S[n].composition["ethanol"]
for n in ("S-fermentado", "S-etanol", "S-CO2-vapor", "S-agua"): print(n, round(e(n), 1), f"t/a, {e(n)/e('S-fermentado'):.1%}")
w = S["S-etanol"].composition["ethanol"]; print(f"USD/t de etanol: {900/w:.0f} contra {900/.956:.0f}; ingreso a ese precio {e('S-etanol')*900/.956:.0f}")
```

Salida en `main` `f47d5c8`:

```text
S-fermentado 821.7 t/a, 100.0%
S-etanol 468.0 t/a, 57.0%
S-CO2-vapor 270.9 t/a, 33.0%
S-agua 82.7 t/a, 10.1%
USD/t de etanol: 1833 contra 941; ingreso a ese precio 440627
```

### QUI-26 · El venteo de `sulfuric` emite 19 veces el límite de SO₂ para plantas nuevas
- **Gravedad:** media (#208 G5-16 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `sulfuric`
- **Dónde:** S-vent.
- **Actual:** 56,2 t/a de SO₂: 38,9 kg por tonelada de ácido al 100 %.
- **Esperado:** el límite federal de EE. UU. para plantas nuevas es de 2 kg/t (40 CFR 60.82) [F8.5-7].
- **Efecto / Nota:** la cifra es la propia de una conversión de 94,4 % sin segunda absorción: la fórmula de AP-42, 682 − 6,82·X, da 38,3 kg/t [F8.5-8]. El ejemplo no declara que falten la doble absorción ni el lavado del gas. Si la conversión se limita al equilibrio (QUI-11), el venteo empeora.
Reproducción de #208 G5-16:

```python
import examples_registry as er, flowsheet_solver as fsv
fs = er.load_example("sulfuric"); fsv.solve(fs); S = {s.name: s for s in fs.streams.values()}
so2 = S["S-vent"].composition["so2"]*S["S-vent"].mass_flow
ac = S["S-H2SO4"].composition["sulfuric_acid"]*S["S-H2SO4"].mass_flow
print(round(so2, 1), "t/ano SO2;", round(so2*1000/ac, 1), "kg/t; AP-42:", round(682 - 6.82*94.38, 1))
```

Salida en `main` `f47d5c8`:

```text
56.2 t/ano SO2; 38.9 kg/t; AP-42: 38.3
```

### QUI-27 · Conversión de 30 % por paso en el autoclave de `ldpe`, el doble de lo que admite su balance térmico
- **Gravedad:** media (#208 G5-18 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `ldpe`
- **Dónde:** R-101.
- **Actual:** 30 % de conversión por paso, con la alimentación a 150 °C y la salida a 250 °C.
- **Esperado:** alrededor de 15 % o menos en autoclave, porque casi no se puede retirar calor por las paredes y la mezcla sube entre 12 y 13 °C por cada 1 % convertido [F8.5-1]. Con 100 °C de margen caben unos 8 puntos; un 30 % subiría 375 °C.
- **Efecto / Nota:** el 30 % es un supuesto declarado en `_model_notes`. Lo que no se declara es que está fuera del rango.
Reproducción de #208 G5-18:

```python
import json
d = json.load(open("data/examples/ldpe.json", encoding="utf-8"))
r = [b for b in d["blocks"].values() if b["name"] == "R-101"][0]
print(r["eq_type"], r["reactor_conversion"], "subida adiabatica", 12.5*100*r["reactor_conversion"], "C; margen", 250 - 150, "C")
```

Salida en `main` `f47d5c8`:

```text
Reactor — autoclave 0.3 subida adiabatica 375.0 C; margen 100 C
```

### QUI-28 · El calor de reacción de R031 (urea) está 19 kJ/mol por debajo del que dan las entalpías de formación
- **Gravedad:** media (#208 G5-19 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `urea`
- **Actual:** ΔH = −101 kJ/mol para 2 NH₃(g) + CO₂(g) → urea(l) + H₂O(l).
- **Esperado:** −120,4 kJ/mol, con las entalpías de formación y de fusión de `chemicals`. La diferencia equivale
  a 10,9 kW menos en R-101.
Reproducción de #208 G5-19:

```python
import reactions_db as rdb
from chemicals import Hfs, Hfg, Hfl, Hfus, CAS_from_any as c
r = rdb.get("R031"); print(r.dh_rxn_298_kJ_mol, [(s.formula, s.nu, s.phase) for s in r.stoich])
h = (Hfs(c("urea")) + Hfus(c("urea")) + Hfl(c("water")) - 2*Hfg(c("ammonia")) - Hfg(c("carbon dioxide")))/1e3
print(round(h, 1), "kJ/mol;", round((r.dh_rxn_298_kJ_mol - h)*1057.8669e6/60.056/31536e3, 1), "kW")
```

Salida en `main` `f47d5c8`:

```text
-101.0 [('NH3', -2, 'g'), ('CO2', -1, 'g'), ('urea', 1, 'l'), ('H2O', 1, 'l')]
-120.4 kJ/mol; 10.9 kW
```

### QUI-29 · Las salidas de `acetic` están fijadas y no siguen a la alimentación
- **Gravedad:** media (#208 G5-22 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `acetic`
- **Actual:** los dos caudales están fijados (1 822,7 y 43,3 t/año). Al subir la alimentación un 10 %, el solver
  da `error` en V-101.
- **Esperado:** que las salidas sigan a la alimentación, como ya hacen `sulfuric`, `urea`, `ldpe` y
  `chloralkali_hcl`. El documento del grupo ya decía que la producción está fijada; el error de balance no
  estaba descrito.
Reproducción de #208 G5-22:

```python
import json, simulate_engine as sim
d = json.load(open("data/examples/acetic.json", encoding="utf-8"))
for s in d["streams"].values():
    if s["role"] == "feed": s["mass_flow"] *= 1.1
r = sim.simulate(d); print(r["summary"]["overall_status"], r["solver"]["mass_balance_errors"])
```

Salida en `main` `f47d5c8`:

```text
error ['V-101: ent=2052.6 sal=1866 delta=186.6 (9.1%)']
```

### QUI-30 · El reactor de `ethylene_crk` da 8 minutos de residencia donde debe ser menos de 1 segundo
- **Gravedad:** media (#206 G5-15 media)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `ethylene_crk`
- **Dónde:** R-101.
- **Actual:** S = 35 m³ (fijado) para 1 000 t/a a 827 °C y 2 bar: unos 480 s de residencia.
- **Esperado:** menos de 1 s, según la ficha de R011 en la base de reacciones del repo («residence time <1 s»). Serían unos 0,07 m³: el reactor está sobredimensionado al menos 480 veces.
- **Fuente:** contradicción interna y gas ideal.
- **Efecto / Nota:** la misma ficha pide vapor de dilución, que el ejemplo no tiene (QUI-33).
Reproducción de #206 G5-15:

```python
import examples_registry as er, flowsheet_solver as fz, reactions_db as rdb
fs=er.load_example('ethylene_crk'); fz.solve(fs); s=[s for s in fs.streams.values() if s.name=='S-cracked'][0]
b=[b for b in fs.blocks.values() if b.name=='R-101'][0]; M={'ethane':30.069,'ethylene':28.053,'hydrogen':2.016}
n=s.mass_flow/31536*1000*sum(x/M[c] for c,x in s.composition.items()); v=n*8.314462*(s.temperature+273.15)/(s.pressure_bar*1e5)
print('%.4f m3/s a la salida; V = %g m3 -> %.0f s'%(v,b.S,b.S/v)); c=rdb.get('R011').comments; i=c.find('diluido'); print(c[i:i+70])
```

Salida en `main` `f47d5c8`:

```text
0.0728 m3/s a la salida; V = 35 m3 -> 481 s
diluido con vapor (steam/HC ratio ~0.3-0.4), residence time <1 s. Conv
```

### QUI-31 · El agua decantada de `decanter` sale sin benceno disuelto
- **Gravedad:** media (#208 G4-22 media; #206 G1-20 baja). Se deja en media: es un contaminante omitido en un efluente, aunque hoy no cambia el costo
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `decanter`
- **Dónde:** S-water.
- **Actual:** 0 % de benceno en 11 400 t/a de agua.
- **Esperado:** 1,78–1,79 g/L a 25 °C: unas 20 t/a de benceno en ese efluente.
- **Fuente:** dos caminos independientes: ATSDR, perfil toxicológico del benceno, cap. 4 (1,79 g/L; 20,5 t/a) [F8.4-10], y Henry del benceno en NIST WebBook, 0,18 mol/(kg·bar), el valor más repetido entre 0,12 y 0,22, con Psat de CoolProp (1,78 g/kg; 20,3 t/a).
- **Efecto / Nota:** S-water es un residuo sin costo de tratamiento (`cwt` = 0). El arrastre de agua en el aceite sí está cubierto por `mech_sep_efficiency` = 0,95.
Reproducción de #208 G4-22, con el preludio 8.4:

```python
fs,r,B,S=R('decanter'); s=S['S-water']; print(s.composition,s.mass_flow,'t/a benceno esperadas',round(s.mass_flow*1.79/997,1))
```

Salida en `main` `f47d5c8`:

```text
{'water': 1.0} 11400.0 t/a benceno esperadas 20.5
```

Reproducción de #206 G1-20:

```python
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import CoolProp.CoolProp as CP
s,_,_=caso('decanter'); w=s['S-water']; print('S-water',{k:round(v,5) for k,v in w.composition.items()},round(w.mass_flow),'t/a')
p=CP.PropsSI('P','T',298.15,'Q',0,'Benzene')/1e5; c=0.18*p*78.114
print('benceno en agua a 25 C = %.2f g/kg -> %.1f t/a' % (c,c*w.mass_flow/1000))
```

Salida en `main` `f47d5c8`:

```text
S-water {'water': 1.0} 11400 t/a
benceno en agua a 25 C = 1.78 g/kg -> 20.3 t/a
```

### QUI-32 · Composiciones fijadas a mano que no cierran por componente
- **Gravedad:** baja (#208 G1-26 baja; #208 G2-20 baja; #206 G2-17 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno lo corrige. #224 cambia la cifra en `hda`: 40,3 t/a de benceno
- **Ejemplos:** `hda`, `dist_eth_az`, `smr_eq`
- **Dónde:** P-101 de `hda` (S-9-recic → S-1 y S-2); T-101 de `dist_eth_az`; V-101 de `smr_eq`.
- **Actual:**
  - `hda`: el reciclo trae 40,5 t/a de benceno (1,95 %) y S-1 tiene composición fijada en 100 % de tolueno: la bomba convierte benceno en tolueno.
  - `dist_eth_az`: entran 1 200,0 t/a de etanol y salen 1 204,9 (+0,41 %); de agua entran 8 800,0 y salen 8 795,1 (−0,06 %).
  - `smr_eq`: V-101 recibe 2 582,1 t/a de agua y entrega 2 587,0 solo en el condensado (+0,19 %), con el gas de salida sin agua, aunque debería ir saturado.
- **Esperado:** balance cerrado por componente. En `hda`, S-1 con 0,37 % de benceno: hay que soltar el candado de composición de S-1 y de S-2.
- **Fuente:** balance de masa por componente.
- **Efecto / Nota:** la masa total cierra y el solver informa 0 errores y ningún aviso.
Reproducción de #208 G1-26, con el preludio 8.1:

```python
r, S, B, U = sim('hda'); m = lambda s: S[s]['mass_flow'] * S[s]['composition'].get('benzene', 0)
print('entra', m('S-feed-tol') + m('S-9-recic'), 'sale', m('S-1'), r['solver']['component_warnings'], r['solver']['mass_balance_errors'])
```

Salida en `main` `f47d5c8`:

```text
entra 40.49762291393785 sale 0.0 [] []
```

Reproducción de #208 G2-20, con el preludio 8.2:

```python
fs, B, s = L("dist_eth_az"); m = lambda n, c: s[n].mass_flow*s[n].composition.get(c, 0)
for c in ("ethanol", "water"): print(c, "entra", m("S-caldo", c), "sale", m("S-distillate", c)+m("S-bottom", c), "t/a")
```

Salida en `main` `f47d5c8`:

```text
ethanol entra 1200.0 sale 1204.868 t/a
water entra 8800.0 sale 8795.132 t/a
```

Reproducción de #206 G2-17:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
f = lambda S, n, c: S[n].mass_flow*S[n].composition.get(c, 0)
S = run("dist_eth_az")[2]; print("etanol", f(S, "S-caldo", "ethanol"), "->", round(f(S, "S-distillate", "ethanol")+f(S, "S-bottom", "ethanol"), 1))
S = run("smr_eq")[2]; print("agua", round(f(S, "S-syngas-cool", "water"), 1), "->", round(f(S, "S-condensado", "water"), 1), "| agua en S-syngas", f(S, "S-syngas", "water"))
```

Salida en `main` `f47d5c8`:

```text
etanol 1200.0 -> 1204.9
agua 2582.1 -> 2587.0 | agua en S-syngas 0
```

### QUI-33 · Los craqueadores de etano no llevan vapor de dilución ni subproductos
- **Gravedad:** baja (#206 G2-18 baja; #206 G5-15 media). #206 G5-15 solo lo menciona; su hallazgo principal es QUI-30
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #192, #226, #230, #232, #234.
- **Ejemplos:** `ethane_pfr`, `ethylene_crk`
- **Dónde:** S-cracked y la alimentación de R-101.
- **Actual:** S-cracked de `ethane_pfr` lleva 49,2 % de etano, 47,4 % de etileno y 3,4 % de H₂ en masa: 0 % de agua, metano y acetileno. `ethylene_crk` tampoco lleva vapor de dilución.
- **Esperado:** la ficha de R011 del repo pide una relación vapor/hidrocarburo de 0,3–0,4. En un caso simulado del DOE, el gas craqueado a 1 512 °F (822 °C) y 23 psi lleva 13 872 lb/h de agua en 105 319 (0,15 kg por kg de hidrocarburo), 4 109 de metano y 269 de acetileno.
- **Fuente:** base de reacciones del repo y DOE, *Evaluation of Alternative Technologies* (2007), PDF 36 (impresa 31), corriente 7A. Ese caso lleva membrana de H₂ y no es una planta convencional: vale como orden de magnitud.
- **Efecto / Nota:** sin subproductos, el ejemplo atribuye al etileno una selectividad de 100 %.

Fragmento de #206 G5-15 omitido: está en QUI-30.
Reproducción de #206 G2-18:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
fs, B, S = run("ethane_pfr"); b = B["E-101"]; print(b.eq_type, b.S, b.heat_source, round(b.duty, 1), "| E-102:", B["E-102"].eq_type)
print("S-cracked", {c: round(w, 4) for c, w in S["S-cracked"].composition.items()})
print("DOE 7A: agua/HC", round(13872/(105319-13872), 3), "metano/etileno", round(4109/65167, 3))
```

Salida en `main` `f47d5c8`:

```text
Heat exch. — air cooler 300.0 bfw_to_steam_HP -52.4 | E-102: Heat exch. — WHB packaged
S-cracked {'hydrogen': 0.0341, 'ethylene': 0.4743, 'ethane': 0.4916}
DOE 7A: agua/HC 0.152 metano/etileno 0.063
```

### QUI-34 · Un aerorrefrigerador «genera» vapor de alta presión en `ethane_pfr`
- **Gravedad:** baja (#206 G2-18 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #192, #226, #230, #232, #234.
- **Ejemplos:** `ethane_pfr`
- **Dónde:** E-101.
- **Actual:** E-101 es un `air cooler` (300 m², CBM 548 042 USD) que genera vapor HP al enfriar de 827 a 400 °C (−52,4 kW).
- **Esperado:** un equipo de recuperación, como el E-102 del mismo ejemplo, que sí es del tipo WHB. Un aerorrefrigerador rechaza el calor al aire.
- **Fuente:** contradicción interna entre el tipo de equipo y su servicio.

Fragmento de #206 G2-18 omitido: está en QUI-33.

### QUI-35 · Los hornos de `smr_eq` y `ethane_pfr` ignoran la caída de presión que declaran
- **Gravedad:** baja (#208 G2-19 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `smr_eq`, `ethane_pfr`
- **Dónde:** F-101 en los dos.
- **Actual:** ΔP declarada de −0,3 bar; la entrada y la salida tienen la misma presión (25 y 2 bar). La pérdida se ignora sin aviso.
- **Esperado:** 24,7 y 1,7 bar a la salida.
- **Fuente:** dato del propio bloque; en `hydraulic`, la ΔP de E-101 sí se aplica (4,8 → 4,3 bar).
Reproducción de #208 G2-19, con el preludio 8.2:

```python
for k, a, b in (("smr_eq","S-mix","S-precal"), ("ethane_pfr","S-C2H6-k","S-precal"), ("hydraulic","S-pumped","S-cooled")):
    fs, B, s = L(k); e = B["E-101" if k == "hydraulic" else "F-101"]; print(k, e.name, "delta_p declarado", e.delta_p_bar, "| P entra", s[a].pressure_bar, "sale", s[b].pressure_bar)
```

Salida en `main` `f47d5c8`:

```text
smr_eq F-101 delta_p declarado -0.3 | P entra 25.0 sale 25.0
ethane_pfr F-101 delta_p declarado -0.3 | P entra 2.0 sale 2.0
hydraulic E-101 delta_p declarado -0.5 | P entra 4.8 sale 4.3
```

### QUI-36 · El ácido de `biodiesel` neutraliza solo el 15 % de la sosa
- **Gravedad:** baja (#206 G1-19 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Ejemplos:** `biodiesel`
- **Ejemplo:** biodiesel
- **Corriente o equipo:** `opex_extras`
- **Valor actual:** NaOH 11 t/a y H₂SO₄ 2 t/a
- **Valor esperado:** 13,5 t/a de H₂SO₄ para neutralizar 11 t/a de NaOH
- **Fuente:** Estequiometría: 2 NaOH + H₂SO₄. Parte de la sosa puede acabar en jabones, pero el ejemplo no los modela
- **¿Ya documentado?** No encontrado.
- **Nota:** El efecto económico es despreciable (unos 3 k USD/a). Ninguno de los dos entra al balance de masa.
Reproducción de #206 G1-19:

```python
import json
x={e['name']:e['flowrate'] for e in json.load(open('data/examples/biodiesel.json'))['opex_extras']}; print(x)
na=x['NaOH catalizador']/39.997; print('H2SO4 para neutralizar todo el NaOH: %.1f t/a; el declarado neutraliza el %.0f %%' % (na/2*98.079,100*2*x['H2SO4 neutralizante']/98.079/na))
```

Salida en `main` `f47d5c8`:

```text
{'NaOH catalizador': 11.0, 'H2SO4 neutralizante': 2.0}
H2SO4 para neutralizar todo el NaOH: 13.5 t/a; el declarado neutraliza el 15 %
```

### QUI-37 · `urea` descarga 400 t/a de NH₃ sin reciclar a un bloque `Ambient`
- **Gravedad:** baja (#206 G5-22 baja)
- **Estado en main:** vigente
- **PR abierto:** ninguno
- **Otros PR que cambian la salida del fragmento, sin evaluar el efecto:** #226, #234.
- **Ejemplos:** `urea`
- **Dónde:** S-purga.
- **Actual:** 0,945 t de NH₃ por tonelada de urea. S-purga lleva 400 t/a de NH₃ (140 000 USD/a a su precio de compra) y 517 t/a de CO₂ a un bloque `Ambient`.
- **Esperado:** el mínimo estequiométrico es 0,567 t/t; una planta con reciclo se acerca a él.
- **Fuente:** estequiometría.
- **Efecto / Nota:** la falta de reciclo se declara en `_model_notes`; la magnitud y el destino, no. El fragmento original comprueba también otros hallazgos (G5-19 a G5-21); la línea que corresponde aquí es la que empieza por G5-22.
Reproducción de #206 G5-22:

```python
import json, simulate_engine as se
R={k:se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True) for k in ('ethylene_crk','soap','acetic','urea')}
print('G5-19',[b['eq_type'] for b in R['ethylene_crk']['blocks'] if b['name']=='E-103'],[u for u in R['ethylene_crk']['costing']['utilities_summary'] if u[0]=='E-103'])
for k in ('soap','acetic'): print('G5-20',k,[(b['eq_type'],round(b['duty_kW'],1)) for b in R[k]['blocks'] if b['name']=='M-101'],[u[1] for u in R[k]['costing']['utilities_summary'] if u[0]=='M-101'])
for k in ('urea','chloralkali_hcl'): print('G5-21',k,[(e['name'],e['units'],e['price_usd_per_unit']) for e in json.load(open(f'data/examples/{k}.json'))['opex_extras'] if 'ctrica' in e['name']])
S={s['name']:s for s in R['urea']['streams']}; p=S['S-purga']; n=p['mass_flow']*p['composition']['ammonia']
print('G5-22 NH3 purgado %.0f t/a (%.0f USD/a); %.3f t NH3/t urea; minimo %.3f'%(n,n*350,1000/S['S-urea']['mass_flow'],2*17.031/60.056))
```

Salida en `main` `f47d5c8`:

```text
G5-19 ['Heat exch. — air cooler'] [['E-103', 'cooling_water', 'tm', 2794.9254532211644, 838.4776359663493]]
G5-20 soap [('Mixer — static', 4.1)] ['steam_LP']
G5-20 acetic [('Mixer — static', 8.9)] ['steam_LP']
G5-21 urea [('Energía eléctrica (compresores)', 'tm', 0.08)]
G5-21 chloralkali_hcl [('Energía eléctrica celda (2.5 kWh/kg Cl₂)', 'tm', 0.08)]
G5-22 NH3 purgado 400 t/a (140016 USD/a); 0.945 t NH3/t urea; minimo 0.567
```

## Contradicciones resueltas

- **K del craqueo de etano a 1 100 K (QUI-01):** 1,94 bar (#208 G5-17) contra 1,75–1,76 (#208 G2-03, #206 G2-01). Se sostiene 1,75–1,76: el Cp de G5-17 sale de un ajuste usado fuera de su rango (450 K para el etileno).
- **NH₃ en la purga de `ammonia` (QUI-02):** 0,31 % (#208) contra 0,26 % molar (#206). Se sostiene 0,26 %, que es lo que da la corrida.
- **Azeótropo etanol-agua (QUI-04):** 95,6 % medido contra 96,45 % del NRTL del repo. Es una diferencia de modelo; como límite físico vale 95,6 %.
- **Componente principal de S-hexano (QUI-05):** `hexane` en el JSON, `water` después de resolver. Las dos lecturas son ciertas.
- **Condensador de `dist_eth_az` (QUI-06):** 159 kW es el mínimo con R_min y 188 kW incluye 1,2·R_min y subenfriamiento. Son compatibles.
- **Calor de R-101 en `ldpe` (QUI-09):** −19,7 contra −21,3 kW por usar gas del motor o CoolProp. Son compatibles. La temperatura crítica del etileno es 9,2 °C, no 9,9.
- **Fase vacía en `cement` y `cdu` (QUI-13):** #208 los citaba como posibles casos sin medirlos. Las corrientes afectadas son sólidos o cortes pesados, no gases: no se cuentan.
- **Purgas líquidas (QUI-14):** alta en #208 y baja en #206. Hay efecto en el calor de E-102 (65 kW de más según el motor, 90 según el cálculo a mano de #208), sin cambio de veredicto: media.
- **Benceno perdido en la purga de `hda` (QUI-19):** 330 000 USD/a brutos contra 231 000 netos. Se sostiene la cifra neta para el efecto en el ingreso.
- **Fracción de residuo en `cdu` (QUI-21):** 32 % es la corriente S-residuo y 28 % el componente residuo atmosférico. Las dos son correctas.
- **Rocío y agua de S-etanol en `rxn_flash_col` (QUI-24):** 91,6 °C con CO₂ y 92,0 °C sin él. El agua es 70,1 % molar, no 71 %.

# Auditoría de ejemplos — Grupo 2 y ejemplos sin grupo

Fecha: 2026-12-25. Base auditada: `main` en `eda2553`. Solo lectura: no se cambió código ni ejemplos.

## Alcance y método

Son 11 ejemplos: los seis del grupo 2 (`smr_eq`, `ethane_pfr`, `haber_rec`, `dist_eth_az`, `rxn_flash_col`, `hydraulic`) y cinco que ningún documento de grupo cubre (`feed_effluent`, `hen`, `solvent_rec`, `reformer_whb`, `bypass`).

Cada uno se resolvió con el motor del repo y se volcaron corrientes, equipos, servicios y costos. Aparte del veredicto del solver se calcularon:

- la masa global, por componente y por átomo en cada bloque;
- las cargas térmicas principales con CoolProp;
- el equilibrio químico con datos de NIST y TRC;
- la presión de vapor de las corrientes dudosas.

Resultado: **23 hallazgos confirmados** (6 altos, 11 medios, 6 bajos) y 5 no confirmados.

La causa con más alcance es la constante de equilibrio extrapolada con ΔCp = 0 (G2-01 a G2-03): vive en `reactions_db.py`, no en los ejemplos, y puede afectar a cualquier reactor de equilibrio o cinético reversible del catálogo.

## Resumen por ejemplo

| Ejemplo | Estado del solver | Hallazgos | Qué se comprobó además |
|---|---|---|---|
| `smr_eq` | ok | G2-01, G2-07, G2-19, G2-22, G2-23 | Balances: residuo de V-101 ≤ 5 t/a de 4370 porque el syngas se fijó seco. Compresor de 3 etapas a 130 °C, razonable. |
| `ethane_pfr` | ok | G2-03, G2-07, G2-12, G2-13, G2-19, G2-23 | Masa y átomos cierran. La k de R011 (unos 5 s⁻¹ a 1100 K) da tiempos de residencia del orden de 1 s. |
| `haber_rec` | warning | G2-02, G2-07, G2-11, G2-14, G2-22, G2-23 | Masa cierra; residuo de átomos de 1,5 kmol/a de H. NH₃ sobresaturado y purga: ya conocidos. |
| `dist_eth_az` | ok | G2-06, G2-16, G2-17, G2-20, G2-21, G2-23 | Temperatura del tope correcta (78,2 °C calculada). |
| `rxn_flash_col` | warning | G2-15, G2-18, G2-21, G2-23 | Masa y átomos cierran. R_min = 0 ya conocido (D3.1). |
| `hydraulic` | ok | G2-21, G2-23 | Masa, fases, presiones y E-101 (9,27 kW, igual que CoolProp) correctos. |
| `feed_effluent` | ok | G2-09, G2-10 | Balances y T de salida correctos (155,7 °C; CoolProp 153,0). Fase imposible: la resuelve el PR #197. |
| `hen` | ok | G2-09, G2-10 | Balances y T correctos (126,4 °C; CoolProp 125,6), sin cruces. Fase imposible: la resuelve el PR #197. |
| `solvent_rec` | ok | G2-04, G2-08 | Cargas de E-101 y E-102 correctas (CoolProp 86 y 988 kW). |
| `reformer_whb` | ok | G2-05 | H-201 y E-201 correctos (0,3 y 0,4 %). Fase y carga de E-202: las resuelve el PR #197. |
| `bypass` | ok | G2-22 | Balances, horno (603 kW; CoolProp 604) y T de mezcla (70,5 °C) correctos. Ningún otro problema propio. |

## Cómo reproducir

Cada fragmento se ejecuta desde la raíz del repo con `QT_QPA_PLATFORM=offscreen python -`, pegando primero este preámbulo común:

```python
import sys, json, math, warnings; sys.path.insert(0, "."); warnings.simplefilter("ignore")
import flowsheet_model as fm, flowsheet_solver as fsv, simulate_engine as se
def L(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
T_A = 31536.0  # t/año por kg/s
```

G2-01 y G2-02 necesitan además este bloque con los coeficientes de NIST:

```python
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

Las salidas mostradas son las de la corrida final. Los fragmentos se extrajeron de este archivo y se ejecutaron de nuevo: los 23 dan lo mismo, salvo el último dígito decimal en G2-12, que varía entre corridas.

## Hallazgos confirmados — Gravedad alta

### G2-01 · smr_eq

| Campo | Valor |
|---|---|
| Corriente o equipo | R-101, S-syngas-hot |
| Valor actual | X de CH₄ 48,6 %; CH₄ seco 19,2 % molar; H₂ 210 t/a |
| Valor esperado | X 75,0 %; CH₄ seco 7,0 %; H₂ 323 t/a (1100 K, 25 bar, S/C = 3,0) |
| Fuente | NIST WebBook, ecuación de Shomate (F1), y cálculo de equilibrio propio; con datos TRC/CRC del paquete `thermo` sale X = 75,3 % |
| Estado | confirmado |

`reactions_db.keq_vant_hoff` extrapola ln K = A + B/T desde 298 K con ΔCp = 0. A 1100 K la K del reformado queda 11 veces por debajo y la de WGS, 1,7 veces. `data/reactions_db.md` ya dice que esa forma es para «rango estrecho cerca de 298 K» y prefiere la que integra Cp (`Keq_DIPPR`), que no existe en ningún `.py` del repo. S-syngas además tiene masa y composición fijadas a mano, así que corregir la K obliga a rehacerlas.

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

Salida:

```text
K SMR, WGS a 1100 K: repo 27.349050679209057 0.5739104999902485 | NIST 311.5363454381296 0.9886325329545559
actual: X CH4 = 0.48642238431317897  CH4 seco = 0.19197508936818183
NIST:   X CH4 = 0.7497417896602163  CH4 seco = 0.07012156851976195  H2 t/a = 322.81624714954785 (actual 210.46803465075328 )
```

### G2-02 · haber_rec

| Campo | Valor |
|---|---|
| Corriente o equipo | R-101, S-rx-out |
| Valor actual | y(NH₃) de salida 40,8 % molar; 971 t/a de NH₃ netas |
| Valor esperado | y(NH₃) ≤ 32,3 % con fugacidades de Peng-Robinson (29,9 % como gas ideal); como máximo 425 t/a (259 ideal) |
| Fuente | NIST (F1) y cálculo propio; el límite usa la misma entrada, 700 K y 200 bar |
| Estado | confirmado |

Misma causa que G2-01, con el signo contrario por ser exotérmica: K 3,7 veces mayor que la real. El efluente supera el equilibrio, y las 950 t/a de S-NH3 no se alcanzan en un paso con esa entrada. La cifra de «95 % de conversión» de `docs/ANALISIS_GRUPO2` descansa en esto. Con otra composición de reciclo (separador bien resuelto, D3.6) el límite cambia.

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

Salida:

```text
K a 700 K: repo 0.0003221156227529572 | NIST 8.753716564674885e-05
actual: y NH3 salida = 0.40819551261766185  NH3 neto t/a = 971.4034469405649
equilibrio ideal y NH3 = 0.298780658674389  NH3 neto t/a = 258.66474014746893
equilibrio PR y NH3 = 0.3228049959283019  NH3 neto t/a = 425.2745280365403
```

### G2-03 · ethane_pfr

| Campo | Valor |
|---|---|
| Corriente o equipo | R-101, S-cracked |
| Valor actual | X de etano 50,8 % |
| Valor esperado | X 68,2 % con el mismo PFR y la K corregida; equilibrio 68,4 % |
| Fuente | Datos TRC (Cp) y CRC/ATcT (ΔHf, S°) del paquete `chemicals`/`thermo`; cálculo propio |
| Estado | confirmado |

La conversión del PFR no la fija la cinética sino el equilibrio con la K equivocada (0,697 frente a 1,758): 50,8 % es exactamente la X de equilibrio con la K del repo. El «49 % de etano sin convertir» del documento es artefacto de la K.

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

Salida:

```text
K repo 0.697403651351643 | indep 1.7584393158173381
X actual 0.5083908280037042 | X eq con K repo 0.5084744531289641 | X eq con K indep 0.6840060159233022
X del mismo PFR con K indep 0.6817163367704395
```

### G2-04 · solvent_rec

| Campo | Valor |
|---|---|
| Corriente o equipo | CF-101, S-hexano y S-agua |
| Valor actual | S-hexano (producto, 820 USD/t) = 1746 t/a de agua pura; S-agua (residuo) = 58 254 t/a con 99,9 % de hexano |
| Valor esperado | S-hexano con el hexano y S-agua con el agua |
| Fuente | Nombres, `main_component`, papel y precio del propio ejemplo; el agua (997 kg/m³) es la fase pesada |
| Estado | confirmado |

Las salidas están cruzadas: se venden 1,43 M USD/a de agua como si fuera hexano y el solvente recuperado se tira. En el JSON ninguna de las dos corrientes declara puerto de salida y `_sep_liquid_liquid` asigna la fase pesada a la primera. El solver da `ok` y sin avisos.

```python
fs, B, s = L("solvent_rec")
for n in ("S-hexano", "S-agua"): print(n, s[n].role, round(s[n].mass_flow,1), "t/a", {k: round(v,4) for k, v in s[n].composition.items()}, "USD/t", s[n].price_usd_per_tm, "main =", s[n].main_component)
print("ingresos", se._economics(fs, None)["opex_usd_yr"]["revenue"])
```

Salida:

```text
S-hexano product 1746.0 t/a {'water': 1.0} USD/t 820.0 main = water
S-agua waste 58254.0 t/a {'hexane': 0.9991, 'water': 0.0009} USD/t 0.0 main = hexane
ingresos 1431720.0
```

### G2-05 · reformer_whb

| Campo | Valor |
|---|---|
| Corriente o equipo | H-201, fila «Fuel gas (HI×0.40)» |
| Valor actual | Se paga gas para 14 702 kW útiles; H-201 entrega 36 754 kW. NPV +31,3 M USD, VIABLE |
| Valor esperado | Gas para 36 754 kW (27 273 t/a). NPV −0,16 M USD, INVIABLE |
| Fuente | Primera ley; carga de H-201 comprobada con CoolProp (36 872 kW, 0,3 %) |
| Estado | confirmado; el PR #197 no lo resuelve |

El factor 0,40 supone calor recuperado de otras corrientes, pero H-201 no recibe calor de ninguna y el calor recuperado (E-201) ya se abona al 100 % como vapor vendido (17,6 M USD/a). Se cuenta dos veces y el veredicto cambia de signo. El factor es un supuesto declarado en `econ_defaults.py`; lo erróneo es aplicarlo aquí. Con los JSON del PR #197 el problema sigue: NPV 18,8 M USD, VIABLE.

```python
import econ_defaults as ed
fs, B, s = L("reformer_whb"); u = [x for x in se._costing(fs)["utilities"] if "Fuel" in x["name"]][0]
print("calor de H-201 [kW]", B["H-201"].duty, "| util del gas pagado (LHV 50 GJ/t, eta 0,85) [kW]", u["flowrate"]*50e6*.85/8760/3600)
import CoolProp.CoolProp as CP
h = lambda f, T, p: CP.PropsSI("H", "T", T+273.15, "P", p*1e5, f)/1e3
print("H-201 con CoolProp [kW]", 9e5/T_A*(.25*(h("Methane",850,6.8)-h("Methane",380,6.8))+.75*(h("Water",850,18.2)-h("Water",380,18.2))))
for f in (0.4, 1.0):
    ed.set_heat_integration_factor(f); fs, B, s = L("reformer_whb"); e = se._economics(fs, None); print("factor", f, "CUT", round(e["opex_usd_yr"]["cut"]), "NPV", round(e["NPV_usd"]), e["veredicto"])
```

Salida:

```text
calor de H-201 [kW] 36754.25413955991 | util del gas pagado (LHV 50 GJ/t, eta 0,85) [kW] 14701.701655823965
H-201 con CoolProp [kW] 36871.90494127932
factor 0.4 CUT -13598557 NPV 31347618 VIABLE
factor 1.0 CUT -7642779 NPV -161261 INVIABLE
```

### G2-06 · dist_eth_az

| Campo | Valor |
|---|---|
| Corriente o equipo | T-101, E-102, S-vap-tope |
| Valor actual | E-102 retira 40,5 kW: solo condensa el destilado (R ≈ 0,01) |
| Valor esperado | R ≥ 3,43 para llegar a 95,6 % desde 12 %; con 1,2·R_min el condensador retira unos 188 kW |
| Fuente | Pinch tangente sobre el equilibrio NRTL (azeótropo calculado a 78,2 °C); latentes de CoolProp. Orden de magnitud: 3,88 MJ/L de etanol en una planta pequeña con cerveza de 7–13 % (F2), unos 185 kW a este caudal |
| Estado | confirmado |

La columna no tiene reflujo ni rehervidor en el diagrama: T-101 recibe 52,9 kW netos. Las composiciones están fijadas a mano, así que nada lo detecta. El vapor y el agua reales se cobran aparte en `opex_extras`, así que el OPEX no hereda el error; el tamaño y el costo de E-102, sí.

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

Salida:

```text
E-102 actual -40.52498803076712 | condensar solo D y subenfriar -40.216523611500065 => R = 0.008563087208040443
Rmin (NRTL, tangente) 3.4284753656744402 | condensador a 1,2 Rmin [kW] 188.41952147206086
referencia SDSU 3,88 MJ/L etanol [kW] 185.15165720436826
```

## Hallazgos confirmados — Gravedad media

### G2-07 · smr_eq, ethane_pfr, haber_rec

| Campo | Valor |
|---|---|
| Corriente o equipo | S-syngas-cool-hot, S-product-hot, S-fresh-cool-hot |
| Valor actual | Fase vacía a 200 °C, evaluada como líquido. ethane_pfr: E-102 10,3 kW y E-102T 21,8 kW |
| Valor esperado | Gas. ethane_pfr: 19,5 y 12,5 kW. smr_eq: E-101 239,2 (no 298,7) y E-101T 215,7 (no 156,2). haber_rec: 1,9 (no 5,7) y 13,4 (no 9,6) |
| Fuente | CoolProp para ethane_pfr: 19,4 y 12,4 kW |
| Estado | confirmado |

`resolved_vapor_fraction` toma `(s.phase or "liquid")`. La suma de los dos equipos es correcta; el reparto entre vapor exportado y agua, no. En smr_eq se sobrestima un 25 % el vapor vendido (4000 frente a 3203 t/a). El mismo patrón (fase vacía a 200 °C) aparece en hda_full, ethylene_crk, methanol, sulfuric, cement y cdu, que no se midieron aquí.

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

Salida:

```text
smr_eq S-syngas-cool-hot fase '' calidad usada 0.0 {'E-101': -298.72, 'E-101T': -156.21}
smr_eq S-syngas-cool-hot fase 'gas' calidad usada 1.0 {'E-101': -239.22, 'E-101T': -215.71}
ethane_pfr S-product-hot fase '' calidad usada 0.0 {'E-102': -10.26, 'E-102T': -21.78}
ethane_pfr S-product-hot fase 'gas' calidad usada 1.0 {'E-102': -19.52, 'E-102T': -12.51}
haber_rec S-fresh-cool-hot fase '' calidad usada 0.0 {'E-102': -5.68, 'E-102T': -9.65}
haber_rec S-fresh-cool-hot fase 'gas' calidad usada 1.0 {'E-102': -1.89, 'E-102T': -13.44}
ethane_pfr con CoolProp: E-102 -19.40122551492962 E-102T -12.352204561580743
```

### G2-08 · solvent_rec

| Campo | Valor |
|---|---|
| Corriente o equipo | E-102, S-cond |
| Valor actual | Enfría a 30 °C con agua que entra a 30 °C; S = 66,1 m² con una ΔT de tabla de 15 °C |
| Valor esperado | Aproximación mayor que 0: con ΔT = 0 el área necesaria es infinita |
| Fuente | Segunda ley. Regla usual de 10 °F (5,6 °C) en F3 |
| Estado | confirmado |

El cruce queda anotado en `_hx_diagnostics` pero no llega a `hx_warnings`, y el ejemplo sale `ok`.

```python
fs, B, s = L("solvent_rec"); d = B["E-102"]._hx_diagnostics
import equipment_ports as ep
print("S-cond", s["S-cond"].temperature, "C | agua de enfriamiento entra a", ep.UTILITIES["cooling_water"]["T_range"][0], "C | S", B["E-102"].S, "| dTlm usado", d["dTlm"], d["data_source"], d["warnings"])
print("avisos visibles del solver sobre E-102:", [w for w in fsv.solve(fs).hx_warnings if "E-102" in w])
```

Salida:

```text
S-cond 30 C | agua de enfriamiento entra a 30 C | S 66.1279928278798 | dTlm usado 15.0 hardcoded_fallback ["cruce térmico: ΔT1=40.2, ΔT2=0.0 (ΔT_lm indefinido para flujo 'counter')", 'fallback: U/ΔT_lm de tabla (datos insuficientes para cálculo riguroso)']
avisos visibles del solver sobre E-102: []
```

### G2-09 · feed_effluent, hen

| Campo | Valor |
|---|---|
| Corriente o equipo | E-101; E-101 y E-102 |
| Valor actual | S = 0, duty = 0 y costo 0 |
| Valor esperado | 7,9 m²; 7,2 y 10,6 m²; unos 0,13 M USD de CBM por equipo (mínimo de la correlación, 10 m²) |
| Fuente | Q del balance del propio ejemplo, U = 500 W/m²K y F del módulo del repo; Q comprobado con CoolProp: 367, 285 y 331 kW |
| Estado | confirmado; el PR #197 no lo resuelve |

El solver pone duty = 0 en los cruces proceso-proceso y `size_heat_exchanger` devuelve `None` si Q ≤ 0, antes de llegar a la rama que calcula el cruce. Los equipos que dan sentido al ejemplo no cuestan nada. `zero_cost_blocks` sí los lista. El vacío de costo como tal ya está descrito en `AUDITORIA_SIZING_Y_PRESION.md`; este caso no.

```python
import equipment_sizing as es, equipment_costs as ec, stream_enthalpy as sh
for k in ("feed_effluent", "hen"):
    fs, B, s = L(k); print(k, "sin costo:", [z["name"] for z in se._economics(fs, None)["capex"]["zero_cost_blocks"]])
    for b in B.values():
        if "Heat exch" in b.eq_type:
            U, dT, F = es._rigorous_lmtd_cross(fs, b, {"warnings": []})
            par = es._pair_by_mass([x for x in fs.streams.values() if x.dst == b.id], [x for x in fs.streams.values() if x.src == b.id])
            Q = max(sh.stream_enthalpy_kW(o)-sh.stream_enthalpy_kW(i) for i, o in par); A = Q*1000/(U*dT*F)
            print("  ", b.name, "S =", b.S, "duty =", b.duty, "| Q", round(Q,1), "kW U", U, "LMTD", round(dT,1), "F", round(F,3), "A", round(A,1), "m2 CBM(2024, min 10 m2)", round(ec.bare_module_cost(b.eq_type, max(A,10), year_target=2024)["CBM"]))
```

Salida:

```text
feed_effluent sin costo: ['E-101']
   E-101 S = 0.0 duty = 0.0 | Q 366.0 kW U 500 LMTD 112.4 F 0.826 A 7.9 m2 CBM(2024, min 10 m2) 131448
hen sin costo: ['E-101', 'E-102']
   E-101 S = 0.0 duty = 0.0 | Q 284.0 kW U 500 LMTD 89.7 F 0.877 A 7.2 m2 CBM(2024, min 10 m2) 131448
   E-102 S = 0.0 duty = 0.0 | Q 332.5 kW U 500 LMTD 76.4 F 0.822 A 10.6 m2 CBM(2024, min 10 m2) 129943
```

### G2-10 · feed_effluent, hen

| Campo | Valor |
|---|---|
| Corriente o equipo | F-101, fila de servicio con HI×0,40 |
| Valor actual | Se pagan 154 y 139 kW útiles |
| Valor esperado | 386 y 347 kW |
| Fuente | Primera ley; F-101 comprobado con CoolProp: 379 y 349 kW |
| Estado | confirmado; el PR #197 no lo resuelve |

Estos ejemplos ya dibujan la recuperación y F-101 es el calor residual; el factor 0,40 la descuenta por segunda vez. No cambia el veredicto (0,95 y 0,86 M USD de NPV). Aparte, que el horno pague vapor en vez de gas ya está preguntado a Karma en el PR #194.

```python
for k in ("feed_effluent", "hen"):
    fs, B, s = L(k); u = se._costing(fs)["utilities"][-1]
    print(k, u["name"], round(u["flowrate"]), "t/a =>", round(u["flowrate"]*1710.79*.95/8760/3.6), "kW utiles | F-101 pide", round(B["F-101"].duty,1), "kW")
```

Salida:

```text
feed_effluent Steam HP (40 barg) (PFD-util, HI×0.40) 2994 t/a => 154 kW utiles | F-101 pide 385.7 kW
hen Steam HP (40 barg) (PFD-util, HI×0.40) 2696 t/a => 139 kW utiles | F-101 pide 347.4 kW
```

### G2-11 · haber_rec

| Campo | Valor |
|---|---|
| Corriente o equipo | V-101 |
| Valor actual | El recipiente enfría de 427 a 40 °C y cede 277 kW sin equipo ni servicio |
| Valor esperado | Un enfriador explícito o el calor cobrado: unas 138 500 t/a de agua, 41 600 USD/a antes del factor 0,40 |
| Fuente | Balance del propio ejemplo y 63 kJ/kg de agua, valor del repo |
| Estado | confirmado |

`compute_utilities_from_duties` salta los «Vessel» a propósito y supone que el enfriamiento está en un intercambiador aguas arriba, que aquí no existe. Es la mayor carga térmica del ejemplo.

```python
fs, B, s = L("haber_rec"); v = B["V-101"]
print("V-101", v.eq_type, "entra a", s["S-rx-out"].temperature, "sale a", s["S-gases"].temperature, "C, duty", v.duty, "kW")
print("servicios cobrados:", [u[0] for u in se._costing(fs)["utilities_summary"]])
t = abs(v.duty)*8760*3600/63/1000; print("agua que faltaria", round(t), "t/a =", round(t*.3), "USD/a (sin factor 0,40)")
```

Salida:

```text
V-101 Vessel — vertical entra a 427 sale a 40 C, duty -276.74664603032386 kW
servicios cobrados: ['K-101', 'E-102', 'M-101', 'F-101', 'R-101', 'E-102T']
agua que faltaria 138531 t/a = 41559 USD/a (sin factor 0,40)
```

### G2-12 · ethane_pfr

| Campo | Valor |
|---|---|
| Corriente o equipo | F-101, combustible |
| Valor actual | Gas cobrado dos veces: 200 t/a a 180 USD/t en `opex_extras` más la fila automática (116 t/a a 300 USD/t) |
| Valor esperado | Una sola fila, de 116 t/a |
| Fuente | Carga de F-101 + R-101 con η = 0,85 y 50 GJ/t (valores del repo) |
| Estado | confirmado |

El extra son 36 000 USD/a; sin él el CUT pasa de +27 040 a −8 960 USD/a.

```python
fs, B, s = L("ethane_pfr"); print("extra:", [(x["name"], x["flowrate"], x["price_usd_per_unit"]) for x in fs.opex_extras])
print("automatico:", [u for u in se._costing(fs)["utilities_summary"] if u[1] == "fuel_gas"]); print("CUT", se._economics(fs, None)["opex_usd_yr"]["cut"])
print("gas necesario F-101 + R-101 [t/a]", (B["F-101"].duty+B["R-101"].duty)*8760*3600/.85/50e6)
```

Salida:

```text
extra: [('Gas natural (F-101 horno)', 200.0, 180.0)]
automatico: [['F-101', 'fuel_gas', 'tm', 36.97206021451171, 11091.618064353512], ['R-101', 'fuel_gas', 'tm', 78.79357670730279, 23638.07301219084]]
CUT 27040.146278968816
gas necesario F-101 + R-101 [t/a] 115.76563692181448
```

### G2-13 · ethane_pfr

| Campo | Valor |
|---|---|
| Corriente o equipo | R-101 |
| Valor actual | S = 80 m³ costeados; la cinética usa 0,05 m³ |
| Valor esperado | El mismo volumen en ambos sitios (0,05 m³, bajo el mínimo de 0,1 m³) |
| Fuente | Datos del propio bloque |
| Estado | confirmado |

Factor 1600. CBM 427 000 USD frente a unos 3400 en el mínimo de la correlación. Está emparentado con el supuesto de tamaños de demostración del documento, pero aquí dos campos del mismo bloque se contradicen.

```python
import equipment_costs as ec
fs, B, s = L("ethane_pfr"); b = B["R-101"]
print("volumen de la cinetica", b.reactor_volume_L/1000, "m3 | S costeado", b.S, "m3 | razon", b.S*1000/b.reactor_volume_L)
print("CBM con S = 80:", round(ec.bare_module_cost(b.eq_type, b.S, year_target=2024)["CBM"]), "| con el minimo de la correlacion 0,1 m3:", round(ec.bare_module_cost(b.eq_type, .1, year_target=2024)["CBM"]))
```

Salida:

```text
volumen de la cinetica 0.05 m3 | S costeado 80.0 m3 | razon 1600.0
CBM con S = 80: 426760 | con el minimo de la correlacion 0,1 m3: 3438
```

### G2-14 · haber_rec

| Campo | Valor |
|---|---|
| Corriente o equipo | F-101 |
| Valor actual | Acero al carbono a 400 °C, 200 bar y 110 bar de H₂ |
| Valor esperado | Acero aleado: el límite del acero al carbono es de 210 °C sin tratamiento térmico y 243 °C con él |
| Fuente | F4 (API RP 941 reproducida por AIChE), leído en el resultado de búsqueda |
| Estado | confirmado; falta abrir la figura para la dependencia con la presión |

La heurística del repo da SS304 al reactor y al separador vecinos, pero no al horno, que es el 65 % del ISBL (8,7 M USD).

```python
fs, B, s = L("haber_rec")
for e in se._costing(fs)["equipment"]: 
    if e["Tag"] in ("F-101","R-101","V-101"): print(e["Tag"], e["Material"], e["Material (origen)"], "FM", e["FM"], "P", e["P_op [bar]"], "CBM", round(e["CBM USD (2024)"]))
w = s["S-precal"].composition; h = w["hydrogen"]/2.016; print("S-precal", s["S-precal"].temperature, "C, pH2 =", 200*h/(h+w["nitrogen"]/28.014+w["ammonia"]/17.031), "bar")
```

Salida:

```text
F-101 CS default (CS) FM 1.0 P 200.0 CBM 8711973
R-101 SS304 heurística: H2 a alta P (≥50 bar) FM 2.5 P 200.0 CBM 2371990
V-101 SS304 heurística: H2 a alta P (≥50 bar) FM 2.5 P 200.0 CBM 674028
S-precal 400 C, pH2 = 109.93251557829231 bar
```

### G2-15 · rxn_flash_col

| Campo | Valor |
|---|---|
| Corriente o equipo | T-101, S-etanol |
| Valor actual | Vapor a 78 °C con 71 % molar de agua |
| Valor esperado | Rocío hacia 91–92 °C; a 78 °C condensa |
| Fuente | CoolProp: p(agua) = 0,711 bar frente a Psat = 0,437 bar; rocío NRTL 91,6 °C |
| Estado | confirmado |

78 °C es la T del azeótropo, no la de un destilado de 49 % en masa. No está en la tabla de D3.2 (el detector no resuelve esta mezcla). El R_min = 0 de T-101 sí es conocido (D3.1).

```python
import CoolProp.CoolProp as CP
fs, B, s = L("rxn_flash_col"); x = s["S-etanol"]; M = {"ethanol":46.069,"water":18.015,"co2":44.01,"glucose":180.16}
n = {c: v/M[c] for c, v in x.composition.items()}; y = n["water"]/sum(n.values())
print("S-etanol", x.phase, x.temperature, "C; p_agua =", y*x.pressure_bar, "bar > Psat agua =", CP.PropsSI("P","T",x.temperature+273.15,"Q",0,"Water")/1e5, "bar")
import nrtl; e = n["ethanol"]/(n["ethanol"]+n["water"]); print("rocio etanol-agua (NRTL, sin CO2)", nrtl.dew_point(["ethanol","water"], [e, 1-e], 1.013*(1-n["co2"]/sum(n.values())))[0]-273.15, "C")
```

Salida:

```text
S-etanol vapor 78 C; p_agua = 0.7105774366197563 bar > Psat agua = 0.4370296757597162 bar
rocio etanol-agua (NRTL, sin CO2) 91.57026361871027 C
```

### G2-16 · dist_eth_az

| Campo | Valor |
|---|---|
| Corriente o equipo | E-103 |
| Valor actual | Un «kettle reboiler» que enfría el fondo de 100 a 45 °C con agua; CBM 717 600 USD, 47 % del ISBL |
| Valor esperado | Un enfriador líquido-líquido: 174 600 USD con cabezal flotante y la misma área |
| Fuente | Correlaciones de costo del repo |
| Estado | confirmado |

El nombre sugiere que quiso ser el rehervidor de T-101, que falta (G2-06).

```python
import equipment_costs as ec
fs, B, s = L("dist_eth_az"); b = B["E-103"]; c = se._costing(fs); u = [x for x in c["utilities_summary"] if x[0] == "E-103"]
cb = [e["CBM USD (2024)"] for e in c["equipment"] if e["Tag"] == "E-103"][0]
print(b.eq_type, "enfria", s["S-fondo-liq"].temperature, "->", s["S-bottom"].temperature, "C, duty", b.duty, u, "CBM", round(cb), "=", round(100*cb/c["isbl_usd"]), "% del ISBL")
print("floating head de la misma area:", round(ec.bare_module_cost("Heat exch. — floating head", b.S, year_target=2024)["CBM"]))
```

Salida:

```text
Heat exch. — kettle reboiler enfria 100 -> 45 C, duty -63.903157346773966 [['E-103', 'cooling_water', 'tm', 31988.094763299425, 9596.428428989828]] CBM 717582 = 47 % del ISBL
floating head de la misma area: 174601
```

### G2-17 · dist_eth_az

| Campo | Valor |
|---|---|
| Corriente o equipo | `opex_extras` |
| Valor actual | Vapor MP a 12 USD/t y agua a 0,05 USD/t |
| Valor esperado | 25 y 0,30 USD/t, los del perfil PE_2024 con que se cobran los otros equipos |
| Fuente | `econ_defaults.UTILITY_PRICES` |
| Estado | confirmado (incoherencia interna) |

Dos precios para el mismo servicio en un mismo ejemplo. La diferencia, 85 000 USD/a, supera todo el CUT actual (78 850). Con qué precio quedarse es decisión de Karma.

```python
import econ_defaults as ed
fs, B, s = L("dist_eth_az"); p = ed.get_utility_prices(); print("perfil: vapor MP", p["steam_MP"]["price"], "agua", p["cooling_water"]["price"])
d = 0
for x in fs.opex_extras:
    q = p["steam_MP" if "Vapor" in x["name"] else "cooling_water"]["price"]; d += x["flowrate"]*(q-x["price_usd_per_unit"]); print(x["name"], x["flowrate"], x["price_usd_per_unit"])
print("diferencia USD/a", d, "| CUT actual", se._economics(fs, None)["opex_usd_yr"]["cut"])
```

Salida:

```text
perfil: vapor MP 25.0 agua 0.3
Vapor MP (reboiler) 5000.0 12.0
Agua de enfriamiento (condensador) 80000.0 0.05
diferencia USD/a 85000.0 | CUT actual 78849.71050706405
```

## Hallazgos confirmados — Gravedad baja

### G2-18 · rxn_flash_col

| Campo | Valor |
|---|---|
| Corriente o equipo | V-101 |
| Valor actual | 31,2 kW aportados al flash a T fija, sin servicio |
| Valor esperado | Calor cobrado o un calentador previo |
| Fuente | Latente de agua y etanol evaporados: 39 kW con CoolProp |
| Estado | confirmado |

El código llama «adiabático» a un flash que fija T = 360 K y necesita calor.

```python
fs, B, s = L("rxn_flash_col"); print("V-101 duty", B["V-101"].duty, "kW | servicios:", [u[0] for u in se._costing(fs)["utilities_summary"]])
import CoolProp.CoolProp as CP
v = s["S-CO2-vapor"]; q = sum(v.mass_flow*v.composition[c]/T_A*(CP.PropsSI("H","T",360.15,"Q",1,f)-CP.PropsSI("H","T",360.15,"Q",0,f))/1e3 for c, f in (("water","Water"),("ethanol","Ethanol")))
print("latente del agua y etanol evaporados [kW]", q)
```

Salida:

```text
V-101 duty 31.177729469949313 kW | servicios: ['R-101', 'E-101', 'T-101']
latente del agua y etanol evaporados [kW] 39.21108710619108
```

### G2-19 · smr_eq, ethane_pfr

| Campo | Valor |
|---|---|
| Corriente o equipo | F-101 |
| Valor actual | ΔP declarada −0,3 bar; entrada y salida iguales (25 y 2 bar) |
| Valor esperado | 24,7 y 1,7 bar |
| Fuente | Dato del propio bloque; en hydraulic la ΔP de E-101 sí se aplica |
| Estado | confirmado |

La pérdida declarada se ignora sin aviso.

```python
for k, a, b in (("smr_eq","S-mix","S-precal"), ("ethane_pfr","S-C2H6-k","S-precal"), ("hydraulic","S-pumped","S-cooled")):
    fs, B, s = L(k); e = B["E-101" if k == "hydraulic" else "F-101"]; print(k, e.name, "delta_p declarado", e.delta_p_bar, "| P entra", s[a].pressure_bar, "sale", s[b].pressure_bar)
```

Salida:

```text
smr_eq F-101 delta_p declarado -0.3 | P entra 25.0 sale 25.0
ethane_pfr F-101 delta_p declarado -0.3 | P entra 2.0 sale 2.0
hydraulic E-101 delta_p declarado -0.5 | P entra 4.8 sale 4.3
```

### G2-20 · dist_eth_az

| Campo | Valor |
|---|---|
| Corriente o equipo | T-101 |
| Valor actual | Salen 1204,9 t/a de etanol y entran 1200 |
| Valor esperado | Balance cerrado por componente |
| Fuente | Balance de masa |
| Estado | confirmado |

+0,41 % de etanol creado y −0,06 % de agua: composiciones fijadas a mano.

```python
fs, B, s = L("dist_eth_az"); m = lambda n, c: s[n].mass_flow*s[n].composition.get(c, 0)
for c in ("ethanol", "water"): print(c, "entra", m("S-caldo", c), "sale", m("S-distillate", c)+m("S-bottom", c), "t/a")
```

Salida:

```text
ethanol entra 1200.0 sale 1204.868 t/a
water entra 8800.0 sale 8795.132 t/a
```

### G2-21 · hydraulic, dist_eth_az, rxn_flash_col

| Campo | Valor |
|---|---|
| Corriente o equipo | P-101 |
| Valor actual | hydraulic: +1 °C con 0,08 kW. dist_eth_az: +2 °C sin trabajo ni ΔP. rxn_flash_col: ΔP = 0 |
| Valor esperado | +0,04 °C en hydraulic; una bomba con ΔP real en los otros dos |
| Fuente | CoolProp |
| Estado | confirmado |

Las bombas de dist_eth_az (5 kW) y rxn_flash_col (15 kW) se costean, pero no bombean ni consumen.

```python
import CoolProp.CoolProp as CP
fs, B, s = L("hydraulic"); m = s["S-feed"].mass_flow/T_A; h = lambda T, p: CP.PropsSI("H","T",T+273.15,"P",p*1e5,"Water")
print("hydraulic P-101 duty", B["P-101"].duty, "kW | calentar", s["S-feed"].temperature, "->", s["S-pumped"].temperature, "C pide", m*(h(26,4.8)-h(25,1.013))/1e3, "kW | T coherente", CP.PropsSI("T","H",h(25,1.013)+B["P-101"].duty*1e3/m,"P",4.8e5,"Water")-273.15)
for k in ("dist_eth_az", "rxn_flash_col"): 
    fs, B, s = L(k); b = B["P-101"]; i = [x for x in s.values() if x.dst == b.id][0]; o = [x for x in s.values() if x.src == b.id][0]
    print(k, "P-101: S", b.S, "kW, duty", b.duty, ", P", i.pressure_bar, "->", o.pressure_bar, ", T", i.temperature, "->", o.temperature)
```

Salida:

```text
hydraulic P-101 duty 0.08058912075519346 kW | calentar 25.0 -> 26 C pide 0.7183314595070021 kW | T coherente 25.037715935368112
dist_eth_az P-101: S 5.0 kW, duty 0.0 , P 1.013 -> 1.013 , T 30 -> 32
rxn_flash_col P-101: S 15.0 kW, duty 0.0 , P 1.013 -> 1.013 , T 30 -> 30
```

### G2-22 · smr_eq, haber_rec, bypass

| Campo | Valor |
|---|---|
| Corriente o equipo | M-101 |
| Valor actual | Mezcladores estáticos que pagan servicio: −0,83, +4,39 y −0,63 kW |
| Valor esperado | Adiabáticos: duty 0 y T de mezcla calculada |
| Fuente | Primera ley |
| Estado | confirmado |

Residuo de fijar la T de mezcla. haber_rec paga 1397 USD/a de vapor antes del factor. El duty residual ya se comenta en A2.4 y D1; el cobro, no.

```python
for k in ("smr_eq", "haber_rec", "bypass"):
    fs, B, s = L(k); print(k, B["M-101"].eq_type, "duty", round(B["M-101"].duty,2), "kW", [u for u in se._costing(fs)["utilities_summary"] if u[0] == "M-101"])
```

Salida:

```text
smr_eq Mixer — static duty -0.83 kW [['M-101', 'cooling_water', 'tm', 416.56839920240077, 124.97051976072022]]
haber_rec Mixer — static duty 4.39 kW [['M-101', 'steam_LP', 'tm', 69.85857803181153, 1397.1715606362307]]
bypass Mixer — static duty -0.63 kW [['M-101', 'cooling_water', 'tm', 315.09970756360883, 94.52991226908264]]
```

### G2-23 · los seis del grupo 2

| Campo | Valor |
|---|---|
| Corriente o equipo | `docs/ANALISIS_GRUPO2` |
| Valor actual | El documento ya no reproduce ISBL ni NPV; por ejemplo hydraulic 1,0 M y −6,42 M USD |
| Valor esperado | 0,58 M y −5,60 M USD hoy |
| Fuente | Corrida actual |
| Estado | confirmado |

El veredicto (INVIABLE) no cambia en ninguno.

```python
doc = dict(smr_eq=(10.2,-25981757), ethane_pfr=(6.4,-17989311), haber_rec=(13.9,-32512000), dist_eth_az=(2.1,-9653699), rxn_flash_col=(3.5,-14257603), hydraulic=(1.0,-6417282))
for k, (i, v) in doc.items():
    fs, B, s = L(k); e = se._economics(fs, None); print(k, "ISBL doc", i, "hoy", round(e["capex"]["isbl_usd"]/1e6,2), "M | NPV doc", v, "hoy", round(e["NPV_usd"]))
```

Salida:

```text
smr_eq ISBL doc 10.2 hoy 9.56 M | NPV doc -25981757 hoy -24444054
ethane_pfr ISBL doc 6.4 hoy 6.22 M | NPV doc -17989311 hoy -17678504
haber_rec ISBL doc 13.9 hoy 13.48 M | NPV doc -32512000 hoy -32013268
dist_eth_az ISBL doc 2.1 hoy 1.53 M | NPV doc -9653699 hoy -8427207
rxn_flash_col ISBL doc 3.5 hoy 3.06 M | NPV doc -14257603 hoy -12841346
hydraulic ISBL doc 1.0 hoy 0.58 M | NPV doc -6417282 hoy -5595937
```

## No confirmados

| ID | Ejemplo | Observación | Qué falta |
|---|---|---|---|
| G2-N1 | ethane_pfr | Selectividad del 100 % a etileno y alimentación sin vapor de dilución. El propio `data/reactions_db.md` habla de «>80 %» y de 0,3–0,4 de vapor/hidrocarburo. | Una tabla publicada de rendimientos de craqueo de etano. |
| G2-N2 | haber_rec, smr_eq, ethane_pfr | Compresores centrífugos de 87, 25 y 2,6 kW; a ese caudal (0,03 kg/s) lo normal sería uno alternativo. | Una carta de selección de compresores con fuente. |
| G2-N3 | todos | Precios de tolueno (700/705), benceno (800/810), hexano (820), amoniaco (750), etileno (900) y etanol (900 USD/t). Son del orden de los precios de mercado que recordamos, de memoria y sin verificar. | Precios publicados con fecha. |
| G2-N4 | rxn_flash_col | El fermentador a 30 °C se enfría con refrigerante a 8 USD/t; en planta suele bastar agua de torre si está más fría que 30 °C. El repo supone agua a 30 °C, así que su elección es coherente. | Una fuente de práctica industrial y la temperatura local del agua. |
| G2-N5 | smr_eq | Vapor comprado a 12 USD/t a 25 bar, cuando el perfil vende el de 11 barg a 25 USD/t. | Decidir si es un precio interno; no hay fuente en el JSON. |

## Ya conocidos (comprobados, no se cuentan arriba)

| Ejemplo | Observación | Dónde está |
|---|---|---|
| feed_effluent, hen | Tolueno y benceno líquidos por debajo de su presión de saturación (16,7 y 34,1 bar con CoolProp) | Lo resuelve el PR #197. Con sus JSON los dos salen `ok` y sin fase imposible. |
| reformer_whb | S-frio declarado vapor; faltan 38 MW de condensación en E-202 (−11,6 MW; −50,0 MW con CoolProp) | Lo resuelve el PR #197 (−50,1 MW). El agua de enfriamiento pasa de 1,74 a 7,52 M USD/a antes del factor 0,40, y el NPV de 31,3 a 18,8 M USD. |
| smr_eq | S-vapor a 200 °C y 25 bar, bajo su T de saturación (224 °C) | D3.6; decisión de Karma |
| haber_rec | Gas con 49,7 % en masa de NH₃ a 40 °C; purga a 40 °C cuando el cálculo da −24 °C | D3.6 y D1 §5.4 |
| rxn_flash_col | R_min recortado a 0 en T-101 | D3.1 |
| bypass, feed_effluent, haber_rec, hen | Hornos que pagan vapor en vez de gas, incluso hasta 400 °C con vapor de 252 °C | Pregunta a Karma en el PR #194 |
| varios | Equipos fijados fuera del rango de su correlación de costo | PR #192 y avisos de `purchased_cost` |
| ethane_pfr | E-101 es un aeroenfriador que genera vapor de 40 bar | Asignado a propósito en `AUDITORIA_HARDCODEO_2026.md`; el tipo de equipo no corresponde a una caldera |

## Supuestos declarados que no son errores

- Tamaños de demostración desproporcionados para 1000 t/a en los seis del grupo 2, con inviabilidad económica por escala (`docs/ANALISIS_GRUPO2`).
- Venta de mezclas sin separar en `ethane_pfr`, `rxn_flash_col` y `smr_eq` (mismo documento).
- Vapor generado desde agua ya saturada (`steam_utilities.py`). En `reformer_whb` importa: con agua a 105 °C cada kg pide 2358 kJ en vez de 1720, un 27 % menos de vapor vendido.
- `reformer_whb` no lleva reacción (se presenta como tren de calor) y su alimentación no tiene precio.

## Fuentes

- **F1.** NIST Chemistry WebBook, «Gas phase thermochemistry data», ecuación de Shomate (Chase 1998), abierto el 2026-12-25: `https://webbook.nist.gov/cgi/cbook.cgi?ID=C74828&Units=SI&Mask=1` (CH₄) y el mismo enlace con C7732185 (H₂O), C630080 (CO), C1333740 (H₂), C124389 (CO₂), C7664417 (NH₃) y C7727379 (N₂).
- **F2.** Tesis de South Dakota State University, `https://openprairie.sdstate.edu/etd/4174`. El dato se leyó en el resultado de búsqueda («averaged 3.88 megajoules per liter (13,900 Btu per gallon) of anhydrous-equivalent ethanol»); la página no se pudo abrir. Solo se usa como orden de magnitud.
- **F3.** Regla de 10 °F de aproximación en carcasa y tubos: copia en Scribd de un manual sin identificar, vista en el resultado de búsqueda. Es una fuente débil; G2-08 no depende de ella.
- **F4.** AIChE, *CEP*, `https://www.aiche.org/sites/default/files/cep/20210424.pdf`. Límites leídos en el resultado de búsqueda («Carbon steel with no PWHT: 410°F (210°C); carbon steel with PWHT: 470°F (243°C)»); el PDF no se pudo abrir (host bloqueado) y falta la página.
- **Cálculo.** CoolProp y los paquetes `thermo` y `chemicals` (Cp TRC; ΔHf y S° de sus tablas).

## Lo que no se revisó

- La comparación con las correlaciones de Turton o Sinnott en el libro: los costos se contrastaron solo por coherencia interna.
- Los demás ejemplos con fase vacía (G2-07) o con reactores que usan la K extrapolada (G2-01): se señalan, no se midieron.
- El efecto de corregir la K sobre el resto de `smr_eq` y `haber_rec`, que tienen masas y composiciones fijadas.
- El modo transitorio y la interfaz.

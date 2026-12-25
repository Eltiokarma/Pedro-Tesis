# Auditoría de ejemplos — Grupo 2: reactores, solver y casos sin grupo

Fecha: 2026-12-25. Commit base: `eda2553`. Solo lectura: no se corrigió código ni ejemplos.

## 1. Alcance y método

Once ejemplos: `smr_eq`, `ethane_pfr`, `haber_rec`, `dist_eth_az`, `rxn_flash_col`
e `hydraulic` (los de `docs/ANALISIS_GRUPO2_REACTORES_SOLVER.md`) más `parallel`,
`pfr`, `nested_recycle`, `sidedraw` y `agitated_blend`, que no tenían grupo.

- Cada uno se corrió con `python simulate_cli.py data/examples/<clave>.json --economics`
  y se leyeron corrientes, bloques, costos, servicios y `opex_extras`.
- Los equilibrios, la fase, el pinch y los servicios se recalcularon por separado.
- Todos los fragmentos de abajo se corrieron desde la raíz del repo con el entorno del
  proyecto; la salida que sigue a cada uno es la que dieron. En todos los fragmentos hay
  que tener la raíz del repo en `PYTHONPATH` (`PYTHONPATH=. python -W ignore - <<'E' … E`).
- Los servicios se calculan con 8 760 h/año (`equipment_ports.utility_consumption`).

**Fuentes externas abiertas** (descargadas el 2026-12-25):

| Clave | Fuente | Qué se usó |
|---|---|---|
| [NIST] | NIST Chemistry WebBook, `https://webbook.nist.gov/cgi/cbook.cgi?ID=<CAS>&Units=SI&Mask=1`, «Gas phase thermochemistry data»: CH₄ (C74828), H₂O (C7732185), CO (C630080), CO₂ (C124389), H₂ (C1333740), N₂ (C7727379), NH₃ (C7664417), C₂H₄ (C74851), C₂H₆ (C74840) | Shomate (Chase, 1998) y, para C₂H₆, ΔfH° = −84,0 kJ/mol y la tabla de Cp de Gurvich |
| [DOE-ALT] | DOE, *Final Report: Evaluation of Alternative Technologies for Ethylene, Caustic-Chlorine, Ethylene Oxide, Ammonia, and Terephthalic Acid* (2007), `https://www.energy.gov/sites/prod/files/2013/11/f4/alt_tech_pub.pdf` | Texto y tablas de corrientes; la página se da como «PDF n (impresa m)» |
| [DOE-ST15] | DOE, *Steam Tip Sheet #15, Benchmark the Fuel Cost of Steam Generation*, `https://www.energy.gov/sites/prod/files/2014/05/f16/steam15_benchmark.pdf`, págs. 1 y 2 | Método del costo del vapor y eficiencia de caldera de 85,7 % con gas natural |
| [DOE-SMR] | DOE, *Hydrogen Production: Natural Gas Reforming*, `https://www.energy.gov/cmei/fuels/hydrogen-production-natural-gas-reforming` | Rango 700–1 000 °C y 3–25 bar |

Cuando el valor esperado sale de un cálculo (NIST, IF97, NRTL del repo) o de una
contradicción del propio ejemplo, se dice en «Fuente». Dato que no es de NIST: la entropía
S°₂₉₈ del etano (229,2 J/mol·K) viene de la biblioteca `chemicals`.

## 2. Los once ejemplos

| Ejemplo | Estado | Veredicto |
|---|---|---|
| `smr_eq` | ok | T y P dentro de rango [DOE-SMR], pero la conversión de CH₄ (48,6 %) está muy bajo el equilibrio (75 %). Vende su vapor al doble de lo que paga por él (G2-01, 03, 05, 11, 15, 17). |
| `ethane_pfr` | ok | Balance de masa correcto. Su «límite de equilibrio» está subestimado (50,8 % contra 68,3 %) y paga un reactor 1 600 veces mayor que el de la cinética (G2-01, 05, 07, 11, 18). |
| `haber_rec` | warning | Rebasa el equilibrio (40,8 % molar de NH₃ contra ≈ 32 %), no cobra el enfriamiento de 277 kW del lazo y calienta a 400 °C con vapor de 252 °C (G2-01, 03, 05, 06, 15). |
| `dist_eth_az` | ok | Saca etanol casi azeotrópico de una columna sin reflujo ni rehervidor (G2-04, 11, 16, 17). |
| `rxn_flash_col` | warning | Pierde el 43 % del etanol y el producto es un «vapor» 14 K bajo su rocío (G2-03, 05, 08, 09, 16). |
| `hydraulic` | ok | Hidráulica y potencia de bomba correctas (60 W hidráulicos / 0,75 = 81 W). Equipos muy sobredimensionados y descuento térmico sin fuente de calor (G2-05, 12, 16; §3.1). |
| `parallel` | ok | Balances y bomba limpios. Los dos CSTR no tienen reacción y el producto es la alimentación (G2-12). |
| `pfr` | ok | Balances y bomba limpios. El PFR no tiene reacción (G2-12). |
| `nested_recycle` | ok | Balance de masa correcto. El 58 % del ISBL es un divisor de vapor costeado como recipiente de 436 m³ (G2-10, 12); T de 289 °C ya conocida. |
| `sidedraw` | ok | Balance por componente correcto. 2 600 kW que nadie paga y una columna de 0,59 m³ (G2-02, 13); T de 338–366 °C ya conocidas. |
| `agitated_blend` | ok | Balance limpio. Ninguna corriente tiene precio y el agitador no consume electricidad (G2-14). |

## 3. Hallazgos confirmados

### Gravedad alta

#### G2-01 — Los tres reactores de equilibrio usan una K sin ΔCp: `smr_eq`, `ethane_pfr` y `haber_rec` dan conversiones falsas

- **Equipos:** R-101 de los tres ejemplos (R003 y R002 a 1 100 K; R011 a 1 100 K; R004 a 700 K).
- **Causa:** `Reaction.keq_vant_hoff` (`reactions_db.py:282`) usa ln K = A + B/T, que supone
  ΔCp = 0, y lo aplica a 400–800 K de la referencia. El propio docstring avisa que «el error
  crece a alta T», y `data/reactions_db.md` recomienda esta forma solo cerca de 298 K (para producción prefiere la forma con Cp en polinomio). En
  cambio, el calor de reacción sí se corrige con ΔCp (`dh_rxn_kJ_mol`): K y ΔH no concuerdan.

| Ejemplo | Magnitud | Actual | Esperado |
|---|---|---|---|
| `smr_eq` | K_p de R003 (reformado), 1 100 K | 27,4 | 311 |
| `smr_eq` | K de R002 (WGS), 1 100 K | 0,574 | 0,989 |
| `smr_eq` | Conversión de CH₄, S-syngas-hot (25 bar, H₂O/CH₄ = 3,0) | 48,6 % | 75,0 % |
| `smr_eq` | CH₄ en gas seco | 19,2 % molar | 7,0 % molar |
| `smr_eq` | H₂ producido | 210 t/año | 323 t/año |
| `ethane_pfr` | K_p de R011, 1 100 K | 0,697 bar | 1,75 bar |
| `ethane_pfr` | Conversión límite, S-cracked (2 bar) | 50,8 % | 68,3 % |
| `haber_rec` | K_p de R004, 700 K | 3,22·10⁻⁴ bar⁻² | 8,75·10⁻⁵ bar⁻² |
| `haber_rec` | NH₃ en S-rx-out (200 bar) | 40,8 % molar | 29,9 % (gas ideal); 32,3 % con φ de Peng-Robinson |

  En `ethane_pfr` se comparan los límites de equilibrio de la reacción única que el ejemplo
  declara; con 50 L la cinética llega a ese límite. El reactor de `haber_rec` está
  **al otro lado** del equilibrio: Q/K = 3,7, así que a esas condiciones el NH₃ se
  descompondría. Mueve composiciones, duty, reciclo e ingresos de los tres ejemplos.
- **Fuente:** cálculo con ΔG° de [NIST]; φ con `eos.py` del repo (k_ij = 0).
  [DOE-ALT], PDF 103 (impresa 98), da como contraste 14,8 % molar de NH₃ a la salida del
  convertidor (776,9 °F, 3 626 psi: 95 003 lb/h ÷ 17,03 entre 37 616 lbmol/h); es un caso
  simulado con inertes, no el equilibrio.
- **Reproducir:**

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

Salida:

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

- **¿Ya documentado?** La simplificación, sí (docstring y `data/reactions_db.md`). Su efecto en estos
  ejemplos no aparece en ningún documento ni PR revisado.

#### G2-02 — `sidedraw`: el rehervidor de 2 600 kW no se cobra

- **Equipo:** T-101, `duty` fijo de 2 600 kW.
- **Actual:** el único servicio del ejemplo es la electricidad de la bomba, 603 USD/año.
- **Esperado:** 2 600 kW con vapor LP del propio repo (Δh = 2 086,7 kJ/kg, η = 0,95, 20 USD/t)
  son 41 362 t/año, **827 231 USD/año** (330 892 con el factor 0,40 de G2-05). El margen
  de materiales del ejemplo es de 1 860 000 USD/año. Tampoco hay condensador que retire ese calor.
- **Causa:** `compute_utilities_from_duties` salta todo bloque con `splitter_active`
  (`flowsheet_export.py`), aunque el duty esté fijado por el usuario.
- **Fuente:** contradicción interna (duty y tarifas del propio ejemplo).
- **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe, equipment_ports as ep
fs, B, S = run("sidedraw"); rows, summ = fe.compute_utilities_from_duties(fs)
print("T-101 duty", B["T-101"].duty, "kW | servicios cobrados:", [(s[0], s[1], round(s[4])) for s in summ])
t = ep.utility_consumption("steam_LP", B["T-101"].duty); print(f"vapor LP {t:.0f} t/a, {20*t:.0f} USD/a; con x0,40: {8*t:.0f}")
```

Salida:

```text
T-101 duty 2600.0 kW | servicios cobrados: [('P-101', 'electricity', 603)]
vapor LP 41362 t/a, 827231 USD/a; con x0,40: 330892
```

- **¿Ya documentado?** El PR #197 (D3.7) ya explica con este duty las salidas a 338–366 °C. Que
  no se cobre no consta en lo revisado.

#### G2-03 — `haber_rec`: V-101 enfría 277 kW de 427 a 40 °C sin intercambiador ni servicio

- **Equipo:** V-101 (recipiente vertical) entre S-rx-out (427 °C) y S-gases/S-NH3 (40 °C).
- **Actual:** duty de −276,7 kW, el mayor del ejemplo; 0 USD/año y ningún intercambiador en el costo.
- **Esperado:** el calor tiene que salir por un equipo. Con el agua de enfriamiento del repo
  (63 kJ/kg, 0,30 USD/t) son 138 533 t/año y **41 560 USD/año** antes del factor 0,40; hoy todos
  los servicios netos del ejemplo suman 124 443 USD/año. Además, 40 °C con agua de enfriamiento
  no basta para bajar el NH₃ del reciclo (véase §3.1). Una planta real recupera ese calor:
  F-101 pide 222 kW para precalentar de 48 a 400 °C mientras V-101 tira 277 kW.
- **Mismo patrón, menor:**

| Ejemplo | Bloque | Duty (kW) | Se cobra |
|---|---|---|---|
| `nested_recycle` | V-101 (flash) | +137,4 | nada (parte viene de la T de 289 °C ya conocida) |
| `dist_eth_az` | T-101 | +52,9 | nada automático (véase G2-04) |
| `rxn_flash_col` | V-101 (flash) | +31,2 | nada |
| `smr_eq` | V-101 | −30,3 | nada |

- **Causa:** la misma función salta recipientes, torres y flashes por suponerlos adiabáticos;
  el balance muestra que no lo son.
- **Fuente:** contradicción interna (balance de energía del solver contra tabla de servicios).
- **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe, equipment_ports as ep
for k in ("haber_rec", "nested_recycle", "dist_eth_az", "rxn_flash_col", "smr_eq"):
    fs, B, S = run(k); rows, summ = fe.compute_utilities_from_duties(fs); cob = {s[0] for s in summ}
    print(k, [(b.name, round(b.duty, 1)) for b in B.values() if abs(b.duty) > 1 and b.name not in cob])
    if k == "haber_rec": print("  servicios netos", round(sum(r["flowrate"]*r["price_usd_per_unit"] for r in rows)), "USD/a")
t = ep.utility_consumption("cooling_water", 276.75); print(f"V-101 haber: {t:.0f} t/a de agua, {0.3*t:.0f} USD/a")
```

Salida:

```text
haber_rec [('V-101', -276.7)]
  servicios netos 124443 USD/a
nested_recycle [('V-101', 137.4)]
dist_eth_az [('T-101', 52.9)]
rxn_flash_col [('V-101', 31.2)]
smr_eq [('V-101', -30.3)]
V-101 haber: 138533 t/a de agua, 41560 USD/a
```

- **¿Ya documentado?** No en lo revisado. El PR #194 cubre calderas, no este caso.

#### G2-04 — `dist_eth_az`: columna sin reflujo que entrega casi el azeótropo

- **Equipos:** T-101, E-102 (condensador), E-103 (`kettle reboiler`).
- **Actual:** todo el vapor de tope (1 242 t/año) sale como destilado: R = 0. E-102 retira 40,5 kW,
  lo justo para condensar y enfriar el producto. E-103, tipo rehervidor, tiene duty **−63,9 kW**: enfría
  el fondo de 100 a 45 °C y se cobra con agua de enfriamiento. T-101 (+52,9 kW) no se cobra.
- **Esperado:** de 12 a 95,6 % másico hace falta R_min ≈ **3,4** (pinch tangente en x ≈ 0,84) y un
  condensador de al menos **≈ 160 kW**, cuatro veces el actual; el calor de T-101 subiría de 53 a
  ≈ 176 kW. El producto (x = 0,895 molar) queda a dos puntos del azeótropo que predice el mismo
  NRTL (x = 0,914).
- **Matiz:** `opex_extras` declara 5 000 t/año de vapor MP para el rehervidor, del orden de 300 kW,
  un consumo creíble. El costo existe a mano, pero el balance, el duty y el área no lo reflejan.
- **Fuente:** cálculo con `nrtl.py` del repo y calor latente de CoolProp (supone caudal molar
  constante y mezcla ideal de latentes, 39,4 kJ/mol, y alimentación en su punto de burbuja; entra a 85 °C,
  algo subenfriada).
- **Reproducir:**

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

Salida:

```text
{'P-101': 0.0, 'E-101': 67.4, 'T-101': 52.9, 'E-102': -40.5, 'E-103': -63.9} tope 1242 destilado 1242
xD 0.895, azeotropo 0.914, pinch x 0.84, Rmin 3.43, latente 39.4 kJ/mol
condensador minimo 159 kW; T-101 con Rmin 176 kW
```

- **¿Ya documentado?** El análisis de julio habla de la «energética brutal de reboiler» del
  ejemplo; la falta de reflujo y el signo de E-103 no constan en lo revisado.

#### G2-05 — El factor de integración 0,40 borra el 60 % de la energía donde no hay calor que integrar

- **Ejemplos:** los seis con servicios térmicos (los del documento de julio); demostrable en `hydraulic`, `smr_eq` y `ethane_pfr`.
- **Actual y esperado:**
  - `hydraulic`: un solo calentador (9,27 kW) y ninguna corriente caliente. Se cobran 59,0 t/año de
    vapor; deben ser 147,5.
  - `smr_eq`: F-101 y R-101 necesitan 440 kW. El gas comprado (130,6 t/año, 50 MJ/kg, η = 0,85)
    entrega 176 kW. La única corriente capaz de cubrir el resto, el syngas de 827 a 200 °C, ya
    se vende entera como vapor MP (99 995 USD/año). Deben cobrarse 326,5 t/año de gas.
  - `ethane_pfr`: igual, 46,3 t/año de gas contra 115,8, con todo el calor de E-101 y E-102 ya exportado
    como vapor.
- **Efecto:** el CUT de `smr_eq` pasa de −31 016 USD/año (un ingreso) a +41 904 USD/año sin el factor.
- **Fuente:** contradicción interna: el mismo calor se cuenta como ahorro y como venta. El factor es
  un supuesto declarado en `econ_defaults.py` («planta moderna con Pinch razonable»), sin fuente.
- **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe
for k in ("hydraulic", "smr_eq", "ethane_pfr"):
    fs, B, S = run(k); rows, summ = fe.compute_utilities_from_duties(fs)
    for r in rows:
        if "HI" in r["name"]: print(k, r["name"], f"cobrado {r['flowrate']:.1f} t/a, sin factor {r['flowrate']/0.4:.1f}")
    if k == "smr_eq":
        g = next(r["flowrate"] for r in rows if "Fuel" in r["name"])
        print(f"  gas comprado = {g*50e6*.85/31.536e6:.0f} kW utiles; demanda F-101 + R-101 = {B['F-101'].duty+B['R-101'].duty:.0f} kW")
        c = sum(r["flowrate"]*r["price_usd_per_unit"] for r in rows)
        print(f"  servicios {c:.0f} USD/a; sin factor {sum(r['flowrate']*r['price_usd_per_unit']/(0.4 if 'HI' in r['name'] else 1) for r in rows):.0f}")
```

Salida:

```text
hydraulic Steam LP (5 barg) (PFD-util, HI×0.40) cobrado 59.0 t/a, sin factor 147.5
smr_eq Cooling water (PFD-util, HI×0.40) cobrado 31444.1 t/a, sin factor 78610.2
smr_eq Fuel gas (natural) (PFD-util, HI×0.40) cobrado 130.6 t/a, sin factor 326.5
  gas comprado = 176 kW utiles; demanda F-101 + R-101 = 440 kW
  servicios -31016 USD/a; sin factor 41904
ethane_pfr Fuel gas (natural) (PFD-util, HI×0.40) cobrado 46.3 t/a, sin factor 115.8
ethane_pfr Cooling water (PFD-util, HI×0.40) cobrado 4360.3 t/a, sin factor 10900.8
```

- **¿Ya documentado?** El supuesto está en el código; que se aplique sin comprobar si hay calor
  disponible no consta en lo revisado. El PR #194 conserva el factor.

### Gravedad media

#### G2-06 — `haber_rec`: F-101 calienta a 400 °C con vapor saturado a 252 °C

- **Equipo:** F-101 (`Fired heater — non-reformer`), S-mix 48,3 °C → S-precal 400 °C, 222,3 kW.
- **Actual:** servicio `steam_HP` (40 barg), 4 313 t/año, 120 770 USD/año antes del factor 0,40.
- **Esperado:** gas combustible, 164,9 t/año, **49 483 USD/año**, como en los hornos de `smr_eq` y
  `ethane_pfr`. El vapor saturado de 40 barg condensa a 251,8 °C y no puede llevar nada a 400 °C.
- **Causa:** `autoselect_heat_source` decide con la T **media** (224 °C < 260 °C), no con la de
  salida ni con el tipo de equipo.
- **Fuente:** IF97 (`steam_tables.py`) y segunda ley.
- **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe, equipment_ports as ep, steam_tables as st
fs, B, S = run("haber_rec"); b = B["F-101"]
print([s for s in fe.compute_utilities_from_duties(fs)[1] if s[0] == "F-101"], "T media", fe.block_avg_temperature(fs, b.id), "T salida", S["S-precal"].temperature)
print("Tsat a 41,013 bar:", round(st._tsat(4.1013)-273.15, 1), "C"); t = ep.utility_consumption("fuel_gas", b.duty)
print(f"con gas: {t:.1f} t/a, {300*t:.0f} USD/a")
```

Salida:

```text
[('F-101', 'steam_HP', 'tm', 4313.232100080489, 120770.49880225369)] T media 224.15 T salida 400
Tsat a 41,013 bar: 251.8 C
con gas: 164.9 t/a, 49483 USD/a
```

- **¿Ya documentado?** Misma función que corrige el PR #194, pero ese PR solo trata calderas y hornos
  que generan vapor; este no genera.

#### G2-07 — `ethane_pfr`: se cuestan 80 m³ para un reactor que la cinética resuelve con 0,05 m³

- **Equipo:** R-101: `S` = 80 m³ (fijado) y `reactor_volume_L` = 50 L.
- **Actual:** CBM de 426 760 USD para un recipiente enchaquetado de 80 m³ (también fuera del rango de la
  correlación, 0,1–35 m³). Con 80 m³ el gas estaría unos 18 minutos a 827 °C.
- **Esperado:** el mismo volumen en costo y en cinética: 0,05 m³, 0,7 s. La diferencia es de 1 600 veces.
- **Fuente:** contradicción interna del ejemplo.
- **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
fs, B, S = run("ethane_pfr"); b = B["R-101"]; s = S["S-cracked"]
M = dict(ethane=30.07, ethylene=28.054, hydrogen=2.016)
n = s.mass_flow*1e6/31.536e6*sum(w/M[c] for c, w in s.composition.items()); q = n*8.314*1100/(s.pressure_bar*1e5)
print("S", b.S, "m3; reactor_volume_L", b.reactor_volume_L, "->", b.S*1000/b.reactor_volume_L, "veces")
print(f"caudal de salida {q:.4f} m3/s; residencia {b.reactor_volume_L/1000/q:.2f} s contra {b.S/q/60:.1f} min")
```

Salida:

```text
S 80.0 m3; reactor_volume_L 50.0 -> 1600.0 veces
caudal de salida 0.0727 m3/s; residencia 0.69 s contra 18.3 min
```

- **¿Ya documentado?** El análisis de julio dice en general que los S son «de demostración»; no señala
  los dos volúmenes. El PR #192 trata el rango, no esto.

#### G2-08 — `rxn_flash_col`: S-etanol es «vapor» a 78 °C, 14 K por debajo de su punto de rocío

- **Corriente:** S-etanol, 78 °C (fijada), 1,013 bar, vapor, 49,1 % másico de etanol (28 % molar) y 70 %
  molar de agua.
- **Actual:** p parcial de agua de 0,711 bar contra una saturación de 0,437 bar a 78 °C.
- **Esperado:** rocío a **92 °C** (NRTL, sin CO₂). A 78 °C la corriente sería sobre todo líquida.
  78 °C es la T de tope de una columna que llega cerca del azeótropo; esta no llega.
- **Fuente:** `nrtl.py` e IF97 del repo.
- **Reproducir:**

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

Salida:

```text
vapor 78 1.013 {'ethanol': 0.281, 'water': 0.701, 'co2': 0.018}
p agua 0.711 bar; Psat(78 C) 0.437 bar
rocio sin CO2: 92.0 C
```

- **¿Ya documentado?** No: el detector `phase_saturation` no la marca y no está en la tabla de
  `docs/D3_EJEMPLOS_WARNING.md` ni en el PR #197. El R_min = 0 de esta columna sí es conocido (D3.1), y
  corregirlo cambiará la composición.

#### G2-09 — `rxn_flash_col`: solo el 57 % del etanol llega al producto, y se paga como si fuera puro

- **Corrientes:** S-fermentado trae 821,7 t/año de etanol; salen 468,0 en S-etanol, **270,9 (33 %)** en el
  venteo S-CO2-vapor y 82,7 en S-agua.
- **Causa:** V-101 hace el flash a 87 °C para sacar CO₂, y se lleva agua y etanol; el venteo es solo 40 %
  CO₂. El CO₂ se separaría a la T del fermentador (30 °C), antes de calentar.
- **Precio:** S-etanol al 49,1 % vale 900 USD/t, lo mismo que el 95,6 % de `dist_eth_az`. Por etanol
  contenido: 1 833 contra 941 USD/t. Al precio de `dist_eth_az`, los ingresos serían 440 600 USD/año en
  vez de 857 782, por debajo de los 800 000 de materia prima. Además es vapor a un tanque de 300 m³, sin
  condensador.
- **Fuente:** balance por componente y comparación entre ejemplos del repo.
- **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
S = run("rxn_flash_col")[2]; e = lambda n: S[n].mass_flow*S[n].composition["ethanol"]
for n in ("S-fermentado", "S-etanol", "S-CO2-vapor", "S-agua"): print(n, round(e(n), 1), f"t/a, {e(n)/e('S-fermentado'):.1%}")
w = S["S-etanol"].composition["ethanol"]; print(f"USD/t de etanol: {900/w:.0f} contra {900/.956:.0f}; ingreso a ese precio {e('S-etanol')*900/.956:.0f}")
```

Salida:

```text
S-fermentado 821.7 t/a, 100.0%
S-etanol 468.0 t/a, 57.0%
S-CO2-vapor 270.9 t/a, 33.0%
S-agua 82.7 t/a, 10.1%
USD/t de etanol: 1833 contra 941; ingreso a ese precio 440627
```

- **¿Ya documentado?** En parte: el análisis de julio dice «pierde etanol en ambos wastes» y que el
  producto sale a la mitad de pureza. Lo nuevo es la cuantía, la causa y el precio por contenido.

#### G2-10 — `nested_recycle`: un divisor de vapor de 436 m³ es el 58 % del ISBL

- **Equipo:** V-102 (`splitter_active`), que reparte 54 150 t/año de vapor entre purga y reciclo.
- **Actual:** S = 435,7 m³, CBM 2 197 116 USD.
- **Esperado:** el equipo que el catálogo del repo tiene para repartir, `Splitter — flow divider`, cuesta
  2 099 USD en `parallel` con 2,54 kg/s y daría 1 808 USD con los 1,72 kg/s de aquí.
- **Causa:** `size_vessel` da 5 minutos de residencia al caudal total, pensado para líquido, también si es gas.
- **Fuente:** contradicción interna.
- **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import equipment_costs as eq
fs, B, S = run("nested_recycle"); b = B["V-102"]; q = S["S-vap"].mass_flow*1000/31.536e6
print(f"V-102 S {b.S:.1f} m3, {q:.2f} kg/s de vapor, splitter_active {b.splitter_active}")
f = lambda *a: eq.bare_module_cost(*a, year_target=2024)["CBM"]
print(f"CBM recipiente {f(b.eq_type, b.S):.0f}; divisor {f('Splitter — flow divider', q):.0f}")
```

Salida:

```text
V-102 S 435.7 m3, 1.72 kg/s de vapor, splitter_active True
CBM recipiente 2197116; divisor 1808
```

- **¿Ya documentado?** El PR #192 menciona R-101 de este ejemplo por rango; V-102 no.

#### G2-11 — Un mismo servicio con dos precios, y el gas de F-101 cobrado dos veces

| Ejemplo | Actual | Esperado |
|---|---|---|
| `ethane_pfr` | «Gas natural (F-101 horno)» en `opex_extras` (200 t/año a 180 USD/t = 36 000) **y** F-101 en la tabla automática (37,0 t/año a 300 USD/t) | Una sola vez. El duty de F-101 pide 37 t/año, no 200 |
| `dist_eth_az` | Agua de condensador en `opex_extras` (80 000 t a 0,05 USD/t) **y** E-102 en la automática (20 286 t a 0,30 USD/t) | Una sola vez y un solo precio |
| `smr_eq` | Compra S-vapor a 25 bar por **12 USD/t** y vende vapor de 11 barg a **25 USD/t** | El vapor comprado, de más presión, no puede valer la mitad que el vendido |
| `dist_eth_az` | Vapor MP a 12 USD/t en `opex_extras`; la tabla del repo dice 25 | Un solo precio |

  Solo el combustible para hacer 1 t de vapor saturado a 25 bar desde agua a 25 °C cuesta 16,2 USD con el gas
  de 300 USD/t del repo y caldera perfecta; 18,9 USD con el 85,7 % de [DOE-ST15]. Los 12 USD/t quedan
  por debajo del combustible. Al precio MP del repo, S-vapor costaría 84 250 USD/año en vez de 40 440.
- **Fuente:** contradicción interna; IF97; método y eficiencia de [DOE-ST15], págs. 1 y 2.
- **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe, steam_tables as st
for k in ("ethane_pfr", "dist_eth_az", "smr_eq"):
    d = json.load(open(f"data/examples/{k}.json")); print(k, [(o["name"], o["flowrate"], o["price_usd_per_unit"]) for o in d["opex_extras"] if o["stream"] == "Utilities"])
    fs, B, S = run(k); print("   auto:", [(s[0], s[1], round(s[3], 1), round(s[4])) for s in fe.compute_utilities_from_duties(fs)[1] if s[0] in ("F-101", "E-102", "E-101")])
print("S-vapor", S["S-vapor"].price_usd_per_tm, "USD/t a", S["S-vapor"].pressure_bar, "bar,", S["S-vapor"].mass_flow, "t/a")
from CoolProp.CoolProp import PropsSI
dh = (PropsSI("H","P",25e5,"Q",1,"Water")-PropsSI("H","T",298.15,"P",25e5,"Water"))/1e6
print(f"combustible por t de vapor: {dh:.3f} GJ; {dh*300/50:.1f} USD (eta 1); {dh*300/50/.857:.1f} USD (eta 0,857)")
```

Salida:

```text
ethane_pfr [('Gas natural (F-101 horno)', 200.0, 180.0)]
   auto: [('F-101', 'fuel_gas', 37.0, 11092), ('E-101', 'bfw_to_steam_HP', 816.9, -22873), ('E-102', 'bfw_to_steam_MP', 137.4, -3435)]
dist_eth_az [('Vapor MP (reboiler)', 5000.0, 12.0), ('Agua de enfriamiento (condensador)', 80000.0, 0.05)]
   auto: [('E-101', 'steam_LP', 1072.1, 21442), ('E-102', 'cooling_water', 20285.7, 6086)]
smr_eq []
   auto: [('F-101', 'fuel_gas', 109.3, 32794), ('E-101', 'bfw_to_steam_MP', 4000.0, -100000)]
S-vapor 12.0 USD/t a 25.0 bar, 3370 t/a
combustible por t de vapor: 2.695 GJ; 16.2 USD (eta 1); 18.9 USD (eta 0,857)
```

- **¿Ya documentado?** El PR #194 quita el doble combustible de `rankine` e `industrial`; estos no.

#### G2-12 — Producto idéntico a la alimentación vendido más caro

| Ejemplo | Alimentación → producto | Sobreprecio |
|---|---|---|
| `parallel` | etanol puro, 25 °C, 400 → 450 USD/t, tras dos CSTR sin reacción | 4 000 000 USD/año |
| `pfr` | etilenglicol puro, 25 °C, 500 → 520 USD/t, tras un PFR sin reacción | 1 200 000 USD/año |
| `hydraulic` | agua, 80 → 120 USD/t, por calentarla de 25 a 40 °C | 200 000 USD/año |
| `nested_recycle` | metanol al 50 % a 300 → **45,6 %** a 380 USD/t, tras un CSTR sin reacción | producto más diluido y 27 % más caro |

- **Esperado:** sin transformación no hay valor añadido, o el reactor debe tener reacción. En
  `nested_recycle` la purga se lleva 2 108 de las 10 000 t/año de metanol sin ingreso ni costo.
- **Fuente:** contradicción interna (composición de entrada y salida).
- **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
for k, a, z in (("parallel", "S-feed", "S-out"), ("pfr", "S-feed", "S-out"), ("hydraulic", "S-feed", "S-product"), ("nested_recycle", "S-fresh", "S-prod")):
    fs, B, S = run(k); f = lambda s: (round(s.mass_flow), {c: round(w, 3) for c, w in s.composition.items()}, s.price_usd_per_tm)
    print(k, f(S[a]), "->", f(S[z]), "reacciones:", [b.reactions for b in B.values() if "Reactor" in b.eq_type])
p = S["S-purge"]; print("metanol en purga", round(p.mass_flow*p.composition["methanol"]), "t/a de", S["S-fresh"].mass_flow*.5)
```

Salida:

```text
parallel (80000, {'ethanol': 1.0}, 400) -> (80000, {'ethanol': 1.0}, 450) reacciones: [[], []]
pfr (60000, {'ethylene glycol': 1.0}, 500) -> (60000, {'ethylene glycol': 1.0}, 520) reacciones: [[]]
hydraulic (5000, {'water': 1.0}, 80.0) -> (5000, {'water': 1.0}, 120.0) reacciones: []
nested_recycle (20000, {'methanol': 0.5, 'water': 0.5}, 300) -> (17293, {'methanol': 0.456, 'water': 0.544}, 380) reacciones: [[]]
metanol en purga 2108 t/a de 10000.0
```

- **¿Ya documentado?** Solo `hydraulic` («no es un caso económico», análisis de julio).

#### G2-13 — Las columnas nunca usan `size_tower`: `sidedraw` cuesta una de 0,59 m³

- **Equipo:** T-101 de `sidedraw`, 50 000 t/año de metanol/etanol/agua en tres cortes.
- **Actual:** S = 0,595 m³, CBM 20 623 USD: 5 minutos de alimentación líquida.
- **Esperado:** el dimensionador de columnas del propio repo da **4,98 m³**, 8,4 veces más, y aún así
  es corto porque toma la alimentación líquida como si fuera el vapor de la columna.
- **Causa:** `Tower (column shell)` tiene categoría `Vessels`, así que `SIZER_BY_CAT` llama a
  `size_vessel`; ningún equipo del catálogo llega a `size_tower`.
- **Fuente:** contradicción interna del repo.
- **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import equipment_sizing as es, equipment_costs as eq
fs, B, S = run("sidedraw"); b = B["T-101"]
print("categoria", eq.EQUIPMENT_DATA[b.eq_type]["categoria"], "| S", round(b.S, 3), "| size_vessel", round(es.size_vessel(b, fs), 3), "| size_tower", round(es.size_tower(b, fs), 2))
print("equipos con categoria Towers:", [n for n, d in eq.EQUIPMENT_DATA.items() if d["categoria"] == "Towers"], "| por eq_type:", [n for n, f in es.SIZER_BY_EQTYPE.items() if f is es.size_tower])
```

Salida:

```text
categoria Vessels | S 0.595 | size_vessel 0.595 | size_tower 4.98
equipos con categoria Towers: [] | por eq_type: []
```

- **¿Ya documentado?** No en lo revisado.

### Gravedad baja

#### G2-14 — `agitated_blend`: economía sin precios y agitador sin consumo

- **Actual:** ninguna de las cinco corrientes tiene precio (ingresos y materia prima en 0) y aun así se emite
  NPV = −5,32 M USD «INVIABLE». MX-101 (5 kW) tiene duty 0 y no aparece en servicios.
- **Esperado:** con 5 kW en marcha continua, 51 529 kWh/año, **4 122 USD/año**, más de cinco veces los
  766 USD/año de las dos bombas; y un veredicto «sin precios», no «inviable». 5 kW puede ser el
  mínimo de la correlación y no la potencia real: el sizer pide 0,12 kW;
  hay que decidir cuál es la potencia, porque hoy se costean 5 kW y se consumen 0.
- **Fuente:** contradicción interna. **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import flowsheet_export as fe, equipment_ports as ep, equipment_sizing as es, equipment_costs as eq
fs, B, S = run("agitated_blend"); b = B["MX-101"]; print("precios", [s.price_usd_per_tm for s in S.values()], "| MX-101 S", b.S, "duty", b.duty)
rows, summ = fe.compute_utilities_from_duties(fs); print([(s[0], round(s[4])) for s in summ])
t = ep.utility_consumption("electricity", b.S); print(f"5 kW: {t:.0f} kWh/a, {.08*t:.0f} USD/a; sizer sin minimo: {es.SIZER_BY_CAT[eq.EQUIPMENT_DATA[b.eq_type]['categoria']](b, fs):.2f} kW")
import simulate_engine as se; e = se.simulate(json.load(open("data/examples/agitated_blend.json")), run_economics=True)["economics"]; print(e["opex_usd_yr"]["revenue"], round(e["NPV_usd"]), e["veredicto"])
```

Salida:

```text
precios [0.0, 0.0, 0.0, 0.0, 0.0] | MX-101 S 5 duty 0.0
[('P-101', 602), ('P-102', 165)]
5 kW: 51529 kWh/a, 4122 USD/a; sizer sin minimo: 0.12 kW
0.0 -5320747 INVIABLE
```


#### G2-15 — El calor de los interenfriadores no se cobra: `smr_eq` y `haber_rec`

- **Equipo:** K-101 en ambos. **Actual:** el solver calcula 16,0 y 61,9 kW de interenfriamiento
  (3 y 4 etapas) y no los pasa a servicios. **Esperado:** 8 005 y 30 991 t/año de agua de enfriamiento
  (2 401 y 9 297 USD/año antes del factor 0,40); tampoco se cuesta el intercambiador.
- **Fuente:** contradicción interna. **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
import equipment_ports as ep
for k in ("smr_eq", "haber_rec"):
    b = run(k)[1]["K-101"]; t = ep.utility_consumption("cooling_water", b._q_intercool_kW)
    print(k, "W", round(b.duty, 1), "kW, etapas", b._n_stages, ", Q interenfriado", round(b._q_intercool_kW, 1), f"kW -> {t:.0f} t/a, {.3*t:.0f} USD/a")
```

Salida:

```text
smr_eq W 24.7 kW, etapas 3 , Q interenfriado 16.0 kW -> 8005 t/a, 2401 USD/a
haber_rec W 87.3 kW, etapas 4 , Q interenfriado 61.9 kW -> 30991 t/a, 9297 USD/a
```


#### G2-16 — Bombas que calientan el agua sin trabajo

- **Corrientes:** `dist_eth_az` S-pumped (30 → 32 °C, ΔP = 0, duty 0) e `hydraulic` S-pumped (25 → 26 °C,
  duty 0,081 kW). **Actual:** ganan 2,5 y 0,66 kW que no vienen de ningún sitio, y el solver no lo marca.
  **Esperado:** 0 K y ≈ 0,1 K. P-101 de `dist_eth_az` (5 kW) y de `rxn_flash_col` (15 kW) no suben la
  presión: compran bomba y no consumen.
- **Fuente:** primera ley. **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
from stream_enthalpy import stream_enthalpy_kW as H
for k, a, z in (("dist_eth_az", "S-caldo", "S-pumped"), ("hydraulic", "S-feed", "S-pumped")):
    fs, B, S = run(k); print(k, S[a].temperature, "->", S[z].temperature, "C, dP", round(S[z].pressure_bar-S[a].pressure_bar, 2), "bar, dH", round(H(S[z])-H(S[a]), 2), "kW, duty", round(B["P-101"].duty, 3))
fs, B, S = run("rxn_flash_col"); print("rxn_flash_col P-101 S", B["P-101"].S, "duty", B["P-101"].duty)
```

Salida:

```text
dist_eth_az 30 -> 32 C, dP 0.0 bar, dH 2.52 kW, duty 0.0
hydraulic 25.0 -> 26 C, dP 3.79 bar, dH 0.66 kW, duty 0.081
rxn_flash_col P-101 S 15.0 duty 0.0
```


#### G2-17 — Composiciones fijadas que no cierran por componente

- `dist_eth_az`: entran 1 200,0 t/año de etanol y salen 1 204,9 (+0,41 %). `smr_eq`: V-101 recibe
  2 582,1 t/año de agua y entrega 2 587,0 solo en el condensado (+0,19 %), con gas de salida sin agua,
  aunque debería ir saturado. **Esperado:** 0. El solver informa 0 errores (dentro de su tolerancia).
- **Fuente:** balance por componente. **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
f = lambda S, n, c: S[n].mass_flow*S[n].composition.get(c, 0)
S = run("dist_eth_az")[2]; print("etanol", f(S, "S-caldo", "ethanol"), "->", round(f(S, "S-distillate", "ethanol")+f(S, "S-bottom", "ethanol"), 1))
S = run("smr_eq")[2]; print("agua", round(f(S, "S-syngas-cool", "water"), 1), "->", round(f(S, "S-condensado", "water"), 1), "| agua en S-syngas", f(S, "S-syngas", "water"))
```

Salida:

```text
etanol 1200.0 -> 1204.9
agua 2582.1 -> 2587.0 | agua en S-syngas 0
```


#### G2-18 — `ethane_pfr`: carga y equipo que no corresponden a un craqueo de etano

- **Equipo:** E-101 es un `air cooler` (300 m², CBM 548 042 USD) que «genera» vapor HP de 827 a 400 °C. Un
  aerorrefrigerador rechaza al aire; en el mismo ejemplo E-102 sí es del tipo WHB.
- **Corriente:** S-cracked no lleva vapor de dilución ni subproductos (0 % de agua, metano y acetileno).
  **Referencia:** [DOE-ALT], PDF 36 (impresa 31), corriente 7A a 1 512 °F (822 °C) y 23 psi: agua 13 872 de
  105 319 lb/h (0,15 kg por kg de hidrocarburo), metano 4 109 y acetileno 269 lb/h. Es un caso
  simulado con membrana de H₂, no una planta convencional: vale como orden de magnitud. Sin subproductos
  el ejemplo atribuye selectividad de 100 % al etileno. **Reproducir:**

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
fs, B, S = run("ethane_pfr"); b = B["E-101"]; print(b.eq_type, b.S, b.heat_source, round(b.duty, 1), "| E-102:", B["E-102"].eq_type)
print("S-cracked", {c: round(w, 4) for c, w in S["S-cracked"].composition.items()})
print("DOE 7A: agua/HC", round(13872/(105319-13872), 3), "metano/etileno", round(4109/65167, 3))
```

Salida:

```text
Heat exch. — air cooler 300.0 bfw_to_steam_HP -52.4 | E-102: Heat exch. — WHB packaged
S-cracked {'ethane': 0.4916, 'hydrogen': 0.0341, 'ethylene': 0.4743}
DOE 7A: agua/HC 0.152 metano/etileno 0.063
```


### 3.1 Ya conocido, con dato nuevo (no cuenta como hallazgo)

- **NH₃ en el reciclo de `haber_rec`** (tabla de D3.2, PR #197, tarea D3.6). S-recycle lleva 33,3 % molar
  de NH₃ y el reactor recibe 26,3 %. El reciclo devuelve 2 482 de las 3 454 t/año que salen del reactor,
  el **72 %**. [DOE-ALT], PDF 19 (impresa 14): en los procesos convencionales queda «about 10%» del
  amoníaco del efluente en el gas reciclado, tras dos etapas de enfriamiento y **refrigeración**. Con agua
  a 40 °C no se llega: PDF 103 (impresa 98) enfría hasta −4,3 °F (−20 °C).
  Reproducción de las dos cosas:

```python
import json, flowsheet_model as fm, flowsheet_solver as fsv
def run(k):
    fs = fm.Flowsheet.from_dict(json.load(open(f"data/examples/{k}.json"))); fsv.solve(fs)
    return fs, {b.name: b for b in fs.blocks.values()}, {s.name: s for s in fs.streams.values()}
for k, n in (("smr_eq", "F-101"), ("ethane_pfr", "F-101"), ("haber_rec", "F-101"), ("hydraulic", "P-101")):
    b = run(k)[1][n]; print(k, n, "S", b.S, "duty", round(b.duty, 3), "razon", round(b.S/b.duty))
import math; b = run("hydraulic")[1]["E-101"]; T = 158.8; lm = 14/math.log((T-26)/(T-40)); print(f"E-101 {b.S} m2, U = {b.duty*1000/b.S/lm:.2f} W/m2K")
fs, B, S = run("haber_rec"); M = dict(ammonia=17.031, hydrogen=2.016, nitrogen=28.014)
for n in ("S-mix", "S-rx-out", "S-recycle"):
    c = S[n].composition; print(n, "NH3", round(S[n].mass_flow*c["ammonia"]), "t/a, y =", round(c["ammonia"]/17.031/sum(c[k]/M[k] for k in M), 3))
```

Salida:

```text
smr_eq F-101 S 8000.0 duty 147.32 razon 54
ethane_pfr F-101 S 3000.0 duty 49.826 razon 60
haber_rec F-101 S 5000.0 duty 222.288 razon 22
hydraulic P-101 S 10.0 duty 0.081 razon 124
E-101 250.0 m2, U = 0.30 W/m2K
S-mix NH3 2482 t/a, y = 0.263
S-rx-out NH3 3454 t/a, y = 0.408
S-recycle NH3 2482 t/a, y = 0.333
```

- **S-vapor y S-mix de `smr_eq`** bajo saturación; **T de `nested_recycle` y `sidedraw`**; **R_min de
  `rxn_flash_col`**: ya están en `docs/D3_EJEMPLOS_WARNING.md`, D3.1 y el PR #197.
- **Tamaños fijados muy por encima del balance** (`docs/ANALISIS_GRUPO2_REACTORES_SOLVER.md` lo dice en
  general y lo deja como demo). La medida: F-101 de `smr_eq`, 8 000 kW para 147 kW (54 veces; 6 879 843 USD,
  72 % del ISBL); F-101 de `ethane_pfr`, 3 000 para 49,8 (60 veces; 2 911 503 USD); F-101 de `haber_rec`, 5 000
  para 222 (22 veces; 8 711 973 USD); P-101 de `hydraulic`, 10 kW para 0,081 (124 veces); y E-101 de
  `hydraulic`, 250 m² para 9,27 kW, que con vapor LP a 158,8 °C da U = 0,30 W/m²·K.
- **CSTR recortados a 35 m³** en `parallel` y `nested_recycle` (piden 50 y 40): PR #192.
- **Densidad del jarabe en `agitated_blend`:** PR #195.
- **Etileno con 49 % de etano a 900 USD/t en `ethane_pfr`** y syngas de `smr_eq` sin separar: análisis de julio.

## 4. No confirmados

| ID | Ejemplo | Sospecha | Qué falta |
|---|---|---|---|
| NC-1 | `smr_eq`, `ethane_pfr`, `haber_rec` | R-101 y F-101 a 827 °C y 25 bar se cuestan en acero al carbono («default (CS)»), F-101 de `haber_rec` (H₂, 200 bar, 400 °C) también. Parece muy por encima de lo que admite ese acero. | Abrir ASME II-D, API 530 o API 941. No se logró; no se da el límite de memoria. |
| NC-2 | `ethane_pfr` | Etano a 600 USD/t frente a etileno a 900: margen dudoso. [DOE-ALT], PDF 140, usó 0,18 USD/lb (≈ 397 USD/t) en 2007, que no sirve para 2024. | Serie de precios 2024 abierta (EIA u otra). |
| NC-3 | `rxn_flash_col` | El fermentador a 30 °C se enfría con refrigerante a 8 USD/t porque la regla exige T > 30 °C para agua de torre. Puede bastar agua de enfriamiento. | T del agua en el sitio y práctica de fermentación con fuente. |
| NC-4 | los once | Mano de obra de 300 000–350 000 USD/año aun para una sola bomba (`hydraulic`). | Abrir la correlación de operarios que usa el repo (Turton). |
| NC-5 | `smr_eq`, `haber_rec` | Consumos y precios de catalizador (3 t/año a 25 000 USD/t; 5 t/año a 15 000 USD/t). | Fuente de precio y vida útil. |
| NC-6 | `dist_eth_az`, `rxn_flash_col` | Efluentes de 8 758 y 7 865 t/año sin costo de tratamiento (`cwt` = 0). | Tarifa de tratamiento con fuente. |
| NC-7 | `haber_rec` | R-101 (−82 kW a 427 °C) se enfría con agua de torre en vez de generar vapor. No es imposible; parece antieconómico. | Criterio de diseño con fuente. |

## 5. Lo que no se revisó

- Dibujo, puertos y reportes de estos ejemplos en la interfaz; tampoco el modo dinámico.
- Las correlaciones de costo contra el libro de Turton (no hay copia a la vista): se comprobó coherencia,
  rango y orden, no los coeficientes.
- La cinética de R011 contra su fuente; solo su límite de equilibrio.
- El NRTL etanol-agua del repo contra datos medidos: G2-04 y G2-08 dependen de él.
- Precios de mercado de 2024 y pérdidas de carga dentro de los equipos del lazo de `haber_rec` (hoy 0;
  tampoco hay compresor de reciclo).
- El efecto combinado de corregir varios hallazgos a la vez sobre el NPV.

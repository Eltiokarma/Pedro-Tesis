# Auditoría de ejemplos — Grupo 6: materiales, energía y equipos sueltos

## 1. Alcance, base y método

- **Fecha:** 2026-12-25. **Commit base:** `eda2553`.
- **Ejemplos (11):** `glass`, `air_sep`, `cement`, `water_treat`, `desal`, `nuclear`, `rankine`, `boiler_ft`, `letdown`, `steam_turbine`, `axial_compressor`.
- **Método:** se resolvió cada ejemplo con `simulate_cli.py --economics`; se revisaron corrientes, equipos, servicios, `opex_extras`, precios y costos contra balances, termodinámica (CoolProp) y documentos del DOE. No se corrigió código ni ejemplos.
- **Cómo reproducir:** los fragmentos se pegan en Python desde la raíz del repo. Todos se ejecutaron al generar este documento; la salida es la obtenida.
- `ANALISIS_GRUPO6_MATERIALES_ENERGIA.md` es de julio y ya no describe el estado actual (ver G6-05 y G6-11).
- La mayoría de los defectos no viene del solver, sino de datos fijados a mano en los JSON (`S_locked`, `opex_extras`) que no corresponden al caudal de demostración.

### Fuentes abiertas en esta sesión

Páginas del PDF, no de la numeración impresa.

| Clave | Documento | Página usada |
|---|---|---|
| DOE-DES | *Bandwidth Study… U.S. Seawater Desalination Systems* (2017), <https://www.energy.gov/sites/prod/files/2017/12/f46/Seawater_desalination_bandwidth_study_2017.pdf> | 45 |
| DOE-AGUA | Presentación DOE sobre energía en plantas de agua, <https://www.energy.gov/sites/prod/files/2014/05/f15/energy_water_nexus_roles_effic_water_wastewater_treat_plants.pdf> | 7 |
| DOE-VID | *Bandwidth Study… U.S. Glass Manufacturing* (2017), <https://www.energy.gov/sites/prod/files/2017/12/f46/Glass_bandwidth_study_2017.pdf> | 26 |
| DOE-VID02 | *Energy and Environmental Profile of the U.S. Glass Industry* (2002), <https://www.energy.gov/sites/prod/files/2013/11/f4/glass2002profile.pdf> | 58 |
| DOE-CAL | *Pulp and Paper Industry Energy Bandwidth Study*, <https://www.energy.gov/sites/prod/files/2013/11/f4/doe_bandwidth.pdf> | 48 |
| DOE-MOT | *Premium Efficiency Motor Selection and Application Guide*, <https://www.energy.gov/sites/prod/files/2014/04/f15/amo_motors_handbook_web.pdf> | 26 |

## 2. Resultado por ejemplo

| Ejemplo | Estado | Veredicto |
|---|---|---|
| `glass` | warning (honesto, D3) | Masa correcta y consumo del horno razonable; el horno está dimensionado y costeado mal (G6-02) y el combustible se cobra dos veces (G6-06). |
| `air_sep` | ok | Fases y masa coherentes; la electricidad cobrada queda por debajo del mínimo termodinámico (G6-14) y los equipos están sobredimensionados (G6-05). |
| `cement` | ok | Es cal viva, no cemento (ya declarado). Consumo por tonelada razonable; combustible duplicado (G6-06) y separador con carga térmica espuria (G6-18). |
| `water_treat` | ok | Balance de sólidos correcto; electricidad unas 120 a 300 veces la típica (G6-04) y reactivos que nunca se cobran (G6-13). |
| `desal` | ok | El más defectuoso: vapor (G6-01), electricidad (G6-03), integración entre efectos (G6-07), temperaturas (G6-08) y recuperación (G6-09). |
| `nuclear` | ok | Primera ley correcta; sin crédito eléctrico (G6-11), agua duplicada (G6-12), ΔP de turbina imposible (G6-17). |
| `rankine` | ok | Título de salida 0,93 y vacío de 0,1 bar coherentes; caldera unas 3 150 veces mayor que su caudal (G6-05), sin crédito eléctrico (G6-11), agua duplicada (G6-12). |
| `boiler_ft` | warning | Sin hallazgo nuevo: fase y duty en D3/A2, cobro del vapor en el PR #194. |
| `letdown` | ok | Hidráulica coherente; el precio sube al estrangular (G6-21). |
| `steam_turbine` | ok | La potencia y la descarga coinciden con las propiedades del agua; el vapor no tiene precio (G6-16). |
| `axial_compressor` | ok | Termodinámica documentada en D2; ISBL en el PR #192. Nuevo: rendimiento eléctrico de 0,85 a 3,5 MW (G6-15). |

## 3. Hallazgos confirmados

### Gravedad alta

#### G6-01 — `desal`: el vapor fijado a mano es cientos de veces el necesario

- **Dónde:** `opex_extras`, «Vapor proceso (calderas + economía multi-efecto)».
- **Actual:** 400 000 t/año a 15 USD/t, es decir, 6,0 M USD/año para 700 t/año de destilado (571 t de vapor por t de agua).
- **Esperado:** como máximo unas 909 t/año, que es lo que el propio simulador calcula para precalentar y evaporar sin ninguna economía entre efectos; con varios efectos, menos. Además esas 909 t también se cobran (al 40 %, ver G6-10), así que el vapor aparece dos veces.
- **Fuente:** balance de energía del ejemplo (contradicción interna).
- **Efecto:** el renglón es más del 99 % del CUT. Sin él, el VAN pasa de −64,3 a −19,0 M USD: sigue inviable, pero por otras causas.
- **Documentado:** `ANALISIS_GRUPO6` cita el «cut = 6 M» como propio de la desalación; aquí se muestra que es un error de dato.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("desal")
auto = sum(u[3] for u in r["costing"]["utilities_summary"])
d = json.load(open("data/examples/desal.json"))["opex_extras"][0]
print("extra t/año:", d["flowrate"], "| calculado t/año:", round(auto, 1), "| razón:", round(d["flowrate"]/auto))
print("extra USD/año:", d["flowrate"]*d["price_usd_per_unit"], "| CUT:", round(r["economics"]["opex_usd_yr"]["cut"]))
d2 = json.load(open("data/examples/desal.json")); d2["opex_extras"].pop(0)
print("VAN MUSD con y sin el extra:", round(r["economics"]["NPV_usd"]/1e6, 1), round(se.simulate(d2, run_economics=True)["economics"]["NPV_usd"]/1e6, 1))
```

Salida:

```text
extra t/año: 400000.0 | calculado t/año: 909.2 | razón: 440
extra USD/año: 6000000.0 | CUT: 6016874
VAN MUSD con y sin el extra: -64.3 -19.0
```

#### G6-02 — `glass`: horno de 30 kW para una carga de 125 kW, con costo extrapolado que crece al achicarlo

- **Dónde:** F-GLASS (`Fired heater — non-reformer`), `S = 30 kW`, `S_locked`.
- **Actual:** S = 30 kW frente a un duty calculado de 124,9 kW. El CBM es de 5,10 M USD, el 94 % del ISBL.
- **Esperado:** capacidad igual o mayor que el duty (≥ 125 kW). El costo no debería superar el del mínimo válido de la correlación, 1 000 kW, cuyo Cp° es 2,5 veces menor. Entre 30 y 1 000 kW la curva baja al aumentar el tamaño: es un artefacto de la parábola fuera de rango.
- **Fuente:** contradicción interna y coeficientes de `equipment_costs.py` (rango 1 000–100 000 kW).
- **Documentado:** el valor sale marcado «fuera de rango», pero ningún documento lo cuantifica. El PR #192 declara que no toca los S fijados por el usuario, así que no lo corrige.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
import equipment_costs as ec
r = R("glass")
b = next(x for x in r["blocks"] if x["name"].startswith("F-GLASS"))
e = next(x for x in r["costing"]["equipment"] if x["Tag"].startswith("F-GLASS"))
print("S kW:", b["S"], "| duty kW:", round(b["duty_kW"], 1), "| CBM:", round(e["CBM USD (2024)"]), "| ISBL:", round(r["costing"]["isbl_usd"]))
for S in (30, 125, 1000, 3000):
    print(S, "kW -> Cp° (base 2001):", round(ec.purchased_cost("Fired heater — non-reformer", S)["Cp_base"]))
```

Salida:

```text
S kW: 30.0 | duty kW: 124.9 | CBM: 5101463 | ISBL: 5440799
30 kW -> Cp° (base 2001): 1169707
125 kW -> Cp° (base 2001): 622677
1000 kW -> Cp° (base 2001): 472280
3000 kW -> Cp° (base 2001): 555032
```

#### G6-03 — `desal`: 171 kWh/m³ de electricidad

- **Dónde:** `opex_extras`, «Electricidad (bombas alta P + vacío)».
- **Actual:** 120 000 a 0,08 USD (por el precio son kWh, aunque la unidad dice `tm`) para 700 t/año: 171 kWh/m³. La bomba P-101 del diagrama tiene ΔP = 0 y consume 0 kW.
- **Esperado:** alrededor de 1 kWh eléctrico/m³ para la desalación MED-TVC (1,00 en la tabla 4-3); 0,2 kWh/m³ más por toma, pretratamiento y postratamiento.
- **Fuente:** DOE-DES, p. 45, abierta.
- **Documentado:** no.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
d = json.load(open("data/examples/desal.json"))["opex_extras"][1]
r = R("desal"); w = sum(s["mass_flow"] for s in r["streams"] if s["role"] == "product")
print(d["name"], d["flowrate"], d["units"], "| destilado t/año:", w, "| kWh/m3 (1 t = 1 m3):", round(d["flowrate"]/w, 1))
print("P-101 kW:", next(b["duty_kW"] for b in r["blocks"] if b["name"] == "P-101"))
```

Salida:

```text
Electricidad (bombas alta P + vacío) 120000.0 tm | destilado t/año: 700.0 | kWh/m3 (1 t = 1 m3): 171.4
P-101 kW: 0.0
```

#### G6-04 — `water_treat`: 80 kWh/m³ para clarificar y filtrar agua

- **Dónde:** `opex_extras`, «Energía eléctrica (bombas)».
- **Actual:** 80 000 a 0,08 USD (unidad `tm`, por el precio son kWh) para 996 t/año: 80 kWh/m³. Equivale a elevar el agua unos 22 km con un rendimiento de 0,75. P-101 tiene ΔP = 0.
- **Esperado:** 0,26–0,66 kWh/m³ (1 000–2 500 kWh por millón de galones, bombeo incluido).
- **Fuente:** DOE-AGUA, p. 7, abierta. La altura equivalente es cálculo directo (ρgh/η).
- **Efecto:** es el 100 % del CUT (6 400 USD/año), 13 veces el ingreso por agua.
- **Documentado:** no.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
d = json.load(open("data/examples/water_treat.json"))["opex_extras"][2]
r = R("water_treat"); w = next(s["mass_flow"] for s in r["streams"] if s["name"] == "S-agua-filtrada")
k = d["flowrate"]/w
print("kWh/m3:", round(k, 1), "| altura equivalente km:", round(k*3.6e6*0.75/9810/1000, 1))
print("DOE kWh/m3:", round(1000/3785.41, 2), "a", round(2500/3785.41, 2))
print(r["economics"]["opex_usd_yr"])
```

Salida:

```text
kWh/m3: 80.3 | altura equivalente km: 22.1
DOE kWh/m3: 0.26 a 0.66
{'revenue': 497.9024096, 'crm': 0.0, 'cut': 6400.0, 'cwt': 0.0, 'col': 120000.0}
```

#### G6-05 — Siete ejemplos: equipos fijados sin relación con el caudal, que inflan el CAPEX

- **Dónde:** `S_locked` en `glass`, `air_sep`, `cement`, `water_treat`, `desal`, `nuclear` y `rankine`.
- **Actual y esperado:**

| Ejemplo | Equipo | S fijado | Lo que pide la simulación | Razón |
|---|---|---:|---:|---:|
| `rankine` | B-101 | 10 kg/s de vapor | 0,00317 kg/s (100 t/año) | 3 154 |
| `cement` | FH-101 | 8 000 kW | 23,3 kW | 343 |
| `air_sep` | K-101 | 800 kW | 7,8 kW | 103 |
| `nuclear` | TUR-101 | 150 kW | 2,1 kW | 71 |
| `rankine` | TUR-101 | 150 kW | 2,65 kW | 57 |

- **Efecto:** al liberar todos los S, el ISBL baja entre 1,5 y 3,4 veces, y aun así casi todos los equipos quedan en el mínimo de su correlación, de modo que tampoco describe una planta de ese tamaño. Los veredictos económicos no son interpretables. Hay que subir el caudal al del equipo o ajustar S.
- **Fuente:** contradicción interna (duty y caudal de cada bloque).
- **Documentado:** en parte. `ANALISIS_GRUPO6` habla de «escala de demostración» y sobredimensionado en `air_sep` y `cement`, sin cifras; afirma que el ISBL de `rankine` «ya es honesto», y no lo es para 100 t/año. El PR #192 excluye los S fijados.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
for k in "glass air_sep cement water_treat desal nuclear rankine".split():
    d = json.load(open(f"data/examples/{k}.json")); a = se.simulate(d)["costing"]["isbl_usd"]
    for b in d["blocks"].values(): b["S_locked"] = False
    n = se.simulate(d)["costing"]["isbl_usd"]
    print(f"{k:12s} ISBL actual {a:>10,.0f}  con S liberado {n:>10,.0f}  razón {a/n:.1f}")
for k in ("rankine", "nuclear", "cement", "air_sep"):
    print(k, [(b["name"], b["S"], round(b["duty_kW"], 2)) for b in R(k)["blocks"]][:4])
print("vapor rankine kg/s:", round(100e3/31536e3, 5))
```

Salida:

```text
glass        ISBL actual  5,440,799  con S liberado  2,199,216  razón 2.5
air_sep      ISBL actual  2,269,554  con S liberado  1,176,613  razón 1.9
cement       ISBL actual  3,963,730  con S liberado  2,692,301  razón 1.5
water_treat  ISBL actual  5,344,011  con S liberado  1,681,905  razón 3.2
desal        ISBL actual  7,570,989  con S liberado  2,198,643  razón 3.4
nuclear      ISBL actual  2,022,996  con S liberado    797,191  razón 2.5
rankine      ISBL actual  7,039,875  con S liberado  2,911,092  razón 2.4
rankine [('P-101', 10.0, 0.03), ('B-101', 10.0, 10.07), ('TUR-101', 150.0, -2.65), ('CON-101', 180.0, -7.15)]
nuclear [('P-101', 10.0, 0.03), ('GV-101', 100.0, 8.5), ('TUR-101', 150.0, -2.1), ('CON-101', 180.0, -6.15)]
cement [('FH-101', 8000.0, 23.31), ('R-101', 25.0, 67.48), ('E-101', 200.0, -11.73), ('TK-103', 100.0, 0.0)]
air_sep [('K-101', 800.0, 7.76), ('E-101 posenfriador', 150.0, -3.39), ('PPU-101 prepurificación agregada', 30.0, -0.38), ('E-102 licuefacción externa', 250.0, -13.41)]
vapor rankine kg/s: 0.00317
```

### Gravedad media

#### G6-06 — `glass` y `cement`: el combustible del horno se cobra dos veces

- **Dónde:** `opex_extras` «Gas natural (horno)» (180 t/año a 180 USD/t) y «Combustible horno (coque + biomasa)» (120 t/año a 160 USD/t), frente al `fuel_gas` automático de F-GLASS, FH-101 y R-101.
- **Actual:** en `glass`, 180 t declaradas más 92,7 t calculadas; en `cement`, 120 t más 67,4 t. En `glass` el mismo gas tiene además dos precios (180 y 300 USD/t).
- **Esperado:** un solo cobro. El calculado ya cubre todo el duty y da consumos razonables: 5,27 GJ/t de vidrio (DOE-VID, p. 26: 5,55 MMBtu/ton de envase y 6,19 de plano, 6,5–7,2 GJ/t) y 5,9 GJ/t de cal (DOE-CAL, p. 48: hornos modernos 6–7 GJ/t; teórico 3,2). Sumando ambos consumos, el vidrio sube a 15,5 GJ/t (12,3 GJ/t si se cuenta solo el 40 % del automático que hoy se cobra, ver G6-10).
- **Fuente:** contradicción interna, más las dos páginas del DOE, abiertas.
- **Documentado:** no para estos dos. El PR #194 evita el doble combustible en `rankine` e `industrial`.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
for k, prod in (("glass", "S-glass"), ("cement", "S-quicklime")):
    r = R(k); d = json.load(open(f"data/examples/{k}.json"))
    m = next(s["mass_flow"] for s in r["streams"] if s["name"] == prod)
    f = sum(u[3] for u in r["costing"]["utilities_summary"] if u[1] == "fuel_gas")
    x = d["opex_extras"][0]
    print(k, "| auto t:", round(f, 1), "->", round(f*50/m, 2), "GJ/t | extra t:", x["flowrate"], x["name"], "a", x["price_usd_per_unit"])
    if k == "glass": print("   suma:", round((f + x["flowrate"])*50/m, 1), "GJ/t")
```

Salida:

```text
glass | auto t: 92.7 -> 5.27 GJ/t | extra t: 180.0 Gas natural (horno) a 180.0
   suma: 15.5 GJ/t
cement | auto t: 67.4 -> 5.92 GJ/t | extra t: 120.0 Combustible horno (coque + biomasa) a 160.0
```

#### G6-07 — `desal`: los tres efectos no se calientan entre sí y el destilado nunca condensa

- **Dónde:** EV-101, EV-102, EV-103; S-dist1, S-dist2 y S-dist3 hacia TK-003.
- **Actual:** cada evaporador recibe vapor LP fresco. El vapor de un efecto va directo al tanque, sin calentar al siguiente. Resultado: 0,77 t de destilado por t de vapor. S-dist1, 2 y 3 llegan como vapor a un tanque y se venden como agua a 2 USD/t sin que ningún equipo retire su calor latente.
- **Esperado:** en un sistema multiefecto el vapor de cada efecto calienta el siguiente, por lo que el rendimiento supera 1; el último vapor requiere un condensador. Los 52 kW de evaporación deben aparecer como retirados en alguna parte.
- **Fuente:** balance de energía. La cifra típica del rendimiento MED queda en «No confirmados».
- **Documentado:** no para `desal`.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("desal"); u = r["costing"]["utilities_summary"]; print(u)
print("t destilado / t vapor:", round(700/sum(x[3] for x in u), 2))
print([(s["name"], s["phase"], s["dst"]) for s in r["streams"] if s["role"] == "product"])
print("calor retirado en algún equipo, kW:", sum(min(b["duty_kW"], 0) for b in r["blocks"]))
```

Salida:

```text
[['E-101', 'steam_LP', 'tm', 81.91370336168733, 1638.2740672337466], ['EV-101', 'steam_LP', 'tm', 307.14066255851276, 6142.813251170255], ['EV-102', 'steam_LP', 'tm', 284.7826621305584, 5695.653242611168], ['EV-103', 'steam_LP', 'tm', 235.3567072298069, 4707.134144596138]]
t destilado / t vapor: 0.77
[('S-dist1', 'vapor', 7), ('S-dist2', 'vapor', 7), ('S-dist3', 'vapor', 7)]
calor retirado en algún equipo, kW: 0.0
```

#### G6-08 — `desal`: el vapor sale 5 °C más caliente que la salmuera de la que se evapora

- **Dónde:** EV-101 (S-dist1 a 70 °C, S-mid1 a 65 °C) y EV-102 (S-dist2 a 60 °C, S-mid2 a 55 °C). En EV-103 ambas salen a 50 °C.
- **Esperado:** vapor y salmuera del mismo efecto a la misma temperatura, con la salmuera algo por encima de la saturación del agua pura por la elevación ebulloscópica: ≥ 70,0 °C a 0,312 bar y ≥ 59,95 °C a 0,199 bar. A 65 °C el agua pura solo alcanza 0,250 bar.
- **Fuente:** termodinámica; saturación con CoolProp.
- **Documentado:** no. El detector de D3 no lo ve porque cada corriente aislada es posible.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
from CoolProp.CoolProp import PropsSI
r = {s["name"]: s for s in R("desal")["streams"]}
for v, l in (("S-dist1", "S-mid1"), ("S-dist2", "S-mid2"), ("S-dist3", "S-brine")):
    p = r[v]["pressure_bar"]
    print(v, r[v]["temperature_C"], "°C,", p, "bar, Tsat", round(PropsSI("T", "P", p*1e5, "Q", 0, "Water")-273.15, 2), "|", l, r[l]["temperature_C"], "°C, Psat", round(PropsSI("P", "T", r[l]["temperature_C"]+273.15, "Q", 0, "Water")/1e5, 3))
```

Salida:

```text
S-dist1 70.0 °C, 0.312 bar, Tsat 70.0 | S-mid1 65.0 °C, Psat 0.25
S-dist2 60.0 °C, 0.199 bar, Tsat 59.95 | S-mid2 55.0 °C, Psat 0.158
S-dist3 50.0 °C, 0.123 bar, Tsat 49.92 | S-brine 50.0 °C, Psat 0.124
```

#### G6-09 — `desal`: recuperación del 70 %, el doble de la de referencia

- **Actual:** 700 t de destilado por 1 000 t de agua de mar; la salmuera sale con 11,7 % de sal.
- **Esperado:** 33–37,5 % de recuperación en MED. Con 35 g/kg de alimentación, la salmuera quedaría en 5,2–5,6 %.
- **Fuente:** DOE-DES, p. 45, abierta. La cifra corresponde a una alimentación de 45 000 ppm, más salada que la del ejemplo; con 35 000 ppm cabe algo más, pero no está cuantificado allí.
- **Documentado:** no.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("desal")
w = sum(s["mass_flow"] for s in r["streams"] if s["role"] == "product")
b = next(s for s in r["streams"] if s["name"] == "S-brine")
print("recuperación:", w/1000, "| sal en salmuera:", round(b["composition"]["sodium_chloride"], 4))
print("salmuera a 33 y 37,5 %:", round(0.035/(1-0.33), 4), round(0.035/(1-0.375), 4))
```

Salida:

```text
recuperación: 0.7 | sal en salmuera: 0.117
salmuera a 33 y 37,5 %: 0.0522 0.056
```

#### G6-10 — `glass` y `cement`: se perdona el 60 % del combustible por una recuperación que no existe

- **Dónde:** factor global `HI×0,40` de `flowsheet_export.compute_utilities_from_duties`, aplicado a `fuel_gas`.
- **Actual:** solo se cobra el 40 % del gas. En `glass` eso supone recuperar 75 kW, pero el único calor cedido son 42,5 kW en E-101, que ya se acreditan al 100 % como vapor MP. En `cement` se descuentan 54 kW frente a 13,8 kW cedidos en E-101 y E-101T. Ni sumando el calor del CO₂ caliente, que sale sin aprovechar, se llega al descuento.
- **Esperado:** cobro del 100 % del combustible, porque el diagrama no tiene precalentador ni intercambio proceso-proceso, o un ahorro acotado al calor disponible.
- **Fuente:** balance de energía del ejemplo.
- **Documentado:** el factor es un supuesto configurable del código; no encontré escrita la contradicción con estos ejemplos.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
from CoolProp.CoolProp import PropsSI as P
for k, g in (("glass", "S-CO2"), ("cement", "S-CO2-emit")):
    r = R(k); x = next(s for s in r["streams"] if s["name"] == g)
    q = x["mass_flow"]*1e3/31536e3*(P("H", "T", x["temperature_C"]+273.15, "P", 101325, "CO2") - P("H", "T", 298.15, "P", 101325, "CO2"))/1e3
    f = sum(b["duty_kW"] for b in r["blocks"] if b["duty_kW"] > 0)
    c = -sum(b["duty_kW"] for b in r["blocks"] if b["duty_kW"] < 0 and b["name"].startswith("E-"))
    print(k, "| calor de horno kW:", round(f, 1), "| descontado (60 %):", round(0.6*f, 1), "| cedido en E-*:", round(c, 1), "| CO2 hasta 25 °C:", round(q, 1))
    print("  ", [(x["name"], round(x["flowrate"], 1)) for x in r["costing"]["utilities"]])
```

Salida:

```text
glass | calor de horno kW: 124.9 | descontado (60 %): 75.0 | cedido en E-*: 42.5 | CO2 hasta 25 °C: 6.7
   [('Fuel gas (natural) (PFD-util, HI×0.40)', 37.1), ('Steam MP (BFW→export) — exportado (revenue)', 568.5)]
cement | calor de horno kW: 90.8 | descontado (60 %): 54.5 | cedido en E-*: 13.8 | CO2 hasta 25 °C: 13.4
   [('Fuel gas (natural) (PFD-util, HI×0.40)', 26.9), ('Steam MP (BFW→export) — exportado (revenue)', 157.1), ('Cooling water (PFD-util, HI×0.40)', 420.8)]
```

#### G6-11 — `rankine` y `nuclear`: la electricidad de la turbina no se acredita

- **Dónde:** TUR-101, `heat_source_locked: true` con `heat_source` vacío.
- **Actual:** 0 kWh acreditados, aunque la turbina entrega 2,65 y 2,10 kW.
- **Esperado:** 21 379 y 16 932 kWh/año (1 710 y 1 355 USD/año), que es lo que el propio código calcula al quitar ese bloqueo, como ya hace `steam_turbine`.
- **Fuente:** contradicción interna.
- **Efecto:** pequeño en dinero por la escala, pero el ciclo de potencia queda sin producto.
- **Documentado:** `ANALISIS_GRUPO6` afirma lo contrario («la acredita como electricidad… ~1,6 k USD/año»). Ese crédito ya no existe.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
for k in ("rankine", "nuclear"):
    d = json.load(open(f"data/examples/{k}.json"))
    f = lambda: [u for u in se.simulate(d)["costing"]["utilities_summary"] if u[0] == "TUR-101"]
    a = f()
    for b in d["blocks"].values():
        if b["name"] == "TUR-101": b["heat_source_locked"] = False
    print(k, "actual:", a, "| sin bloqueo:", f())
```

Salida:

```text
rankine actual: [] | sin bloqueo: [['TUR-101', 'electricity_generated', 'kWh', 21378.9213403662, -1710.313707229296]]
nuclear actual: [] | sin bloqueo: [['TUR-101', 'electricity_generated', 'kWh', 16931.552017711787, -1354.524161416943]]
```

#### G6-12 — `rankine` y `nuclear`: agua de enfriamiento cobrada dos veces, en un aerocondensador

- **Dónde:** CON-101 (`Heat exch. — air cooler`) y `opex_extras` «Agua de enfriamiento (condensador)».
- **Actual:** 50 000 t/año declaradas a 0,05 USD/t, más 3 579 t (`rankine`) y 3 080 t (`nuclear`) automáticas a 0,30 USD/t. Con el caudal declarado, el agua se calentaría apenas 1,1 y 0,9 °C. Un aerocondensador no usa agua de enfriamiento.
- **Esperado:** un solo cobro, según el equipo: aire (electricidad de ventiladores) o agua con condensador de carcasa y tubos. El propio simulador usa 15 °C de salto.
- **Fuente:** balance de energía y contradicción interna.
- **Documentado:** no. El PR #194 corrige el vapor de estos ejemplos, no el agua.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
for k in ("rankine", "nuclear"):
    r = R(k); d = json.load(open(f"data/examples/{k}.json"))
    c = next(b for b in r["blocks"] if b["name"] == "CON-101"); x = d["opex_extras"][1]
    print(k, c["eq_type"], "|", [u for u in r["costing"]["utilities_summary"] if u[0] == "CON-101"], "| extra t:", x["flowrate"], "| ΔT °C:", round(-c["duty_kW"]*31536e3/(x["flowrate"]*1e3*4.18), 2))
```

Salida:

```text
rankine Heat exch. — air cooler | [['CON-101', 'cooling_water', 'tm', 3578.855461544423, 1073.656638463327]] | extra t: 50000.0 | ΔT °C: 1.08
nuclear Heat exch. — air cooler | [['CON-101', 'cooling_water', 'tm', 3079.919414965778, 923.9758244897333]] | extra t: 50000.0 | ΔT °C: 0.93
```

#### G6-13 — `water_treat`: el coagulante y el cloro no llegan al costo

- **Dónde:** `opex_extras` con `stream: "Consumables"`; `flowsheet_export.categorize_opex`.
- **Actual:** 800 USD/año declarados (600 de sulfato de aluminio y 200 de cloro) no entran en `crm`, `cut` ni `cwt`: la función solo suma Raw Materials, Utilities, Waste / Byproduct y Key Products.
- **Esperado:** 800 USD/año más de costo variable. Hoy cualquier extra con otra categoría se descarta sin aviso.
- **Contradicción adicional:** el ejemplo se declara «sin desinfección» (`AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md`), pero lista cloro de desinfección.
- **Fuente:** contradicción interna.
- **Documentado:** no.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
d = json.load(open("data/examples/water_treat.json"))
print([(x["name"], x["stream"], x["flowrate"]*x["price_usd_per_unit"]) for x in d["opex_extras"]])
a = R("water_treat")["economics"]["opex_usd_yr"]
d["opex_extras"] = [x for x in d["opex_extras"] if x["stream"] != "Consumables"]
b = se.simulate(d, run_economics=True)["economics"]["opex_usd_yr"]
print("con:", a); print("sin:", b); print("iguales:", a == b)
```

Salida:

```text
[('Sulfato de aluminio (coagulante)', 'Consumables', 600.0), ('Cloro (desinfección)', 'Consumables', 200.0), ('Energía eléctrica (bombas)', 'Utilities', 6400.0)]
con: {'revenue': 497.9024096, 'crm': 0.0, 'cut': 6400.0, 'cwt': 0.0, 'col': 120000.0}
sin: {'revenue': 497.9024096, 'crm': 0.0, 'cut': 6400.0, 'cwt': 0.0, 'col': 120000.0}
iguales: True
```

#### G6-14 — `air_sep`: la electricidad cobrada es menor que el trabajo mínimo de licuefacción

- **Actual:** 80 kWh por tonelada de aire, solo de K-101, para vender N₂ y O₂ líquidos.
- **Esperado:** más de unos 207 kWh/t, que es el mínimo reversible para llevar N₂ y O₂ puros de 25 °C y 1 atm a los estados líquidos del ejemplo, sin contar la separación. Un valor real de referencia es 700–800 kWh/ton para oxígeno líquido entregado.
- **Fuente:** segunda ley con CoolProp; DOE-VID02, p. 58, abierta.
- **Documentado:** en parte. La auditoría de noviembre declara el ciclo de refrigeración fuera de alcance; lo nuevo es la magnitud: el CUT no llega ni al 40 % del mínimo teórico, así que la economía del ejemplo no debe leerse. Los 14,2 kW que retiran E-102 y CB-101 no tienen ningún costo asociado.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
from CoolProp.CoolProp import PropsSI as P
r = R("air_sep"); T0 = 298.15; W = 0
for f, n, T in (("Nitrogen", "S-N2-liquido", 75.0), ("Oxygen", "S-O2-liquido", 87.0)):
    m = next(s["mass_flow"] for s in r["streams"] if s["name"] == n)
    q = lambda x: P(x, "T", T0, "P", 101325, f) - P(x, "T", T, "P", 1.3e5, f)
    w = (T0*q("S") - q("H"))/3.6e6*1000; W += w*m
    print(n, "mínimo kWh/t:", round(w, 1))
e = r["costing"]["utilities_summary"][0][3]
print("mínimo kWh/año:", round(W), "| cobrado kWh/año:", round(e), "| fracción:", round(e/W, 2))
```

Salida:

```text
S-N2-liquido mínimo kWh/t: 215.5
S-O2-liquido mínimo kWh/t: 178.2
mínimo kWh/año: 205741 | cobrado kWh/año: 79969 | fracción: 0.39
```

#### G6-15 — `axial_compressor`: rendimiento eléctrico de 0,85 para un accionamiento de 3,5 MW

- **Dónde:** servicio `electricity` de `equipment_ports.UTILITIES`, `efficiency: 0.85`, igual para cualquier tamaño.
- **Actual:** 35,96 GWh/año y 2,88 M USD/año.
- **Esperado:** con motor de 95,4 %, 32,04 GWh/año: unos 313 000 USD/año menos (−11 %). El duty ya incluye el rendimiento mecánico, y el equipo no declara variador ni reductor que justifiquen el resto.
- **Fuente:** DOE-MOT, p. 26, tabla 2-1, abierta: 95,4–95,8 % en 450–500 hp de 1 800 y 3 600 rpm. La tabla termina en 500 hp; aplicarla a 3,5 MW es una extrapolación mía.
- **Documentado:** `A2_IF97_SOLVER.md` advierte que los rendimientos de los servicios térmicos no tienen fuente; no menciona este.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("axial_compressor"); u = r["costing"]["utilities_summary"][0]
kw = r["blocks"][0]["duty_kW"]; n = kw*8760/0.954
print("kW:", round(kw, 1), "| actual kWh:", round(u[3]), "| con 95,4 %:", round(n), "| ahorro USD/año:", round((u[3]-n)*0.08))
```

Salida:

```text
kW: 3489.7 | actual kWh: 35964439 | con 95,4 %: 32043787 | ahorro USD/año: 313652
```

#### G6-16 — `steam_turbine`: 50 000 t/año de vapor de 40 bar entran gratis

- **Dónde:** S-vapor-HP y S-vapor-LP, sin precio.
- **Actual:** CRM = 0 e ingreso = 0; el ejemplo solo ve 410 286 USD/año de electricidad.
- **Esperado:** valorar ambos extremos. Con los precios del propio simulador (HP 28 y LP 20 USD/t) el vapor pierde 400 000 USD/año, casi todo lo que gana la electricidad: 10 286 USD/año de margen. Los niveles no coinciden exactamente (HP 40 barg, LP 5 barg frente a 4 bar abs), así que la cifra es orientativa.
- **Fuente:** contradicción interna (`equipment_ports.UTILITIES`).
- **Documentado:** no.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
import equipment_ports as ep
r = R("steam_turbine"); print(r["economics"]["opex_usd_yr"])
dv = 50000*(ep.UTILITIES["steam_HP"]["price"] - ep.UTILITIES["steam_LP"]["price"])
print("valor perdido por el vapor:", dv, "| neto:", round(-r["economics"]["opex_usd_yr"]["cut"] - dv))
```

Salida:

```text
{'revenue': 0.0, 'crm': 0.0, 'cut': -410286.01317319955, 'cwt': 0.0, 'col': 300000.0}
valor perdido por el vapor: 400000.0 | neto: 10286
```

### Gravedad baja

#### G6-17 — `nuclear`: ΔP de turbina mayor que la presión de entrada

- **Actual:** TUR-101 declara ΔP = −69,9 bar con entrada a 60 bar: daría −9,9 bar abs. No se nota porque S-exp está fijada en 0,1 bar.
- **Esperado:** −59,9 bar, como en `rankine`.
- **Fuente:** contradicción interna. **Documentado:** `ANALISIS_GRUPO6` anota el −69,9 sin señalar el error.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
b = next(x for x in R("nuclear")["costing"]["equipment"] if x["Tag"] == "TUR-101")
s = {x["name"]: x["pressure_bar"] for x in R("nuclear")["streams"]}
print("ΔP:", b["ΔP [bar]"], "| entrada:", s["S-steam"], "| salida:", s["S-exp"], "| entrada+ΔP:", round(s["S-steam"] + b["ΔP [bar]"], 1))
```

Salida:

```text
ΔP: -69.9 | entrada: 60.0 | salida: 0.1 | entrada+ΔP: -9.9
```

#### G6-18 — `cement`: el separador V-101 cede 7,7 kW sin cambiar de temperatura

- **Actual:** −7,75 kW con entrada y salidas a 900 °C y la misma composición global. Los 67,5 kW de R-101 incluyen ese exceso, que sí se paga como combustible; el enfriamiento de V-101 no se acredita.
- **Esperado:** 0 kW en V-101 y unos 59,7 kW en R-101 (−12 %).
- **Fuente:** primera ley: separación isoterma sin cambio de fase ni reacción.
- **Causa probable, no verificada:** la mezcla bifásica y las corrientes separadas se evalúan con referencias de entalpía distintas.
- **Documentado:** no.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("cement")
print([(b["name"], round(b["duty_kW"], 2)) for b in r["blocks"] if b["name"] in ("R-101", "V-101")])
S = {s["name"]: s for s in r["streams"]}
for n in ("S-calciner-out", "S-lime-hot", "S-CO2-emit"): print(n, S[n]["temperature_C"], S[n]["phase"], round(S[n]["mass_flow"], 2), {c: round(x*S[n]["mass_flow"], 2) for c, x in S[n]["composition"].items()})
```

Salida:

```text
[('R-101', 67.48), ('V-101', -7.75)]
S-calciner-out 900.0 two_phase 1000.0 {'limestone': 20.0, 'quicklime': 549.09, 'co2': 430.91}
S-lime-hot 900.0 liquid 569.09 {'limestone': 20.0, 'quicklime': 549.09}
S-CO2-emit 900.0 gas 430.91 {'co2': 430.91}
```

#### G6-19 — `rankine` y `nuclear`: la bomba calienta 5 °C con una potencia que no alcanza

- **Actual:** de S-makeup (25 °C, 1,013 bar) a S-HP (30 °C, 60 bar) la entalpía sube 26,3 kJ/kg; P-101 aporta 7,9 kJ/kg. Faltan 0,058 kW, 2,3 veces la potencia de la bomba.
- **Esperado:** S-HP a unos 25,6 °C.
- **Fuente:** primera ley con CoolProp. S-HP tiene la temperatura fijada a mano. **Documentado:** no.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
from CoolProp.CoolProp import PropsSI as P
w = next(b["duty_kW"] for b in R("rankine")["blocks"] if b["name"] == "P-101")/(100e3/31536e3)
h1 = P("H", "T", 298.15, "P", 1.013e5, "Water"); h2 = P("H", "T", 303.15, "P", 60e5, "Water")
print("Δh corrientes kJ/kg:", round((h2-h1)/1e3, 1), "| bomba kJ/kg:", round(w, 1), "| T coherente °C:", round(P("T", "H", h1+w*1e3, "P", 60e5, "Water")-273.15, 2))
```

Salida:

```text
Δh corrientes kJ/kg: 26.3 | bomba kJ/kg: 7.9 | T coherente °C: 25.59
```

#### G6-20 — `glass` y `cement`: sólidos declarados como líquidos

- **Actual:** la caliza entra a 25 °C como `liquid`, y también la cal viva a 60 °C. En `glass`, sílice, soda y caliza entran como `solid` y la mezcla S-batch, también a 25 °C, pasa a `liquid`.
- **Esperado:** `solid` en las tres corrientes; mezclar polvos a 25 °C no los funde.
- **Fuente:** contradicción interna. No altera el balance térmico, porque el Cp es el mismo, pero sí lo que ve el usuario. **Documentado:** no encontrado; D3 trata la saturación, no los sólidos.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
for k in ("glass", "cement"):
    print(k, [(s["name"], s["temperature_C"], s["phase"]) for s in R(k)["streams"] if s["temperature_C"] < 100])
```

Salida:

```text
glass [('S-silica', 25.0, 'solid'), ('S-soda', 25.0, 'solid'), ('S-lime', 25.0, 'solid'), ('S-batch', 25.0, 'liquid')]
cement [('S-caliza', 25.0, 'liquid'), ('S-quicklime', 60.0, 'liquid')]
```

#### G6-21 — `letdown`: el metanol vale 5 USD/t más después de estrangularlo

- **Actual:** S-feed a 350 y S-lp a 355 USD/t: 200 000 USD/año de margen por 40 000 t que solo se bombean a 29 bar y se estrangulan a 4 bar.
- **Esperado:** el mismo precio, o un producto distinto. La composición, la fase y la temperatura no cambian.
- **Fuente:** contradicción interna. **Documentado:** no.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
r = R("letdown")
print([(s["name"], round(s["temperature_C"], 1), s["pressure_bar"], s["composition"]) for s in r["streams"]])
o = r["economics"]["opex_usd_yr"]; print("ingreso - materia prima:", o["revenue"] - o["crm"])
```

Salida:

```text
[('S-feed', 30.0, 1.013, {'methanol': 1.0}), ('S-hp', 30.0, 29.012999999999998, {'methanol': 1.0}), ('S-lp', 30.0, 4.012999999999998, {'methanol': 1.0})]
ingreso - materia prima: 200000.0
```

#### G6-22 — `water_treat`: un filtro aparece consumiendo vapor LP

- **Actual:** F-101 lista `steam_LP` con del orden de 10⁻¹⁵ t/año, por un residuo numérico del duty que supera la comparación `duty == 0`.
- **Esperado:** ningún renglón. **Efecto:** solo visual.
- **Fuente:** contradicción interna. **Documentado:** no.

```python
import json, warnings; warnings.filterwarnings("ignore")
import simulate_engine as se
R = lambda k: se.simulate(json.load(open(f"data/examples/{k}.json")), run_economics=True)
print(R("water_treat")["costing"]["utilities_summary"])
```

Salida:

```text
[['F-101', 'steam_LP', 'tm', 3.5323503813574973e-15, 7.064700762714994e-14]]
```

## 4. No confirmados

| ID | Ejemplo | Observación | Qué falta |
|---|---|---|---|
| NC-01 | `nuclear` | Título de 0,80 a la salida de la turbina, sin separador ni recalentador intermedio. Parece demasiado húmedo. | Fuente abierta con el límite de humedad. La búsqueda en energy.gov no dio uno para agua ligera; nrc.gov está bloqueado. |
| NC-02 | `nuclear`, `rankine` | Eficiencia neta de 24,4 % y 26,1 % (turbina menos bomba, sobre calor), que parece baja frente a plantas reales. | Fuente abierta comparable. Son ciclos simples con η = 0,75, sin regeneración, así que puede ser correcto. |
| NC-03 | `steam_turbine` | η isentrópica de 0,80 a 636 kW y 2 918 USD/kW de ISBL. Un extracto de buscador de la ficha CHP del DOE da 60–70 % y unos 2 000 USD/kW para 500 kW. | Abrir la ficha: betterbuildingssolutioncenter.energy.gov está bloqueado. |
| NC-04 | `air_sep` | E-102 y CB-101 trabajan entre −183 y −198 °C y se costean en acero al carbono (F_M = 1). | Norma o fabricante con la temperatura mínima del material. |
| NC-05 | `water_treat` | Dosis implícitas de 2 000 mg/L de sulfato de aluminio y 500 mg/L de cloro; parecen excesivas. | Rango de dosificación en fuente abierta; epa.gov y cdc.gov están bloqueados. |
| NC-06 | `water_treat` | Filtro de 40 m² para 0,11 m³/h (0,003 m/h). | Carga hidráulica típica con fuente. El sobredimensionado está en G6-05. |
| NC-07 | `desal` | Rendimiento típico (kg de destilado por kg de vapor) de un MED de tres efectos. | El documento del DOE define GOR, pero no hallé allí un valor aplicable. |
| NC-08 | Todos | Precios de vidrio, cal, N₂, O₂, metanol, vapor y agua. | Serie de precios con fecha y fuente. No se validó ninguno. |

## 5. Lo que no se revisó

- La correlación de costo de cada equipo contra Turton (sin acceso al texto), ni los F_BM y F_P.
- El costo de mano de obra (`Labor` fijo) y los factores del método COM.
- Áreas de intercambio con U y ΔT_lm; pérdidas de carga y diámetros de tubería.
- La cinética de R029, la química del vidrio y el equilibrio de la doble columna: ya están declarados fuera de alcance.
- La operación transitoria.
- El efecto conjunto de los PR #192, #194, #195 y #197: se auditó solo `main` en `eda2553`.

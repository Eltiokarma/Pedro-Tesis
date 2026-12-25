# Auditoría de ejemplos — Grupo 3: plantas industriales y ejemplos sin grupo

## 1. Alcance, base y método

- **Fecha:** 2026-12-25. **Commit base:** `eda2553`.
- **Ejemplos (11):** `industrial`, `hda_full`, `gas_sweet`, `talara`, `sugar`, `hno3` y `quimpac`, del documento del grupo; `feed_effluent`, `hen`, `reformer_whb` y `solvent_rec`, que no tenían grupo.
- **Método:** se resolvió cada ejemplo con `simulate_cli.py --economics` y se contrastaron corrientes, equipos, servicios, `opex_extras` y precios con cuatro cosas: balances, propiedades (CoolProp, `thermo`), los datos del propio repo y un documento del DOE. No se corrigió código ni ejemplos.
- **Hallazgos confirmados:** 23: 7 de gravedad alta, 12 media y 4 baja.
- `ANALISIS_GRUPO3_PLANTAS_INDUSTRIALES.md` es de julio y ya no describe el estado actual: da por VIABLES `industrial`, `hda_full` y `gas_sweet`, que hoy salen INVIABLES, y su VPN de `talara` (−14,8 M USD) es hoy −720,9 M USD.

**Fuentes.** Solo se abrió una fuente externa, el estudio de refinación del DOE citado en G3-02; se leyeron las páginas indicadas ahí. En los demás hallazgos la fuente es un cálculo reproducible o una contradicción interna, y se dice en cada uno. Las U de intercambio son supuestos míos y están marcadas; sirven para el orden de magnitud. No se pudieron abrir epa.gov, ecfr.gov, federalregister.gov, osti.gov, bre.com ni patents.google.com (bloqueados en la sesión).

**Cómo reproducir.** Desde la raíz del repo, con `QT_QPA_PLATFORM=offscreen`, se pega primero este preludio y después el fragmento del hallazgo, cada uno en un intérprete nuevo. Todas las salidas se obtuvieron así al generar el documento. Los importes en los diccionarios están en millones de USD; `ut` muestra (equipo, servicio, cantidad anual, USD/a) antes del factor de integración 0,40 del repo.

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

## 2. Resultado por ejemplo

| Ejemplo | Estado | Veredicto |
|---|---|---|
| `industrial` | ok | Balance de masa y reciclo correctos. El ISBL es irreal por E-103 (G3-04), la columna no separa (G3-08) y el precio del metanol no coincide con el de otros ejemplos (G3-19). |
| `hda_full` | ok | Masa y estequiometría correctas. Una corriente sin fase borra 5,4 MW de recuperación y cambia el veredicto (G3-06). |
| `gas_sweet` | ok | Especies conservadas; unos 3,3 ppm en masa de H₂S en el gas dulce. El calor del regenerador no se paga (G3-05) y una válvula calienta con 5,2 MW (G3-13). |
| `talara` | warning (honesto, D3) | Balances coherentes, pero la economía no sirve: gasolina a 0 USD/t (G3-01) y vapor unas 17 veces el típico (G3-02). |
| `sugar` | ok | Balance de azúcar y agua correcto, con 82 % de la sacarosa en el producto. Solo se repite el alcance ya conocido de los efectos (G3-20). |
| `hno3` | ok | Estequiometría correcta. Crédito de vapor doble (G3-16), servicio imposible en E-501 (G3-12) y catalizador fuera del costo (G3-17). |
| `quimpac` | ok | Faraday y coproductos correctos. Electricidad de celda casi sin cobrar (G3-09) y dos equipos que son el 79 % del ISBL (G3-10). |
| `feed_effluent` | ok | Cierre térmico correcto. Fase imposible ya cubierta por el PR #197; intercambiador sin costo (G3-18) y horno cobrado como vapor (G3-11). |
| `hen` | ok | Igual que `feed_effluent`. |
| `reformer_whb` | ok | No reforma nada y su VIABLE es un artefacto (G3-07). |
| `solvent_rec` | ok | Los productos salen cruzados: vende agua como hexano (G3-03). |

## 3. Hallazgos confirmados

### Gravedad alta

#### G3-01 — `talara`: la gasolina, el producto principal, se vende a 0 USD/t

- **Ejemplo:** `talara`
- **Dónde:** corrientes C-gasolina-mezclada-sin-octano-certificado y C17-flexigas
- **Valor actual:** 134 342 t/a de gasolina y 158 472 t/a de flexigas a 0 USD/t. Los ingresos (235,4 M USD/a) no cubren ni las materias primas (236,0 M USD/a); VPN −720,9 M USD.
- **Valor esperado:** Un precio mayor que cero en ambos productos. Antes del commit `0622bc8` el ejemplo tenía 1 100 USD/t (gasolina) y 80 USD/t (flexigas); con esos precios los ingresos suben unos 160 M USD/a y el VPN pasa a +173 M USD (VIABLE), aun con el cargo de vapor de G3-02. Como contraste interno, `cdu` vende su nafta a 780 USD/t.
- **Fuente:** contradicción interna y comparación con la versión anterior del propio ejemplo (`git show 0622bc8^:data/examples/talara.json`). El nivel de precio de mercado no se verificó.
- **¿Ya conocido?** No. `AUDITORIA_TALARA.md` cita ingresos de 346,9 M USD y VPN de −12,6 M USD: describe la versión anterior. El precio se perdió al rehacer y renombrar las corrientes en `0622bc8`.

```python
d = L("talara"); r, x = R(d); print(x)
for n in ("C-gasolina-mezclada-sin-octano-certificado", "C17-flexigas"):
    print(n, round(st(r, n)["mass_flow"]), "t/a", S(d, n)["price_usd_per_tm"], "USD/t")
S(d, "C-gasolina-mezclada-sin-octano-certificado")["price_usd_per_tm"] = 1100
S(d, "C17-flexigas")["price_usd_per_tm"] = 80
print("con los precios anteriores", R(d)[1])
```

Salida:

```text
{'ISBL': 50.93, 'ingresos': 235.43, 'materias': 236.0, 'CUT': 67.602, 'VPN': -720.89, 'v': 'INVIABLE'}
C-gasolina-mezclada-sin-octano-certificado 134342 t/a 0.0 USD/t
C17-flexigas 158472 t/a 0.0 USD/t
con los precios anteriores {'ISBL': 50.93, 'ingresos': 395.88, 'materias': 236.0, 'CUT': 67.602, 'VPN': 173.26, 'v': 'VIABLE'}
```

#### G3-02 — `talara`: 4,4 Mt/a de vapor comprado para 0,5 Mt/a de crudo

- **Ejemplo:** `talara`
- **Dónde:** `opex_extras`, fila «Vapor proceso (cogen 606 t/h)»
- **Valor actual:** 4 400 000 t/a × 15 USD/t = 66,0 M USD/a, el 98 % del CUT. Son 8,8 t de vapor por t de crudo, unos 2,26 millones de Btu/bbl. El nombre tampoco cuadra: 606 t/h × 8 760 h son 5,31 Mt/a, no 4,40.
- **Valor esperado:** Del orden de 0,14 millones de Btu/bbl de vapor: 748 TBtu de vapor en uso final y 5 540 millones de bbl destilados en EE. UU. en 2010. Lo cargado es unas 17 veces más, y unas 4 veces toda la energía en planta de una refinería media (3 176 TBtu, 0,57 millones de Btu/bbl). A la escala del ejemplo serían unas 0,26 Mt/a.
- **Fuente:** DOE, *Bandwidth Study on Energy Use and Potential Energy Saving Opportunities in U.S. Petroleum Refining* (2015), <https://www.energy.gov/sites/default/files/2015/08/f26/petroleum_refining_bandwidth_report.pdf>: tabla 2-3 (p. 11 impresa, p. 25 del PDF), texto de la figura 2-4 (p. 16 impresa, p. 30 del PDF) y tabla 4-2 (p. 22 impresa, p. 36 del PDF). Abierto. Calor latente a 12 bar por CoolProp. **Supuesto mío:** 7,33 bbl/t de crudo; el orden de magnitud no depende de él.
- **¿Ya conocido?** No. `AUDITORIA_TALARA.md` usa estos 66 M USD para concluir que «la refinería es energía»; esa conclusión descansa en este dato. Parece un consumo de planta real dejado en una base unas 9 veces menor.

```python
d = L("talara"); r, x = R(d)
v = next(e for e in d["opex_extras"] if "Vapor" in e["name"]); print(v["name"], v["flowrate"], "t/a", v["price_usd_per_unit"], "USD/t")
print("costo M USD/a", v["flowrate"]*v["price_usd_per_unit"]/1e6, " CUT", x["CUT"], " t/t crudo", v["flowrate"]/5e5)
lat = (P("H","P",12.013e5,"Q",1,"Water") - P("H","P",12.013e5,"Q",0,"Water"))      # J/kg
btu = v["flowrate"]*1e3*lat/1055.06/(5e5*7.33)
print("Btu/bbl de vapor", round(btu), " DOE vapor", round(748e12/5540e6), " DOE total", round(3176e12/5540e6), " razon", round(btu/(748e12/5540e6), 1))
d["opex_extras"].remove(v); print("sin esa fila", R(d)[1])
```

Salida:

```text
Vapor proceso (cogen 606 t/h) 4400000.0 t/a 15.0 USD/t
costo M USD/a 66.0  CUT 67.602  t/t crudo 8.8
Btu/bbl de vapor 2258983  DOE vapor 135018  DOE total 573285  razon 16.7
sin esa fila {'ISBL': 50.93, 'ingresos': 235.43, 'materias': 236.0, 'CUT': 1.602, 'VPN': -274.79, 'v': 'INVIABLE'}
```

#### G3-03 — `solvent_rec`: el producto «hexano» es agua y el hexano sale como residuo

- **Ejemplo:** `solvent_rec`
- **Dónde:** CF-101 (centrífuga decantadora), corrientes S-hexano y S-agua
- **Valor actual:** S-hexano (producto, 820 USD/t) = 1 746 t/a de agua al 100 %. S-agua (residuo, 0 USD/t) = 58 254 t/a con 99,9 % de hexano.
- **Valor esperado:** S-hexano debe llevar la fase liviana (hexano) y S-agua la pesada (agua). Ingreso del orden de 47,8 M USD/a con el precio del ejemplo, no 1,43. Con la alimentación a 0 USD/t el VPN tampoco sería representativo: falta el costo del solvente.
- **Fuente:** balance por componente y contradicción interna: `main_component` de S-hexano es `hexane`. La causa se ve en `flowsheet_solver.py:4323-4356` (`_sep_liquid_liquid`): la fase pesada va a la primera salida y las dos corrientes del JSON no declaran puerto de origen.
- **¿Ya conocido?** No encontrado en `docs/`. Se parece al BUG 1/2 de `BUGS_ENCONTRADOS_EJEMPLOS.md` (salidas asignadas por orden), pero en otro equipo.

```python
d = L("solvent_rec"); r, x = R(d); print(x)
for n in ("S-hexano", "S-agua"):
    s = st(r, n); print(n, s["role"], round(s["mass_flow"]), "t/a", {c: round(w, 4) for c, w in s["composition"].items()}, S(d, n)["price_usd_per_tm"], "USD/t", "puerto:", repr(S(d, n).get("src_port")))
```

Salida:

```text
{'ISBL': 1.23, 'ingresos': 1.43, 'materias': 0.0, 'CUT': 0.114, 'VPN': -0.36, 'v': 'INVIABLE'}
S-hexano product 1746 t/a {'water': 1.0} 820.0 USD/t puerto: ''
S-agua waste 58254 t/a {'hexane': 0.9991, 'water': 0.0009} 0.0 USD/t puerto: ''
```

#### G3-04 — `industrial`: el enfriador E-103 mide 31 583 m² y es el 89 % del ISBL

- **Ejemplo:** `industrial`
- **Dónde:** E-103 (cabezal flotante)
- **Valor actual:** S = 31 583 m² fijada, CBM 216,2 M USD de un ISBL de 244,1 M USD. Con 2,51 MW y un ΔT logarítmico de 67 K, la U implícita es 1,2 W/m²·K.
- **Valor esperado:** Unos 125 m² con U = 300 W/m²·K. **Esa U es un supuesto mío**; aun con U = 30 bastarían 1 250 m². La correlación usada admite hasta 1 000 m². Con 250 m² el ISBL baja a 28,2 M USD y el veredicto pasa de INVIABLE a VIABLE.
- **Fuente:** balance de calor del agua (30 → 35 °C, CoolProp) y área A = Q/(U·ΔT). El rango está en `equipment_costs.py:113`.
- **¿Ya conocido?** No como error. El PR #192 deja fuera de su cambio las S fijadas por el usuario. `ANALISIS_GRUPO3` da un ISBL de 27,7 M USD: el área entró después.

```python
import math
d = L("industrial"); r, x = R(d); print(x, cbm(r, "E-103"))
m = st(r, "S-CW-supply")["mass_flow"]*1000/8760/3600
Q = m*(P("H","T",308.15,"P",5e5,"Water") - P("H","T",303.15,"P",5e5,"Water"))
a, b = 251.85-35, 40-30; dt = (a-b)/math.log(a/b)
print("Q kW", round(Q/1e3), " LMTD K", round(dt, 1), " U implicita", round(Q/31583/dt, 2), " A con U=300:", round(Q/300/dt), "m2")
B(d, "E-103")["S"] = 250; print("E-103 = 250 m2", R(d)[1])
```

Salida:

```text
{'ISBL': 244.1, 'ingresos': 52.72, 'materias': 9.0, 'CUT': 3.075, 'VPN': -284.97, 'v': 'INVIABLE'} {'E-103': (31583.0, 216229728)}
Q kW 2510  LMTD K 67.2  U implicita 1.18  A con U=300: 124 m2
E-103 = 250 m2 {'ISBL': 28.19, 'ingresos': 52.72, 'materias': 9.0, 'CUT': 3.075, 'VPN': 110.05, 'v': 'VIABLE'}
```

#### G3-05 — `gas_sweet`: el regenerador consume 12,3 MW que nadie paga

- **Ejemplo:** `gas_sweet`
- **Dónde:** T-102 (regenerador), T-101 (absorbedor) y E-103 (rehervidor)
- **Valor actual:** T-102 pide 12 293 kW y T-101 3 584 kW, sin fila de servicio. El rehervidor E-103, que debería aportar el calor, tiene carga 0 kW (entra y sale a 125 °C) aunque cuesta 7,4 M USD.
- **Valor esperado:** Los 12 293 kW equivalen a 195 600 t/a de vapor LP, 3,91 M USD/a (1,56 M USD/a tras el factor 0,40 del repo). Con ese cargo el VPN pasa de −0,18 a −7,25 M USD. En T-101 el signo también es sospechoso: absorber H₂S y CO₂ libera calor, y el ejemplo le hace pedirlo.
- **Fuente:** balance de energía del propio ejemplo y precio y Δh de `equipment_ports.UTILITIES`. La causa está en `flowsheet_export.py`, `compute_utilities_from_duties`: omite recipientes y torres sin columna activa porque supone que el calor está en un intercambiador explícito, y aquí no lo está.
- **¿Ya conocido?** En parte: `AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` advierte que las cargas son aproximadas y que falta el calor de absorción, pero no que el vapor quede sin cobrar.

```python
d = L("gas_sweet"); r, x = R(d); print(x); print("kW", bl(r, "T-101", "T-102", "E-103"), " servicios:", ut(r, "T-101", "T-102", "E-103"))
c = ep.utility_consumption("steam_LP", 12293.2); print("vapor LP t/a", round(c), " USD/a", round(20*c))
d["opex_extras"].append(dict(name="rehervidor", flowrate=0.4*c, price_usd_per_unit=20.0, units="tm", time_basis="year", stream="Utilities"))
print("con el vapor (x0,40)", R(d)[1])
```

Salida:

```text
{'ISBL': 13.5, 'ingresos': 202.57, 'materias': 185.0, 'CUT': 1.958, 'VPN': -0.18, 'v': 'INVIABLE'}
kW {'T-101': 3584.0, 'T-102': 12293.2, 'E-103': 0.0}  servicios: []
vapor LP t/a 195564  USD/a 3911276
con el vapor (x0,40) {'ISBL': 13.5, 'ingresos': 202.57, 'materias': 185.0, 'CUT': 3.523, 'VPN': -7.25, 'v': 'INVIABLE'}
```

#### G3-06 — `hda_full`: el efluente a 200 °C se evalúa como líquido y desaparecen 5,4 MW de recuperación

- **Ejemplo:** `hda_full`
- **Dónde:** S-5-hot, S-5, E-102 (caldera de recuperación), E-102T y V-101
- **Valor actual:** E-102 enfría 180 131 t/a de 503,7 a 200 °C cediendo solo 72 kW. S-5-hot no declara fase y su entalpía (1 578 kJ/kg) es la de líquido, con H₂ y CH₄ incluidos. Además S-5 lleva fracción de vapor 0,088 cuando V-101 separa 48,8 % de gas; por eso V-101, un separador, carga −5 242 kW sin servicio.
- **Valor esperado:** S-5-hot es vapor: Σ(p/Psat) de benceno y tolueno a 200 °C y 28,5 bar es 0,33, por debajo de 1. Con esa fase E-102 cede unos 5 450 kW y genera unas 73 000 t/a de vapor MP (1,82 M USD/a, frente a 24 000 USD/a). Al corregir solo S-5-hot, el VPN pasa de −0,5 a +8,0 M USD y el veredicto a VIABLE.
- **Fuente:** termodinámica: entalpías del propio motor y Psat de CoolProp (criterio de rocío ideal).
- **¿Ya conocido?** En parte: `D1_ENTALPIA_RESIDUAL.md` (tabla de cambios, fila `hda_full`) anota que S-5-hot se evalúa como líquido, sin tratarlo como error ni cuantificarlo. El PR #197 corrige S-9 y S-10, no estas corrientes.
- **Nota:** Con solo ese cambio E-102T pasa a +2 000 kW, porque S-5 sigue con 0,088: hay que corregir las dos corrientes juntas. El valor de VPN es por tanto orientativo.

```python
d = L("hda_full"); r, x = R(d); print(x); print(bl(r, "E-102", "E-102T", "V-101"), "fase:", repr(st(r, "S-5-hot")["phase"]), "servicios", ut(r, "E-102", "E-102T", "V-101"))
MW = dict(toluene=92.14, benzene=78.11, hydrogen=2.016, methane=16.04); c = st(r, "S-5-hot")["composition"]
n = {k: c[k]/MW[k] for k in MW}; t = sum(n.values())
print("suma p/Psat a 200 C:", round(sum(n[k]/t*28.5e5/P("P","T",473.15,"Q",0,k) for k in ("toluene", "benzene")), 2))
print("gas en V-101:", round(st(r, "S-gas-recic")["mass_flow"]/st(r, "S-5")["mass_flow"], 3), " declarado en S-5:", S(d, "S-5")["vapor_fraction"])
S(d, "S-5-hot").update(phase="vapor", phase_locked=True, vapor_fraction=1.0)
r, x = R(d); print("S-5-hot vapor", x, bl(r, "E-102", "E-102T", "V-101"), ut(r, "E-102"))
```

Salida:

```text
{'ISBL': 28.83, 'ingresos': 66.59, 'materias': 49.81, 'CUT': 1.799, 'VPN': -0.53, 'v': 'INVIABLE'}
{'E-102': -71.8, 'V-101': -5241.8, 'E-102T': -3376.4} fase: '' servicios [('E-102', 'bfw_to_steam_MP', 961, -24026), ('E-102T', 'cooling_water', 1690150, 507045)]
suma p/Psat a 200 C: 0.33
gas en V-101: 0.488  declarado en S-5: 0.088
S-5-hot vapor {'ISBL': 28.83, 'ingresos': 66.59, 'materias': 49.81, 'CUT': -0.083, 'VPN': 7.97, 'v': 'VIABLE'} {'E-102': -5448.5, 'V-101': -5241.8, 'E-102T': 2000.3} [('E-102', 'bfw_to_steam_MP', 72959, -1823975)]
```

#### G3-07 — `reformer_whb`: un reformador sin reacción, con veredicto VIABLE por materia prima gratis

- **Ejemplo:** `reformer_whb`
- **Dónde:** H-201, S-mix, S-hot y S-frio
- **Valor actual:** El gas sale de H-201 a 850 °C con la misma composición de entrada (CH₄ 25 %, agua 75 % en masa). H-201 absorbe 36,75 MW, todo calor sensible. S-mix (225 000 t/a de CH₄ a 380 °C) y S-frio valen 0 USD/t, y el VPN es +31,3 M USD.
- **Valor esperado:** A 850 °C y 25 bar el equilibrio convierte cerca del 77 % del CH₄ y pide unos 73 MW adicionales de calor de reacción. En lo económico, con el CH₄ a los 180 USD/t que usan `gas_sweet` y `talara`, el VPN es −253,8 M USD. Con factor de integración 1,0 y sin costo de metano ya da −0,2 M USD: el veredicto sale de cobrar solo el 40 % del combustible y vender el 100 % del vapor.
- **Fuente:** equilibrio de reformado y desplazamiento, calculado con Hf, S° y Cp de la biblioteca `thermo`; precios internos de otros ejemplos.
- **¿Ya conocido?** Parcial: la fase de S-frio está en D3 y en el PR #197. No se encontró nada sobre la falta de reacción ni sobre el veredicto.

```python
import math, econ_defaults as ed
from scipy.optimize import fsolve; from thermo import Chemical; from chemicals.reaction import Hfg, S0g
d = L("reformer_whb"); r, x = R(d); print(x, bl(r, "H-201")); print(st(r, "S-mix")["composition"], "->", st(r, "S-hot")["composition"])
T = 1123.15; g = {}
for n in ("methane", "water", "carbon monoxide", "carbon dioxide", "hydrogen"):
    c = Chemical(n); cp = c.HeatCapacityGas; h = Hfg(c.CAS) + cp.T_dependent_property_integral(298.15, T)
    g[n] = (h, h - T*(S0g(c.CAS) + cp.T_dependent_property_integral_over_T(298.15, T)))
def dl(i, s): return sum(v*g[n][i] for n, v in s.items())
r1 = {"carbon monoxide": 1, "hydrogen": 3, "methane": -1, "water": -1}; r2 = {"carbon dioxide": 1, "hydrogen": 1, "carbon monoxide": -1, "water": -1}
K1, K2 = (math.exp(-dl(1, s)/8.314/T) for s in (r1, r2)); m = 9e8/8760/3600; w = (m*.75/.018015)/(m*.25/.016043)
f = lambda z: [math.log((z[0]-z[1])*(3*z[0]+z[1])**3/((1-z[0])*(w-z[0]-z[1]))*(25/(1+w+2*z[0]))**2/K1), math.log(z[1]*(3*z[0]+z[1])/((z[0]-z[1])*(w-z[0]-z[1]))/K2)]
X, Y = fsolve(f, [.77, .28]); print("K1 %.0f K2 %.3f conversion CH4 %.2f, Q reaccion %.0f MW" % (K1, K2, X, m*.25/.016043*(X*dl(0, r1)+Y*dl(0, r2))/1e6))
S(d, "S-mix")["price_usd_per_tm"] = .25*180; print("CH4 a 180 USD/t", R(d)[1])
ed.set_heat_integration_factor(1.0); print("factor 1,0", R(L("reformer_whb"))[1])
```

Salida:

```text
{'ISBL': 21.73, 'ingresos': 0.0, 'materias': 0.0, 'CUT': -13.599, 'VPN': 31.35, 'v': 'VIABLE'} {'H-201': 36754.3}
{'methane': 0.25, 'water': 0.75} -> {'methane': 0.25, 'water': 0.75}
K1 527 K2 0.921 conversion CH4 0.77, Q reaccion 73 MW
CH4 a 180 USD/t {'ISBL': 21.73, 'ingresos': 0.0, 'materias': 40.5, 'CUT': -13.599, 'VPN': -253.83, 'v': 'INVIABLE'}
factor 1,0 {'ISBL': 21.73, 'ingresos': 0.0, 'materias': 0.0, 'CUT': -7.643, 'VPN': -0.16, 'v': 'INVIABLE'}
```

### Gravedad media

#### G3-08 — `industrial`: la columna de metanol no purifica

- **Ejemplo:** `industrial`
- **Dónde:** T-201, S-degassed, S-vap y S-bot
- **Valor actual:** Entra metanol al 98,84 % en masa y sale destilado al 98,84 %; por el fondo van 2,9 t/a de 47 926. Se declara `column_x_D_LK` = 0,99 y el destilado queda en 0,98 molar. El rehervidor usa 231 kW y S-vap se declara líquido a 65 °C.
- **Valor esperado:** Evaporar ese destilado una sola vez, sin reflujo, exige 1 642 kW a 1,5 bar (el ejemplo declara además un factor de reflujo de 1,4). La saturación del metanol a esa presión es 74,8 °C, no 65 °C. O la columna separa y cuesta varios MW, o sobra.
- **Fuente:** balance por componente y propiedades del metanol en CoolProp.
- **¿Ya conocido?** No como error. `AUDITORIA_MOTOR_2026-11.md` solo dice que «la columna shortcut incluye sus deberes de condensador y rehervidor».

```python
d = L("industrial"); r, x = R(d); print(bl(r, "T-201", "E-201"), "x_D declarado", B(d, "T-201")["column_x_D_LK"])
for n in ("S-degassed", "S-vap", "S-bot"):
    s = st(r, n); c = s["composition"]; print(n, round(s["mass_flow"], 1), "t/a", s["phase"], round(s["temperature_C"], 1), "C, MeOH masa", round(c["methanol"], 4), " molar", round(c["methanol"]/32.04/sum(c.get(k, 0)/M for k, M in (("methanol", 32.04), ("water", 18.015), ("methane", 16.04))), 3))
h = lambda q: P("H", "P", 1.5e5, "Q", q, "Methanol")
print("kW para evaporar el destilado:", round(st(r, "S-vap")["mass_flow"]*1e3/8760/3600*(h(1)-h(0))/1e3), " Tsat", round(P("T", "P", 1.5e5, "Q", 0, "Methanol")-273.15, 1))
```

Salida:

```text
{'T-201': 231.5, 'E-201': -104.2} x_D declarado 0.99
S-degassed 47926.0 t/a liquid 40.0 C, MeOH masa 0.9884  molar 0.98
S-vap 47923.1 t/a liquid 65.0 C, MeOH masa 0.9884  molar 0.98
S-bot 2.9 t/a liquid 96.4 C, MeOH masa 0.1343  molar 0.08
kW para evaporar el destilado: 1642  Tsat 74.8
```

#### G3-09 — `quimpac`: la electricidad de la celda se cobra 127 veces por debajo

- **Ejemplo:** `quimpac`
- **Dónde:** R-201, corriente E-DC-electrolisis y `opex_extras` «Energía eléctrica celda (kWh/t Cl2)»
- **Valor actual:** La celda consume 174,5 kW (1,53 GWh/a), pero la fila manual cobra 12 000 unidades × 0,08 = 960 USD/a. La unidad dice `tm` y el nombre kWh/t.
- **Valor esperado:** 1,53 GWh/a × 0,08 = 122 294 USD/a. Es el 13 % de los ingresos del ejemplo (0,96 M USD/a). Escala con el caudal, así que importará si el caso se lleva a tamaño real.
- **Fuente:** balance: potencia de Faraday que calcula el propio ejemplo (2,52 MWh/t Cl₂) por 8 760 h y el precio de electricidad del repo.
- **¿Ya conocido?** No. La física de la celda sí está documentada en `AUDITORIA_HNO3_CLORALCALI_2026-11.md`; el cobro no.

```python
d = L("quimpac"); r, x = R(d); kw = st(r, "E-DC-electrolisis")["energy_kW"]
e = next(e for e in d["opex_extras"] if "celda (" in e["name"]); print(e["name"], e["flowrate"], e["units"], "->", e["flowrate"]*e["price_usd_per_unit"], "USD/a")
print("celda kW", round(kw, 1), "->", round(kw*8760), "kWh/a ->", round(kw*8760*0.08), "USD/a; razon", round(kw*8760*0.08/960, 1)); print("electricidad cobrada:", [u for u in r["costing"]["utilities"] if "Elec" in u["name"]][0]["flowrate"], "kWh/a")
```

Salida:

```text
Energía eléctrica celda (kWh/t Cl2) 12000.0 tm -> 960.0 USD/a
celda kW 174.5 -> 1528691 kWh/a -> 122295 USD/a; razon 127.4
electricidad cobrada: 16772.071030361087 kWh/a
```

#### G3-10 — `quimpac`: el evaporador y el compresor de cloro son el 79 % del ISBL sin relación con su carga

- **Ejemplo:** `quimpac`
- **Dónde:** E-501 (evaporador de Ni) y K-301 (compresor de Cl₂ de titanio)
- **Valor actual:** E-501: 400 m² para 66,5 kW, 30,9 M USD (U implícita 10 W/m²·K). K-301: 500 kW para 1,6 kW, 7,1 M USD.
- **Valor esperado:** E-501: unos 4 m² con U = 1 000 W/m²·K (**supuesto mío**); el mínimo de la correlación es 10 m². Con 10 m² el ISBL cae de 48,3 a 19,2 M USD y el VPN de −99,3 a −38,5 M USD.
- **Fuente:** área A = Q/(U·ΔT) con vapor LP a 158,9 °C (CoolProp) y licor a 143 °C.
- **¿Ya conocido?** En parte: `ANALISIS_GRUPO3` dice que el equipo es de tamaño de planta y el caudal de laboratorio. Aquí se identifica qué dos equipos lo explican.

```python
d = L("quimpac"); r, x = R(d); print(x, cbm(r, "E-501", "K-301"), bl(r, "E-501", "K-301"))
dT = P("T", "P", 6.013e5, "Q", 0, "Water")-273.15-143; q = bl(r, "E-501")["E-501"]*1e3
print("dT", round(dT, 1), " U implicita", round(q/400/dT, 1), " A con U=1000", round(q/1000/dT, 1)); B(d, "E-501")["S"] = 10; print("E-501 = 10 m2", R(d)[1])
```

Salida:

```text
{'ISBL': 48.3, 'ingresos': 0.96, 'materias': 0.09, 'CUT': 0.014, 'VPN': -99.34, 'v': 'INVIABLE'} {'E-501': (400.0, 30914632), 'K-301': (500.0, 7093795)} {'K-301': 1.6, 'E-501': 66.5}
dT 15.9  U implicita 10.4  A con U=1000 4.2
E-501 = 10 m2 {'ISBL': 19.24, 'ingresos': 0.96, 'materias': 0.09, 'CUT': 0.014, 'VPN': -38.52, 'v': 'INVIABLE'}
```

#### G3-11 — Hornos que se cobran como vapor HP, que no alcanza su temperatura

- **Ejemplo:** `talara`, `feed_effluent`, `hen`
- **Dónde:** F-101, F-HTN y F-HTF de `talara`; F-101 de `feed_effluent` y de `hen`
- **Valor actual:** Vapor de 40 bar g (satura a 251,8 °C) cobrado en hornos que salen a 360, 340 y 310 °C (`talara`), 260 °C (`hen`) y 250 °C (`feed_effluent`, 1,8 K de diferencia). Suma 7,04 M USD/a en `talara`, antes del factor 0,40.
- **Valor esperado:** Combustible: son hornos de fuego directo. Con `fuel_gas` del propio repo, los tres de `talara` cuestan 2,89 M USD/a, 2,4 veces menos.
- **Fuente:** saturación del agua a 41 bar (CoolProp) y precios de `equipment_ports.UTILITIES`. `autoselect_heat_source` decide con la temperatura media del equipo, no con la de salida.
- **¿Ya conocido?** No. El PR #194 corrige calderas y `industrial` F-301, no estos hornos.

```python
print("Tsat 41,013 bar:", round(P("T", "P", 41.013e5, "Q", 0, "Water")-273.15, 1), "C")
for k, ns in (("talara", ("F-101", "F-HTN", "F-HTF")), ("feed_effluent", ("F-101",)), ("hen", ("F-101",))):
    r, x = R(L(k))
    for n in ns:
        i = next(b["id"] for b in r["blocks"] if b["name"] == n); q = bl(r, n)[n]; c = ep.utility_consumption("fuel_gas", q)
        print(k, n, "sale a", next(s["temperature_C"] for s in r["streams"] if s["src"] == i), "C", round(q), "kW", ut(r, n)[0][1:], "| fuel_gas", round(300*c), "USD/a")
```

Salida:

```text
Tsat 41,013 bar: 251.8 C
talara F-101 sale a 360.0 C 10052 kW ('steam_HP', 195040, 5461125) | fuel_gas 2237579 USD/a
talara F-HTN sale a 340.0 C 2014 kW ('steam_HP', 39084, 1094342) | fuel_gas 448375 USD/a
talara F-HTF sale a 310.0 C 895 kW ('steam_HP', 17358, 486031) | fuel_gas 199144 USD/a
feed_effluent F-101 sale a 250.0 C 386 kW ('steam_HP', 7485, 209568) | fuel_gas 85860 USD/a
hen F-101 sale a 260.0 C 347 kW ('steam_HP', 6741, 188753) | fuel_gas 77334 USD/a
```

#### G3-12 — Otros servicios que no alcanzan la temperatura del proceso

- **Ejemplo:** `hno3`, `talara`, `quimpac`
- **Dónde:** `hno3` E-501; `talara` E-FLEXIGAS y R-HTF; `quimpac` E-301 y E-302
- **Valor actual:** (a) E-501 calienta el gas de cola a 350 °C con vapor MP (188 °C). (b) E-FLEXIGAS enfría a 200 °C generando vapor HP a 250 °C, con un crédito de 2,19 M USD/a. (c) R-HTF, a 320 °C, usa vapor HP (251,8 °C). (d) E-301 enfría cloro a 15 °C y E-302 lo licúa a 20 °C con agua que entra a 30 °C.
- **Valor esperado:** (a) y (c) Combustible o intercambio con un gas más caliente. (b) El gas no puede bajar de 250 °C mientras hierve agua a 250 °C: vapor MP, o salida más caliente. (d) Refrigeración, o licuar a más presión: a 7 bar el cloro condensa a unos 21 °C y a 40 °C necesita 11,4 bar.
- **Fuente:** segunda ley (cruce de temperaturas), saturación del agua (CoolProp) y Psat del cloro (`thermo`). La temperatura de suministro de 30 °C es la de `equipment_ports.py`.
- **¿Ya conocido?** `AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` avisa que el calor de E-501 es «servicio externo», sin notar que el vapor MP no llega. El resto es nuevo.

```python
from thermo import Chemical
for k, ns in (("hno3", ("E-501",)), ("talara", ("E-FLEXIGAS", "R-HTF")), ("quimpac", ("E-301", "E-302"))):
    r, x = R(L(k))
    for n in ns:
        i = next(b["id"] for b in r["blocks"] if b["name"] == n)
        print(k, n, "sale a", [s["temperature_C"] for s in r["streams"] if s["src"] == i], "C", ut(r, n)[0][1:])
print("Tsat 12,013 bar", round(P("T", "P", 12.013e5, "Q", 0, "Water")-273.15, 1)); print("Psat Cl2 bar a 20/30/40 C", [round(Chemical("chlorine", T=t+273.15).Psat/1e5, 1) for t in (20, 30, 40)])
```

Salida:

```text
hno3 E-501 sale a [350.0] C ('steam_MP', 2426, 60641)
talara E-FLEXIGAS sale a [200.0] C ('bfw_to_steam_HP', 78337, -2193432)
talara R-HTF sale a [320.0, 320.0] C ('steam_HP', 1683, 47119)
quimpac E-301 sale a [15.0] C ('cooling_water', 390, 117)
quimpac E-302 sale a [20.0] C ('cooling_water', 2864, 859)
Tsat 12,013 bar 188.0
Psat Cl2 bar a 20/30/40 C [6.8, 8.9, 11.4]
```

#### G3-13 — Válvulas que calientan

- **Ejemplo:** `gas_sweet`, `hda_full`
- **Dónde:** VLV-102 de `gas_sweet` y VLV-HDA de `hda_full`
- **Valor actual:** VLV-102 absorbe 5 179 kW y se le cobran 82 395 t/a de vapor LP (1,65 M USD/a). VLV-HDA absorbe 56,5 kW (17 978 USD/a de vapor).
- **Valor esperado:** 0 kW: una válvula de expansión es isentálpica, así que la corriente debe enfriarse al vaporizar. En `gas_sweet` las temperaturas de entrada y salida son iguales (88 °C) y la salida ya lleva vapor. Ese calor pasa a ser carga del regenerador.
- **Fuente:** primera ley en una estrangulación adiabática. El propio repo la aplica en `talara` (V-DP-LET, 0 kW).
- **¿Ya conocido?** No.

```python
for k, n, a, b in (("gas_sweet", "VLV-102", "S-rich-hot", "S-rich-hot-out"), ("hda_full", "VLV-HDA", "S-liq", "S-liq-out")):
    r, x = R(L(k)); print(k, bl(r, n), ut(r, n), [(st(r, s)["temperature_C"], st(r, s)["pressure_bar"], st(r, s)["phase"]) for s in (a, b)])
r, x = R(L("talara")); print("talara", bl(r, "V-DP-LET"))
```

Salida:

```text
gas_sweet {'VLV-102': 5179.4} [('VLV-102', 'steam_LP', 82395, 1647894)] [(88.0, 5.0, 'liquid'), (88.0, 2.0, 'two_phase')]
hda_full {'VLV-HDA': 56.5} [('VLV-HDA', 'steam_LP', 899, 17978)] [(45.0, 28.0, 'liquid'), (45.0, 2.0, 'two_phase')]
talara {'V-DP-LET': 0.0}
```

#### G3-14 — Tamaños fijados que no corresponden a la carga

- **Ejemplo:** `industrial`, `hda_full`, `gas_sweet`, `talara`, `hno3`
- **Dónde:** equipos con `S_locked` de la salida
- **Valor actual:** Sobran: `industrial` K-202 (800 kW para 2,9; 3,2 M USD) y F-301 (12 000 kW para 1 460; 8,6 M USD), `hda_full` F-101 (25 000 kW para 8 454; 12,9 M USD, 45 % del ISBL), `hno3` K-101 (1 500 kW para 89) y TB-501 (1 000 kW para 99). Faltan: `gas_sweet` P-101 (40 kW para 467), `talara` E-HTD, E-HTF y E-RCA (250, 200 y 250 kg/h de vapor para 3 156, 866 y 4 820).
- **Valor esperado:** S del orden de la carga calculada. P-101 a 492 kW cuesta 0,39 M USD, no 0,07. Las tres calderas de recuperación de `talara` pasan de 0,22 a 0,95 M USD.
- **Fuente:** contradicción interna entre el tamaño costeado y la carga que resuelve el mismo ejemplo.
- **¿Ya conocido?** Es la misma clase que el PR #192, que solo cubre los tamaños calculados por el solver y deja igual los fijados.

```python
for k, ns in (("industrial", ("K-202", "F-301", "K-101")), ("hda_full", ("F-101",)), ("hno3", ("K-101", "TB-501")), ("gas_sweet", ("P-101",))):
    r, x = R(L(k)); print(k, "carga kW", bl(r, *ns), "(S, CBM)", cbm(r, *ns))
d = L("talara"); w = ("E-HTD", "E-HTF", "E-RCA"); r, x = R(d); print("talara kg/h", {u[0]: round(u[2]*1000/8760) for u in ut(r, *w)}, cbm(r, *w))
for n, s in zip(w, (3156, 866, 4820)): B(d, n)["S"] = s
print("talara corregido", cbm(R(d)[0], *w)); d = L("gas_sweet"); B(d, "P-101")["S"] = 492; print("P-101 corregido", cbm(R(d)[0], "P-101"))
```

Salida:

```text
industrial carga kW {'K-101': 2669.9, 'F-301': 1459.8, 'K-202': 2.9} (S, CBM) {'F-301': (12000.0, 8561755), 'K-101': (2000.0, 6219875), 'K-202': (800.0, 3206098)}
hda_full carga kW {'F-101': 8453.9} (S, CBM) {'F-101': (25000.0, 12925938)}
hno3 carga kW {'TB-501': -99.2, 'K-101': 88.9} (S, CBM) {'K-101': (1500.0, 2036968), 'TB-501': (1000.0, 2680575)}
gas_sweet carga kW {'P-101': 467.4} (S, CBM) {'P-101': (40.0, 65482)}
talara kg/h {'E-HTD': 3156, 'E-HTF': 866, 'E-RCA': 4820} {'E-HTD': (250.0, 76317), 'E-HTF': (200.0, 69734), 'E-RCA': (250.0, 76317)}
talara corregido {'E-HTD': (3156.0, 342162), 'E-HTF': (866.0, 144841), 'E-RCA': (4820.0, 465594)}
P-101 corregido {'P-101': (492.0, 392949)}
```

#### G3-15 — Aerorrefrigerantes que pagan agua de enfriamiento

- **Ejemplo:** `gas_sweet`, `industrial`, `hda_full`, `hno3`, `quimpac`, `solvent_rec`
- **Dónde:** E-102 y E-104 de `gas_sweet`; E-101, E-201 y E-202 de `industrial`; E-109 de `hda_full`; E-203 de `hno3`; E-301 de `quimpac`; E-101 de `solvent_rec`
- **Valor actual:** Todos los enfriadores por aire se cobran con `cooling_water`. En `gas_sweet` son 2,28 M USD/a antes del factor 0,40. Además E-104 rechaza 12,7 MW con 300 m²: para aire de 30 a 45 °C la U sería de unos 1 860 W/m²·K.
- **Valor esperado:** Electricidad de ventiladores y ningún consumo de agua de proceso. El valor de esa potencia no se estima aquí por falta de fuente. En E-104, una U de ese nivel no es propia de un enfriador por aire, cuyo lado aire limita; el rango típico no se pudo comprobar en una fuente abierta.
- **Fuente:** contradicción interna entre el tipo de equipo y el servicio (`equipment_ports.autoselect_heat_source` manda a agua todo enfriador que no sea caldera de recuperación). Cálculo propio del ΔT logarítmico.
- **¿Ya conocido?** No encontrado.

```python
import math
for k in ("gas_sweet", "industrial", "hda_full", "hno3", "quimpac", "solvent_rec"):
    r, x = R(L(k)); print(k, ut(r, *[b["name"] for b in r["blocks"] if "air" in b["eq_type"]]))
r, x = R(L("gas_sweet")); a, b = st(r, "S-lean-warm")["temperature_C"]-45, 40-30; dt = (a-b)/math.log(a/b); print("E-104 U implicita", round(-bl(r, "E-104")["E-104"]*1e3/300/dt), "W/m2K, LMTD", round(dt, 1))
```

Salida:

```text
gas_sweet [('E-102', 'cooling_water', 1242981, 372894), ('E-104', 'cooling_water', 6369801, 1910940)]
industrial [('E-201', 'cooling_water', 52156, 15647), ('E-202', 'cooling_water', 10, 3), ('E-306', '(closed loop)', 0, 0), ('E-304', '(closed loop)', 0, 0), ('E-101', 'cooling_water', 293372, 88012)]
hda_full [('E-109 purga', 'cooling_water', 1455, 437)]
hno3 [('E-203', 'cooling_water', 100323, 30097)]
quimpac [('E-301', 'cooling_water', 390, 117)]
solvent_rec [('E-101', 'cooling_water', 42605, 12781)]
E-104 U implicita 1863 W/m2K, LMTD 22.8
```

#### G3-16 — `hno3`: el vapor de la caldera de recuperación se acredita dos veces

- **Ejemplo:** `hno3`
- **Dónde:** E-201 y E-202, y `opex_extras` «Vapor AP recuperado (crédito WHB)»
- **Valor actual:** La fila manual acredita 100 000 USD/a (4 000 t a −25 USD/t) y los equipos ya acreditan 167 546 USD/a (4 655 t HP y 1 488 t MP).
- **Valor esperado:** Un solo crédito. Sin la fila manual el CUT pasa de −47 877 a +52 123 USD/a: la planta deja de «ganar» con sus servicios.
- **Fuente:** contradicción interna: los dos créditos describen el mismo vapor.
- **¿Ya conocido?** No.

```python
d = L("hno3"); r, x = R(d); print(x, ut(r, "E-201", "E-202")); e = next(e for e in d["opex_extras"] if "WHB" in e["name"]); print(e["name"], e["flowrate"], e["price_usd_per_unit"])
d["opex_extras"].remove(e); print("sin la fila manual", R(d)[1])
```

Salida:

```text
{'ISBL': 10.64, 'ingresos': 2.75, 'materias': 0.42, 'CUT': -0.048, 'VPN': -14.46, 'v': 'INVIABLE'} [('E-201', 'bfw_to_steam_HP', 4655, -130338), ('E-202', 'bfw_to_steam_MP', 1488, -37209)]
Vapor AP recuperado (crédito WHB) 4000.0 -25.0
sin la fila manual {'ISBL': 10.64, 'ingresos': 2.75, 'materias': 0.42, 'CUT': 0.052, 'VPN': -15.22, 'v': 'INVIABLE'}
```

#### G3-17 — Los consumibles declarados no entran al costo

- **Ejemplo:** `hno3`, `talara`, `sugar`, `industrial`, `hda_full`, `quimpac`, `gas_sweet`
- **Dónde:** `opex_extras` con categoría `Consumables`
- **Valor actual:** Catalizadores, membranas, cal y envases suman 0 en `simulate_cli.py --economics`: 2,125 M USD/a en `hno3`, 1,32 en `talara` y 0,336 en `sugar`, entre otros.
- **Valor esperado:** Sumarlos al costo de manufactura. La interfaz ofrece esa categoría y `flujoflujoclass.py` la totaliza aparte, así que los dos caminos del repo dan economías distintas.
- **Fuente:** contradicción interna: `flowsheet_export.categorize_opex` no tiene rama para `Consumables` y la fila se pierde sin aviso.
- **¿Ya conocido?** No. Es un defecto del motor visto desde los ejemplos; puede aparecer en otros grupos.

```python
for k in ("hno3", "talara", "sugar", "industrial", "hda_full", "quimpac", "gas_sweet"):
    d = L(k); c = [e for e in d["opex_extras"] if e["stream"] == "Consumables"]; a = R(d)[1]; t = sum(e["flowrate"]*e["price_usd_per_unit"] for e in c)
    for e in c: d["opex_extras"].remove(e)
    print(k, "consumibles", round(t), "USD/a; el VPN cambia al borrarlos:", R(d)[1]["VPN"] != a["VPN"])
```

Salida:

```text
hno3 consumibles 2125000 USD/a; el VPN cambia al borrarlos: False
talara consumibles 1320000 USD/a; el VPN cambia al borrarlos: False
sugar consumibles 336000 USD/a; el VPN cambia al borrarlos: False
industrial consumibles 134000 USD/a; el VPN cambia al borrarlos: False
hda_full consumibles 125000 USD/a; el VPN cambia al borrarlos: False
quimpac consumibles 79000 USD/a; el VPN cambia al borrarlos: False
gas_sweet consumibles 25000 USD/a; el VPN cambia al borrarlos: False
```

#### G3-18 — `feed_effluent` y `hen`: los intercambiadores que justifican el ejemplo cuestan cero

- **Ejemplo:** `feed_effluent`, `hen`
- **Dónde:** E-101 de `feed_effluent`; E-101 y E-102 de `hen`
- **Valor actual:** S = 0 m² y CBM = 0 USD. Además la recuperación se cuenta dos veces: F-101 ya está reducido por el cruce de calor y su servicio se multiplica otra vez por 0,40.
- **Valor esperado:** Área mayor que cero. En `feed_effluent`, 366 kW con ΔT logarítmico de 112 K piden unos 11 m² con U = 300 W/m²·K (**supuesto mío**). Para un ejemplo con la integración dibujada, el factor debería ser 1,0.
- **Fuente:** A = Q/(U·ΔT). El comentario de `econ_defaults.py` define el factor como el ahorro por cruce de corrientes. La carga de 366,0 kW es la de `D3_EJEMPLOS_WARNING.md`.
- **¿Ya conocido?** En parte: el canal `zero_cost_blocks` ya los lista (`AUDITORIA_SIZING_Y_PRESION.md`), pero el ejemplo sigue sin área. El doble conteo no está documentado.

```python
import math, econ_defaults as ed
for k in ("feed_effluent", "hen"): r, x = R(L(k)); print(k, x, [z["name"] for z in r["economics"]["capex"]["zero_cost_blocks"]], ut(r, "F-101"), [round(u["flowrate"]) for u in r["costing"]["utilities"] if "Steam" in u["name"]])
a, b = 250-150, 155.7-30; dt = (a-b)/math.log(a/b); print("LMTD", round(dt), " A(U=300)", round(366e3/300/dt, 1))
ed.set_heat_integration_factor(1.0); print("factor 1,0:", {k: R(L(k))[1]["CUT"] for k in ("feed_effluent", "hen")})
```

Salida:

```text
feed_effluent {'ISBL': 3.31, 'ingresos': 35.25, 'materias': 35.0, 'CUT': 0.085, 'VPN': -60.53, 'v': 'INVIABLE'} ['E-101'] [('F-101', 'steam_HP', 7485, 209568)] [2994]
hen {'ISBL': 3.41, 'ingresos': 48.6, 'materias': 48.0, 'CUT': 0.077, 'VPN': -77.31, 'v': 'INVIABLE'} ['E-101', 'E-102'] [('F-101', 'steam_HP', 6741, 188753)] [2696]
LMTD 112  A(U=300) 10.9
factor 1,0: {'feed_effluent': 0.21, 'hen': 0.19}
```

#### G3-19 — El metanol se vende a 1 100 USD/t y en otros ejemplos se compra a 350–500

- **Ejemplo:** `industrial`
- **Dónde:** S-MeOH
- **Valor actual:** 1 100 USD/t en `industrial` (y en `methanol`).
- **Valor esperado:** Un solo criterio de precio por producto. Los demás ejemplos usan 480 y 500 USD/t como materia prima (`biodiesel`, `acetic`) y 350 en `letdown`. Con 500 USD/t los ingresos bajan a 24,0 M USD/a.
- **Fuente:** contradicción interna entre ejemplos. El precio de mercado no se verificó (ver sección 4).
- **¿Ya conocido?** No.

```python
import glob
for f in sorted(glob.glob("data/examples/[a-z]*.json")):
    for s in (json.load(open(f)).get("streams") or {}).values():
        c = s.get("composition") or {}
        if (c.get("methanol", 0) > .85 or "meoh" in s["name"].lower()) and s.get("price_usd_per_tm"): print(f.split("/")[-1], s["name"], s["role"], s["price_usd_per_tm"])
d = L("industrial"); print(R(d)[1]); S(d, "S-MeOH")["price_usd_per_tm"] = 500; print("a 500", R(d)[1])
```

Salida:

```text
acetic.json S-MeOH feed 500.0
biodiesel.json S-meoh feed 480.0
industrial.json S-MeOH product 1100.0
letdown.json S-feed feed 350
letdown.json S-lp product 355
methanol.json S-MeOH product 1100.0
sidedraw.json S-top product 320
{'ISBL': 244.1, 'ingresos': 52.72, 'materias': 9.0, 'CUT': 3.075, 'VPN': -284.97, 'v': 'INVIABLE'}
a 500 {'ISBL': 244.1, 'ingresos': 23.96, 'materias': 9.0, 'CUT': 3.075, 'VPN': -461.65, 'v': 'INVIABLE'}
```

### Gravedad baja

#### G3-20 — Vapor vivo cobrado en cada efecto

- **Ejemplo:** `sugar`
- **Dónde:** EV-101 a EV-105
- **Valor actual:** Los cinco evaporadores pagan 657 364 t/a de vapor LP para evaporar 549 950 t/a (0,84 t de agua por t de vapor), mientras sus vapores a 110, 95, 80 y 65 °C salen como residuo.
- **Valor esperado:** Las temperaturas son las de un múltiple efecto. Condensar el vapor de EV-101 (200 000 t/a) libera unos 14,1 MW, más que los 11,4 MW que pide EV-102 a 95 °C.
- **Fuente:** balance de energía con el calor latente a 110 °C (CoolProp).
- **¿Ya conocido?** Sí, el alcance está declarado en `AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` («no se debe interpretar cada carga como vapor vivo»). Lo nuevo es que la economía sí las cobra así; el factor 0,40 lo compensa solo en parte.

```python
r, x = R(L("sugar")); n = [b["name"] for b in r["blocks"] if b["name"].startswith("EV-")]
va = sum(s["mass_flow"] for s in r["streams"] if s["name"].startswith("S-vap") and "dry" not in s["name"]); t = sum(u[2] for u in ut(r, *n))
print("vapor LP", t, "agua evaporada", round(va), "economia", round(va/t, 2)); lat = P("H","T",383.15,"Q",1,"Water")-P("H","T",383.15,"Q",0,"Water")
print("latente EV-101 MW", round(2e8/8760/3600*lat/1e6, 1), " EV-102 kW", bl(r, "EV-102"))
```

Salida:

```text
vapor LP 657364 agua evaporada 549950 economia 0.84
latente EV-101 MW 14.1  EV-102 kW {'EV-102': 11446.2}
```

#### G3-21 — El calor de interenfriado de los compresores no aparece

- **Ejemplo:** `industrial`, `hda_full`
- **Dónde:** K-101 de `industrial`, K-102 de `hda_full`
- **Valor actual:** K-101 consume 2 670 kW y el gas gana 635 kW: unos 2 035 kW salen por los interenfriadores, sin servicio ni equipo. En K-102 son unos 383 kW.
- **Valor esperado:** Una carga de agua: para K-101, 1,02 Mt/a (unos 306 000 USD/a, antes del 0,40).
- **Fuente:** balance de energía con la entalpía del propio motor.
- **¿Ya conocido?** `compressor_thermo.py` calcula ese calor (`Q_intercool`), pero no llega a los servicios. No encontrado en `docs/`.

```python
import stream_enthalpy as sh
for k, n, a, b in (("industrial", "K-101", "S-fresh", "S-1"), ("hda_full", "K-102", "S-H2-makeup", "S-H2-makeup-k")):
    r, x = R(L(k)); h = lambda s: sh.specific_enthalpy_kJ_kg(s["composition"], s["temperature_C"], s["phase"]); s1, s2 = st(r, a), st(r, b)
    q = bl(r, n)[n] - s1["mass_flow"]*1e3/8760/3600*(h(s2)-h(s1)); c = ep.utility_consumption("cooling_water", q); print(k, n, bl(r, n)[n], "kW; al agua", round(q), "kW ->", round(c), "t/a", round(.3*c), "USD/a")
```

Salida:

```text
industrial K-101 2669.9 kW; al agua 2035 kW -> 1018515 t/a 305555 USD/a
hda_full K-102 561.0 kW; al agua 383 kW -> 191933 t/a 57580 USD/a
```

#### G3-22 — Cargas de enfriamiento en columnas y separadores sin servicio

- **Ejemplo:** `hda_full`, `talara`, `gas_sweet`
- **Dónde:** V-101 de `hda_full`, T-101 de `talara`, V-102 de `gas_sweet`
- **Valor actual:** V-101 cede 5 242 kW, T-101 cede 5 236 kW y V-102 cede 1 625 kW, sin agua cobrada. La de V-101 es consecuencia de G3-06.
- **Valor esperado:** Agua para 5,2 MW: 2,62 Mt/a, unos 786 000 USD/a en `talara` antes del factor 0,40.
- **Fuente:** balance de energía del ejemplo y `equipment_ports.utility_consumption`.
- **¿Ya conocido?** En parte: es una regla deliberada del exportador (G3-05), y el PR #197 mueve al enfriador la carga equivalente de `talara` V-SYNGAS-AGUA.

```python
for k, n in (("hda_full", "V-101"), ("talara", "T-101"), ("gas_sweet", "V-102")):
    r, x = R(L(k)); q = -bl(r, n)[n]; c = ep.utility_consumption("cooling_water", q); print(k, n, q, "kW; cobrado:", ut(r, n), "; agua", round(c), "t/a", round(.3*c), "USD/a")
```

Salida:

```text
hda_full V-101 5241.8 kW; cobrado: [] ; agua 2623895 t/a 787169 USD/a
talara T-101 5235.6 kW; cobrado: [] ; agua 2620792 t/a 786238 USD/a
gas_sweet V-102 1625.4 kW; cobrado: [] ; agua 813629 t/a 244089 USD/a
```

#### G3-23 — Tanques atmosféricos de techo cónico con gas o con vapor a 20 bar

- **Ejemplo:** `talara`, `industrial`
- **Dónde:** `talara` HEADER-VAPOR-SMR y TK-GAS-NATURAL; `industrial` TK-100
- **Valor actual:** HEADER-VAPOR-SMR guarda vapor a 300 °C y 20 bar en un tanque de techo cónico de 6 554 m³ (0,83 M USD) cuyo `P_op_bar` es 1,013. TK-GAS-NATURAL (22 430 m³, 2,17 M USD) y TK-100 (30 000 m³, 2,80 M USD) guardan metano y gas de síntesis en equipos del mismo tipo.
- **Valor esperado:** Un cabezal o una entrada de borde sin equipo. Suman el 6 % del ISBL de `talara` y, sin E-103, cerca del 10 % del de `industrial`.
- **Fuente:** contradicción interna: la corriente de salida está a 20 bar y el equipo declara 1,013 bar. La objeción para los gases a presión atmosférica es de tipo de equipo y no trae fuente abierta.
- **¿Ya conocido?** No. El recorte de TK-100 a 30 000 m³ está en el PR #192.

```python
for k, ns, s in (("talara", ("HEADER-VAPOR-SMR", "TK-GAS-NATURAL"), "C21-steam"), ("industrial", ("TK-100",), "S-fresh")):
    d = L(k); r, x = R(d); q = st(r, s); print(k, cbm(r, *ns), {n: (B(d, n)["eq_type"], B(d, n)["P_op_bar"]) for n in ns}, s, q["phase"], q["temperature_C"], "C", q["pressure_bar"], "bar")
```

Salida:

```text
talara {'HEADER-VAPOR-SMR': (6553.649229992388, 829052), 'TK-GAS-NATURAL': (22434.495515282008, 2172619)} {'HEADER-VAPOR-SMR': ('Storage tank — cone roof', 1.01325), 'TK-GAS-NATURAL': ('Storage tank — cone roof', 1.01325)} C21-steam vapor 300.0 C 20.0 bar
industrial {'TK-100': (30000.0, 2804373)} {'TK-100': ('Storage tank — cone roof', 1.0)} S-fresh gas 25.0 C 1.013 bar
```

## 4. No confirmados

| Ejemplo | Dónde | Valor actual | Sospecha | Qué falta |
|---|---|---|---|---|
| `hno3` | `opex_extras` «Catalizador Pt-Rh» | 25 t/a a 85 000 USD/t (85 USD/kg) para 3 531 t/a de HNO₃ al 100 %: 7 kg de catalizador por tonelada de ácido | La reposición real se mide en gramos por tonelada y el precio por kilo es muy superior. Los dos errores se compensan en parte | Abrir una fuente de pérdidas de platino y otra de precio. Hoy la fila no afecta el VPN (G3-17) |
| `hno3` | A15-stack | 695 ppmv de NO + NO₂; 4,4 kg por t de ácido, expresado como NO₂ | Por encima de los límites de emisión para plantas nuevas | Abrir 40 CFR 60, subpartes G y Ga (ecfr.gov bloqueado). La falta de tratamiento final ya está declarada |
| `hda_full`, `hno3`, `reformer_whb`, `talara` | R-101 (640 °C), E-201 (900 °C a la entrada), H-201 (850 °C) y R-SMR (850 °C) | Costeados en acero al carbono (`CS`) | El acero al carbono no sirve a esas temperaturas; el costo está subestimado | Una fuente abierta de temperatura máxima de diseño |
| `quimpac` | S-acid-spent | Ácido de secado agotado al 46 % | Muy diluido para secar cloro; viene de no retirar antes el agua condensada en E-301 | Fuente de operación de torres de secado |
| `gas_sweet` | Regeneración | 12,3 MW para 2,5 Mt/a de solvente | Orden de magnitud razonable | bre.com está bloqueado; solo vi la regla de vapor por galón en un resumen de buscador |
| `gas_sweet` | S-makeup | 2 500 USD/t de solución al 40 %, es decir 6 250 USD/t de MDEA | Alto | Un precio con fuente |
| `gas_sweet`, `talara` | S-acid-gas y S-gas-agrio-a-tratamiento | 30 000 y 11 400 t/a de H₂S salen con costo 0 | Falta el costo de recuperar o tratar el azufre | Costo de tratamiento con fuente. La unidad omitida ya está declarada en `talara` |
| `industrial` | R-101 | 4,45 MW a 252 °C se rechazan a agua de enfriamiento (668 572 USD/a) | Un reactor de metanol suele generar vapor | Fuente del diseño típico |
| `industrial` | S-MeOH | 1 100 USD/t | Superior al mercado | Serie de precios abierta. La contradicción interna sí está confirmada (G3-19) |
| `sugar` | S-melaza | 48 % de sacarosa y 73 % de sólidos | Pureza alta para una melaza final | Fuente abierta (epa.gov bloqueado) |
| `quimpac` | S-naoh-50-producto | 450 USD/t de solución, unos 900 USD/t de NaOH seco | Puede confundir la base húmeda con la seca | Fuente de precio con su base |

## 5. Lo que no se revisó

- El veredicto económico corregido de cada planta: los VPN de los hallazgos cambian una sola cosa por vez y no se suman.
- Mano de obra (`col`), capital de trabajo, factor γ y coeficientes de costo de manufactura.
- Factores de material y de presión de cada equipo, y las correlaciones de costo contra su fuente.
- Volumen y tiempo de residencia de reactores y recipientes; diámetro y altura de columnas.
- Rendimientos de FCC y de Flexicoking, recuperaciones de amina y conversiones declaradas: el repo las presenta como supuestos.
- Precios de mercado de 2024 y tarifas de servicios (vapor, agua, electricidad, gas): solo se comprobó su coherencia interna.
- La corrección de los PR #192, #194, #195 y #197; se leyeron sus descripciones para no repetir hallazgos.
- La interfaz gráfica y el modelo transitorio de estos ejemplos.

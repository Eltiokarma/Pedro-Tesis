# Auditoría de ejemplos — Grupo 5: química, y cuatro ejemplos sin grupo

Fecha: 2026-12-25. Base auditada: `main` en `eda2553`.
Ejemplos: `sulfuric`, `acetic`, `ldpe`, `chloralkali_hcl`, `urea`, `soap`, `ethylene_crk` (grupo 5) y
`salt_crystal`, `cyclone`, `centrifuge`, `cooling`, que ningún documento de grupo cubre.

## Alcance y método

Cada ejemplo se resolvió con `simulate_engine.simulate` y se rehízo el balance a partir de las corrientes:
masa, componentes y, en cada bloque, entalpía de salida menos entrada contra `duty` y calor de reacción.
Las reacciones se contrastaron con entalpías de formación (tablas del CRC que trae el paquete `chemicals`);
los fluidos puros, con CoolProp; las fases mezcladas, con un flash Peng-Robinson del paquete `thermo`
(k_ij = 0). Los caudales del modelo están en t/año sobre 8 760 h. Este trabajo no cambió código ni ejemplos.

«Confirmado» quiere decir que el fragmento reproduce el valor actual y que el esperado viene de un cálculo
independiente incluido o de una fuente consultada. Las fuentes web se leyeron **en el texto que devuelve el
buscador**, no abriendo el documento: por eso no llevan página (ver «Fuentes»). Los fragmentos se ejecutan
desde la raíz del repo con `QT_QPA_PLATFORM=offscreen`.

## Resumen por ejemplo

Todos cierran masa global y por componente, y conservan átomos en los reactores.

| Ejemplo | Estado del solver | Qué se halló | Qué salió bien |
|---|---|---|---|
| `sulfuric` | ok | G5-04, 10, 16, 20, 21 | Calor de R-101 y R-102 coherente con las entalpías de formación; ácido al 98 % |
| `acetic` | ok | G5-08, 09, 13, 20, 21, 22, 24 | Calor de R-101 (−124,6 kW de reacción); masa |
| `ldpe` | ok | G5-02, 11, 18, 20, 21 | Trabajo de compresión a menos de 20 % de CoolProp en las tres etapas |
| `chloralkali_hcl` | ok | G5-06, 20, 21, 26 | Faraday (2,52 kWh/kg Cl₂), relación NaOH/Cl₂/H₂, calor de R-201, HCl al 33 % |
| `urea` | ok | G5-03, 11, 12, 19, 20, 21 | Trabajo de las cuatro etapas de CO₂ a menos de 6 % de CoolProp |
| `soap` | warning (Cp estimado, ya conocido, D3.3) | G5-20, 21, 23 | Estequiometría NaOH/trioleína; NaOH al 50 % con precio coherente |
| `ethylene_crk` | ok | G5-05, 09, 10, 12, 17, 20, 21 | Calor de R-101 coherente con ΔH_f. Underwood: ya conocido (D3.1) |
| `salt_crystal` | ok | G5-07, 11, 15, 25 | Balance de sal, solubilidad declarada, calor del evaporador (sensible + latente) |
| `cyclone` | ok | G5-01 | Masa y reparto de sílice al 90 % |
| `centrifuge` | ok | Ninguno nuevo. Humedad y rótulo de la torta: ya conocidos (D4.1 y D4.2) | Masa, recuperación del 92 %, potencia de P-101 |
| `cooling` | ok | G5-14 | Calor sensible de 2 025 kW y potencia de P-101 |

El patrón que más se repite es que el solver declara `ok` con el balance de energía cerrado, aunque la
entalpía de una corriente sea la de una fase que no existe (G5-02, 03, 08 y 10): el error queda repartido
entre los `duty` y no se nota en el veredicto.

## Hallazgos confirmados

### Gravedad alta

#### G5-01 · `cyclone` · CY-101, S-cleangas y S-dust

- **Actual:** el gas entra al ciclón a 71,1 °C y sale a 25,0 °C con `duty` = 0. Desaparecen 73,3 kW, casi
  todo el trabajo de CP-101. Además S-fluegas está declarada a 180 °C, pero sin bloquear, y se resuelve a 25 °C.
- **Esperado:** en un ciclón adiabático las salidas conservan la entalpía de la entrada (primera ley: ΔH = 0),
  es decir, salen a 71,1 °C.
- **Nota:** el solver lo avisa como `[W-ENERGY-BLOCK]`, pero el estado global sigue en `ok`.

```python
import examples_registry as er, flowsheet_solver as fsv, stream_enthalpy as se
fs = er.load_example("cyclone"); r = fsv.solve(fs)
S = {s.name: s for s in fs.streams.values()}
for s in S.values(): print(s.name, round(s.temperature, 2), "C")
h = se.stream_enthalpy_kW
print("dH CY-101 =", round(h(S["S-cleangas"]) + h(S["S-dust"]) - h(S["S-fg-c"]), 2), "kW;", r.overall_status)
```

#### G5-02 · `ldpe` · R-101 y V-101 (corrientes S-mix y S-polymer-letdown)

- **Actual:** R-101 pide +32,6 kW de calor, que se cobran como vapor HP, y V-101 cede −59,0 kW. La
  polimerización del etileno aparece como un reactor que hay que calentar.
- **Esperado:** signo negativo. Con el etileno tratado como gas, el mismo motor da −19,7 kW en R-101 y −6,8 kW
  en V-101. La polimerización libera unos 94 kJ/mol [F1], casi el valor que ya usa R027 (−93).
- **Causa:** S-mix se declara `two_phase` con fracción de vapor 0, así que el etileno (Tc = 9,9 °C) recibe el
  Cp de **líquido** extrapolado hasta 250 °C: 2 794 kJ/kg. El gas del propio motor da 441 kJ/kg, y CoolProp a
  2 000 bar, 412 kJ/kg (extrapolado en temperatura; sirve solo como orden de magnitud).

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

#### G5-03 · `urea` · R-101 y E-R101 (corriente S-rxn)

- **Actual:** R-101 pide +55,0 kW, cobrados como vapor LP, y E-R101 retira −45,8 kW. Entre 185 y 100 °C la
  corriente cede 630 kJ/kg, un Cp medio de 7,4 kJ/(kg·K), por encima del agua líquida.
- **Esperado:** el CO₂ entre 25 y 185 °C a 150 bar gana 347 kJ/kg (CoolProp), no los 3 208 que usa el modelo
  al extrapolar el Cp de líquido por encima de Tc (31 °C). Solo ese término agrega unos 47 kW al `duty` de
  R-101. Al NH₃ le pasa lo contrario: el modelo da 743 kJ/kg y CoolProp 1 245. Con las dos correcciones R-101
  queda cerca de +14 kW, y al sumar G5-19, cerca de +4 kW: casi autotérmico. Es una estimación con especies
  puras. En la práctica, cuando el carbamato y la urea se forman en el mismo recipiente, suele sobrar calor y
  hay que retirarlo [F2].
- **Además:** el vapor LP del repo (5 barg) condensa a 159 °C y no puede calentar un reactor a 185 °C. El
  servicio se elige con la temperatura media entre entrada y salida (105 °C).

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

#### G5-04 · `sulfuric` · R-101, corriente S-conv

- **Actual:** conversión de SO₂ de 94,4 % a 500 °C y 1,2 bar, en un solo paso.
- **Esperado:** no más de 89,4 % con esa alimentación: es el equilibrio, calculado con ΔH_f, S° y Cp de gas de
  `chemicals`/`thermo`. La K que ya trae R006 da 89,5 %. El cociente de reacción de la salida, 27 300 bar⁻¹, es
  ocho veces Kp (3 420 bar⁻¹).
- **Causa:** el modo `stoich` impone la conversión sin compararla con el equilibrio. El gas de entrada lleva
  O₂/SO₂ = 0,497 mol/mol, menos del 0,5 estequiométrico, y 29,7 % molar de SO₂.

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

#### G5-05 · `ethylene_crk` · E-101

- **Actual:** E-101 calienta etano de 67,9 a 400 °C y se le cobra vapor HP de 40 barg.
- **Esperado:** ese vapor condensa a 251,8 °C, así que no puede pasar de ahí. Hace falta la zona de convección
  del horno, intercambio con S-cracked o `fuel_gas`.
- **Causa:** `autoselect_heat_source` mira la temperatura media (234 °C), no la de salida.

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx
from CoolProp.CoolProp import PropsSI as P
fs = er.load_example("ethylene_crk"); fsv.solve(fs)
print([(s.name, round(s.temperature, 1)) for s in fs.streams.values() if s.name in ("S-etano-k", "S-precal")])
print([u for u in fx.compute_utilities_from_duties(fs)[1] if u[0] == "E-101"])
print("Tsat 41,013 bar:", round(P("T","P",41.013e5,"Q",0,"Water") - 273.15, 1), "C")
```

#### G5-06 · `chloralkali_hcl` · S-NaOH-32

- **Actual:** 400 USD/t aplicados a los 2 146 t/año de **solución** al 31,9 %: 858 511 USD/año, equivalentes a
  1 254 USD/t de NaOH seca.
- **Esperado:** el precio de mercado de la soda se cotiza por tonelada **seca**; Platts normaliza las ofertas
  líquidas a esa base [F3]. A 400 USD/t seca son 273 778 USD/año. El valor de 400 es coherente con el mercado
  seco (415 USD/t seca FOB USG, febrero de 2026 [F4]). `soap` compra NaOH al 50 % a 200 USD/t de solución, es
  decir 400 USD/t seca: los dos ejemplos se contradicen.
- **Efecto:** los ingresos bajan de 1,138 a 0,554 M USD/año y el NPV, de −11,9 a −15,5 M USD.

```python
import json, simulate_engine as sim
d = json.load(open("data/examples/chloralkali_hcl.json", encoding="utf-8"))
r = sim.simulate(d, run_economics=True)
s = [s for s in r["streams"] if s["name"] == "S-NaOH-32"][0]; w = s["composition"]["sodium_hydroxide"]
print("USD/ano:", round(400*s["mass_flow"]), " base seca:", round(400*w*s["mass_flow"]), " USD/t seca implicito:", round(400/w))
print(r["economics"]["opex_usd_yr"]["revenue"], r["economics"]["NPV_usd"])
for x in d["streams"].values():
    if x["name"] == "S-NaOH-32": x["price_usd_per_tm"] = 400*w
e = sim.simulate(d, run_economics=True)["economics"]; print(e["opex_usd_yr"]["revenue"], e["NPV_usd"])
```

#### G5-07 · `salt_crystal` · TK-101, P-101 y EV-101

- **Actual:** los tres cuestan 0 USD. El ISBL es de 238 523 USD y solo cuenta el cristalizador. La bomba paga
  **vapor LP** en vez de electricidad.
- **Esperado:** con los nombres del catálogo, ISBL de 1 036 891 USD y electricidad para P-101. Es el cálculo
  del propio motor, con los tamaños que él asigna.
- **Causa:** el JSON escribe `Pump - centrifugal`, con guion, y el catálogo usa raya: `Pump — centrifugal`. La
  clave no se encuentra. El solver declara `ok`.

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx, capex
for corregir in (False, True):
    fs = er.load_example("salt_crystal")
    if corregir:
        for b in fs.blocks.values(): b.eq_type = b.eq_type.replace(" - ", " \u2014 ")
    r = fsv.solve(fs); c = capex.compute_fci(fs)
    print(corregir, r.overall_status, round(c["sum_cbm"]), [z["name"] for z in c.get("zero_cost_blocks", [])],
          [u[:2] for u in fx.compute_utilities_from_duties(fs)[1]])
```

#### G5-08 · `acetic` · S-2

- **Actual:** líquido a 180 °C y 35 bar con 49,8 % molar de CO. E-101 pide 12,2 kW.
- **Esperado:** no hay líquido: un flash Peng-Robinson da vapor al 100 %. El `duty` de E-101 no incluye, por
  tanto, la vaporización del metanol. S-3, también declarada líquida, da 3,8 % de vapor.
- **Nota:** la auditoría del solver solo dice «verificación de fase no confiable» (fuera del rango de Antoine).
  El PR #197 no trata este ejemplo.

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

#### G5-09 · `ethylene_crk` · T-101, condensador

- **Actual:** T-101 paga vapor LP por 3,64 kW de rehervidor. Los 14,1 kW que retira el condensador, con el
  destilado a −42,7 °C, no aparecen en ningún servicio.
- **Esperado:** refrigeración a menos de −43 °C. Con el servicio `refrigeration` del repo son unas 2 200 t/año,
  unos 17 800 USD/año antes del factor de integración térmica. Como referencia, el etileno puro satura a unos
  −37 °C a la presión de una columna C2 de patente [F5].
- **Alcance:** la regla es general: `compute_utilities_from_duties` solo mira `duty`, que en una columna es el
  rehervidor. En `acetic`, T-101 tampoco paga sus 10,3 kW de condensador. El reflujo, y con él la carga,
  cambiará cuando se corrija D3.1.

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx, equipment_ports as ep
for k in ("ethylene_crk", "acetic"):
    fs = er.load_example(k); fsv.solve(fs)
    b = [b for b in fs.blocks.values() if b.name == "T-101"][0]
    print(k, "Q_reb", round(b._Q_reb_kW, 2), "Q_cond", round(b._Q_cond_kW, 2), [u for u in fx.compute_utilities_from_duties(fs)[1] if u[0] == "T-101"])
    if k == "ethylene_crk":
        c = ep.utility_consumption("refrigeration", b._Q_cond_kW)
        print([(s.name, round(s.temperature, 1)) for s in fs.streams.values() if s.src == b.id], round(c), "t/ano", round(c*8), "USD/ano")
```

### Gravedad media

#### G5-10 · `sulfuric` S-cool-hot y `ethylene_crk` S-quench-hot

- **Actual:** las dos corrientes, a 200 °C, tienen la fase vacía y el modelo las trata como líquido. El calor
  se reparte mal entre la caldera y el enfriador: E-101/E-101T = −15,0/−10,3 kW y E-102/E-102T = −62,7/−21,8 kW.
- **Esperado:** son gases, como las corrientes anterior y posterior: −18,3/−7,0 kW y −71,9/−12,5 kW. El vapor
  exportado sube de 201 a 245 t/año y de 839 a 963 t/año. El total de cada tren no cambia.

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

#### G5-11 · `urea`, `ldpe` y `salt_crystal` · enfriadores con agua por debajo de su suministro

- **Actual:** E-CO2-1 a E-CO2-4 (`urea`) y E-COMP-1 y E-COMP-2 (`ldpe`) enfrían a 25 °C, y R-101
  (`salt_crystal`) a 21,85 °C, todos con `cooling_water`.
- **Esperado:** salida por encima de 30 °C, la temperatura de suministro que declara el propio repo
  (`equipment_ports.UTILITIES`), o agua helada. Hay cruce de temperaturas y el solver no lo avisa.

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx, equipment_ports as ep
print("suministro", ep.UTILITIES["cooling_water"]["T_range"][0], "C")
for k in ("urea", "ldpe", "salt_crystal"):
    fs = er.load_example(k); r = fsv.solve(fs); B = {b.name: b for b in fs.blocks.values()}
    for u in fx.compute_utilities_from_duties(fs)[1]:
        t = min(s.temperature for s in fs.streams.values() if s.src == B[u[0]].id)
        if u[1] == "cooling_water" and t < 30: print(k, u[0], "sale a", t, "C", r.hx_warnings)
```

#### G5-12 · `urea` y `ethylene_crk` · energía cobrada dos veces

- **Actual:** `urea` paga 480 000 kWh/año de «Energía eléctrica (compresores)» en `opex_extras` y otros
  186 445 kWh que el motor calcula para las mismas máquinas. `ethylene_crk` paga 240 t/año de «Gas natural
  (horno F-101)» y además el `fuel_gas` de F-101 y R-101.
- **Esperado:** un solo cobro. El calculado basta: los cuatro compresores y la bomba suman 18,1 kW. Las 240 t/año
  equivalen a 381 kW de combustible (LHV de 50 MJ/kg), contra 128 kW útiles de F-101 y R-101. Sobran 38 400 y
  43 200 USD/año, el 57 % y el 81 % de los servicios de cada ejemplo.
- **Ya conocido en parte:** el PR #194 evita la misma duplicidad en `rankine` e `industrial`, no en estos.

```python
import json, simulate_engine as sim
for k, clave in (("urea", "compresores"), ("ethylene_crk", "Gas natural")):
    d = json.load(open(f"data/examples/{k}.json", encoding="utf-8"))
    x = [e for e in d["opex_extras"] if clave in e["name"]][0]
    r = sim.simulate(d, run_economics=True)
    print(k, x["name"], x["flowrate"]*x["price_usd_per_unit"], "USD/ano; CUT", round(r["economics"]["opex_usd_yr"]["cut"]))
    print([(u["name"], round(u["flowrate"])) for u in r["costing"]["utilities"] if "Elec" in u["name"] or "Fuel" in u["name"]])
```

#### G5-13 · `acetic` · E-103

- **Actual:** E-103 es un `Heat exch. — kettle reboiler`, pero enfría el producto de 118 a 60 °C (−7,6 kW) con
  agua. Cuesta 551 354 USD.
- **Esperado:** un enfriador. Con la misma área de 80 m², un cabezal flotante cuesta 163 758 USD con la
  correlación del repo: 387 597 USD menos, el 13 % del ISBL.

```python
import examples_registry as er, flowsheet_solver as fsv, capex
for t in (None, "Heat exch. \u2014 floating head"):
    fs = er.load_example("acetic"); b = [b for b in fs.blocks.values() if b.name == "E-103"][0]
    if t: b.eq_type = t
    fsv.solve(fs); print(b.eq_type, round(b.duty, 1), "kW; ISBL", round(capex.compute_fci(fs)["sum_cbm"]))
```

#### G5-14 · `cooling` · CT-101

- **Actual:** entran y salen 900 000 t/año de agua: no hay evaporación, aire, purga ni reposición. S-cold sale
  de una torre abierta a 3,513 bar.
- **Esperado:** evaporación de unas 26 500 t/año (2,9 %), si los 2 025 kW salen como calor latente a 40 °C
  (CoolProp). La regla de la BEE da 23 400 t/año [F6]. La descarga debería estar a presión atmosférica.
  `cw_loop` y `cw_natural` ya usan un modelo con aire húmedo, que este ejemplo no aprovecha.
- **Ya conocido (PR #194, sin tocar):** la torre paga su propia agua de enfriamiento, 304 166 USD/año antes del
  factor de integración.

```python
import examples_registry as er, flowsheet_solver as fsv
from CoolProp.CoolProp import PropsSI as P
fs = er.load_example("cooling"); fsv.solve(fs); S = {s.name: s for s in fs.streams.values()}
b = [b for b in fs.blocks.values() if b.name == "CT-101"][0]
L = (P("H","T",313.15,"Q",1,"Water") - P("H","T",313.15,"Q",0,"Water"))/1e3
print(S["S-warm"].mass_flow, S["S-cold"].mass_flow, "P fria", S["S-cold"].pressure_bar)
print("evaporacion", round(-b.duty/L*31536), "t/ano; BEE", round(0.00085*1.8*900000*17), "t/ano")
```

#### G5-15 · `salt_crystal` · S-salt

- **Actual:** la sal, único producto, no tiene precio: los ingresos son 0. La salmuera de entrada tampoco.
- **Esperado:** un precio distinto de cero, o declarar en `_model_notes` que el ejemplo no tiene economía. Como
  orden de magnitud, `chloralkali_hcl` compra NaCl a 80 USD/t: 200 t/año serían 16 000 USD/año.

```python
import json, simulate_engine as sim
d = json.load(open("data/examples/salt_crystal.json", encoding="utf-8"))
print([(s["name"], s["role"], s.get("price_usd_per_tm")) for s in d["streams"].values() if s["role"] in ("feed", "product")])
print(sim.simulate(d, run_economics=True)["economics"]["opex_usd_yr"])
```

#### G5-16 · `sulfuric` · S-vent

- **Actual:** el venteo lleva 56,2 t/año de SO₂: 38,9 kg por tonelada de ácido al 100 %.
- **Esperado:** el límite federal de EE. UU. para plantas nuevas es de 2 kg/t (40 CFR 60.82 [F7]). La cifra es la
  propia de una conversión de 94,4 % sin segunda absorción: la fórmula de AP-42, 682 − 6,82·X, da 38,3 kg/t
  [F8]. El ejemplo no declara que falten la doble absorción ni el lavado del gas.

```python
import examples_registry as er, flowsheet_solver as fsv
fs = er.load_example("sulfuric"); fsv.solve(fs); S = {s.name: s for s in fs.streams.values()}
so2 = S["S-vent"].composition["so2"]*S["S-vent"].mass_flow
ac = S["S-H2SO4"].composition["sulfuric_acid"]*S["S-H2SO4"].mass_flow
print(round(so2, 1), "t/ano SO2;", round(so2*1000/ac, 1), "kg/t; AP-42:", round(682 - 6.82*94.38, 1))
```

#### G5-17 · `ethylene_crk` · R-101 (R011)

- **Actual:** conversión de equilibrio de 50,8 % a 1 100 K y 2 bar, con Kp = 0,697 bar.
- **Esperado:** Kp = 1,94 bar y 70 % de conversión, con ΔH_f, S° y Cp(T) de `chemicals`/`thermo`. La K del repo
  viene de una extrapolación van 't Hoff desde 298 K, sin corrección por Cp: queda casi tres veces por debajo.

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

#### G5-18 · `ldpe` · R-101

- **Actual:** 30 % de conversión por paso en un autoclave, con la alimentación a 150 °C y la salida a 250 °C.
- **Esperado:** alrededor de 15 % o menos en autoclave, porque casi no se puede retirar calor por las paredes y
  la mezcla sube entre 12 y 13 °C por cada 1 % convertido [F1]. Con 100 °C de margen caben unos 8 puntos; un
  30 % subiría 375 °C.
- **Nota:** el 30 % es un supuesto declarado en `_model_notes`. Lo que no se declara es que está fuera del rango.

```python
import json
d = json.load(open("data/examples/ldpe.json", encoding="utf-8"))
r = [b for b in d["blocks"].values() if b["name"] == "R-101"][0]
print(r["eq_type"], r["reactor_conversion"], "subida adiabatica", 12.5*100*r["reactor_conversion"], "C; margen", 250 - 150, "C")
```

#### G5-19 · `urea` · calor de R031

- **Actual:** ΔH = −101 kJ/mol para 2 NH₃(g) + CO₂(g) → urea(l) + H₂O(l).
- **Esperado:** −120,4 kJ/mol, con las entalpías de formación y de fusión de `chemicals`. La diferencia equivale
  a 10,9 kW menos en R-101.

```python
import reactions_db as rdb
from chemicals import Hfs, Hfg, Hfl, Hfus, CAS_from_any as c
r = rdb.get("R031"); print(r.dh_rxn_298_kJ_mol, [(s.formula, s.nu, s.phase) for s in r.stoich])
h = (Hfs(c("urea")) + Hfus(c("urea")) + Hfl(c("water")) - 2*Hfg(c("ammonia")) - Hfg(c("carbon dioxide")))/1e3
print(round(h, 1), "kJ/mol;", round((r.dh_rxn_298_kJ_mol - h)*1057.8669e6/60.056/31536e3, 1), "kW")
```

#### G5-20 · `docs/ANALISIS_GRUPO5_QUIMICA.md` · resultados que ya no se reproducen

El documento es del 18 de julio de 2026, y los modelos se rehicieron en noviembre.

| Ejemplo | ISBL doc → hoy (M USD) | NPV doc → hoy (M USD) |
|---|---|---|
| `soap` | 1,39 → 2,13 | **+0,05 → −0,74 (ya no es viable)** |
| `sulfuric` | 1,18 → 0,98 | −8,05 → −8,02 |
| `ldpe` | 2,45 → 4,36 | −9,99 → −14,07 |
| `acetic` | 3,52 → 2,93 | −10,77 → −9,55 |
| `urea` | 5,13 → 6,31 | −12,22 → −16,64 |
| `chloralkali_hcl` | 7,07 → 6,69 | −16,34 → −11,93 |
| `ethylene_crk` | 6,76 → 6,48 | −18,12 → −17,36 |

Tampoco se sostienen dos afirmaciones. En `sulfuric` los ingresos **sí** crecen con la alimentación: de 0,206 a
2,065 M USD/año al multiplicarla por 10. `urea` a ×100 da +2,0 M USD, no +13,8. El único ejemplo «viable» del
grupo pasa a inviable, así que la tabla acumulada del documento también cambia.

```python
import json, simulate_engine as sim
def corre(k, f=1):
    d = json.load(open(f"data/examples/{k}.json", encoding="utf-8"))
    for s in d["streams"].values():
        if s["role"] == "feed": s["mass_flow"] *= f
    r = sim.simulate(d, run_economics=True); e = r["economics"]
    print(k, f, r["summary"]["overall_status"], round(r["costing"]["isbl_usd"]), round(e["NPV_usd"]), e["veredicto"], round(e["opex_usd_yr"]["revenue"]))
for k in ("soap", "sulfuric", "ldpe", "acetic", "urea", "chloralkali_hcl", "ethylene_crk"): corre(k)
corre("sulfuric", 10); corre("urea", 100)
```

#### G5-21 · los siete del grupo 5 · tamaños fijados sin relación con la carga

- **Actual y esperado:** si se deja que el motor dimensione (`S_locked = False`), el ISBL cambia así:

| Ejemplo | ISBL fijado → dimensionado (M USD) | Caso más claro |
|---|---|---|
| `soap` | 2,13 → 0,18 | R-101 de 30 m³ en níquel; a ~1 t/m³ son unas 200 h de residencia |
| `chloralkali_hcl` | 6,69 → 1,65 | TK-104 de 200 m³ en titanio: 4,23 M USD |
| `acetic` | 2,93 → 1,33 | R-101 de 35 m³ |
| `ethylene_crk` | 6,48 → 5,17 | F-101 de 4 000 kW para 34,7 kW |
| `urea` | 6,31 → 5,53 | K-101 de 600 kW para 4,6 kW |
| `ldpe` | 4,36 → 3,50 | TK-103 de 150 m³ a 200 bar |
| `sulfuric` | 0,98 → **2,39 (sube)** | Varios S fijados fuera del rango: K-101 y K-102 a 5 kW, WHB E-101 a 80 kg/h |

- **Ya conocido en parte (PR #192):** ese PR trata los S fuera del rango de la correlación. Aquí la mayoría está
  **dentro** del rango, pero sin relación con el proceso, y nada lo avisa. El tamaño del motor es otra
  heurística: sirve para comparar, no como valor de diseño.

```python
import json, simulate_engine as sim
for k in ("soap", "chloralkali_hcl", "acetic", "ethylene_crk", "urea", "ldpe", "sulfuric"):
    d = json.load(open(f"data/examples/{k}.json", encoding="utf-8")); a = sim.simulate(d)
    for b in d["blocks"].values(): b["S_locked"] = False
    u = sim.simulate(d); S = {b["name"]: b["S"] for b in u["blocks"]}
    print(k, round(a["costing"]["isbl_usd"]/1e6, 2), "->", round(u["costing"]["isbl_usd"]/1e6, 2),
          [(b["name"], b["S"], round(S[b["name"]], 1)) for b in a["blocks"] if b["S"] > 3*S[b["name"]]])
```

#### G5-22 · `acetic` · S-4 y S-purga

- **Actual:** los dos caudales están fijados (1 822,7 y 43,3 t/año). Al subir la alimentación un 10 %, el solver
  da `error` en V-101.
- **Esperado:** que las salidas sigan a la alimentación, como ya hacen `sulfuric`, `urea`, `ldpe` y
  `chloralkali_hcl`. El documento del grupo ya decía que la producción está fijada; el error de balance no
  estaba descrito.

```python
import json, simulate_engine as sim
d = json.load(open("data/examples/acetic.json", encoding="utf-8"))
for s in d["streams"].values():
    if s["role"] == "feed": s["mass_flow"] *= 1.1
r = sim.simulate(d); print(r["summary"]["overall_status"], r["solver"]["mass_balance_errors"])
```

### Gravedad baja

#### G5-23 · `soap` · S-soap

- **Actual:** oleato de sodio puro, declarado líquido a 80 °C.
- **Esperado:** sólido: funde a 232–235 °C [F9]. El propio R-101 lo declara sólido en su reacción (`phase: s`).
  Un jabón fluido a 80 °C tendría que llevar agua, y aquí toda el agua sale con la glicerina.

```python
import examples_registry as er, flowsheet_solver as fsv
fs = er.load_example("soap"); fsv.solve(fs)
s = [s for s in fs.streams.values() if s.name == "S-soap"][0]; print(s.phase, s.temperature, s.composition)
print([(q["formula"], q["phase"]) for b in fs.blocks.values() for x in (b.custom_reactions or []) for q in x["stoich"]])
```

#### G5-24 · `acetic` · M-101

- **Actual:** la salida está fijada a 111,3 °C, y el mezclador estático consume 8,9 kW de vapor LP.
- **Esperado:** 53,8 °C sin calor externo; el calentamiento pasa entero a E-101 (21,1 kW). El solver ya lo avisa
  como `[W-MIXER-DUTY]`. La temperatura depende también de la fase (G5-08).

```python
import examples_registry as er, flowsheet_solver as fsv
for libre in (False, True):
    fs = er.load_example("acetic"); s = [s for s in fs.streams.values() if s.name == "S-1"][0]
    if libre: s.temperature_locked = False
    fsv.solve(fs); print(libre, round(s.temperature, 1), [(b.name, round(b.duty, 1)) for b in fs.blocks.values() if b.name in ("M-101", "E-101")])
```

#### G5-25 · `salt_crystal` · EV-101

- **Actual:** S-concentrate, con 28 % de NaCl, hierve a 111,85 °C y 1,013 bar.
- **Esperado:** no más de 108,7 °C, el máximo de una salmuera en equilibrio a 1 atm, con 28,4 % de sal [F10]. La
  nota del ejemplo declara la temperatura como aproximación: son 3 °C de más.

```python
import examples_registry as er, flowsheet_solver as fsv
fs = er.load_example("salt_crystal"); fsv.solve(fs)
print([(s.name, round(s.temperature, 2), s.pressure_bar, s.composition) for s in fs.streams.values() if s.name == "S-concentrate"])
```

#### G5-26 · `chloralkali_hcl` · V-101-MEM

- **Actual:** el separador necesita +7,7 kW, por el agua que pasa a vapor con el Cl₂ y el H₂, y ningún servicio
  los aporta. La celda R-101, aguas arriba, tira 44,0 kW a agua de enfriamiento.
- **Esperado:** `duty` = 0 en V-101-MEM. Si el agua se vaporiza dentro de la celda, la refrigeración de R-101
  baja a 36,3 kW (−44,0 + 7,7). El motor omite por regla el `duty` de los recipientes, y por eso no se ve.

```python
import examples_registry as er, flowsheet_solver as fsv, flowsheet_export as fx
fs = er.load_example("chloralkali_hcl"); fsv.solve(fs)
print([(b.name, round(b.duty, 1)) for b in fs.blocks.values() if b.name in ("R-101", "V-101-MEM")])
print([u[0] for u in fx.compute_utilities_from_duties(fs)[1]])
```

## No confirmados

Los valores actuales salen de la corrida; al valor esperado le falta una fuente verificada.

| ID | Ejemplo y equipo | Actual | Esperado (sin verificar) | Qué falta |
|---|---|---|---|---|
| G5-N1 | `acetic` R-101 | Acero al carbono, con ácido acético y yoduro de metilo a 185 °C | Circonio o aleación de níquel (Hastelloy B). Varias patentes los nombran, pero ninguna leída excluye en forma expresa el acero al carbono | Tabla de corrosión a esa temperatura |
| G5-N2 | `ethylene_crk` R-101 y F-101 | Acero al carbono a 827 y 700 °C | Aleación austenítica (de memoria) | Límite de temperatura del acero al carbono, con página |
| G5-N3 | `acetic`, «Catalizador Rh» | 0,1 t/año a 40 000 USD/t | Si fuera rodio metálico, unos 146 M USD/t: 4 534,76 USD/oz en febrero de 2024 [F11] | Saber si la tonelada es metal o solución. El ejemplo no lo dice |
| G5-N4 | `soap` S-glycerin | 800 USD/t para una solución de 43 % de glicerina con agua y álcali | Bastante menos: glicerina cruda al 80 %, 281 USD/t de media en 2024 [F12] | Es una fuente secundaria. Falta una serie de precios primaria |
| G5-N5 | `cyclone` CP-101 | 0,5 bar para mover el gas; caída del ciclón, 0 | Del orden de 1 kPa: un ensayo citado por la EPA midió 896 Pa [F13] | Rango típico de la ficha EPA-452/F-03-005 |
| G5-N6 | `ethylene_crk` R-101 | Solo C₂H₄ + H₂, sin vapor de dilución | Selectividad cercana a 80 %, con metano (de memoria); vapor/hidrocarburo de 0,3–0,4 (así lo anota R011 en el repo) | Datos publicados de un horno de etano. El doc del grupo lo declara demo de cinética |

## Ya conocido (no se cuenta como hallazgo)

- `ethylene_crk` T-101: Underwood y fracciones másicas (D3.1).
- `centrifuge`: torta seca y rotulada como líquida (D4.1 y D4.2).
- `soap`: Cp estimado del oleato (D3.3) y su aviso (D3.5).
- Compresores dimensionados por el solver en el mínimo de la correlación: `urea` K-102 a K-104, `ldpe` K-102 y
  K-103 y `cyclone` CP-101 (PR #192).
- `acetic` T-101: fondo a 35 bar con cabeza a 1 bar, aceptado en `docs/AUDITORIA_SIZING_Y_PRESION.md`.
- Supuestos declarados: recuperaciones fijas y falta de reciclo en `urea` y `ldpe`; etapas de compresión
  agregadas en `ldpe`; reparto de agua en la celda de `chloralkali_hcl`.

## Fuentes

Consultadas el 2026-12-25 en el texto que devolvió el buscador. Ninguna se abrió completa, así que **falta
anotar la página** antes de citarlas en otro documento.

- [F1] [Capítulo sobre polimerización a alta presión](https://www.eng.uc.edu/~beaucag/Classes/PlasticsInACircularEconomy/Chapter2_PlasticsOverview/Polymerization%20at%20high%20perssure%203-s2.0-B9780080967011000835-main.pdf): 94 kJ/mol, 12–13 °C por punto y conversión de ~15 % o menos en autoclave.
- [F2] Patentes sobre síntesis de urea, entre ellas [US 6165315](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6165315) y [US 5763660](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/5763660). El buscador no dejó claro cuál contiene la frase.
- [F3] [Platts, unidad de los precios de soda cáustica, abril de 2020](https://www.spglobal.com/energy/en/pricing-benchmarks/our-methodology/subscriber-notes/041420-platts-clarifies-unit-of-measurement-for-global-caustic-soda-assessments).
- [F4] [Platts, 16 de febrero de 2026](https://www.spglobal.com/energy/en/news-research/latest-news/chemicals/021626-europe-turns-to-asia-for-caustic-soda-amid-challenging-us-arb): 415 USD por tonelada seca FOB USG.
- [F5] [US 9993798](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/9993798): columna C2, saturación a unos −37 °C.
- [F6] [BEE India, capítulo de torres de enfriamiento](https://www.beeindia.gov.in/sites/default/files/3Ch7.pdf): 0,00085 × 1,8 × caudal × rango.
- [F7] [40 CFR 60.82](https://www.law.cornell.edu/cfr/text/40/60.82).
- [F8] [EPA AP-42, sección 8.10](https://www.epa.gov/sites/production/files/2020-09/documents/8.10_sulfuric_acid.pdf), tabla 8.10-1.
- [F9] [Sigma-Aldrich, oleato de sodio](https://sigmaaldrich.com/EG/en/substance/sodiumoleate30444143191), que coincide con otros proveedores.
- [F10] [Smith College, sistema hielo-halita](https://www.science.smith.edu/~jbrady/petrology/igrocks-diagrams/binary/ice-halite-third.php): 108,7 °C y 28,40 %. El texto pone «KCl», probable errata.
- [F11] [USGS, febrero de 2024](https://d9-wret.s3.us-west-2.amazonaws.com/assets/palladium/production/s3fs-public/media/files/mis-202402-plati.pdf).
- [F12] Dato secundario de un resumen de mercado; el buscador no identificó con claridad la página de origen.
- [F13] Referencia de AP-42 recogida por el buscador; no se identificó con certeza cuál de los documentos la contiene.
- Cálculo: CoolProp, `thermo` y `chemicals`, con las versiones instaladas en el entorno.

## Lo que no se revisó

- Los documentos de las fuentes, página por página. `www.epa.gov` estaba bloqueado en la red de esta sesión.
- Los precios de mercado, salvo la soda cáustica. El doc del grupo los da por buenos sin citar fuente.
- Las correlaciones de costo de Turton y Sinnott, y sus factores de material.
- El factor de integración térmica de 0,40, que es una convención del repo.
- La hidráulica de tuberías y el aspecto de los ejemplos en la interfaz.

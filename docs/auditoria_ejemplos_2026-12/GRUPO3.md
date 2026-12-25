# Auditoría de ejemplos — Grupo 3 (plantas industriales) y tres ejemplos sin documento

**Base:** `main` en `eda2553`, 2026-12-25. **Ejemplos (10):** `hda_full`, `gas_sweet`, `sugar`,
`industrial`, `quimpac`, `hno3`, `talara`, `letdown`, `blower`, `gas_expander`.
Solo se auditó: no se cambió código ni ejemplos.

## 1. Método

- Se resolvió cada ejemplo con `simulate_engine.simulate(..., run_economics=True)`.
- Se rehicieron los balances desde las corrientes: masa global, componentes y masa por bloque, átomos con fórmulas y
  masas atómicas propias, y ΔH de cada bloque contra su duty. Las entalpías son las del repo
  (`stream_enthalpy`); solo el hallazgo G3-05 tiene además una comprobación con CoolProp.
- Se comparó la temperatura de salida con la del servicio que se cobra (Tsat con `iapws`), y el duty de cada
  bloque con lo que llega a la tabla de servicios.
- «Confirmado» significa que se corrió la reproducción y que el valor esperado sale de una fuente o de un cálculo
  incluido aquí. Las fuentes marcadas (B) se leyeron en el texto de un resultado de búsqueda; el documento
  original no se abrió.

Todos los fragmentos usan este preludio, que se ejecuta desde la raíz del repo:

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

## 2. Resumen por ejemplo

Hay 24 hallazgos confirmados (8 de gravedad alta, 13 media y 3 baja) y 4 no confirmados.

La masa global y la de cada bloque cierran en los 10. Los átomos cierran en todas las reacciones con especies
reales. En `talara` no se pueden comprobar en FCC y Flexicoking, porque usan pseudocomponentes (supuesto declarado).

| Ejemplo | Hallazgos | Lo que salió bien |
|---|---|---|
| `industrial` | G3-01, 04, 07, 08, 13, 14, 15, 17, 21 | masa, átomos, lazo de vapor y agua de enfriamiento; precio del metanol dentro de los publicados en 2026 |
| `talara` | G3-02, 03, 06, 07, 08, 12, 14, 16, 17 | masa, átomos en SMR, WGS y gasificador, tren de presiones |
| `gas_sweet` | G3-04, 06, 08, 10, 13, 15, 17, 22 | masa y componentes, cruce rica/pobre, 1,6 ppm molares de H₂S en el gas dulce |
| `hda_full` | G3-04, 05, 06, 07, 08, 16, 17, 22 | masa, átomos, bomba, intercambiador alimentación-efluente |
| `quimpac` | G3-08, 09, 11, 13, 15, 17, 23 | masa, átomos, Faraday (2,52 MWh/t Cl₂), presión de licuefacción |
| `hno3` | G3-07, 08, 12, 13, 15, 16, 17, 24 | masa, átomos (N, O, H), 10,8 % molar de NH₃, 900 °C en la malla |
| `sugar` | G3-08, 17, 18, 19 | masa por especie, presiones de saturación, vapor a 159 °C contra 110 °C del primer efecto |
| `gas_expander` | G3-07 | masa, trabajos y temperaturas (cálculo de dos etapas a mano) |
| `letdown` | sin hallazgo propio | masa, ΔP, potencia de bomba (4,55 kW / 0,75 = 6,06 kW). Que el trabajo de la bomba no suba la T es una simplificación ya descrita en el PR #197 |
| `blower` | G3-20 | masa, T de salida 42,1 °C, trabajo isentrópico (65,9 kW al gas) |

## 3. Hallazgos confirmados

### Gravedad alta

**G3-01 · `industrial` · E-103: un caudal de vapor se usa como área.**
- **Actual:** S = 31 583 m². El equipo cuesta 215,9 M USD de los 244,1 M USD de ISBL; NPV −285,0 M USD.
- **Esperado:** del orden de 125 m². Cálculo: 2 508 kW, LMTD 67,2 K (251,9→40 °C contra 30→35 °C) y U = 300 W/m²·K
  (U supuesta). Con el extremo frío de 10 K como única diferencia serían 836 m². El área actual implica
  U ≈ 1,2 W/m²·K.
- **Causa:** `docs/sinnott_whb_addition_2026-05.md` fijó 31 583 **kg/h** cuando E-103 era `WHB packaged`. El commit
  `0622bc8` cambió el tipo a `floating head`, cuyo S es área, y dejó el número.
- **Efecto:** con S = 125 m² el ISBL baja a 28,1 M USD y el NPV pasa a +110,2 M USD.
- **Nota:** el equipo ya aparece «fuera de rango», y el PR #192 no toca los S fijados.

```python
fs, s, b = L("industrial"); print(b["E-103"].eq_type, b["E-103"].S, U(fs).get("E-103"))
print("Q kW", se.stream_enthalpy_kW(s["S-5"]) - se.stream_enthalpy_kW(s["S-6"]))
print(ec.bare_module_cost("Heat exch. — floating head", 31583, 79, 2024)["CBM"])
print(ECO("industrial")); print(ECO("industrial", lambda d, B, S: B["E-103"].update(S=125.0)))
```

**G3-02 · `talara` · el producto principal se vende a 0 USD/t.**
- **Actual:** `C-gasolina-mezclada-sin-octano-certificado` son 134 342 t/año a 0 USD/t. Los ingresos (235,4 M USD)
  son menores que la materia prima (236,0 M USD). NPV −720,9 M USD.
- **Esperado:** un precio mayor que cero. Hasta `3b866b9` la gasolina valía 1 100 USD/t y el flexigas 80 USD/t; el commit
  `0622bc8` renombró las corrientes y perdió los precios. `C17-flexigas` (158 472 t/año, producto) también quedó en 0.
  Quitar la etiqueta de «97 octanos» está justificado en `TALARA_MODELO_Y_LIMITES.md`; el precio nulo no se menciona.
- **Efecto:** con los 1 100 USD/t anteriores, el NPV cambia a +118,7 M USD. No se propone ese valor: solo mide el
  tamaño del hueco.

```python
fs, s, b = L("talara")
for n in ("C-gasolina-mezclada-sin-octano-certificado", "C17-flexigas"): print(n, s[n].mass_flow, s[n].role, s[n].price_usd_per_tm)
print(ECO("talara"))
print(ECO("talara", lambda d, B, S: S["C-gasolina-mezclada-sin-octano-certificado"].update(price_usd_per_tm=1100.0)))
```

**G3-03 · `talara` · 4,4 Mt/año de vapor de otra escala.**
- **Actual:** `opex_extras` «Vapor proceso (cogen 606 t/h)»: 4 400 000 t/año × 15 USD/t = 66,0 M USD/año, el 98 %
  del costo de servicios (67,6 M USD).
- **Esperado:** compatible con 500 000 t/año de crudo. Son 8,8 t de vapor por tonelada de crudo. Solo su calor latente
  a 6 bar (291 MW) equivale al 44 % del poder calorífico del crudo (666 MW con 42 MJ/kg, valor supuesto) y es casi
  diez veces todo el calor que piden los equipos del modelo (30,1 MW), que además se cobra aparte. Tampoco
  cuadra con su etiqueta: 4,4 Mt/año son 502 t/h, no 606.
- **Efecto:** sin esa línea el NPV sube de −720,9 a −274,8 M USD.
- **Consecuencia:** `AUDITORIA_TALARA.md` §C.1 atribuye los 66 M USD a hornos y rehervidores («la refinería es
  energía»). Salen de esta línea fija.

```python
fs, s, b = L("talara"); print([(x["name"], x["flowrate"]*x["price_usd_per_unit"]) for x in fs.opex_extras if x["stream"]=="Utilities"])
print("t/h", 4.4e6/8760, "kW que piden los equipos", sum(x.duty for x in b.values() if x.duty > 0 and not ep.is_electrical_equipment(x.eq_type)))
from iapws import IAPWS97 as I
print("MW latentes", 4.4e9/8760/3600*(I(P=.6013, x=1).h - I(P=.6013, x=0).h)/1e3, "MW crudo", 5e8/8760/3600*42)
print(ECO("talara", lambda d, B, S: d.update(opex_extras=[x for x in d["opex_extras"] if "Vapor" not in x["name"]])))
```

**G3-04 · `gas_sweet` · la válvula VLV-102 consume 5,2 MW de vapor.**
- **Actual:** VLV-102 (5→2 bar) tiene duty +5 179 kW y se le cobran 82 395 t/año de vapor LP (1,65 M USD/año antes
  del factor 0,40 de integración; 0,66 M USD después).
- **Esperado:** 0 kW. Una válvula de control es isentálpica; al evaporarse parte de la amina, la corriente se enfría.
- **Causa:** `S-rich-hot-out` queda a 88 °C, igual que la entrada, con 4,2 % de vapor declarado. El solver cierra la
  diferencia como calor externo. `VLV-HDA` (`hda_full`, 56,5 kW a 45 °C) y `PCV-203` (`industrial`, 1,0 kW)
  tienen el mismo defecto en pequeño. `D1_ENTALPIA_RESIDUAL.md` lista estos duties, pero no los trata como error.

```python
for k, v in (("gas_sweet", "VLV-102"), ("hda_full", "VLV-HDA"), ("industrial", "PCV-203")):
    fs, s, b = L(k); print(k, v, b[v].duty, U(fs)[v], [(x.name, x.temperature, x.pressure_bar) for x in s.values() if b[v].id in (x.src, x.dst)])
```

**G3-05 · `hda_full` · E-102 recupera 72 kW donde hay 5,4 MW.**
- **Actual:** la caldera de recuperación E-102 enfría 5,71 kg/s de gas de 503,7 a 200 °C con −71,8 kW y genera
  961 t/año de vapor.
- **Esperado:** −5 449 kW con la entalpía del repo y la corriente en fase vapor; −5 404 kW sumando Cp de gas ideal de
  CoolProp. Con ese duty, el vapor sería unas 73 000 t/año (1,8 M USD/año).
- **Causa:** `S-5-hot` tiene `phase=""` y se trata como líquido. Es vapor: a 28,5 bar las presiones parciales del
  tolueno (1,2 bar) y del benceno (2,5 bar) están muy por debajo de sus Psat a 200 °C (7,5 y 14,4 bar). Aguas abajo,
  `S-5` declara 8,8 % de vapor y el flash V-101 separa 48,8 % en masa; por eso V-101 carga −5 242 kW que
  no se cobran (G3-06).
- **Nota:** el PR #194 menciona el síntoma de E-102 («duty +99,7 kW con el gas enfriándose»), no la causa ni la
  corrección. El PR #197 no lo toca.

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

**G3-06 · `gas_sweet`, `hda_full`, `talara` · megavatios que nadie paga.**
- **Actual:** `compute_utilities_from_duties` omite recipientes, torres y flashes aunque tengan duty. Quedan fuera:

| Ejemplo | Bloque | Duty (kW) | Lo que falta |
|---|---|---:|---|
| `gas_sweet` | T-102, regenerador | +12 293 | vapor del rehervidor: 195 563 t/año LP, 1,56 M USD/año ya con el factor 0,40 |
| `gas_sweet` | T-101 / V-102 | +3 584 / −1 625 | ver G3-10 / enfriamiento |
| `hda_full` | V-101 | −5 242 | enfriamiento (consecuencia de G3-05) |
| `talara` | T-101 / V-SYNGAS-AGUA / T-201 | −5 236 / −547 / −193 | condensadores. V-SYNGAS-AGUA lo resuelve el PR #197 |

- **Esperado:** el calor que cierra el balance se paga o el bloque tiene duty cero. El comentario del código supone que
  esos bloques son adiabáticos; aquí no lo son. En `gas_sweet` el rehervidor E-103 está dibujado y costeado, pero
  con duty 0, porque su entrada y su salida están ambas a 125 °C.
- **Efecto:** cobrar T-102 cambia el NPV de `gas_sweet` de −0,18 a −7,25 M USD.

```python
for k in ("gas_sweet", "hda_full", "talara"):
    fs, s, b = L(k); u = U(fs); print(k, [(x.name, round(x.duty)) for x in b.values() if abs(x.duty) > 100 and x.name not in u])
q = ep.utility_consumption("steam_LP", L("gas_sweet")[2]["T-102"].duty); print(q, q*20*.4)
print(ECO("gas_sweet"), ECO("gas_sweet", lambda d, B, S: d["opex_extras"].append(dict(name="T-102", flowrate=q*.4, units="tm", time_basis="year", price_usd_per_unit=20.0, stream="Utilities"))))
```

**G3-08 · siete ejemplos · los consumibles declarados no entran en el costo.**
- **Actual:** `categorize_opex` solo suma Raw Materials, Utilities, Waste / Byproduct y Key Products. Las filas
  «Consumables» de `opex_extras` se pierden en silencio, aunque la interfaz ofrece esa categoría
  (`flowsheet_qt.py`, línea 1120). USD/año perdidos: `hno3` 2 125 000, `talara` 1 320 000, `sugar` 336 000,
  `industrial` 134 000, `hda_full` 125 000, `quimpac` 79 000, `gas_sweet` 25 000.
- **Esperado:** que un costo declarado llegue al OPEX. Es un defecto general; se midió solo en este grupo.
- **Ojo:** antes de sumarlos hay que corregir `hno3`. Declara 25 t/año de malla Pt-Rh para 3 531 t/año de HNO₃ puro. Una
  patente da pérdidas medias de 0,15–0,20 g de metales de platino por tonelada de ácido [F1] (B), es decir, menos de
  1 kg/año. Además, 85 000 USD/t son 85 USD/kg, precio imposible para el platino (de memoria, sin verificar).

```python
for k in ("hno3", "talara", "sugar", "industrial", "hda_full", "quimpac", "gas_sweet"):
    c = lambda d, B, S: d.update(opex_extras=[x for x in d["opex_extras"] if x["stream"] != "Consumables"])
    print(k, sum(x["flowrate"]*x["price_usd_per_unit"] for x in er.load_example(k).opex_extras if x["stream"] == "Consumables"), "sin cambio al quitarlos:", ECO(k) == ECO(k, c))
```

**G3-09 · `quimpac` · la electrólisis no paga su electricidad.**
- **Actual:** la celda usa 174,5 kW (`E-DC-electrolisis`), pero `opex_extras` cobra «Energía eléctrica celda (kWh/t Cl2)»
  = 12 000 «tm» × 0,08 = 960 USD/año. La tabla de servicios cobra 1 342 USD/año de electricidad, sin la celda.
- **Esperado:** 174,5 kW × 8 760 h = 1,529 GWh/año, que a 0,08 USD/kWh son 122 295 USD/año. Es 127 veces más que lo
  cobrado y 8 veces todo el costo de servicios (14 490 USD). El dato de 174,5 kW es correcto:
  coincide con Faraday a 3,2 V y 96 % (2,52 MWh/t Cl₂).
- **Causa:** el campo mezcla un consumo específico (kWh/t) con un total anual.

```python
fs, s, b = L("quimpac"); e = s["E-DC-electrolisis"].energy_kW
print(e, e*8760*.08, [(x["name"], x["flowrate"], x["units"], x["flowrate"]*x["price_usd_per_unit"]) for x in fs.opex_extras])
print("Faraday kW", s["S-cl2-dry"].mass_flow*1e6/8760/3600/70.90*2*96485*3.2/.96/1000, ECO("quimpac")["cut"], {n: u for n, u in U(fs).items() if u[0] == "electricity"})
```

### Gravedad media

**G3-07 · compresores de varias etapas · el calor de interenfriado no se cobra.**
- **Actual:** `_q_intercool_kW` vale 1 907 kW en `industrial` K-101, 571 kW en `gas_expander` K-101, 355 kW en
  `hda_full` K-102, 96 y 79 kW en `talara` y 42 kW en `hno3` K-101. No aparece en agua de enfriamiento ni como área.
- **Esperado:** agua para retirar ese calor. En `industrial` serían unas 954 000 t/año, frente a las 2,57 Mt/año que ya
  se cobran. En `gas_expander` el compresor calcula dos etapas (171 °C). Sin interenfriar saldría a unos 378 °C con
  γ = 1,4, lo que cambia la lección del ejemplo; el nombre del bloque no avisa que hay interenfriador.
- El interenfriamiento implícito está declarado en `AUDITORIA_HARDCODEO_2026.md`; su falta de costo, no.

```python
for k in ("industrial", "gas_expander", "hda_full", "talara", "hno3"):
    fs, s, b = L(k); u = U(fs)
    for x in b.values():
        q = getattr(x, "_q_intercool_kW", 0) or 0
        if q > 20: print(k, x.name, round(q, 1), "etapas", x._n_stages, "cobrado:", u[x.name][0], "| agua t/a", round(ep.utility_consumption("cooling_water", q)))
print("una etapa, γ=1.4:", 298.15*(1+((10.013/1.013)**(0.4/1.4)-1)/.78)-273.15)
```

**G3-10 · `gas_sweet` · T-101: el absorbedor pide calor.**
- **Actual:** T-101 tiene duty +3 584 kW.
- **Esperado:** 0 kW, columna adiabática. La absorción libera calor, y eso es lo que calienta la amina de 42 a
  55 °C. El ejemplo suma 4 167 kW de desorción en T-102 (`heat_of_reaction` = 50 kJ/kg), pero no descuenta el calor
  equivalente en T-101. Si la desorción absorbe calor, la absorción lo libera (ley de Hess).
- `AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` dice que el calor de absorción/desorción queda fuera. No es exacto:
  está solo en la mitad del ciclo.

```python
fs, s, b = L("gas_sweet")
for n in ("T-101", "T-102"):
    dH = sum(se.stream_enthalpy_kW(x) for x in s.values() if x.src == b[n].id) - sum(se.stream_enthalpy_kW(x) for x in s.values() if x.dst == b[n].id)
    print(n, "duty", b[n].duty, "ΔH", dH, "término de reacción", b[n].duty - dH, b[n].heat_of_reaction)
```

**G3-11 · `quimpac` · titanio en cloro seco.**
- **Actual:** K-301 y E-302 son de titanio y manejan `S-cl2-dry` / `S-cl2-hp`, con 4,7 ppm de agua. K-301 cuesta 7,1 M USD.
- **Esperado:** otro material. El cloro seco ataca rápido al titanio y puede encenderlo; hace falta del orden de 1 % de
  agua para pasivarlo a temperatura ambiente [F2] (B), y un informe de OSTI pone el cloro seco entre los medios donde no
  debe usarse [F3] (B). El titanio sí corresponde a la parte húmeda (R-201, V-201, E-301).

```python
fs, s, b = L("quimpac"); m = {r["Tag"]: (r["Material"], round(r["CBM USD (2024)"])) for r in fx.collect_equipment_rows(fs)}
print(m["K-301"], m["E-302"], s["S-cl2-dry"].composition)
```

**G3-12 · `hno3` E-501 y `talara` R-HTF · servicio más frío que el proceso.**
- **Actual:** E-501 calienta gas de 35 a 350 °C con vapor MP (Tsat 188 °C). R-HTF, a 320 °C, recibe vapor HP (Tsat 252 °C).
- **Esperado:** un servicio por encima de la temperatura de salida, como `fuel_gas`. `autoselect_heat_source` mira la T
  media, no la salida. **Ya conocido (PR #194, «Para Karma»)** para los hornos F-HTN, F-HTF y F-101 de `talara`; estos
  dos no están en esa lista.

```python
for k, n in (("hno3", "E-501"), ("talara", "R-HTF")):
    fs, s, b = L(k); print(n, U(fs)[n], "T salida", [x.temperature for x in s.values() if x.src == b[n].id])
from iapws import IAPWS97 as I; print("Tsat MP y HP", I(P=1.2013, x=1).T-273.15, I(P=4.1013, x=1).T-273.15)
```

**G3-13 · S fijado sin relación con el duty.**

| Ejemplo · equipo | S fijado | Duty calculado | Costo afectado |
|---|---:|---:|---|
| `gas_sweet` P-101 | 40 kW | 467 kW | bomba 12 veces chica |
| `industrial` K-101 | 2 000 kW | 2 670 kW | subestimado |
| `industrial` K-202 | 800 kW | 2,9 kW | 3,2 M USD |
| `hno3` K-101 / TB-501 | 1 500 / 1 000 kW | 89 / 99 kW | 4,7 de 10,6 M USD de ISBL |
| `quimpac` K-301 | 500 kW | 1,6 kW | 7,1 M USD |
| `quimpac` E-501 | 400 m² | 66 kW | 30,9 de 48,3 M USD de ISBL |

- **Esperado:** S ≥ duty en máquinas y del mismo orden. En E-501, con vapor a 159 °C, licor a 143 °C y U = 1 kW/m²·K
  (supuesta), bastan unos 4 m².
- **Parcialmente conocido:** `ANALISIS_GRUPO3` ya dice que `quimpac` y `hno3` tienen equipo de tamaño real y caudal de
  laboratorio. No menciona los casos subdimensionados. El PR #192 trata el rango de la correlación, no esto.

```python
for k, ns in (("gas_sweet", ["P-101"]), ("industrial", ["K-101", "K-202"]), ("hno3", ["K-101", "TB-501"]), ("quimpac", ["K-301", "E-501"])):
    fs, s, b = L(k); c = {r["Tag"]: r["CBM USD (2024)"] for r in fx.collect_equipment_rows(fs)}
    for n in ns: print(k, n, b[n].S, round(b[n].duty, 1), round(c[n]), ECO(k)["ISBL"])
```

**G3-14 · `talara` e `industrial` · tanques atmosféricos con gas o presión.**
- **Actual:** son `Storage tank — cone roof`: `HEADER-VAPOR-SMR` (6 554 m³, 0,83 M USD; entrega vapor a 20 bar y
  300 °C), `TK-GAS-NATURAL` (22 430 m³ de metano a 1 atm, 2,2 M USD), `TK-100` (30 000 m³ de gas de síntesis CO/H₂,
  2,8 M USD) y `TK-303` (agua a 5 bar).
- **Esperado:** API 650 limita la presión interna a 17,2–18 kPa manométricos [F4] (B), así que no cubre 5 ni 20 bar. El
  vapor de red y el gas de tubería son límites de batería y no necesitan tanque. Además, de `HEADER-VAPOR-SMR`,
  costeado a 1,013 bar, sale vapor a 20 bar sin máquina que lo comprima.

```python
for k, ns in (("talara", ["HEADER-VAPOR-SMR", "TK-GAS-NATURAL"]), ("industrial", ["TK-100", "TK-303"])):
    fs, s, b = L(k); c = {r["Tag"]: r["CBM USD (2024)"] for r in fx.collect_equipment_rows(fs)}
    for n in ns: print(n, b[n].eq_type, round(b[n].S), "P bloque", b[n].P_op_bar, round(c[n]), [(x.name, x.phase, x.temperature, x.pressure_bar) for x in s.values() if x.src == b[n].id])
```

**G3-15 · aeroenfriadores que pagan agua de enfriamiento.**
- **Actual:** todo `Heat exch. — air cooler` con duty se cobra como `cooling_water`. En `gas_sweet`, E-102 y E-104 suman
  7,61 Mt/año (2,28 M USD/año antes del factor 0,40; 0,91 M después), casi la mitad del costo de servicios. También E-203
  de `hno3`, E-301 de `quimpac`, y E-101, E-201 y E-202 de `industrial`.
- **Esperado:** cero agua. Un aeroenfriador rechaza el calor al aire y consume electricidad de ventilador.

```python
for k in ("gas_sweet", "hno3", "quimpac", "industrial"):
    fs, s, b = L(k); print(k, {n: u for n, u in U(fs).items() if "air cooler" in b[n].eq_type and u[0] == "cooling_water"})
```

**G3-16 · acero al carbono a 540–900 °C.**
- **Actual:** se costean en CS: `hda_full` R-101 (640 °C, 30 bar, H₂), E-101 y F-101; `hno3` R-202 y E-201 (900 °C; R-201,
  a la misma T, sí es SS304); `talara` R-SMR y R-WGS (entrada a 850 °C), R-GAS-FCK y E-FLEXIGAS (900 °C), R-FCC, R-FCK y TK-209.
- **Esperado:** acero aleado o revestimiento refractario declarado. Por encima de 800 °F (427 °C) el acero al carbono puede
  grafitizarse con exposición prolongada [F5] (B). El ISBL de estos equipos queda subestimado.

```python
for k in ("hda_full", "hno3", "talara"):
    fs, s, b = L(k); m = {r["Tag"]: r["Material"] for r in fx.collect_equipment_rows(fs)}
    print(k, [(x.name, round(max(t))) for x in b.values() if (t := [y.temperature for y in s.values() if x.id in (y.src, y.dst)]) and max(t) >= 540 and m.get(x.name) == "CS"])
```

**G3-17 · `ANALISIS_GRUPO3_PLANTAS_INDUSTRIALES.md` ya no se reproduce.** Tres veredictos «VIABLE» hoy son «INVIABLE».
Las causas de las filas de `industrial` y `talara` están en G3-01, G3-02 y G3-03; las demás no se rastrearon.

| Ejemplo | ISBL doc → hoy (M USD) | NPV doc → hoy (M USD) | Veredicto doc → hoy |
|---|---|---|---|
| `industrial` | 27,7 → 244,1 | +7,78 → −284,97 | VIABLE → INVIABLE |
| `hda_full` | 31,2 → 28,8 | +7,67 → −0,53 | VIABLE → INVIABLE |
| `gas_sweet` | 12,8 → 13,5 | +1,50 → −0,18 | VIABLE → INVIABLE |
| `talara` | 42,4 → 50,9 | −14,84 → −720,89 | INVIABLE (ya no «marginal») |
| `sugar` | 56,9 → 53,8 | −17,62 → −11,84 | INVIABLE |
| `hno3` | 11,0 → 10,6 | −13,5 (nota) → −14,46 | INVIABLE |
| `quimpac` | 51,3 → 48,3 | −102,56 → −99,34 | INVIABLE |

`AUDITORIA_TALARA.md` también quedó atrás: cita 38 bloques, ingresos de 346,9 M USD y NPV de −12,6 M USD; hoy son 72 bloques,
235,4 y −720,9 M USD.

```python
for k in "industrial hda_full gas_sweet talara sugar hno3 quimpac".split(): print(k, ECO(k))
```

**G3-21 · `industrial` · T-201 no separa el agua.**
- **Actual:** el fondo recibe 2,9 t/año de una alimentación de 47 926 t/año. De las 546 t/año de agua que entran, 544 salen con el
  metanol. `S-MeOH` queda con 98,84 % de metanol y 1,14 % de agua, y el fondo con 13,4 % de metanol.
- **Esperado:** cumplir su propia especificación (`column_x_D_LK` = 0,99; `column_x_B_LK` = 0,005), aplicada como fracción molar:
  hoy da 0,980 y 0,080. Como referencia comercial, el metanol pide mínimo 99,85 % en base seca y máximo 0,1 % de agua [F6] (B).
  El solver no avisa.

```python
fs, s, b = L("industrial"); t = b["T-201"]; print(t.column_x_D_LK, t.column_x_B_LK, t.duty)
for n in ("S-degassed", "S-vap", "S-bot", "S-MeOH"):
    w = s[n].composition; me, wa = w["methanol"]/32.042, w["water"]/18.015; print(n, round(s[n].mass_flow, 1), "agua t/a", round(s[n].mass_flow*w["water"], 1), "masa MeOH", round(w["methanol"], 4), "molar", round(me/(me+wa), 4))
```

**G3-22 · `hda_full` y `gas_sweet` · rehervidores kettle fuera del rango de su correlación.**
- **Actual:** E-103 de `gas_sweet` (600 m²) cuesta 7,44 M USD, el 55 % del ISBL, y su duty es 0. En `hda_full`, E-105 y
  E-107 (300 y 400 m²) suman 6,43 M USD, el 22 %. Un cabezal flotante de 600 m² cuesta 0,56 M USD: 13 veces menos.
- **Esperado:** aviso de fuera de rango. El comentario de `equipment_costs.py` reconoce que el rango de Turton es 10–100 m² y que
  `S_max` se subió a 1 000 para evitar el aviso. A 100 m² la relación entre ambos tipos es de 3,9; al extrapolar se dispara
  por el término cuadrático (K3 = 0,3955).
- **Relacionado con el PR #192**, que no lo detecta porque usa ese mismo `S_max` = 1 000.

```python
for A in (100, 300, 400, 600):
    k, f = (ec.bare_module_cost(f"Heat exch. — {t}", A, 2.0, 2024) for t in ("kettle reboiler", "floating head")); print(A, round(k["CBM"]), round(f["CBM"]), round(k["CBM"]/f["CBM"], 1), "fuera de rango:", k["fuera_rango"])
print(L("gas_sweet")[2]["E-103"].duty, ECO("gas_sweet")["ISBL"], ECO("hda_full")["ISBL"])
```

**G3-23 · `quimpac` · E-301 y E-302 enfrían por debajo de su agua.**
- **Actual:** el Cl₂ baja a 15 °C (E-301) y a 20 °C (E-302, donde licua) con `cooling_water`, cuyo suministro en el repo es de 30 °C.
- **Esperado:** agua helada o refrigerante. A 30 °C el Cl₂ necesitaría 8,9 bar para condensar (CoolProp) y está a 7 bar.

```python
import CoolProp.CoolProp as CP
fs, s, b = L("quimpac"); print({n: U(fs)[n] for n in ("E-301", "E-302")}, s["S-cl2-cold"].temperature, s["S-cl2-liq"].temperature, ep.UTILITIES["cooling_water"]["T_range"])
print("Psat Cl2 a 20 y 30 °C, bar:", [CP.PropsSI("P", "T", t, "Q", 0, "Chlorine")/1e5 for t in (293.15, 303.15)])
```

**G3-24 · `hno3` · crédito de vapor contado dos veces.**
- **Actual:** `opex_extras` acredita 4 000 t/año de «Vapor AP recuperado (crédito WHB)» (−100 000 USD/año), y además E-201 y E-202
  generan el crédito automático (−130 338 y −37 209 USD/año). El costo de servicios queda en −47 877 USD/año.
- **Esperado:** un solo crédito. Sin la línea manual, los servicios cuestan +52 123 USD/año.

```python
fs, s, b = L("hno3"); print([x for x in fs.opex_extras if "Vapor" in x["name"]], U(fs)["E-201"], U(fs)["E-202"])
print(ECO("hno3")["cut"], ECO("hno3", lambda d, B, S: d.update(opex_extras=[x for x in d["opex_extras"] if "Vapor" not in x["name"]]))["cut"])
```

### Gravedad baja

**G3-18 · `sugar` · azúcar sólida declarada líquida.** `S-azucar` (98 % sacarosa, 0,5 % agua, 45 °C), `S-az-humedo` y `S-masa` tienen
`phase="liquid"`. El propio ejemplo llama «sacarosa cristalina» a lo que recupera FL-101, y 0,5 % de agua no puede disolver
98 % de sacarosa. Afecta la hidráulica y la entalpía de cristalización, que no se modela.

**G3-19 · `sugar` · productos que salen a 0,25 bar absolutos.** `S-azucar` y `S-melaza` cruzan el límite de planta en vacío, y FL-101 y
DR-101 declaran 1,0 bar con corrientes de 0,25 bar. Falta la bomba o pierna barométrica del tacho; `talara` sí modela las bombas de
su columna de vacío.

```python
fs, s, b = L("sugar"); print([(n, s[n].phase, s[n].temperature, s[n].pressure_bar, s[n].composition["water"]) for n in ("S-masa", "S-az-humedo", "S-azucar", "S-melaza")], b["FL-101"].P_op_bar, b["DR-101"].P_op_bar)
```

**G3-20 · `blower` y todos los compresores · la eficiencia del motor se aplica dos veces.** El duty ya incluye pérdidas mecánicas (0,95) y
`utility_consumption` vuelve a dividir entre 0,85, descrita como «motor + driver». FN-101: 65,9 kW al gas, 69,4 kW de duty y 81,7 kW
cobrados. Las bombas de proceso no llevan el 0,95, así que las dos familias usan criterios distintos. Diferencia: 5 %.

```python
fs, s, b = L("blower"); print(b["FN-101"].duty, b["FN-101"].duty*.95, U(fs)["FN-101"][1]/8760)
fs, s, b = L("letdown"); print(b["P-101"].duty, b["P-101"].S, U(fs)["P-101"][1]/8760)
```

## 4. No confirmados

| ID | Ejemplo · objeto | Actual | Lo que se esperaría | Qué falta |
|---|---|---|---|---|
| G3-25 | `industrial` · R-101 | convierte 79,8 % del CO por paso a 252 °C y 80 bar | cerca de 68 % en equilibrio de gas ideal con log₁₀K = 5139/T − 12,621 (Graaf, de memoria) | verificar la correlación y añadir fugacidades, que suben la conversión |
| G3-26 | `hda_full` · S-3 | H₂/tolueno = 3,8 molar a la entrada del reactor | alrededor de 5, de memoria (Douglas). Las patentes halladas dan rangos de 4–6 y de 1–10 (B) | abrir una fuente de diseño |
| G3-27 | `sugar` · FL-101 | 83 % de la sacarosa cristaliza en una sola etapa a 60 °C | menor si la miel no puede quedar tan agotada | solubilidad de sacarosa con glucosa. El 83 % está declarado como rendimiento |
| G3-28 | `quimpac` NaOH, `hno3` ácido | 450 USD/t de solución al 50 % y al 58 % | — | precios de mercado con fuente |

## 5. Supuestos declarados y temas ya conocidos

- **Declarados, no son error:** rendimientos de FCC y Flexicoking, reparto de la membrana, recuperaciones de aminas, evaporadores de
  `sugar` sin múltiple efecto acoplado, H₂S como trazador en `talara`, gas de cola de `hno3` sin tratamiento final.
- **PR #197:** fases de S-9 y S-10 (`hda_full`), A11 (`hno3`), S-cl2-cold (`quimpac`) y C-syngas-enfriado (`talara`). En `main` siguen mal.
  Deja como aviso las fases de `industrial` y A9b de `hno3`.
- **PR #194:** cobro de vapor de F-301 (`industrial`), hornos de `talara` con vapor, y factor 0,40 sobre el combustible de los hornos.
- **PR #192:** S fuera del rango de la correlación cuando lo calcula el solver.
- **PR #195:** masa molar y densidad de sólidos en `sugar`, `quimpac` y `talara`.
- **Auditorías previas de `hno3` y `quimpac`:** siguen vigentes sus cifras de producción (6 120 t/año al 57,7 %; 607 t/año de Cl₂; 1 370 t/año
  de solución de NaOH), los 2,52 MWh/t y la turbina de 99 kW a 123 °C.

## 6. Fuentes

Todas las (B) se leyeron en el texto de resultados de búsqueda del 2026-12-25; falta abrir el original y anotar página.

- [F1] (B) Pérdida media de platino de 0,15–0,20 g/t de ácido nítrico, según una patente de recuperación de platino. El buscador no asoció la frase a un
  documento concreto; la candidata es US 6 899 746: <https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6899746>.
- [F2] (B) AZoM, artículo 1225, corrosión del titanio: <https://www.azom.com/article.aspx?ArticleID=1225>.
- [F3] (B) OSTI: «media in which Ti should not be used include hydrofluoric acid, dry chlorine…»; candidato <https://www.osti.gov/servlets/purl/894773>.
- [F4] (B) API 650, 11.ª ed. (2007), alcance: 17,2 kPa: <https://law.resource.org/pub/us/cfr/ibr/002/api.650.2007.pdf>. El anexo F de la 12.ª ed. dice 18 kPa.
- [F5] (B) Hexagon PV Elite, *Material Database Notes*: <https://docs.hexagonppm.com/r/en-US/CodeCalc-Help/25/311618>.
- [F6] (B) Sipchem, especificación de metanol: <https://sipchem.is.sa/sites/default/files/2022-08/Methanol%20Product%20Specifications.pdf>.
- Precio del metanol (B): Methanex publicó entre 525 USD/t (China) y 1 480 USD/t (Norteamérica) para julio de 2026:
  <https://www.methanex.com/our-business/pricing>. Los 1 100 USD/t de `industrial` caen dentro.
- Cálculos propios: CoolProp, `iapws` y los fragmentos de este documento.
- Fuentes internas: `docs/sinnott_whb_addition_2026-05.md` §2 e historial de git (`3b866b9`, `0622bc8`).

## 7. Lo que no se revisó

- Hidráulica de tuberías, catálogo comercial, análisis por lotes e interfaz.
- Precios de productos y materias primas, salvo metanol; tampoco los 0,40 de integración térmica ni las tarifas de servicios.
- FCC y Flexicoking de `talara` se revisaron solo en masa, no en átomos.
- La entalpía de `stream_enthalpy` se comprobó por fuera solo en E-102 de `hda_full`.
- Dimensionamiento de los equipos que no están en G3-01, G3-13 ni G3-22.

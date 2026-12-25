# Auditoría de ejemplos — Grupo 1 (y 4 ejemplos sin documento de grupo)

Fecha: 2026-12-25. Base: `main` en `eda2553`. Perfil económico por defecto (`PE_2024`, 8 760 h/año).

## Alcance y método

Se auditaron 11 ejemplos: `hda`, `methanol`, `distillation`, `ammonia`, `ethanol`, `biodiesel` y `cdu` (grupo 1), más `parallel`, `pfr`, `nested_recycle` y `sidedraw`, que no tienen documento de grupo. No se modificó código ni ejemplos.

- Cada ejemplo se resolvió con `simulate_engine.simulate(..., run_economics=True)`.
- La masa total, la de cada componente y los átomos de los reactores se recalcularon por bloque a partir de las corrientes, sin usar el veredicto del solver.
- La energía se comprobó a mano con CoolProp donde el resultado parecía dudoso: E-102 y E-102T de `methanol`, E-102 de `ammonia`, E-102 de `hda` y el balance global de `distillation`. No se rehízo la entalpía de todos los bloques.
- El equilibrio se comprobó con CoolProp (saturación) y con `thermo` (Peng-Robinson y UNIFAC).
- Se contrastó `docs/ANALISIS_GRUPO1_INTRODUCTORIOS.md` con lo que sale hoy, y se miraron los PR #192, #194, #195 y #197 para marcar lo ya conocido.

El factor de integración térmica 0,40 está declarado en `econ_defaults.py` como supuesto general: no se cuenta como error. Las cifras de servicio «antes del factor» no lo incluyen.

## Resumen por ejemplo

La masa total cierra en los 11 ejemplos. Los átomos cierran a mejor que 0,01 % en los cinco reactores que tienen reacción (`hda`, `methanol`, `ammonia`, `ethanol` y `biodiesel`).

| Ejemplo | Estado | Masa y átomos | Lo que se revisó y salió bien | Hallazgos |
|---|---|---|---|---|
| `hda` | ok | Cierra, salvo benceno en P-101 | T y P de reacción en el rango de la HDA catalítica publicada (500–700 °C) [F10]; temperatura del servicio de T-101 | G1-07, 09 a 12, 15 a 17, 23, 26 |
| `methanol` | ok | Cierra | Proporción H₂:CO = 2:1; NPV reproducible | G1-04, 05, 07, 08, 11, 16, 19, 22, 28 |
| `distillation` | ok | Cierra | T de tope y fondo (81,0 y 109,5 °C) coherentes con benceno y tolueno a 1 atm; vapor LP suficiente | G1-10, 22, 27 |
| `ammonia` | ok | Cierra | H₂:N₂ = 2,97; interenfriado por etapas en K-101; vende purga con valor de combustible | G1-03, 08, 11, 28 |
| `ethanol` | warning (D3.1) | Cierra | Rendimiento de fermentación estequiométrico; residencia de unas 70 h; T de fondo 100 °C | G1-01, 02, 22, 27 |
| `biodiesel` | ok | Cierra | Estequiometría 3:1 y 99 % de conversión declarada; nivel de vapor LP | G1-13, 14, 22, 27 |
| `cdu` | ok | Cierra (cortes) | Orden de temperaturas de los cortes; consumo de fuel gas coherente con 50 MJ/kg y η = 0,85 | G1-07, 09, 12, 18, 19, 23, 27 |
| `parallel` | ok | Cierra | División 50/50; potencia de P-101 = ṁ·ΔP/(ρ·η); fases | G1-24 |
| `pfr` | ok | Cierra | Potencia de P-101; fases | G1-24 |
| `nested_recycle` | ok (warning con #197) | Cierra | Convergencia de los dos reciclos; compresor C-101 | G1-09, 20, 21, 24 |
| `sidedraw` | ok (warning con #197) | Cierra | Reparto de componentes de la columna | G1-06 |

G1-25 se refiere al documento del grupo 1 completo. Ningún ejemplo sale del todo limpio.

## Preparación de las reproducciones

Desde la raíz del repo, guarda una sola vez este bloque como `/tmp/g1.py`. Cada fragmento de abajo se ejecuta después con `python -` desde la raíz del repo.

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

## Hallazgos confirmados

| ID | Gravedad | Ejemplo | Corriente o equipo | Hallazgo |
|---|---|---|---|---|
| G1-01 | alta | ethanol | T-101, S-vap, S-EtOH | El «etanol» que se vende lleva 35,5 % de CO₂ y supera el azeótropo |
| G1-02 | alta | ethanol | V-101, S-2, S-4 | El líquido del flash retiene unas 25 veces el CO₂ que se disuelve |
| G1-03 | alta | ammonia | V-101, S-NH3, S-purga | A 30 °C y 200 bar casi nada del NH₃ puede condensar, y el separador recupera el 97 % |
| G1-04 | alta | methanol | S-MeOH (precio) | El único caso «de referencia» viable depende de un precio de metanol unas tres veces mayor que el de 2024 |
| G1-05 | alta | methanol | E-102 y E-102T (S-4-hot sin fase) | La caldera de recuperación «genera» 4,4 veces el vapor posible porque S-4-hot se toma como líquido |
| G1-06 | alta | sidedraw | T-101 | La columna consume 2 600 kW que no se cobran |
| G1-07 | alta | hda, methanol, cdu | E-101 en los tres | El vapor asignado está más frío que la salida del proceso |
| G1-08 | alta | ammonia, methanol | S-purga; S-purge | Purgas de H₂, N₂ y CO que salen como líquidas a 30–40 °C |
| G1-09 | media | cdu, hda, nested_recycle | T-101; V-101; V-101 | Otros calores de bloque que no tienen servicio asignado |
| G1-10 | media | distillation, hda | T-101 y su condensador | El calor del reflujo entra por el rehervidor y no sale por ningún lado |
| G1-11 | media | ammonia, methanol, hda | K-101 en los tres | El calor del interenfriado de los compresores no se cobra |
| G1-12 | media | hda, cdu | F-101 en los dos | Hornos con tamaño fijado muy por encima de su carga |
| G1-13 | media | biodiesel | R-101 y `ANALISIS_GRUPO1` | Un reactor de 30 m³ para 0,15 m³/h, y una conclusión del documento que no se sostiene |
| G1-14 | media | biodiesel | V-101, S-bio-wet, S-glycerin | El decantador reparte al revés el aceite y el metanol |
| G1-15 | media | hda | V-101, S-purga-H2, TK-102 | La purga sale sin benceno a 50 °C |
| G1-16 | media | hda, methanol | V-101 en los dos (S-6; S-5) | El líquido sale del separador más caliente que la mezcla que entra |
| G1-17 | media | hda | R-101 (también F-101 y E-102) | Acero al carbono a 627 °C |
| G1-18 | media | cdu | F-101, S-3 | El crudo se vaporiza entero a 360 °C, incluido el residuo |
| G1-19 | media | cdu, methanol | E-104, E-105; E-102 (WHB) | El tamaño de las calderas de recuperación no coincide con el vapor que producen |
| G1-20 | media | nested_recycle | V-102 | Un divisor de vapor se costea como un tanque de 436 m³ |
| G1-21 | media | nested_recycle | M-101, S-mix, S-rxout | La mezcla debería quedar a 78 °C y bifásica, no líquida a 289 °C |
| G1-22 | media | distillation, methanol, ethanol, biodiesel | E-101 y E-102; E-103; E-102; E-101 | Áreas de intercambio fijadas muy por encima de la carga |
| G1-23 | media | hda, cdu | E-102; E-103 (aeroenfriadores) | Los aeroenfriadores pagan agua de enfriamiento |
| G1-24 | media | parallel, pfr, nested_recycle | R-101 y R-102; R-101; R-101 | Reactores sin reacción |
| G1-25 | media | los 7 del grupo 1 | `docs/ANALISIS_GRUPO1_INTRODUCTORIOS.md` | Los números del documento ya no se reproducen |
| G1-26 | baja | hda | P-101, S-1 | P-101 convierte 40,5 t/a de benceno en tolueno |
| G1-27 | baja | distillation, ethanol, biodiesel, cdu | P-101 (y P-102 en ethanol y biodiesel) | Bombas compradas que no bombean |
| G1-28 | baja | methanol, ammonia | S-purge; S-purga (precio) | Dos purgas combustibles parecidas se valoran distinto |

### Gravedad alta

#### G1-01 — El «etanol» que se vende lleva 35,5 % de CO₂ y supera el azeótropo

- **Ejemplo y equipo o corriente:** ethanol; T-101, S-vap, S-EtOH.
- **Valor actual:** S-EtOH = 856,35 t/a con etanol 0,6445, CO₂ 0,3551 y agua 0,0005 (másicas). Sin contar el CO₂, el etanol es 99,9 % en masa. Se cobra todo a 950 USD/t: 813 532 USD/a.
- **Valor esperado y sustento:** Por destilación simple a 1 atm, el etanol no pasa de 95,6 % en masa (azeótropo) [F1]; con UNIFAC da 95,5 % y 78,15 °C (cálculo incluido). El CO₂ no condensa a 45 °C y 1 atm y no se vende como etanol: las 551,9 t/a de etanol valen unos 524 000 USD/a. El ingreso está inflado en unos 289 000 USD/a (35 % del total). La columna FUG usa volatilidad relativa constante y por eso no ve el azeótropo.
- **Estado:** confirmado (el R = 0 de la columna ya es D3.1; el azeótropo y la venta de CO₂ no aparecen en esos documentos).

```python
exec(open('/tmp/g1.py').read())
r, S, B, U = sim('ethanol')
s = S['S-EtOH']; c = s['composition']
print(s['mass_flow'], {k: round(v, 4) for k, v in c.items()})
print('etanol sin CO2 (masa):', c['ethanol'] / (c['ethanol'] + c['water']))
print('USD/a por CO2 y agua:', 950 * s['mass_flow'] * (1 - c['ethanol']))
```

Cálculo independiente:

```python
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

#### G1-02 — El líquido del flash retiene unas 25 veces el CO₂ que se disuelve

- **Ejemplo y equipo o corriente:** ethanol; V-101, S-2, S-4.
- **Valor actual:** S-2 (32 °C, 1,013 bar) lleva 3,12 % de CO₂ en masa: 304 de las 539 t/a que da la fermentación siguen en el líquido y llegan a la columna.
- **Valor esperado y sustento:** Solubilidad del CO₂ en agua a 30 °C y 1 atm: 0,1257 g por 100 mL, o sea cerca de 0,13 % [F2]. Con la constante de Henry del NIST (0,035 mol/kg·bar, 2 400 K) [F9] da 0,12 % a 32 °C bajo 0,97 bar de CO₂. El límite es unas 12 t/a en 9 756 t/a. Es un valor para agua pura; el etanol (5,8 %) lo cambia poco frente a un factor 25. Es la causa del CO₂ de G1-01.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
r, S, B, U = sim('ethanol')
s = S['S-2']; w = s['composition']['co2']
print('CO2 en S-2: %.3f %% = %.0f t/a; veces la solubilidad: %.1f' % (100*w, w*s['mass_flow'], w/0.001257))
print('CO2 en S-CO2 (t/a):', S['S-CO2']['composition']['co2'] * S['S-CO2']['mass_flow'])
```

#### G1-03 — A 30 °C y 200 bar casi nada del NH₃ puede condensar, y el separador recupera el 97 %

- **Ejemplo y equipo o corriente:** ammonia; V-101, S-NH3, S-purga.
- **Valor actual:** El gas llega con 8,09 % molar de NH₃. V-101 saca 1 442 t/a de NH₃ líquido (97 % fijado) y deja la purga con 0,31 % molar.
- **Valor esperado y sustento:** El gas en equilibrio con NH₃ líquido a 30 °C no puede bajar de Psat/P = 11,67/200 = 5,83 % molar (cota ideal). Con esa cota se recupera como máximo el 29,6 %. Con Peng-Robinson (kij = 0) y corrección de Poynting la saturación sube a 12,9 % molar, más que el 8,09 % disponible: no condensa nada. Con ese modelo, a −30 °C se recuperaría cerca del 79 %. Falta refrigeración, o bien la producción (y el ingreso por NH₃, 1,08 M USD/a) está muy sobrestimada.
- **Estado:** confirmado (el mismo tipo de defecto en `haber_rec` ya es D3.6; `ammonia` no está en esa lista).

```python
exec(open('/tmp/g1.py').read())
from CoolProp.CoolProp import PropsSI
r, S, B, U = sim('ammonia')
M = dict(hydrogen=2.016, nitrogen=28.014, ammonia=17.031)
def y(s):
    n = {k: v / M[k] for k, v in s['composition'].items()}; return n['ammonia'] / sum(n.values())
z = y(S['S-4']); ps = PropsSI('P', 'T', 303.15, 'Q', 0, 'Ammonia') / 1e5; ysat = ps / 200
print('NH3 entra', z, ' purga', y(S['S-purga']), ' minimo ideal en el gas', ysat)
print('recuperado', S['S-NH3']['mass_flow'] / (S['S-4']['mass_flow'] * S['S-4']['composition']['ammonia']))
print('maximo ideal', (z - ysat) / (1 - ysat) / z)
```

Cálculo independiente:

```python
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

#### G1-04 — El único caso «de referencia» viable depende de un precio de metanol unas tres veces mayor que el de 2024

- **Ejemplo y equipo o corriente:** methanol; S-MeOH (precio).
- **Valor actual:** S-MeOH a 1 100 USD/t: NPV +10,58 M USD, VIABLE. `ANALISIS_GRUPO1` lo presenta como «la referencia de cómo debe cerrar» y como flowsheet bien calibrado.
- **Valor esperado y sustento:** Precio medio realizado de Methanex: 355 USD/t en 2024 y 361 USD/t en 2025; precio publicado sin descuento, 508 y 588 USD/t [F3]. Con 355, el NPV es −19,4 M USD; con 508, −11,9 M USD; con 588 tampoco cierra. Recién se vuelve positivo cerca de 800 USD/t. El precio del gas de síntesis (150 USD/t) no lo verifiqué.
- **Estado:** confirmado el efecto sobre el NPV. El precio de mercado depende del año y su fuente no se abrió: `GRUPO3.md` encontró precios publicados de julio de 2026 (525 a 1 480 USD/t según la región) en los que 1 100 cabe. Ver el `README.md` de esta carpeta.

```python
exec(open('/tmp/g1.py').read())
for p in (1100, 800, 700, 588, 508, 355):
    r, S, B, U = sim('methanol', lambda d: val(d, 'streams', 'S-MeOH', 'price_usd_per_tm', p))
    print(p, round(r['economics']['NPV_usd']), r['economics']['veredicto'])
```

#### G1-05 — La caldera de recuperación «genera» 4,4 veces el vapor posible porque S-4-hot se toma como líquido

- **Ejemplo y equipo o corriente:** methanol; E-102 y E-102T (S-4-hot sin fase).
- **Valor actual:** E-102 enfría de 260 a 200 °C y cede 291,9 kW: exporta 3 908 t/a de vapor MP (97 705 USD/a). E-102T cede 235,1 kW.
- **Valor esperado y sustento:** A 200 °C el metanol tiene 26,6 bar de presión parcial y su Psat es 40,3 bar: es todo vapor. El calor sensible de 260 a 200 °C es 59 kW con gas ideal. Con S-4-hot fijada en «gas», el propio solver da E-102 = −65,7 kW y E-102T = −461,3 kW. El vapor exportable baja a unas 880 t/a (22 000 USD/a) y falta agua de enfriamiento en E-102T.
- **Estado:** confirmado (`D1_ENTALPIA_RESIDUAL.md` ya dice que S-4-hot se evalúa como líquido; no lo trata como error ni ve el vapor exportado de más).

```python
exec(open('/tmp/g1.py').read())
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

#### G1-06 — La columna consume 2 600 kW que no se cobran

- **Ejemplo y equipo o corriente:** sidedraw; T-101.
- **Valor actual:** T-101 tiene 2 600 kW fijados. El único servicio del ejemplo es la electricidad de P-101: CUT = 603 USD/a.
- **Valor esperado y sustento:** 2 600 kW con vapor LP son unas 41 400 t/a, 827 000 USD/a con los precios del repo (331 000 USD/a tras el factor de integración 0,40). `compute_utilities_from_duties` salta todo bloque con `splitter_active` antes de mirar `duty_locked`, aunque un comentario del código dice que el calor fijado por el usuario se respeta. El bloque tampoco tiene condensador. La temperatura de 338–366 °C de los productos ya es D3.7.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
import equipment_ports as ep
r, S, B, U = sim('sidedraw')
print(B['T-101']['duty_kW'], U, r['economics']['opex_usd_yr'])
q = ep.utility_consumption('steam_LP', 2600); print('vapor LP t/a', q, 'USD/a', q * ep.UTILITIES['steam_LP']['price'])
```

#### G1-07 — El vapor asignado está más frío que la salida del proceso

- **Ejemplo y equipo o corriente:** hda, methanol, cdu; E-101 en los tres.
- **Valor actual:** hda E-101 calienta hasta 200 °C con vapor MP; methanol E-101 hasta 230 °C con vapor MP; cdu E-101 hasta 180 °C con vapor LP.
- **Valor esperado y sustento:** Saturación (CoolProp, agua): LP de 5 bar g = 158,9 °C; MP de 11 bar g = 188,0 °C. Ninguno puede llegar a la temperatura de salida. Hace falta vapor HP (40 bar g, cerca de 252 °C), horno o el calor de los productos. El servicio se elige por la temperatura media del proceso y no por la de salida. En `cdu` lo natural es precalentar con los productos, que hoy ceden parte de su calor al agua.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
from CoolProp.CoolProp import PropsSI
pg = dict(steam_LP=5.0, steam_MP=11.0, steam_HP=40.0)
for k in ('hda', 'methanol', 'cdu'):
    r, S, B, U = sim(k); u = U['E-101'][1]
    ts = PropsSI('T', 'P', (pg[u] + 1.013) * 1e5, 'Q', 0, 'Water') - 273.15
    print(k, 'E-101', u, 'Tsat %.1f' % ts, 'salida S-2', S['S-2']['temperature_C'])
```

#### G1-08 — Purgas de H₂, N₂ y CO que salen como líquidas a 30–40 °C

- **Ejemplo y equipo o corriente:** ammonia, methanol; S-purga; S-purge.
- **Valor actual:** ammonia S-purga (99,5 % en masa H₂ + N₂, 30 °C, 200 bar) y methanol S-purge (93 % CO + H₂, 40 °C, 80 bar) salen del solver con fase `liquid`. El detector de fases no avisa. En ammonia, S-4 queda además sin fase.
- **Valor esperado y sustento:** Las temperaturas críticas son 33 K (H₂), 126 K (N₂) y 133 K (CO): a 300 K son gases a cualquier presión. En `ammonia`, con S-4 y S-purga en «gas», E-102 pasa de −635,7 a −512,2 kW y V-101 de 0 a −58,5 kW; mi cálculo con gas ideal y condensando todo el NH₃ da −545,6 kW para E-102. Hoy el enfriador carga unos 90 kW de más.
- **Estado:** confirmado (no figura en la tabla de D3.2 ni en el PR #197).

```python
exec(open('/tmp/g1.py').read())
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


### Gravedad media

#### G1-09 — Otros calores de bloque que no tienen servicio asignado

- **Ejemplo y equipo o corriente:** cdu, hda, nested_recycle; T-101; V-101; V-101.
- **Valor actual:** cdu T-101 retira 1 106,8 kW (51 % de lo que da el horno F-101); hda V-101 retira 96,4 kW; nested_recycle V-101 recibe 137,4 kW con flash a 350 K. Ninguno aparece en la lista de servicios.
- **Valor esperado y sustento:** Todo calor distinto de cero necesita un servicio o un intercambio declarado. Para cdu T-101, con los precios del repo, son unos 166 000 USD/a de agua antes del factor 0,40. Es la misma función de G1-06, que también excluye recipientes, torres sin `column_active` y flashes.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
for k, b in (('cdu', 'T-101'), ('hda', 'V-101'), ('nested_recycle', 'V-101')):
    r, S, B, U = sim(k); print(k, b, round(B[b]['duty_kW'], 1), 'kW; servicio:', U.get(b))
```

#### G1-10 — El calor del reflujo entra por el rehervidor y no sale por ningún lado

- **Ejemplo y equipo o corriente:** distillation, hda; T-101 y su condensador.
- **Valor actual:** distillation: T-101 +187,7 kW y E-102 −73,2 kW. La suma de calores es 129,7 kW, pero las corrientes externas solo ganan 11,1 kW: sobran 118,7 kW. En hda el mismo desbalance es 114,9 kW.
- **Valor esperado y sustento:** El condensador debe retirar (R + 1)·D·λ más el subenfriamiento del destilado. D·λ son 62,3 kW, así que E-102 solo condensa el destilado y no el reflujo. Le faltan 118,7 kW, unos 17 800 USD/a de agua antes del factor 0,40. El valor ya está en `_golden.json` como `max_energy_imbalance`, sin aviso en el estado.
- **Estado:** confirmado (el PR #197 señala el mismo efecto para `hda_full` T-102; aquí se añade el costo).

```python
exec(open('/tmp/g1.py').read())
from CoolProp.CoolProp import PropsSI
import json
r, S, B, U = sim('distillation')
h = lambda x, T: PropsSI('H', 'T', T, 'P', 101300, x) / 1000
f = 10000e3 / (8760*3600); dH = f * .5 * sum(h(x, 318.15) - h(x, 298.15) for x in ('Benzene', 'Toluene'))
Q = sum(b['duty_kW'] for b in B.values()); print({k: round(b['duty_kW'], 1) for k, b in B.items()})
print('suma calores', Q, 'dH externo', dH, 'sobra', Q - dH)
g = json.load(open('data/examples/_golden.json')); print({k: g[k]['max_energy_imbalance'] for k in ('distillation', 'hda')})
```

#### G1-11 — El calor del interenfriado de los compresores no se cobra

- **Ejemplo y equipo o corriente:** ammonia, methanol, hda; K-101 en los tres.
- **Valor actual:** El modelo supone etapas con interenfriado: retira 594,5 kW en ammonia, 529,4 kW en methanol y 62,7 kW en hda. Solo se cobra la electricidad.
- **Valor esperado y sustento:** Ese calor necesita un medio frío: con los 150,17 USD/(kW·a) de agua que cobra el repo, son unos 89 300, 79 500 y 9 400 USD/a antes del factor 0,40. Tampoco se costean los interenfriadores. En ammonia es casi tanto como todo el E-102.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
import flowsheet_solver as fsv, equipment_ports as ep
u = ep.utility_consumption('cooling_water', 1.0) * ep.UTILITIES['cooling_water']['price']
for k in ('ammonia', 'methanol', 'hda'):
    fs = er.load_example(k); fsv.solve(fs); b = [x for x in fs.blocks.values() if x.name == 'K-101'][0]
    print(k, b._n_stages, 'etapas', round(b._q_intercool_kW, 1), 'kW', round(b._q_intercool_kW * u), 'USD/a; servicios:', [x[0:2] for x in sim(k)[0]['costing']['utilities_summary'] if x[0] == 'K-101'])
```

#### G1-12 — Hornos con tamaño fijado muy por encima de su carga

- **Ejemplo y equipo o corriente:** hda, cdu; F-101 en los dos.
- **Valor actual:** hda F-101: S = 5 000 kW para 406,9 kW (12,3 veces); cuesta 5,77 M USD de un ISBL de 9,70. cdu F-101: S = 8 000 kW para 2 167,7 kW (3,7 veces).
- **Valor esperado y sustento:** Un horno se dimensiona por su calor absorbido con un margen moderado. Con S = 1 000 kW en hda (todavía 2,5 veces la carga) el ISBL baja a 8,17 M USD y el NPV sube 3,2 M USD (sigue inviable). Con S = 2 168 kW en cdu el ISBL baja de 5,59 a 4,50 M USD y el NPV sube 1,86 M USD.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
for k, S1 in (('hda', 1000.0), ('cdu', 2168.0)):
    for m in (None, lambda d: val(d, 'blocks', 'F-101', 'S', S1)):
        r, S, B, U = sim(k, m); print(k, B['F-101']['S'], round(B['F-101']['duty_kW'], 1), round(r['costing']['isbl_usd']), round(r['economics']['NPV_usd']))
```

#### G1-13 — Un reactor de 30 m³ para 0,15 m³/h, y una conclusión del documento que no se sostiene

- **Ejemplo y equipo o corriente:** biodiesel; R-101 y `ANALISIS_GRUPO1`.
- **Valor actual:** R-101 (30 m³) recibe 1 130 t/a: unas 200 h de residencia. Pesa el 67 % del ISBL. El documento dice que «su reactor ya está en el techo del rango a escala piloto: no hay escala que sea a la vez viable y dentro de la envolvente validada», porque escaló también el reactor a 300 m³.
- **Valor esperado y sustento:** La transesterificación alcalina se completa en cerca de 1 h a 60 °C con relación molar 6:1 [F4]. A 10 veces la producción el mismo reactor de 30 m³ da 20 h de residencia. Con ese caso el NPV sale +2,26 M USD, VIABLE, sin salir del rango de costo del reactor. La inviabilidad viene de la escala, no del reactor. Se mantuvieron iguales la mano de obra y los demás equipos.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
def x10(d):
    L = d['streams']; L = L.values() if isinstance(L, dict) else L
    for s in L: s['mass_flow'] *= 10
    for o in d['opex_extras']: o['flowrate'] *= 10
for m in (None, x10):
    r, S, B, U = sim('biodiesel', m); q = S['S-1']['mass_flow'] * 1000 / 8760 / 870   # 870 kg/m3 supuesto
    print('R-101', B['R-101']['S'], 'm3; residencia h', round(30 / q), 'ISBL', round(r['costing']['isbl_usd']), 'NPV', round(r['economics']['NPV_usd']), r['economics']['veredicto'])
```

#### G1-14 — El decantador reparte al revés el aceite y el metanol

- **Ejemplo y equipo o corriente:** biodiesel; V-101, S-bio-wet, S-glycerin.
- **Valor actual:** El 95 % de la trioleína sin reaccionar sale con la glicerina (8,85 % de S-glycerin) y todo el metanol en exceso sale con el éster (2,20 % de S-biodiesel).
- **Valor esperado y sustento:** La trioleína es apolar: con UNIFAC a 60 °C su coeficiente de actividad a dilución infinita es muchos órdenes mayor en glicerina que en oleato de metilo, así que debe quedarse en el éster. El metanol también prefiere la glicerina (UNIFAC: 0,65 contra 3,3 en el éster) y, cuando hay poco, la mayor parte va a esa fase [F5]. El producto que se vende a 1 350 USD/t tampoco cumple EN 14214: metanol 2,20 % contra 0,20 % máximo y glicerina 0,50 % contra 0,02 % máximo [F6]. Falta lavado o recuperación de metanol.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
r, S, B, U = sim('biodiesel')
for s in ('S-bio-wet', 'S-biodiesel', 'S-glycerin'): print(s, {k: round(v, 4) for k, v in S[s]['composition'].items()})
from thermo.unifac import UNIFAC
G = dict(triolein={1: 3, 2: 41, 3: 1, 6: 3, 22: 3}, methyl_oleate={1: 2, 2: 13, 6: 1, 22: 1}, glycerin={2: 2, 3: 1, 14: 3}, methanol={15: 1})
for sol in ('triolein', 'methanol'):
    g = {b: UNIFAC.from_subgroups(T=333.15, xs=[1e-9, 1 - 1e-9], chemgroups=[G[sol], G[b]]).gammas()[0] for b in ('glycerin', 'methyl_oleate')}
    print('gamma infinito de', sol, g)
```

#### G1-15 — La purga sale sin benceno a 50 °C

- **Ejemplo y equipo o corriente:** hda; V-101, S-purga-H2, TK-102.
- **Valor actual:** S-purga-H2 tiene composición fijada H₂ 0,1574 y CH₄ 0,8426: cero aromáticos. S-6 no lleva CH₄.
- **Valor esperado y sustento:** A 50 °C el benceno tiene Psat = 0,362 bar. Un flash Peng-Robinson de S-5 (paquete `thermo`, kij de ChemSep) a 50 °C y 25 bar da 1,55 % molar de benceno en el gas: 289 t/a de benceno y 32 t/a de tolueno que se irían con la purga, casi el 4 % del producto. A 1 150 menos 350 USD/t son unos 231 000 USD/a de ingreso de más.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
from thermo import ChemicalConstantsPackage, CEOSGas, CEOSLiquid, PRMIX, FlashVL
from thermo.interaction_parameters import IPDB
r, S, B, U = sim('hda'); print(S['S-purga-H2']['composition'])
ids = ['hydrogen', 'methane', 'benzene', 'toluene']; w = [S['S-5']['composition'][i] for i in ids]
c, p = ChemicalConstantsPackage.from_IDs(ids); n = [a / m for a, m in zip(w, c.MWs)]; z = [a / sum(n) for a in n]
kw = dict(Tcs=c.Tcs, Pcs=c.Pcs, omegas=c.omegas, kijs=IPDB.get_ip_asymmetric_matrix('ChemSep PR', c.CASs, 'kij'))
f = FlashVL(c, p, liquid=CEOSLiquid(PRMIX, kw, HeatCapacityGases=p.HeatCapacityGases), gas=CEOSGas(PRMIX, kw, HeatCapacityGases=p.HeatCapacityGases)).flash(T=323.15, P=25e5, zs=z)
N = S['S-5']['mass_flow'] * sum(n); print('y =', f.gas.zs, 'benceno y tolueno en gas, t/a:', [N * f.VF * f.gas.zs[i] * c.MWs[i] for i in (2, 3)])
```

#### G1-16 — El líquido sale del separador más caliente que la mezcla que entra

- **Ejemplo y equipo o corriente:** hda, methanol; V-101 en los dos (S-6; S-5).
- **Valor actual:** hda: entra S-5 a 50 °C y sale S-6 a 80 °C, con el recipiente cediendo 96,4 kW. methanol: entra S-4 a 40 °C y sale S-5 a 60 °C, con solo +13,6 kW. En los dos, el gas sale a la temperatura de entrada.
- **Valor esperado y sustento:** Las dos fases de un separador salen a la misma temperatura, igual a la de entrada si no hay calentamiento ni caída de presión: 50 °C y 40 °C. Son temperaturas fijadas en el ejemplo. En hda, calentar el líquido y a la vez retirar calor es contradictorio: los 96 kW son condensación que le falta a E-102 (−527,6 kW contra −641,8 kW a mano, con todo el aromático condensado a 50 °C).
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
from CoolProp.CoolProp import PropsSI
for k, e, l, g in (('hda', 'S-5', 'S-6', 'S-purga-H2'), ('methanol', 'S-4', 'S-5', 'S-purge')):
    r, S, B, U = sim(k); print(k, 'entra', S[e]['temperature_C'], 'liquido', S[l]['temperature_C'], 'gas', S[g]['temperature_C'], 'kW', round(B['V-101']['duty_kW'], 1), 'E-102', round(B['E-102']['duty_kW'], 1))
f = 11407e3 / (8760*3600); w = dict(Toluene=.1872, Hydrogen=.0253, Benzene=.6533, Methane=.1342)
cp = lambda x, T: PropsSI('CP0MASS', 'T', T, 'P', 1e3, x) / 1000
L = lambda x: (PropsSI('H','T',323.15,'Q',1,x) - PropsSI('H','T',323.15,'Q',0,x)) / 1000
print('hda E-102 a mano kW:', f * (sum(w[k] * sum(cp(k, 323.65 + i) for i in range(570)) for k in w) + w['Toluene'] * L('Toluene') + w['Benzene'] * L('Benzene')))
```

#### G1-17 — Acero al carbono a 627 °C

- **Ejemplo y equipo o corriente:** hda; R-101 (también F-101 y E-102).
- **Valor actual:** R-101 se costea en CS con T = 626,85 °C, 25 bar y H₂. F-101 (salida 600 °C) y E-102 (entrada 620 °C) también en CS.
- **Valor esperado y sustento:** El acero al carbono se degrada (grafitización, entre otros daños) si trabaja por mucho tiempo sobre 427 °C (800 °F) [F7]. Con hidrógeno hay además un límite por ataque (curvas de Nelson, API 941, que no pude abrir). Hace falta acero aleado o inoxidable, o un revestimiento refractario, y el factor de material correspondiente; methanol y ammonia ya usan SS304.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
r, S, B, U = sim('hda')
for e in r['costing']['equipment']:
    if e['Tag'] in ('R-101', 'F-101', 'E-102'): print(e['Tag'], e['Material'], 'FM', e['FM'], 'T_op', e['T_op [°C]'], 'P', e['P_op [bar]'])
print('S-3', S['S-3']['temperature_C'], 'S-4', S['S-4']['temperature_C'])
```

#### G1-18 — El crudo se vaporiza entero a 360 °C, incluido el residuo

- **Ejemplo y equipo o corriente:** cdu; F-101, S-3.
- **Valor actual:** S-3 (100 000 t/a, 360 °C, 1,013 bar) está fijada como `vapor` al 100 %.
- **Valor esperado y sustento:** El propio ejemplo saca 32 000 t/a de residuo líquido a 350 °C. Si el 32 % sigue líquido a esa temperatura, a 360 °C no puede estar todo en vapor. En una CDU el crudo sale del horno parcialmente vaporizado, con 3–5 % de sobreflash [F8]: en este caso, del orden del 70 %. El horno carga la vaporización del residuo, que luego T-101 devuelve (G1-09).
- **Estado:** confirmado (por incoherencia interna; la fracción exacta exige la curva TBP del crudo, que el ejemplo no trae).

```python
exec(open('/tmp/g1.py').read())
r, S, B, U = sim('cdu')
for s in ('S-3', 'S-nafta-v', 'S-kero-h', 'S-diesel-h', 'S-res-h'): print(s, S[s]['phase'], S[s]['temperature_C'], S[s]['mass_flow'])
print('F-101', B['F-101']['duty_kW'], 'T-101', B['T-101']['duty_kW'])
```

#### G1-19 — El tamaño de las calderas de recuperación no coincide con el vapor que producen

- **Ejemplo y equipo o corriente:** cdu, methanol; E-104, E-105; E-102 (WHB).
- **Valor actual:** S fijado en kg/h de vapor: cdu E-104 = 220 y E-105 = 200; methanol E-102 = 200.
- **Valor esperado y sustento:** El vapor que el propio ejemplo exporta: E-104 = 307 kg/h, E-105 = 712 kg/h, methanol E-102 = 446 kg/h (este último, inflado por G1-05). Los números 220 y 200 coinciden con las áreas en m² de E-104T, E-105T y E-102T: parece un área leída como caudal (inferencia mía). Todos están por debajo del mínimo de la correlación (5 000 kg/h).
- **Estado:** confirmado (que el costo está fuera de rango ya lo dice `ANALISIS_GRUPO1`; que S contradice al vapor generado, no).

```python
exec(open('/tmp/g1.py').read())
for k, L in (('cdu', ('E-104', 'E-105')), ('methanol', ('E-102',))):
    r, S, B, U = sim(k)
    for b in L: print(k, b, 'S =', B[b]['S'], 'kg/h; genera', round(U[b][3] * 1000 / 8760), 'kg/h;', b + 'T' , 'S =', B[b + 'T']['S'], 'm2')
```

#### G1-20 — Un divisor de vapor se costea como un tanque de 436 m³

- **Ejemplo y equipo o corriente:** nested_recycle; V-102.
- **Valor actual:** V-102 solo divide S-vap en purga y reciclo. El dimensionador le da 435,7 m³ y 2,20 M USD: el 58 % del ISBL.
- **Valor esperado y sustento:** V-101, que separa exactamente el mismo vapor, mide 0,90 m³. Los 436 m³ equivalen a casi 4 min de residencia del vapor. Una división de gas es una te de tubería o, a lo más, un recipiente de pocos m³. No está en el PR #192, que solo trata tamaños fuera de rango.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
r, S, B, U = sim('nested_recycle')
rho = 101300 * 0.0272 / (8.314 * 350); q = S['S-vap']['mass_flow'] * 1000 / (8760*3600) / rho   # M media 27,2 g/mol
e = {x['Tag']: x['CBM USD (2024)'] for x in r['costing']['equipment']}
print('V-101', B['V-101']['S'], 'V-102', B['V-102']['S'], 'm3; residencia s', B['V-102']['S'] / q, 'CBM', e['V-102'], 'de', r['costing']['isbl_usd'])
```

#### G1-21 — La mezcla debería quedar a 78 °C y bifásica, no líquida a 289 °C

- **Ejemplo y equipo o corriente:** nested_recycle; M-101, S-mix, S-rxout.
- **Valor actual:** S-mix y S-rxout: `liquid` a 289,3 °C y 1,013 bar.
- **Valor esperado y sustento:** Balance adiabático con UNIFAC y vapor ideal (`thermo`) sobre las tres entradas: 77,6 °C y 64 % molar en vapor. La burbuja de esa mezcla es 72,1 °C y el rocío 82,9 °C.
- **Estado:** confirmado, ya conocido (D3.7, PR #197); aquí se añade el valor esperado.

```python
exec(open('/tmp/g1.py').read())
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

#### G1-22 — Áreas de intercambio fijadas muy por encima de la carga

- **Ejemplo y equipo o corriente:** distillation, methanol, ethanol, biodiesel; E-101 y E-102; E-103; E-102; E-101.
- **Valor actual:** distillation E-101 120 m² y E-102 90 m²; methanol E-103 140 m²; ethanol E-102 120 m²; biodiesel E-101 60 m².
- **Valor esperado y sustento:** A = Q/(U·ΔTlm) con un U bajo a propósito, 100 W/m²K (supuesto mío): 3,4; 31; 6,9; 7,8 y 0,4 m². El exceso infla el ISBL. En distillation, además, E-103 es un `kettle reboiler` que enfría el producto de fondo de 109 a 45 °C (19 kW) y cuesta 548 000 USD, el 52 % del ISBL.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
from math import log
def A(q, a, b): return q * 1000 / 100 / ((a - b) / log(a / b) if abs(a - b) > 1e-6 else a)
# T caliente (entrada, salida) y T fria (entrada, salida): vapor LP 159 C o agua 30-45 C; U = 100 W/m2K
for k, b, h1, h2, c1, c2 in (('distillation','E-101',159,159,25,85), ('distillation','E-102',81,45,30,45), ('methanol','E-103',60,45,30,45), ('ethanol','E-102',78.3,45,30,45), ('biodiesel','E-101',60,50,30,45)):
    r, S, B, U = sim(k); print(k, b, 'S', B[b]['S'], 'm2; necesita', round(A(abs(B[b]['duty_kW']), h1 - c2, h2 - c1), 2))
r, S, B, U = sim('distillation'); print([(e['Tag'], e['Type'], round(e['CBM USD (2024)'])) for e in r['costing']['equipment'] if e['Tag'] == 'E-103'], B['E-103']['duty_kW'], r['costing']['isbl_usd'])
```

#### G1-23 — Los aeroenfriadores pagan agua de enfriamiento

- **Ejemplo y equipo o corriente:** hda, cdu; E-102; E-103 (aeroenfriadores).
- **Valor actual:** hda E-102 (`air cooler`) consume 264 114 t/a de agua (79 234 USD/a) y cdu E-103 170 587 t/a (51 176 USD/a), antes del factor 0,40.
- **Valor esperado y sustento:** Un aeroenfriador rechaza el calor al aire: su servicio es la electricidad de los ventiladores y no gasta agua. `autoselect_heat_source` no distingue ese tipo de equipo.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
for k, b in (('hda', 'E-102'), ('cdu', 'E-103')):
    r, S, B, U = sim(k); print(k, B[b]['eq_type'], U[b])
```

#### G1-24 — Reactores sin reacción

- **Ejemplo y equipo o corriente:** parallel, pfr, nested_recycle; R-101 y R-102; R-101; R-101.
- **Valor actual:** La composición de salida es igual a la de entrada y el calor es 0. `parallel` compra etanol a 400 USD/t y vende el mismo etanol a 450; `pfr` compra etilenglicol a 500 y lo vende a 520.
- **Valor esperado y sustento:** Un ejemplo titulado «Reactor PFR tubular» o «2 CSTR en paralelo» debería tener una reacción, o decir que solo demuestra la división y el volumen de equipo. No encontré esa aclaración en el JSON, en el manifest ni en los `ANALISIS_GRUPO`. Su economía (NPV −29,0 y −40,4 M USD) no significa nada.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
for k, L in (('parallel', (('S-a', 'S-a2'), ('S-b', 'S-b2'))), ('pfr', (('S-feed-p', 'S-out'),)), ('nested_recycle', (('S-mix', 'S-rxout'),))):
    d = er.load_example(k).to_dict(); L2 = d['blocks']; L2 = L2.values() if isinstance(L2, dict) else L2
    r, S, B, U = sim(k)
    print(k, [(b['name'], b.get('reactions')) for b in L2 if b['name'].startswith('R-')], [S[a]['composition'] == S[b]['composition'] for a, b in L], round(r['economics']['NPV_usd']))
```

#### G1-25 — Los números del documento ya no se reproducen

- **Ejemplo y equipo o corriente:** los 7 del grupo 1; `docs/ANALISIS_GRUPO1_INTRODUCTORIOS.md`.
- **Valor actual:** NPV de hoy, M USD: methanol +10,58; distillation +3,46; cdu +13,14; hda −20,98; ammonia −27,28; ethanol −12,37; biodiesel −5,96. La columna de ethanol usa 17,1 kW y su aviso es R = R_min = 0.
- **Valor esperado y sustento:** El documento dice, en el mismo orden: +11,86; +2,72; +11,16; −21,78; −24,92; −16,51; −7,07. Atribuye la inviabilidad de ethanol a un rehervidor de 1 581 kW y su aviso a E-101 (99 contra 92 °C). Los veredictos no cambian, pero el argumento de ethanol ya no vale. Conviene fecharlo como histórico o volver a generarlo.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
for k in ('methanol', 'distillation', 'cdu', 'hda', 'ammonia', 'ethanol', 'biodiesel'):
    r, S, B, U = sim(k); print(k, r['solver']['overall_status'], round(r['economics']['NPV_usd'] / 1e6, 2), r['economics']['veredicto'], round(B['T-101']['duty_kW'], 1) if k == 'ethanol' else '')
print(sim('ethanol')[0]['solver']['energy_warnings'])
```


### Gravedad baja

#### G1-26 — P-101 convierte 40,5 t/a de benceno en tolueno

- **Ejemplo y equipo o corriente:** hda; P-101, S-1.
- **Valor actual:** El reciclo S-9-recic trae 40,5 t/a de benceno (1,95 %), pero S-1 tiene composición fijada en 100 % tolueno. La masa total cierra; la de cada componente, no. El solver no avisa.
- **Valor esperado y sustento:** S-1 con 0,37 % de benceno. Hay que soltar el candado de composición de S-1 (y de S-2).
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
r, S, B, U = sim('hda'); m = lambda s: S[s]['mass_flow'] * S[s]['composition'].get('benzene', 0)
print('entra', m('S-feed-tol') + m('S-9-recic'), 'sale', m('S-1'), r['solver']['component_warnings'], r['solver']['mass_balance_errors'])
```

#### G1-27 — Bombas compradas que no bombean

- **Ejemplo y equipo o corriente:** distillation, ethanol, biodiesel, cdu; P-101 (y P-102 en ethanol y biodiesel).
- **Valor actual:** ΔP = 0 y potencia 0 con S fijado de 8 a 50 kW. En cdu, el crudo pasa por la bomba, el precalentador y el horno a 1,013 bar constantes.
- **Valor esperado y sustento:** Una bomba debe vencer al menos la caída de presión del circuito. En `parallel` y `pfr` sí hay ΔP y la potencia cuadra con ṁ·ΔP/(ρ·η).
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
for k, L in (('distillation', ['P-101']), ('ethanol', ['P-101', 'P-102']), ('biodiesel', ['P-101', 'P-102']), ('cdu', ['P-101'])):
    r, S, B, U = sim(k); print(k, [(b, B[b]['S'], B[b]['duty_kW']) for b in L], 'P max bar', max(s['pressure_bar'] for s in S.values()))
```

#### G1-28 — Dos purgas combustibles parecidas se valoran distinto

- **Ejemplo y equipo o corriente:** methanol, ammonia; S-purge; S-purga (precio).
- **Valor actual:** methanol S-purge (6 073 t/a, CO + H₂) a 0 USD/t; ammonia S-purga (H₂ + N₂) a 120 USD/t.
- **Valor esperado y sustento:** El PCI de S-purge es unos 23 MJ/kg (calculado con entalpías de formación usuales, puestas de memoria). A 6 USD/GJ, que es el gas natural del repo (300 USD/t entre 50 MJ/kg), vale unos 140 USD/t: cerca de 0,85 M USD/a que el ejemplo no valora. Es el 43 % de la masa alimentada.
- **Estado:** confirmado.

```python
exec(open('/tmp/g1.py').read())
r, S, B, U = sim('methanol'); s = S['S-purge']; c = s['composition']
hf = dict(CO2=-393.51, H2O=-241.83, CO=-110.53, MeOH=-200.9)   # kJ/mol, gas
pci = c['co'] / 28.01 * (hf['CO'] - hf['CO2']) + c['hydrogen'] / 2.016 * -hf['H2O'] + c['methanol'] / 32.04 * (hf['MeOH'] - hf['CO2'] - 2 * hf['H2O'])
print('PCI MJ/kg', pci, 'USD/t', pci * 6, 'USD/a', pci * 6 * s['mass_flow'], 'fraccion de la alimentacion', s['mass_flow'] / S['S-feed']['mass_flow'])
```

## No confirmados

| ID | Ejemplo | Valor actual | Duda | Qué falta |
|---|---|---|---|---|
| G1-N1 | hda, S-3 | H₂:tolueno = 2,0 molar | Un informe de estudiantes sobre el proceso de Douglas usa 5:1 y la patente US 4436945 prefiere 4 a 6. Pero la patente canadiense 1197830 admite 2:1 a 15:1, así que 2:1 no es un error demostrado. | Abrir la base de diseño de Douglas (*Conceptual Design of Chemical Processes*) o la de Turton. |
| G1-N2 | ammonia, S-NH3 | 750 USD/t | El contrato de Tampa se fijó en 445 USD/t en marzo de 2024 [F11]. Es un solo mes, no un promedio. Bajar el precio empeora un caso que ya es inviable. | Promedio anual de una fuente de precios. |
| G1-N3 | todos los que usan agua | 0,30 USD/t (`econ_defaults.py`) | Una tabla de la revista Bioengineering usa 0,05 USD/t [F12], seis veces menos. No es dato del ejemplo sino del perfil. | Tabla de servicios de Turton o el método de Ulrich y Vasudevan con datos del sitio. |
| G1-N4 | distillation, S-1 | 600 USD/t | El NPV positivo depende de comprar la mezcla 31 % por debajo del valor de la canasta de productos (875 USD/t). El documento del grupo lo llama «descuento realista», sin fuente. | Precio publicado de una mezcla BTX. |
| G1-N5 | ethanol, T-101 | 17,1 kW, R = 0 | Ya conocido (D3.1). Un pinch con UNIFAC en la alimentación (5,75 % en masa, líquido saturado, x_D = 0,80) da R mínimo cercano a 2,8, así que el calor real sería varias veces mayor. | Cerrar D3.1 y resolver la columna con equilibrio no ideal. |
| G1-N6 | methanol, R-101 | 60 % de conversión por paso | Con una correlación de K que recuerdo de memoria, el 60 % queda muy cerca del equilibrio a 260 °C y 80 bar. | Abrir una fuente de K de equilibrio y hacer el cálculo con fugacidades. |

## Ya conocido, no contado como hallazgo nuevo

- `hda` S-2 y S-8 declaradas vapor a 25 bar: D1.4 y PR #197, que las corrige. Ese PR cambia `hda`; los números de `hda` de este informe son los de `eda2553`.
- `sidedraw` con productos líquidos a 338–366 °C: D3.7.
- `ethanol` con R = R_min = 0: D3.1.
- Reactores de `parallel` y `nested_recycle` recortados a 35 m³ con volumen declarado de 50 y 40 m³: PR #192.
- Economía inviable por escala o por falta de reciclo en `hda`, `ammonia`, `ethanol` y `biodiesel`: supuesto pedagógico declarado en `ANALISIS_GRUPO1`, salvo la razón que se corrige en G1-13.
- CEPCI de 2024 sustituido por el de 2023: declarado en el propio aviso.

## Fuentes

De F1 a F8 y de F10 a F12 solo pude leer el extracto que devolvió el buscador: los hosts están bloqueados desde esta sesión y no abrí los documentos. No tengo número de página. F9 sí la abrí.

- F1. Azeótropo etanol-agua, 95,6 % en masa y 78,17 °C (cita a Evans, 1916): https://www.science.smith.edu/~jbrady/petrology/igrocks-topics/bin-ss/ss-page05.php
- F2. Solubilidad del CO₂ en agua, tabla por temperatura; fila de 30 °C, 0,1257 g por 100 mL a 101,3 kPa: https://www.chemeurope.com/en/encyclopedia/Carbon_dioxide_%28data_page%29.html
- F3. Resultados de Methanex del cuarto trimestre de 2025, precio medio realizado y precio publicado: https://www.barchart.com/story/news/594989/methanex-reports-fourth-quarter-2025-results
- F4. Freedman y otros (1984), resumen: conversión casi completa en 1 h a 60 °C con 6:1 o más: https://link.springer.com/doi/10.1007/BF02541649
- F5. Csernica y Hsu (AIChE 2010), resumen: con poco metanol, la fase inferior tiene la glicerina y la mayor parte del metanol: https://proceedings.aiche.org/conferences/aiche-annual-meeting/2010/proceeding/paper/185b-double-envelope-reverse-phase-ternary-phase-diagram-biodiesel-glycerol-methanol
- F6. Límites de EN 14214, tabla de DieselNet: https://dieselnet.com/standards/eu/fuel_biodiesel.php
- F7. Degradación de aceros al carbono y de baja aleación sobre 427 °C (800 °F), resumen: https://www.doi.org/10.1361/105994901770344935
- F8. Presentación sobre CDU y VDU (fuente secundaria): crudo parcialmente vaporizado a 364 °C y sobreflash de 3–5 %: https://www.slideshare.net/KAMALESHKUMAR28/cdu-and-vdu-unit
- F9. NIST WebBook, CO₂, constantes de Henry recopiladas por R. Sander (abierta el 2026-12-25): https://webbook.nist.gov/cgi/cbook.cgi?ID=C124389&Mask=10
- F10. Patente canadiense 1197830: HDA catalítica, 500 a 700 °C, 30 a 70 atm, H₂:hidrocarburo de 2:1 a 15:1: https://brevets-patents.ic.gc.ca/opic-cipo/cpd/eng/patent/1197830/summary.html (los 25 bar del ejemplo quedan algo por debajo de ese rango de presión)
- F11. CRU, evolución de precios, marzo de 2024: https://bcinsight.crugroup.com/2024/03/31/price-trends-11
- F12. Tabla 2 de un artículo de Bioengineering: https://pmc.ncbi.nlm.nih.gov/articles/PMC7148445/table/bioengineering-07-00015-t002
- Cálculos propios: CoolProp y `thermo` (Peng-Robinson con kij de ChemSep donde se indica; UNIFAC).

## Lo que no se revisó

- Entalpía bloque por bloque con un modelo independiente, salvo los equipos nombrados en el método.
- Precio del gas de síntesis, del tolueno, del crudo, de los cortes y de la glicerina.
- Correlaciones de costo de equipos (coeficientes y factores F_BM): solo se comparó el tamaño que reciben.
- Hidráulica, diámetro y número de platos de las columnas.
- Vista de los ejemplos en la interfaz.

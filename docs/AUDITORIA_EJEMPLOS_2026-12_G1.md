# Auditoría de ejemplos, grupo 1: introductorios y equipos sueltos

**Fecha:** 2026-12-25 · **Commit base:** `eda2553` · Solo documento: no se corrigió código ni ejemplos.

## 1. Alcance y método

- **Ejemplos (11):** `hda`, `methanol`, `distillation`, `ammonia`, `ethanol`, `biodiesel`, `cdu`, `cyclone`, `decanter`, `bypass` y `centrifuge`.
- **Corrida:** `python simulate_cli.py data/examples/<clave>.json --economics`. Los 11 terminan con código 0, 10 en `ok` y `ethanol` en `warning`.
- **Revisión:** cada corriente y equipo contra balances, equilibrio de fases, servicios y costos. Las cuentas independientes usan el flash y las tablas del repo, CoolProp, `thermo` y NIST WebBook.
- **Fuentes externas abiertas:** NIST WebBook (saturación de NH₃ y benceno; constantes de Henry de CO₂ y benceno) y la hoja del DOE *Benchmark the Fuel Cost of Steam Generation* (Steam Tip Sheet 15, tabla 1). Ninguna otra se pudo abrir.
- **Reproducción:** los fragmentos se pegan desde la raíz del repo con `QT_QPA_PLATFORM=offscreen`. Las salidas son las obtenidas en el commit base; se omiten los avisos de Python.
- **Moneda:** USD/a a precios del perfil activo (`PE_2024`).

## 2. Resultado por ejemplo

| Ejemplo | Estado | NPV (M USD) | Hallazgos | Veredicto |
|---|---|---:|---|---|
| hda | ok | −20,98 | 04, 07, 10, 11, 12, 13 | Horno 12 veces mayor que su servicio (59 % del ISBL) y separador sin equilibrio. |
| methanol | ok | +10,58 | 04, 06, 07, 12, 16, 18 | Viable solo con el metanol muy por encima de los 350–500 USD/t que usa el resto del catálogo. La conversión de 60 % es posible (ver §5). |
| distillation | ok | +3,46 | 04, 09, 11, 17 | Balances y rehervidor bien; falta cobrar el condensador del reflujo. |
| ammonia | ok | −27,28 | 01, 04, 11, 14, 16 | El producto no puede condensar a 30 °C y 200 bar. |
| ethanol | warning | −12,37 | 02, 03, 11, 17 | Producto con 35,5 % de CO₂ y por encima del azeótropo. |
| biodiesel | ok | −5,96 | 11, 17, 19 | Balance de masa bien; faltan recuperar metanol y lavar (no confirmado). |
| cdu | ok | +13,14 | 04, 07, 10, 11, 15, 17, 18 | Rendimientos cierran al 100 %; 1,1 MW retirados de la columna sin equipo ni servicio. |
| cyclone | ok | −7,17 | 05, 08 | Gases de combustión a 25 °C y 73 kW perdidos en el ciclón. |
| decanter | ok | +7,51 | 05, 08, 20 | Viable solo porque la alimentación con benceno es gratis. |
| bypass | ok | −8,75 | 05, 09 | Mezcla correcta (70,5 °C); el ahorro térmico del 60 % es imposible aquí. |
| centrifuge | ok | −4,19 | 05 | Masa bien. La torta seca y etiquetada `liquid` ya está en D4.1 y D4.2. |

Los NPV son de esta corrida; no coinciden con los de `ANALISIS_GRUPO1` (julio), que quedó desactualizado en los 7 ejemplos.

## 3. Hallazgos confirmados

Son 20: 6 de gravedad alta, 9 media y 5 baja.

### Gravedad alta

#### G1-01 · El separador de `ammonia` condensa amoníaco que no puede condensar

- **Ejemplo:** ammonia
- **Corriente o equipo:** V-101 (S-4 → S-NH3 y S-purga), 30 °C y 200 bar
- **Valor actual:** 1 442,1 t/a de NH₃ líquido (97 % de lo que entra); la purga queda con 0,26 % molar de NH₃
- **Valor esperado:** 0 t/a a 30 °C con Peng-Robinson: la mezcla (8,08 % molar de NH₃) está por encima de su punto de rocío. Aun con gas ideal (p sat 11,665 bar, y sat 5,8 %) el máximo sería cerca del 30 %. A −20 °C se recupera el 68 %
- **Fuente:** Cálculo con el flash Peng-Robinson del propio repo (`eos.flash_TP_eos`). Presión de saturación del NH₃ a 303,15 K, 11,665 bar: NIST WebBook, tabla de saturación, abierta (webbook.nist.gov/cgi/fluid.cgi, ID C7664417). Una solución propia con `thermo` da y sat = 11,7–12,8 % a 30 °C con tres variantes (SRK, PR y PR con kij), en el mismo sentido
- **¿Ya documentado?** No para este ejemplo. D3.6 (PR #197) trata el caso contrario en `haber_rec`: gas con NH₃ de más.
- **Nota:** Los 1,08 M USD/a de venta de NH₃ dependen de esa separación. Falta el enfriamiento con refrigeración, que tampoco se cobra. El reparto es una eficiencia fija de 0,97 (`mech_sep_efficiency`), sin equilibrio.

```bash
python - <<'E'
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
E
```

Salida obtenida:

```text
z NH3 = 0.0808 | S-NH3 = 1442.1 t/a
30 C  V=1.0000  NH3 condensado=0 %
20 C  V=1.0000  NH3 condensado=0 %
0 C  V=0.9717  NH3 condensado=34 %
-20 C  V=0.9446  NH3 condensado=68 %
```

#### G1-02 · El etanol de `ethanol` lleva 35,5 % de CO₂ y se vende como etanol

- **Ejemplo:** ethanol
- **Corriente o equipo:** S-EtOH y S-2 (V-101)
- **Valor actual:** S-EtOH: 856,4 t/a con 35,5 % en masa de CO₂ (304 t/a), líquido a 45 °C y 1,013 bar, a 950 USD/t. S-2 disuelve 34,6 g de CO₂ por kg de agua
- **Valor esperado:** Cerca de 1,2 g de CO₂ por kg de agua a 32 °C; el resto debe salir por S-CO2. Ingreso por CO₂: 0 a precio de etanol
- **Fuente:** Constante de Henry del CO₂ en agua, 0,034 mol/(kg·bar) y 2400 K: NIST WebBook, «Henry's Law data», abierta (webbook.nist.gov/cgi/cbook.cgi?ID=C124389&Mask=10). Es para agua pura: el etanol al 5,8 % cambia algo el valor, no el orden de magnitud
- **¿Ya documentado?** No. `D3_EJEMPLOS_WARNING.md` nombra el CO₂ solo como causa del fallo de Underwood.
- **Nota:** El 36 % del ingreso por S-EtOH (289 k de 814 k USD/a) es CO₂. V-101 parece usar Raoult para el CO₂: x = 1/75 da ese mismo orden.

```bash
python - <<'E'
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
E
```

Salida obtenida:

```text
CO2 en S-EtOH: 304 t/a = 35.5 %
cobrado como etanol: 288862 USD/a de 813537
CO2 disuelto en S-2: modelo 34.6 g/kg agua; Henry 1.19 g/kg agua
```

#### G1-03 · La columna de `ethanol` supera el azeótropo con agua

- **Ejemplo:** ethanol
- **Corriente o equipo:** T-101, S-EtOH
- **Valor actual:** etanol/(etanol + agua) = 99,93 % en masa, con R = 0 y 17,1 kW en el rehervidor
- **Valor esperado:** Como máximo 96,45 % en masa a 1,013 bar en una sola columna
- **Fuente:** Contradicción interna: azeótropo calculado con los parámetros NRTL del propio repo (`nrtl.find_azeotrope`)
- **¿Ya documentado?** En parte: R = 0 por la raíz de Underwood es D3.1. La violación del azeótropo no está anotada, y arreglar θ no la corrige por sí solo.

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import nrtl
s,b,_=caso('ethanol'); c=s['S-EtOH'].composition
print('etanol/(etanol+agua) en S-EtOH: %.2f %% masa' % (100*c['ethanol']/(c['ethanol']+c['water'])), '| Q T-101 = %.1f kW' % b['T-101'].duty)
x=nrtl.find_azeotrope(['ethanol','water'],1.013)['x_az']
print('azeotropo NRTL del repo: %.2f %% masa' % (100*x*46.069/(x*46.069+(1-x)*18.015)))
E
```

Salida obtenida:

```text
etanol/(etanol+agua) en S-EtOH: 99.93 % masa | Q T-101 = 17.1 kW
azeotropo NRTL del repo: 96.45 % masa
```

#### G1-04 · Calor que se retira y nadie paga: condensadores, interenfriadores y la columna de `cdu`

- **Ejemplo:** distillation, hda, methanol, ammonia, cdu
- **Corriente o equipo:** T-101, K-101 y V-101 según la salida
- **Valor actual:** Agua cobrada sobre 92 kW en `distillation` (faltan 118,7 kW), 731 en `ammonia` (faltan 594,5), 1 045 en `methanol` (faltan 529,4), 765 en `hda` (faltan 262,4) y 1 247 en `cdu` (faltan 1 106,8)
- **Valor esperado:** El servicio cobrado debe cubrir todo el calor retirado que el propio solver calcula
- **Fuente:** Contradicción interna, primera ley: el solver cierra el balance con `_Q_cond_kW` y `_q_intercool_kW`, pero `compute_utilities_from_duties` solo lee `duty` y además salta toda torre con `column_active` apagado
- **¿Ya documentado?** En parte: `AUDITORIA_HARDCODEO_2026.md` documenta el interenfriado implícito y el condensador en el balance de energía, no que falten en los servicios.
- **Nota:** Cada kW omitido son unos 150 USD/a de agua antes del factor 0,40: 166 k USD/a en `cdu`. En `cdu` equivale al 51 % del calor del horno, sin condensador ni recirculaciones dibujadas. Tampoco hay CAPEX para esos enfriadores.

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import flowsheet_export as x
for k in ('distillation','hda','methanol','ammonia','cdu'):
    s,b,fs=caso(k); cob={q[0]:q for q in x.compute_utilities_from_duties(fs)[1]}
    cw=sum(abs(b[n].duty) for n,q in cob.items() if q[1]=='cooling_water')
    omit=[(n,'condensador',-o._Q_cond_kW) for n,o in b.items() if getattr(o,'_Q_cond_kW',0)]
    omit+=[(n,'interenfriado',o._q_intercool_kW) for n,o in b.items() if getattr(o,'_q_intercool_kW',0)]
    omit+=[(n,'duty',-o.duty) for n,o in b.items() if o.duty<-1 and n not in cob]
    print(k,'agua cobrada a %.0f kW; sin cobrar:' % cw,[(n,m,round(q,1)) for n,m,q in omit])
E
```

Salida obtenida:

```text
distillation agua cobrada a 92 kW; sin cobrar: [('T-101', 'condensador', 118.7)]
hda agua cobrada a 765 kW; sin cobrar: [('T-101', 'condensador', 103.3), ('K-101', 'interenfriado', 62.7), ('V-101', 'duty', 96.4)]
methanol agua cobrada a 1045 kW; sin cobrar: [('K-101', 'interenfriado', 529.4)]
ammonia agua cobrada a 731 kW; sin cobrar: [('K-101', 'interenfriado', 594.5)]
cdu agua cobrada a 1247 kW; sin cobrar: [('T-101', 'duty', 1106.8)]
```

#### G1-05 · `decanter` sale VIABLE porque su alimentación con benceno es gratis

- **Ejemplo:** decanter (también centrifuge, bypass y cyclone)
- **Corriente o equipo:** S-mix, S-slurry, S-feed y S-fluegas
- **Valor actual:** S-mix: 20 000 t/a con 40 % de benceno a 0 USD/t; NPV +7,51 M USD, «VIABLE»
- **Valor esperado:** Un precio mayor que 0. S-oil (93 % benceno) se vende a 300 USD/t y el benceno de `hda` a 1 150 USD/t. Con S-mix a 100 USD/t el NPV ya es −4,37 M USD
- **Fuente:** Contradicción interna del catálogo. No se afirma cuál es el precio correcto de S-mix
- **¿Ya documentado?** No (`ANALISIS_GRUPO1` no cubre estos cuatro ejemplos). Es el mismo defecto que ahí se anota en `haber_rec`.
- **Nota:** En los otros tres, crm = 0 puede tener sentido (lodo, gases de combustión), pero conviene declararlo; ya salen inviables.

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import json, simulate_engine as se
for k in ('decanter','centrifuge','bypass','cyclone'):
    e=se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True)['economics']
    print(k,'crm =',e['opex_usd_yr']['crm'],'revenue =',round(e['opex_usd_yr']['revenue']),'NPV = %.2f M' % (e['NPV_usd']/1e6),e['veredicto'])
d=json.load(open('data/examples/decanter.json'))
for v in (100,125,150):
    for s in d['streams'].values():
        if s['name']=='S-mix': s['price_usd_per_tm']=v
    e=se.simulate(d,run_economics=True)['economics']; print('S-mix a',v,'USD/t: NPV = %.2f M' % (e['NPV_usd']/1e6),e['veredicto'])
E
```

Salida obtenida:

```text
decanter crm = 0.0 revenue = 2580000 NPV = 7.51 M VIABLE
centrifuge crm = 0.0 revenue = 165600 NPV = -4.19 M INVIABLE
bypass crm = 0.0 revenue = 500000 NPV = -8.75 M INVIABLE
cyclone crm = 0.0 revenue = 13500 NPV = -7.17 M INVIABLE
S-mix a 100 USD/t: NPV = -4.37 M INVIABLE
S-mix a 125 USD/t: NPV = -8.15 M INVIABLE
S-mix a 150 USD/t: NPV = -11.93 M INVIABLE
```

#### G1-06 · El metanol se vende a más del doble de lo que se compra en el mismo catálogo

- **Ejemplo:** methanol
- **Corriente o equipo:** S-MeOH
- **Valor actual:** 1 100 USD/t; NPV +10,58 M USD, «VIABLE»
- **Valor esperado:** 350–500 USD/t, los precios que usan `biodiesel`, `acetic` y `letdown`. A 500 USD/t el NPV es −12,32 M USD; el cambio de signo está entre 700 y 900
- **Fuente:** Contradicción interna del catálogo. El precio de mercado no se pudo abrir (ver No confirmados)
- **¿Ya documentado?** No. `ANALISIS_GRUPO1` lo presenta como «la referencia de cómo debe cerrar».
- **Nota:** Lo mismo pasa con el NH₃: `ammonia` lo vende a 750 USD/t, y `hno3` y `urea` lo compran a 420 y 350. Ahí el veredicto no cambia, porque ya es inviable.

```bash
python - <<'E'
import json, simulate_engine as se
for k,n in (('methanol','S-MeOH'),('biodiesel','S-meoh'),('acetic','S-MeOH'),('letdown','S-feed')):
    print(k,n,[s['price_usd_per_tm'] for s in json.load(open(f'data/examples/{k}.json'))['streams'].values() if s['name']==n],'USD/t')
for v in (1100,900,700,500,480):
    d=json.load(open('data/examples/methanol.json'))
    for s in d['streams'].values():
        if s['name']=='S-MeOH': s['price_usd_per_tm']=v
    e=se.simulate(d,run_economics=True)['economics']; print(v,'NPV = %.2f M' % (e['NPV_usd']/1e6),e['veredicto'])
E
```

Salida obtenida:

```text
methanol S-MeOH [1100.0] USD/t
biodiesel S-meoh [480.0] USD/t
acetic S-MeOH [500.0] USD/t
letdown S-feed [350] USD/t
1100 NPV = 10.58 M VIABLE
900 NPV = 3.76 M VIABLE
700 NPV = -3.06 M INVIABLE
500 NPV = -12.32 M INVIABLE
480 NPV = -13.30 M INVIABLE
```

### Gravedad media

#### G1-07 · Vapor más frío que la corriente que calienta

- **Ejemplo:** hda, methanol, cdu
- **Corriente o equipo:** E-101 en los tres
- **Valor actual:** hda: sale a 200 °C con vapor MP (188,0 °C). methanol: sale a 230 °C con vapor MP. cdu: sale a 180 °C con vapor LP (158,9 °C), 1 090 kW
- **Valor esperado:** Vapor con T sat mayor que la salida: HP (40 barg, unos 252 °C) en los tres, o cruce con efluente caliente
- **Fuente:** Segunda ley con IF97 (`steam_tables.saturation_temperature_K`) a la presión declarada en `equipment_ports.UTILITIES`
- **¿Ya documentado?** No encontrado. La PR #194 corrige la misma función para calderas, no este caso.
- **Nota:** Causa: `autoselect_heat_source` compara la T **media** del bloque, no la de salida. En `methanol` y `cdu` hay efluentes a 260–350 °C que podrían dar ese calor.

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import flowsheet_export as x, equipment_ports as ep, steam_tables as st
for k in ('hda','methanol','cdu'):
    s,b,fs=caso(k)
    q=[q for q in x.compute_utilities_from_duties(fs)[1] if q[0]=='E-101'][0]
    p=ep.UTILITIES[q[1]]['p_bar_g']+1.013
    To=[t.temperature for t in fs.streams.values() if t.src==b['E-101'].id][0]
    print(k,'E-101 %.0f kW, salida %.0f C, servicio' % (b['E-101'].duty,To),q[1],'Tsat = %.1f C' % (st.saturation_temperature_K(p/10)-273.15))
E
```

Salida obtenida:

```text
hda E-101 220 kW, salida 200 C, servicio steam_MP Tsat = 188.0 C
methanol E-101 76 kW, salida 230 C, servicio steam_MP Tsat = 188.0 C
cdu E-101 1090 kW, salida 180 C, servicio steam_LP Tsat = 158.9 C
```

#### G1-08 · `cyclone` y `decanter` pierden la temperatura de diseño, y el ciclón pierde 73 kW

- **Ejemplo:** cyclone, decanter
- **Corriente o equipo:** S-fluegas, S-cleangas, CY-101; S-mix
- **Valor actual:** Gases de combustión a 25 °C (declarados a 180 °C). CY-101 recibe gas a 71,1 °C y lo entrega a 25 °C con duty 0: faltan 73 kW. `decanter` pasa de 40 a 25 °C. Estado `ok`
- **Valor esperado:** S-fluegas a 180 °C y salida del ciclón a la temperatura de entrada (adiabático)
- **Fuente:** Contradicción interna (valor declarado en el JSON) y primera ley
- **¿Ya documentado?** No como defecto: solo sale en `awareness_warnings` (`W-T-OVERRIDE`, `W-ENERGY-BLOCK`).
- **Nota:** Las alimentaciones no tienen `temperature_locked`. Fijar solo S-fluegas no basta: las salidas del ciclón siguen a 25 °C (probado); el compresor pasa de 77 a 117 kW.

```bash
python - <<'E'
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
E
```

Salida obtenida:

```text
{'S-fluegas': 180, 'S-fg-c': 185, 'S-cleangas': 185, 'S-dust': 185}
{'S-mix': 40, 'S-mix-p': 40, 'S-water': 40, 'S-oil': 40}
cyclone {'S-fluegas': 25.0, 'S-fg-c': 71.1, 'S-cleangas': 25.0, 'S-dust': 25.0}
decanter {'S-mix': 25.0, 'S-mix-p': 25.0, 'S-water': 25.0, 'S-oil': 25.0}
ok ['[W-ENERGY-BLOCK] CY-101: cierre de energía resid=-73 kW (escala 135, -54%) — Ts de corrientes no cierran el balance']
```

#### G1-09 · El factor de integración térmica 0,40 se aplica donde no hay nada que integrar

- **Ejemplo:** bypass, distillation
- **Corriente o equipo:** Servicios de F-101, E-101 y T-101
- **Valor actual:** Solo se cobra el 40 % del calor: `bypass` CUT 77,8 k USD/a
- **Valor esperado:** `bypass` no tiene ninguna corriente que enfriar (salvo 0,6 kW de redondeo): factor 1,0 y CUT 193,0 k USD/a. En `distillation` el rehervidor (187,7 kW a 109,5 °C) no puede recibir calor de fuentes a 109,5 °C o menos: al menos el 85 % del calor es externo
- **Fuente:** Segunda ley sobre las corrientes del propio ejemplo
- **¿Ya documentado?** En parte: el factor es una convención documentada en `econ_defaults.py` y la PR #194 avisa que rebaja también el combustible. No que supere el máximo posible en un ejemplo.
- **Nota:** Que el horno de `bypass` pague vapor LP ya está señalado en la PR #194.

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import json, econ_defaults as ed, flowsheet_export as x, simulate_engine as se
for k in ('bypass','distillation'):
    s,b,fs=caso(k)
    print(k,'calienta:',[(n,round(o.duty,1)) for n,o in b.items() if o.duty>2 and 'Pump' not in o.eq_type],'enfria:',[(n,round(o.duty,1)) for n,o in b.items() if o.duty<-2])
    for h in (0.4,1.0):
        ed.set_heat_integration_factor(h)
        e=se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True)['economics']
        print('  factor',h,'CUT = %.0f USD/a' % e['opex_usd_yr']['cut'],'NPV = %.2f M' % (e['NPV_usd']/1e6))
E
```

Salida obtenida:

```text
bypass calienta: [('F-101', 603.1)] enfria: []
  factor 0.4 CUT = 77843 USD/a NPV = -8.75 M
  factor 1.0 CUT = 193029 USD/a NPV = -9.62 M
distillation calienta: [('E-101', 34.4), ('T-101', 187.7)] enfria: [('E-102', -73.2), ('E-103', -19.1)]
  factor 0.4 CUT = 33811 USD/a NPV = 3.46 M
  factor 1.0 CUT = 84528 USD/a NPV = 3.22 M
```

#### G1-10 · Los aeroenfriadores pagan agua de enfriamiento

- **Ejemplo:** hda, cdu
- **Corriente o equipo:** E-102 (hda) y E-103 (cdu), `Heat exch. — air cooler`
- **Valor actual:** 264 114 t/a (79,2 k USD/a) y 170 587 t/a (51,2 k USD/a) de agua, antes del factor 0,40
- **Valor esperado:** 0 t/a de agua; el servicio es aire y la electricidad del ventilador
- **Fuente:** Contradicción interna: el solver sí calcula el aire de estos equipos (`flowsheet_solver.py`, `AIR_COOLERS`), pero `autoselect_heat_source` no los distingue
- **¿Ya documentado?** No encontrado.
- **Nota:** No se estima la potencia del ventilador: falta una fuente abierta.

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import flowsheet_export as x
for k,e in (('hda','E-102'),('cdu','E-103')):
    s,b,fs=caso(k); q=[q for q in x.compute_utilities_from_duties(fs)[1] if q[0]==e][0]
    print(k,e,b[e].eq_type,'| %.1f kW |' % b[e].duty,q[1],'%.0f t/a, %.0f USD/a (antes del factor 0,40)' % (q[3],q[4]))
E
```

Salida obtenida:

```text
hda E-102 Heat exch. — air cooler | -527.6 kW | cooling_water 264114 t/a, 79234 USD/a (antes del factor 0,40)
cdu E-103 Heat exch. — air cooler | -340.8 kW | cooling_water 170587 t/a, 51176 USD/a (antes del factor 0,40)
```

#### G1-11 · Equipos fijados muy por encima de su servicio

- **Ejemplo:** hda, distillation, ammonia, ethanol, cdu, biodiesel
- **Corriente o equipo:** Hornos, intercambiadores y reactores con `S_locked`
- **Valor actual:** hda F-101: 5 000 kW para 406,9 kW útiles (12 veces), 5,77 M USD de 9,70 M de ISBL. distillation E-101: 120 m² para 34,4 kW. cdu F-101: 8 000 kW para 2 167,7 kW
- **Valor esperado:** El dimensionador del repo pide 1 000 kW (mínimo de la correlación), 10 m² (mínimo) y 2 167,7 kW. El ISBL bajaría de 9,70 a 5,75 M en hda, de 7,38 a 3,96 M en ammonia y de 2,77 a 0,55 M en ethanol
- **Fuente:** Contradicción interna: `equipment_sizing.py` sobre los mismos duties
- **¿Ya documentado?** En parte: `ANALISIS_GRUPO2` lo dice de su grupo; `ANALISIS_GRUPO1` habla de escala, no de sobredimensionado.
- **Nota:** El ISBL «libre» es una medida del problema, no una propuesta: deja reactores casi sin tiempo de residencia, pone a cero E-104 y TK-104 de hda y sube K-101 a su mínimo de 450 kW. En `biodiesel` ningún intercambiador pasa el filtro de 7 veces; la bajada viene sobre todo del reactor (30 m³).

```bash
python - <<'E'
import json, simulate_engine as se
def costos(k,libre):
    d=json.load(open(f'data/examples/{k}.json'))
    if libre:
        for b in d['blocks'].values(): b['S_locked']=False; b['S']=0.0
    c=se.simulate(d,run_economics=True)['costing']
    return c['isbl_usd']/1e6,{q['Tag']:q for q in c['equipment']}
for k in ('hda','distillation','ammonia','ethanol','cdu','biodiesel'):
    (i,a),(j,l)=costos(k,0),costos(k,1)
    print(k,'ISBL %.2f -> %.2f M' % (i,j),[(t,round(abs(q['Duty [kW]']),1),'kW',q['Size S'],'->',round(l[t]['Size S'],1),q['Unit']) for t,q in a.items() if ('Heat' in q['Type'] or 'heater' in q['Type']) and 'WHB' not in q['Type'] and l[t]['Size S'] and q['Size S']>7*l[t]['Size S'] or t=='F-101'])
E
```

Salida obtenida:

```text
hda ISBL 9.70 -> 5.75 M [('E-101', 220.0, 'kW', 250.0, '->', 11.0, 'm²'), ('E-102', 527.6, 'kW', 180.0, '->', 10.0, 'm²'), ('E-103', 112.0, 'kW', 160.0, '->', 10.0, 'm²'), ('F-101', 406.9, 'kW', 5000.0, '->', 1000.0, 'kW')]
distillation ISBL 1.06 -> 0.44 M [('E-101', 34.4, 'kW', 120.0, '->', 10.0, 'm²'), ('E-102', 73.2, 'kW', 90.0, '->', 10.0, 'm²'), ('E-103', 19.1, 'kW', 85.0, '->', 10.0, 'm²')]
ammonia ISBL 7.38 -> 3.96 M [('E-101', 268.3, 'kW', 220.0, '->', 10.0, 'm²'), ('E-102', 635.7, 'kW', 300.0, '->', 31.8, 'm²')]
ethanol ISBL 2.77 -> 0.55 M [('E-101', 82.1, 'kW', 160.0, '->', 10.0, 'm²'), ('E-102', 17.9, 'kW', 120.0, '->', 10.0, 'm²'), ('E-103', 47.0, 'kW', 100.0, '->', 10.0, 'm²')]
cdu ISBL 5.59 -> 4.43 M [('E-101', 1090.0, 'kW', 400.0, '->', 54.5, 'm²'), ('E-102', 277.2, 'kW', 250.0, '->', 13.7, 'm²'), ('E-103', 340.8, 'kW', 180.0, '->', 17.2, 'm²'), ('E-104T', 305.1, 'kW', 220.0, '->', 10.0, 'm²'), ('E-105T', 324.3, 'kW', 200.0, '->', 10.0, 'm²'), ('F-101', 2167.7, 'kW', 8000.0, '->', 2167.7, 'kW')]
biodiesel ISBL 0.95 -> 0.21 M []
```

#### G1-12 · El separador entrega el líquido más caliente que su alimentación

- **Ejemplo:** hda, methanol
- **Corriente o equipo:** V-101
- **Valor actual:** hda: entra a 50 °C, el líquido sale a 80 °C y el bloque **retira** 96,4 kW. methanol: entra a 40 °C y el líquido sale a 60 °C con +13,6 kW
- **Valor esperado:** Líquido y gas a la temperatura del separador: 50 °C y 40 °C
- **Fuente:** Termodinámica: en un separador líquido-vapor sin aporte de calor las fases salen a la misma T
- **¿Ya documentado?** No encontrado. La PR #197 toca S-2, S-7 y S-8 de hda, no S-6.
- **Nota:** Las temperaturas están fijadas en el JSON (S-6 con `temperature_locked`).

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
for k,e,o in (('hda','S-5','S-6'),('methanol','S-4','S-5')):
    s,b,_=caso(k); print(k,'V-101: entra',e,s[e].temperature,'C; sale liquido',o,s[o].temperature,'C; duty = %.1f kW' % b['V-101'].duty)
E
```

Salida obtenida:

```text
hda V-101: entra S-5 50 C; sale liquido S-6 80 C; duty = -96.4 kW
methanol V-101: entra S-4 40 C; sale liquido S-5 60 C; duty = 13.6 kW
```

#### G1-13 · La purga de `hda` sale sin benceno

- **Ejemplo:** hda
- **Corriente o equipo:** V-101, S-purga-H2 y S-6
- **Valor actual:** 0 % de benceno en la purga y 0 % de metano en el líquido
- **Valor esperado:** y ≈ 1,5 % molar de benceno en el gas (289 t/a, unos 330 k USD/a a 1 150 USD/t) y x ≈ 2,7 % molar de metano en el líquido
- **Fuente:** Flash Peng-Robinson del repo a 50 °C y 25 bar; p sat del benceno a 323,15 K, 0,362 bar: NIST WebBook, tabla de saturación, abierta (ID C71432)
- **¿Ya documentado?** En parte: `AUDITORIA_HARDCODEO_2026.md` lista estas composiciones fijadas como deuda, sin cuantificarla.

```bash
python - <<'E'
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
E
```

Salida obtenida:

```text
benceno en el gas: modelo 0 | flash PR y = 0.0155 = 289 t/a
metano disuelto en el liquido: modelo 0 | flash PR x = 0.0269
p sat benceno 50 C (PR del repo) = 0.371 bar
```

#### G1-14 · `ammonia` enfría hasta la misma temperatura del agua

- **Ejemplo:** ammonia
- **Corriente o equipo:** E-102, S-4
- **Valor actual:** Salida del proceso a 30 °C con agua de enfriamiento a 30 °C: acercamiento de 0 °C
- **Valor esperado:** Salida por encima de 30 °C (el área tiende a infinito); el simulador usa 10 °C de acercamiento mínimo como criterio
- **Fuente:** Contradicción interna: `equipment_ports.UTILITIES` y `dT_min` de `equipment_sizing.py`
- **¿Ya documentado?** No encontrado.
- **Nota:** El dimensionador lo detecta («cruce térmico») y usa un ΔT de tabla de 40 °C, pero como S está fijado el aviso no llega a la salida.

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import equipment_sizing as es, equipment_ports as ep
s,b,fs=caso('ammonia'); print('S-4',s['S-4'].temperature,'C; suministro de agua',ep.UTILITIES['cooling_water']['T_range'][0],'C')
b['E-102'].S_locked=False; S,d=es.size_heat_exchanger(b['E-102'],fs); print(round(S,1),'m2',d['warnings'])
E
```

Salida obtenida:

```text
S-4 30 C; suministro de agua 30 C
31.8 m2 ["cruce térmico: ΔT1=455.0, ΔT2=0.0 (ΔT_lm indefinido para flujo 'counter')", 'fallback: U/ΔT_lm de tabla (datos insuficientes para cálculo riguroso)']
```

#### G1-15 · El horno de `cdu` vaporiza el residuo

- **Ejemplo:** cdu
- **Corriente o equipo:** S-3, F-101, T-101
- **Valor actual:** S-3: 100 % vapor a 360 °C y 1,013 bar; F-101 = 2 168 kW
- **Valor esperado:** Bifásica: el 28 % es residuo atmosférico, con T de ebullición 450 °C en la base del repo. Con 72 % vaporizado, F-101 = 1 998 kW (−8 %) y T-101 pasa de −1 107 a −937 kW
- **Fuente:** Contradicción interna: `components.py` describe el residuo como «>360 °C, no se vaporiza»
- **¿Ya documentado?** No encontrado.
- **Nota:** El 72 % es solo la parte que no es residuo, no una curva de vaporización.

```bash
python - <<'E'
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
E
```

Salida obtenida:

```text
S-3 360 C vapor 0.0 | Tb residuo = 450.0 C
fraccion de residuo en productos: 0.28
F-101 2168 kW, T-101 -1107 kW
con 72 % vaporizado: {'F-101': 1998, 'T-101': -937}
```

### Gravedad baja

#### G1-16 · Purgas gaseosas etiquetadas como líquido

- **Ejemplo:** methanol, ammonia
- **Corriente o equipo:** S-purge y S-purga
- **Valor actual:** phase = `liquid` con CO, H₂ y N₂ a 30–40 °C
- **Valor esperado:** `gas`: los tres están muy por encima de su T crítica (−140, −240 y −147 °C)
- **Fuente:** Temperaturas críticas de CoolProp
- **¿Ya documentado?** No: el detector de D3.2 mira vapores que deberían condensar; ninguna de las dos está en su tabla.

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import CoolProp.CoolProp as CP
for k,n in (('methanol','S-purge'),('ammonia','S-purga')):
    t=caso(k)[0][n]; print(k,n,'fase:',t.phase,t.temperature,'C',{a:round(v,3) for a,v in t.composition.items()})
print({g:round(CP.PropsSI('Tcrit',g)-273.15,1) for g in ('Hydrogen','Nitrogen','CarbonMonoxide')},'C = T criticas')
E
```

Salida obtenida:

```text
methanol S-purge fase: liquid 40 C {'co': 0.816, 'hydrogen': 0.115, 'methanol': 0.069}
ammonia S-purga fase: liquid 30 C {'hydrogen': 0.175, 'nitrogen': 0.82, 'ammonia': 0.005}
{'Hydrogen': -240.0, 'Nitrogen': -147.0, 'CarbonMonoxide': -140.3} C = T criticas
```

#### G1-17 · Bombas que no elevan presión

- **Ejemplo:** distillation, ethanol, biodiesel, cdu
- **Corriente o equipo:** P-101 y P-102 (seis bombas)
- **Valor actual:** S de 8 a 50 kW en el costeo, duty 0 y la misma presión a la entrada y la salida (1,013 bar)
- **Valor esperado:** ΔP mayor que 0 y potencia acorde, o quitar el equipo
- **Fuente:** Contradicción interna
- **¿Ya documentado?** No encontrado.
- **Nota:** La electricidad de bombeo sale cero.

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
for k in ('distillation','ethanol','biodiesel','cdu'):
    s,b,fs=caso(k)
    for n,o in b.items():
        if 'Pump' in o.eq_type:
            pi=[t.pressure_bar for t in s.values() if t.dst==o.id]; ps=[t.pressure_bar for t in s.values() if t.src==o.id]
            print(k,n,'S =',o.S,'kW; duty =',round(o.duty,3),'kW; P',pi,'->',ps)
E
```

Salida obtenida:

```text
distillation P-101 S = 8.0 kW; duty = 0.0 kW; P [1.013] -> [1.013]
ethanol P-101 S = 10.0 kW; duty = 0.0 kW; P [1.013] -> [1.013]
ethanol P-102 S = 15.0 kW; duty = 0.0 kW; P [1.013] -> [1.013]
biodiesel P-101 S = 10.0 kW; duty = 0.0 kW; P [1.013] -> [1.013]
biodiesel P-102 S = 10.0 kW; duty = 0.0 kW; P [1.013] -> [1.013]
cdu P-101 S = 50.0 kW; duty = 0.0 kW; P [1.013] -> [1.013]
```

#### G1-18 · Calderas de recuperación costeadas con un caudal que no es el suyo

- **Ejemplo:** methanol, cdu
- **Corriente o equipo:** E-102 (methanol); E-104 y E-105 (cdu)
- **Valor actual:** 200, 220 y 200 kg/h
- **Valor esperado:** 446, 307 y 712 kg/h, el vapor que el propio ejemplo exporta
- **Fuente:** Contradicción interna
- **¿Ya documentado?** En parte: `ANALISIS_GRUPO1` ya anota que están fuera del rango de Sinnott (5 000 kg/h). Lo nuevo es que S no coincide con el vapor generado; los valores parecen áreas en m² conservadas al cambiar de tipo de equipo.

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import flowsheet_export as x
for k,L in (('methanol',['E-102']),('cdu',['E-104','E-105'])):
    s,b,fs=caso(k)
    for q in x.compute_utilities_from_duties(fs)[1]:
        if q[0] in L: print(k,q[0],'S costeado =',b[q[0]].S,'kg/h; vapor exportado = %.0f kg/h' % (q[3]*1000/8760))
E
```

Salida obtenida:

```text
methanol E-102 S costeado = 200.0 kg/h; vapor exportado = 446 kg/h
cdu E-104 S costeado = 220.0 kg/h; vapor exportado = 307 kg/h
cdu E-105 S costeado = 200.0 kg/h; vapor exportado = 712 kg/h
```

#### G1-19 · El ácido de `biodiesel` neutraliza el 15 % de la sosa

- **Ejemplo:** biodiesel
- **Corriente o equipo:** `opex_extras`
- **Valor actual:** NaOH 11 t/a y H₂SO₄ 2 t/a
- **Valor esperado:** 13,5 t/a de H₂SO₄ para neutralizar 11 t/a de NaOH
- **Fuente:** Estequiometría: 2 NaOH + H₂SO₄. Parte de la sosa puede acabar en jabones, pero el ejemplo no los modela
- **¿Ya documentado?** No encontrado.
- **Nota:** El efecto económico es despreciable (unos 3 k USD/a). Ninguno de los dos entra al balance de masa.

```bash
python - <<'E'
import json
x={e['name']:e['flowrate'] for e in json.load(open('data/examples/biodiesel.json'))['opex_extras']}; print(x)
na=x['NaOH catalizador']/39.997; print('H2SO4 para neutralizar todo el NaOH: %.1f t/a; el declarado neutraliza el %.0f %%' % (na/2*98.079,100*2*x['H2SO4 neutralizante']/98.079/na))
E
```

Salida obtenida:

```text
{'NaOH catalizador': 11.0, 'H2SO4 neutralizante': 2.0}
H2SO4 para neutralizar todo el NaOH: 13.5 t/a; el declarado neutraliza el 15 %
```

#### G1-20 · El agua del `decanter` sale sin benceno

- **Ejemplo:** decanter
- **Corriente o equipo:** S-water
- **Valor actual:** 0 g/kg de benceno en 11 400 t/a
- **Valor esperado:** 1,78 g/kg a 25 °C, unas 20 t/a
- **Fuente:** Henry del benceno, 0,18 mol/(kg·bar) (valor más repetido entre 0,12 y 0,22): NIST WebBook, abierta (cgi/cbook.cgi?ID=C71432&Mask=10); p sat de CoolProp
- **¿Ya documentado?** No encontrado.
- **Nota:** S-water es residuo sin costo de tratamiento (cwt = 0).

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
import CoolProp.CoolProp as CP
s,_,_=caso('decanter'); w=s['S-water']; print('S-water',{k:round(v,5) for k,v in w.composition.items()},round(w.mass_flow),'t/a')
p=CP.PropsSI('P','T',298.15,'Q',0,'Benzene')/1e5; c=0.18*p*78.114
print('benceno en agua a 25 C = %.2f g/kg -> %.1f t/a' % (c,c*w.mass_flow/1000))
E
```

Salida obtenida:

```text
S-water {'water': 1.0} 11400 t/a
benceno en agua a 25 C = 1.78 g/kg -> 20.3 t/a
```

## 4. No confirmados

Valores actuales de N2, N4, N5 y N7:

```bash
python - <<'E'
import examples_registry as r, flowsheet_solver as f
def caso(k):
    fs=r.load_example(k); f.solve(fs)
    return {s.name:s for s in fs.streams.values()},{b.name:b for b in fs.blocks.values()},fs
M={'toluene':92.141,'hydrogen':2.016}
c=caso('hda')[0]['S-3'].composition; print('H2/tolueno molar a R-101 = %.2f' % (c['hydrogen']/M['hydrogen']/(c['toluene']/M['toluene'])))
s,_,_=caso('biodiesel'); print('metanol/aceite molar = %.2f' % (s['S-meoh'].mass_flow/32.042/(s['S-oil'].mass_flow/885.43)),'| metanol en S-biodiesel = %.2f %%, glicerina %.2f %%' % tuple(100*s['S-biodiesel'].composition[k] for k in ('methanol','glycerin')))
s,_,_=caso('cyclone'); t=s['S-cleangas']; print('silice en S-cleangas = %.1f t/a' % (t.mass_flow*t.composition['silica']))
E
```

Salida obtenida:

```text
H2/tolueno molar a R-101 = 2.01
metanol/aceite molar = 3.59 | metanol en S-biodiesel = 2.20 %, glicerina 0.50 %
silice en S-cleangas = 100.0 t/a
```

| ID | Ejemplo | Qué se ve | Qué falta |
|---|---|---|---|
| N1 | hda, bypass | El factor de presión de los hornos salta de 1,00 a 1,36 apenas se pasa de 1 atm y llega a 2,89 a 25 bar: hda F-101 cuesta 5,77 M USD (5 000 kW) y el de `cdu`, mayor (8 000 kW), 3,35 M. Recuerdo de memoria C2 = −0,2368 y C3 = 0,1021 en la tabla de Turton, contra +0,2368 y 0 en `equipment_costs.py`. | Abrir Turton, apéndice A, tabla A.2. **Es lo primero que conviene verificar:** afecta a todo horno a presión del catálogo. |
| N2 | hda | H₂/tolueno = 2,0 molar a la entrada del reactor. La cifra habitual de diseño contra la coquización, de memoria, es 5. | Abrir Douglas u otra fuente del proceso HDA. |
| N3 | hda | R-101 y F-101 en acero al carbono a 600–620 °C con H₂ a 25 bar. | Abrir API 941 o el límite de temperatura de ASME para acero al carbono. |
| N4 | biodiesel | Metanol/aceite = 3,59 molar con 99 % de conversión. Lo habitual, de memoria, es 6. | Una fuente de proceso abierta. El buscador citó una tesis con 6:1, que no se abrió. |
| N5 | biodiesel | El biodiésel vendido lleva 2,2 % de metanol y 0,50 % de glicerina, sin recuperación ni lavado. | Abrir EN 14214 o ASTM D6751 para los límites. |
| N6 | methanol | Precio de mercado. Un resumen de buscador atribuye a Methanex un promedio publicado de 508 USD/t en 2024. | Abrir methanex.com o sec.gov (bloqueados). La contradicción interna ya está en G1-06. |
| N7 | cyclone | S-cleangas aún lleva 100 t/a de sílice, y el compresor recibe el gas con polvo antes del ciclón. | Un límite de emisión y una guía de ciclones de la EPA (bloqueada). |
| N8 | decanter, centrifuge, ethanol | Efluentes con sólidos u orgánicos y costo de tratamiento cero (`cwt` = 0 en los 11 ejemplos). | Un costo de tratamiento con fuente. |
| N9 | cdu | Columna a 1,013 bar, sin vapor de arrastre ni desalador. | Una fuente de presiones y servicios de unidades atmosféricas. |

Reproducción de N1:

```bash
python - <<'E'
import equipment_costs as ec
n='Fired heater — non-reformer'
for P in (1.013,1.02,4.013,10,25): print(P,'bar a: FP = %.3f' % (ec._fp_log_quadratic(P-1.01325,'Fired heaters')))
print(ec.FP_COEFFS_BY_CAT['Fired heaters'])
E
```

Salida obtenida:

```text
1.013 bar a: FP = 1.000
1.02 bar a: FP = 1.364
4.013 bar a: FP = 1.769
10 bar a: FP = 2.294
25 bar a: FP = 2.894
((0.1347, 0.2368, 0.0), (1, 200))
```

## 5. Revisado sin hallazgo

- **Conversión de `methanol`:** 60 % por paso a 80 bar y H₂/CO = 1,98. El equilibrio calculado (`chemicals`, fugacidades Peng-Robinson) es 82 % a 230 °C y 66 % a 260 °C: se puede alcanzar, aunque queda muy cerca del equilibrio a la salida.
- **Precio del vapor frente al gas:** con gas a 300 USD/t (6 USD/GJ) y la tabla 1 del DOE (150 psig, agua a 250 °F, 977 Btu/lb; eficiencia 85,7 %), solo el combustible cuesta unos 16 USD/t de vapor. Los 20 y 25 USD/t del perfil son coherentes. Hoja abierta: energy.gov/sites/prod/files/2014/05/f16/steam15_benchmark.pdf.
- **Balance de masa por bloque:** sin errores en los 11 ejemplos según el solver.

## 6. Lo que no se revisó

- Precios de mercado de benceno, tolueno, crudo, derivados, etanol, biodiésel y catalizadores: sin fuente que se pudiera abrir.
- Correlaciones de costo contra Turton y Sinnott, salvo el indicio N1; mano de obra (COL) e indicadores financieros.
- Hidráulica de columnas y recipientes, tiempo de residencia y cinética de los reactores.
- Balance elemental (C, H, O, N) independiente del solver.
- El efecto de las PR #192, #194, #195 y #197 sobre estos números: se leyeron sus descripciones, pero todo se corrió sobre `eda2553`.

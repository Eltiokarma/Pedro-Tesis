# Auditoría de ejemplos 2026-12 — Grupo 5: química, torres de enfriamiento, soplador y expansor

## 1. Alcance, commit base y método

- **Ejemplos (11):** `soap`, `sulfuric`, `ldpe`, `acetic`, `urea`,
  `chloralkali_hcl`, `ethylene_crk` (los de `docs/ANALISIS_GRUPO5_QUIMICA.md`)
  más `cw_loop`, `cw_natural`, `blower` y `gas_expander` (sin grupo).
- **Commit base:** `eda2553` (`main`). Solo se escribió este documento: no se
  corrigió código ni ejemplos.
- **Método:** se resolvió cada ejemplo con `simulate_cli.py --economics` y se
  revisaron todas las corrientes, equipos, servicios y costos. Las entalpías,
  saturaciones y trabajos dudosos se recalcularon con CoolProp (ecuaciones de
  estado de referencia) y el equilibrio de SO₂ con los polinomios de Shomate
  del NIST WebBook. Los servicios se cotejaron contra la tabla `UTILITIES` del
  propio repositorio (`equipment_ports.py`) y las torres contra balance de
  agua, bulbo húmedo y la guía de DOE.
- **Criterio de «confirmado»:** el valor esperado sale de un balance, de un
  cálculo termodinámico reproducible, de una contradicción interna del ejemplo
  o de una fuente abierta en esta sesión. Lo que solo se apoya en literatura
  que no se pudo abrir está en §4.

**Fuentes**

| Fuente | ¿Abierta? | Uso |
|---|---|---|
| NIST Chemistry WebBook, SRD 69: SO₂ (`webbook.nist.gov/cgi/cbook.cgi?ID=C7446095&Mask=1&Units=SI`), SO₃ (`ID=C7446119`), O₂ (`ID=C7782447`); coeficientes de Shomate y ΔfH° de Chase 1998 | Sí | G5-03 |
| DOE/FEMP, *Best Management Practice #10: Cooling Tower Management*, `www.energy.gov/cmei/femp/best-management-practice-10-cooling-tower-management` (página web, sin numerar) | Sí | G5-12 y revisión de torres |
| DOE, *Improving Fan System Performance: a sourcebook for industry*, `www.energy.gov/sites/prod/files/2014/05/f16/fan_sourcebook.pdf` | Sí, por búsqueda de texto | NC-5 (sin resultado) |
| CoolProp, instalado: ecuaciones de estado de etileno, CO₂, NH₃, metanol, agua y aire, y aire húmedo | Cálculo | G5-01, 02, 05, 09, 11 a 13 |
| Código, tablas y comentarios del repositorio | Sí | Se citan archivo y línea o función |
| EPA AP-42 §8.1 (`www.epa.gov`), 40 CFR 60.82 (`law.cornell.edu`) | **No**: host rechazado por la red | Solo en §4 |
| Perry, Turton, Ullmann | **No** | No se usan como fuente |

Los fragmentos se pegan en una terminal en la raíz del repositorio. Conviene
exportar antes `QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg`; `python` es el del
entorno con CoolProp. La salida que se muestra es la obtenida.

## 2. Los 11 ejemplos

| Ejemplo | Estado del solver | Veredicto |
|---|---|---|
| `soap` | warning (Cp estimado del oleato, ya conocido) | Estequiometría y masa correctas; un mezclador estático calienta de 25 a 70 °C (G5-20) y el ISBL depende de un reactor de 30 m³ (NC-2). |
| `sulfuric` | ok | La conversión declarada supera el equilibrio a la temperatura de salida y el gas entra a 80 °C (G5-03). |
| `ldpe` | ok | El reactor exotérmico aparece consumiendo vapor (G5-01) y los equipos de 200 a 2 000 bar se cuestan como si fueran de 140 barg (G5-04). |
| `acetic` | ok | La alimentación del reactor se declara líquida cuando toda sería vapor (G5-05). Balance de masa correcto. |
| `urea` | ok | Error de entalpía en NH₃ y CO₂ supercríticos (G5-02), costo de alta presión (G5-04) y electricidad cobrada dos veces (G5-06). |
| `chloralkali_hcl` | ok | **Sin hallazgo físico ni económico confirmado**: Faraday, energía de celda, NaCl y HCl cierran. Solo una etiqueta de unidad (G5-21) y dos dudas sin fuente (NC-4, NC-6). |
| `ethylene_crk` | ok | Gas del horno cobrado dos veces (G5-07), servicio de vapor imposible (G5-09), condensador a −43 °C sin costo (G5-14) y reactor de unos 8 minutos de residencia (G5-15). |
| `cw_loop` | ok | Torre correcta en agua y energía; el intercambiador del proceso cuesta cero (G5-11) y el aire ambiente se compra (G5-17). |
| `cw_natural` | ok | Evaporación correcta, pero falta la reposición (G5-12) y la torre se dimensiona con otra carga (G5-13). |
| `blower` | ok | Trabajo, temperatura de salida y potencia correctos; queda la duda de clasificarlo y costearlo como ventilador (NC-5). |
| `gas_expander` | ok | Trabajo de compresor y turbina correcto (menos de 1 % contra CoolProp); el calor del interenfriador no se cobra (G5-08). |

**Lo que se comprobó y salió bien.** Compresión de etileno: 10,97 / 8,85 /
15,09 kW contra 11,03 / 9,03 / 16,44 kW con CoolProp. `gas_expander`: K-101
1 198,4 contra 1 191,3 kW y TB-101 491,3 contra 487,6 kW. `cw_loop`: 3,71 % de
evaporación para 25,2 °C de rango, bulbo húmedo de entrada 18,0 °C,
acercamiento 10,0 °C, humedad de salida 93,9 % y 2,62 ciclos. `cw_natural`:
2,25 % para 16 °C de rango, acercamiento 9,0 °C, humedad 80,5 % y 2,88 ciclos.
La guía de DOE dice que muchos sistemas operan entre dos y cuatro ciclos, así
que las purgas de ambas son normales. `chloralkali_hcl`: 174,5 kW de celda para
608 t/a de Cl₂, igual al consumo declarado de 1,52 GWh/a (0,6 % de diferencia).

```bash
python - 2>/dev/null <<'E'
import examples_registry as er, flowsheet_solver as fz, CoolProp.CoolProp as CP
from CoolProp.HumidAirProp import HAPropsSI as HA
P=CP.PropsSI
def W(f,m,p1,p2,n,eta,T=298.15):          # n etapas interenfriadas a T; eficiencia mecanica 0.95
    w=0
    for i in range(n):
        a=p1*(p2/p1)**(i/n); b=p1*(p2/p1)**((i+1)/n); s=P('S','T',T,'P',a*1e5,f)
        w+=(P('H','P',b*1e5,'S',s,f)-P('H','T',T,'P',a*1e5,f))/1e3/eta
    return m*w/.95
for k,f,m,L in (('ldpe','Ethylene',1e3/31536,(('K-101',1.013,12.710),('K-102',12.710,159.438),('K-103',159.438,2000))),('gas_expander','Air',1.2e5/31536,(('K-101',1.013,10.013),))):
    fs=er.load_example(k); fz.solve(fs)
    for n,a,b in L:
        B=[x for x in fs.blocks.values() if x.name==n][0]; print(k,n,'motor %.2f  CoolProp %.2f kW'%(B.duty,W(f,m,a,b,B._n_stages,B.efficiency)))
T=[s.temperature for s in fs.streams.values() if s.name=='S-aire-c'][0]+273.15
s=P('S','T',T,'P',10.013e5,'Air'); w=(P('H','T',T,'P',10.013e5,'Air')-P('H','P',2.013e5,'S',s,'Air'))/1e3*.82*.95*1.2e5/31536
print('gas_expander TB-101 motor %.1f  CoolProp %.1f kW'%(-[x.duty for x in fs.blocks.values() if x.name=='TB-101'][0],w))
for k,ai,tc,mw in (('cw_loop','S-air',28,1e5),('cw_natural','S-natural-air',27,5.6e6)):
    fs=er.load_example(k); fz.solve(fs); S={s.name:s for s in fs.streams.values()}; a,o=S[ai],S['S-humid-air']
    X=lambda s:s.composition['water']/(1-s.composition['water']); ev=o.mass_flow-a.mass_flow
    wb=HA('B','T',a.temperature+273.15,'P',101325,'W',X(a))-273.15; bd=S.get('S-blowdown') or S['S-purga']
    print(k,'evap %.2f %%  bulbo humedo %.1f C  acercamiento %.1f C  HR salida %.1f %%  ciclos %.2f'%(100*ev/mw,wb,tc-wb,100*HA('R','T',o.temperature+273.15,'P',101325,'W',X(o)),1+ev/bd.mass_flow))
E
```

Salida:

```text
ldpe K-101 motor 10.97  CoolProp 11.03 kW
ldpe K-102 motor 8.85  CoolProp 9.03 kW
ldpe K-103 motor 15.09  CoolProp 16.44 kW
gas_expander K-101 motor 1198.42  CoolProp 1191.33 kW
gas_expander TB-101 motor 491.2  CoolProp 487.6 kW
cw_loop evap 3.71 %  bulbo humedo 18.0 C  acercamiento 10.0 C  HR salida 93.9 %  ciclos 2.62
cw_natural evap 2.25 %  bulbo humedo 18.0 C  acercamiento 9.0 C  HR salida 80.5 %  ciclos 2.88
```

## 3. Hallazgos confirmados

### Gravedad alta

#### G5-01 · `ldpe` · R-101 y V-101: el reactor exotérmico consume vapor

- **Actual:** R-101 = **+32,6 kW**, servido con 631,7 t/a de vapor HP
  (17 688 USD/a antes del factor de integración). V-101 = **−59,0 kW**. La
  causa: a 250 °C el etileno de una corriente `two_phase` se evalúa como
  líquido con un Cp extrapolado muy por encima de su punto crítico (9,2 °C). Da
  2 794 kJ/kg, contra 118 kJ/kg del mismo etileno a 150 °C y 2 000 bar.
- **Esperado:** R-101 ≈ **−21 kW** (hay que enfriar) y V-101 ≈ **−6 kW**. Con el
  mismo calor de reacción del motor (−31,5 kW), calentar el etileno de 150 a
  250 °C a 2 000 bar cuesta 262 kJ/kg, no 2 677.
- **Fuente:** cálculo con CoolProp y primera ley. La ecuación del etileno vale
  hasta 3 000 bar y 450 K (177 °C); a 200–250 °C se extrapola, así que los kW
  son indicativos. El signo no depende de eso: para anular el duty, el etileno
  necesitaría un Cp medio de unos 12 kJ/kg·K entre 150 y 250 °C.
- **Ya documentado:** no. `docs/D1_ENTALPIA_RESIDUAL.md` §5 registra el +32,56
  y lo atribuye a que PR es indicativa a 2 000 bar, sin notar el signo. La nota
  del ejemplo declara la calorimetría del polímero como aproximación, no esto.

```bash
python - 2>/dev/null <<'E'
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
E
```

Salida:

```text
motor kW: R-101 32.6  V-101 -59.0
S-eth-reactor-feed 150 C  h etileno motor 118 kJ/kg
S-mix 250 C  h etileno motor 2794 kJ/kg
CoolProp h(250)-h(150) a 2000 bar: 262 kJ/kg
R-101 corregido -21.3 kW
V-101 corregido -6.1 kW
```

#### G5-02 · `urea` · R-101, E-R101 y V-101: NH₃ y CO₂ supercríticos como líquidos

- **Actual:** R-101 = **+55,0 kW** (874 t/a de vapor LP, 17 487 USD/a antes de
  integración), E-R101 = **−45,8 kW**, V-101 = **+0,8 kW**. S-rxn (185 °C,
  150 bar) está sobre el punto crítico del CO₂ (31,0 °C) y del NH₃ (132,4 °C);
  el CO₂ se evalúa como líquido a 3 208 kJ/kg sobre 25 °C.
- **Esperado:** R-101 ≈ **+14 kW**, E-R101 ≈ **−21 kW**, V-101 ≈ **+14 kW**. El
  CO₂ necesita 347 kJ/kg de 25 a 185 °C a 150 bar, unas nueve veces menos. El
  NH₃ va al revés: el motor le da 743 kJ/kg y son 1 245.
- **Fuente:** CoolProp (componentes puros; no incluye calor de mezcla ni
  carbamato) y primera ley, con las entalpías de urea y agua del motor.
- **Ya documentado:** parcial. La nota del ejemplo dice que no modela el
  carbamato y D1 menciona la urea a 150 bar entre los casos de alta presión.
  ROADMAP §8 pregunta si extender H^R al líquido; aquí la falla es previa: el
  Cp de líquido se usa por encima del punto crítico.

```bash
python - 2>/dev/null <<'E'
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
E
```

Salida:

```text
motor kW: {'R-101': 55.0, 'E-R101': -45.8, 'V-101': 0.8}
co2 h(185 C)-h(25 C): motor 3208  CoolProp 347 kJ/kg
ammonia h(185 C)-h(25 C): motor 743  CoolProp 1245 kJ/kg
corregido kW: R-101 14.4  E-R101 -21.3  V-101 13.7
```

#### G5-03 · `sulfuric` · R-101: conversión sobre el equilibrio y entrada fría

- **Actual:** conversión de SO₂ = **94,4 %** en un paso, con salida a **500 °C**
  y 1,2 bar. El gas trae 29,7 % molar de SO₂ y O₂/SO₂ = 0,497, bajo el 0,5
  estequiométrico. S-1 entra al convertidor a **80 °C**, sin precalentador.
- **Esperado:** máximo termodinámico a 500 °C y esa composición = **89,3 %**
  (NIST); el propio solver de equilibrio del repositorio da 89,5 %. Para
  sostener 94,4 % en un paso hay que salir cerca de 450 °C. La ficha de R006 en
  la base de reacciones pone «T entrada ~680 K» (407 °C), cuatro lechos con
  enfriamiento intermedio y conversión global sobre 99,7 %.
- **Fuente:** NIST WebBook (abierto) para SO₂, SO₃ y O₂, y contradicción con la
  base de reacciones del repositorio.
- **Ya documentado:** no. `_model_notes` declara la absorción y la separación,
  no esto. `AUDITORIA_HARDCODEO_2026.md` conectó R006 con conversión fija.

```bash
python - 2>/dev/null <<'E'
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
E
```

Salida:

```text
S-1 80 C, SO2 29.7 % mol, O2/SO2 0.497
conversion 94.4 % a 500 C
equilibrio NIST: {450: 94.4, 500: 89.3} %
equilibrio del repo a 500 C: 89.5 %
['Industrial: 4 lechos catalíticos V2O5/K2SO4 con enfriamiento entre etapas, T entrada ~680 K, T salida ~880 K.']
```

#### G5-04 · `ldpe` y `urea` · el factor de presión se congela en 140 barg

- **Actual:** todo recipiente, reactor o intercambiador sobre 140 barg recibe
  **FP = 1,492**, igual a 150 que a 2 000 bar, sin aviso. CBM: `ldpe` R-101
  (autoclave a 2 000 bar) 224 129 USD, V-101 (200 bar) 148 786 USD; `urea` R-101
  (150 bar) 343 611 USD.
- **Esperado:** el propio `equipment_costs._fp_vessel_pressure` (Forma 2, para
  recipientes) da **FP = 27** para `urea` R-101 y **41** para `ldpe` V-101 con
  L/D = 3. El CBM pasaría a unos **4,8 M USD** y **2,3 M USD**. Nunca se llama,
  porque `bare_module_cost` no pasa el diámetro y cae a los coeficientes de
  intercambiadores. A 2 000 bar esa función devuelve `None` («fuera de rango
  físico»), así que `ldpe` R-101 **no tiene costo válido**.
- **Fuente:** contradicción interna (docstring y función del repositorio, que
  atribuye la fórmula a Turton; el libro no se abrió). L/D = 3 es un supuesto
  de esta auditoría.
- **Ya documentado:** no. El PR #192 trata el tamaño S fuera de rango, no la
  presión.

```bash
python - 2>/dev/null <<'E'
import math, examples_registry as er, equipment_costs as ec
print('FP usado:',{p:round(ec.bare_module_factor('Reactor — autoclave',p)[2],3) for p in (141.013,150,200,2000)})
for k,n,P in (('urea','R-101',150),('ldpe','V-101',200),('ldpe','R-101',2000)):
    b=[b for b in er.load_example(k).blocks.values() if b.name==n][0]
    D=(4*b.S/math.pi/3)**(1/3); mat='SS304' if k=='urea' else 'CS'
    cp=ec.purchased_cost(b.eq_type,b.S,year_target=2024)['Cp_target']
    f2=ec._fp_vessel_pressure(P-1.01325,D)
    now=cp*ec.bare_module_factor(b.eq_type,P,mat)[0]
    print(k,n,'%d bar V=%g m3 D=%.2f m CBM %.0f'%(P,b.S,D,now),'FP Forma 2 =',f2 and round(f2,1),
          'CBM =',f2 and round(cp*ec.bare_module_factor(b.eq_type,P,mat,D_m=D)[0]))
E
```

Salida:

```text
FP usado: {141.013: 1.492, 150: 1.492, 200: 1.492, 2000: 1.492}
urea R-101 150 bar V=12 m3 D=1.72 m CBM 343611 FP Forma 2 = 27.4 CBM = 4832999
ldpe V-101 200 bar V=15 m3 D=1.85 m CBM 148786 FP Forma 2 = 40.8 CBM = 2292160
ldpe R-101 2000 bar V=5 m3 D=1.29 m CBM 224129 FP Forma 2 = None CBM = None
```

#### G5-05 · `acetic` · S-2: «líquido» que sería todo vapor

- **Actual:** S-2 (180 °C, 35 bar, 49,8 % molar de CO y 50,2 % de metanol) está
  declarada **liquid**. S-1, su entrada a E-101, está a la misma presión y a
  111 °C como `two_phase`: calentar la haría condensar. E-101 = 12,2 kW.
- **Esperado:** fase **gas**. La presión de saturación del metanol a 180 °C es
  27,2 bar y su presión parcial sería 17,6 bar aun con todo evaporado. Llevar
  el metanol a ese estado pide **26 kW más** que los contados entre M-101 y
  E-101. La alternativa real es alimentar metanol líquido y CO por separado.
- **Fuente:** CoolProp (metanol) y Dalton con gas ideal.
- **Ya documentado:** no. El auditor solo emite `info`: «verificación de fase no
  confiable (T fuera del rango Antoine…)». No está en la tabla de
  `D3_EJEMPLOS_WARNING.md` ni en el PR #197.

```bash
python - 2>/dev/null <<'E'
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
E
```

Salida:

```text
S-1 111.3 C 35.0 bar two_phase
S-2 180 C 35.0 bar liquid
y metanol 0.502  p parcial 17.6 bar  Psat(180 C) 27.2 bar
h metanol: motor 503, vapor 1336 kJ/kg -> faltan 26.4 kW
E-101 motor 12.2 kW
```

### Gravedad media

#### G5-06 · `urea` · electricidad de compresores cobrada dos veces

- **Actual:** 480 000 kWh/a en `opex_extras` («Energía eléctrica
  (compresores)», 38 400 USD/a) **más** 186 445 kWh/a calculados por el solver.
- **Esperado:** solo los **186 445 kWh/a** (14 916 USD/a). El extra pesa el
  57 % del costo de servicios del ejemplo (67 670 USD/a).
- **Reproducir:** el fragmento de G5-07 cubre ambos.
- **Fuente:** contradicción interna. **Ya documentado:** no para `urea`; el
  mismo patrón está en `docs/fix_utility_autoselect_2026-05.md` (HNO₃) y en el
  PR #194 (`rankine`, `industrial`).

#### G5-07 · `ethylene_crk` · gas del horno F-101 cobrado dos veces

- **Actual:** 240 t/a en `opex_extras` («Gas natural (horno F-101)», 180 USD/t,
  43 200 USD/a) **más** el gas del solver para el mismo F-101. El mismo gas
  tiene dos precios: 180 y 300 USD/t.
- **Esperado:** F-101 (34,7 kW) necesita **25,7 t/a** con el PCI y la eficiencia
  del repositorio; el extra declara 9,3 veces más y pesa el 81 % del costo de
  servicios (53 145 USD/a).
- **Fuente:** balance de energía del horno. **Ya documentado:** no.

```bash
python - 2>/dev/null <<'E'
import json, simulate_engine as se
for k in ('urea','ethylene_crk'):
    d=json.load(open(f'data/examples/{k}.json')); r=se.simulate(d,run_economics=True)
    print(k,'CUT %.0f USD/a'%r['economics']['opex_usd_yr']['cut'])
    for e in d['opex_extras']:
        if e['stream']=='Utilities': print('  extra  ',e['name'],e['flowrate'],e['units'],'x',e['price_usd_per_unit'],'=',e['flowrate']*e['price_usd_per_unit'])
    for u in r['costing']['utilities']:
        if 'lectr' in u['name'] or 'Fuel' in u['name']: print('  solver ',u['name'],round(u['flowrate'],1),u['units'],'x',u['price_usd_per_unit'])
    for u in r['costing']['utilities_summary']:
        if u[0]=='F-101': print('  F-101 solo:',round(u[3],1),u[2])
E
```

Salida:

```text
urea CUT 67670 USD/a
  extra   Energía eléctrica (compresores) 480000.0 tm x 0.08 = 38400.0
  solver  Electricity (PFD-util) 186445.1 kWh x 0.08
ethylene_crk CUT 53145 USD/a
  extra   Gas natural (horno F-101) 240.0 tm x 180.0 = 43200.0
  solver  Fuel gas (natural) (PFD-util, HI×0.40) 38.1 tm x 300.0
  solver  Electricity (PFD-util) 142423.0 kWh x 0.08
  F-101 solo: 25.7 tm
```

#### G5-08 · `gas_expander`, `ldpe`, `acetic`, `ethylene_crk` · interenfriador sin servicio

- **Actual:** los compresores de relación mayor que 4 se calculan en etapas con
  interenfriamiento, y el calor retirado (`_q_intercool_kW`) no aparece como
  servicio ni como costo. En `gas_expander` K-101 son **571,5 kW**.
- **Esperado:** con la tabla del repositorio, **286 094 t/a** de agua de
  enfriamiento, 85 828 USD/a (34 331 con el factor 0,4). En los otros: `ldpe`
  16,6 kW, `acetic` 9,1 kW y `ethylene_crk` 5,5 kW.
- **Fuente:** primera ley y `equipment_ports.UTILITIES`. **Ya documentado:**
  `AUDITORIA_MOTOR_2026-11.md` explica el cierre y lo muestra como diagnóstico;
  no dice que quede sin cobrar.

```bash
python - 2>/dev/null <<'E'
import examples_registry as er, flowsheet_solver as fz, equipment_ports as ep, flowsheet_export as fx
for k in ('gas_expander','ldpe','acetic','ethylene_crk'):
    fs=er.load_example(k); fz.solve(fs); rows,summ=fx.compute_utilities_from_duties(fs)
    q=sum(getattr(b,'_q_intercool_kW',0) or 0 for b in fs.blocks.values())
    t=ep.utility_consumption('cooling_water',q)
    comp=[b.name for b in fs.blocks.values() if (getattr(b,'_q_intercool_kW',0) or 0)>0]
    print(k,'%.1f kW -> %.0f t/a, %.0f USD/a'%(q,t,t*.3),'| servicios de',comp,':',sorted({u[1] for u in summ if u[0] in comp}))
E
```

Salida:

```text
gas_expander 571.5 kW -> 286094 t/a, 85828 USD/a | servicios de ['K-101'] : ['electricity']
ldpe 16.6 kW -> 8330 t/a, 2499 USD/a | servicios de ['K-101', 'K-102', 'K-103'] : ['electricity']
acetic 9.1 kW -> 4571 t/a, 1371 USD/a | servicios de ['K-101'] : ['electricity']
ethylene_crk 5.5 kW -> 2736 t/a, 821 USD/a | servicios de ['K-101'] : ['electricity']
```

#### G5-09 · `ethylene_crk` E-101 y `urea` R-101 · vapor más frío que el proceso

- **Actual:** E-101 calienta etano de 68 a **400 °C** con vapor HP de 40 barg;
  R-101 de `urea` se mantiene a **185 °C** con vapor LP de 5 barg.
- **Esperado:** un servicio más caliente que la salida. Esos vapores condensan a
  **251,8 °C** y **158,9 °C**; el modelo solo usa su calor latente
  (`steam_utilities.py`). La causa es que `autoselect_heat_source` decide con la
  temperatura media del bloque (234 °C y 105 °C), no con la de salida.
- **Fuente:** segunda ley y saturación del agua (CoolProp). **Ya documentado:**
  no; el PR #194 corrige generadores de vapor, no este caso.

```bash
python - 2>/dev/null <<'E'
import examples_registry as er, flowsheet_solver as fz, flowsheet_export as fx, equipment_ports as ep, CoolProp.CoolProp as CP
for k,n in (('ethylene_crk','E-101'),('urea','R-101')):
    fs=er.load_example(k); fz.solve(fs); b=[b for b in fs.blocks.values() if b.name==n][0]
    u=[s[1] for s in fx.compute_utilities_from_duties(fs)[1] if s[0]==n][0]
    T=max(s.temperature for s in fs.streams.values() if s.src==b.id)
    print(k,n,u,'Tsat %.1f C'%(CP.PropsSI('T','P',(ep.UTILITIES[u]['p_bar_g']+1.01325)*1e5,'Q',1,'Water')-273.15),
          '| salida %.0f C | T media usada %.0f C'%(T,fx.block_avg_temperature(fs,b.id)))
E
```

Salida:

```text
ethylene_crk E-101 steam_HP Tsat 251.8 C | salida 400 C | T media usada 234 C
urea R-101 steam_LP Tsat 158.9 C | salida 185 C | T media usada 105 C
```

#### G5-10 · `urea` y `ldpe` · enfriar a 25 °C con agua de 30 °C

- **Actual:** E-CO2-1 a E-CO2-4 (`urea`) y E-COMP-1 y E-COMP-2 (`ldpe`) sacan el
  gas a **25 °C** con `cooling_water`.
- **Esperado:** no menos de **30 °C más un acercamiento**: la tabla `UTILITIES`
  fija el suministro en 30 °C. En E-CO2-4 esto decide el estado: el ejemplo
  declara líquida S-CO2-hp-liquid, y sobre 31,0 °C (punto crítico del CO₂) esa
  fase deja de existir: haría falta agua más fría o refrigeración.
- **Fuente:** segunda ley con el suministro declarado en `equipment_ports.py`.
  **Ya documentado:** no.

```bash
python - 2>/dev/null <<'E'
import examples_registry as er, flowsheet_solver as fz, flowsheet_export as fx, equipment_ports as ep
print('suministro de agua:',ep.UTILITIES['cooling_water']['T_range'][0],'C')
for k in ('soap','sulfuric','ldpe','acetic','urea','chloralkali_hcl','ethylene_crk'):
    fs=er.load_example(k); fz.solve(fs); u={s[0]:s[1] for s in fx.compute_utilities_from_duties(fs)[1]}
    for b in fs.blocks.values():
        T=[s.temperature for s in fs.streams.values() if s.src==b.id]
        if u.get(b.name)=='cooling_water' and min(T)<30: print(k,b.name,'sale a',min(T),'C  Q=%.1f kW'%b.duty)
E
```

Salida:

```text
suministro de agua: 30 C
ldpe E-COMP-1 sale a 25 C  Q=-5.7 kW
ldpe E-COMP-2 sale a 25 C  Q=-10.5 kW
urea E-CO2-1 sale a 25 C  Q=-4.5 kW
urea E-CO2-2 sale a 25 C  Q=-4.7 kW
urea E-CO2-3 sale a 25 C  Q=-5.7 kW
urea E-CO2-4 sale a 25 C  Q=-10.0 kW
```

#### G5-11 · `cw_loop` · E-101 tiene área cero y costo cero

- **Actual:** E-101, el único intercambiador del ejemplo, sale con **S = 0 m²**
  y **CBM = 0 USD**, sin aviso. Transfiere 333 kW de aceite a agua. El duty
  neto se fija en 0 por ser proceso-proceso y `size_heat_exchanger` devuelve
  `None` antes de calcular el lado caliente.
- **Esperado:** unos **16 m²** (U = 500 W/m²·K que elige el propio sizer, LMTD
  47,3 °C, F = 0,87) y del orden de 0,12 M USD; el ISBL (630 336 USD) subiría
  cerca de 19 %.
- **Fuente:** balance de energía del agua y el sizer del repositorio.
- **Ya documentado:** no para este equipo. `BUGS_ENCONTRADOS_EJEMPLOS.md` y
  `AUDITORIA_SIZING_Y_PRESION.md` corrigieron otros casos de «S = 0 → costo
  nulo»; este quedó fuera.

```bash
python - 2>/dev/null <<'E'
import examples_registry as er, flowsheet_solver as fz, equipment_sizing as es, equipment_costs as ec, CoolProp.CoolProp as CP
fs=er.load_example('cw_loop'); fz.solve(fs); b=[b for b in fs.blocks.values() if b.name=='E-101'][0]
import json, simulate_engine as se
c=se.simulate(json.load(open('data/examples/cw_loop.json')),run_economics=True)['costing']
print('motor: duty =',b.duty,'S y CBM =',[(e['Size S'],e['CBM USD (2024)']) for e in c['equipment'] if e['Tag']=='E-101'],'ISBL %.0f'%c['isbl_usd'])
S={s.name:s for s in fs.streams.values()}; h=lambda s:CP.PropsSI('H','T',s.temperature+273.15,'P',s.pressure_bar*1e5,'Water')/1e3
q=1e5/31536*(h(S['S-cwwarm'])-h(S['S-cw-p'])); print('calor al agua %.1f kW'%q)
b.duty=q; A,d=es.size_heat_exchanger(b,fs); print('A = %.1f m2'%A,'U',d['U_used'],'LMTD %.1f F %.2f'%(d['dTlm'],d['F']))
print('CBM = %.0f USD'%ec.bare_module_cost(b.eq_type,A,year_target=2024)['CBM'])
E
```

Salida:

```text
motor: duty = 0 S y CBM = [(0.0, 0.0)] ISBL 630336
calor al agua 333.4 kW
A = 16.2 m2 U 500 LMTD 47.3 F 0.87
CBM = 122474 USD
```

#### G5-12 · `cw_natural` · la torre no recibe reposición

- **Actual:** entran 5 600 000 t/a de retorno y salen **5 406 559 t/a** de agua
  fría. Se pierden 126 241 t/a por evaporación y 67 200 t/a por purga, y no hay
  corriente de reposición. La red recibe menos agua de la que devuelve.
- **Esperado:** reposición = evaporación + purga + arrastre =
  **193 441 t/a** como mínimo (3,5 % de la circulación). `cw_loop` sí la tiene.
- **Fuente:** balance de agua y DOE/FEMP BMP #10 (abierta): «Make-Up =
  Evaporation + Blowdown + Drift».
- **Reproducir:** el fragmento de G5-13 cubre ambos.
- **Consecuencia económica:** todas las corrientes tienen precio 0 (ingreso 0) y
  además se compran 426 596 t/a de agua de enfriamiento externa en una planta
  cuya función es producirla. El NPV de −18,4 M USD no significa nada.
- **Ya documentado:** `AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md` lista los
  5 406 658 t/a y declara los servicios externos; no señala el faltante.

#### G5-13 · `cw_natural` · CT-301 dimensionada con otra carga

- **Actual:** CT-301 con S = **10 MW**, el mínimo de la correlación.
- **Esperado:** **11,9 MW**, el calor que pierde el agua entre 43 y 27 °C. El
  sizer suma los usuarios que compran agua externa (E-301 a E-303, 2,1 MW) y
  recorta al mínimo. El CBM pasaría de 4,53 a 5,13 M USD (+13 %).
- **Fuente:** balance de energía (CoolProp). **Ya documentado:** el PR #192 toca
  el recorte de SP-301 en este ejemplo, no la carga de la torre.

```bash
python - 2>/dev/null <<'E'
import examples_registry as er, flowsheet_solver as fz, equipment_costs as ec, CoolProp.CoolProp as CP
fs=er.load_example('cw_natural'); fz.solve(fs); S={s.name:s for s in fs.streams.values()}
ct=[b for b in fs.blocks.values() if b.name=='CT-301'][0]
print('entradas a CT-301:',[(s.name,round(s.mass_flow)) for s in fs.streams.values() if s.dst==ct.id])
ev=S['S-humid-air'].mass_flow-S['S-natural-air'].mass_flow; pu=S['S-purga'].mass_flow
print('agua fria %.0f  evaporacion %.0f  purga %.0f  reposicion faltante %.0f t/a'%(S['S-fria'].mass_flow,ev,pu,ev+pu))
h=lambda t:CP.PropsSI('H','T',t+273.15,'P',1.1e5,'Water')/1e3
q=5.6e6/31536*(h(43)-h(27))/1e3; c=lambda s:ec.bare_module_cost(ct.eq_type,s,year_target=2024)['CBM']
print('S motor %g MW, carga %.2f MW; CBM %.0f -> %.0f USD'%(ct.S,q,c(ct.S),c(q)))
E
```

Salida:

```text
entradas a CT-301: [('S-retorno-p', 5600000), ('S-natural-air', 8000000)]
agua fria 5406559  evaporacion 126241  purga 67200  reposicion faltante 193441 t/a
S motor 10 MW, carga 11.87 MW; CBM 4531333 -> 5134825 USD
```

#### G5-14 · `ethylene_crk` · T-101: condensador a −43 °C sin refrigeración

- **Actual:** el solver calcula Q_cond = **−14,1 kW** con el tope a **−42,7 °C**,
  pero el único servicio cobrado a T-101 es vapor LP para el rehervidor.
- **Esperado:** refrigeración. Con la tabla del repositorio (200 kJ/kg,
  8 USD/t), **2 226 t/a y 17 812 USD/a** (7 125 con el factor 0,4), contra
  1 159 USD/a de vapor. `acetic` T-101 tampoco cobra su condensador (−10,3 kW,
  unos 1 550 USD/a de agua).
- **Fuente:** resultado del propio solver y `UTILITIES['refrigeration']`.
- **Ya documentado:** no. `AUDITORIA_HARDCODEO_2026.md` separó Q_reb y Q_cond
  para el balance, no para el cobro. El valor de Q_cond cambiará con D3.1 (el
  R_min de Underwood de este ejemplo ya se sabe errado).

```bash
python - 2>/dev/null <<'E'
import examples_registry as er, flowsheet_solver as fz, flowsheet_export as fx, equipment_ports as ep
for k in ('ethylene_crk','acetic'):
    fs=er.load_example(k); fz.solve(fs); b=[b for b in fs.blocks.values() if b.name=='T-101'][0]
    T=min(s.temperature for s in fs.streams.values() if s.src==b.id); u='refrigeration' if T<30 else 'cooling_water'
    c=ep.utility_consumption(u,b._Q_cond_kW)
    print(k,'Qreb %.1f Qcond %.1f kW, tope %.1f C'%(b._Q_reb_kW,b._Q_cond_kW,T),'| cobrado:',[(s[1],round(s[4])) for s in fx.compute_utilities_from_duties(fs)[1] if s[0]=='T-101'],
          '| falta: %s %.0f t/a, %.0f USD/a'%(u,c,c*ep.UTILITIES[u]['price']))
E
```

Salida:

```text
ethylene_crk Qreb 3.6 Qcond -14.1 kW, tope -42.7 C | cobrado: [('steam_LP', 1159)] | falta: refrigeration 2226 t/a, 17812 USD/a
acetic Qreb 2.2 Qcond -10.3 kW, tope 65.0 C | cobrado: [('steam_MP', 910)] | falta: cooling_water 5161 t/a, 1548 USD/a
```

#### G5-15 · `ethylene_crk` · R-101: unos 8 minutos de residencia

- **Actual:** R-101 tiene S = **35 m³** (fijado) para 1 000 t/a a 827 °C y 2 bar:
  unos **480 s** de residencia.
- **Esperado:** menos de **1 s**, según la ficha de R011 en la base de
  reacciones del repositorio («residence time <1 s»). Serían unos 0,07 m³: el
  reactor está sobredimensionado al menos 480 veces. La misma ficha pide vapor
  de dilución (0,3–0,4), que el ejemplo no tiene.
- **Fuente:** contradicción interna y gas ideal. **Ya documentado:** no.

```bash
python - 2>/dev/null <<'E'
import examples_registry as er, flowsheet_solver as fz, reactions_db as rdb
fs=er.load_example('ethylene_crk'); fz.solve(fs); s=[s for s in fs.streams.values() if s.name=='S-cracked'][0]
b=[b for b in fs.blocks.values() if b.name=='R-101'][0]; M={'ethane':30.069,'ethylene':28.053,'hydrogen':2.016}
n=s.mass_flow/31536*1000*sum(x/M[c] for c,x in s.composition.items()); v=n*8.314462*(s.temperature+273.15)/(s.pressure_bar*1e5)
print('%.4f m3/s a la salida; V = %g m3 -> %.0f s'%(v,b.S,b.S/v)); c=rdb.get('R011').comments; i=c.find('diluido'); print(c[i:i+70])
E
```

Salida:

```text
0.0728 m3/s a la salida; V = 35 m3 -> 481 s
diluido con vapor (steam/HC ratio ~0.3-0.4), residence time <1 s. Conv
```

#### G5-16 · `ethylene_crk` · el calor recuperado se cuenta dos veces

- **Actual:** E-102 exporta como vapor MP todo su calor (62,7 kW, crédito de
  20 985 USD/a) y, a la vez, el factor HI = 0,40 borra el 60 % de los servicios
  calientes, incluido el gas de F-101 y R-101 a 700–827 °C.
- **Esperado:** ese 60 % son **95,8 kW** y, tras la exportación, quedan
  **32,8 kW** disponibles, todos bajo 200 °C. No pueden sustituir gas de horno:
  F-101 y R-101 necesitan **95,3 t/a** y se cobran 38,1 (faltan 17 158 USD/a).
- **Fuente:** primera ley sobre el propio ejemplo. **Ya documentado:** el 0,4
  está declarado como supuesto en `econ_defaults.py`; el choque con la
  exportación en este ejemplo, no. Se compensa en parte con G5-07.

```bash
python - 2>/dev/null <<'E'
import examples_registry as er, flowsheet_solver as fz, flowsheet_export as fx
fs=er.load_example('ethylene_crk'); fz.solve(fs); r,s=fx.compute_utilities_from_duties(fs)
B={b.name:b for b in fs.blocks.values()}; u={x[0]:x for x in s}
hot=sum(B[n].duty for n in ('E-101','F-101','R-101','T-101')); exp=-B['E-102'].duty
cold=-B['E-102T'].duty-B['E-103'].duty+B['K-101']._q_intercool_kW
print('demanda caliente %.1f kW; HI 0.40 borra %.1f; exportado %.1f; queda %.1f kW'%(hot,.6*hot,exp,cold))
f=u['F-101'][3]+u['R-101'][3]; print('fuel gas requerido %.1f t/a, cobrado %.1f, diferencia %.0f USD/a'%(f,.4*f,.6*f*300))
E
```

Salida:

```text
demanda caliente 159.7 kW; HI 0.40 borra 95.8; exportado 62.7; queda 32.8 kW
fuel gas requerido 95.3 t/a, cobrado 38.1, diferencia 17158 USD/a
```

#### G5-17 · `cw_loop` · el aire ambiente se compra a 1 USD/t

- **Actual:** S-air (200 000 t/a de aire atmosférico) tiene precio 1 USD/t:
  **200 000 USD/a**, la mitad del margen del aceite (400 000 USD/a).
- **Esperado:** **0 USD/a**: el aire lo mueve FN-101, cuya electricidad ya se
  cobra (1 251 USD/a). `cw_natural`, `sulfuric`, `blower` y `gas_expander`
  valoran el aire en 0.
- **Fuente:** contradicción interna. **Ya documentado:** no;
  `ANALISIS_GRUPO5_QUIMICA.md` dice de `sulfuric` que el aire sin precio es lo
  correcto.

```bash
python - 2>/dev/null <<'E'
import examples_registry as er
for k in ('cw_loop','cw_natural','sulfuric','blower','gas_expander'):
    for s in er.load_example(k).streams.values():
        if s.src==0 and 'nitrogen' in (s.composition or {}): print(k,s.name,s.mass_flow,'t/a x',s.price_usd_per_tm,'=',s.mass_flow*s.price_usd_per_tm,'USD/a')
E
```

Salida:

```text
cw_loop S-air 200000 t/a x 1.0 = 200000.0 USD/a
cw_natural S-natural-air 8000000 t/a x 0.0 = 0.0 USD/a
sulfuric S-aire 1065 t/a x 0.0 = 0.0 USD/a
blower S-air 120000 t/a x 0 = 0 USD/a
gas_expander S-aire 120000.0 t/a x 0.0 = 0.0 USD/a
```

#### G5-18 · `ldpe`, `acetic`, `urea` y `ethylene_crk` · máquinas costeadas a decenas de veces su potencia

- **Actual:** S queda fijado, o recortado al mínimo de la correlación, muy por
  encima de la potencia calculada. El peor es F-101 de `ethylene_crk`:
  **4 000 kW** fijados para **34,7 kW** (115 veces), 3,15 M USD y 49 % del ISBL.
  Los cuatro compresores de `urea` suman 3,47 M USD (55 % del ISBL) para 17 kW.
- **Esperado:** S del orden de la potencia calculada, o declarar que el ISBL es
  una cota superior y no compararlo con el margen de 1 000 t/a. El costo
  correcto a esa escala queda fuera de las correlaciones (sin valor propuesto).
- **Fuente:** contradicción entre S y duty de cada equipo.
- **Ya documentado:** en parte. El PR #192 avisa los S que calcula el sizer y
  deja a propósito los fijados; `ANALISIS_GRUPO5_QUIMICA.md` atribuye la
  inviabilidad a la escala sin cuantificar esto.

```bash
python - 2>/dev/null <<'E'
import json, simulate_engine as se
for k in ('ldpe','acetic','urea','ethylene_crk'):
    d=json.load(open(f'data/examples/{k}.json')); r=se.simulate(d,run_economics=True)
    lk={b['name']:b['S_locked'] for b in d['blocks'].values()}; tot=r['costing']['isbl_usd']; ac=0
    for e in r['costing']['equipment']:
        if e['Unit']=='kW' and e['Duty [kW]']>0 and e['Size S']>10*e['Duty [kW]'] and e['CBM USD (2024)']>5e5:
            ac+=e['CBM USD (2024)']; print(k,e['Tag'],'S=%g kW'%e['Size S'],'fijado' if lk[e['Tag']] else 'minimo','duty %.1f kW'%e['Duty [kW]'],'CBM %.0f'%e['CBM USD (2024)'])
    if ac: print('   -> %.0f %% del ISBL de %.0f'%(100*ac/tot,tot))
E
```

Salida:

```text
ldpe K-101 S=450 kW fijado duty 11.0 kW CBM 814126
ldpe K-102 S=450 kW minimo duty 8.9 kW CBM 814126
ldpe K-103 S=450 kW minimo duty 15.1 kW CBM 814126
   -> 56 % del ISBL de 4361120
acetic K-101 S=450 kW fijado duty 14.3 kW CBM 814126
   -> 28 % del ISBL de 2926338
urea K-101 S=600 kW fijado duty 4.6 kW CBM 1025575
urea K-102 S=450 kW minimo duty 4.6 kW CBM 814126
urea K-103 S=450 kW minimo duty 4.3 kW CBM 814126
urea K-104 S=450 kW minimo duty 3.5 kW CBM 814126
   -> 55 % del ISBL de 6311900
ethylene_crk F-101 S=4000 kW fijado duty 34.7 kW CBM 3145813
ethylene_crk K-101 S=600 kW fijado duty 11.2 kW CBM 1025575
   -> 64 % del ISBL de 6481021
```

### Gravedad baja

#### G5-19 · `ethylene_crk` · E-103 es aeroenfriador y consume agua

- **Actual:** `Heat exch. — air cooler` con 2 795 t/a de `cooling_water`
  (838 USD/a). **Esperado:** 0 t/a de agua y la electricidad de su ventilador
  (potencia no calculada). **Fuente:** contradicción entre tipo de equipo y
  servicio. **Ya documentado:** no. Es el mismo `autoselect_heat_source` de
  G5-09, que no mira el tipo de enfriador.

#### G5-20 · `soap` y `acetic` · M-101: mezcladores estáticos que calientan

- **Actual:** S-mix de `soap` está fijada a 70 °C con entradas a 25 °C, y S-1 de
  `acetic` a 111 °C. Los M-101 toman **4,1** y **8,9 kW** de vapor LP.
  **Esperado:** duty ≈ 0: un mezclador estático no tiene superficie de
  calentamiento; falta un calentador en `soap`. **Fuente:** primera ley y tipo
  de equipo. **Ya documentado:** la categoría `W-MIXER-DUTY` está en
  `AUDITORIA_HARDCODEO_2026.md`; estos dos casos no se listan como pendientes.

#### G5-21 · `urea` y `chloralkali_hcl` · la electricidad se declara en toneladas

- **Actual:** los extras eléctricos traen `units: "tm"` (480 000 y 1 520 000
  «tm»). **Esperado:** `kWh`; el importe es correcto porque el precio es
  0,08 USD/kWh. **Fuente:** nombre y precio del propio renglón. **Ya
  documentado:** no.

#### G5-22 · `urea` · 400 t/a de NH₃ sin reciclar a `Ambient`

- **Actual:** 0,945 t de NH₃ por t de urea; S-purga lleva 400 t/a de NH₃
  (140 000 USD/a a su precio de compra) y 517 t/a de CO₂ a un bloque `Ambient`.
  **Esperado:** el mínimo estequiométrico es 0,567 t/t; una planta con reciclo
  se acerca a él. **Fuente:** estequiometría. **Ya documentado:** sí, la falta
  de reciclo se declara en `_model_notes`; la magnitud y el destino, no.

```bash
python - 2>/dev/null <<'E'
import json, simulate_engine as se
R={k:se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True) for k in ('ethylene_crk','soap','acetic','urea')}
print('G5-19',[b['eq_type'] for b in R['ethylene_crk']['blocks'] if b['name']=='E-103'],[u for u in R['ethylene_crk']['costing']['utilities_summary'] if u[0]=='E-103'])
for k in ('soap','acetic'): print('G5-20',k,[(b['eq_type'],round(b['duty_kW'],1)) for b in R[k]['blocks'] if b['name']=='M-101'],[u[1] for u in R[k]['costing']['utilities_summary'] if u[0]=='M-101'])
for k in ('urea','chloralkali_hcl'): print('G5-21',k,[(e['name'],e['units'],e['price_usd_per_unit']) for e in json.load(open(f'data/examples/{k}.json'))['opex_extras'] if 'ctrica' in e['name']])
S={s['name']:s for s in R['urea']['streams']}; p=S['S-purga']; n=p['mass_flow']*p['composition']['ammonia']
print('G5-22 NH3 purgado %.0f t/a (%.0f USD/a); %.3f t NH3/t urea; minimo %.3f'%(n,n*350,1000/S['S-urea']['mass_flow'],2*17.031/60.056))
E
```

Salida:

```text
G5-19 ['Heat exch. — air cooler'] [['E-103', 'cooling_water', 'tm', 2794.9254532211644, 838.4776359663493]]
G5-20 soap [('Mixer — static', 4.1)] ['steam_LP']
G5-20 acetic [('Mixer — static', 8.9)] ['steam_LP']
G5-21 urea [('Energía eléctrica (compresores)', 'tm', 0.08)]
G5-21 chloralkali_hcl [('Energía eléctrica celda (2.5 kWh/kg Cl₂)', 'tm', 0.08)]
G5-22 NH3 purgado 400 t/a (140016 USD/a); 0.945 t NH3/t urea; minimo 0.567
```

#### G5-23 · `docs/ANALISIS_GRUPO5_QUIMICA.md` ya no describe los ejemplos

- **Actual (documento, julio) contra hoy:** `soap` pasó de «VIABLE marginal»,
  +50 000 USD e ISBL 1,39 M a **NPV −741 805 USD** e ISBL 2,13 M; `ldpe` de ISBL
  2,45 M a 4,36 M; `urea` de 5,13 M a 6,31 M. **Esperado:** que la tabla y la
  frase «`soap` → VIABLE» digan que son históricas. **Fuente:** corrida actual.

```bash
python - 2>/dev/null <<'E'
import json, simulate_engine as se
for k in ('soap','sulfuric','ldpe','acetic','urea','chloralkali_hcl','ethylene_crk'):
    r=se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True); e=r['economics']
    print('%-16s ISBL %.2f M  NPV %.0f  %s'%(k,r['costing']['isbl_usd']/1e6,e['NPV_usd'],e['veredicto']))
E
```

Salida:

```text
soap             ISBL 2.13 M  NPV -741805  INVIABLE
sulfuric         ISBL 0.98 M  NPV -8022348  INVIABLE
ldpe             ISBL 4.36 M  NPV -14071637  INVIABLE
acetic           ISBL 2.93 M  NPV -9551348  INVIABLE
urea             ISBL 6.31 M  NPV -16635042  INVIABLE
chloralkali_hcl  ISBL 6.69 M  NPV -11932037  INVIABLE
ethylene_crk     ISBL 6.48 M  NPV -17357515  INVIABLE
```

## 4. No confirmados

El dato actual es real y sale de la corrida; lo que falta es una fuente abierta
para el valor esperado.

| ID | Ejemplo y equipo | Valor actual | Duda | Qué falta |
|---|---|---|---|---|
| NC-1 | `sulfuric` S-vent | 56,2 t/a de SO₂ a `Ambient`: 38,9 kg por t de H₂SO₄ | Probable incumplimiento de cualquier límite de emisión; falta doble absorción o lavado, y su costo. | Abrir 40 CFR 60.82 o AP-42 §8.1 (hosts bloqueados). |
| NC-2 | `soap` R-101 | 30 m³ de níquel para 1 271 t/a: unas 200 h de residencia; 1,88 M USD, 89 % del ISBL | Parece sobredimensionado; decide si el ejemplo es viable. | Tiempo de saponificación con fuente. |
| NC-3 | `soap` S-glycerin; `ethylene_crk` S-etileno | Glicerina con 57 % de agua a 800 USD/t (191 740 USD/a); «etileno» con 81 % en masa y 46 % molar de H₂ a 950 USD/t | Se cobran como producto puro. | Precio con fuente de glicerina cruda y del gas sin purificar. |
| NC-4 | `ethylene_crk` R-101 (827 °C), `sulfuric` R-101 (500 °C), `acetic` R-101 (185 °C, promotor yoduro); `chloralkali_hcl` R-201 | Acero al carbono (CS) en los tres primeros; titanio a 400 °C con Cl₂ y HCl en el último | Material probablemente no apto; el costo sería mayor. | Norma o guía de corrosión abierta (ASME II-D, NACE o fabricante). |
| NC-5 | `blower` FN-101 | `Fan — centrifugal radial` con relación de presión 1,148 (0,15 bar) y FP = 1; en `Fans / blowers`, FP vale 1 siempre bajo 1 barg | Podría ser soplador y no ventilador, con otro costo. | Límite ventilador/soplador y la tabla de FP del libro. En la guía de ventiladores de DOE, revisada por búsqueda de texto, no se halló ese límite. |
| NC-6 | `chloralkali_hcl` TK-104 | 200 m³ de titanio para Cl₂ gas húmedo: 4,23 M USD, 63 % del ISBL | Almacenar gas sin secar ni licuar no parece práctica normal. | Práctica de almacenamiento con fuente. |
| NC-7 | `acetic`, `opex_extras` | «Catalizador Rh» a 40 000 USD/t en un ejemplo titulado Cativa | El precio parece bajo por órdenes de magnitud para rodio, y Cativa se asocia a iridio. | Precio del metal y patente o artículo del proceso. |
| NC-8 | `ethylene_crk` R-101 | Selectividad a etileno de 100 %: sin CH₄, C₃ ni coque | La ficha R011 dice «>80 %», que no contradice 100 %. | Rendimientos publicados de craqueo de etano. |
| NC-9 | `cw_loop` S-cwwarm y CT-101 | Retorno a 53,2 °C (rango 25,2 °C); CT-101 con S = 1 MW, mínimo de la correlación, para 0,33 MW | Rango alto para una torre comercial; costo de la torre sobrestimado. | Límite térmico de relleno y costo de fabricante. |

```bash
python - 2>/dev/null <<'E'
import json, simulate_engine as se
R=lambda k:se.simulate(json.load(open(f'data/examples/{k}.json')),run_economics=True)
s=R('sulfuric'); S={x['name']:x for x in s['streams']}; so2=S['S-vent']['mass_flow']*S['S-vent']['composition']['so2']; ac=S['S-H2SO4']['mass_flow']*S['S-H2SO4']['composition']['sulfuric_acid']
print('NC-1 SO2 %.1f t/a, %.1f kg/t'%(so2,1000*so2/ac))
for k,t in (('soap','R-101'),('chloralkali_hcl','TK-104')):
    c=R(k)['costing']; e=[e for e in c['equipment'] if e['Tag']==t][0]; print(k,t,e['Size S'],e['Unit'],e['Material'],'CBM %.0f = %.0f %% del ISBL'%(e['CBM USD (2024)'],100*e['CBM USD (2024)']/c['isbl_usd']))
g=[x for x in R('soap')['streams'] if x['name']=='S-glycerin'][0]; print('NC-3 glicerina',{a:round(b,3) for a,b in g['composition'].items()},round(g['mass_flow']*800),'USD/a')
x=[x for x in R('ethylene_crk')['streams'] if x['name']=='S-etileno'][0]['composition']; n={c:x[c]/M for c,M in (('ethane',30.069),('ethylene',28.053),('hydrogen',2.016))}; print('NC-3 etileno: %.0f %% masa, H2 %.0f %% mol'%(100*x['ethylene'],100*n['hydrogen']/sum(n.values())))
for k,t in (('ethylene_crk','R-101'),('sulfuric','R-101'),('acetic','R-101'),('chloralkali_hcl','R-201'),('blower','FN-101')):
    e=[e for e in R(k)['costing']['equipment'] if e['Tag']==t][0]; print(k,t,e['Material'],round(e['T_op [°C]']),'C FP',e['FP'])
E
```

Salida:

```text
NC-1 SO2 56.2 t/a, 38.9 kg/t
soap R-101 30.0 m³ Ni CBM 1884042 = 89 % del ISBL
chloralkali_hcl TK-104 200.0 m³ Titanium CBM 4234415 = 63 % del ISBL
NC-3 glicerina {'sodium_hydroxide': 0.0, 'water': 0.566, 'glycerin': 0.434} 191740 USD/a
NC-3 etileno: 81 % masa, H2 46 % mol
ethylene_crk R-101 CS 827 C FP 1.000002048291312
sulfuric R-101 CS 497 C FP 1.000002048291312
acetic R-101 CS 185 C FP 1.143101245376539
chloralkali_hcl R-201 Titanium 400 C FP 1.000002048291312
blower FN-101 CS 34 C FP 1.0
```

## 5. Lo que no se revisó

- **Precios de mercado** de materias primas, productos y servicios: no hubo
  fuente de precios accesible. Solo se marcaron contradicciones internas.
- **Correlaciones de Turton y Sinnott** (coeficientes, FBM, factores de
  material): no se abrieron los libros.
- **Hidráulica** de tuberías y NPSH de las bombas, y las bombas con ΔP = 0 de
  `soap` y `chloralkali_hcl`.
- **Equilibrio de fases** de la columna de `acetic` (el fondo a 35 bar con tope
  a 1 bar ya se discute en `AUDITORIA_SIZING_Y_PRESION.md`) y de `ethylene_crk`
  (Underwood, tarea D3.1).
- **Capacidad de las torres** (Merkel/NTU, tiro y altura de la torre natural):
  el modelo no la predice y lo declara.
- **Mano de obra, γ, impuestos y supuestos financieros**, y la seguridad de los
  venteos (CO de `acetic`, H₂).
- La suite de pruebas y los `gate_*.py` no se corrieron.

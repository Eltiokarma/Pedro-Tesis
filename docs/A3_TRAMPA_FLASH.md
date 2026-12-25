# A3.1 Trampa de vapor y A3.2 Tanque flash de revaporizado

Fecha: 2026-12-24 · Ramas: `claude/zealous-johnson-qqt4r9-a3-1-trampa`
(A3.1) y `claude/zealous-johnson-qqt4r9-a3-2-flash` (A3.2, apilada sobre
A3.1).

Dos bloques del lazo de vapor (roadmap, Frente A). Ninguno se agregó a los
ejemplos existentes: eso es A4. Siguen el mismo recorrido que A3.7/A3.8
(`docs/A3_PSV_MIRILLA.md`): puertos, eq_type de catálogo, glifo, solver,
evidencia en el inspector, costo, pruebas y capturas.

## A3.1 Trampa de vapor

### Qué es en el simulador

eq_type `"Steam trap"`, tag `ST` (ISA 5.1 no le da letra propia; `ST` es
el rótulo usual en los P&ID de vapor).

| Puerto     | Lado / posición | Clase       | Para qué                                    |
|------------|-----------------|-------------|---------------------------------------------|
| `entrada`  | izquierda, 0,56 | proceso in  | condensado (y el vapor que llegue) a P₁     |
| `descarga` | derecha, 0,56   | proceso out | al retorno de condensado, a P₂              |
| `vapor`    | arriba, 0,50    | proceso out | opcional: vapor retenido que sigue en el sistema de vapor (trampa de pierna de drenaje de un cabezal) |

Datos del bloque («Modo especial» del inspector):

| Campo                    | Unidad | Default          | Significado |
|--------------------------|--------|------------------|-------------|
| `trap_type`              | —      | `termodinamica`  | `termodinamica`, `flotador` o `termostatica` |
| `trap_back_pressure_bar` | bar a  | 1,013            | contrapresión de la descarga (1,013 = retorno venteado) |
| `trap_failed_open`       | —      | `False`          | modo «trampa fallada abierta» |
| `trap_orifice_mm`        | mm     | 0                | diámetro del orificio (**supuesto del usuario**) |
| `trap_discharge_coef`    | —      | 0,60             | coeficiente C de Napier (**supuesto**; ver Fuentes) |

### Modelo (`steam_trap.py`)

- **Operación normal:** descarga todo el líquido que le llega y retiene el
  vapor, que sale por `vapor`. Sin ese puerto conectado, el balance
  estacionario obliga a mandar el vapor a la descarga y el solver advierte
  (en planta: vapor que atraviesa la trampa porque el equipo de aguas
  arriba no condensa todo).
- **Fallada abierta:** además del condensado descarga vapor vivo. La
  pérdida por el orificio es Napier para vapor saturado en flujo crítico:

      W [lb/h] = 51,45 · C · A [in²] · P₁ [psia]

  La pérdida que entra al balance es `min(W, vapor que llega)`: un modelo
  estacionario no saca más vapor del que el flowsheet le manda. Si llega
  menos que W, el solver advierte cuánto vapor vivo habría que declarar
  aguas arriba (pregunta abierta en el §8 del roadmap). El valor W se
  muestra siempre en el inspector: es el número que usará A5 para «reparar
  trampas».
- **Descarga:** expansión isoentálpica hasta P₂. Si su entalpía supera la
  del líquido saturado a P₂ sale como mezcla saturada a T_sat(P₂) con el
  título β que cierra el balance: es el revaporizado en la línea de
  retorno. El vapor retenido sale a P₁ y a la T de entrada.
- **Balance:** masa Σin = Σout; Σ(ṁ·h) entra = sale con la **misma**
  función de entalpía del solver (`stream_enthalpy`): las pruebas lo
  verifican a 1e-12 relativo. T_sat y p_sat son IAPWS-IF97
  (`steam_tables`).
- **Avisos:** trampa fallada abierta (siempre), orificio o C no
  declarados, flujo no crítico (P₂/P₁ > 0,58: Napier sobrestima), vapor
  sobrecalentado en la entrada (> 0,5 K sobre T_sat(P₁)), líquido
  subenfriado (> 2 K bajo T_sat; no en la termostática, que descarga
  subenfriado por diseño), contrapresión ≥ P₁, entrada que no es agua
  pura (> 1 ppm de otras especies: el modelo no se aplica).

El solver la resuelve en cuatro lugares, todos con la misma función
(`steam_trap.apply_trap`): la pasada de masa, el lazo de unit ops, tras
el solver hidráulico (la P de entrada final) y dentro del lazo térmico
(si cambia la T de la entrada). La propagación de presión no pisa sus
salidas. Los mensajes se reportan una vez, con el estado final.

### Fuentes

- Napier (1866), en la forma de API RP 520 Parte I para vapor
  (coeficiente 51,5 en unidades US). La ecuación de dimensionamiento de
  PSV de vapor de A6 usará la misma relación.
- U.S. DOE, *Inspect and Repair Steam Traps*, Steam Tip Sheet #1,
  DOE/GO-102006-2248 (enero 2006), p. 1: W [lb/h] = 24,24 · Pa [psia] ·
  D² [in]. Como 51,45 · π/4 · 0,60 = 24,245, es Napier con C = 0,60; de
  ahí el default. Orificio de 1/8 in a 150 psig: 62,4 lb/h.
  **No se pudo descargar el PDF en la sesión que escribió esto** (red
  restringida a nrel.gov): la fórmula y la página se citan de memoria y
  la prueba solo verifica la identidad algebraica. Queda para verificar
  contra el PDF.
- Tipos de trampa: Spirax Sarco, *The Steam and Condensate Loop* (2007),
  bloque 11 «Steam Traps and Steam Trapping». Página no verificada en esta
  sesión.
- Relación crítica (2/(k+1))^(k/(k−1)) = 0,577 con k = 1,135 para vapor
  saturado: relación de gas ideal con un exponente supuesto.

### Supuestos y límites

- Diámetro del orificio y C son **supuestos del usuario**, no datos
  publicados. 0,60 es el coeficiente que lleva implícita la fórmula del
  DOE, no el de una trampa concreta.
- Sin dinámica de apertura (la termodinámica cicla; aquí es un promedio
  estacionario). Sin modo «fallada cerrada» (no estaba pedido).
- Tolerancias de aviso (0,5 K y 2 K) son umbrales numéricos, no datos de
  fabricante.
- El líquido de agua pura sigue con el modelo de Cp (A2.3 pendiente): el
  título de la descarga difiere del de tablas IF97 puras en la diferencia
  de los errores e del líquido entre P₁ y P₂ (abajo).

### Verificación

| Caso | Clase (VERIFICACION_SOLVER_TRANSITORIO) | Resultado |
|---|---|---|
| Napier con C = 0,60 frente a 24,24·Pa·D² del DOE (1/8 in, 164,7 psia) | límite analítico | 62,39 frente a 62,38 lb/h (2e-4: el DOE redondea 24,245) |
| Título de la descarga 10 → 1,013 bar a frente a IF97 puro (h_f, h_fg) | comparación ejecutada | β solver 0,15164; IF97 0,15232; Δβ·h_fg = 1,5 kJ/kg = 0,068 % de h_fg (≤ 0,4 %) |
| Σ(ṁ·h) en normal, con vapor retenido, fallada abierta y subenfriada | límite analítico (conservación) | ≤ 1e-12 relativo |

El β del solver queda por debajo porque el error e del líquido del modelo
crece con la presión (1,96 kJ/kg a 10 bar, 0,50 a 1 bar,
`docs/A2_IF97_SOLVER.md`): h_f(P₁) se subestima más que h_f(P₂).

### Costo

No hay correlación publicada de trampas en Turton App. A ni en Sinnott
tabla 6.6: se reusa la curva de `"Valve — relief"` (cuerpo simple), como
la mirilla. **Supuesto de costo**: reemplazar por una cotización o una
entrada del catálogo comercial (A7).

## A3.2 Tanque flash de revaporizado

### Qué es en el simulador

eq_type `"Flash tank — condensate"`, tag `V` (recipiente, como los demás).

| Puerto      | Lado / posición | Clase       | Para qué                                  |
|-------------|-----------------|-------------|-------------------------------------------|
| `entrada`   | izquierda, 0,40 | proceso in  | condensado de alta P (o descarga de trampas) |
| `entrada_2` | izquierda, 0,65 | proceso in  | otra trampa al mismo tanque               |
| `vapor`     | arriba, 0,50    | proceso out | vapor flash saturado al cabezal de baja   |
| `liquido`   | abajo, 0,50     | proceso out | condensado saturado al retorno            |

Dato del bloque: `flash_tank_pressure_bar` [bar a], default 1,013 (tanque
venteado a la atmósfera).

### Modelo (`flash_tank.py`)

    h_m = Σ(ṁ·h)_entrada / Σṁ,   x = (h_m − h_l(P_t)) / (h_g(P_t) − h_l(P_t))

con h_l, h_g y h_m de la misma función de entalpía del solver; vapor y
condensado saturados a T_sat(P_t) de IF97; ṁ_vapor = x·Σṁ. Σ(ṁ·h) cierra a
1e-12. Con condensado saturado a P₁ es la fórmula de los manuales de
vapor, x = (h_f,1 − h_f,2)/h_fg,2. Lo resuelve el solver en los mismos
lugares que la trampa (`apply_flash_tank`).

Avisos: la entrada no está por encima de la saturación a P_t (no hay
flash: todo sale líquido a su T), entra solo vapor (no hay condensado),
una entrada a menor presión que el tanque, falta la salida `vapor` o
`liquido` (la masa va a la otra), entrada que no es agua pura. El
inspector no ofrece el flash NRTL de los recipientes genéricos: el modelo
del tanque es el revaporizado.

### Verificación

No se pudo consultar en esta sesión un ejemplo resuelto publicado (tabla
de revaporizado del DOE o de un fabricante): la red no alcanza esos
sitios. El caso se declara **límite analítico** contra tablas IF97 puras
(`steam_tables`, verificado 44/44 contra IAPWS R7-97). Para quien lo
verifique: Spirax Sarco, *The Steam and Condensate Loop*, módulo de vapor
flash, trae el ejemplo de condensado a 7 bar g que revaporiza a 0 bar g
con ≈ 13,4 % (cita de memoria, no verificada).

| Caso | Clase | Solver | IF97 puro | Δ en h |
|---|---|---|---|---|
| 8,013 → 1,013 bar a (7 bar g → atmósfera) | límite analítico | 13,345 % | 13,399 % | 1,2 kJ/kg (0,054 % de h_fg) |
| 10 → 1,013; 20 → 3; 40 → 10 bar a | límite analítico | ≤ 0,4 % de h_fg en los tres | | |
| Trampa 10 → 6 + tanque 6 → 3 bar a frente a un solo flash 10 → 3 | límite analítico (dos isoentálpicas) | idénticos a 1e-9 | | |

La fracción del solver queda por debajo de la de IF97 por el error e del
líquido del modelo de Cp (crece con la presión; A2.3 lo cierra). El
inspector muestra las dos: la del balance (la que usa el solver) y la de
IF97 puro como referencia, cuando la entrada es una sola corriente
líquida.

### Supuestos y límites

- Separación ideal (vapor seco, sin arrastre) y tanque adiabático.
- No dimensiona el tanque (velocidad de vapor, tiempo de residencia): el
  costo usa la curva de `"Vessel — vertical"` de Turton (es un recipiente
  vertical a presión) con el volumen del dimensionado genérico de
  recipientes. La PSV del tanque y el venteo son de A4/A6.

## Glifos, paleta e inspector

- Trampa: glifo `trampa` (círculo con «T» sobre la línea y el ramal del
  vapor retenido arriba), mismo símbolo que el `steam-trap` ISO 10628 de
  `pfd_symbols`. Grupo de paleta «mezclador» (válvulas y accesorios de
  línea), ícono `eq-steam-trap`. Tokens de tema y trazos de `glyph_specs`
  sin estilos nuevos.
- Inspector: «Modo especial» con tipo, contrapresión, fallada abierta,
  orificio y C; tarjeta «Trampa de vapor» en Diagnóstico (P₁ → P₂,
  descarga y su fase, vapor retenido, vapor perdido, Napier, fuente).
- Tanque flash: glifo `tanque_flash` (recipiente vertical con entrada
  tangencial, nivel punteado y revaporizado), grupo de paleta
  «separador», ícono `eq-flash-tank`, símbolo `flash-vertical` de
  `pfd_symbols`. «Modo especial» con la presión del tanque; tarjeta
  «Tanque flash» (P y T_sat, fracción del balance, IF97 puro, vapor y
  condensado, fuente).

Capturas (`tools/capturas_a3_vapor.py`, Qt offscreen; «antes» renderiza
la rama base con el mismo guion):

- `docs/capturas/a3_1_glifos_{antes,despues}_{claro,oscuro}.png`
- `docs/capturas/a3_1_paleta_{antes,despues}_{claro,oscuro}.png`
- `docs/capturas/a3_1_lienzo_{antes,despues}_{claro,oscuro}.png`
- `docs/capturas/a3_1_inspector_despues_{claro,oscuro}.png`
- `docs/capturas/a3_1_inspector_especial_despues_{claro,oscuro}.png`
- Lo mismo para el tanque flash con prefijo `a3_2_` («antes» = rama de
  A3.1).

## Pruebas

`tests/test_a3_trampa.py` (20 casos): puertos y tag; normal con
revaporizado; título frente a IF97; vapor retenido; vapor sin salida;
Napier frente al DOE; fallada abierta con y sin vapor que llegue; sin
orificio; flujo no crítico; sobrecalentado; subenfriado por tipo; líquido
que no revaporiza; sin presión diferencial; mezcla no pura; idempotencia;
evidencia del inspector.

`tests/test_a3_flash.py` (17 casos): puertos y tag; revaporizado con
cierre; fracción frente a IF97 a cuatro pares de presiones; entrada bajo
saturación; vapor sobrecalentado; entrada bifásica; dos entradas; entrada
a menor presión; sin salida de vapor; mezcla no pura; trampa + tanque
frente a un solo flash; idempotencia; inspector.

## Propuesta (pendiente de Karma): la trampa fallada abierta saca vapor del cabezal

Rama `claude/zealous-johnson-qqt4r9-trampa-cabezal`. **Propuesta para que
Karma decida; no se adopta sin su aprobación.** Responde a la pregunta
abierta de A3.1 en la §8 del roadmap.

### Problema

Hasta ahora la pérdida de Napier entra al balance solo si el flowsheet le
manda ese vapor a la trampa: la pérdida es `min(W, vapor que llega)` y,
si llega menos, el solver pide «declarar aguas arriba el vapor vivo». En
planta es al revés: la trampa abierta tira vapor del cabezal y el
cabezal lo pierde.

### Qué cambia (`steam_trap.leak_demand`, `apply_leak_demand`, `propagate_leak_upstream`)

Cuando la trampa está **fallada abierta**, con orificio y C declarados,
tiene **una** entrada de **vapor** de agua pura (fase vapor) cuyo caudal
**no fijó el usuario**, y **no** tiene salida «vapor»:

1. el caudal de la entrada pasa a ser W de Napier (una demanda, como el
   vapor de calentamiento del desaireador, `deaerator.apply_deaerator`);
2. esa demanda se lleva aguas arriba: cruza pasos 1-entrada/1-salida
   (válvulas, PRV, mirillas…, igual que
   `steam_station.propagate_demand_upstream`) y, en un cabezal (bloque
   sin modelo propio con varias salidas ya resueltas y **una** entrada
   libre), la entrada pasa a Σsalidas − Σotras entradas;
3. si el cabezal tiene **todas** sus entradas fijadas (el vapor que llega
   es un dato), la fuga se descuenta de su **otra salida libre**: el
   usuario aguas abajo recibe menos vapor.

Se detiene en un caudal fijado por el usuario, en un bloque con modelo
propio (`_has_material_producer`: caldera con purga, flash, columna,
splitter activo…) o en una salida sin resolver. Corre en la pasada de
masa del solver (rama de la trampa) y en `solve_steam_traps`, así que el
lazo térmico, que repite la pasada de masa tras el solver hidráulico,
la recalcula con la P de entrada final.

Con la entrada **fijada**, **líquida** o **de dos fases**, o con salida
«vapor» conectada, la trampa sigue exactamente como antes (pérdida
`min(W, vapor que llega)` y aviso).

### Verificación (`tests/test_trampa_cabezal.py`)

Vapor saturado a 10 bar a (179,9 °C) → cabezal HDR (`Splitter — flow
divider` sin fracciones) → usuario 4 000 kg/h fijos y pierna de drenaje →
ST-1 fallada abierta, orificio 6 mm, C = 0,60 → retorno a 1,013 bar a
(números elegidos).

| Caso | Clase | Resultado |
|---|---|---|
| W de Napier a 10 bar a, 6 mm, C = 0,60 | Napier (C supuesto) | 89,0 kg/h |
| Vapor al cabezal libre | límite analítico (masa) | 4 000 + 89,0 = 4 089,0 kg/h; entrada y descarga de la trampa 89,0 kg/h |
| Vapor al cabezal fijo en 5 000 kg/h | límite analítico | usuario 4 911,0 kg/h |
| Con una mirilla entre cabezal y trampa | límite analítico | 89,0 kg/h en los dos tramos |
| Σṁ y Σ(ṁ·h) del cabezal y de la trampa | conservación | ≤ 1e-9 masa, ≤ 1e-12 energía relativa |
| Entrada fijada por el usuario (50 kg/h) | sin cambio | pérdida 50 kg/h y aviso «declarar aguas arriba», como antes |
| Trampa sana o sin orificio | sin cambio | sin demanda |
| Dos solves seguidos | idempotencia | iguales a 1e-12 |

Ningún ejemplo tiene trampas (son de A4/A5): **ningún golden se mueve**.

### Lo que falta (queda en la §8)

- Entradas de dos fases (condensado + vapor de una pierna de drenaje): la
  demanda solo aplica a una entrada de vapor; con condensado declarado
  aguas arriba sigue el modelo de antes. Hacerlo exige separar el
  condensado (que no es demanda) del vapor (que sí).
- Trampa después de un usuario (intercambiador, camisa): la fuga debería
  pasar por el lado de vapor del equipo y subir su consumo; no se
  propaga a través de un intercambiador (su lado se cierra hacia
  adelante).
- El cabezal `Splitter — flow divider` no propaga T (regla del solver: el
  usuario declara la T de cada salida); en la prueba las T del cabezal
  están fijadas.
- Una demanda de varias trampas sobre el mismo cabezal funciona por la
  misma regla (cada una fija su entrada; el cabezal suma), pero no se
  probó en un ejemplo completo: eso es A4/A5.

### Capturas

`tools/capturas_trampa_cabezal.py` (Qt offscreen, mismo flowsheet con el
vapor al cabezal libre): «antes» con el código de `main` (la pierna de
drenaje y la trampa quedan sin caudal, el cabezal no cierra y el
inspector no tiene evidencia) y «después» (89 kg/h tomados del cabezal):
`docs/capturas/trampa_cabezal_{lienzo,inspector}_{antes,despues}_{claro,oscuro}.png`.

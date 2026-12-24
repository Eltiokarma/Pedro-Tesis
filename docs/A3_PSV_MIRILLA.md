# A3.7 Válvula de seguridad (PSV) y A3.8 Mirilla / visor de flujo

Fecha: 2026-12-15 · Rama: `claude/zealous-johnson-qqt4r9-a3-psv-mirilla`

Dos bloques nuevos del lazo de vapor (roadmap, Frente A). Los dos van
antes del ejemplo A4 para que el lazo nazca con su seguridad puesta donde
corresponde. Ninguno se agregó a los ejemplos existentes: eso es A4.

> **Confirmado por Karma el 2026-12-24.** El pedido original habla de
> «ojos de seguridad»; este trabajo supuso que eran *mirillas/visores de
> flujo*, y Karma lo confirmó: «creo que sí se refiere a las mirillas»
> (§8 del roadmap). Desde entonces el inspector ya no muestra la
> advertencia de suposición.

## A3.7 Válvula de seguridad (PSV)

### Qué es en el simulador

El catálogo ya tenía `"Valve — relief"` (tag ISA `PSV`), pero solo como
fila de costos: el solver la trataba como una válvula de paso. Ahora es un
equipo de proceso:

| Puerto    | Lado / posición | Clase       | Para qué                               |
|-----------|-----------------|-------------|----------------------------------------|
| `entrada` | izquierda, 0,76 | proceso in  | viene del sistema protegido            |
| `salida`  | derecha, 0,76   | proceso out | sigue aguas abajo (opcional)           |
| `venteo`  | derecha, 0,46   | venteo      | descarga de alivio (atmósfera, cabezal)|

`alimentacion` y `producto` siguen como alias de `entrada` y `salida`
para abrir archivos guardados con el juego de puertos anterior.

Datos del bloque (`Block`, se editan en «Modo especial» del inspector):

| Campo                   | Unidad    | Default | Significado                                   |
|-------------------------|-----------|---------|-----------------------------------------------|
| `psv_set_pressure_bar`  | bar a     | 0       | presión de ajuste; 0 = sin ajuste declarado   |
| `psv_capacity_kg_h`     | kg/h      | 0       | capacidad declarada (hoja del fabricante)     |
| `psv_relief_load_kg_h`  | kg/h      | 0       | caudal a aliviar del escenario; 0 = todo lo que entra |

Ningún default es un valor publicado: son ceros que significan «no
declarado». Con presión de ajuste 0 el bloque hace exactamente lo de
antes, así `cw_natural` (único ejemplo con `Valve — relief`, PSV-301 sin
ajuste) resuelve idéntico.

### Modelo (`safety_valve.py`)

- **Cerrada** (`P_entrada < P_ajuste`): descarga 0; todo sigue por
  `salida`.
- **Abierta** (`P_entrada ≥ P_ajuste`): alivia el *caudal a aliviar* —la
  carga declarada o, si no se declaró, todo lo que entra (salida
  bloqueada)— hasta la *capacidad declarada*. El resto sigue por `salida`.
- **Abierta sin carga declarada y con `salida` conectada:** el solver
  advierte. Suponer salida bloqueada cuando la salida de paso está
  conectada suele significar que la presión aguas arriba supera el ajuste
  por error. Sin este aviso, una bomba que llevaba la línea a 12 bar con
  una PSV ajustada a 10 bar mandaba todo el caudal al venteo, dejaba el
  producto en 0 y el estado quedaba en «ok» (revisión del PR,
  2026-12-17). Con la carga declarada no avisa: es un escenario de alivio
  simulado a propósito.
- **Capacidad insuficiente:** si el caudal a aliviar supera la capacidad,
  la PSV descarga su capacidad y el solver advierte «EXCEDE la capacidad
  declarada». En la planta real la presión seguiría subiendo: un modelo
  estacionario no lo representa, por eso es advertencia y no un número.
- **Ramal de alivio puro** (sin `salida`): abierta, descarga todo lo que
  entra (y advierte si excede la capacidad); cerrada con caudal entrante,
  advierte que ese caudal no tiene destino.
- **Balance de masa:** `entrada = salida + venteo`; composición idéntica en
  las dos salidas (no separa).
- **Balance de energía:** adiabática y sin trabajo; la entalpía específica
  de las dos salidas es la de la entrada (estrangulamiento isoentálpico).
  La T la calcula el solver con la misma función de entalpía que usa en
  todo el flowsheet. Las salidas heredan la fase de la entrada si no
  tienen una fijada.
- **Cuándo decide:** dentro del lazo de operaciones unitarias y, otra vez,
  después del solver hidráulico, con la presión final de la entrada. Los
  avisos se reportan una sola vez, en ese segundo paso.

Presiones en **bar absolutos**, como todas las corrientes del simulador.
La placa de una PSV dice presión manométrica: `P_ajuste [bar a] =
P_placa [bar g] + 1,013`. El inspector muestra las dos.

### Fuentes

- ASME BPVC Sección I, PG-67 a PG-73 (calderas) y Sección VIII, Div. 1,
  UG-125 a UG-137 (recipientes): la válvula abre a su presión de ajuste y
  su capacidad certificada debe cubrir el alivio requerido.
- API Std 526: orificios normalizados (letras D a T) con área efectiva;
  la capacidad de una PSV es un dato del fabricante para un orificio.
- API Std 521: escenarios de alivio (salida bloqueada, fuego, falla de
  control), de donde sale la carga a aliviar.
- ISA 5.1: símbolo de válvula de alivio (válvula de ángulo con resorte) y
  tag `PSV`.

### Supuestos y límites

- Apertura ideal todo-o-nada en la presión de ajuste. Se ignoran la
  sobrepresión de apertura total (10 % en ASME VIII; 3 % en ASME I), la
  purga de cierre (*blowdown*) y el *simmer*.
- Sin pérdidas en el ramal de entrada ni contrapresión en la descarga.
- Hoy el agua se calcula con Antoine + Cp (lo cambia A2). Con ese modelo
  el vapor saturado de 10 bar que se alivia a 1 atm sale a 179,9 °C; con
  IF97 (`steam_tables.py`, misma entalpía 2777,1 kJ/kg) saldría
  sobrecalentado a 150,3 °C. Y el condensado saturado de 10 bar que se
  alivia a 1 atm revaporizaría un 15,2 % en masa: la PSV no lo calcula
  (le pasa la fase de la entrada a la salida). Eso es de A2 y A3.2.
- El costo sigue siendo la fila del catálogo `"Valve — relief"`, sin
  cambios.

### Lo que queda para A6

> 2026-12-24: los dos primeros puntos están hechos en A6.1 (área API 520-I
> y orificio API 526, con sobrepresión y contrapresión): ver
> `docs/A6_PSV_AREA_API520.md`. El validador espera a A4.

- Dimensionar el área del orificio para vapor por API 520 Parte I
  (ecuación de Napier, con sus factores de corrección) y elegir la letra
  de API 526; verificarlo con un ejemplo resuelto publicado.
- Usar la sobrepresión admisible y la contrapresión en el cálculo.
- Advertencias del validador sobre dónde faltan PSV (aguas abajo de cada
  PRV, en tanques flash, en la caldera).

El bloque ya deja lo necesario para eso: la carga a aliviar, la capacidad
declarada y la presión de ajuste están en el bloque, y
`safety_valve.psv_state` devuelve el estado completo.

## A3.8 Mirilla / visor de flujo

### Qué es en el simulador

Eq_type nuevo `"Sight glass — flow"`, tag `FG` (ISA 5.1, tabla 1: primera
letra F = flujo; letra sucesiva G = vidrio o dispositivo de visión). Dos
puertos: `entrada` (izquierda) y `salida` (derecha). Pensada para ir
aguas abajo de las trampas de vapor, donde deja ver si la trampa descarga
condensado o deja pasar vapor.

### Modelo

- **Sin balance propio:** es un paso directo. El solver la trata como
  pass-through por tipo: masa, composición y entalpía pasan iguales; duty
  0.
- **ΔP despreciable (supuesto):** el paso de una mirilla en línea es del
  diámetro de la cañería, así que su pérdida es del orden de la de un
  tramo corto de tubería. Se declara 0 en `hydraulic_defaults` y no se cita
  un coeficiente porque no se tiene uno publicado a mano.
- **Evidencia:** el inspector dice qué se vería en la ventana según la
  fase de la corriente: líquido (condensado), mezcla (revaporizado o vapor
  vivo) o vapor («si está aguas abajo de una trampa, la trampa deja pasar
  vapor»). Hasta el 2026-12-24 mostraba además la advertencia de que
  «ojos de seguridad» = mirilla era una suposición; se quitó cuando Karma
  lo confirmó.

### Fuentes

- Símbolo: ISO 10628-2, el mismo que ya tenía `pfd_symbols` como
  `sight-glass` (cuerpo rectangular con las dos diagonales). El glifo del
  lienzo repite esa figura con los trazos y colores de los demás glifos.
- Tag: ISA 5.1, tabla 1 (F + G).

### Supuestos y límites

- **Costo: supuesto.** Turton (Apéndice A) y Sinnott (Tabla 6.6) no traen
  una correlación de mirillas. Se reusa la curva de `"Valve — relief"`
  (cuerpo simple sin actuador) y se rotula la fuente como
  `supuesto_A3.8_curva_valvula_alivio`. Reemplazarla por una cotización o
  una entrada del catálogo comercial con PDF.
- No cuenta como equipo con operador en la fórmula de mano de obra de
  Turton (accesorio de línea).
- No modela un indicador de flujo con rotor o aleta: solo la ventana.

## Glifos, paleta e inspector

- Glifos nuevos en `glyph_specs.py`: `psv` (válvula de ángulo con resorte
  sobre un ramal en T de la línea protegida) y `mirilla`. Usan las mismas
  primitivas y los mismos roles de trazo que los demás (contorno 1,6,
  detalle 1,0 al 52 % de la tinta, relleno `bg_elev`), así que siguen el
  tema claro y el oscuro sin estilos nuevos.
- Los dos cuelgan del botón de paleta de mezcladores y válvulas.
- Tarjetas nuevas en el diagnóstico del inspector: «Válvula de seguridad
  (PSV)» y «Mirilla / visor de flujo». La PSV activa deja de presentarse
  además como «Válvula» isoentálpica genérica.

Capturas (antes en `main`, después en esta rama; `tools/capturas_a3.py`):

- Lienzo: `docs/capturas/a3_lienzo_{antes,despues}_{claro,oscuro}.png`
- Glifos del grupo: `docs/capturas/a3_glifos_{antes,despues}_{claro,oscuro}.png`
- Paleta: `docs/capturas/a3_paleta_{antes,despues}_{claro,oscuro}.png`
- Inspector PSV: `docs/capturas/a3_inspector_psv_{antes,despues}_{claro,oscuro}.png`
  y `a3_inspector_psv_especial_despues_{claro,oscuro}.png`
- Inspector mirilla: `docs/capturas/a3_inspector_mirilla_despues_{claro,oscuro}.png`

El flowsheet de las capturas es de demostración (vapor a 10 bar contra una
PSV ajustada a 9 bar a), no un caso publicado.

## Pruebas

- `tests/test_a3_psv.py`: puertos; cerrada sin descarga; abierta con
  descarga parcial; saturada en su capacidad con advertencia; ramal sin
  paso; capacidad no declarada; balance de energía isoentálpico en líquido
  y vapor; sin ajuste igual que antes; `cw_natural` sin cambios; evidencia
  e inspector; glifo y paleta.
- `tests/test_a3_mirilla.py`: catálogo, puertos, tag y mano de obra; paso
  directo de masa, energía y composición con ΔP 0; evidencia con la
  advertencia para Karma; inspector; glifo y paleta.

# A3.4 Estación reductora: válvula reductora (PRV) y desobrecalentador

Fecha: 2026-12-24 · Rama: `claude/zealous-johnson-qqt4r9-a3-4-prv` (base
`main`, con los PR #160 a #165 ya mergeados).

Dos bloques nuevos del lazo de vapor (roadmap, Frente A). Ninguno se agregó a
los ejemplos existentes: eso es A4. Modelo en `steam_station.py`; pruebas en
`tests/test_a3_estacion_reductora.py`.

## Válvula reductora (PRV)

### Qué es en el simulador

Eq_type nuevo `"Valve — pressure reducing"`. Tag ISA 5.1 `PCV`: en la tabla 1
de ISA 5.1 un regulador de presión autoactuado es una válvula de control de
presión (P + CV); «PRV» es el nombre de uso en las plantas de vapor y es el
que muestra el inspector.

| Puerto    | Lado / posición  | Para qué                         |
|-----------|------------------|----------------------------------|
| `entrada` | izquierda, 0,58  | vapor del cabezal de alta        |
| `salida`  | derecha, 0,58    | vapor al cabezal de baja         |

Dato del bloque (Modo especial del inspector):

| Campo                  | Unidad | Default | Significado                                  |
|------------------------|--------|---------|----------------------------------------------|
| `prv_set_pressure_bar` | bar a  | 0       | presión de ajuste aguas abajo; 0 = sin ajuste |

### Modelo

- **Presión:** la salida queda fijada en la presión de ajuste, con un lock de
  origen `solver` (el mismo mecanismo que `_seed_reactor_pressures`). Una
  presión de salida que fijó el usuario se respeta. Si la entrada llega por
  debajo del ajuste, la válvula queda abierta del todo y no regula: la salida
  toma la presión de la entrada y el solver advierte.
- **Masa y composición:** pasan iguales (es un paso directo, como cualquier
  válvula).
- **Energía:** estrangulamiento adiabático y sin trabajo, así que la entalpía
  específica se conserva. La T de salida la invierte el solver con la misma
  función de entalpía de todo el flowsheet (`stream_enthalpy`). Para vapor de
  agua pura esa función es IAPWS-IF97 desde A2, y el vapor saturado sale
  sobrecalentado, como en la planta. La salida hereda la fase vapor de la
  entrada.
- **Avisos:** entrada bajo el ajuste (no regula); entrada líquida (el
  revaporizado de un líquido estrangulado es del tanque flash, A3.2) o
  bifásica (el secado del vapor húmedo no se calcula).
- **Gancho de A6, «PRV sin PSV aguas abajo»:** el solver busca una
  `Valve — relief` aguas abajo de la PRV, recorriendo el grafo sin atravesar
  máquinas ni otra PRV. Si no la encuentra, advierte que, si la PRV falla
  abierta, el lado de baja queda expuesto a la presión de entrada. Es solo ese
  aviso. La regla es deliberadamente permisiva (cualquier PSV aguas abajo
  cuenta). Las demás advertencias de seguridad del lazo, y cuándo exigir la
  PSV según la presión máxima admisible del lado de baja, son de A6.
  *Actualización A6.2 (2026-12-25):* la búsqueda ya no atraviesa trampas,
  tanques, intercambiadores ni otras válvulas: la PSV tiene que estar en
  el mismo lado de presión. La advertencia la publica el validador del
  lazo (`steam_loop_audit`, categoría `steam_safety`), no
  `energy_warnings`. Ver `docs/A6_PSV_AREA_API520.md` § A6.2.
- Sin presión de ajuste (0, el default) es una válvula de paso como cualquier
  otra.

### Verificación

**Límite analítico** (IAPWS-IF97, `steam_tables.py`, verificado en A1 contra
R7-97(2012)): 1 000 kg/h de vapor saturado a 10 bar a (h = 2 777,1 kJ/kg)
estrangulado a 4 bar a. El simulador da 160,874 °C a la salida;
`steam_tables.properties_ph(0,4 MPa, 2 777,1)` da 160,874 °C (diferencia
< 1e-4 K). El sobrecalentamiento es de 17,26 K sobre T_sat(4 bar a) =
143,61 °C, y ΔH = 0 a 1e-6 kW. Lo mismo con vapor sobrecalentado (20 bar a y
300 °C a 8 bar a).

No se encontró un ejemplo resuelto publicado de PRV accesible en esta sesión
(la red de la sesión no llega a spiraxsarco.com ni a energy.gov); el caso
queda como límite analítico.

## Desobrecalentador

### Qué es en el simulador

Eq_type nuevo `"Attemperator — spray"`, tag de equipo `DSH` (ISA 5.1 no le da
letras propias). *Attemperator* es el nombre que usan ASME y los fabricantes
para el desobrecalentador por inyección. No se llama «Desuperheater» porque la
subcadena «heater» clasifica el bloque como intercambiador en varias
heurísticas del simulador (inspector, auditoría de grados de libertad,
solver), que le pedirían un duty que no tiene.

| Puerto    | Lado / posición | Para qué                         |
|-----------|-----------------|----------------------------------|
| `entrada` | izquierda, 0,50 | vapor sobrecalentado             |
| `agua_in` | arriba, 0,50    | agua de inyección                |
| `salida`  | derecha, 0,50   | vapor desobrecalentado           |

Datos del bloque (Modo especial del inspector):

| Campo                | Unidad | Default | Significado                                        |
|----------------------|--------|---------|----------------------------------------------------|
| `dsh_target_T_C`     | °C     | 0       | T objetivo de salida; 0 = no declarada              |
| `dsh_sat_margin_K`   | K      | 0       | si no hay T objetivo: T_sat(P) + margen             |
| `dsh_water_max_kg_h` | kg/h   | 0       | agua disponible (capacidad de la válvula de agua); 0 = sin límite |

Ningún default es un dato publicado: 0 significa «no declarado». Sin T
objetivo ni margen el bloque no está activo.

### Modelo

- **Agua de inyección por balance de entalpía** (Spirax Sarco, *The Steam and
  Condensate Loop*, módulo 15.1, «Basic desuperheating theory»):

  m_agua = m_vapor · (h_vapor − h_obj) / (h_obj − h_agua)

  Las tres h se evalúan con la función del solver (`stream_enthalpy`). Por eso
  el balance que verifica el solver cierra exacto y la T que invierte para la
  salida es el objetivo.
- **Presión de salida:** la menor de las entradas, que es la regla de
  propagación del solver para bloques de mezcla. ΔP propio del
  desobrecalentador: 0 (supuesto).
- **Acople con el lazo térmico:** el agua depende de la T del vapor que entra,
  y esa T la fija el lazo térmico del solver (p. ej. la de una PRV aguas
  arriba). Por eso el cálculo se repite en cada vuelta de ese lazo hasta que
  la masa no cambia, y los mensajes se reportan una sola vez al final.
- **Avisos:**
  - el objetivo cae bajo la saturación: no se puede desobrecalentar más sin
    condensar; se recorta a vapor saturado;
  - el vapor ya entra a o bajo el objetivo: no se inyecta agua;
  - el agua no alcanza (caudal máximo declarado, o caudal fijado por el
    usuario): se inyecta lo disponible y la salida queda sobre el objetivo;
  - sobra agua (caudal fijado mayor que el requerido): la salida condensaría
    y el modelo no condensa;
  - el agua llega a menor presión que el vapor: no puede inyectarse;
  - falta la corriente de agua, o no es líquida.

### Modelo del agua y su efecto

Hoy el vapor de agua pura usa IF97 y el líquido sigue con el modelo de Cp (la
tarea A2.3 lo cambia). El agua de inyección se evalúa con el modelo de Cp: a
150 °C su h queda 1,77 kJ/kg (−0,33 %) bajo la de IF97, en la misma base. En el
ejemplo de abajo eso mueve el caudal de agua −0,08 %.

### Verificación

**Reproducción publicada** (Spirax Sarco, *The Steam and Condensate Loop*,
módulo 15.1, ejemplo de desobrecalentamiento): 10 000 kg/h de vapor a
10 bar a y 300 °C llevados a 185 °C (T_sat + ≈5 K) con agua a 150 °C. La
fuente usa h_s = 3 052 kJ/kg, h_d ≈ 2 791 kJ/kg (interpolado en tablas) y
h_agua = 4,2 × 150 = 630 kJ/kg, y obtiene **1 208 kg/h** de agua y
11 208 kg/h de salida. El simulador da **1 208,6 kg/h** (+0,05 %), salida a
185,000 °C y ΔH = 0 a 1e-6 kW. Supuesto del caso: el agua a 15 bar a (la
fuente no da su presión; tiene que superar la del vapor).

Nota sobre la fuente: los números del ejemplo se leyeron de copias del módulo
15.1 indexadas por el buscador. La red de esta sesión no llega a
spiraxsarco.com, así que no se pudo confirmar la página del original. Queda
pendiente citarla con página cuando se tenga el PDF.

**Límite analítico** (IF97 en las tres h, agua a 15 bar a): h_s = 3 051,70,
h_d = 2 790,70 y h_agua = 632,88 kJ/kg dan 1 209,6 kg/h. El simulador queda a
−0,08 % (efecto del modelo de Cp del líquido, arriba).

## Estación completa

Caso de demostración (no publicado) en las pruebas y en las capturas: 1 000 kg/h
de vapor saturado a 10 bar a → PRV a 4 bar a (sale a 160,87 °C) → DSH a
T_sat + 5 K = 148,61 °C con agua a 105 °C y 10 bar a (11,9 kg/h) → PSV. Las
dos etapas cierran ΔH = 0 a 1e-6 kW, sin avisos.

## Costos y mano de obra

- **Costo: supuesto.** Turton (Apéndice A) y Sinnott (Tabla 6.6) no traen una
  correlación de PRV autoactuada ni de desobrecalentador. Se reusa la curva de
  `"Valve — relief"` (cuerpo simple, K2 = 0,45), como la mirilla de A3.8: con
  la de globo (K2 = 1,284) el caudal volumétrico del vapor da cuerpos de
  cientos de miles de USD. La fuente queda rotulada
  `supuesto_A3.4_curva_valvula_alivio`. Hay que reemplazarla por una
  cotización o por una entrada del catálogo comercial con PDF (A7).
- Los dos son accesorios de la línea de vapor: no cuentan como equipos con
  operador en la fórmula de mano de obra de Turton.

## Glifos, paleta e inspector

- Glifos nuevos en `glyph_specs.py`, con las mismas primitivas y roles de
  trazo que los demás (siguen el tema claro y el oscuro sin estilos nuevos):
  - `prv`: cuerpo de globo con actuador de diafragma y la línea de impulso que
    toma la presión aguas abajo (ISA 5.1, regulador autoactuado);
  - `desobrecalentador`: tramo de cañería con la boquilla de agua desde arriba
    y el abanico de pulverizado.
- Íconos propios en `icons.py`. En `pfd_symbols` se reusan los SVG
  `valve-globe` y `mixer-inline`.
- Los dos cuelgan del botón de paleta de mezcladores y válvulas.
- Tarjetas nuevas en el diagnóstico del inspector, «Válvula reductora (PRV)»
  y «Desobrecalentador», y sus campos en Modo especial. La PRV activa deja de
  presentarse además como «Válvula» isoentálpica genérica.

Capturas (antes en `e0dbcfc`, idéntico en código a `main` 520ef6b; después en esta rama;
`tools/capturas_a3_4.py`). En el «antes» la estación se arma con una válvula
de control y un mezclador, porque los bloques no existen:

- Lienzo: `docs/capturas/a3_4_lienzo_{antes,despues}_{claro,oscuro}.png`
- Glifos del grupo: `docs/capturas/a3_4_glifos_{antes,despues}_{claro,oscuro}.png`
- Paleta: `docs/capturas/a3_4_paleta_{antes,despues}_{claro,oscuro}.png`
- Inspector PRV: `docs/capturas/a3_4_inspector_prv_{antes,despues}_{claro,oscuro}.png`
  y `a3_4_inspector_prv_especial_despues_{claro,oscuro}.png`
- Inspector DSH: `docs/capturas/a3_4_inspector_dsh_{antes,despues}_{claro,oscuro}.png`
  y `a3_4_inspector_dsh_especial_despues_{claro,oscuro}.png`

## Lo que no hace

- No dimensiona la PRV (C_v para vapor, flujo crítico) ni modela su
  caída proporcional (*droop*).
- No modela la condensación cuando sobra agua, ni el límite práctico de
  acercamiento a la saturación de cada tipo de desobrecalentador: el margen se
  declara.
- El aviso «PRV sin PSV aguas abajo» es el único de A6 que se adelanta.

# Revisión independiente del código transitorio (C7)

Tarea C7 del roadmap. Se lee el código, no los documentos ni los gates. Se
buscan errores de balance (masa, energía, trazador), de signos, de unidades,
de propiedades del donante en los puertos, de eventos, de validación y tests que
no prueban lo que dicen. Cada hallazgo tiene un caso mínimo en pytest que falla
sobre la base anterior al arreglo. Lo que no se pudo reproducir queda como «no
confirmado», con el razonamiento.

## Parte 1 (C7a)

Base: `claude/zen-pasteur-83xy9y-base-c` (b963087). Módulos revisados:
`dynamic_network.py`, `dynamic_network_components.py`,
`dynamic_network_multifluid_examples.py`, `dynamic_heat_exchanger.py`,
`dynamic_heat_exchanger_two_stream.py`, `dynamic_heat_exchanger_single_blow.py`,
`dynamic_pilot_network.py`, `dynamic_pfd_network.py`, `dynamic_thermal_loop.py`,
`dynamic_tank.py` y `dynamic_hydraulics.py`.

Los casos están en `tests/test_revision_transitorio_c7a.py`. Cada arreglo va en
su propio commit, junto con su test. Ningún gate ni golden cambia: los cuatro
arreglos dejan idéntico todo caso que antes se aceptaba con las opciones por
defecto (H1 solo actúa con `ua_ambient_W_K > 0`; H2 y H3 solo cambian qué se
rechaza y con qué mensaje; H4 solo cambia una lista informativa).
`gate_dynamic_pfd_network.py` y `gate_dynamic_pilot_network.py` salen con
código 0.

| Hallazgo | Severidad | Reproducido | Test | Arreglo | Commit |
|---|---|---|---|---|---|
| H1. Adaptador del lienzo: con `options["ua_ambient_W_K"] > 0` la red no arranca en el estacionario del PFD (dT/dt = 0,0151 K/s en el caso sintético), aunque su procedencia dice «condición inicial = estacionario del PFD» | Media | Sí | `test_h1_pfd_ambient_losses_keep_initial_steady_state` | La potencia de cada inventario suma UA · (T − T_amb) y lo declara en `assumptions` (`nodes.<id>.ambient_loss_compensation_W`) | 3801771 |
| H2. Adaptador del lienzo: opciones sin validar. Una residencia o masa mínima negativa se acepta y se sustituye en silencio por la masa mínima; `samples=0` lanza `ZeroDivisionError`; `samples=2.7` se trunca | Baja | Sí | `test_h2_pfd_invalid_options_are_rejected` (12 casos) | `_validate_options`: dominio de cada opción, `ValueError` con motivo | 2f42ba6 |
| H3. Adaptador del lienzo: el balance de masa solo se comprueba por bloque y con tolerancia 1e-9. Un intercambiador de dos lados con +1 % y −1 % por lado, o un inventario fijo con desbalance 1e-10, pasan el adaptador, y la red los rechaza con un `ValueError` interno («inventario fijo incompatible en E-1_tubos») en vez de `PFDTranslationError` | Baja | Sí | `test_h3_pfd_mass_balance_is_checked_per_inventory` (2 casos) | Balance por inventario fijo con la tolerancia de la red (1e-12 frente a la suma de caudales); motivo en `PFDTranslationError` | 447905e |
| H4. Piloto en red: en `dynamic-tank/v3`, `instrumentation.tracking_time_s` (solo afecta al PI deshabilitado) no aparece en `ignored_features`; solo se listaba en v2 | Baja (informativa) | Sí | `test_h4_pilot_v3_declares_ignored_tracking_time` | Se lista siempre que haya instrumentación | e81fabc |

### Detalle de los hallazgos

**H1.** `compile_flowsheet_to_network` calcula `heat_power_W` como la potencia
que reproduce las temperaturas del PFD en un equipo adiabático, y después pone
`ua_ambient_W_K` en cada nodo. Con UA > 0, la pérdida UA · (T − T_amb) queda sin
compensar y la red se aleja del estado inicial. El docstring del módulo y la
nota de procedencia de la red afirman que la condición inicial es el
estacionario. Se eligió compensar la pérdida (como hace un calentador que
mantiene la temperatura) en vez de cambiar la afirmación, porque el adaptador
existe para arrancar en ese estado. El aviso de duty sigue comparando la
potencia del equipo adiabático con el duty del PFD, como antes. El test
comprueba, en un caso con UA = 5 W/K y T_amb = 290 K, que la derivada inicial es
menor que 1e-12 K/s, que cada potencia es la del caso sin pérdidas más
UA · (T − T_amb) (rel. 1e-12) y que una corrida de 200 s deriva menos de
1e-8 K.

**H2.** `_option` y `options.get` tomaban los valores sin comprobarlos.
`max(throughput · tau, minimum)` convertía una residencia negativa en la masa
mínima, sin aviso, y el valor negativo quedaba registrado como `user`.
`duration / samples` dividía por cero con `samples=0`, e `int(2.7)` truncaba.
Ahora se rechaza cada opción fuera de dominio: residencias, masa mínima,
densidad, temperatura ambiente, factor de duración y duración deben ser
positivas y finitas; UA al ambiente, no negativo; `samples`, entero positivo;
las fracciones de llenado deben cumplir 0 < mínimo < inicial < máximo ≤ 1;
`holdup_kg` y `volume_m3`, objetos con valores positivos.

**H3.** El adaptador comprobaba Σ entradas = Σ salidas por bloque, con
tolerancia relativa 1e-9. Un intercambiador de dos lados de proceso se traduce
en dos inventarios fijos, y la red exige el balance de cada uno con tolerancia
1e-12 (`dynamic_network._check_fixed_inventories`). Ahora el adaptador comprueba
cada inventario fijo con la misma tolerancia y la misma escala que la red, así
que lo que el adaptador acepta lo acepta también la red. Los recipientes
(inventarios variables) mantienen la tolerancia 1e-9: un desbalance chico solo
los hace derivar lentamente. No cambia qué lienzos se traducen: los casos nuevos
que se rechazan ya fallaban antes, en la red.

**H4.** `compile_pilot_to_network` usaba `version == INSTRUMENTED_SCHEMA_VERSION`
para declarar ignorado `tracking_time_s`, pero el caso v3 también tiene
instrumentación. La red compilada no cambia; solo se completa `mapping`.

### Módulos sin hallazgos y qué se comprobó

- **`dynamic_network.py`.** La energía de cada puerto usa el Cp, la
  temperatura y el trazador del donante (inventario o frontera); cada
  transferencia se arma una vez y se reparte con signos opuestos; el libro
  externo solo suma fronteras y calor externo; un puerto parado da flujo
  exactamente cero; los límites de masa se ubican analíticamente por tramo de
  caudal constante; los de temperatura, con raíces terminales; los eventos son
  continuos por la derecha y se comprueban todos antes de integrar. Unidades SI
  en todo el módulo (kg/s, W, J, K).
- **`dynamic_network_components.py`.** Masa de cada celda = masa del lado / N;
  masa de pared por celda = `capacities[2N]` / Cp de la pared (el arreglo es
  [caliente]·N + [frío]·N + [pared]·N); en contracorriente el camino frío se
  invierte y las salidas se rotulan con el índice correcto; el caudal de los
  canales se recalcula en cada evento y exige entrada = salida; en v3, cada
  conexión une extremos del mismo fluido, los materiales por id solo difieren
  del fluido base cuando cambian las propiedades, y el libro por fluido recibe
  las filas antes de filtrar las celdas internas (por eso ve sus masas y los
  puertos de salida de los intercambiadores).
- **`dynamic_network_multifluid_examples.py`.** Las referencias rederivan
  capacidades y conductancias de la geometría; UA de efectividad–NTU con la
  pared completa (e/(k·A)) en serie con ambas películas.
- **`dynamic_heat_exchanger.py`.** La media pared aporta 2·k·A/e; la película y
  la media pared se combinan en serie sin desborde; la suma de las derivadas
  se telescopia a W_h (T_h,ent − T_h,sal) + W_c (T_c,ent − T_c,sal), que es el
  libro externo; el patrón de dispersión coincide con el lado derecho.
- **`dynamic_heat_exchanger_two_stream.py`.** El sistema 2×2 en x se rederivó
  desde las tres EDP (incluida la eliminación algebraica de la pared y el signo
  de la contracorriente); el anclaje de los modos propios y la forma cerrada de
  exp(M·L) son correctos; efectividad–NTU y salto inicial e^(−NTU) de Romie
  coinciden con su derivación. Los pesos de Talbot fijo y de Euler coinciden con
  las fórmulas de Abate–Valkó (2004) y Abate–Whitt (2006) tal como se
  transcriben en el módulo (transcrito; cotejo con la fuente pendiente: la red
  de la sesión no da acceso a los artículos). Sus tests las validan además con
  transformadas conocidas.
- **`dynamic_heat_exchanger_single_blow.py`.** Coordenadas ξ = G·x/(ṁ·cp·L) y
  τ = G·(t − x/u)/C_w rederivadas de las EDP; el núcleo con `ive` evita
  desbordes; τ = 0 da θ_f = e^(−ξ); el horizonte en segundos convierte τ con
  C_w/G = (C_w/C_f)·(L/u)/NTU.
- **`dynamic_pilot_network.py`** (aparte de H4). Cada término del piloto tiene
  su par en la red: calor de bomba = fracción · potencia de eje en v1; potencia
  hidráulica + fracción de pérdidas al depósito en v3; calentador saturado;
  pared como masa equivalente C/cp con su UA al ambiente; tope del tanque
  ρ·V; ambiente sin eventos.
- **`dynamic_thermal_loop.py`.** El depósito recibe ṁ·cp·(T_ret − T_dep) y la
  camisa lo opuesto; calor de bomba = P_hidr + f·(P_eje − P_hidr).
- **`dynamic_tank.py`.** La suma de las derivadas de energía de tanque, pared,
  camisa y depósito es igual a `dext` en v1 y v3; trazador y masa con sus
  libros; límites por raíces terminales; validación de entradas y eventos.
- **`dynamic_hydraulics.py`.** La intersección multiplicada por la apertura
  (Q = a·√ΔH / ‖(a·√k_b, a·√k_t, C/Kv)‖) es la ecuación de cargas sin dividir
  por la apertura; la conversión del Kv (bar, m³/h, agua de referencia) cancela
  ρ en la carga de la válvula; la potencia hidráulica es ρ·g·Q·H.

Pruebas: se recorrieron los tests de estos módulos (nombres y aserciones). No
se halló ninguno que afirme algo distinto de lo que comprueba; la revisión fue
de lectura, no un análisis de mutaciones.

### No confirmado

- **Límite de masa alcanzado justo en un evento.** Si un llenado lleva el
  inventario exactamente a su máximo en el instante de un evento que detiene el
  caudal, la red termina con `limit` (`A.maximum_inventory`) y el evento no se
  aplica. El piloto hace lo mismo (`tank_capacity`). Es coherente con tratar el
  límite como frontera terminal inclusiva; no se cambia.
- **Rejilla de salida con `np.arange`.** Con duración 1,1 s e intervalo 0,1 s,
  `arange` genera una muestra 1,1000000000000001 > duración. Nunca se registra
  y la muestra final se registra igual; la serie sale ordenada y sin
  duplicados.
- **Escala del libro por fluido (v3).** El residuo relativo usa
  max(|masa inicial|, ∫|caudal de frontera|, 1 kg). Con inventarios menores que
  1 kg el piso diluye el residuo; es una cuestión de sensibilidad, no un error,
  y la auditoría global del núcleo sigue activa.
- **Clasificación del soplo único.** Los casos usan parámetros propios bajo
  `published_reproduction`. La decisión está documentada en
  `docs/VERIFICACION_SOLVER_TRANSITORIO.md` (solución cerrada que solo depende
  de ξ y τ); es una cuestión de criterio, no de código, y no se toca aquí.

## Parte 2 (C7b): reactor, gravedad, presiones, cambio de fase, calibración e instrumentación

**Alcance.** `dynamic_reactor.py`, `dynamic_gravity_network.py`,
`dynamic_pressure_network.py`, `dynamic_phase_vessel.py`,
`dynamic_phase_network.py`, `dynamic_calibration.py`,
`dynamic_instrumentation.py`, `dynamic_measurements.py`, `dynamic_study.py` y
sus CLI (`dynamic_reactor_cli.py`, `dynamic_gravity_network_cli.py`,
`dynamic_pressure_network_cli.py`, `dynamic_phase_vessel_cli.py`,
`dynamic_calibration_cli.py`; la red v2 no tiene CLI propia y la de presiones
rechaza ese esquema).

**Pruebas.** `tests/test_revision_transitorio_c7b.py`: 15 pruebas; en la base
fallan 14 y pasa 1 (la que comprueba que el arreglo H4 no cambia el resultado
con entradas válidas). Son comprobaciones de consistencia interna contra
identidades exactas (balance de una unión, energía sensible ρ·q·c_p·(T − T_ref),
dominio de entradas); no reproducen datos publicados.

### Hallazgos

| # | Hallazgo | Severidad | Reproducido | Prueba | Arreglo | Commit |
|---|---|---|---|---|---|---|
| H1 | Presiones v1 y v2: el diagnóstico de especificación contaba una bomba con `speed_fraction = 0` como ley de carga, pero el solver siempre la bloquea (q = 0). Un caudal impuesto cuya única salida es esa bomba pasaba la validación (también si la parada es un evento); el solver algebraico informaba `converged` con un desbalance de 1e-3 m³/s (v1) o 5 kg/s (v2) y la corrida perdía masa hasta `balance_audit_failed` (residuo relativo 8,3e-3 en 50 s en v1; 6,3e-2 en masa y 2,8e-2 en energía en v2). | media | sí | `test_h1_*` (3) | `_open_head_law`: una bomba parada no une sus nodos; el caso es sobredeterminado al validar | `cab32af` |
| H2 | Presiones v1 y v2: en una isla sin referencia de presión con caudales impuestos balanceados (aceptada por el diagnóstico, como dice `docs/REDES_CON_PRESION.md`) las tuberías internas quedaban en q = 0 aunque los balances imponen el caudal: la unión aguas abajo quedaba estancada, exportaba energía nula y la corrida fallaba la auditoría de energía (residuo relativo 2,4e-2 en 50 s); `network_state` informaba `converged` con 1e-3 m³/s de desbalance. | media | sí | `test_h2_*` (4) | Una unión por isla sin referencia fija su carga (presión en v2) previa como calibre; los elementos llevan el caudal de los balances y las cargas siguen informándose como indeterminadas (`null`). Salvaguarda: una unión sin referencia con caudal neto no nulo deja el sistema sin convergencia. Tras el arreglo, el caso cierra masa en 3,9e-16 y energía en 5,1e-16. | `cab32af` |
| H3 | Presiones v1: `energy_flow_W` por elemento usaba `copysign(flujo, q)`; con líquido bajo la referencia de 273,15 K (la validación lo admite) el valor informado salía con el signo cambiado (+4,29e5 W en lugar de −4,29e5 W a 260 K). Solo afecta a la salida: balance y auditoría usan el flujo con su signo. | baja | sí | `test_h3_*` (1) | Signo de q aplicado al flujo con su signo. En v2 la entalpía IF97 es positiva en todo el dominio (≥ 6e-4 kJ/kg, comprobado en 273,16 K de 0,6 kPa a 100 MPa) y no se tocó | `36baf8a` |
| H4 | Reactor: `steady_states(config, inputs=...)` solo comprobaba las claves. Caudal o concentraciones negativas, temperaturas fuera de los límites, NaN, texto o booleanos pasaban; con caudal −1e-4 m³/s devolvía C_A = −2,5e16 mol/m³. La CLI no pasa `inputs`, así que afecta a la API. | baja | sí | `test_h4_*` (7) | Misma regla de dominio que las entradas y eventos del caso (`_check_inputs`) | `427bcc3` |

**Gates y golden.** Ningún número de gate cambia. Comparando el JSON de la base
y de la rama, campo por campo: reactor idéntico; presiones 10/10 y red
bifásica 8/8 con una sola diferencia, el texto del mensaje de
sobredeterminación tras evento, que ahora dice «con las válvulas cerradas y
las bombas paradas». No hay golden afectados.

**Documentación tocada.** `docs/REDES_CON_PRESION.md` (diagnóstico de
especificación: bomba parada, isla sin referencia con calibre) y
`docs/CAMBIO_DE_FASE.md` (una línea en el diagnóstico de v2).

### No confirmado

- **Funciones de evento que devuelven −1 si falla el estado** (presión, volumen
  de líquido y dominio IF97 en `dynamic_phase_vessel` y `dynamic_phase_network`).
  Si la evaluación termodinámica fallara justo en un punto donde se evalúan los
  eventos, se informaría un límite terminal que no ocurrió. No se reprodujo: el
  integrador evalúa el lado derecho en ese mismo estado antes de aceptar el paso,
  así que un fallo ahí aparece primero como `integration_failed`. Queda como
  riesgo teórico.
- **Fase estática de los puertos en la red v2.** El diagnóstico de zonas usa la
  fase declarada (domo = vapor, fondo = líquido) aunque un recipiente pase
  entero a líquido o a vapor durante la corrida; entonces una bomba en el fondo
  de un recipiente seco movería vapor sin que nadie lo diga. No se reprodujo con
  los límites de nivel y presión de los ejemplos, que paran antes. Es una
  limitación de alcance más que un error.

### Módulos revisados sin hallazgos

- **Gravedad** (`dynamic_gravity_network.py`): cada transferencia se ensambla una
  vez con signos opuestos; energía sensible referida a 273,15 K igual en estados
  y puertos; eventos terminales de nivel y temperatura con la dirección
  correcta; reinicio del reloj por segmento; `steady_levels` resuelve la
  cuadrática en √h con la forma estable.
- **Presiones v1, resto** (`dynamic_pressure_network.py`): factor de válvula
  K = 10⁵/(1000 g)·(3600/K_v)² comprobado contra la definición de K_v (no depende
  de ρ); carga H = z + p/(ρg) y presión de fondo p_gas + ρgh; colchón cerrado
  pVⁿ = cte con el volumen inicial; memoria del solver por vector exacto de
  niveles, vaciada en cada evento; jacobiana del punto de silla y pendiente
  acotada solo en la jacobiana.
- **Recipiente bifásico** (`dynamic_phase_vessel.py`): conversiones MPa→Pa y
  kJ/kg→J/kg en la frontera con IF97; u del estado y h de alimentación con la
  misma referencia IF97; metal referido a 273,15 K solo dentro de U (sin flujo);
  márgenes de los cuatro eventos de fase decrecientes a través de cero; el
  vapor sale con h_g y la purga con h_f en dos fases.
- **Red bifásica, resto** (`dynamic_phase_network.py`): residuo de elemento
  ρ g ΔH(w/ρ) − Δp − ρ g Δz con pendiente g·dΔH/dq; presión del fondo con las
  dos columnas; mezcla de entalpía y volumen específico por masa.
- **Reactor, resto** (`dynamic_reactor.py`): signo del calor de reacción
  (−ΔH·r·V), jacobiano analítico 2×2 y aumentado (13×13) término a término,
  libros de moles y energía con la misma referencia, eventos continuos por la
  derecha.
- **Calibración, estudio y mediciones** (`dynamic_calibration.py`,
  `dynamic_study.py`, `dynamic_measurements.py`): solo los ensayos de
  calibración entran al objetivo; jacobiana por diferencias en coordenadas
  escaladas, unilateral en las cotas; detección de fugas entre calibración y
  validación por huellas cruda, canónica y alineada; incertidumbres
  estrictamente positivas; interpolación sin extrapolar y retención por la
  izquierda de las acciones.
- **Instrumentación** (`dynamic_instrumentation.py`): la posición del actuador es
  la solución exacta de dx/dt = clip((c − x)/τ, −r_c, r_a) (tramo lineal hasta
  la distancia r·τ y luego exponencial) y la actualización del integral con
  seguimiento es la solución exacta de su EDO lineal con error retenido.
- **CLI**: códigos de salida coherentes con sus docstrings y protección de
  entradas y salidas existentes.

**Pruebas existentes.** No se encontraron pruebas que afirmen algo distinto de
lo que comprueban. Observación menor, no defecto:
`test_phase_change_is_continuous_in_inventory_and_state` mira solo la fila
posterior al cambio (x ≈ 0 y p = p_sat(T)); la continuidad con el estado
líquido previo queda implícita en la definición del evento.

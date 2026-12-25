# Revisión independiente del código transitorio (C7)

Revisión de código hecha sin fiarse de los documentos ni de los gates: se
leyó el código y cada sospecha se probó con un caso mínimo. Un hallazgo
reproducido lleva una prueba que falla en la base
(`claude/zen-pasteur-83xy9y-base-c`) y un commit propio con su arreglo. Lo que
no se pudo reproducir queda como «no confirmado», con el razonamiento.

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

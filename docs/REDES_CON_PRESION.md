# Redes líquidas con presiones nodales

`dynamic-pressure-network/v1` (C5a) es el primer modelo del repositorio cuyos
caudales salen de una red hidráulica algebraica: las presiones de las uniones
son incógnitas y cada caudal lo fija la diferencia de carga entre los extremos
de su elemento. Generaliza la red por gravedad (`REDES_POR_GRAVEDAD.md`), donde
cada descarga dependía solo del nivel del tanque donante. Es un módulo autónomo:
no modifica `dynamic_network.py`, `dynamic_gravity_network.py` ni
`dynamic_hydraulics.py`, y no se carga en el editor Qt.

La v2 del esquema (`dynamic-pressure-network/v2`, C5c) vive en otro módulo,
`dynamic_phase_network.py`: usa estas mismas leyes de elemento por unidad de
peso del fluido donante y agrega recipientes bifásicos de agua con IF97
(ver [CAMBIO_DE_FASE.md](CAMBIO_DE_FASE.md#acople-a-la-red-de-presiones-c5c)).

Toda la evidencia es **verificación teórica sintética**
(`synthetic_theoretical_verification`). No hay validación experimental ni se ha
ejecutado otro simulador para compararlo.

## Archivos

| Archivo | Función |
|---|---|
| `dynamic_pressure_network.py` | `validate_pressure_network`, `specification_report`, `solve_hydraulics`, `network_state`, `simulate_pressure_network(config, *, cancel=None)` |
| `dynamic_pressure_network_examples.py` | Casos reproducibles y referencias independientes (fórmulas cerradas, cuadratura, Hardy Cross, Kron + `expm`, linealización analítica) |
| `dynamic_pressure_network_cli.py` | Ejecución sin interfaz: JSON, CSV largo, `--check`, `--state` |
| `gate_dynamic_pressure_network.py` | Gate de aceptación; evidencia en `outputs/dynamic_pressure_network_gate.json` |
| `data/pressure_network_examples/` | `pressurized_drain`, `two_tanks_pipe`, `loop_network`, `pump_fill`, `events_plant` |

## Modelo

Líquido incompresible con ρ y Cp constantes; presiones absolutas; carga
piezométrica \(H = z + p/(\rho g)\).

**Nodos.**

* *Tanque* (con inventario): sección constante A, fondo a cota z, puerto en el
  fondo, \(H = z + h + p_{gas}/(\rho g)\). El gas va a presión fija (atmósfera o
  colchón regulado; un evento puede cambiarla) o es un colchón cerrado
  \(p\,V_g^{\,n} = p_0 V_{g0}^{\,n}\), con \(V_g = V - A h\) y \(1 \le n \le 1{,}67\).
* *Unión* (sin inventario): cota z; carga incógnita; balance de masa algebraico
  \(\sum q_{entra} = \sum q_{sale}\) y mezcla perfecta instantánea para energía y
  trazador.
* *Frontera de presión*: cota, presión, temperatura y trazador prescritos.

**Elementos** (caudal q positivo del origen al destino; \(\Delta H = H_o - H_d\)).

| Elemento | Ley |
|---|---|
| Tubería | \(\Delta H = k\,q\lvert q\rvert^{n-1} + r\,q\), con \(1\le n\le 2\) (n ≠ 2 solo con r = 0, p. ej. Hazen-Williams 1,852) |
| Válvula | \(\Delta H = K\,q\lvert q\rvert/a^2\), \(K = (10^5/(1000\,g))(3600/K_v)^2\), característica inherente lineal en la apertura a; a = 0 cierra (q = 0). Misma convención que `dynamic_hydraulics` |
| Bomba | \(H_d - H_o = H_0 s^2 - k_p q\lvert q\rvert\), retención ideal (q ≥ 0); fuera de la envolvente `max_flow·s` la corrida no informa éxito |
| Caudal impuesto | q fijo (bomba volumétrica, demanda); no aporta ecuación de carga |

**Formulación DAE.** Estados diferenciales: masa, energía sensible y trazador de
cada tanque. Algebraicas: caudal de cada elemento con ley de carga y carga de
cada unión. El sistema es semiexplícito de índice 1: la jacobiana de las
ecuaciones algebraicas respecto de sus incógnitas es la matriz punto de silla
\(\begin{bmatrix}D & B^T\\ B & 0\end{bmatrix}\) (D = dR/dq, B = incidencia de
uniones), no singular cuando cada isla de uniones tiene referencia de presión.
Se **reduce explícitamente**: cada evaluación del lado derecho resuelve el
sistema algebraico con los inventarios actuales, de modo que todo estado
aceptado es consistente por construcción.

**Solver algebraico.** Formulación de gradiente global (Todini y Pilati, 1988):
Newton sobre caudales y cargas, búsqueda lineal de Armijo con residuos
escalados por su piso alcanzable y arranque en caliente. Los balances de unión
son lineales: tras un paso completo cierran a redondeo (el gate mide
desbalance 0 o 2·10⁻¹⁹ m³/s) y una rama sin salida lleva caudal exactamente
cero. Las bombas usan un conjunto activo (bloqueada ⇒ q = 0; se desbloquea si
la elevación requerida cae bajo \(H_0 s^2\)). Los elementos entre dos nodos de
carga fija usan la ley inversa explícita. Junto a q = 0, las leyes sin término
lineal tienen dR/dq = 0: solo la jacobiana se acota (pendiente a 10⁻¹⁰ m de
carga); los residuos son exactos.

**Memoria del solver algebraico.** La jacobiana por diferencias del integrador
perturba energía, trazador y libro mayor con incrementos de hasta atol·√ε a
nivel fijo. Con arranque en caliente, dos soluciones del mismo nivel alcanzadas
desde puntos distintos difieren en los últimos bits, y ese redondeo dividido
por un incremento diminuto corrompía la jacobiana: con BDF y rtol = 10⁻⁶ el
vaciado presurizado perdía 1,4 % de la masa del libro mayor y el nivel se
desviaba 7,8 %. Se reusa la solución idéntica para un vector de niveles
idéntico (últimos 16); con eso el mismo caso da 4,3·10⁻⁹ y residuo 10⁻¹⁶. Es
un hallazgo del producto, registrado aquí y en el código.

**Eventos** (continuos por la derecha): apertura de válvula, velocidad de
bomba, caudal impuesto, presión/temperatura/trazador de frontera y presión de
un gas fijo. Tras cada evento se reinicializan las algebraicas desde los
inventarios (continuos) y se registra el residuo en `audit.initializations`.
Paradas terminales: nivel mínimo y máximo, temperatura y **presión mínima en
uniones** (`simulation.min_pressure_Pa`; el modelo no representa cavitación ni
vaporización, así que la presión mínima es un límite de validez). Una presión
inicial bajo el mínimo se rechaza.

**Diagnóstico de especificación** (`specification_report`, `--check`). Las
islas son grupos de nodos unidos por elementos con ley de carga. Sin tanque ni
frontera en la isla, sus cargas no están determinadas (**subdeterminado**) y
sus caudales impuestos deben balancear exactamente; si no, **sobredeterminado**
(sin solución). Se revisa la topología estática, el estado inicial y el estado
tras cada evento: un cierre de válvulas o una parada de bomba (con
`speed_fraction` = 0 la bomba queda siempre bloqueada, q = 0) que deja una isla
sin referencia se acepta solo si sus caudales impuestos balancean, y sus cargas
se informan como indeterminadas (`null`). Los elementos de esa isla llevan el
caudal que imponen sus balances: el solver fija la carga previa de una unión de
la isla como calibre y comprueba que su balance cierre; una unión sin referencia
con caudal neto no nulo deja el sistema sin convergencia (revisión C7b,
`docs/REVISION_TRANSITORIO_C7.md`). Una unión sin elementos o una red sin referencias se
rechazan. El informe cuenta incógnitas y ecuaciones (cargas = balances,
caudales libres = leyes).

## Criterios del gate y resultados

`python gate_dynamic_pressure_network.py --out outputs/dynamic_pressure_network_gate.json --overwrite` (salida 0, 10/10).

| Check | Referencia independiente | Tolerancia | Medido |
|---|---|---|---|
| `pressurized_tank_drain_exact` | \(t = A[2k(q_0-q) + r\ln(q_0/q)]\) con k = k_tubería + K/a²; tubería, unión y válvula en serie | nivel <1e-8 rel.; parada <1e-8 rel. | 7,1e-12; 8,2e-13 (712,94 s) |
| `closed_gas_drain_quadrature` | \(t(h)=\int A/q\,dh\) por `quad` (epsrel 1e-13) con pV = cte | nivel y parada <1e-7 rel.; pV <1e-12 | 4,1e-9; 1,1e-9; 2,2e-16 |
| `two_tanks_pipe_exact` | igualación de cargas, \(A_{eq} = (1/A_1+1/A_2)^{-1}\), mismo t(q) | ΔH <1e-8 de ΔH₀; masa y energía cerradas <1e-13 / 1e-12 | 9,5e-10; 1,5e-15; 1,7e-16 |
| `looped_network_hardy_cross` | Hardy Cross por mallas (2 mallas + pseudo-lazo entre embalses), escrito aparte | caudal <1e-10 del pico; carga <1e-9 m | 2,0e-14; 1,6e-13 m (115 iteraciones HC, 5 Newton) |
| `pump_curve_intersection_and_fill` | `dynamic_hydraulics.solve_circuit` (otro módulo) y llenado \(\sqrt{c-h}\) lineal en t | caudal <1e-10 rel.; altura <1e-8 m; nivel <1e-8 | 6,2e-16; 3,6e-15 m; 1,9e-15 |
| `linear_network_kron_expm` | reducción de Kron de las conductancias y `expm` de la matriz afín aumentada | nivel <1e-8 rel. | 7,2e-10 |
| `closed_gas_pump_linearised_step` | jacobiana analítica (bomba, gas n = 1,4, tubería y válvula cuadráticas) y `expm` | estacionario por construcción <1e-15 m³/s; <1 % de la variación; cociente 1 %/0,5 % en [3,6; 4,4] | 3,5e-18; 0,32 % y 0,50 %; 4,01 y 4,00 |
| `events_consistent_initialization` | reinicialización tras cada evento; reposo final con cargas iguales | desbalance <1e-8 m³/s; reposo <1e-12 m³/s; ΔH <1e-9 m | 0; 0; 0 |
| `incompatible_specifications_diagnosed` | cuatro especificaciones mal planteadas; los 5 ejemplos bien planteados | mensaje específico | 4/4 |
| `bdf_radau_and_refinement` | mismas referencias, rtol 1e-6 frente a 1e-11 | cada método <1e-4; refinado ≤ max(1e-9, BDF/5) | vaciado 4,3e-9 → 2,6e-14; dos tanques 6,8e-7 → 6,1e-11; red lineal 1,8e-7 → 7,3e-12 |

En todas las corridas el residuo relativo de conservación es ≤ 1,5·10⁻¹⁵
(umbral 10⁻¹⁰) y el desbalance de uniones ≤ 2·10⁻¹⁹ m³/s (umbral relativo
10⁻¹²).

## Clasificación

| Caso | Clasificación |
|---|---|
| Vaciado presurizado, colchón cerrado, dos tanques, llenado por bomba, red lineal, planta linealizada, planta con eventos | `analytical_limit` |
| Red mallada de dos embalses | `analytical_limit`: red y coeficientes **propios**, con la forma de los ejemplos de libro de Hardy Cross. No se transcribió ningún ejemplo publicado; el cotejo con una red publicada queda pendiente. |
| Bomba contra `solve_circuit` | `analytical_limit`; es una comparación entre dos módulos del mismo repositorio, no entre simuladores |

## Uso

```console
python dynamic_pressure_network_cli.py --example loop_network --write-example caso.json
python dynamic_pressure_network_cli.py caso.json --check
python dynamic_pressure_network_cli.py caso.json --state
python dynamic_pressure_network_cli.py caso.json --out corrida.json --csv nodos.csv
python -m pytest tests/test_dynamic_pressure_network*.py -q --timeout=180
```

Códigos de salida: 0 completado o comprobado; 1 parada física o numérica
(nivel, temperatura, presión mínima, envolvente de bomba; conserva la
evidencia); 2 error de entrada, especificación incompatible o E/S; 130
interrupción.

## Límites

* Sin inercia del fluido: no hay golpe de ariete ni oscilación de masa en
  tuberías largas (las ecuaciones de tubería son cuasiestacionarias).
* Líquido incompresible; sin cavitación, NPSH ni vaporización: la presión mínima
  es un límite terminal, no un modelo.
* Tanques de sección constante con puerto en el fondo; gas ideal politrópico sin
  intercambio de masa con el líquido; sin cambio de fase. Los recipientes de
  agua con cambio de fase entran en la red `dynamic-pressure-network/v2`
  (C5c, `dynamic_phase_network.py`), descrita en
  [CAMBIO_DE_FASE.md](CAMBIO_DE_FASE.md#acople-a-la-red-de-presiones-c5c); la
  v1 no cambia.
* Bombas con curva cuadrática de un solo parámetro, sin potencia en el balance
  térmico ni inercia del rotor; válvulas sin dinámica de actuador.
* Adiabático, un solo líquido con ρ y Cp constantes; mezcla perfecta.
* Sin control, sensores ni diálogo Qt.
* Una corrida completada verifica el problema declarado; no acredita una planta.

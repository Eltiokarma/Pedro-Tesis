# Redes de tanques con descarga por gravedad

`dynamic-gravity-network/v1` es el primer modelo del repositorio cuyo caudal
depende del estado: cada descarga la fija el nivel del tanque que la origina.
Sigue siendo un problema de valor inicial explícito (EDO), sin ecuaciones
algebraicas de presión ni DAE. Es un módulo autónomo; no modifica
`dynamic_network.py` ni `dynamic_hydraulics.py` y no se carga en el editor Qt.

Toda la evidencia es **verificación teórica sintética**
(`synthetic_theoretical_verification`). No hay validación experimental ni se ha
ejecutado otro simulador para compararlo.

## Archivos

| Archivo | Función |
|---|---|
| `dynamic_gravity_network.py` | `validate_gravity_network`, `simulate_gravity_network(config, *, cancel=None)`, `steady_levels(config)` |
| `dynamic_gravity_network_examples.py` | Casos reproducibles y referencias independientes (fórmulas cerradas, `expm`) |
| `dynamic_gravity_network_cli.py` | Ejecución sin interfaz: JSON, CSV largo, `--check`, `--steady` |
| `gate_dynamic_gravity_network.py` | Gate de aceptación; evidencia en `outputs/dynamic_gravity_network_gate.json` |
| `data/gravity_network_examples/` | `torricelli.json`, `quadruple_tank_minimum_phase.json`, `linear_cascade.json` |

## Ecuaciones

Un líquido incompresible con ρ y Cp comunes y constantes. Cada tanque *i* es
atmosférico, de sección constante A<sub>i</sub> y mezcla perfecta. Se integran
masa, energía sensible (referencia 273,15 K) y trazador pasivo:

\[
h_i=\frac{M_i}{\rho A_i},\qquad
\frac{dM_i}{dt}=\rho\Big(\sum q_{in}-\sum q_{out}\Big),\qquad
\frac{dE_i}{dt}=\sum \rho q\,C_p(T_{donante}-T_{ref}),\qquad
\frac{dZ_i}{dt}=\sum \rho q\,z_{donante}.
\]

Leyes de descarga libre desde el tanque *i*:

* Orificio: \(q=a\sqrt{2gh_i}\). `effective_area_m2` es el área efectiva y ya
  incluye el coeficiente de descarga C<sub>d</sub>; no hay un C<sub>d</sub> separado.
* Lineal (opcional, para referencias con `expm`): \(q=h_i/R\), `resistance_s_m2` en s/m².

La descarga va a otro tanque (`target`) o al exterior (`target: null`) y **no
depende del nivel aguas abajo**: no se modelan orificios sumergidos ni inversión
de flujo. Una bomba impone un caudal volumétrico `volumetric_flow_m3_s` desde una
fuente (con T y trazador prescritos) y lo reparte con fracciones γ que suman 1
(tolerancia 1e-12). Cada transferencia se ensambla **una vez** y se aplica con
signos opuestos a donante y receptor; el libro mayor externo solo ve las
aspiraciones de bomba y las descargas al exterior. La auditoría integra ese
libro mayor y exige residuo relativo global de masa, energía y trazador <1e-9
en el gate.

Eventos (tiempos crecientes, convención continua por la derecha): caudal y
reparto de bombas, temperatura y trazador de fuentes. Paradas terminales
diagnosticadas: nivel mínimo (vaciado), nivel máximo (rebose) y límites de
temperatura. La cancelación y el límite de evaluaciones conservan las muestras
calculadas y nunca informan éxito. Cada tramo entre eventos reinicia su reloj
local en cero (el modelo es autónomo); así un primer paso diminuto tras una
discontinuidad no se pierde en el espaciado de coma flotante del tiempo absoluto.

`steady_levels(config)` resuelve el estacionario de forma cerrada en orden
topológico: \(Q=\sum a_k\sqrt{2g}\,\sqrt h+\sqrt h^{\,2}\sum 1/R_k\), cuadrática
en √h. Rechaza ciclos de descarga y tanques con entrada sin salida; no aplica los
límites de nivel.

## Caso publicado: cuádruple tanque de Johansson (P−)

Fuente: K. H. Johansson, "The Quadruple-Tank Process: A Multivariable Laboratory
Process with an Adjustable Zero", *IEEE Trans. Control Systems Technology*
8(3):456–465, 2000. Punto de operación de fase mínima P−.

**Valores transcritos; cotejo con la fuente primaria pendiente.** Por eso el caso
se clasifica `documented_adaptation`, no `published_reproduction`. Además son
propios: niveles iniciales, altura útil de 0,20 m, agua a 293,15 K y trazador.

| Parámetro | Artículo | SI en el caso |
|---|---|---|
| A1 = A3 | 28 cm² | 2,8e-3 m² |
| A2 = A4 | 32 cm² | 3,2e-3 m² |
| a1 = a3 | 0,071 cm² | 7,1e-6 m² |
| a2 = a4 | 0,057 cm² | 5,7e-6 m² |
| g | 981 cm/s² | 9,81 m/s² |
| k1, k2 | 3,33; 3,35 cm³/(V·s) | — |
| v1 = v2 | 3,00 V | — |
| q1 = k1 v1, q2 = k2 v2 | 9,99; 10,05 cm³/s | 9,99e-6; 1,005e-5 m³/s |
| γ1, γ2 | 0,70; 0,60 | fracciones del reparto |
| h1..h4 publicados | 12,4; 12,7; 1,8; 1,4 cm | comparación |
| T1..T4 publicados | 62; 90; 23; 30 s | comparación |

Topología: bomba 1 → γ1 al tanque 1 y 1−γ1 al tanque 4; bomba 2 → γ2 al tanque 2
y 1−γ2 al tanque 3; 3 → 1; 4 → 2; 1 y 2 al exterior. La bomba se representa solo
por su caudal k·v: no hay tensión, curva ni saturación.

Estacionario cerrado: \(h_4=((1-γ_1)q_1/a_4)^2/2g\),
\(h_3=((1-γ_2)q_2/a_3)^2/2g\), \(h_1=((γ_1q_1+(1-γ_2)q_2)/a_1)^2/2g\),
\(h_2=((γ_2q_2+(1-γ_1)q_1)/a_2)^2/2g\), y \(T_i=(A_i/a_i)\sqrt{2h_i/g}\).

| Tanque | h modelo (cm) | h publicado (cm) | diferencia | T modelo (s) | T publicado (s) |
|---|---|---|---|---|---|
| 1 | 12,263 | 12,4 | 1,1 % | 62,36 | 62 |
| 2 | 12,783 | 12,7 | 0,65 % | 90,63 | 90 |
| 3 | 1,634 | 1,8 | **9,2 %** | 22,76 | 23 |
| 4 | 1,409 | 1,4 | 0,65 % | 30,09 | 30 |

**Discrepancia conocida en h3.** Con los parámetros transcritos, h3 = 1,63 cm,
no 1,8 cm; el T3 = 23 s publicado sí es coherente con 1,63 cm (1,8 cm daría
≈23,9 s). No se ajustan parámetros: el gate informa la diferencia de h3 sin
exigirla y exige el 2 % solo en h1, h2 y h4. La causa (errata, redondeo o
transcripción) queda abierta hasta cotejar la fuente primaria.

## Criterios del gate y resultados

`python gate_dynamic_gravity_network.py --out outputs/dynamic_gravity_network_gate.json --overwrite`

| Check | Referencia independiente | Tolerancia | Medido |
|---|---|---|---|
| `torricelli_exact` | √h = √h0 − (a/2A)√(2g) t; parada analítica en h = 0,05 h0 | nivel <1e-7 rel.; parada <1e-6 rel. | 8,6e-16; 0 |
| `quadruple_tank_minimum_phase_steady_state` | estacionario cerrado de Johansson | simulado <1e-6; `steady_levels` <1e-10; h1,h2,h4 ±2 %; T ±1 s | 1,7e-15; 6,2e-16; ≤1,1 %; ≤0,63 s |
| `quadruple_tank_linearised_step` | `expm` de la matriz linealizada del artículo (diagonal −1/T_i, acoples A3/(A1T3), A4/(A2T4)) | <1 % de la variación; cociente de errores 1 %/0,5 % en [3,6; 4,4] | 0,50 % (tanque 4); cociente 4,00 |
| `linear_cascade_expm` | `expm` de la matriz afín aumentada | <1e-7 rel. | 1,2e-9 |
| `steady_level_tracer_and_energy` | exponencial τ = m/ṁ con niveles estacionarios y escalón en la fuente | <3e-6 fracción; <2e-4 K | 5,2e-9; 2,1e-7 K |
| `bdf_radau_and_refinement` | mismas referencias, rtol 1e-6 frente a 1e-11 | refinado ≤ max(1e-9, BDF/5); cada método <1e-4 | cascada 6,5e-7 → 7,9e-11; mezcla 5,0e-7 → 2,8e-11 |

El tanque 3 no responde a un escalón en la bomba 1 y se excluye del error
relativo del escalón (queda registrado). En Torricelli, h(t) es un polinomio de
grado 2 que BDF integra casi exactamente: el error en redondeo verifica el
ensamblado, la ley de descarga y la localización del evento terminal, pero no
estresa el integrador; esa función la cumplen la cascada lineal y la mezcla.

## Clasificación

| Caso | Clasificación |
|---|---|
| Torricelli, cascada lineal, mezcla con niveles estacionarios | `analytical_limit` |
| Cuádruple tanque P− | `documented_adaptation` (valores transcritos sin cotejo primario; condiciones iniciales y altura propias) |

## Uso

```console
python dynamic_gravity_network_cli.py --example quadruple_tank_minimum_phase --write-example caso.json
python dynamic_gravity_network_cli.py caso.json --check
python dynamic_gravity_network_cli.py caso.json --steady
python dynamic_gravity_network_cli.py caso.json --out corrida.json --csv niveles.csv
python -m pytest tests/test_dynamic_gravity_network*.py -q --timeout=90
```

Códigos de salida: 0 completado o comprobado; 1 parada física o numérica
(incluido el vaciado o rebose, que conserva la evidencia); 2 error de entrada o
E/S; 130 interrupción.

## Límites

* Sin curvas de bomba, NPSH ni saturación: el caudal de bomba es prescrito.
* Sin fricción en tuberías, pérdidas menores ni inercia del fluido en la descarga.
* Sin presiones de gas: tanques atmosféricos abiertos.
* Sin orificios sumergidos ni dependencia del nivel aguas abajo; sin inversión de flujo.
* Sin red hidráulica algebraica ni solver de presiones nodales; sin DAE.
* Sin control, sensores ni diálogo Qt; sin pérdidas térmicas ni calentadores.
* Sección constante; un solo líquido con ρ y Cp constantes; mezcla perfecta.
* Una corrida completada verifica el problema declarado; no acredita una planta.

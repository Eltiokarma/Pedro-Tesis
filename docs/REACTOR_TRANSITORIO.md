# Reactor agitado transitorio con cinética y energía acopladas

`dynamic-reactor/v1` modela un tanque agitado de líquido, de volumen constante,
con una reacción irreversible A→B de orden n, constante de Arrhenius, balance de
energía con alimentación, calor de reacción, camisa de temperatura prescrita y
calor externo. Con caudal nulo es un reactor por lotes. Incluye API, CLI,
eventos programados, parada diagnosticada por límites de temperatura, libros de
auditoría de moles y de energía, y un gate de verificación independiente.

**Estado:** verificación teórica sintética (`synthetic_theoretical_verification`).
No se validó contra mediciones ni se ejecutó otro simulador. El caso de Seborg et
al. es una **adaptación documentada**: sus parámetros se transcribieron y falta
cotejarlos con la fuente primaria. No se declara reproducida ninguna curva
publicada. El gate (`dynamic-reactor-verification/v2`) sale con **código 0** y
cumple **7/7** checks. Tres de ellos están revisados respecto de la
especificación original, que tal como se escribió se cumplía en 4 de 7. Cada
revisión conserva el criterio original, su valor medido y `met: false`, sin
relajar ninguna tolerancia (ver «Criterios revisados respecto de la
especificación original»).

Archivos: `dynamic_reactor.py` (modelo, validación, `steady_states`),
`dynamic_reactor_examples.py` (casos y referencias independientes),
`dynamic_reactor_cli.py`, `gate_dynamic_reactor.py`,
`outputs/dynamic_reactor_gate.json` y `data/reactor_examples/`.

## Ecuaciones (SI)

Estados: C_A y C_B [mol/m³] y T [K]. Con D = q/V:

\[
\frac{dC_A}{dt}=D(C_{A,in}-C_A)-r,\qquad
\frac{dC_B}{dt}=D(C_{B,in}-C_B)+r,\qquad
r=k_0\,e^{-(E/R)/T}\,C_A^{\,n}
\]

\[
\rho C_p V\frac{dT}{dt}=\rho C_p q\,(T_{in}-T)+(-\Delta H)\,r\,V+UA\,(T_c-T)+Q_{ext}.
\]

ρ, Cp, ΔH, UA y V son constantes; el caudal de entrada iguala al de salida.
Para el cálculo se usa r = k·max(C_A, 0)^n; C_A no se vuelve negativa en la
solución exacta y la auditoría informa el mínimo registrado.

| Campo JSON | Símbolo | Unidad |
|---|---|---|
| `reactor.volume_m3` | V | m³ |
| `reactor.density_kg_m3`, `reactor.cp_J_kg_K` | ρ, Cp | kg/m³, J/(kg·K) |
| `reactor.ua_W_K` | UA | W/K |
| `kinetics.order` | n (1 ≤ n ≤ 3) | — |
| `kinetics.pre_exponential_factor_SI` | k₀ | (mol/m³)^(1−n)/s |
| `kinetics.activation_temperature_K` | E/R | K |
| `kinetics.heat_of_reaction_J_mol` | ΔH (negativo = exotérmica) | J/mol |
| `inputs.flow_m3_s` | q | m³/s |
| `inputs.feed_concentration_A_mol_m3`, `..._B_...` | C_A,in, C_B,in | mol/m³ |
| `inputs.feed_temperature_K`, `inputs.coolant_temperature_K` | T_in, T_c | K |
| `inputs.external_heat_W` | Q_ext | W |

La energía de activación se da como E/R para no introducir redondeo de R.
La validación rechaza claves desconocidas o faltantes, números no finitos o
booleanos y valores fuera de dominio, y revisa todos los eventos antes de
integrar. También rechaza casos cuyas tasas o integrales máximas desbordarían.

## Eventos, límites y auditoría

Los eventos cambian cualquier subconjunto de `inputs` en un instante exacto;
la integración se reinicia en ese instante y la muestra del evento ya lleva las
entradas nuevas (convención continua por la derecha). `min_temperature_K` y
`max_temperature_K` son eventos terminales: la simulación se detiene en el
cruce con `status="limit"`, `stop_reason` `temperature_low`/`temperature_high`,
un evento `terminal_limit` y un diagnóstico textual. El estado no se recorta.
La cancelación devuelve `status="cancelled"` y el agotamiento del presupuesto de
evaluaciones `evaluation_budget_exceeded`; ninguno cuenta como éxito.

Junto con el modelo se integran diez libros: moles de A y B que entran y salen,
avance ∫rV dt, entalpías de entrada y salida ∫ρCp q (T − 298,15 K) dt, calor de
reacción ∫(−ΔH)rV dt, calor de camisa ∫UA(T_c − T) dt y ∫Q_ext dt. En cada muestra
se audita A, B, A+B y energía; un residuo relativo mayor que 1e-8 convierte una
corrida exitosa en `balance_audit_failed`. El integrador (BDF o Radau) recibe el
jacobiano analítico del sistema aumentado.

`steady_states(config)` enumera estacionarios con brentq sobre el balance de
energía, eliminando C_A(T) (fórmula cerrada para n=1 y brentq interno para n≠1).
Clasifica cada raíz con los autovalores del jacobiano analítico 2×2 de (C_A, T).
C_B no retroalimenta y aporta el autovalor −q/V. Las raíces tangentes o más
cercanas que el paso de malla pueden omitirse. Con q=0 y UA=0 no hay estacionario
aislado y la función lo rechaza.

## Caso de Seborg et al. y conversión a SI

Fuente: Seborg, Edgar, Mellichamp y Doyle, *Process Dynamics and Control*,
cap. 2, CSTR no isotermo. Valores transcritos de memoria; cotejo con la fuente
primaria pendiente. Clasificación `documented_adaptation`.

| Publicado | SI usado |
|---|---|
| q = 100 L/min | 1,6667e-3 m³/s |
| V = 100 L | 0,1 m³ |
| C_Ai = 1 mol/L | 1000 mol/m³ |
| T_i = 350 K, T_c = 300 K | igual |
| ρ = 1000 g/L | 1000 kg/m³ |
| Cp = 0,239 J/(g·K) | 239 J/(kg·K) |
| −ΔH = 5e4 J/mol | ΔH = −5e4 J/mol |
| E/R = 8750 K | igual |
| k₀ = 7,2e10 min⁻¹ | 1,2e9 s⁻¹ |
| UA = 5e4 J/(min·K) | 833,33 W/K |

Se añaden C_B, los límites de parada (250 y 500 K), la duración y las
tolerancias del integrador (rtol = 1e-10, atol = 1e-12, elegidas por estudio de
convergencia; ver «Supuestos y límites»). El nominal publicado (C_A = 0,5 mol/L, T = 350 K, k(350 K) = 0,99993 min⁻¹)
no es raíz exacta: deja un residuo de energía de unos −175 J/min por el redondeo
de k. La raíz algebraica cercana está en 350,0055 K y 0,49992 mol/L.

### Estabilidad del nominal

Con T_c = 300 K hay tres estacionarios en [300, 450] K:

| T [K] | C_A [mol/m³] | Traza [1/min] | Det [1/min²] | Autovalores [1/min] | Tipo |
|---|---|---|---|---|---|
| 324,4754 | 877,25 | −2,098 | 1,391 | −1,049 ± 0,539i | foco estable |
| 350,0055 | 499,92 | +2,380 | −1,287 | −0,454; +2,834 | silla (inestable) |
| 369,7049 | 208,76 | +2,715 | 4,215 | +1,357 ± 1,540i | foco inestable |

La traza estimada de +2,4 min⁻¹ se confirma (+2,38), pero el nominal no es un
foco ni un nodo inestable: es un **punto de silla** (determinante negativo).
Desde ±(0,01 mol/L, 1 K) las dos trayectorias, con BDF y con Radau, convergen al
foco estable inferior (324,48 K). No aparece un ciclo límite con T_c = 300 K.

Con T_c = 290 K el único estacionario es un nodo estable de 312,656 K.

Con T_c = 305 K hay exactamente una raíz dentro de la cota a priori de la
temperatura estacionaria, [(D·T_in+γ·T_c)/(D+γ), lo mismo + β·D·C_A,in/(D+γ)] =
[319,55; 387,21] K: es un foco inestable de 378,07 K (traza +0,587 1/min,
det +11,80 1/min², autovalores 0,293 ± 3,422i 1/min). La trayectoria converge a
un **ciclo límite**. La órbita de referencia se calcula con `solve_bvp` en
s = t/P, con P incógnita, y(0) = y(1) y la fase fijada por dT/dt(0) = 0, sobre un
RHS escrito aparte del de producción. Converge con status 0 y tol = 1e-8:
P = 131,574033 s, T_max = 405,453555 K y T_min = 362,450523 K. El periodo con
tol = 1e-6 difiere en 1,7e-10 relativo. El multiplicador de Floquet no trivial,
por la fórmula de Liouville, es μ = exp(∮ tr J dt) = exp(−2,3176) ≈ 0,0985, de
modo que el ciclo es orbitalmente estable. BDF y Radau de producción, muestreados
cada 0,125 s entre 1800 y 3600 s (13 ciclos), coinciden con la órbita: el
periodo con un error ≤ 1,3e-7 relativo y los extremos con ≤ 3,0e-6 K.
Cautelas: el ciclo es un resultado propio de la adaptación, no una curva
publicada; los parámetros se transcribieron y su cotejo con la fuente primaria
sigue pendiente.

## Criterios del gate

`python gate_dynamic_reactor.py --out outputs/dynamic_reactor_gate.json --overwrite`.
Las referencias no usan el RHS, el validador, el jacobiano ni `steady_states` de
producción: son raíces algebraicas, jacobiano analítico, expm, fórmula cerrada y
cuadratura reconstruidos en `dynamic_reactor_examples.py`.

| # | Check | Referencia | Medido | Tolerancia | Resultado |
|---|---|---|---|---|---|
| 1 | `seborg_published_nominal` | raíz brentq | ΔC_A = 8,2e-5 mol/L; ΔT = 5,5e-3 K; Δk(350) = 2,0e-6 min⁻¹; API vs referencia 1,1e-13 K | 1e-3 mol/L; 0,05 K; 5e-5; 1e-8 K | cumple |
| 2 | `seborg_multiplicity_and_stability` | raíces y autovalores | 3 raíces (estable, silla, inestable); final vs raíz inferior ≤ 5,7e-12 K; residuo estacionario ≤ 4,0e-13 | 2e-4 K; 1e-6; 1e-8 | cumple |
| 3 | `linear_response_vs_expm` (revisado) | expm(J t)·δx₀ en la silla, 30 s | central δ=1e-4: 8,3e-5 (C_A) y 9,2e-5 (T); cocientes al pasar a δ/2: central 4,00 y unilateral 2,01 | 1e-3; [3,5; 4,5]; [1,8; 2,2] | cumple |
| 4 | `isothermal_first_order_limit` | fórmula cerrada | 4,8e-10 (BDF), 1,1e-10 (Radau), 3,1e-10 (refinado); deriva de T = 0 | 1e-6 relativo | cumple |
| 5 | `adiabatic_batch_invariant` | invariante y cuadratura | invariante 3,6e-13 K; T final − 325 K = 6,8e-13 K; C_A vs cuadratura 3,6e-8; T vs cuadratura 9,0e-7 K | 2e-4 K; 1e-6 | cumple |
| 6 | `bdf_radau_and_refinement` (revisado) | BDF vs Radau con la configuración del ejemplo; refinamiento; autoconvergencia | salida de la silla: 7,3e-6 K y 3,9e-8; escalón a 290 K: 1,2e-7 K y 7,4e-10; barrido monótono con reducción ×60; refinamiento del lote ×59; isotermo en el piso de 3,1e-10 | 2e-4 K; 1e-6; ×5 | cumple |
| 7 | `coolant_steps_root_and_limit_cycle` (revisado; antes `coolant_steps_vs_algebraic_roots`) | raíz algebraica (290 K); órbita BVP y Floquet (305 K) | 290 K: 1,7e-13 K; 305 K: \|ΔP\|/P ≤ 1,3e-7, extremos ≤ 3,0e-6 K, μ = 0,0985, separación 49,8 K | 2e-4 K; 1e-6; 0 < μ < 1; 1 K | cumple |

Los escalones de T_c arrancan en la raíz intermedia (nominal) y cambian a 60 s.
Los valores se registran sin declarar «curva publicada reproducida»
(`published_curve_reproduced: false`).

### Criterios revisados respecto de la especificación original

Ningún umbral de aceptación cambió (1e-3, 2e-4 K, 1e-6, ×5). Cada check
revisado lleva en el JSON un bloque `criterion_revision`, con el criterio
original (`met: false` y valor medido), el criterio revisado, la clase del
motivo, `tolerance_relaxed: false` y la fecha 2026-12-15. En la raíz,
`original_specification` registra 4/7 criterios cumplidos tal como se escribieron.

| Check | Criterio original | Valor medido | Motivo y clase | Criterio nuevo | Valor medido nuevo |
|---|---|---|---|---|---|
| 3 | Desviación unilateral x(+δ)−x_base con δ = 1e-4 contra expm(J t)·δx₀: error < 1e-3 y caída O(δ²) | 8,9e-3 (cociente 2,01) | `specification_estimate_error`. El estimador unilateral incluye el término cuadrático de la curvatura de Arrhenius en la silla | Mismos δ, duración, tolerancias y umbral; estimador central [x(+δ)−x(−δ)]/2 < 1e-3; cociente central en [3,5; 4,5]; cociente unilateral en [1,8; 2,2] | 9,2e-5; 4,00; 2,01 |
| 6 | BDF vs Radau < 2e-4 K y < 1e-6 en C con rtol = 1e-8 | 4,4e-4 K; 2,4e-6 | `product_configuration_fixed_criterion_unchanged`. **Es un hallazgo del producto**: la tolerancia del ejemplo no bastaba en el transitorio rápido que sale de la silla | Mismo criterio con el ejemplo de Seborg en rtol = 1e-10; además bloquea un barrido de autoconvergencia monótono con reducción ≥ ×5 | 7,3e-6 K; 3,9e-8; ×60 |
| 7 | Escalones a 305 y 290 K: estacionarios finales que coinciden con raíces algebraicas | 305 K: no hay estacionario estable; ciclo límite | `specification_false_physical_premise`. El criterio suponía un estacionario que no existe | 290 K sin cambios. 305 K: raíz única inestable en la cota a priori, órbita BVP, producción contra la órbita, 0 < μ < 1 y separación > 1 K | ver la tabla del gate |

El check 3 incluye un control negativo en las pruebas: con una referencia armada
con E/R × 1,01 el error central supera 1e-3. El barrido del check 6 compara BDF
con Radau a rtol = 1e-12. Es una **autoconvergencia, no una referencia
independiente**. Con rtol = 1e-8, 1e-9 y 1e-10 da 4,4e-4, 5,3e-5 y 7,3e-6 K. La
regla de elección exige una década de margen bajo el objetivo (≤ 2e-5 K): 1e-9
no la cumple y 1e-10 sí. El nivel 1e-8 queda como diagnóstico que no bloquea.
`limit_cycle_metrics` compara ahora los pasos de muestreo con `math.isclose`.
Antes usaba igualdad exacta entre flotantes y descartaba muestras válidas.

## Supuestos y límites

- Líquido perfectamente mezclado; V, ρ, Cp, ΔH y UA constantes; Cp común a la
  alimentación y al contenido; sin calor de mezcla.
- Una sola reacción irreversible A→B, de orden 1 ≤ n ≤ 3 en A.
- Camisa de temperatura prescrita: no hay dinámica de camisa ni de pared,
  control PI, fase gas, volumen variable ni multirreacción.
- No se integra con `reactions_db.py`, `reactor_calorics.py`, el lienzo ni Qt.
- La búsqueda de estacionarios usa una malla: puede omitir raíces tangentes.
- Con rtol = 1e-8, BDF llega a 4,4e-4 K de error en el transitorio que sale de
  la silla, mientras Radau queda en 5e-7 K. Ese transitorio va a unos 7 K/s en
  promedio sobre 5 s, con un máximo instantáneo de 11 K/s. Por eso el ejemplo de
  Seborg usa rtol = 1e-10 y atol = 1e-12. `default_case()` y los casos isotermo y
  de lote siguen con 1e-8, que en ellos basta según el gate.
- La órbita de referencia del ciclo límite usa `solve_bvp` con tol = 1e-8 y
  hasta 20 000 nodos de malla. El límite por defecto de SciPy, 1000 nodos, se
  agota con esa tolerancia.

## Uso

```bash
python dynamic_reactor_cli.py --example seborg_cstr --out r.json --csv r.csv
python dynamic_reactor_cli.py data/reactor_examples/adiabatic_batch.json --out lote.json
python dynamic_reactor_cli.py --example seborg_cstr --steady-states
```

Códigos de salida: 0 éxito, 1 simulación incompleta (límite, cancelación o
fallo), 2 entrada inválida o error de E/S (incluida una salida existente sin
`--overwrite` o una salida igual a la entrada), 130 interrupción.

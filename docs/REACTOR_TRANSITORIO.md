# Reactor agitado transitorio con cinética y energía acopladas

`dynamic-reactor/v1` modela un tanque agitado de líquido, de volumen constante,
con una reacción irreversible A→B de orden n, constante de Arrhenius, balance de
energía con alimentación, calor de reacción, camisa de temperatura prescrita y
calor externo. Con caudal nulo es un reactor por lotes. Incluye API, CLI,
eventos programados, parada diagnosticada por límites de temperatura, libros de
auditoría de moles y de energía, y un gate de verificación independiente.

**Estado:** verificación teórica sintética (`synthetic_theoretical_verification`).
No se validó contra mediciones ni se ejecutó otro simulador. El caso de Seborg et
al. es una **adaptación documentada** con valores transcritos y cotejo con la
fuente primaria pendiente; no se declara reproducida ninguna curva publicada.
El gate actual sale con código 1: cuatro criterios se cumplen y tres no, tal como
se especificaron (ver la tabla y la sección «Criterios no cumplidos»).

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

Se añaden C_B, los límites de parada (250 y 500 K), las tolerancias y la
duración. El nominal publicado (C_A = 0,5 mol/L, T = 350 K, k(350 K) = 0,99993 min⁻¹)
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

Con T_c = 290 K el único estacionario es un nodo estable de 312,656 K. Con
T_c = 305 K el único estacionario (378,07 K) es un foco inestable y la
trayectoria converge a un **ciclo límite** entre 362,45 y 405,45 K, con periodo
de 131,57 s (2,193 min). BDF y Radau coinciden en el periodo con un error
relativo de 2,0e-6 y en los extremos con 1,8e-4 K y 6,1e-5 K.

## Criterios del gate

`python gate_dynamic_reactor.py --out outputs/dynamic_reactor_gate.json --overwrite`.
Las referencias no usan el RHS, el validador, el jacobiano ni `steady_states` de
producción: son raíces algebraicas, jacobiano analítico, expm, fórmula cerrada y
cuadratura reconstruidos en `dynamic_reactor_examples.py`.

| # | Check | Referencia | Medido | Tolerancia | Resultado |
|---|---|---|---|---|---|
| 1 | `seborg_published_nominal` | raíz brentq | ΔC_A = 8,2e-5 mol/L; ΔT = 5,5e-3 K; Δk(350) = 2,0e-6 min⁻¹; API vs referencia 1,1e-13 K | 1e-3 mol/L; 0,05 K; 5e-5; 1e-8 K | cumple |
| 2 | `seborg_multiplicity_and_stability` | raíces y autovalores | 3 raíces (estable, silla, inestable); final vs raíz inferior ≤ 5,7e-12 K; residuo estacionario ≤ 4,0e-13; auditoría ≤ 4,4e-15 | 2e-4 K; 1e-6; 1e-8 | cumple |
| 3 | `linear_response_vs_expm` | expm(J t)·δx₀ en la silla, 30 s | δ=1e-4: 8,5e-3 (C_A) y 8,9e-3 (T); δ=5e-5: 4,2e-3 y 4,4e-3; cociente 2,01 | 1e-3; bajar O(δ²) | **no cumple** 1e-3; sí O(δ²) |
| 4 | `isothermal_first_order_limit` | fórmula cerrada | 4,8e-10 (BDF), 1,1e-10 (Radau), 3,1e-10 (refinado); deriva de T = 0 | 1e-6 relativo | cumple |
| 5 | `adiabatic_batch_invariant` | invariante y cuadratura | invariante 3,6e-13 K; T final − 325 K = 6,8e-13 K; C_A vs cuadratura 3,6e-8; T vs cuadratura 9,0e-7 K | 2e-4 K; 1e-6 | cumple |
| 6 | `bdf_radau_and_refinement` | BDF vs Radau; refinamiento rtol=1e-10 | salida de la silla: 4,4e-4 K y 2,4e-6 en C; escalón a 290 K: 1,0e-5 K y 5,8e-8; refinamiento: isotermo 4,8e-10 → 3,1e-10 (piso), lote ×59 | 2e-4 K; 1e-6; ×5 o 1e-8 | **no cumple** en la salida de la silla; el resto cumple |
| 7 | `coolant_steps_vs_algebraic_roots` | raíces con la T_c final | 290 K: final − raíz = 1,7e-13 K y 1,1e-16 relativo; 305 K: ciclo límite, sin estacionario estable | 2e-4 K; 1e-6 | **no cumple** para 305 K; cumple para 290 K |

Los escalones de T_c arrancan en la raíz intermedia (nominal) y cambian a 60 s.
Los valores se registran sin declarar «curva publicada reproducida»
(`published_curve_reproduced: false`).

### Criterios no cumplidos

Se informan con su valor medido y su causa, sin relajar tolerancias.

1. **Respuesta lineal (check 3).** El error es no lineal, no numérico: la
   desviación se integra con rtol = 1e-12 como diferencia entre la corrida
   perturbada y la base. Al dividir δ por 2, el error relativo se divide por
   2,01: es O(δ²) en la desviación. En la silla la desviación crece como
   exp(0,0472 s⁻¹·t), unas 4,1 veces en 30 s, y la curvatura de Arrhenius
   (E/(RT²) = 0,0714 K⁻¹) produce un término cuadrático cercano al 0,9 %. Para
   cumplir 1e-3 en este punto haría falta δ ≲ 1e-5.
2. **BDF frente a Radau (check 6).** Con las tolerancias del ejemplo
   (rtol = 1e-8, atol = 1e-9), la trayectoria que sale de la silla difiere
   4,4e-4 K cerca de t = 40 s. El barrido diagnóstico da 5,3e-5 K con rtol = 1e-9
   y 7,3e-6 K con rtol = 1e-10. Por tanto es error de truncamiento acumulado en un
   transitorio rápido, no un defecto del modelo.
3. **Escalón a 305 K (check 7).** No existe un estacionario final: la única raíz
   es un foco inestable y la trayectoria termina en un ciclo límite. El criterio
   «estacionario final = raíz algebraica» no es alcanzable para ese escalón. El
   gate documenta amplitud y periodo con BDF y Radau.

En `tests/test_dynamic_reactor_benchmarks.py` estos tres checks se marcan como
fallos esperados estrictos. Si un cambio los hace pasar, la prueba lo avisa. Las
partes que sí se cumplen (O(δ²), refinamiento, escalón a 290 K y coherencia del
ciclo límite) se prueban por separado.

## Supuestos y límites

- Líquido perfectamente mezclado; V, ρ, Cp, ΔH y UA constantes; Cp común a la
  alimentación y al contenido; sin calor de mezcla.
- Una sola reacción irreversible A→B, de orden 1 ≤ n ≤ 3 en A.
- Camisa de temperatura prescrita: no hay dinámica de camisa ni de pared,
  control PI, fase gas, volumen variable ni multirreacción.
- No se integra con `reactions_db.py`, `reactor_calorics.py`, el lienzo ni Qt.
- La búsqueda de estacionarios usa una malla: puede omitir raíces tangentes.
- Las tolerancias por defecto (rtol = 1e-8) no garantizan 2e-4 K en transitorios
  rápidos cerca de un punto de silla; para esos estudios conviene rtol ≤ 1e-9.

## Uso

```bash
python dynamic_reactor_cli.py --example seborg_cstr --out r.json --csv r.csv
python dynamic_reactor_cli.py data/reactor_examples/adiabatic_batch.json --out lote.json
python dynamic_reactor_cli.py --example seborg_cstr --steady-states
```

Códigos de salida: 0 éxito, 1 simulación incompleta (límite, cancelación o
fallo), 2 entrada inválida o error de E/S (incluida una salida existente sin
`--overwrite` o una salida igual a la entrada), 130 interrupción.

# Intercambiador transitorio de dos corrientes: solución continua por Laplace

## Qué se verifica

`dynamic_heat_exchanger.py`, sin modificaciones, con **las dos corrientes y la
pared activas**, frente a la solución continua del mismo modelo (límite
N → ∞) obtenida por transformada de Laplace. Es el complemento del
[soplo único](INTERCAMBIADOR_SOPLO_UNICO.md), que anulaba la película fría.

Se usan tres casos gas–gas con pared dominante, estado inicial uniforme y un
escalón en la entrada de uno de los fluidos en t = 0:

| Caso (`data/two_stream_examples/`) | Disposición | W_h / W_c (W/K) | NTU_h / NTU_c | Perturbación | Duración |
|---|---|---|---|---|---|
| `counter_balanced` | contracorriente | 50 / 50 | 2 / 2 (global 1) | entrada caliente 300 → 360 K | 2500 s |
| `counter_unbalanced_cold_step` | contracorriente | 50 / 100 (C_r 0,5) | 3 / 1 (global 1,2) | entrada fría 340 → 300 K | 2500 s |
| `co_current_balanced` | cocorriente | 50 / 50 | 2 / 2 (global 1) | entrada caliente 300 → 360 K | 2000 s |

Comunes: L = 1 m; gas de 0,1 kg/m³ y 1000 J/(kg K) en 0,01 m² por lado
(C_f = 1 J/K, residencia 0,01–0,02 s); pared de 2,5 mm, 8000 kg/m³,
500 J/(kg K) y 50 W/(m K) sobre 1 m² (C_w = 10⁴ J/K, media pared 4·10⁴ W/K);
la película de cada lado se despeja para que G (película en serie con media
pared) dé el NTU pedido. C_f/C_w = 10⁻⁴ y t_w = C_w/W_min = 200 s.

## Clasificación (honesta)

**`analytical_limit`**, no reproducción publicada completa.

- La **formulación** (dos fluidos sin conducción axial, pared de capacidad
  finita, estado uniforme, escalón en una entrada) es la del intercambiador
  gas–gas dominado por la pared que resolvió por Laplace F. E. Romie,
  *Transient response of the counterflow heat exchanger*, ASME J. Heat
  Transfer 106 (1984) 620–626, y la de los modelos con capacidad de fluidos
  de W. Roetzel e Y. Xuan, *Dynamic Behaviour of Heat Exchangers* (1999).
  **Descripción de las fuentes transcrita; cotejo con la fuente primaria
  pendiente.** La red de esta sesión no permitió leerlas.
- Los **valores numéricos** (caudales, conductancias, capacidades,
  temperaturas) son propios: no se transcribieron parámetros ni resultados
  tabulados de esas publicaciones. Por eso el caso no cumple la definición de
  reproducción publicada («mismos parámetros») y C2 **no se cierra**.
- La referencia (transformada e inversión) se dedujo de nuevo aquí y se
  comprobó de forma independiente (abajo). No es validación experimental ni
  comparación contra otro simulador.

Para cerrar C2 con este mismo código basta conseguir los parámetros
adimensionales y las curvas o tablas de un caso de Romie (o de otro trabajo
con la misma formulación) y comparar: la referencia ya admite cualquier NTU,
relación de capacidades, disposición y fluido perturbado.

## Ecuaciones y solución

Por unidad de longitud (c = C/L, g = G/L, W = ṁ c_p), con s_c = +1 en
cocorriente y −1 en contracorriente:

    c_h ∂T_h/∂t + W_h ∂T_h/∂x       = g_h (T_w − T_h)
    c_c ∂T_c/∂t + s_c W_c ∂T_c/∂x   = g_c (T_w − T_c)
    c_w ∂T_w/∂t                     = g_h (T_h − T_w) + g_c (T_c − T_w)

Es exactamente el continuo de las ecuaciones por celda del módulo
([INTERCAMBIADOR_TRANSITORIO.md](INTERCAMBIADOR_TRANSITORIO.md)). Con
variables de desviación y estado inicial nulo, Laplace en t da

    T_w = (g_h T_h + g_c T_c) / (s c_w + g_h + g_c)

y un sistema lineal 2×2, dy/dx = M(s) y, con y = (T_h, T_c). Las condiciones
son T_h(0) = escalón caliente y T_c(0) (cocorriente) o T_c(L) (contracorriente)
= escalón frío; el fluido no perturbado entra con transformada 0.

- **Cocorriente:** y(L) = exp(M L) y(0) con la forma cerrada
  exp(M L) = e^{hL}[cosh(qL) I + sinh(qL)/q (M − hI)], h = tr M/2,
  q² = h² − det M, estable cuando q → 0 (autovalor doble, que aparece en el
  caso equilibrado para s grande).
- **Contracorriente:** modos propios y = α v₁ e^{λ₁x} + β v₂ e^{λ₂(x−L)} con
  Re λ₁ ≤ Re λ₂: cada exponencial se normaliza en el extremo donde no crece y
  el sistema 2×2 de condiciones de borde queda bien condicionado.

La energía intercambiada acumulada tiene transformada
[W_h(T_h,in − T_h,out) + W_c(T_c,in − T_c,out)]/s.

Con c_h = c_c = 0 se obtiene la formulación de Romie (fluidos sin inventario).
Producción no admite densidad nula; la diferencia entre ambos continuos con
C_f/C_w = 10⁻⁴ es ≤ 5,4·10⁻⁵ en θ (medida, check 1).

**Inversión numérica**, en doble precisión y sin dependencias nuevas:
Talbot fijo (Abate y Valkó 2004, 32 nodos) como referencia y algoritmo de
Euler (Abate y Whitt 2006, 37 nodos) como contraste. Con capacidad de fluido
la respuesta tiene un retardo de 0,01–0,02 s; se invierte solo en t ≥ 2,5 s,
donde e^{s(t−τ)} sigue decayendo en el contorno.

El módulo `dynamic_heat_exchanger_two_stream.py` no importa el lado derecho,
el validador, el constructor de coeficientes ni el integrador de producción:
recalcula C, G y W desde el JSON (una prueba compara con `_coefficients`).

### Comprobaciones de la referencia (sin producción)

- Transformada contra **disparo directo** del sistema en x con `solve_ivp`
  complejo (DOP853, rtol 10⁻¹²): s real y complejo, ambas disposiciones, con y
  sin inventario de fluido; acuerdo < 10⁻⁸/|s|.
- **Teorema del valor final:** s F(s) con s = 10⁻⁹ igual al estacionario
  cerrado de efectividad–NTU (UA = (1/G_h + 1/G_c)⁻¹).
- **Teorema del valor inicial** del límite de Romie: s F(s) con s = 10⁹ igual
  al salto e^{−NTU} del fluido perturbado (la pared aún está en T0) y 0 en el
  otro.
- Inversores sobre 1/(s(s+1)²) contra 1 − e^{−t}(1 + t): < 10⁻⁹.
- Talbot frente a Euler en toda la malla de muestreo: ≤ 1,5·10⁻⁸ en θ y
  ≤ 2·10⁻¹⁰ relativo en energía.

## Resultados (`outputs/dynamic_heat_exchanger_two_stream_gate.json`)

θ = (T − T0)/(T_escalón − T0). L1 = ∫|θ_N − θ| d(t/t_w) en cada salida sobre
todo el horizonte (t > 0); «máx.» es el error máximo en t ≥ 2,5 s.

### 1. Autoconsistencia de la referencia (por caso)

| Caso | Talbot–Euler (θ) | t = 50 t_w vs ε–NTU | salto de Romie (t = 10⁻⁴ s) | efecto del inventario de fluido |
|---|---|---|---|---|
| contra equilibrado | 1,5·10⁻⁸ | 1,5·10⁻¹¹ | 1,8·10⁻⁶ | 5,3·10⁻⁵ |
| contra desequilibrado, escalón frío | 5,5·10⁻¹¹ | 1,9·10⁻¹¹ | 7,4·10⁻⁷ | 5,1·10⁻⁵ |
| cocorriente | 3,1·10⁻¹¹ | 1,6·10⁻¹¹ | 2,7·10⁻⁷ | 5,4·10⁻⁵ |

Umbrales: 10⁻⁶, 10⁻⁹, 10⁻⁵ (el salto se evalúa a t > 0, cuando la pared ya
empezó a calentarse) y 10⁻⁴.

### 2. Convergencia espacial (BDF, rtol 10⁻⁹, N = 16, 32, 64, 128)

| Caso, salida | L1 N = 16 → 128 | órdenes L1 | máx. N = 128 | Richardson 64/128 (máx.) |
|---|---|---|---|---|
| contra equilibrado, caliente | 0,188 → 0,0241 | 0,978; 0,989; **0,994** | 2,1·10⁻³ | 1,6·10⁻⁵ |
| contra equilibrado, fría | 0,188 → 0,0242 | 0,978; 0,989; **0,994** | 2,1·10⁻³ | 1,8·10⁻⁵ |
| contra desequilibrado, caliente | 0,212 → 0,0272 | 0,980; 0,990; **0,995** | 2,3·10⁻³ | 1,7·10⁻⁵ |
| contra desequilibrado, fría | 0,105 → 0,0134 | 0,980; 0,990; **0,995** | 1,4·10⁻³ | 8,9·10⁻⁶ |
| cocorriente, caliente | 0,0826 → 0,0105 | 0,985; 0,992; **0,996** | 2,1·10⁻³ | 1,3·10⁻⁵ |
| cocorriente, fría | 0,0828 → 0,0105 | 0,985; 0,992; **0,996** | 1,3·10⁻³ | 1,0·10⁻⁵ |

Criterios: L1 y máximo decrecientes; último orden L1 en [0,9; 1,1]; máximo
con N = 128 < 5·10⁻³; Richardson 64/128 < 10⁻⁴. El error extrapolado cae con
orden 1,96–1,99 (16/32 → 32/64 → 64/128): el término de primer orden del
upwind se elimina y queda uno de segundo orden. A diferencia del soplo único,
aquí no hay frente discontinuo visible: con C_f/C_w = 10⁻⁴ el salto de la
entrada llega a la salida en 0,02 s, antes de la primera muestra.

En el tiempo final, Richardson 64/128 frente al estacionario cerrado de
efectividad–NTU: 1,5·10⁻⁵ (contra equilibrado), 1,6·10⁻⁵ (desequilibrado) y
5,5·10⁻⁶ (cocorriente); umbral 10⁻⁴.

### 3. Integración temporal (N = 32)

| Caso | máx. \|BDF − Radau\| (perfiles) | cambio del L1 con rtol 10⁻¹¹, max_step 1 s | expm semidiscreta (3N estados) |
|---|---|---|---|
| contra equilibrado | 3,0·10⁻⁶ K | 3,2·10⁻⁷ | 3,0·10⁻⁶ K |
| contra desequilibrado | 1,2·10⁻⁶ K | 3,4·10⁻⁷ | 1,1·10⁻⁶ K |
| cocorriente | 3,0·10⁻⁶ K | 1,3·10⁻⁷ | 3,0·10⁻⁶ K |

Umbrales 2·10⁻⁴ K, 1 % y 2·10⁻⁴ K. La expm es
`dynamic_heat_exchanger_examples.matrix_reference` (montaje fila a fila,
sin `_rates`). El error medido es espacial, no temporal.

### 4. Conservación

Residuo relativo de energía máximo en las 18 corridas: 5,0·10⁻¹⁵ (umbral
10⁻⁹); residuo instantáneo de tasas 1,0·10⁻¹⁶.

### 5. Energía intercambiada

`cumulative_external_energy_J` frente a la inversa de su transformada:

| Caso | t = t_w (200 s): N = 128 / Richardson | final: N = 128 / Richardson |
|---|---|---|
| contra equilibrado | 8,3·10⁻⁴ / 2,8·10⁻⁷ | 8,5·10⁻¹¹ / 5,4·10⁻¹¹ |
| contra desequilibrado | 2,0·10⁻⁴ / 3,4·10⁻⁶ | 4,9·10⁻⁴ / 4,4·10⁻⁶ |
| cocorriente | 1,4·10⁻³ / 2,3·10⁻⁶ | 9,5·10⁻¹² / 9,3·10⁻¹² |

Umbrales: N = 128 < 5·10⁻³ y Richardson < 10⁻⁴, en ambos instantes. En los
dos casos equilibrados el error final es de redondeo: la energía almacenada
en el estacionario resulta independiente de la malla (observado, no un
criterio); en el desequilibrado el error final es espacial, de primer orden.

### 6. Límite de Romie

La extrapolación 2θ₁₂₈ − θ₆₄ de producción frente a la referencia con
C_h = C_c = 0 queda en 2,7·10⁻⁵–5,7·10⁻⁵ en las seis salidas (umbral
2·10⁻⁴): el módulo reproduce la formulación sin inventario de fluido dentro
del efecto medido de C_f/C_w = 10⁻⁴.

## Pruebas y comandos

```bash
python gate_dynamic_heat_exchanger_two_stream.py --out outputs/dynamic_heat_exchanger_two_stream_gate.json --overwrite
python -m pytest tests/test_dynamic_heat_exchanger_two_stream*.py -q --timeout=180
```

- `tests/test_dynamic_heat_exchanger_two_stream.py`: transformada contra
  disparo directo, valores inicial y final, inversores, cotas y monotonía,
  coeficientes iguales a los de producción, peticiones inválidas, ejemplos en
  disco iguales al generador, corrida gruesa.
- `tests/test_dynamic_heat_exchanger_two_stream_benchmarks.py`: el gate
  completo (fixture de módulo; ≈ 10 s).

## Alcance

- Dos corrientes y pared activas, ambas disposiciones, escalón en cualquiera
  de las entradas; propiedades constantes, caudales fijos, sin conducción
  axial ni pérdidas.
- Régimen de pared dominante (C_f/C_w = 10⁻⁴). El retardo de transporte del
  fluido no se ejercita aquí (lo hace el soplo único, con C_w/C_f = 2).
- Parámetros propios: **no** es la reproducción de un caso publicado completo;
  los valores tabulados de Romie u otra fuente no se han cotejado. El hito C2
  queda **avanzado, no cerrado**.
- No es validación experimental ni comparación ejecutada contra otro
  simulador.

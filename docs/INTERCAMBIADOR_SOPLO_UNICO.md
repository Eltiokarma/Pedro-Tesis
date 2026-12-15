# Intercambiador transitorio: soplo único de Anzelius–Schumann

## Qué se verifica

`dynamic_heat_exchanger.py`, sin modificaciones, frente a la solución cerrada del
**soplo único**: un fluido en flujo pistón que intercambia calor con una pared de
capacidad finita, sin conducción axial, partiendo de un estado uniforme T0 y con
un escalón de la temperatura de entrada a T_in en t = 0. Para reducir el
intercambiador de dos corrientes a ese problema se anula la película fría
(`cold_h_W_m2_K = 0`); el módulo admite películas nulas y entonces la
conductancia fría es exactamente cero.

Fuentes de la solución: A. Anzelius, ZAMM 6 (1926) 291; T. E. W. Schumann,
J. Franklin Inst. 208 (1929) 405–416; Kays y London, *Compact Heat Exchangers*
(regeneradores). La forma exacta usada aquí se dedujo de nuevo y se comprobó
numéricamente (residuo de ambas EDP, límites, cuadratura alternativa y serie);
**los valores tabulados de las fuentes primarias no se han cotejado**: valores
transcritos; cotejo con la fuente primaria pendiente.

Clasificación: `published_reproduction` de la solución analítica publicada, con
ξ_L y C_w/C_f elegidos aquí. Datos `synthetic_theoretical_verification`; no hay
validación experimental ni comparación ejecutada contra otro simulador.

## Derivación y adimensionalización

Con C_f = ρ A L c_p (fluido en tránsito), C_w la capacidad total de la pared,
G la conductancia total lado caliente y u = ṁ/(ρA):

    (C_f/L)(∂T/∂t + u ∂T/∂x) = (G/L)(T_w − T)
    (C_w/L) ∂T_w/∂t          = (G/L)(T − T_w)

Como (C_f/L)·u = ṁ c_p, el cambio a las coordenadas características

    ξ = G x / (ṁ c_p L),    τ = G (t − x/u) / C_w

elimina la capacidad del fluido de forma exacta (no es una aproximación de
C_f ≪ C_w). Con θ = (T − T0)/(T_in − T0):

    ∂θ_f/∂ξ |_τ = θ_w − θ_f,     ∂θ_w/∂τ |_ξ = θ_f − θ_w,
    θ_f(0, τ) = 1,               θ_w(ξ, 0) = 0.

Sobre el frente (τ = 0⁺) la pared aún vale 0 y el fluido decae como
θ_f(ξ, 0⁺) = e^(−ξ): el frente llega a la salida con un salto e^(−ξ_L). Para
τ < 0 el fluido inicial aún no ha sido desplazado y θ = 0. Para τ ≥ 0:

    θ_f(ξ, τ) = 1 − ∫₀^ξ e^(−(s+τ)) I₀(2√(sτ)) ds
    θ_w(ξ, τ) = θ_f − e^(−(ξ+τ)) I₀(2√(ξτ))

El signo y el argumento de I₀ se confirmaron así:

- ∂θ_f/∂ξ = −e^(−(ξ+τ)) I₀(2√(ξτ)) = θ_w − θ_f por construcción;
- residuo por diferencias centradas de ambas EDP < 1·10⁻⁶ en siete puntos
  (medido ≈ 10⁻¹¹);
- límites θ_f(ξ, 0⁺) = e^(−ξ), θ_w(ξ, 0) = 0, θ → 1 para τ → ∞,
  θ_f(0, τ) = 1 y θ_w(0, τ) = 1 − e^(−τ);
- identidad J(ξ,τ) + J(τ,ξ) = 1 + e^(−(ξ+τ)) I₀(2√(ξτ)), que da una cuadratura
  alternativa en τ y el valor diagonal θ_f(ξ, ξ) = ½[1 + e^(−2ξ) I₀(2ξ)];
- serie de Bessel (forma de Marcum) para la pared,
  θ_w = e^(−(ξ+τ)) Σ_{n≥1} (τ/ξ)^(n/2) I_n(2√(ξτ)); acuerdo < 10⁻¹¹.

La evaluación usa `scipy.integrate.quad` y `scipy.special.ive`
(I₀(z)e^(−z), sin desbordes). El módulo de referencia no importa el lado
derecho, el validador ni el integrador de producción; solo lee G de
`_coefficients` para no duplicar la combinación película–media pared.

## Correspondencia módulo ↔ (ξ, τ)

| Módulo (`dynamic-heat-exchanger/v1`) | Continuo |
|---|---|
| `hot_fluid.density · hot_cross_area · length · cp` (inventario en tránsito; cada celda guarda 1/N) | C_f |
| `hot_flow_kg_s / (density · hot_cross_area)` | u; L/u = C_f/(ṁ c_p) |
| `wall.density · ½(hot_area + cold_area) · thickness · cp` | C_w |
| `_coefficients`: película caliente en serie con media pared, 2kA/e | G |
| G/(ṁ c_p) | ξ_L = NTU |
| `cold_h_W_m2_K = 0` ⇒ conductancia fría 0 | sin pérdidas por el lado frío |
| temperatura de salida = última celda (upwind) | θ_f(ξ_L, τ) |
| pared de la última celda | θ_w(ξ_L, τ) (error O(Δx), incluido en la convergencia) |

Casos (`single_blow_case(ntu, capacity_ratio, cells)`): L = 1 m, A = 10⁻³ m²,
agua ρ = 1000 kg/m³ y c_p = 4180 J/(kg K), ṁ = 0,1 kg/s (L/u = 10 s), pared de
1 mm con k = 50 W/(m K) (media pared 10⁵ W/K); la película caliente se despeja
para que G = NTU·ṁc_p y la c_p de la pared para que C_w = capacity_ratio·C_f.
T0 = 300 K, T_in = 360 K. Relación declarada: **C_w/C_f = 2** en ambos casos.
El horizonte cubre τ_L hasta ξ_L + 5√(2ξ_L) + 2 (150 s para NTU 2; 85 s para
NTU 8), muestreado cada 0,125 s; t = L/u es un instante de muestreo.

## Criterios y resultados (`outputs/dynamic_heat_exchanger_single_blow_gate.json`)

Norma: L1 = ∫|θ_N − θ| d(t u/L) sobre todo el horizonte en la salida, partida
en t u/L = 1 con los límites laterales de la referencia (el salto queda en un
nodo y el trapecio no lo promedia).

### 1. Convergencia espacial (BDF, rtol 10⁻⁹)

ξ_L = 8 (criterio: decrecimiento monótono de fluido y pared; último orden del
fluido en [0,8; 1,2]):

| N | L1 fluido | orden | L1 pared | orden | máx. fluido (t u/L ≥ 1,5) | Richardson con N/2 (máx.) |
|---|---|---|---|---|---|---|
| 16 | 0,1959 | — | 0,1909 | — | — | — |
| 32 | 0,1039 | 0,92 | 0,1010 | 0,92 | 0,0399 | 8,6·10⁻³ |
| 64 | 0,0536 | 0,95 | 0,0521 | 0,96 | 0,0213 | 2,7·10⁻³ |
| 128 | 0,0273 | **0,98** | 0,0265 | 0,98 | 0,0110 | **7,9·10⁻⁴** |

ξ_L = 2 (salto e^(−2) ≈ 0,135 en t = L/u; criterio: decrecimiento monótono;
órdenes informados):

| N | L1 fluido | orden | L1 sin ventana \|t u/L − 1\| < 0,5 | orden | L1 pared | orden |
|---|---|---|---|---|---|---|
| 16 | 0,1034 | — | 0,0661 | — | 0,0924 | — |
| 32 | 0,0548 | 0,91 | 0,0335 | 0,98 | 0,0470 | 0,98 |
| 64 | 0,0312 | 0,81 | 0,0169 | 0,99 | 0,0237 | 0,99 |
| 128 | 0,0186 | 0,75 | 0,0085 | 0,99 | 0,0119 | 0,99 |

El orden L1 del fluido con frente discontinuo baja de 0,91 a 0,75 y tiende al
valor teórico ½ del esquema upwind ante un escalón; fuera de la ventana del
frente el orden es 0,99. La pared es continua y converge con orden 1.

### 2. Richardson (ξ_L = 8, N = 64 y 128, orden 1)

Error máximo adimensional para t u/L ≥ 1,5: extrapolado 2θ₁₂₈ − θ₆₄ =
7,9·10⁻⁴ (umbral 5·10⁻³); N = 128 sin extrapolar 1,10·10⁻² (umbral 3·10⁻²);
pared extrapolada 6,8·10⁻⁴. Orden de la norma máxima 64→128: 0,95. El error
extrapolado cae con orden ≈ 1,7–1,8, consistente con un término de segundo
orden remanente.

### 3. Convergencia temporal (N = 32)

| ξ_L | máx. \|BDF − Radau\| (todos los perfiles) | cambio relativo del error L1 con rtol 10⁻¹⁰, atol 10⁻¹², max_step 0,25 s |
|---|---|---|
| 2 | 6,0·10⁻⁶ K | 1,3·10⁻⁶ |
| 8 | 4,5·10⁻⁶ K | 4,9·10⁻⁷ |

Umbrales: 2·10⁻⁴ K y 1 %. El error medido es espacial, no temporal.

### 4. Sistema semidiscreto exacto (N = 32)

Exponencial de matriz propia del sistema afín de 2N estados (fluido caliente y
pared, montado fila a fila desde C_f, C_w, G y ṁc_p, sin `_rates`): error
máximo de todos los perfiles 5,8·10⁻⁶ K (ξ_L = 2) y 4,5·10⁻⁶ K (ξ_L = 8);
umbral 2·10⁻⁴ K.

### 5. Conservación y lado frío

Residuo relativo de energía máximo en las 12 corridas: 2,5·10⁻¹⁵ (umbral
10⁻⁹). Cambio máximo de la temperatura fría: 1,1·10⁻¹³ K (umbral 10⁻⁹ K); el
calor frío–pared es exactamente 0 y la conductancia fría es 0.

### 6. Calor almacenado

∫ṁc_p(T_in − T_out)dt del integrador (`cumulative_external_energy_J`) frente a
(C_f + C_w)(T_in − T0) por la fracción cargada analítica (integral espacial de
θ_f y θ_w continuas; contrastada además con la integral temporal de la salida
continua, diferencia relativa ≤ 1,9·10⁻⁶).

| ξ_L | instante | N = 16 | 32 | 64 | 128 | Richardson 64/128 |
|---|---|---|---|---|---|---|
| 2 | final, 150 s (fracción 0,99986) | 1,1·10⁻⁴ | 4,8·10⁻⁵ | 2,2·10⁻⁵ | **1,1·10⁻⁵** | 7,5·10⁻⁷ |
| 8 | final, 85 s (fracción 0,99999) | 1,3·10⁻⁴ | 3,4·10⁻⁵ | 1,2·10⁻⁵ | **4,9·10⁻⁶** | 2,0·10⁻⁶ |
| 2 | 30 s, τ_L = ξ_L (fracción 0,743) | 2,3·10⁻² | 1,2·10⁻² | 6,0·10⁻³ | 3,0·10⁻³ | 2,8·10⁻⁵ |
| 8 | 30 s, τ_L = ξ_L (fracción 0,868) | 3,8·10⁻² | 2,0·10⁻² | 1,0·10⁻² | 5,2·10⁻³ | 1,8·10⁻⁴ |

Criterio (tiempo final): N = 128 y Richardson < 10⁻³ y decrecimiento monótono;
se cumple. El instante intermedio es informativo: un umbral de 10⁻³ sin
extrapolar que se fijó en un primer borrador **no se cumple** con N = 128
(3,0·10⁻³ y 5,2·10⁻³). Causa: error espacial upwind de primer orden (órdenes
observados 0,99 y 0,98); con Richardson baja a 2,8·10⁻⁵ y 1,8·10⁻⁴. No se ha
relajado ningún umbral: el resultado queda registrado como no satisfecho y fuera
del criterio de aceptación. En el tiempo final la comprobación es débil porque
el lecho está casi cargado; el valor intermedio es la medida exigente.

## Pruebas y comandos

```bash
python gate_dynamic_heat_exchanger_single_blow.py --out outputs/dynamic_heat_exchanger_single_blow_gate.json --overwrite
python -m pytest tests/test_dynamic_heat_exchanger_single_blow*.py -q --timeout=90
```

- `tests/test_dynamic_heat_exchanger_single_blow.py`: límites, residuo de ambas
  EDP, monotonía, cuadratura alternativa, serie de Bessel, identidad diagonal,
  validación de casos, correspondencia C_f/C_w/G/u, ejemplos en disco iguales
  al generador, lado frío inerte.
- `tests/test_dynamic_heat_exchanger_single_blow_benchmarks.py`: el gate
  completo (única ejecución con N = 128, fixture de módulo; ≈ 3 s).

## Alcance

- Reproduce el límite **un fluido + pared** del intercambiador; no reproduce un
  intercambiador de dos corrientes publicado completo.
- No es validación experimental ni comparación contra otro simulador.
- El esquema es upwind de primer orden: con N = 128 el error máximo en la curva
  de salida es ≈ 1 % del salto de temperatura; el frente discontinuo converge
  en L1 con orden < 1. No se añadieron esquemas de mayor orden, conducción axial
  ni más celdas.
- Valores tabulados publicados: pendientes de cotejo con las fuentes primarias.
- El hito de reproducción publicada del intercambiador queda **avanzado, no
  cerrado**.

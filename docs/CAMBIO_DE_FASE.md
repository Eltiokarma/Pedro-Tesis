# Recipiente de agua con cambio de fase

`dynamic-phase-vessel/v1` (C5b) es el primer modelo transitorio del repositorio
con equilibrio líquido-vapor y presión dinámica. Modela un recipiente rígido
de agua pura (un domo, un separador, un acumulador) con propiedades
IAPWS-IF97 de `steam_tables.py`. El cambio de régimen (bifásico, líquido
comprimido o vapor sobrecalentado) es un evento explícito que localiza el
integrador. Es un módulo autónomo: solo importa `steam_tables.py`, sin
modificarlo, y no se carga en el editor Qt ni en el solver estacionario.

Toda la evidencia es **verificación teórica sintética**
(`synthetic_theoretical_verification`). No hay validación experimental ni se ha
ejecutado otro simulador para compararlo. El caso de Åström y Bell es una
**adaptación documentada; transcrito, cotejo pendiente**, no una reproducción
publicada.

## Archivos

| Archivo | Función |
|---|---|
| `dynamic_phase_vessel.py` | `validate_phase_vessel`, `initial_inventory`, `vessel_state`, `simulate_phase_vessel(config, *, cancel=None)` |
| `dynamic_phase_vessel_examples.py` | Casos reproducibles y referencias independientes |
| `dynamic_phase_vessel_cli.py` | Ejecución sin interfaz: JSON, CSV, `--check` |
| `gate_dynamic_phase_vessel.py` | Gate de aceptación; evidencia en `outputs/dynamic_phase_vessel_gate.json` |
| `data/phase_vessel_examples/` | `heated_dryout`, `heated_fill`, `cooled_condensation`, `drained_liquid`, `vented_drum`, `astrom_bell_drum` |

## Modelo

**Estados diferenciales.** Masa total de agua M y energía interna total U del
agua y del metal. El metal se trata como una masa concentrada a la temperatura
del agua: \(U = M u + m_t c_t (T - 273{,}15\ \mathrm{K})\). El volumen V es
fijo, así que \(v = V/M\).

\[ \frac{dM}{dt} = \dot m_f - \dot m_s - \dot m_d, \qquad
   \frac{dU}{dt} = Q + \dot m_f h_f - \dot m_s h_s - \dot m_d h_d \]

Son los dos balances globales del modelo simple de Åström y Bell (2000), pero
escritos en (M, U) y no en (V_w, p). Los caudales y el calor se prescriben por
intervalos.

- La alimentación es agua subenfriada con h(p_f, T_f) de la región 1. La
  validación rechaza una alimentación con p_f ≤ p_sat(T_f).
- El vapor sale por arriba con h_g.
- La purga sale por abajo con h_f.
- En una sola fase, ambas salidas toman la entalpía de esa fase.

**Estado algebraico.** Dado (M, U) y el régimen activo:

- *Bifásico* (región 4): se busca T en [273,16 K; 623,15 K] por `brentq` sobre
  \(M[u_f + x(u_g - u_f)] + m_t c_t (T - T_0) = U\), con
  \(x = (v - v_f)/(v_g - v_f)\). La presión es \(p_{sat}(T)\). El volumen de
  líquido es \(M(1 - x) v_f\) y el nivel es ese volumen dividido por el área
  declarada.
- *Líquido comprimido* (región 1) o *vapor sobrecalentado* (región 2): se
  resuelven p y T con \(v(p, T) = V/M\) y la energía. Primero se prueba Newton
  con jacobiana por diferencias desde un arranque determinista (función pura de
  M y U, sin arranque en caliente; ver el hallazgo de C5a en
  `REDES_CON_PRESION.md`). Si Newton falla, se usa una bisección anidada.

Para que el integrador pueda iterar y localizar los eventos, las ecuaciones de
las regiones 1 y 2 se evalúan algo más allá de sus límites: continuación
metaestable hasta la línea de saturación y hasta 200 K y 1,5 × 100 MPa por
encima. Un evento terminal detiene toda corrida dentro del dominio IF97: 623,15 K
con líquido y 1073,15 K con vapor.

**Eventos de fase** (terminales para el segmento; dirección decreciente):

| Régimen | Función de evento | Nuevo régimen |
|---|---|---|
| bifásico | x | líquido (`vapor_disappears`) |
| bifásico | 1 − x | vapor (`dryout`) |
| líquido | (p − p_sat(T))/p | bifásico (`vapor_appears`) |
| vapor | (T − T_sat(p))/T | bifásico (`condensation_starts`) |

Funcionamiento de un evento:

- Cuando el integrador localiza el cruce, el régimen cambia y se reinicia la
  integración desde el mismo (M, U), que es continuo.
- El estado reconstruido en el nuevo régimen coincide con el anterior. En la
  purga de líquido, el título queda en 1e-18 y la presión salta 1,5e-13 relativo.
- Más de 50 cambios de fase terminan con `phase_chattering`.
- Los límites terminales son la presión mínima y máxima, el volumen de líquido
  mínimo y máximo (solo si no coinciden con 0 o V, porque ahí manda el evento
  de fase) y el dominio IF97.

**Auditoría.** El integrador lleva, junto a M y U, los libros de
entradas menos salidas y de sus valores absolutos. El residuo
\(M - M_0 - \int (\dot m_{in} - \dot m_{out})\) y el de energía se informan
relativos a la escala del inventario y de los flujos.

## Referencias independientes y resultados

Las referencias no importan el modelo, su solver de estado ni su integrador.
Usan la API pública de `steam_tables` (saturación por presión,
`properties_px`, `properties_pT`).

| Comprobación | Referencia | Error |
|---|---|---|
| Identidades IF97 en saturación | h = u + p v; g_f = g_g; Clapeyron; T_sat(p_sat(T)) | 1,8e-16; 5,1e-6; 1,4e-4; 1,4e-12 K |
| Secado de un recipiente cerrado calentado | U = U0 + Q t; t* con v_g(T*) = v; equilibrio por bisección en p | t* 8,8e-16; p 4,2e-15; x 6,2e-15 |
| Llenado de líquido (v < v_c) | t* con v_f(T*) = v | t* 0; p 1,5e-14 |
| Condensación de vapor enfriado | t* con v_g(T*) = v | t* 4,6e-16; p 4,4e-15 |
| Aparición de vapor en líquido purgado | continuidad del estado en el evento; M = M0 − m t | x 1e-18; Δp 1,5e-13; M 0 |
| Despresurización adiabática por venteo | dU = h_g dM integrado con T como variable independiente | p 6,7e-9; V_l 1,6e-10 m³; masa evaporada 9,5e-11 |
| Domo de Åström y Bell, escalón de vapor | ecuaciones (V_w, p) con coeficientes e_ij de IF97 | p 1,5e-10; V_w 1,3e-9 m³; deriva estacionaria 0 |
| Especificaciones inválidas | 6/6 rechazadas | — |
| BDF/Radau y refinamiento | mismas referencias | venteo BDF 1,6e-6 → 6,7e-9; Radau 5,4e-9 |

En todas las corridas del gate, la conservación de masa y energía cierra con
un residuo ≤ 1e-15 relativo.

**Lectura de las identidades.** h = u + p v se cumple a redondeo. La igualdad
de Gibbs entre fases (5e-6) y Clapeyron con la Ec. (30) derivada (1,4e-4 cerca
de 600 K) miden la consistencia propia de IF97 entre la región 4 y las
regiones 1 y 2. En la formulación industrial no son exactas. El modelo no usa
Clapeyron ni ninguna derivada de saturación: solo propiedades directas en los
balances. Por eso esa inconsistencia no afecta a la conservación y solo
cambia la referencia de Åström y Bell en el orden de su paso de diferencias.

**Flash en el venteo.** De 7 MPa a 0,5 MPa, con 1 m³ de líquido en 2 m³, se
ventean 242,4 kg de vapor en 242,4 s. De ellos, 209,6 kg vienen de evaporar
líquido por flash (86,5 %) y el resto es vapor que ya había. El modelo y la
integración en T coinciden en 9,5e-11.

**Domo de Åström y Bell.** Parámetros transcritos sin la fuente a mano
(cotejo pendiente):

- Volumen total de 88 m³.
- Metal de 300 t con c_p = 550 J/(kg K).

Escenario propio:

- 8,5 MPa, 57 m³ de agua y 50 kg/s.
- Alimentación a 515 K y 9 MPa.
- Calor que balancea la operación estacionaria.
- Escalón de +10 % en el vapor a t = 10 s.

La presión cae con dp/dt inicial de −2243 Pa/s según la solución lineal de
las ecuaciones (V_w, p); la secante del modelo da −2244 Pa/s. En 290 s cae
0,67 MPa. Lo que sí reproduce es la conducta integradora del domo frente a un
escalón de vapor. No reproduce la «contracción y expansión» («shrink and
swell») del nivel, que en el artículo sale del modelo de risers con burbujas
bajo el nivel; este modelo no lo incluye. El caso no es comparable con las
figuras del artículo.

**Refinamiento.** En el domo, el error de BDF ya está en el piso de la
referencia (1e-10, por el paso de diferencias en p). La trayectoria es casi
lineal, así que este caso no discrimina entre métodos; el que discrimina es
el venteo.

## Uso

```console
python dynamic_phase_vessel_cli.py --example astrom_bell_drum --check
python dynamic_phase_vessel_cli.py data/phase_vessel_examples/heated_dryout.json --out corrida.json --csv corrida.csv
python gate_dynamic_phase_vessel.py --out outputs/dynamic_phase_vessel_gate.json --overwrite
```

Códigos de salida del CLI:

- 0: completado o comprobado.
- 1: parada terminal (presión, volumen, dominio IF97, oscilación de fase).
- 2: entrada inválida o error de E/S.
- 130: interrupción.

## Límites

- Equilibrio termodinámico perfecto: una sola p y T en todo el recipiente. No
  hay subenfriamiento del líquido ni sobrecalentamiento del vapor coexistiendo,
  ni ebullición o condensación de no equilibrio.
- No hay región 3: un líquido o un bifásico por encima de 623,15 K (16,5 MPa)
  se detiene por dominio.
- No hay burbujas bajo el nivel, risers ni downcomers, así que no hay
  «contracción y expansión» del nivel. El nivel es el volumen de líquido
  dividido por un área constante.
- Metal concentrado a la temperatura del agua; sin pérdidas al ambiente.
- Caudales y calor prescritos. Este recipiente aún no se conecta con la red de
  presiones nodales de C5a, así que las válvulas no fijan los caudales a partir
  de la presión del recipiente. Esa unión, y el lazo de vapor transitorio
  (A9), quedan pendientes.
- Una corrida completada verifica el problema declarado, no una instalación.

# Recipiente de agua con cambio de fase

`dynamic-phase-vessel/v1` (C5b) es el primer modelo transitorio del repositorio
con equilibrio líquido-vapor y presión dinámica. Modela un recipiente rígido
de agua pura (un domo, un separador, un acumulador) con propiedades
IAPWS-IF97 de `steam_tables.py`. El cambio de régimen (bifásico, líquido
comprimido o vapor sobrecalentado) es un evento explícito que localiza el
integrador. Es un módulo autónomo: solo importa `steam_tables.py`, sin
modificarlo, y no se carga en el editor Qt ni en el solver estacionario.
Desde C5c el mismo recipiente es un nodo de la red de presiones
`dynamic-pressure-network/v2`: válvulas, tuberías y bombas fijan sus caudales
con la presión del domo (sección [Acople a la red de presiones](#acople-a-la-red-de-presiones-c5c)).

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
| `dynamic_phase_network.py` | Red v2 (C5c): `validate_phase_network`, `specification_report`, `solve_network`, `network_state`, `simulate_phase_network(config, *, cancel=None)` |
| `dynamic_phase_network_examples.py` | Casos de la red v2 y referencias independientes |
| `gate_dynamic_phase_network.py` | Gate de la red v2; evidencia en `outputs/dynamic_phase_network_gate.json` |
| `data/phase_network_examples/` | `vent_pipe`, `vent_valve`, `astrom_bell_drum`, `pumped_drum`, `flash_tank`, `pump_fill` |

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
- En `dynamic-phase-vessel/v1` los caudales y el calor se prescriben. Para que
  válvulas, tuberías y bombas los fijen con la presión del recipiente se usa la
  red v2 de la sección siguiente. El lazo de vapor transitorio (A9) sigue
  pendiente.
- Una corrida completada verifica el problema declarado, no una instalación.

## Acople a la red de presiones (C5c)

`dynamic-pressure-network/v2` (`dynamic_phase_network.py`) pone uno o varios
recipientes de este modelo dentro de una red de presiones como la de C5a
(`REDES_CON_PRESION.md`). La v1 de la red no se toca: sus archivos, su esquema
y su gate quedan igual; la v2 es otro módulo y cada simulador rechaza el
esquema del otro. Toda la evidencia es **verificación teórica sintética**.

**Nodos.**

- *Recipiente*: los estados (M, U), el régimen, los eventos de fase y los
  límites terminales son los de `dynamic-phase-vessel/v1`; la validación de
  cada recipiente reutiliza `validate_phase_vessel`. Tiene dos puertos:
  `<id>.top` (domo) y `<id>.bottom` (fondo). El domo está a la presión del
  recipiente p y a la cota \(z_0 + H\), con \(H = V/A\). El fondo está a
  \(p + g[\rho_{arriba}(H - L) + \rho_{abajo} L]\), con \(L = V_l/A\): en el
  bifásico, vapor saturado arriba y líquido saturado abajo; en una sola fase,
  la densidad de esa fase. La termodinámica del recipiente sigue usando una
  sola presión (equilibrio); la columna solo entra en la presión del puerto.
  Mientras el recipiente es bifásico, el domo entrega vapor saturado (h_g,
  ρ_g) y el fondo líquido saturado (h_f, ρ_f); en una sola fase, ambos
  puertos entregan esa fase.
- *Frontera de presión*: fase declarada (`liquid`, región 1 de IF97, o
  `vapor`, región 2), cota, p y T. Un estado fuera de la región declarada se
  rechaza, también después de cada evento.
- *Unión*: sin inventario; presión incógnita; balance de masa algebraico;
  mezcla perfecta de entalpía y de volumen específico de lo que entra
  (volumen ideal, sin exceso).

**Elementos.** Las leyes de carga de v1 (tubería \(k q|q|^{n-1} + r q\),
válvula Kv lineal en la apertura, bomba \(H_0 s^2 - k_p q^2\) con retención
ideal) se aplican por unidad de peso del fluido que pasa, cuya densidad es la
del nodo donante (aguas arriba):

\[ \rho g\, \mathrm{perdida}(w/\rho) = p_a - p_b + \rho g (z_a - z_b) \]

con w el caudal másico. Las fuentes de caudal imponen w. La energía que lleva
cada elemento es w por la entalpía del donante. El vapor por una válvula o una
tubería usa la misma ley incompresible con la densidad aguas arriba: no hay
factor de expansión ni flujo crítico. La auditoría informa la caída relativa
máxima Δp/p del vapor y deja una nota si supera 0,1 (umbral propio,
indicativo).

**DAE.** Sigue siendo semiexplícita de índice 1. Dados los (M, U) de todos los
recipientes, sus puertos son referencias de presión, y las algebraicas
(caudales másicos de los elementos con ley de carga y presiones de unión)
tienen la misma jacobiana punto de silla de v1. En cada evaluación se resuelve
Newton a densidades de elemento fijas, dentro de un punto fijo sobre las
densidades aguas arriba. Sin uniones que mezclen fluidos distintos, el punto
fijo termina en 2 vueltas (la segunda confirma los sentidos); con mezcla, la
prueba de dos líquidos a 300 K y 420 K converge a 1e-13. La solución se
memoriza por el vector exacto de inventarios, como en v1, para que la
jacobiana por diferencias del integrador no mezcle redondeo de arranques
distintos. El libro mayor es global: masa y energía que cruzan fronteras más
el calor de los recipientes; las transferencias entre recipientes se cuentan
una sola vez.

**Diagnóstico de especificación** (`specification_report`). Además de las
islas sub/sobredeterminadas de v1 (ahora con caudales másicos impuestos; una
bomba parada no une sus nodos y una isla sin referencia lleva el caudal que
imponen sus balances, revisión C7b), cada
*zona* (nodos unidos por cualquier elemento) lleva una sola fase declarada. Se
rechazan:

- una zona que une un nodo de vapor con uno de líquido (por ejemplo, el domo
  con una frontera de agua): la red no tiene condensadores, atemperadores ni
  inyectores;
- una bomba en una zona de vapor.

Un líquido que en la línea bajaría de su presión de saturación (la purga al
tanque flash, el drenaje del tanque) se trata como líquido hasta el recipiente
o la frontera que lo recibe: el flash ocurre en el recipiente, no en el tubo.

### Referencias y resultados

`python gate_dynamic_phase_network.py --out outputs/dynamic_phase_network_gate.json --overwrite` (salida 0, 8/8).

| Comprobación | Referencia independiente | Tolerancia | Medido |
|---|---|---|---|
| Venteo del domo por tubería lineal a un cabezal de 5,5 MPa | dU = h_g dM integrado en T (Radau, rtol 1e-12) y tiempo por cuadratura dt = −dM/w con w = Δp/(g r) | p, V_l y w < 1e-7 | p 2,4e-10; V_l 8,3e-11 m³; w 2,7e-9 del inicial |
| Venteo por válvula Kv, parada en la presión mínima | misma trayectoria; w por la definición de Kv; tiempo de parada por la misma cuadratura | < 1e-7 | p 6,4e-11; V_l 2,5e-11 m³; parada 63,658 s, 1,7e-9 |
| Recipiente aislado de C5b con los mismos caudales | `simulate_phase_vessel` del domo de Åström y Bell y del venteo de C5b; la red impone los caudales con fuentes | p < 1e-8; V_l < 1e-7 m³; M < 1e-9 | Åström y Bell: p 1,4e-10, V_l 1,2e-9 m³; venteo: 0 (idéntico) |
| Domo con bomba + válvula de alimentación y válvula de vapor | estado estacionario de Q = w_s(p)(h_g(p) − h_alim) y w_bomba(p, nivel) = w_s(p) por `brentq` | deriva < 1e-10 | p 2,0e-14; V_l 4,2e-14 m³; caudales 1,4e-13 |
| Tanque flash: dos recipientes, purga, venteo y drenaje | libro mayor global; leyes recalculadas desde presiones, densidades y caudales de la salida; densidad del donante | conservación < 1e-10; leyes < 1e-10 | ≤ 9,1e-16; 1,4e-14; densidad 0 |
| Llenado por bomba hasta `vapor_disappears` | estados bifásico y líquido desde el mismo (M, U) en el evento; parada en la presión máxima bajo el cierre de la bomba | x < 1e-9; Δp < 1e-7 | x 0; Δp 1,9e-12; ΔT 1,7e-13 K |
| BDF/Radau y refinamiento | las dos referencias de venteo | cada método < 1e-4; refinado ≤ BDF/5 | tubería BDF 1,1e-7, Radau 7,5e-9, refinado 2,4e-10; válvula 6,0e-9, 3,6e-10, 6,4e-11 |
| Especificaciones incompatibles | vapor con líquido, bomba en vapor, sobre y subdeterminado, unión suelta, cierre por evento, frontera fuera de su región, esquema v1, puerto inexistente, campo desconocido | rechazo | 10/10 |

En las 14 corridas del gate la conservación de masa y energía cierra a
≤ 9,1e-16 relativo y el desbalance de uniones es 0.

**Lectura.** En el venteo, el estado del domo sigue la misma trayectoria
dU = h_g dM sea cual sea la ley del elemento: la tubería y la válvula solo
cambian el reloj, y la referencia lo calcula aparte por cuadratura. De 14,85 kg
venteados por la tubería en 150 s, 12,91 kg vienen de líquido evaporado por
flash. La ley en raíz cuadrada de la válvula no es Lipschitz en Δp = 0: el
domo alcanzaría el cabezal en tiempo finito y el integrador se ahoga allí, así
que el caso para en la presión mínima declarada, 50 kPa sobre el cabezal.

En el domo con bomba, el estado estacionario es p* = 5,753 MPa,
L* = 1,253 m y 5,073 kg/s. La corrida queda ahí a 2e-14 hasta el escalón de
+5 % del calor. Después, la presión sube 59 kPa, la bomba entrega
0,046 kg/s menos por su curva y la válvula ventea 0,35 kg/s más. El nivel es
casi indiferente: los 1,25 m de nivel cambian la elevación que pide la bomba en
cerca de 1 m sobre unos 540 m. Por eso el nivel tarda mucho en asentarse y el caso
arranca en el estacionario. Ese k_p (1,1835e7 s²/m⁵) se eligió para que el
nivel estacionario quede cerca de la mitad del domo.

**Clasificación.** Venteos, domo con bomba, tanque flash y llenado:
`analytical_limit` (casos propios). El domo de Åström y Bell en red hereda
`documented_adaptation` y su cotejo pendiente. Ninguno es reproducción
publicada ni comparación con otro simulador.

**Límites de la red v2.**

- Sin factor de expansión ni flujo crítico para el vapor; sin compresor.
- Sin condensadores, atemperadores ni inyectores entre zonas; sin flash en las
  líneas.
- Sin inercia del fluido, sin trabajo de bomba en la energía, adiabática
  fuera de los recipientes.
- Sin tanques de líquido de ρ constante de v1 (se usan fronteras o
  recipientes bifásicos); sin trazador; sin CLI ni diálogo Qt.
- Una corrida completada verifica el problema declarado, no una instalación.

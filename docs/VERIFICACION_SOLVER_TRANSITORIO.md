# Verificación del solver transitorio

## Objetivo de esta etapa

El objetivo inmediato es construir y verificar el solver mediante casos teóricos
reproducibles de equipos y circuitos. La validación experimental se pospone a una
etapa posterior: no es un requisito para completar los hitos numéricos actuales.
Un caso publicado puede representar una instalación industrial sin contener
mediciones de esa instalación; esa diferencia debe conservarse en su procedencia.

Los PR #151, #152, #153 y #154 se integraron, en ese orden, el 16 de noviembre de
2026 en `claude/understand-document-improve-g8xoM`. La base consolidada es
`a06beb5d92b83b80b104ec97f45c4cfb351269f4`. El circuito térmico finito amplía esa
base; no convierte automáticamente los diagramas estacionarios en dinámicos.

## Evidencia exigida por caso

| Evidencia | Pregunta que responde |
|---|---|
| Fuente primaria, versión, parámetros y unidades | ¿Qué problema estamos reproduciendo? |
| Ecuaciones, condiciones iniciales y perturbaciones | ¿El problema está completamente definido? |
| Inventarios y balances por equipo y conjunto | ¿Se conserva lo que debe conservarse? |
| Solución analítica o cálculo de referencia independiente | ¿Se obtiene la trayectoria correcta? |
| Cambio de método y refinamiento de tolerancias | ¿El resultado depende indebidamente del método numérico? |
| Saturación, arranque, parada y límites de dominio | ¿Qué sucede fuera del punto nominal? |
| Procedencia y simplificaciones visibles | ¿Hasta dónde permite concluir la evidencia? |

Cerrar el balance global es necesario pero insuficiente. Un error de signo puede
aparecer tanto en el balance como en su auditoría y dejar un residuo pequeño; por
eso se contrastan también temperaturas y transferencias con referencias externas
al integrador de producción.

## Clasificación obligatoria

1. **Reproducción publicada:** mismos parámetros, ecuaciones y condiciones de
   contorno. Registrar el resultado publicado y su tolerancia o redondeo.
2. **Adaptación documentada:** se toma una topología o formulación publicada, pero
   se cambian propiedades, geometría, fronteras o control. Enumerar esas diferencias;
   no atribuir sus curvas al trabajo original.
3. **Caso límite analítico:** idealización propia con solución independiente, por
   ejemplo acumulación adiabática o relajación exponencial. Comprueba un aspecto
   preciso del solver y no equivale a una planta industrial completa.
4. **Comparación entre simuladores:** requiere ejecutar ambos modelos equivalentes.
   Leer el código de EnergyPlus, Modelica o DWSIM no constituye esa comparación.
5. **Validación experimental:** exige mediciones independientes y evaluación de
   incertidumbre y aplicabilidad. Queda fuera de la etapa actual.

## Secuencia técnica

| Hito | Condición para avanzar |
|---|---|
| Circuito térmico finito: depósito, calentador, bomba, camisa y retorno | Superar los casos y controles de [circuito térmico](CIRCUITO_TERMICO_TRANSITORIO.md), con capacidad limitada y balance común. |
| Conexiones reutilizables entre unidades dinámicas | Reproducir más de una topología y comprobar inicialización consistente, conservación en cada puerto y diagnóstico de especificaciones incompatibles. |
| Intercambiador con inventario y residencia distribuidos | Reproducir un caso publicado completo; demostrar convergencia espacial y temporal. |
| Reactor con cinética y energía acopladas | Verificar balances elementales, calor de reacción, casos rígidos y estabilidad frente a perturbaciones con una referencia reproducible. |
| Cambio de fase y presión dinámica | Requerir propiedades y derivadas termodinámicas consistentes, referencias de equilibrio y manejo explícito de eventos de fase. |

Cada ampliación necesita un caso que la justifique. Si una publicación omite una
geometría, una condición inicial o una señal de entrada indispensable, el caso se
registra como incompleto o adaptado; no se rellenan esos datos presentándolos como
publicados. Los parámetros ajustados a una trayectoria tampoco sustituyen una
verificación independiente.

Los resultados teóricos y sintéticos deben conservar su etiqueta al exportar o
generar conjuntos de datos para futuros modelos de IA. Los dominios no modelados
no se convierten en datos fiables por producir muchas simulaciones.

## Continuación del 22 de noviembre de 2026

Tras la integración del circuito térmico en `0746172`, la primera implementación
de conexiones reutilizables es [`dynamic-network/v1`](REDES_TRANSITORIAS.md):
inventarios de mezcla conectados por puertos de masa, energía y trazador, con
caudales impuestos. Incluye serie, bifurcación/unión y recirculación, comprobación
de condiciones iniciales y de inventarios fijos en todos los eventos, límites
terminales, API/CLI, exportaciones y cuatro casos verificables independientemente.

El caso de EnergyPlus reproduce parámetros publicados; los otros tres son límites
analíticos propios. El gate contrasta BDF/Radau, refinamiento, conservación y las
trayectorias de temperatura/trazador. No es una comparación ejecutada contra otro
simulador ni validación experimental.

Este avance cubre la conexión dirigida de inventarios finitos. Aún no implementa
un ensamblador gráfico de equipos existentes, la inicialización de redes DAE,
presiones/caudales desconocidos, uniones sin inventario ni transporte distribuido.

### Avance del intercambiador distribuido

[`dynamic-heat-exchanger/v1`](INTERCAMBIADOR_TRANSITORIO.md) incorpora inventarios
de ambos fluidos y pared por volúmenes finitos, cocorriente/contracorriente,
eventos, parada/reinicio, API/CLI y perfiles exportables. Se verifican por
separado la integración temporal contra una exponencial matricial independiente,
la convergencia espacial estacionaria contra efectividad–NTU y el retardo
transitorio contra la respuesta Erlang y el límite de flujo pistón.

La geometría y pared del ejemplo MSL 4.1.0 se usan como **adaptación documentada**,
con propiedades constantes y perturbaciones propias. Se mantienen explícitos
el pendiente de reproducción de un caso publicado completo. La conexión del
componente al ensamblador se incorpora en
[`dynamic-network/v2`](REDES_CON_INTERCAMBIADOR.md), con integración simultánea,
editor de conexiones, perfiles y balance que incluye la masa sólida de la pared.
Este avance numérico no cierra todavía el
hito de intercambiador de la tabla ni representa una comparación ejecutada
contra Modelica o validación experimental.


## Continuación de diciembre de 2026

Cada módulo tiene gate en CI, evidencia en `outputs/` y clasificación propia. Ninguno constituye validación experimental ni comparación ejecutada contra otro simulador.

**Reactor agitado transitorio (`dynamic-reactor/v1`).** Tanque líquido de volumen constante con reacción A→B de orden n, Arrhenius, energía con alimentación, calor de reacción, camisa prescrita y calor externo. Integra libros de moles (A, B y A+B) y de energía, con residuo relativo menor que 1e-8. El gate `gate_dynamic_reactor.py` (evidencia `outputs/dynamic_reactor_gate.json`, esquema v2, `synthetic_theoretical_verification`, sin otro simulador) cumple 7/7 checks y sale con código 0. Usa referencias independientes del integrador: raíces algebraicas, jacobiano analítico, expm, fórmula cerrada, cuadratura y una órbita periódica por `solve_bvp`. El nominal adaptado de Seborg et al. (`documented_adaptation`; parámetros transcritos, cotejo con la fuente primaria pendiente) resulta ser un punto de silla. La especificación original se cumplía en 4 de 7 criterios. Tres checks se revisaron sin relajar umbrales y cada uno conserva su criterio original con `met: false`. La respuesta lineal usa ahora un estimador central con el mismo δ: error de 9,2e-5 frente a 8,9e-3 del unilateral (error del estimador especificado). En BDF frente a Radau, el ejemplo pasó a rtol=1e-10 por estudio de convergencia: 7,3e-6 K frente a 4,4e-4 K con rtol=1e-8. Es un hallazgo del producto. El escalón de T_c a 305 K no tiene estacionario estable (premisa física falsa) y se verifica como ciclo límite: P=131,574 s, extremos 362,45–405,45 K y multiplicador de Floquet 0,0985, con BDF y Radau dentro de 1,3e-7 en el periodo y 3e-6 K en los extremos. El ciclo es un resultado propio de la adaptación, no una curva publicada. Detalle en `docs/REACTOR_TRANSITORIO.md`.

**Tanques con descarga por gravedad (`dynamic-gravity-network/v1`).** Es el primer modelo con caudal dependiente del estado. Los tanques son atmosféricos y de sección constante; descargan libremente por orificio (q = a√(2gh), con Cd incluido en a) o de forma lineal (q = h/R), y las bombas tienen caudal prescrito y reparto. Sigue siendo una EDO explícita, sin DAE ni red hidráulica algebraica. El gate `gate_dynamic_gravity_network.py` contrasta el modelo con referencias independientes del integrador: Torricelli cerrado (nivel 8,6e-16 rel., tolerancia 1e-7; tiempo de parada exacto); estacionario algebraico del cuádruple tanque de Johansson (2000, punto P−) a 1,7e-15, con h1, h2 y h4 dentro del 1,1 % de lo publicado y T_i a ±0,63 s; exponencial matricial de la linealización del artículo para un escalón del 1 % (0,50 % de la variación; el error cae ×4,00 con 0,5 %); cascada lineal por `expm` (1,2e-9); mezcla exponencial τ = m/ṁ (5,2e-9 en fracción, 2,1e-7 K); BDF y Radau con refinamiento. El caso de Johansson se clasifica como adaptación documentada: los valores están transcritos y su cotejo con la fuente primaria está pendiente. El h3 publicado (1,8 cm) difiere del calculado (1,63 cm, coherente con el T3 = 23 s publicado); se registra como discrepancia conocida sin ajustar parámetros. Es verificación teórica sintética; no hay validación experimental ni comparación ejecutada con otro simulador. Detalle en [REDES_POR_GRAVEDAD.md](REDES_POR_GRAVEDAD.md).

**Piloto compilado a red conservativa.** `dynamic_pilot_network.py` traduce casos `dynamic-tank` v1/v2/v3 con entradas prescritas a JSON público `dynamic-network/v1`. El tanque es un inventario variable; la pared, un inventario fijo de masa equivalente `heat_capacity_J_K/cp`, excluida de la masa de líquido; la camisa y el depósito, inventarios fijos. Los caudales de servicio salen de `solve_circuit` en cada intervalo. PI, actuador dinámico, lecturas indicadas, fluido distinto en la camisa, cambios de temperatura ambiente y puntos hidráulicos fuera de curva se rechazan de forma explícita. `gate_dynamic_pilot_network.py` compara ambos motores de producción en los mismos tiempos con seis ejemplos del piloto sin PI. Error máximo de temperatura: 2.7e-6 K (tolerancia 2e-4 K); trazador: 1.0e-9; diferencia frente a `expm` de capacidades y conductancias con tolerancias refinadas: ≤ 6.5e-8 K (tolerancia 2e-5 K); residuo de la red: ≤ 1e-15. `energyplus_adiabatic` requiere igualar el cp del tanque, que está desacoplado. La igualdad de energía total (1e-8) se exige con rtol=1e-10; con las tolerancias de cada caso `cooling_feed_step` da 1.08e-8 y queda informado. Coincidir con el piloto verifica el adaptador y ambos integradores; no es una comparación con otro simulador ni una validación experimental. Detalles en [PILOTO_EN_RED.md](PILOTO_EN_RED.md).

**Soplo único de Anzelius–Schumann (intercambiador, límite un fluido + pared).** `dynamic_heat_exchanger.py`, sin cambios y con la película fría anulada, se contrasta con la solución cerrada de Anzelius (1926) y Schumann (1929), evaluada con `quad` e `ive` sin el lado derecho de producción. El caso usa ξ_L = 2 y 8 y C_w/C_f = 2. La variable τ = G(t − x/u)/C_w absorbe exactamente el inventario de fluido en tránsito. Con ξ_L = 8, el error L1 de la salida converge con orden 0,98 (N = 16–128). La extrapolación de Richardson 64/128 deja un error máximo de 7,9·10⁻⁴ para t ≥ 1,5 L/u, frente a 1,1·10⁻² sin extrapolar. Con ξ_L = 2, el salto e^(−2) en el frente reduce el orden L1 a 0,75 (tiende a ½); fuera de esa ventana el orden es 0,99. BDF y Radau difieren en menos de 6·10⁻⁶ K, y la exponencial exacta del sistema semidiscreto, en menos de 6·10⁻⁶ K. El residuo de energía es de 10⁻¹⁵ y el lado frío permanece inerte. Clasificación `published_reproduction` de la solución analítica; el cotejo de los valores tabulados con las fuentes primarias está pendiente. No reproduce un intercambiador de dos corrientes publicado completo ni constituye validación experimental: el hito queda avanzado, no cerrado. Evidencia: `outputs/dynamic_heat_exchanger_single_blow_gate.json`; detalle en `docs/INTERCAMBIADOR_SOPLO_UNICO.md`.

**Dos corrientes con pared dominante (intercambiador, C2 avance).** `dynamic_heat_exchanger.py`, sin cambios y con ambas películas activas, se contrasta con la solución continua del mismo modelo por transformada de Laplace: la pared se elimina de forma algebraica y el sistema 2×2 en x se resuelve con modos anclados (contracorriente) o con exp(M L) cerrada (cocorriente). La inversión se hace con Talbot y se contrasta con Euler (≤ 1,5·10⁻⁸ en θ). La transformada coincide con un disparo directo del sistema y cumple los teoremas del valor final (efectividad–NTU) e inicial (salto e^(−NTU) del límite de Romie). Son tres casos gas–gas con C_f/C_w = 10⁻⁴: contracorriente equilibrado con escalón caliente, contracorriente desequilibrado (C_r = 0,5) con escalón frío y cocorriente. Las dos salidas convergen con orden L1 de 0,994–0,996 (N = 16–128). Richardson 64/128 deja un error máximo de 8,9·10⁻⁶ a 1,8·10⁻⁵ y cae con orden ≈ 2. BDF y Radau difieren en ≤ 3·10⁻⁶ K, igual que la expm del sistema semidiscreto; el residuo de energía es de 5·10⁻¹⁵, y la energía intercambiada con Richardson queda en ≤ 4,4·10⁻⁶ relativo. Frente a la formulación sin inventario de fluido (Romie 1984), la extrapolación queda a ≤ 5,7·10⁻⁵. Clasificación `analytical_limit`: la formulación es publicada (descripción transcrita; cotejo con la fuente primaria pendiente), pero los parámetros son propios y no se compararon valores tabulados, así que **no** es la reproducción de un caso publicado completo y el hito sigue abierto. Evidencia: `outputs/dynamic_heat_exchanger_two_stream_gate.json`; detalle en `docs/INTERCAMBIADOR_DOS_CORRIENTES.md`.

**Red multifluido (`dynamic-network/v3`).** Circuitos hidráulicamente separados con fluidos de Cp y densidad constantes propios, acoplados solo por la pared del intercambiador o por `heat_links`; la energía de cada puerto usa el Cp del donante. Clasificación: caso límite analítico y comparación interna contra el intercambiador verificado; no es comparación entre simuladores ni validación experimental. Evidencia (`outputs/dynamic_network_multifluid_gate.json`): exponencial matricial independiente de dos circuitos aceite/agua con contacto térmico, parada y reinicio simultáneos: error ≤ 4,5×10⁻⁶ K (umbral 2×10⁻⁴ K), refinamiento con reducción mayor que ×5, BDF y Radau; efectividad–NTU con Cr = 0,754: 0,110 K con N = 128 (umbral 0,2 K) y orden observado 0,996; cotejo con `dynamic_heat_exchanger` aislado: 1,2×10⁻⁵ K; un fluido en v3 reproduce v1/v2 sin diferencia; residuo relativo de energía ≤ 1,3×10⁻¹⁵ y masa por fluido exacta. Las propiedades de agua y aceite son valores propios ilustrativos. El editor Qt de redes aún no admite v3.

**Lienzo PFD a red transitoria (C3).** `dynamic_pfd_network.py` traduce un diagrama del lienzo, resuelto por el solver estacionario, a `dynamic-network/v3`: recipientes como inventarios variables (ρ·S·llenado), intercambiadores de un lado, bombas, válvulas, mezcladores y divisores como inventarios fijos con la potencia que reproduce sus temperaturas, e intercambiadores de dos lados como dos inventarios con un `heat_link` de UA deducido (modelo agrupado). Cada valor deducido lleva procedencia `from_pfd`, `assumed_default` o `user`; reactores, columnas, separadores, cambio de fase, gas, energía y mezclas de composición se rechazan con su motivo. Clasificación: `documented_adaptation` más `analytical_limit`. `gate_dynamic_pfd_network.py`: con `hydraulic`, `pasteurizer` y un caso sintético de tolueno y agua, |dT/dt| en t = 0 ≤ 1,3e-16 K/s y deriva 0 K en toda la corrida; un escalón de alimentación frente a una exponencial matricial armada desde el JSON público da ≤ 3,3e-6 K (tolerancia 2e-4 K); 10/10 rechazos esperados. Verifica el adaptador, no la dinámica de una instalación: residencias y llenados por defecto son supuestos. Detalles en [PFD_A_RED_TRANSITORIA.md](PFD_A_RED_TRANSITORIA.md).

**Tablas de vapor IAPWS-IF97.** `steam_tables.py` implementa IAPWS-IF97 (R7-97(2012)) para las regiones 1, 2 y 4, con la frontera B23 solo para delimitar el dominio; fuera de él lanza ValueError y no extrapola. Reproduce los 44 valores de verificación oficiales (Tablas 5, 15, 35, 36 y B23) en las 9 cifras publicadas, coincide con el paquete `iapws` dentro de 1e-10 en 665 puntos y cumple las identidades termodinámicas. Frente a IF97, el modelo actual (Antoine + Cp de gas ideal) desvía p_sat como máximo 0.42 % y T_sat 0.24 K, pero sobrestima el calor latente de +0.6 % a 1 bar hasta +10.7 % a 40 bar. Implementación y referencia las hizo un mismo agente (independencia solo de datos: tablas de verificación distintas de las de coeficientes, más `iapws`). Detalle en `docs/TABLAS_VAPOR_IF97.md`.

**Calibración v3.** Desde C1, `calibrate_study` admite casos `dynamic-tank/v3` con las reglas de v1/v2 (PI deshabilitado, entradas por escalones registradas, mismo equipo y sin mezclar esquemas). Estima `utility_loop.ua_ambient_W_K` y `utility_loop.heater_efficiency` y observa `utility_reservoir_temperature_K`. La verdad sintética procede de una exponencial matricial por tramos independiente del integrador (trayectoria 3,7e-7 K). Es un caso límite analítico. El diseño del ensayo sintético se revisó después de ver resultados; las reglas adoptadas y los diseños previos (casos informativos) están en [CALIBRACION_TRANSITORIA.md](CALIBRACION_TRANSITORIA.md).

**Comparación ejecutada contra OpenModelica (C6).** Es la primera evidencia de la categoría 4. OpenModelica `v1.28.0-dev.beta.2` (paquete apt `omc 1.28.0~dev.beta.2-1`, instalado en la máquina de trabajo) ejecutó modelos Modelica escritos a mano con las mismas ecuaciones discretizadas, estados, condiciones iniciales y eventos que nuestro solver. Los casos son tres de `dynamic-network/v1` (cascada, recirculación con parada y reinicio, depósito con los parámetros publicados de EnergyPlus) y dos de `dynamic-heat-exchanger/v1` (adaptación MSL en contracorriente con 20 celdas, escalón, parada y reinicio; cocorriente con 20 celdas). Con IDA y DASSL a tolerancia 1e-8 frente a nuestro BDF con las tolerancias de cada caso, la diferencia máxima de temperatura es de 1,7e-5 K en el intercambiador MSL y de 3,7e-5 K en el de cocorriente (umbral 1e-4 K), y de 1,4e-6 K en las redes. Con tolerancias de 1e-11 en ambos lados baja a ≤ 1,2e-7 K (umbral 1e-6 K). IDA y DASSL coinciden entre sí a 1e-11 K con la tolerancia nominal, y el residuo de energía de Modelica es ≤ 1,1e-14. Un parámetro perturbado 1 % solo en Modelica separa las trayectorias entre 7 y 2700 veces el umbral; el criterio original de 10 veces no se cumple en el depósito de EnergyPlus y queda registrado con `met: false`. Esto verifica la implementación de las ecuaciones declaradas con otro compilador y otros integradores. No verifica la física compartida por ambos modelos ni usa componentes de la MSL, y no es validación experimental. El mismo agente escribió ambos modelos. Script `tools/comparar_openmodelica.py` (sin omc informa «omitido»), evidencia `outputs/comparacion_openmodelica.json`; detalle en [COMPARACION_OPENMODELICA.md](COMPARACION_OPENMODELICA.md).
**Redes con presiones nodales (`dynamic-pressure-network/v1`, C5a).** Primer modelo con presiones desconocidas y caudales fijados por la hidráulica: uniones sin inventario con carga incógnita, tanques con gas a presión fija o colchón cerrado politrópico, tuberías \(k q|q|^{n-1} + r q\), válvulas Kv con la convención de `dynamic_hydraulics`, bombas \(H_0 s^2 - k_p q^2\) con retención ideal y caudales impuestos. La DAE es semiexplícita de índice 1 y se reduce resolviendo en cada evaluación el sistema de gradiente global (Todini y Pilati, 1988) sobre caudales y cargas; los balances de unión cierran a redondeo (≤ 2e-19 m³/s) y la conservación global a ≤ 1,5e-15 relativo. La especificación se diagnostica por islas con referencia de presión (subdeterminado o sobredeterminado), también tras cada evento; las cargas aisladas por válvulas cerradas se informan como indeterminadas. El gate `gate_dynamic_pressure_network.py` (evidencia `outputs/dynamic_pressure_network_gate.json`, 10/10, salida 0) usa referencias independientes del integrador y del solver nodal: vaciado presurizado por tubería, unión y válvula con t(q) cerrado (nivel 7,1e-12; parada 8,2e-13), colchón cerrado por cuadratura (4,1e-9), dos tanques con igualación cerrada (9,5e-10), red mallada contra Hardy Cross por mallas (caudales 2,0e-14 del pico), bomba contra `solve_circuit` (6,2e-16) y llenado cerrado (1,9e-15), red lineal por reducción de Kron y `expm` (7,2e-10), linealización analítica de bomba + colchón n = 1,4 con cociente de errores 4,01/4,00, reinicialización en eventos y BDF/Radau con refinamiento. Todos los casos son `analytical_limit`; la red mallada tiene valores propios con la forma de los ejemplos de libro (no se transcribió una red publicada; cotejo pendiente). Hallazgo del producto: con arranque en caliente, la jacobiana por diferencias del integrador dividía redondeo del solver algebraico por incrementos de atol·√ε y rompía los invariantes lineales (1,4 % de masa con BDF rtol 1e-6); se corrigió reusando la solución exacta por vector de niveles. No hay inercia del fluido, cavitación ni cambio de fase; no es comparación ejecutada contra otro simulador ni validación experimental. Detalle en [REDES_CON_PRESION.md](REDES_CON_PRESION.md).

**Recipiente con cambio de fase (`dynamic-phase-vessel/v1`, C5b).** Primer modelo transitorio con equilibrio líquido-vapor y presión dinámica: recipiente rígido de agua pura con metal concentrado, estados diferenciales masa total M y energía interna total U (los balances globales del modelo simple de Åström y Bell, 2000) y estado algebraico IAPWS-IF97 de `steam_tables.py` (regiones 1, 2 y 4; el módulo no se modificó). El régimen (bifásico, líquido comprimido, vapor sobrecalentado) cambia en eventos explícitos que localiza el integrador (x = 0, x = 1, p = p_sat(T), T = T_sat(p)); el estado reconstruido desde el mismo (M, U) es continuo (título 1e-18, salto de presión 1,5e-13). El gate `gate_dynamic_phase_vessel.py` (evidencia `outputs/dynamic_phase_vessel_gate.json`, 9/9, salida 0) usa referencias que no importan el modelo: identidades IF97 en saturación (h = u + p v a 1,8e-16; Gibbs 5,1e-6 y Clapeyron 1,4e-4, que miden la consistencia interna de la formulación industrial y que el modelo no usa), tiempos cerrados de secado, llenado de líquido y condensación a volumen específico fijo (≤ 8,8e-16) con trayectorias contra equilibrio por bisección en presión con `properties_px` (≤ 1,5e-14), despresurización adiabática por venteo contra dU = h_g dM integrado con T como variable independiente (p 6,7e-9; masa evaporada por flash 209,6 kg de 242,4 kg venteados, 9,5e-11), domo de Åström y Bell contra sus ecuaciones (V_w, p) con coeficientes e_ij de IF97 (p 1,5e-10; V_w 1,3e-9 m³; deriva estacionaria 0), especificaciones inválidas rechazadas y BDF/Radau con refinamiento (venteo 1,6e-6 → 6,7e-9). La conservación cierra a ≤ 1e-15 relativo en todas las corridas. Los casos propios son `analytical_limit`; el domo es `documented_adaptation` (volumen, metal y c_p transcritos sin la fuente: cotejo pendiente; escenario propio) y no reproduce la «contracción y expansión» del nivel, que necesita el modelo de risers. No hay región 3 ni no equilibrio, y en v1 los caudales se prescriben (el acople con la red de presiones es C5c, abajo); no es comparación ejecutada contra otro simulador ni validación experimental. Detalle en [CAMBIO_DE_FASE.md](CAMBIO_DE_FASE.md).

**Red de presiones con recipientes bifásicos (`dynamic-pressure-network/v2`, C5c).** Acopla el recipiente de C5b a la red de presiones de C5a sin modificar ninguno de los dos: cada recipiente (estados M, U; IF97; eventos de fase) es una referencia de presión con un puerto de domo (vapor saturado, a p) y uno de fondo (líquido saturado, a p más la columna de vapor y líquido); las fronteras declaran fase líquida (región 1) o vapor (región 2); cada elemento usa las leyes de carga de v1 por unidad de peso del fluido donante, con caudal másico y la densidad y entalpía aguas arriba. La DAE sigue siendo de índice 1: Newton en caudales y presiones de unión a densidad fija dentro de un punto fijo de densidades aguas arriba, con memoria por inventarios exactos. El diagnóstico agrega zonas de una sola fase (rechaza unir vapor con líquido y bombas en vapor) a las islas sub/sobredeterminadas de v1. El gate `gate_dynamic_phase_network.py` (evidencia `outputs/dynamic_phase_network_gate.json`, 8/8, salida 0) usa referencias que no importan la red: venteo del domo por tubería lineal y por válvula Kv contra la trayectoria dU = h_g dM integrada en T con el tiempo por cuadratura (p 2,4e-10 y 6,4e-11; tiempo de parada 1,7e-9), el recipiente aislado de C5b con los mismos caudales impuestos (domo de Åström y Bell 1,4e-10; venteo idéntico), el estado estacionario algebraico de un domo alimentado por bomba y válvula contra su presión y venteado por válvula (deriva 2e-14; tras un escalón de calor la presión sube, la bomba entrega menos y la válvula ventea más), un tanque flash con dos recipientes (leyes de elemento recalculadas desde la salida 1,4e-14), el evento `vapor_disappears` dentro de la red (Δp 1,9e-12), BDF/Radau con refinamiento y 10/10 especificaciones incompatibles rechazadas. La conservación cierra a ≤ 9,1e-16 relativo. Los casos son `analytical_limit`, salvo el domo de Åström y Bell, que hereda `documented_adaptation`. El vapor usa la ley Kv incompresible con la densidad aguas arriba (sin factor de expansión ni flujo crítico; la auditoría informa Δp/p); no hay flash en las líneas, condensadores, inercia del fluido ni trabajo de bomba en la energía; no es comparación ejecutada contra otro simulador ni validación experimental. Detalle en [CAMBIO_DE_FASE.md](CAMBIO_DE_FASE.md#acople-a-la-red-de-presiones-c5c).

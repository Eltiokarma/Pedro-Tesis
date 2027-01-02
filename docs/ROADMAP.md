# ROADMAP — qué sigue en el proyecto

> Documento vivo para los agentes (Codex/ChatGPT, Claude) que trabajan aquí
> todos los días. Escrito el 2026-11-30 a partir del estado real del repo.
> Cuando cierres una tarea, márcala con ✅, pon la fecha y el número del PR.
> Si una tarea resulta mal planteada, corrígela aquí en el mismo PR; no la
> saltes en silencio.

## 0. Estado al 2026-11-30 (verificado)

> Actualización 2026-12-11: `main` se adelantó a la antigua rama por
> defecto y es la base de trabajo. Corrección 2026-12-15: el ajuste
> «Default branch» de GitHub **sigue** en
> `claude/understand-document-improve-g8xoM` (verificado con
> `gh api repos/Eltiokarma/Pedro-Tesis --jq .default_branch`); cambiarlo es
> la tarea 0.3, aplazada por Karma el 2026-12-24. Lo de abajo describe el estado del
> 2026-11-30.

- **La rama por defecto del repo es `claude/understand-document-improve-g8xoM`,
  no `main`.** Ahí se mergearon los PR #149 a #157. `main` quedó congelado en
  el PR #148 (24 de julio) y le faltan 39 commits. `main` no tiene nada
  propio: se puede adelantar a la rama por defecto sin conflictos. Esa
  decisión es de Karma (ver Fase 0).
- El trabajo de Codex del 15 al 22 de noviembre **sí está integrado** en la
  rama por defecto: auditoría física industrial (#151), piloto de tanque
  transitorio (#152), calibración (#153), instrumentación (#154), circuito
  térmico finito (#155) y redes transitorias con intercambiador distribuido
  (#157). CI verde en todos.
- **Hay una rama huérfana con trabajo terminado:** `claude/friendly-sagan-w4gsyt`
  (27 commits del 6 de noviembre, Auditoría UI 3 §3, §4.1 y §4.2: selector de
  equipo comercial, humedad de torta, un segfault al cerrar la app, sistema
  de unidades en diálogos). Nunca tuvo PR. Al mergearla sobre la rama por
  defecto hay **un solo conflicto**, en `tests/test_component_balance.py`.
- `docs/TRABAJOS_FUTUROS.md` está cerrado al 100 %: no es fuente de
  pendientes.
- Barrido físico: 64/64 ejemplos pasan; 10 con estado `warning` (ethanol,
  rxn_flash_col, talara, soap, cement, glass, centrifuge, boiler_ft,
  feed_effluent, hen), casi todas por pseudocomponentes o fase declarada.
  *Actualización 2026-12-15 (D3, PR #161): quedan 8 en `warning`;
  `feed_effluent` y `hen` se arreglaron. La causa de cada uno está en
  `docs/D3_EJEMPLOS_WARNING.md`. Actualización 2026-12-24 (D4, PR #167): quedan 7;
  `centrifuge` pasó a `ok` (`docs/D4_CENTRIFUGA.md`). Actualización
  2026-12-24 (D2, PR #179): 65/65, con el nuevo `axial_compressor` en `ok`
  y los mismos 7 `warning`.*
  *Actualización 2026-12-24 (D3.3, PR #170): quedan 6 en `warning`;
  `cement` pasa a `ok` con Cp con fuente; `soap` sigue en `warning`
  porque su Cp es estimado (decisión de Karma;
  `docs/D3_3_CP_SOLIDOS.md`).*
  *Actualización 2026-12-24 (D1, PR #183): quedan 7 en `warning`;
  `haber_rec` pasa a `warning` por el Joule-Thomson de su purga
  (`docs/D1_ENTALPIA_RESIDUAL.md`).*
  *Actualización 2026-12-24 (A4, PR #193): 66/66, con el nuevo
  `lazo_vapor_lacteo` en `ok`. Conteo con `gate_physical_examples.py`
  sobre #170, #183, #186, #187, #188, #189, #191 y #193 juntos: 66/66 y
  7 en `warning` (ethanol, haber_rec, rxn_flash_col, talara, soap, glass,
  boiler_ft).*
  *Actualización 2026-12-25 (D3.2, PR #197): 66/66 y 13 en `warning`; el
  detector de fase imposible sube a `warning` y pasan a ese estado
  `smr_eq`, `industrial`, `hno3`, `sidedraw`, `nested_recycle` y
  `double_effect` (fases imposibles pendientes, D3.6 y D3.7); los demás
  ejemplos marcados se corrigieron (`docs/D3_EJEMPLOS_WARNING.md`).*
  *Actualización 2026-12-25 (#195 y #197 juntos): 66/66 y 14 en
  `warning`; a los 13 de arriba se suma `leche_gloria`, que pasa a
  `warning` por las especies sin M con fuente (PR #195,
  `docs/MASA_MOLAR_SOLIDOS.md`).*
  *Actualización 2026-12-25 (#196 con #195): 66/66 y 15 en `warning`;
  `lazo_vapor_lacteo` pasa a `warning` porque sus evaporadores copian la
  corriente S-mid de `leche_gloria` (S-concentrado intermedio, mismo
  aviso de fase; `docs/A4_LAZO_LACTEO.md`).*
- No existía un roadmap ni un documento de visión. Lo más cercano es
  `docs/CONCEPTO_FICHA_SIMULABLE.md`, que se declara a sí mismo «concepto,
  no plan».

## 1. Reglas de trabajo para el agente diario

1. **Base:** parte siempre de `main`, que está al día desde el 2026-12-11.
   Ojo: en GitHub la rama por defecto todavía es
   `claude/understand-document-improve-g8xoM` (congelada como historial)
   hasta que Karma la cambie (tarea 0.3), así que un clon nuevo o un PR
   abierto desde la web apuntan ahí: elige `main` a mano. Nunca hagas push
   directo a `main`: siempre rama propia + PR.
2. **Una tarea del roadmap = un PR chico.** Si una tarea no cabe en un día,
   pártela aquí mismo en subtareas antes de empezar.
3. **Pruebas en verde antes de pedir merge:** la suite con
   `QT_QPA_PLATFORM=offscreen python -m pytest`, el gate del área tocada
   (`gate_*.py`) y el código de salida del proceso (la Auditoría UI 3 halló
   un segfault que «N passed» tapaba).
4. **La cultura del repo manda:** cada número con fuente, cada caso
   clasificado según `docs/VERIFICACION_SOLVER_TRANSITORIO.md` (reproducción
   publicada, adaptación, límite analítico, comparación ejecutada,
   validación experimental). No presentes un ajuste ni un valor inventado
   como dato publicado.
5. **Documenta al cerrar:** actualiza el doc del área y este roadmap en el
   mismo PR. Agrega una línea a `docs/BITACORA.md` (fecha, tarea, PR,
   resultado, qué quedó pendiente).
6. Si algo requiere una decisión de Karma (alcance, negocio, gasto), no la
   tomes tú: déjala en la sección 8 como pregunta abierta y sigue con otra
   tarea.
7. **Formato de tareas (lo lee `docs/tablero.html`; no se edita a mano).**
   Cada tarea es una viñeta que empieza con su código (`0.3`, `A1`, `A3.7`,
   `C3a`): `- [ ]` pendiente, `- [~]` en curso, `- [x] ✅ fecha` hecha, con
   «PR #N» cuando se conozca. Las subtareas van con sangría, con casilla o
   en viñeta simple (`- A3.1 …`; sin casilla, el ✅ la da por hecha). Una
   pendiente con una nota `*Avance fecha:*` cuenta como en curso. Las
   dependencias van en el texto de la tarea, antes de sus subtareas, como
   `*Requiere: A4, C5.*`; `*Requiere: Karma.*` marca lo que espera una
   decisión o un ajuste suyo. Poner dependencias solo donde el orden no es
   obvio. `tests/test_tablero.py` corre el parser sobre este archivo.

## 2. Fase 0 — Higiene de ramas (primero, 1–2 días)

- [x] ✅ 2026-12-15 **0.1 Integrar `claude/friendly-sagan-w4gsyt`.** Merge
  `--no-ff` (27 commits conservados). Conflicto en
  `tests/test_component_balance.py` resuelto uniendo las claves de #151 y
  `mech_sep_cake_moisture`; 4 pruebas de `tests/test_cake_moisture.py`
  adaptadas a los ejemplos corregidos por #151 (`salt_crystal` sin FL-101;
  `sugar` FL-101 con solo sacarosa sólida y η 0,83), sin tocar física ni
  tolerancias. Las 1193 líneas borradas de `flowsheet_qt.py` son
  `BlockEditDialog` y `_open_advanced`; el menú Simulación se conserva.
  Barrido físico 64/64 con los mismos 10 `warning`.
- [x] ✅ 2026-12-11 **0.2 CI:** `.github/workflows/physics-tests.yml` se
  disparaba solo en PR hacia tres ramas `codex/*` ya mergeadas y hacia la
  antigua rama por defecto. Ahora corre en PR hacia `main` y en cada push a
  `main`.
- [ ] **0.3 Rama por defecto en GitHub (aplazada por Karma).** El
  2026-12-11 `main` se adelantó por fast-forward a la antigua rama por
  defecto más este roadmap, y se marcó esta tarea como hecha. No lo estaba:
  el 2026-12-15 `gh api repos/Eltiokarma/Pedro-Tesis --jq .default_branch`
  devuelve todavía `claude/understand-document-improve-g8xoM`. Falta que
  Karma elija `main` en Settings → General → Default branch (los agentes no
  tienen ese permiso). Después se puede borrar la antigua rama, la última
  de `ramas_a_borrar.txt`. Corregido el 2026-12-15 en el PR #160.
  *Aplazada 2026-12-24:* Karma decidió dejarla como está por ahora («hay
  que dejarlo»). No se lista más como pendiente suya; los PR siguen
  apuntando a `main` a mano.
- [x] ✅ 2026-12-15 **0.4 Limpieza (inventario):** `docs/RAMAS_REMOTAS_2026-12.md`
  (95 ramas: 49 fusionadas, 34 integradas vía PR, 12 con trabajo no
  integrado). **Borrado pendiente de aprobación de Karma**; cuatro ramas de
  `ramas_a_borrar.txt` (#158) tienen commits fuera de `main` y
  `solver-convergence-warnings-j3hri6` tiene 7 arreglos del solver sin PR.

## 3. Frente A — Lazo de vapor y ahorro energético (PRIORIDAD 1)

**Objetivo (pedido de Karma, 2026-11-30):** que el sistema simule bien un
lazo de vapor completo —generación, distribución, uso, trampas, condensado y
retorno— en cualquier industria que transfiera calor con vapor, y que pueda
comparar medidas de ahorro con las máquinas actuales del mercado, incluidos
sus elementos de seguridad, puestos donde tienen que entrar en el proceso.

### Lo que ya existe (no rehacer)

- Caldera con puertos `agua_in`, `combustible`, `vapor_out`, `blowdown`,
  `chimenea` (`equipment_ports.py`, `BOILER_PORTS`).
- Turbina/expansor de vapor húmedo (`steam_expander.py`), ejemplos
  `rankine`, `steam_turbine`, `letdown`, `boiler_ft`, `reformer_whb`,
  `double_effect`, `sugar`, `leche_gloria`, `pasteurizer`, `beer`.
- Lazos de servicio automáticos (`auto_aux`), WHB de Sinnott, servicios
  BFW/COND/STEAM/BLOWDOWN en el solver.
- Válvula de alivio en el catálogo de costos (`"Valve — relief"`).

### Lo que falta (hallado al revisar el código)

- **Propiedades del agua:** hoy son Antoine + Cp integrado, no tablas de
  vapor (`steam_expander.py` lo dice en su docstring). Para un lazo de vapor
  serio esto es la base.
- **No hay bloques** de trampa de vapor, tanque flash de revaporizado,
  retorno de condensado, desaireador, desobrecalentador, PRV de estación
  reductora, mirilla/visor ni válvula de seguridad como equipo de proceso.
  `TRABAJOS_FUTUROS.md` ítem 9 los difirió «mientras ningún ejemplo los
  use»: el ejemplo A4 es esa razón.
- No hay indicadores de ahorro (retorno de condensado, revaporizado
  recuperado, costo del vapor, ahorro por medida).

### Tareas, en orden

- [x] ✅ 2026-12-15 **A1 Tablas de vapor IAPWS-IF97.** Módulo `steam_tables.py` (regiones
  1, 2, 4; h, s, v, T_sat, P_sat). Usar la librería `iapws` o implementación
  propia, pero **verificada contra las tablas de verificación oficiales de
  IAPWS-IF97** en un `gate_steam_tables.py`. Medir cuánto se desvía el
  modelo actual (Antoine + Cp) y documentarlo.
  *Hecho:* `steam_tables.py` propio (regiones 1, 2, 4; B23 solo como límite
  de dominio). `gate_steam_tables.py`: 44/44 valores de verificación de
  R7-97(2012) idénticos a 9 cifras; `iapws` 1.5.5 coincide ≤ 7,6e-11 en 665
  puntos. El modelo actual sobrestima h_fg de +0,6 % (1 bar) a +10,7 %
  (40 bar); p_sat ≤ 0,42 %. Ver `docs/TABLAS_VAPOR_IF97.md`.
- [ ] **A2 Conectar IF97 al solver** para corrientes de agua pura
  (vapor/condensado/BFW), sin romper los goldens de los ejemplos que no son
  de vapor. Regenerar goldens solo con justificación escrita.
  - [x] ✅ 2026-12-15 **A2.1 Vapor de agua pura** (PR #162): agua pura =
    otras especies ≤ 1 ppm; la parte vapor usa IF97 a la p de la corriente,
    cero trasladado con H_REF = h_f(25 °C) = 104,838 kJ/kg; líquido y
    mezclas sin cambio. 16/64 goldens movidos, todos con vapor de agua
    pura, justificados en `docs/A2_IF97_SOLVER.md`.
  - [x] ✅ 2026-12-15 **A2.2 Turbina y compresor de vapor por IF97** (PR #162),
    con cierre H_sal − H_ent = W − Q exacto; inspector y burbuja muestran
    la misma h.
  - [ ] A2.3 Líquido de agua pura (condensado/BFW) por IF97: cierra el
    error e del salto de fase (≤ 0,37 % de h_fg a 60 bar) pero mueve los
    goldens de todos los ejemplos con agua de enfriamiento.
  - [ ] A2.4 Desviación de gas real del agua en mezclas con vapor
    (smr_eq M-101, talara R-SMR).
  - [x] ✅ 2026-12-24 **A2.5 ρ, Cp y μ del vapor de agua pura por IF97 en el
    inspector** (PR #171): ρ y Cp por IF97 (vapor y líquido de agua pura),
    μ por IAPWS R12-08 (Tabla 4: 11/11); cada fila dice su fuente; solo
    visualización, ningún golden movido. Conductividad (R15-11) anotada,
    sin implementar. Ver `docs/A2_IF97_SOLVER.md`.
  - [x] ✅ 2026-12-24 **A2.6 Dimensionamiento de calderas y servicios con
    IF97** (PR #189): `steam_utilities.py`; Δh del vapor de calefacción
    a su presión declarada (5/11/40 barg: 2 086,7 / 1 987,3 / 1 710,8 kJ/kg
    en vez de 2 200 / 2 000 / 1 700), generación de los WHB a p_sat(T_sat)
    con BFW saturado (supuesto), caldera por Δh de sus corrientes, lazo de
    vapor y ΔT_lm con vapor y condensado saturados. 10 sitios medidos;
    3 goldens movidos (ISBL de boiler_ft, reformer_whb y talara), ningún
    estado cambia. Ver `docs/A2_IF97_SOLVER.md`.
  - [ ] Karma: revisar ejemplos con vapor bajo su saturación (smr_eq,
    boiler_ft, double_effect, pineapple; ver el documento).
- [ ] **A3 Bloques nuevos**, uno por PR, cada uno con glifo ISA (lo exige
  `tests/test_glyph_coverage.py`), puertos, balance de masa y energía,
  evidencia en el inspector y fuente:
  - [x] ✅ 2026-12-24 (PR #169)
    A3.1 Trampa de vapor (termodinámica, flotador, termostática): descarga
    condensado; modo «trampa fallada abierta» con pérdida de vapor por
    orificio (ecuación de Napier).
    *Hecho:* `"Steam trap"` (tag ST) con puertos entrada/descarga/vapor y
    modelo en `steam_trap.py`: descarga a la contrapresión con revaporizado
    por la h del solver (Σṁh cierra a 1e-12), vapor retenido por «vapor»;
    fallada abierta pierde W = 51,45·C·A·P₁ con diámetro y C supuestos
    (C = 0,60, implícito en el DOE Steam Tip Sheet #1). Título frente a
    IF97 puro: 0,068 % de h_fg. Ver `docs/A3_TRAMPA_FLASH.md`.
  - [x] ✅ 2026-12-24 (PR #177)
    A3.2 Tanque flash de revaporizado: condensado a alta P → vapor flash a
    baja P + condensado (fracción de flash por balance de entalpía con IF97).
    *Hecho:* `"Flash tank — condensate"` (tag V) en `flash_tank.py`: vapor
    y condensado saturados a la P del tanque, x por la h del solver
    (Σṁh a 1e-12) y T_sat IF97; avisa si no hay flash. Frente a IF97 puro
    (límite analítico): 13,345 % frente a 13,399 % de 7 bar g a la
    atmósfera. Falta cotejar un ejemplo resuelto publicado. Ver
    `docs/A3_TRAMPA_FLASH.md`.
  - [x] ✅ 2026-12-24 (PR #175) A3.3 Desaireador: mezcla retorno + makeup +
    vapor de calentamiento, venteo; BFW saturado a la presión del
    desaireador.
    *Hecho:* `"Deaerator — tray"` (tag DA): BFW líquido saturado a la P del
    tanque (IF97), vapor por balance de entalpía, venteo como fracción
    declarada del vapor (supuesto: el DOE #18 no da un valor), avisos de
    sobra y falta de vapor. Límite analítico IF97: −0,07 % en el vapor.
    Costo supuesto. Ver `docs/A3_3_DESAIREADOR.md`.
  - [x] ✅ 2026-12-24 (PR #168) A3.4 Estación reductora (PRV) y
    desobrecalentador (inyección de agua).
    *Hecho:* `"Valve — pressure reducing"` (tag PCV): salida en la presión
    de ajuste, estrangulamiento isoentálpico con IF97, aviso «PRV sin PSV
    aguas abajo» (único gancho de A6). `"Attemperator — spray"` (tag DSH):
    agua de inyección por balance de entalpía hacia T objetivo o T_sat +
    margen, con avisos de saturación y de agua que no alcanza. Verificado
    contra IF97 (límite analítico) y el ejemplo de Spirax Sarco mód. 15.1
    (1 208 kg/h; el simulador da 1 208,6). Costo supuesto. Ver
    `docs/A3_4_ESTACION_REDUCTORA.md`.
  - [x] ✅ 2026-12-24 (PR #182)
    A3.5 Recuperación de calor de purga de caldera (flash + intercambiador
    al makeup).
    *Hecho:* se compone con bloques existentes (caldera → `Flash tank —
    condensate` → `Heat exch. — flat plate`); lo nuevo es la purga de la
    caldera en `boiler_blowdown.py`: fracción declarada o f = TDS_F/TDS_B
    (balance de sólidos), purga saturada a la P del domo (IF97) y
    recuperación flash + placas + drenaje con la h del solver (cierre
    2e-16). Flash de 10 a 0,2 bar g frente a IF97 puro (límite
    analítico): 15,122 % frente a 15,195 %. Falta cotejar el ejemplo del
    DOE (Tip Sheet #10) con página. Ver `docs/A3_PURGA_ECONOMIZADOR.md`.
  - [x] ✅ 2026-12-24 (PR #184)
    A3.6 Economizador de gases de chimenea (precalienta BFW).
    *Hecho:* `"Heat exch. — economizer"` (tag E, puertos de intercambiador:
    agua por tubos, gas por fuera) en `economizer.py`: con la T de salida
    del gas como dato, el agua sale por (h, P) con la h del solver
    (líquido o mezcla saturada IF97). Avisa del rocío ácido declarado
    (default 120 °C, supuesto), del extremo frío bajo ese límite y del
    agua que hierve. Frente a IF97 región 1 (comparación ejecutada):
    134,71 frente a 134,68 °C. Falta cotejar el ejemplo del DOE (Tip
    Sheet #3) con página; costo supuesto. Ver
    `docs/A3_PURGA_ECONOMIZADOR.md`.
  - [x] ✅ 2026-12-15 (PR #163)
    A3.7 Válvula de seguridad (PSV) como equipo de proceso: puerto de
    entrada, descarga a venteo, presión de ajuste y capacidad declarada.
    Va **antes de A4** para que el ejemplo nazca con su seguridad puesta
    donde corresponde y no se parche después.
    *Hecho:* `"Valve — relief"` con puertos entrada/salida/venteo, modelo en
    `safety_valve.py` (abre a P ≥ ajuste, alivia hasta la capacidad y
    advierte si no alcanza), glifo ISA de ángulo con resorte y tarjeta en el
    inspector. Sin ajuste se comporta como antes. El área API 520 es de A6.
    Ver `docs/A3_PSV_MIRILLA.md`.
  - [x] ✅ 2026-12-15 (PR #163) A3.8 Mirilla/visor de flujo (sin balance
    propio: paso directo con ΔP despreciable), para ubicarla aguas abajo de
    las trampas.
    *Hecho:* `"Sight glass — flow"` (tag FG), paso directo con ΔP 0 como
    supuesto, glifo ISO 10628 y evidencia de lo que se vería en la ventana;
    costo supuesto. Karma confirmó el 2026-12-24 que «ojos de seguridad»
    son las mirillas («creo que sí se refiere a las mirillas», §8).
- [x] ✅ 2026-12-24 (PR #193) **A4 Ejemplo del lazo en la planta láctea piloto** (Karma eligió la
  industria láctea como piloto el 2026-12-11; base: `leche_gloria`, que ya
  tiene pasteurización, evaporadores EV-101/102 y esterilización UHT E-107,
  y `pasteurizer` como caso chico): caldera → cabezales HP/MP/LP → usuarios
  (intercambiadores, camisas) → trampas → flash → retorno → desaireador →
  bomba BFW → caldera. Balance de masa y energía cerrado, incluidos makeup,
  purga, venteos y pérdidas. Incluye desde el inicio las PSV (caldera,
  aguas abajo de cada PRV, tanques flash) y las mirillas aguas abajo de las
  trampas. Clasificarlo como «adaptación documentada» con la fuente de cada
  parámetro. *Requiere: A2, A3.1, A3.2, A3.3, A3.4, A3.7, A3.8.*
  *Hecho:* ejemplo `lazo_vapor_lacteo` (39 bloques, 64 corrientes), que sale
  `ok` sin advertencias. Lo arma `tools/a4_lazo_lacteo.py`:
  - caldera de 10 bar g con 5 % de purga y economizador (humos de metano
    calculados);
  - cabezales HP 10, MP 4 y LP 1 bar g, este con desobrecalentador;
  - usuarios E-107, E-102, E-101 y E-104 con las cargas de `leche_gloria`;
  - trampas de flotador y mirillas;
  - flash a LP y receptor atmosférico;
  - 20 % de condensado no retornado;
  - desaireador a 0,2 bar g;
  - cuatro PSV (caldera, aguas abajo de cada PRV y flash).

  Balance de agua: makeup 35,450 kg/h = 7,015 de purga + 2,999 de venteo
  del receptor + 0,026 de venteo del DA + 25,409 no retornados. Energía:
  83,82 kW de caldera + 3,50 kW de economizador = 80,97 kW a proceso + 6,35
  kW de pérdidas de agua; los 0,08 kW de las bombas no suben la h del
  líquido (A2.3). Alimentación de caldera y makeup quedan declaradas porque
  el solver no tiene los controles de presión ni de nivel (§8).

  Tres ajustes del solver, con test:
  - la mirilla conserva el estado bifásico;
  - un splitter activo se re-reparte en el lazo térmico si quedó sobre la
    tolerancia;
  - un SCC de agua pura con desaireador activo se exime de Wegstein.

  Ningún golden existente se movió. Ver `docs/A4_LAZO_LACTEO.md`.

  *Avance 2026-12-25:* evaporadores en el lazo: PR #196 (sin mergear).
  `Evaporator — vertical` suma `steam_in` y `cond_out`. Con los dos
  conectados, su vapor sale por entalpía, como en los intercambiadores; sin
  ellos queda como antes. EV-101 y EV-102 entran al lazo con trampa y
  mirilla hacia V-202. Vapor de caldera 812,3 kg/h = 7 116 t/año (antes
  1 168), makeup 223,98 kg/h. Solo se movió el golden de
  `lazo_vapor_lacteo`. Ver la §9 de `docs/A4_LAZO_LACTEO.md`.
  - [x] ✅ 2026-12-25 (PR #198) A4.1 Makeup y alimentación automáticos:
    PR #198. El solver los calcula. La alimentación de la caldera sale de
    la demanda de vapor aguas abajo (`steam_station.steam_demand`) y el
    makeup del balance del desaireador (`deaerator.solve_auto_makeup`,
    control de nivel). Los caudales fijados por el usuario se respetan.
    `lazo_vapor_lacteo` ya no los declara y da lo mismo (< 3e-7 kg/h). Con
    E-102 × 1,5 sigue `ok`, con makeup 36,320 kg/h y alimentación 143,988
    kg/h, sin volver a correr el script. Solo se movió su golden
    (tolerancia; duty de bombas < 3e-4 kW).
    *Con los evaporadores (#196 y #198 juntos):* alimentación 855,080 y
    makeup 223,977 kg/h, los del script de #196 a menos de 2e-7 kg/h;
    E-102 × 1,5 da 858,766 y 224,848 kg/h. Duty de bombas −0,009 kW. El
    lazo sale `warning` solo por el aviso de fase que hereda de
    `leche_gloria` con #195 (S-concentrado intermedio).
- [ ] **A5 Indicadores y escenarios de ahorro:** eficiencia de caldera,
  % de retorno de condensado, vapor flash recuperado, costo del vapor ($/t)
  con `econ_defaults.py`, y un comparador «caso base vs. medida» para cada
  medida (recuperar flash, retornar condensado, reparar trampas, economizador,
  recuperar purga, aislar líneas). Fuentes sugeridas: hojas técnicas de
  vapor del U.S. DOE (Steam Tip Sheets, Steam System Assessment Tool),
  manuales técnicos de fabricantes de equipos de vapor. Citar página.
  *Requiere: A4, A3.5, A3.6.*
  - [x] ✅ 2026-12-25 (PR #218) A5.1 Indicadores y comparador (módulo e
    informe de texto).
    *Hecho:* `steam_savings.py` detecta el lazo por tipo y topología en
    cualquier flowsheet. Da η de caldera (PCI, directa y por chimenea),
    % de retorno, % de makeup y de purga, flash recuperado y venteado, y
    costo del vapor con `econ_defaults.py`. Cada medida se aplica a una
    copia del flowsheet que se vuelve a resolver, con alimentación, makeup
    y humos cerrados; el aislamiento va por correlación (Churchill-Chu +
    radiación, +2…+16 % sobre la tabla del DOE #2 citada de memoria).
    Lácteo en `main` (con evaporadores): 15,35 USD/t, η 94,23 %,
    retorno 75,2 %. Ahorro en % del combustible: flash 0,96, retorno al
    95 % 2,2, trampa fallada de 1/16 in 0,99, economizador 4,2, purga
    1,4, aislar 10 m por cabezal 3,3. `propagate_demand_upstream` cruza el mismo lado de un
    intercambiador. Goldens sin cambio. Fuentes DOE de memoria, sin
    página. Ver `docs/A5_AHORRO_VAPOR.md`.
  - [x] ✅ 2026-12-27 (PR #262) A5.2 Panel del comparador en la interfaz
    (estilo actual, capturas `a5_2_`).
    *Hecho:* pane «♨ Vapor» del panel económico (`steam_savings_pane.py`,
    8.º ítem del sidebar), con el estilo de los demás panes. Muestra los
    indicadores de `steam_savings` (η, retorno sobre el vapor generado,
    makeup, purga, flash, USD/t), las seis medidas en USD/año y % del
    combustible (aislamiento «no re-resuelto») y los supuestos, o un
    mensaje si no hay lazo. Botón «Calcular»: el comparador corre en un
    `QThread` sobre una copia. Miles con espacio, sin coma. Prueba
    `tests/test_a5_2_panel_ahorro.py`.
- [ ] **A6 Seguridad del lazo** (los bloques PSV y mirilla ya existen
  desde A3.7 y A3.8; aquí se calcula y se vigila). *Requiere: A3.7, A4.*
  - [x] ✅ 2026-12-24 (PR #180) A6.1 Dimensionamiento del área de la PSV
    para vapor según API 520 Parte I / ASME (Napier), verificado con un
    ejemplo resuelto publicado.
    *Hecho:* `safety_valve.psv_sizing` (ecuación de vapor SI con K_d, K_b,
    K_c, K_N y K_SH de la tabla 10.ª ed.; sobrepresión declarada, 10 % por
    defecto con mínimo de 3 psi; contrapresión) y orificio API 526 D…T en
    el inspector, con avisos si excede el T o si la capacidad declarada no
    cubre la carga. Ejemplo 4 de API 520-I 7.ª ed.: 1 099 frente a
    1 103 mm², orificio K. El estándar no se leyó: ecuación, tabla y
    ejemplo vienen de su transcripción en fluids 1.3.1. Ver
    `docs/A6_PSV_AREA_API520.md`.
  - [ ] A6.2 Advertencias del validador: PRV sin PSV aguas abajo, trampa
    ausente en un punto bajo o al final de un cabezal (riesgo de golpe de
    ariete), flash sin venteo, retorno contra contrapresión excesiva.
    Espera al ejemplo del lazo: sin él no hay contra qué probarlas.
    *Requiere: A4.*
- [ ] **A7 Catálogo de máquinas actuales del mercado** (siguiendo la cultura
  de `data/equipos_comerciales.json` y `docs/BRIEF_CATALOGO_COMERCIAL.md`):
  trampas con monitoreo inalámbrico, bombas de condensado accionadas por
  vapor (sin electricidad), termocompresores (TVR), recompresión mecánica de
  vapor (MVR), economizadores de condensación, recuperadores de purga.
  Cada entrada con PDF del fabricante, página y estado de certeza. Sin PDF
  verificado no entra.
  *Avance 2026-12-25:* 22 fichas cotejadas contra el PDF del fabricante y una
  en reserva (`docs/A7_CANDIDATOS_VAPOR.md`, PR #243, une #200 y #202): 9 de
  bombas, 6 de monitores, 3 de termocompresores, 3 de MVR y 1 de purga. Sin
  candidato: economizador de condensación. Falta que Karma decida los tipos
  de equipo que no existen (§7) y cargar el catálogo.
- [ ] **A8 Aplicar a las demás plantas** (la láctea ya va en A4): dar su
  lazo de vapor real y un reporte de ahorro a `sugar` (el doc de auditoría
  dice que hoy no integra el vapor entre efectos), `beer` y `double_effect`.
  Un ejemplo por PR. *Requiere: A4.*
- [ ] **A9 (después) Transitorio del lazo:** arranque en frío (carga de
  condensado al calentar líneas), apoyado en la línea transitoria de Codex
  (Frente C). Requiere cambio de fase dinámico: no empezar antes de C5
  (C4 es el reactor y no aporta cambio de fase). *Requiere: A4, C5.*

## 4. Frente B — Cierre de la Auditoría UI 3 §4.3 (tareas de un día)

Después de la tarea 0.1 (están en `docs/AUDITORIA_UI_3.md` de la rama
`friendly-sagan`):

- [x] ✅ 2026-12-15 B1 `AtomBalanceCard._element_block` (`book_table.py`):
  IN/OUT se apilan bajo 360 px (PR #164). Queda abierto, fuera de B1: la
  fila de totales pide ~296 px por la grilla del bundle (1.05 · .8 · .8 ·
  .62 · 40 px) contra 280; achicarla es decisión de diseño.
- [x] ✅ 2026-12-15 B2 La nota de Wang-Henke ya no muestra `_wh_result` (PR #164).
- [x] ✅ 2026-12-15 B3 `hx_inspector`: badge y tarjeta WHB citan «Sinnott 2019»
  (6ª ed., la de `equipment_costs`; Turton pasa a «2018»); rango WHB con
  unidad kg/h; vapor exportado con `HOURS_PER_YEAR` = 8760 (solo se
  muestra: no mueve goldens ni economía) (PR #164).
- [x] ✅ 2026-12-15 B4 Header de `RigorousBlock` enfocable con Tab, activable con
  Enter/Espacio, con tooltip y el foco existente del inspector (PR #164).
- [x] ✅ 2026-12-15 B5 `book_table.py` toma la familia mono de `qfont(FONT_VALUE)`;
  render idéntico píxel a píxel (PR #164).
- [x] ✅ 2026-12-15 B6 Chip «auto»/«spec» con fondo `bg_elev` en vez de un blanco
  al 50 % literal: 1,2:1 → 6,2:1 en oscuro (PR #164).
- [x] ✅ 2026-12-15 B7 El chip de tipo dice TURBINE / COMPRESSOR, no «PUMP» (PR #164).
- [x] ✅ 2026-12-15 B8 Combo comercial agrupado por marca con rótulos no
  elegibles (PR #164).
- [x] ✅ 2026-12-25 (PR #245) B9 Auditoría UI 4 (documento):
  `docs/AUDITORIA_UI_4.md`, une #204 y #207 en 46 hallazgos reproducidos (7
  críticos, 11 altos, 17 medios, 11 bajos), con capturas. No corrige código;
  los siete críticos tienen PR propio (#236 a #242).
- [x] ✅ 2026-12-25 B14 Coma decimal en los inspectores: los dos `_parse_num` leen con `flowsheet_units.normalizar_numero`: «1,5» es 1,5 y no 15
  (PR #236).
- [x] ✅ 2026-12-25 B15 Deshacer la edición de un bloque: el estado previo se toma antes de escribir en el bloque; Ctrl+Z ya no borra el diagrama
  (PR #237).
- [x] ✅ 2026-12-25 B16 Lo escrito sobrevive al cambio de sección: el inspector de bloque guarda lo escrito como pendiente, sin tocar el modelo, hasta «Guardar»
  (PR #238).
- [x] ✅ 2026-12-25 B17 Preguntar antes de perder cambios: cerrar la ventana o abrir otro archivo con cambios sin guardar ofrece Guardar / Descartar / Cancelar
  (PR #239).
- [x] ✅ 2026-12-25 B18 Campo de caudal en las corrientes: campo «Caudal másico» en Termodinámica, en la unidad activa; escribirlo fija el caudal y «auto» lo libera
  (PR #240).
- [x] ✅ 2026-12-25 B19 Editar alimentaciones y productos: un extremo `<= 0` es frontera y no se valida como conexión, igual que en el solver
  (PR #241).
- [x] ✅ 2026-12-25 B20 Guardar una corriente no cambia sus puertos: el combo muestra el puerto del modelo aunque no esté en la lista del equipo; antes guardaba el primero
  (PR #242).
- [x] ✅ 2026-12-27 B21 Dos huecos de los inspectores: el de bloque ya no guarda un tamaño negativo ni menos de una unidad en paralelo; el de corriente pregunta antes de perder lo no guardado, y «Cancelar» descarta solo lo de esa corriente
  (PR #259).
- [x] ✅ 2026-12-31 B22 Guardar una corriente no borra lo guardado en otros equipos: el «antes» se toma al guardar y no al abrir, así que ni una conexión inválida ni Ctrl+Z arrastran lo demás; la X del inspector de bloque pregunta si hay algo sin guardar
  (PR #263).

## 5. Frente C — Solver transitorio (continuidad del trabajo de Codex)

Secuencia de `docs/VERIFICACION_SOLVER_TRANSITORIO.md`, con los pendientes
que los propios documentos dejaron escritos:

- [x] ✅ 2026-12-15 C1 La calibración admite `dynamic-tank/v3` (UA ambiente
  del depósito y eficiencia del calentador; observable
  `utility_reservoir_temperature_K`), con verdad sintética por exponencial
  matricial independiente. Diseño del ensayo revisado tras ver resultados y
  documentado (regla σ prevista ≤ umbral/3; casos informativos 15 W/K y
  arranque 0,7). El diálogo Qt que seguía bloqueando v3 se resolvió en C1b.
  - [x] ✅ 2026-12-25 C1b El diálogo Qt de calibración y el piloto aceptan
    `dynamic-tank/v3`: demostración v3, alcance del circuito en la vista del
    estudio, etiquetas en español y rechazos propios de v3 explicados con el
    detalle técnico original; ajuste real en el hilo del diálogo
    (40,12 W/K; 0,9015) y caso v3 exportado. Gate de calibración idéntico.
    Capturas `docs/capturas/C1b_*` (PR #209).
- [ ] C2 Cerrar el hito del intercambiador: reproducir **un caso publicado
  completo** (mismas ecuaciones, propiedades, inicialización y
  perturbaciones), no una adaptación.
  *Avance 2026-12-15:* solución publicada de soplo único de Anzelius–Schumann
  (límite un fluido + pared) con convergencia espacial y temporal
  (`docs/INTERCAMBIADOR_SOPLO_UNICO.md`). El caso de dos corrientes sigue
  pendiente.
  *Avance 2026-12-24:* dos corrientes y pared activas contra la solución
  continua por Laplace (Talbot y Euler), en contracorriente y cocorriente y
  con escalón en cualquiera de las entradas
  (`docs/INTERCAMBIADOR_DOS_CORRIENTES.md`, PR #174). Orden espacial
  0,994–0,996, Richardson ≤ 1,8·10⁻⁵, BDF/Radau ≤ 3·10⁻⁶ K. La formulación es
  la de Romie (1984), pero los parámetros son propios (`analytical_limit`): no
  cierra C2. Falta leer la fuente (la red de la sesión no lo permitió) y
  comparar con sus valores tabulados.
- [x] ✅ 2026-12-24 C3 Adaptador PFD estacionario → red transitoria: el editor
  deduce inventarios y condiciones iniciales del lienzo con supuestos
  declarados (`docs/PFD_A_RED_TRANSITORIA.md`) (PR #173). El intercambiador
  de dos corrientes pasó de agrupado a distribuido en C3d.
  - [x] ✅ 2026-12-15 Adaptador explícito del piloto v1/v3 a
    `dynamic-network/v1` (`docs/PILOTO_EN_RED.md`).
  - [x] ✅ 2026-12-15 C3a Red con varios fluidos `dynamic-network/v3`
    (`docs/REDES_MULTIFLUIDO.md`).
  - [x] ✅ 2026-12-24 C3b Adaptador del lienzo `dynamic_pfd_network.py` a
    `dynamic-network/v3`: estacionario del PFD como condición inicial
    (derivadas ≤ 1,3e-16 K/s), procedencia `from_pfd`/`assumed_default`/`user`
    por valor y rechazos con motivo; gate `gate_dynamic_pfd_network.py` (PR #173).
  - [x] ✅ 2026-12-24 C3c Editor Qt de redes con v3 (fluidos por circuito,
    contactos térmicos, ejemplos multifluido) e «Importar lienzo» con la
    pestaña Supuestos (PR #173).
  - [x] ✅ 2026-12-25 C3d Intercambiador de dos corrientes del lienzo como
    componente distribuido `dynamic-heat-exchanger/v1` en la red v3: UA
    ajustado a N celdas (estacionario = PFD, dT/dt ≤ 2,2e-13 K/s), UA ε-NTU
    informado (+2,5 % con 20 celdas, primer orden en 1/N), escalón contra
    exponencial matricial ≤ 5,8e-6 K; agrupado como opción
    (`docs/PFD_A_RED_TRANSITORIA.md`) (PR #217).
  - [x] ✅ 2026-12-27 C3e Tolerancia absoluta por estado en el núcleo de redes: los seis
    libros de auditoría integran a rtol × escala inicial, así que el adaptador
    vuelve a atol = 1e-9 con intercambiadores distribuidos (BDF 126 832 → 502
    evaluaciones, Radau de presupuesto agotado a 1 434). Además, el gate del
    adaptador dice status, stop_reason y diagnóstico de cada corrida que falla
    (PR #255).
- [x] ✅ 2026-12-15 C4 Reactor con cinética y energía acopladas:
  `dynamic-reactor/v1` (`docs/REACTOR_TRANSITORIO.md`), 7/7 tras revisar tres
  criterios de la especificación original (registrados con `met: false`).
  Multirreacción, gas y camisa dinámica quedan fuera.
  - [x] ✅ 2026-12-25 C4b Red de reacciones y camisa dinámica:
    `dynamic-reactor/v2` (`dynamic_reactor_v2.py`, `docs/REACTOR_TRANSITORIO.md`),
    matriz estequiométrica con Arrhenius y ΔH por reacción, fórmulas por
    especie (se rechaza una reacción que no conserve elementos) y camisa con
    inventario, caudal y calor directo; v1 sin cambios (gate idéntico). Gate
    8/8 (`gate_dynamic_reactor_v2.py`): v1 reproducido a 2,9e-10 K; camisa de
    inventario despreciable → v1 con UA_eff, orden 1 (cocientes 2,00);
    elementos ≤ 9e-15; Bateman y paralelas ≤ 2,3e-8; Van de Vusse de Klatt y
    Engell (adaptación documentada; transcrito, cotejo pendiente) con el
    nominal publicado dentro de su redondeo; expm (cociente 4,00); energía
    5,7e-13 K; BDF/Radau 1,1e-7 K. Un criterio revisado con `met: false`.
    Falta: CLI y lienzo para v2, gas, equilibrio químico y cotejo de la fuente. PR #214.
- [x] ✅ 2026-12-24 C5 Presión dinámica, determinación de caudales y cambio de fase
  (prerrequisito de A9): caudales por nivel (`docs/REDES_POR_GRAVEDAD.md`,
  cuádruple tanque de Johansson, 2026-12-15),
  presiones nodales (C5a), cambio de fase en un recipiente (C5b) y su acople
  a la red de presiones (C5c) (PR #185). Queda abierto, fuera de C5: cotejar el
  domo de Åström y Bell con la fuente, «swell», región 3, flujo crítico del
  vapor e inercia del fluido.
  - [x] ✅ 2026-12-24 C5a Presiones nodales con caudales determinados por la
    hidráulica: `dynamic-pressure-network/v1` (`docs/REDES_CON_PRESION.md`),
    DAE de índice 1 reducida por gradiente global, tanques con gas fijo o
    colchón cerrado, tuberías, válvulas Kv, bombas con curva y retención,
    diagnóstico sub/sobredeterminado; gate 10/10 con referencias cerradas,
    Hardy Cross, `solve_circuit`, Kron + `expm` y linealización (PR #178).
    Falta cotejar una red mallada publicada; sin inercia del fluido.
  - [x] ✅ 2026-12-24 C5b Cambio de fase líquido-vapor del agua con presión
    dinámica: `dynamic-phase-vessel/v1` (`docs/CAMBIO_DE_FASE.md`),
    recipiente rígido en equilibrio con IAPWS-IF97 (`steam_tables.py` sin
    cambios), estados (M, U), eventos de fase explícitos (secado,
    desaparición y aparición de vapor, condensación); gate 9/9 con formas
    cerradas, venteo integrado en T, ecuaciones (V_w, p) de Åström y Bell
    (adaptación documentada; transcrito, cotejo pendiente) y BDF/Radau
    (PR #181). Sin «swell», región 3 ni acople a la red de presiones.
  - [x] ✅ 2026-12-24 C5c Recipiente bifásico acoplado a la red de presiones:
    `dynamic-pressure-network/v2` (`dynamic_phase_network.py`,
    `docs/CAMBIO_DE_FASE.md`), puertos de domo y fondo con la densidad de su
    fase, leyes de v1 por unidad de peso del fluido donante, índice 1 con
    punto fijo de densidades aguas arriba, zonas de una sola fase; gate 8/8
    con venteo por tubería y válvula contra cuadratura (2,4e-10; 6,4e-11),
    recipiente aislado de C5b (1,4e-10), estacionario algebraico de un domo
    con bomba (2e-14), tanque flash y BDF/Radau (PR #185). La v1 de la red y
    el recipiente no cambian. Sin flujo crítico ni flash en las líneas.
  - [x] ✅ 2026-12-25 C5d Vapor compresible por válvulas en la red v2:
    `compressible: true` con `xT` (y γ declarada opcional) usa la ley de
    IEC 60534-2-1 / ISA-75.01 (Y = 1 − x/(3 F_γ x_T), flujo crítico en
    x = F_γ x_T, F_P = 1) con γ = cp/cv de IF97 del donante
    (`docs/CAMBIO_DE_FASE.md`); por omisión nada cambia (gate de C5c con el
    mismo JSON). Gate 9/9: ejemplo de la norma (transcrito; cotejo pendiente,
    K_v 62,700 frente a 62,7), x → 0 recupera la ley Kv, crítico
    independiente de p₂, γ contra otra identidad (6e-9), venteo crítico de un
    domo contra cuadratura (2,2e-9), válvulas en serie con unión, BDF/Radau
    (PR #215). Prerrequisito de A9. Sin F_P, F_R ni Fanno en tuberías.
- [x] ✅ 2026-12-24 C6 Comparación **ejecutada** contra otro simulador (OpenModelica o
  DWSIM instalados), no solo leer su código. OpenModelica 1.28.0-dev.beta.2
  (IDA y DASSL) contra nuestro BDF en cinco casos (`dynamic-network/v1` y
  `dynamic-heat-exchanger/v1`) con modelos Modelica escritos a mano: máx.
  3,7e-5 K nominal y 1,2e-7 K con tolerancias estrictas
  (`docs/COMPARACION_OPENMODELICA.md`). Falta: v2/v3, gravedad, reactor y el
  ejemplo MSL con componentes de biblioteca. PR #172.
  - [x] ✅ 2026-12-25 C6b Comparación contra OpenModelica ampliada a la red de
    presiones v1, el reactor, la red por gravedad y el recipiente bifásico
    (IF97 de la MSL 4.1.0): nueve casos con IDA y DASSL, entre ellos una
    planta con bomba, válvulas, gas cerrado y tres eventos, y un ciclo
    límite (periodo igual a 6e-9 relativo); cinco criterios revisados tras
    ver resultados, con el original en `met: false`; el recipiente queda en
    un piso de propiedades de ~5e-6 K (`h_g` de la MSL difiere ~0,1 J/kg de
    la tabla 15 de IF97). Falta: cambios de régimen del recipiente y la red
    v2. PR #211.
- [x] ✅ 2026-12-25 C7 Revisión independiente del código transitorio: errores de balance, signos,
  unidades, propiedades del donante, eventos, validación y tests que no prueban lo
  que dicen; cada hallazgo con un caso que lo reproduce (`docs/REVISION_TRANSITORIO_C7.md`).
  - [x] ✅ 2026-12-25 C7a Parte 1: redes v1/v2/v3, intercambiador (y referencias de dos
    corrientes y soplo único), piloto en red, adaptador del lienzo, tanque, lazo térmico e
    hidráulica. 4 hallazgos reproducidos y arreglados con su test, todos en el adaptador del
    lienzo (pérdidas al ambiente, opciones, balance por inventario) y en el piloto en red
    (una lista informativa); núcleos sin hallazgos; 4 puntos no confirmados (PR #210).
  - [x] ✅ 2026-12-25 C7b Parte 2 (reactor, gravedad, presiones v1/v2, cambio
    de fase, calibración, instrumentación, mediciones, estudio y sus CLI):
    cuatro hallazgos reproducidos y arreglados (bomba parada que el
    diagnóstico contaba como unión, isla sin referencia con tuberías en
    q = 0, signo de `energy_flow_W` bajo 273,15 K, entradas de
    `steady_states` sin validar), dos no confirmados; gates sin cambios
    numéricos (PR #213).

- [ ] C8 El gate de la red bifásica recalcula tres veces la misma referencia, y
  por eso se cae solo de vez en cuando. `test_refinement_and_methods`, en
  `tests/test_dynamic_phase_network_benchmarks.py`, reventó el 2027-01-01 contra
  el **timeout de 90 s** que el workflow pone por prueba. No fue una regresión: el
  mismo código había pasado en verde en la corrida anterior de la misma rama, y de
  las últimas doce corridas del repo, en todas las ramas, ésa fue la única que
  falló. Esa corrida tardó 49 minutos contra 40 la anterior, o sea runner lento, y
  el CI además fija `OPENBLAS_NUM_THREADS=1` y `OMP_NUM_THREADS=1`.
  **Medido en el entorno de trabajo:** el check entero tarda **24 s** contra el
  límite de 90, un margen de 3,7 veces. Y casi todo ese tiempo es una sola cosa:
  `check_methods_and_refinement` corre dos casos por tres ajustes, y **cada una de
  las seis corridas recalcula su referencia**, que es un `solve_ivp` con `Radau` y
  `rtol=1e-12`. Una referencia sola, ya caliente, tarda 5,33 s en `vent_pipe` y
  2,53 s en `vent_valve`; por tres ajustes cada una son 23,6 s de los 24 del
  check. **Dos tercios son redundantes:** `_vent_solution` solo lee del caso la
  gravedad, el elemento, el estado inicial del recipiente y el *header*, y
  `with_settings` solo cambia `rtol` y `method`, así que la referencia es idéntica
  en los tres ajustes del mismo caso base, comprobado campo por campo.
  - [ ] C8a El arreglo: cachear la referencia por caso base. Bajaría de unos 24 s
    a unos 8, y el margen pasaría de 3,7 a unas 11 veces. **No tocar el método ni
    las tolerancias:** el problema no es la exactitud, es repetir la misma cuenta
    tres veces. *Requiere: C8.*
  - [ ] C8b Mientras tanto, no se puede relanzar desde el entorno de trabajo.
    `rerun-failed-jobs` devuelve 403, porque el integrador no tiene ese permiso, y
    no se empuja un commit vacío para disparar el CI. Así que cuando vuelva a
    fallar así, o se empuja trabajo real, o lo relanza Karma desde GitHub.
    *Requiere: Karma.*

## 6. Frente D — Límites del motor estacionario

- [x] ✅ 2026-12-24 (PR #183) **D1** Entalpía residual a alta presión: el
  vapor de las mezclas (no el agua pura, que va por IF97) suma H^R de
  Peng-Robinson a toda presión (sin rampa, decisión de Karma del
  2026-12-24); el compresor de gas real usa S^R y H^R por etapa. Sin
  Tc/Pc/ω o sin raíz de vapor: aviso `[W-EOS-RESIDUAL]` y gas ideal.
  Verificado contra la identidad con ln φ y el backend PR de CoolProp
  (≤ 1,4e-4). 33 goldens movidos (18 sobre 5 bar y 15 a 1–5 bar, estos
  ≤ 0,9 % del duty de cada bloque); la torre de enfriamiento incluye la
  residual del aire en su balance; `haber_rec` pasa a `warning`
  (Joule-Thomson de la purga). Detalle en `docs/D1_ENTALPIA_RESIDUAL.md`.
  Barrido 65/65 con 8 `warning`.
  - [ ] D1.1 Inspector: densidad y caudal volumétrico con el Z de PR (hoy
    Z = 1; en S-3 de `methanol` PR da 0,976).
  - [ ] D1.2 Parámetros binarios k_ij de PR con fuente para los pares de
    los lazos de H₂, CO₂ y NH₃. *Requiere: Karma.*
  - [x] ✅ 2026-12-25 (PR #235) D1.3 Reproducir un caso publicado de
    H^R. Oxígeno con PR, Sandler y Furst, 6.ª ed., Table 6.4-4, leída en el
    repositorio del autor: Z y H^R coinciden en los decimales impresos.
    Además, n-butano de Smith-Van Ness-Abbott, Table 13.7, por fuente
    secundaria (−4984,7 frente a −4988 J/mol, −0,07 %). Aparte, el error del
    modelo frente a NIST WebBook en 9 fluidos: dentro del 10 % en 4 y de
    0,10·RT en los 9. Falta cotejar la Table 13.7 con el libro y su página.
    Une los PR #201 y #203. Detalle en `docs/D1_ENTALPIA_RESIDUAL.md` §4.1
    y §4.2.
  - [ ] D1.4 Datos de ejemplos que PR delata: `hda` S-2/S-8 (líquidos
    rotulados vapor), `haber_rec` S-gases (NH₃ sobresaturado) y
    `reformer_whb` S-frio (bajo su rocío). *Requiere: Karma.*
    *Avance 2026-12-25 (D3.2):* `hda` y `reformer_whb` corregidos;
    `haber_rec` queda en D3.6.
  - [ ] D1.5 Constantes o tratamiento de partícula para las especies sin
    Tc/Pc/ω que hoy avisan a 1–1,5 bar (`limestone`, `quicklime`,
    `silica`, `glucose`, `crude_oil`, `atmospheric_residue`).
    *Requiere: Karma.*
- [x] ✅ 2026-12-24 (PR #179) **D2** Falta un ejemplo dedicado al compresor
  axial (lo dice `AUDITORIA_MOTOR_2026-11.md`). Nuevo `axial_compressor`:
  compresor de turbina de gas, adaptación documentada del ejemplo de diseño
  de Saravanamuttoo et al., *Gas Turbine Theory*, cap. 5 (20 kg/s, r = 4,15,
  η∞ = 0,90). Sale `ok`; T de salida 450,5 K contra 452,5 K. El solver ya
  no parte al axial en etapas interenfriadas. Detalle en
  `docs/D2_COMPRESOR_AXIAL.md`. Barrido 65/65 con 7 `warning`.
  - [ ] D2.1 Cp de gas del argón en `thermo_db` (5/2·R, Shomate de NIST con
    A = 20,786 y el resto en 0), para que el aire del ejemplo lleve Ar.
  - [ ] D2.2 El axial pide 3489 kW y la correlación de Turton vale hasta
    3000 kW: el sizer recorta S sin avisar y el ISBL queda subestimado.
    Avisar el recorte (o usar una correlación que cubra el rango).
- [x] ✅ 2026-12-15 (PR #161) **D3** Revisar los 10 ejemplos en `warning` y
  decidir, uno por uno, si la advertencia es honesta (se queda) o arreglable
  (se arregla). Resultado en `docs/D3_EJEMPLOS_WARNING.md`: 2 arreglados
  (`feed_effluent` y `hen` tenían los intercambiadores sobreespecificados),
  4 honestos (`talara`, `glass`, `soap`, `cement`), 2 a la tarea nueva D3.1
  (`ethanol`, `rxn_flash_col`) y 2 remitidos (`centrifuge` a D4, `boiler_ft`
  a A2). Ningún umbral cambió. Barrido 64/64 con 8 `warning`.
  - [ ] D3.1 Underwood: acotar θ entre α_HK y α_LK cuando hay un ligero no
    clave (`distillation_fug.py:110`). Hoy devuelve una raíz fuera de los
    claves en `ethanol` y `rxn_flash_col` (R_min recortado a 0) y en
    `ethylene_crk` (R_min 1,14 en vez de 3,12). Mueve esos tres goldens, y
    con el reflujo corregido hay que revisar el cierre de energía de la
    columna. Fenske y Underwood reciben fracciones másicas como molares.
  - [x] ✅ 2026-12-25 (PR #197) D3.2 `feed_effluent` y `hen`: el efluente se
    declaraba líquido por encima de su presión de vapor (tolueno a 250 °C:
    16,8 bar contra 5 bar). Detector `phase_saturation` (PR #187) y, con
    aprobación de Karma, corrección ejemplo por ejemplo y detector en
    `warning`. Presión: `feed_effluent` (P-101 a 21 bar) y `hen` (41 bar).
    Fase o presión de columna: `hda` (S-2 líquido, T-101 a 1 atm),
    `hda_full` (S-9 vapor, tope de T-102 a 1 atm). Bifásicas con reparto
    por especie que satura el vapor (IF97): `reformer_whb` S-frio, `talara`
    C-syngas-enfriado, `quimpac` S-cl2-cold, `hno3` A11. 9 goldens movidos
    y 5 que solo cambian de estado. Siguen disparando, ahora en `warning`:
    `haber_rec`, `industrial`, `hno3` A9b, `smr_eq`, `boiler_ft`,
    `sidedraw`, `nested_recycle` y `double_effect` (D3.6, D3.7). Tabla por
    corriente en `docs/D3_EJEMPLOS_WARNING.md`. Barrido 66/66 con 13
    `warning`.
  - [x] ✅ 2026-12-24 (PR #170) D3.3 Cp con fuente para `quicklime`
    (Shomate de NIST para CaO, 298 a 3200 K) y `sodium_oleate` (estimado
    por Laštovka y otros 2008, 0 a 100 °C, probablemente bajo en 10 a
    25 %). Fuera de rango: Cp del límite y aviso `property_range`.
    `cement` pasa a `ok`; `soap` sigue en `warning` con un aviso de Cp
    estimado, que depende de la marca `data_quality` del dato (decisión
    de Karma). Ver `docs/D3_3_CP_SOLIDOS.md`.
  - [x] ✅ 2026-12-24 (PR #166) D3.4 (interfaz, Frente B) Informe del solver: `_n_warn` no cuenta
    `hx_warnings` ni `consistency_warnings`, así que muestra «Convergió con
    advertencias» con 0 advertencias. Listarlas, y que el aviso `model_scope`
    no diga «cracking» en hornos que no lo son. Queda pendiente, visto en
    D3.3: en tema oscuro el cuerpo del informe se ve gris claro (scroll
    transparente sin paleta global; capturas `d3_3_*_informe_dark_*`).
  - [ ] D3.5 Decidir si `limestone` y `soap` (hoy `info`) deben avisar
    igual que lo hacía `quicklime` (pregunta en la sección 8).
    *Requiere: Karma.*
  - [ ] D3.6 Corrientes que `phase_saturation` sigue marcando por la
    especificación del proceso, no por su presión o su fase: separadores
    cuyo reparto deja el gas sobresaturado (`haber_rec` V-101, `industrial`
    V-201 y el gas fresco sin separador de condensado tras E-101, `hno3`
    V-201) y vapor de alimentación bajo su saturación (`smr_eq` S-vapor;
    `boiler_ft` sigue en A2). Arreglarlos cambia balances de masa o
    temperaturas de diseño. *Requiere: Karma.*
  - [ ] D3.7 Temperaturas que calcula el solver y dejan una fase imposible
    (ya avisan [W-T-OVERRIDE]): `sidedraw` (columna-splitter con duty fijo
    y sin condensador: 338–366 °C), `nested_recycle` (el mezclador no
    resuelve la fase de su salida: el latente del reciclo vapor sube el
    líquido a 289 °C) y `double_effect` (vapores de los efectos en 25 °C).
    El arreglo va en el solver o en el diseño del ejemplo, no en un parche
    de P o fase.
- [x] ✅ 2026-12-24 (PR #167) **D4** Centrífuga: `S-slurry` sin entalpía
  resoluble. El ejemplo escribía el CaCO₃ como `'calcium carbonate'`, que no
  resuelve; ahora usa `limestone`, su nombre canónico, y sale `ok`. Una
  prueba recorre los 64 ejemplos para que ningún nombre quede sin resolver.
  Detalle en `docs/D4_CENTRIFUGA.md`. Barrido 64/64 con 7 `warning`.
  - [ ] D4.1 Humedad de la torta: el `cake_moisture = 0.3` del ejemplo es
    el valor por omisión e inactivo (`mech_sep_cake_moisture` = 0, torta
    seca). Elegir el equipo (¿decantador centrífugo en vez de discos para
    un lodo al 15 %?) y su humedad con fuente. Mueve el golden de
    `centrifuge`.
  - [ ] D4.2 `_sep_by_phase` rotula `liquid` la salida sólida cuando el
    portador es líquido, también una torta seca. Cambiarlo mueve otros
    ejemplos de filtros y centrífugas.
  - [x] ✅ 2026-12-24 (PR #186) D4.3 (interfaz, Frente B) El inspector de
    corrientes calculaba M, ρ y Cp solo con `thermo_db` y saltaba sin avisar
    los componentes que solo están en `components.py` (en `centrifuge`:
    M = 18,02 en vez de 20,54 g/mol). Ahora resuelve cada componente con la
    cadena del solver (M: `thermo_db` → `components.py`; Cp:
    `stream_enthalpy._resolve_cp`) y, si a alguno le falta un dato, la fila
    se marca «parcial» y dice cuál y qué fracción quedó fuera. S-slurry:
    M = 20,54 g/mol, Cp = 3,681 kJ/(kg·K) (el del solver); ρ y μ, parciales
    (sin dato para la caliza, 15 %). Ningún golden se mueve.
- [x] ✅ 2026-12-25 (PR #244) **D5** Auditoría de los 66 ejemplos
  (documento): balances, fases, T, P, servicios y costos. Une #206 y #208:
  167 hallazgos reproducidos en `main` (49 altos, 87 medios, 31 bajos; 4 ya
  corregidos) y 73 dudas. No corrige nada; qué hallazgos pasan a tareas lo
  decide Karma. Ver `docs/auditoria_ejemplos_2026-12/README.md`.
- [x] ✅ 2026-12-25 (PR #234) **D11** OPEX doble entre `opex_extras` y los
  servicios que el solver calcula desde los duties (auditoría 3, hallazgo
  5). Criterio: un servicio con su consumidor dibujado lo cobra el duty; un
  extra que declara `"utility"` y su `"consumidor"` se omite con aviso
  `opex_overlap` (warning) solo si el solver cobra ese servicio a ese
  bloque; si no, o si solo se infiere del nombre, se cobra y se informa
  (info); `"complementa_duties"` marca lo no dibujado. Ocho ejemplos
  dejan de declarar el extra repetido, comprobado bloque por bloque
  (`ethylene_crk` CUT 53 145 → 9 945 USD/año, `urea` 67 670 → 29 270,
  `dist_eth_az` 78 850 → 25 458 por el agua del condensador E-102 y el
  rehervidor, `ethane_pfr`, `glass`, `nuclear`, `rankine`, `hno3`); el
  vapor del rehervidor de T-101 se queda porque el solver no cobra la
  torre, ajustado a su duty: 884 t/año (decisión de Karma, 2026-12-27).
  Ningún estado ni golden cambia. Detalle en `docs/D11_OPEX_DOBLE.md`.
  - [ ] D11.1 Conciliar los extras que quedan como `info`: `talara`,
    `leche_gloria`, `desal` y `cement`. *Requiere: Karma.* (El rehervidor
    de `dist_eth_az` ya lo resolvió Karma el 2026-12-27: 884 t/año.)
- [x] ✅ 2026-12-25 (PR #232) **D13** Servicios del motor: cada equipo paga el
  servicio que puede darle el calor. Detalle en `docs/A2_IF97_SOLVER.md`
  («Hornos de proceso: combustible», «Servicio factible»,
  «Interenfriadores»). Ningún estado cambia; el golden solo mueve el ISBL
  de 16 ejemplos.
  - [x] ✅ 2026-12-25 (PR #232) D13.1 Todo equipo de fuego directo paga `fuel_gas`
    (antes, vapor por su T media: talara F-101, 195 040 t/año de vapor HP).
  - [x] ✅ 2026-12-25 (PR #232) D13.2 Sin doble cobro de combustible en cement (su
    combustible ya estaba en `opex_extras`). En ethane_pfr, ethylene_crk y
    glass Karma decidió el choque a favor de D11 (#234): pagan desde el
    duty y #234 quita la fila de `opex_extras`.
  - [x] ✅ 2026-12-25 (PR #232) D13.3 La torre CT-101 de `cooling` no paga su propia
    agua de enfriamiento.
  - [x] ✅ 2026-12-25 (PR #232) D13.4 Servicio factible: vapor con T_sat sobre la
    salida del proceso, agua de enfriamiento solo sobre su suministro; un
    cruce con el servicio se avisa en vez de dimensionarse con ΔT_lm de
    tabla. Acercamientos de 10 y 5 K supuestos (sección 8).
  - [x] ✅ 2026-12-25 (PR #232) D13.5 Los interenfriadores de compresores se cobran
    (agua) y se costean (methanol: ISBL 5,21 → 6,00 M USD).

### Tareas que salen de la auditoría de los ejemplos (D5)

Agrupan 140 hallazgos de `docs/auditoria_ejemplos_2026-12/`. Los identificadores,
el efecto de cada una y los PR que conviene esperar están en
`docs/D14_D34_TAREAS_EJEMPLOS.md`.

- [x] ✅ 2026-12-26 (PR #247) **D14** Datos mal escritos en los ejemplos: ocho
  hallazgos (TAM-01 y 7 más). E-103 de `industrial` pasa de 31 583 a 333 m²
  y su ISBL, de 244,1 a 28,3 M USD. `industrial` queda VIABLE solo por el
  precio del metanol (D26). Detalle en `docs/D14_DATOS_EJEMPLOS.md`.
- [x] ✅ 2026-12-26 (PR #248) **D15** Los consumibles declarados llegan al
  costo (PRE-03), igual que «Tratamiento de residuos» y «Otros»: 2,62 M
  USD/año en 26 ejemplos, sin cambio de veredicto. La malla Pt-Rh de `hno3`
  pasa de 25 t a 0,81 kg al año. Detalle en `docs/D15_CONSUMIBLES.md`.
- [x] ✅ 2026-12-26 (PR #249) **D16** Electricidad de máquinas: la pérdida del
  motor se cobra una vez, `rankine` y `nuclear` acreditan lo que generan y la
  electricidad se declara en kWh (COB-04, COB-12, COB-19). Cambian 27
  ejemplos, ningún veredicto. Detalle en `docs/D16_ELECTRICIDAD_MAQUINAS.md`.
  - [x] ✅ 2026-12-27 (PR #252) D16.1 El agitador de `agitated_blend` consume
    los 1,19 kW del dimensionador, 981 USD al año (COB-13).
- [x] ✅ 2026-12-26 (PR #251) **D17** Las válvulas conservan la entalpía y no
  se les cobra calor (CAL-03): 38 válvulas, aviso `[W-VALVULA]`. `gas_sweet`
  queda VIABLE solo porque el vapor de T-102 no se cobra: D19 debe cobrar
  17 473 kW, no 12 293. Detalle en `docs/D17_VALVULAS_ISENTALPICAS.md`.
- [x] ✅ 2026-12-26 (PR #250) **D18** Constante de equilibrio con ΔCp (QUI-01,
  NC-19) y aviso `[W-XEQ]` si la conversión declarada pasa el equilibrio
  (QUI-11). Cambian cinco ejemplos, ningún veredicto. Detalle en
  `docs/D18_EQUILIBRIO_DCP.md`.
  - [x] ✅ 2026-12-27 (PR #253) D18.1 `sulfuric` y `talara` convierten hasta el
    equilibrio: 90,4 %, 85,4 % y 88,4 %. Detalle en
    `docs/D18_1_CONVERSIONES.md`.
  - [x] ✅ 2026-12-27 (PR #254) D18.2 Cp del CO según NIST: las K con CO quedan
    a cerca de 1 % de la referencia. Cambian cinco ejemplos, ningún veredicto.
    Detalle en `docs/D18_2_CP_CO.md`.
- [ ] **D19** Todo calor externo se cobra o se avisa: dejar de saltarse
  recipientes, torres, divisores y flashes al calcular servicios. Donde falte
  el equipo, avisar (CAL-01 y 8 más).
  - [x] ✅ 2026-12-27 (PR #258) D19.1 El regenerador de `gas_sweet` paga su
    vapor (CAL-01): VPN de +2,69 a −7,36 M USD, INVIABLE. Detalle en
    `docs/D19_1_VAPOR_GAS_SWEET.md`.
  - [x] ✅ 2026-12-27 (PR #261) D19.2 Siete bloques y seis condensadores de
    columna pagan su calor; el resto avisa con `[W-CALOR]`. Cambian 11
    ejemplos, ningún veredicto. Detalle en `docs/D19_2_CALOR_EXTERNO.md`.
  - [ ] D19.3 Mezcladores estáticos que pagan un calor que no deberían
    (CAL-20) y costo de los intercambiadores que faltan.
  - [ ] D19.4 Calor de absorción y desorción del CO₂ y del H₂S en la amina: el
    motor no lo calcula, así que el vapor de T-102 en `gas_sweet` sigue corto,
    en unos 2 MW o más. Falta un valor con fuente verificada. Detalle en
    `docs/D19_2_CALOR_EXTERNO.md`.
- [ ] **D20** Aeroenfriadores y torres sin agua comprada: el aeroenfriador
  paga electricidad de ventilador, no agua; no puede generar vapor. Falta una
  fuente para esa electricidad (CAL-04 y 5 más).
- [ ] **D21** Servicio elegido por la temperatura de salida: lo que deja #232:
  medir otra vez con #232 dentro y cerrar los casos que queden (CAL-06 y 4
  más).
- [ ] **D22** Intercambiadores entre dos corrientes con área y costo:
  dimensionar también cuando el calor neto del bloque es cero (PRE-08).
- [ ] **D23** Dimensionador: equipo y criterio equivocados: divisores sin
  volumen de tanque, columnas como columnas, torre por caudal de agua,
  calderas por vapor producido, kettle dentro de su rango (TAM-05 y 6 más).
- [ ] **D24** Material según temperatura y servicio: la sugerencia mira hoy
  composición y presión; falta temperatura, grado sanitario y cloro seco
  (TAM-21 y 4 más).
- [ ] **D25** Fases que quedan mal después de #226: medir de nuevo gases
  supercríticos y corrientes con la fase vacía (QUI-10 y 2 más).
- [ ] **D26** Precios con fuente y fecha: un precio por producto, con fuente,
  año y base (seca o solución) (PRE-01 y 9 más). *Requiere: Karma.*
  - [x] ✅ 2026-12-31 (PR #264) D26.1 Metanol a 355 USD/t en `methanol` e
    `industrial` (PRE-02): los dos pasan a INVIABLE. Cifras leídas en
    extractos; abrir el original antes de citarlas. Detalle en
    `docs/D26_1_PRECIO_METANOL.md`.
- [ ] **D27** Factor de integración 0,40: aplicarlo solo donde el ejemplo
  declare que hay calor que integrar (COB-01 y 2 más). *Requiere: Karma.*
- [ ] **D28** Tamaños fijados a mano: liberar el tamaño para que lo calcule el
  motor, un grupo de ejemplos por PR (TAM-02 y 12 más). *Requiere: Karma,
  D23.*
- [ ] **D29** Separaciones que no respetan el equilibrio: un ejemplo por PR.
  Primero `ammonia`, que condensa a 30 °C un amoníaco que no puede condensar
  (QUI-02 y 10 más).
- [ ] **D30** Reacciones y balances de química: corregir el dato con fuente, o
  declarar la simplificación en las notas del ejemplo (QUI-23 y 9 más).
- [ ] **D31** Alimentos: temperaturas y composición del producto: pan a 220 °C
  con agua líquida, leche evaporada a 140 °C, papas con 60 % de aceite. Un
  ejemplo por PR (ALI-04 y 12 más).
- [ ] **D32** Evaporación en varios efectos de verdad: que el vapor de un
  efecto caliente al siguiente y el destilado se condense. Sumarlo a la tarea
  A8, que ya lo pide para `double_effect` (ALI-02 y 8 más).
- [ ] **D33** Agua, energía y sólidos: tanques sin salida, torres sin
  evaporación ni reposición, bombas sin ΔP, sólidos rotulados como líquido
  (ALI-08 y 12 más).
- [ ] **D34** Regenerar los documentos ANALISIS_GRUPO1 a 6: sacar las tablas
  de un script, para que no se vuelvan a quedar viejas (PRE-09 y 5 más).

## 7. Visión (no es plan todavía)

`docs/CONCEPTO_FICHA_SIMULABLE.md`: la ficha del fabricante como bloque
simulable (modo rating), con escalera declarado → escalado → calculado. El
propio documento sugiere empezar por **bombas** (curva H–Q publicada) y
`dynamic_hydraulics.solve_circuit` ya intersecta curvas. El Frente A es un
buen terreno para probarlo: trampas y bombas de condensado tienen curvas de
capacidad publicadas. **No empezar sin decisión de Karma.**

## 8. Preguntas abiertas para Karma

Respondidas el 2026-12-11:

- `main` se adelantó y es la base de trabajo (tarea 0.3; el ajuste de
  rama por defecto en GitHub lo aplazó Karma el 2026-12-24, ver 0.3).
- **No es una tesis.** El repo se llama `Pedro-Tesis` por historia, pero el
  proyecto es un simulador industrial. No hay alcance ni fecha de tesis que
  cuidar; el criterio es el producto.
- La industria piloto del lazo de vapor es la **láctea** (A4).

Respondida el 2026-12-24:

- «Ojos de seguridad» son las mirillas/visores (A3.8). Palabras de Karma:
  «creo que sí se refiere a las mirillas».

Respondida el 2026-12-25:

- Fase imposible (D3.2): corregir los ejemplos uno por uno (presión o
  fase, con criterio físico) y subir `phase_saturation` a `warning`.

Siguen abiertas:

- Trampa fallada abierta (A3.1): la pérdida de Napier solo entra al
  balance si el flowsheet le manda ese vapor a la trampa (hoy se declara
  aguas arriba). ¿En A4/A5 la fuga debe tirar vapor vivo del cabezal
  automáticamente, como una demanda? *(2026-12-24, PR #169.)*
  *Propuesta en PR #191, pendiente de Karma:* con entrada de vapor libre,
  la fuga fija el caudal de la entrada y se propaga aguas arriba hasta el
  cabezal (89 kg/h con 6 mm a 10 bar a en la prueba). Falta: entradas de
  dos fases y trampas después de un usuario (intercambiador, camisa).
- Entalpía residual (D1, `docs/D1_ENTALPIA_RESIDUAL.md` §8): ¿extenderla
  al líquido? ¿Incorporar k_ij de PR con fuente? (Activarla a cualquier
  presión ya lo decidió Karma el 2026-12-24: sí, sin rampa.)
- Rocío del economizador (A3.6, 2026-12-24): con el límite fijo de 120 °C
  el aviso del extremo frío salta siempre con BFW del desaireador
  (~105 °C), también con gas natural. ¿El límite sale del combustible
  declarado (gas natural: rocío del agua IF97, ~58 °C; fuel oil o carbón
  con azufre: Verhoff-Banchero, sin página verificada; sin declarar:
  120 °C con aviso de supuesto)? *Propuesta en PR #188, pendiente de
  Karma.*
- Hidráulica con agua pura (A2.5, 2026-12-24): el inspector ya muestra ρ
  y μ de IF97 / IAPWS 2008, pero `pressure_drop` (ΔP de tuberías) sigue
  con el modelo, que para agua pura se desvía bastante (BFW a 60 bar y
  120 °C: ρ 896 frente a 946 kg/m³, −5,3 %; vapor a 60 bar y 450 °C: ρ de
  gas ideal −6,2 %, μ −32 %). ¿Se pasa la hidráulica a IF97 para agua
  pura? Movería los ΔP de los ejemplos con agua o vapor.
- Propiedades incompletas en el solver (visto en D4.3, 2026-12-24; no se
  cambió): las conversiones masa↔mol del solver (`_mass_to_mol`,
  `_mol_to_mass`, `_infer_phase_from_TP`, `_column_feed_q` y los `_mw` de
  flash y columnas en `flowsheet_solver.py`) leen M solo de `thermo_db` y
  usan **M = 1 g/mol** para lo que solo está en `components.py` (16
  ejemplos tienen especies así: caliza, sólidos de leche, almidón, NaCl…).
  La hidráulica (`pressure_drop._density_kg_m3`, ΔP de tuberías) omite en
  ρ líquida lo que no está en `thermo_db` y supone 800 kg/m³ para lo que
  está sin densidad (crudo, glucosa, sacarosa, gases disueltos; 14
  ejemplos), y `equipment_sizing._mw_avg_kg_per_mol` también omite. ¿Se
  completan con `components.py` y se buscan densidades con fuente para los
  sólidos? Movería goldens y ΔP.
  *Propuesta en PR #195 (2026-12-24, sin mergear; Karma aprobó
  corregirlo): una sola cadena de M, thermo_db → components.py → aviso
  [W-PROP], y la ρ de los sólidos desde `data/condensed_density.json` con
  fuente, o con aviso si no hay dato. `leche_gloria` pasa de ok a warning
  y se mueven goldens de 10 ejemplos; detalle en
  `docs/MASA_MOLAR_SOLIDOS.md`.*
- Fase imposible, lo que quedó de D3.2 (2026-12-25, PR #197; detalle en
  `docs/D3_EJEMPLOS_WARNING.md`):
  - **Separadores (D3.6).** En `haber_rec` (V-101), `industrial` (V-201) y
    `hno3` (V-201) el gas que sale del separador está declarado con más
    condensable del que admite a su T y P (NH₃ con y·P de 66,7 bar contra
    15,6 bar de Psat; metanol, 0,575 contra 0,354; agua, 0,277 contra
    0,124). ¿Se corrige el reparto de cada separador (mueve reciclos y
    balances de masa) o se acepta el aviso como límite didáctico?
  - **Gas fresco de `industrial`.** Sale de E-101 a 40 °C y 80 bar con
    1,1 % de agua y sin separador de condensado. ¿Se agrega el separador?
  - **Vapor bajo saturación en `smr_eq`.** S-vapor está a 200 °C y 25 bar,
    con Tsat de 224 °C. ¿Se sube su T (vapor sobrecalentado) junto con
    `boiler_ft`? De paso: el detector no evalúa corrientes sin composición
    que solo declaran `main_component` (S-vapor es una). ¿Se amplía?
  - **T del solver (D3.7).** `sidedraw`, `nested_recycle` y
    `double_effect`: ¿se arregla el modelo (columna-splitter, mezclador
    con flash, evaporador) o se rediseña el ejemplo?
- Lazo de vapor: ¿cuál fue la conversación donde se vio cómo tenían que
  entrar las mirillas al proceso? Pegarla aquí cuando se tenga (sirve para
  ubicarlas en A4).
- D3.5: `limestone` (CaCO₃, Cp 0,840 kJ/kg·K constante y sin fuente) y
  `soap` están en `material_pseudo_allowed` y solo dan `info`. ¿Deben
  avisar (`warning`) como lo hacía `quicklime` antes de tener fuente, o
  basta el `info`? D3.3 no lo cambió (`docs/D3_3_CP_SOLIDOS.md`).

- Lazo lácteo (A4, 2026-12-24, PR #193):
  - **Evaporadores.** EV-101 y EV-102 (241,9 y 164,8 kW, los mayores
    usuarios de vapor de `leche_gloria`) quedaron fuera porque
    `Evaporator — vertical` no tiene puertos de vapor de calefacción.
    ¿Se les agregan esos puertos (tarea nueva) o se los representa con un
    intercambiador? *Karma aprobó los puertos; evaporadores en el lazo:
    PR #196, sin mergear. El doble efecto (vahos de un efecto como vapor
    del siguiente) no está modelado.*
  - **Controles.** El ejemplo declara la alimentación de caldera y el
    makeup, calculados por script, en lugar del control de presión de la
    caldera y del control de nivel del desaireador. Si cambia un usuario,
    el ejemplo sale en `error` hasta que se vuelve a correr el script.
    ¿Se quiere una especificación «makeup = pérdidas» en el solver?
    *Karma aprobó hacerlo; makeup y alimentación automáticos: PR #198
    (A4.1).*
  - **Receptor V-202.** Es atmosférico y venteado y no tiene PSV. ¿Basta
    el venteo como camino de alivio, o se pide PSV también ahí?
  - **Costos.** Están en el mínimo de cada correlación de Turton, como cota
    superior (ISBL 2,02 M USD, sin sentido para una planta piloto). ¿Se
    espera al frente de costos fuera de rango?
  - **Vapor de `leche_gloria`.** Su `opex_extras` dice 15 000 t/año de
    vapor; este lazo da 1 168 t/año sin los evaporadores. ¿Se concilia?
    *Con los evaporadores (PR #196) son 7 116 t/año, el 47 %, y ya están
    todos los usuarios de calor de la planta.*
- Cobro de vapor de las calderas (aprobado corregirlo, 2026-12-24):
  propuesta en PR #194, sin mergear. A una caldera ya no se le cobra el
  vapor que produce: paga `fuel_gas` (boiler_ft: OPEX de servicios
  1,01 → 0,54 M USD/año), o nada si su combustible ya está en
  `opex_extras` (rankine, industrial; bloqueo de servicio en sus JSON) o
  si no quema (GV-101 de nuclear). Ningún golden se mueve. Quedan para
  decidir: ¿se cobra `fuel_gas` a todos los hornos de proceso que hoy
  pagan vapor por su T media (bypass, feed_effluent, haber_rec, hen,
  talara)?, la torre de enfriamiento de `cooling` que paga su propia
  agua, y si la integración térmica (×0,40) debe rebajar el combustible
  de una caldera. Ver `docs/A2_IF97_SOLVER.md`, «Cobro de vapor».
- OPEX doble (D11, 2026-12-25, PR #234): quedan extras que el nombre señala
  como posible doble cobro y que cubren más de lo dibujado (tabla en
  `docs/D11_OPEX_DOBLE.md`). `talara`: vapor de cogeneración 66 M USD/año
  frente a 3,4 M que el solver cobra a sus consumidores dibujados; `desal`:
  6 M frente a 7 274; `leche_gloria`: vapor 225 000 frente a 62 060 y
  electricidad 72 000 frente a 764; `cement`: el horno paga gas natural
  desde su duty y el extra, coque y biomasa. ¿Se reduce cada extra a lo no
  dibujado, se quita, o se marca `complementa_duties`? En `cement`, ¿qué
  combustible manda?
  *Respondida en parte el 2026-12-27:* `dist_eth_az` declaraba 5 000 t/año
  de vapor para el rehervidor de T-101, y sus 52,91 kW dan 884 t/año de
  vapor MP. Karma decidió bajar el extra a 884 t/año (mismo precio y
  nombre). Siguen abiertos `talara`, `desal`, `leche_gloria` y `cement`.
- Hornos de proceso y torre de enfriamiento (2026-12-25, PR #232, sobre
  #194): todo
  equipo de fuego directo paga `fuel_gas` (talara F-101 deja de pagar
  195 040 t/año de vapor HP; servicios de talara 9,80 → 8,14 M USD/año),
  cement deja de pagar dos veces su combustible (en ethane_pfr,
  ethylene_crk y glass el choque con D11 se resolvió a favor de #234: el
  horno paga desde el duty y #234 quita la fila de `opex_extras`) y la torre
  CT-101 de `cooling` deja de pagar su propia agua. Goldens sin cambio.
  Quedan para decidir: ¿el ×0,40 de integración térmica se aplica al
  combustible de calderas, de hornos o de ninguno (sin fuente en el
  repo)?; en cement, ¿«Combustible horno» es de FH-101 o del calcinador
  R-101?; ¿se separa el rendimiento de horno del de caldera (hoy η 0,85
  único, supuesto)?; ¿a la torre sola se le cobra ventilador y
  reposición? Ver `docs/A2_IF97_SOLVER.md`, «Hornos de proceso:
  combustible».
- Servicio factible e interenfriadores (2026-12-25, misma rama; auditoría
  3, hallazgos 4 y 10): el vapor se elige por su T_sat IF97 sobre la
  salida del proceso y el agua de enfriamiento solo si la salida queda
  sobre su suministro; un cruce con el servicio ya no se dimensiona con
  ΔT_lm de tabla y se avisa; los interenfriadores de compresores se cobran
  (agua) y se costean (ISBL de 15 ejemplos; methanol 5,21 → 6,00 M USD).
  Quedan para decidir: ¿fuente para los acercamientos mínimos (10 K vapor,
  5 K agua, supuestos)?; ¿se parte el cobro de un enfriador que baja de
  500 a 30 °C (ammonia E-102) entre agua y refrigeración?; ¿se agrega
  agua helada (hoy el refrigerante genérico enfría leche a 4 °C)?; ¿los
  interenfriadores pagan agua aunque el solver enfríe a 25 °C, o el
  solver enfría a 35–40 °C entre etapas? Ver `docs/A2_IF97_SOLVER.md`,
  «Servicio factible» e «Interenfriadores».
- PSV (A6.1): ¿se habilitan en la red de las sesiones los manuales de
  fabricantes (emerson.com, spiraxsarco.com) o se consigue una copia de
  API 520 Parte I? Hoy la ecuación, la tabla K_SH y el ejemplo verificado
  vienen de la transcripción de la biblioteca fluids, sin página del
  estándar. ¿Hace falta dimensionar también PSV de gas, líquido o dos
  fases, o válvulas de fuelle balanceado (K_b del fabricante)? Hoy solo
  vapor de agua con K_b = 1.
- Ahorro de vapor (A5.1, 2026-12-25, PR #218; `docs/A5_AHORRO_VAPOR.md`):
  - **Fuentes.** Las Steam Tip Sheets del DOE (#1, #2, #3, #8, #10, #12),
    el SSAT y los manuales de Spirax Sarco se citan de memoria: la red
    rechaza energy.gov y spiraxsarco.com. ¿Se habilitan, o se consiguen
    los PDF para poner página?
  - **Supuestos de las medidas.** Agua de reposición tratada a 1 USD/t;
    retorno objetivo 95 %; trampa fallada de 1/16 in en la línea
    principal; 10 m desnudos por cabezal. ¿Hay valores de la planta o del
    mercado que reemplacen alguno?
  - **% de retorno.** Se define sobre el vapor generado (75,2 % en el
    lácteo). ¿Sirve esa definición, o se prefiere sobre el condensado
    recogido (80 %)?

## 9. Ritual diario sugerido para el agente

1. Leer este archivo y la última entrada de `docs/BITACORA.md`.
2. Tomar la primera tarea sin marcar en este orden: Fase 0 (0.1 y 0.2),
   luego Frente A, y después B, C y D, salvo que Karma indique otra.
3. Rama nueva desde `main`, cambio chico, pruebas, PR hacia `main`.
4. Actualizar este roadmap y la bitácora en el mismo PR.

## 10. Frente E — Química fina de laboratorio (procesos de universidad)

Frente nuevo, abierto por Karma el 2026-12-31: llevar al simulador los
procesos experimentales de los laboratorios de química orgánica, empezando por
la síntesis de aspirina, que son escalables y valen la pena de estudiar. Va al
final del archivo para no renumerar las secciones 7, 8 y 9, a las que el propio
roadmap hace referencia; en prioridad va después de los frentes A a D.

El diseño está en el documento de la tarea. Lo que encontró, en corto: el motor
ya resuelve cristalizador, filtro, secador, centrífuga y ciclón, y el reactor
por lotes existe como modo del autoclave. Lo que faltaba no eran equipos, eran
datos. Por eso el frente empieza por la base de componentes y no por bloques.

- [x] ✅ 2026-12-31 (PR #265) **E1 Componentes de la aspirina con fuente.** Ácido
  salicílico y ácido acetilsalicílico en `data/thermo_db.md` y su Cp sólido en
  `data/caloric_condensed.json`; entalpía de formación del líquido del
  anhídrido acético, que estaba en N/A; las fórmulas `C7H6O3`, `C9H8O4`,
  `C4H6O3` y el alias `C2H4O2` en `FORMULA_TO_THERMO`. El salicílico va entero
  con fuente NIST. De la aspirina, ΔfH°(s) = −762,6 kJ/mol es **derivado** del
  calor de hidrólisis de Nelander 1964 y el Cp sólido es **estimado** con la
  correlación de Laštovka, igual que el oleato de D3.3; los dos van marcados y
  la auditoría avisa. Con las cuatro entalpías el calor de acetilación sale
  −29,0 kJ/mol, exotérmico, que concuerda con el límite industrial de 90 °C.
  Ningún ejemplo usa todavía estos componentes, así que el barrido no cambia.
  Detalle y lo que queda abierto en `docs/E1_COMPONENTES_ASPIRINA.md`.
- [x] ✅ 2026-12-31 (PR #266) **E2 Solubilidad como curva de temperatura.** Si el bloque
  no declara el escalar, `solve_crystallizers` busca ahora la curva S(T) del par
  soluto/disolvente en `data/solubility_aqueous.json` y la evalúa a `T_op_K`.
  Precedencia: escalar declarado, luego curva, luego el modelo empírico de
  antes. Una curva es una inferencia, no una declaración: si falta `T_op_K` o el
  disolvente no está en la alimentación se ignora **sin dar error**, para no
  romper un diagrama que funcionaba; un escalar declarado sí da error ahí. Fuera
  de rango se mantiene en el límite y el mensaje lo dice. Dos curvas en van't
  Hoff: salicílico de 0 a 40 °C, ajuste propio sobre tres puntos con 6,6 % en el
  peor (con los cinco puntos publicados el mismo ajuste llega a 43 %, por eso el
  corte); aspirina de 0 a 40 °C, entalpía publicada de 22,9 kJ/mol anclada en un
  punto medido, con +13 % de cotejo independiente. **Su solubilidad acuosa está
  mal establecida en la literatura, de 3 a 4,6 g/L cerca de 25 °C, porque se
  hidroliza mientras se mide**: sirve para el orden de magnitud, no para afinar.
  Ningún ejemplo cambia; 24 pruebas. Detalle en `docs/E2_SOLUBILIDAD_CURVA.md`.
  - [ ] E2.1 Solubilidad en la mezcla etanol-agua de la recristalización. El
    cristalizador declara un solo componente disolvente, así que E6 entra una
    solubilidad efectiva y lo dice. *Requiere: E6.*
  - [ ] E2.2 Densidad del agua por Spencer-Danner-Rackett a baja temperatura:
    da 1017 kg/m3 a 0 °C frente a los 999,8 reales, porque la correlación no
    captura el máximo de densidad a 4 °C. Hallazgo lateral de E2, no es del
    Frente E.
- [x] ✅ 2026-12-31 (PR #267) **E3 Reacción de acetilación por conversión declarada.**
  **R036** en `data/reactions_db.md`: C7H6O3(s) + C4H6O3(l) → C9H8O4(s) +
  C2H4O2(l), ΔH_rxn = −29,0 kJ/mol, rango 298–373 K, marcada irreversible y sin
  cinética, así que el motor la resuelve con la conversión declarada. Va marcada
  **NO DERIVADA DE CAPA 3**, que es la verdad del motor: `ComponentThermo` no
  guarda entalpía de formación de sólidos y dos de las cuatro especies lo son, así
  que el ΔH se calculó por Hess al escribir la entrada (tres ΔHf° publicados del
  NIST y uno derivado en E1) y el motor no lo puede recomprobar solo. La
  irreversibilidad **no** se apoya en un Keq: falta S° de la aspirina y del
  anhídrido, así que se apoya en la química, que un anhídrido acila un fenol y el
  ácido acético no. La corrección de Kirchhoff sí opera, gracias al Cp sólido que
  cargó E1: −29,0 kJ/mol a 298 K y −31,7 a 363 K. 18 pruebas. La entrada de R036
  es su propia documentación; la derivación está en
  `docs/E1_COMPONENTES_ASPIRINA.md`.
  - [ ] E3.1 Entalpía de formación de sólidos en Capa 3. Hoy `ComponentThermo`
    solo tiene gas y líquido, y `dH_f_solid_298K` del markdown no se parsea: por
    eso R036 no es derivable al vuelo y la glucosa tampoco. No es solo del
    Frente E.
  - [ ] E3.2 Cinética de la acetilación, si aparece publicada: habilitaría el
    modo lote de verdad, con perfil en el tiempo. *Requiere: Karma.*
- [x] ✅ 2026-12-31 (PR #268) **E4 Lavado de torta.** `solve_separators` lee ahora el
  puerto de lavado (`util_in` en el filtro de banda, `agua_lavado` en la
  centrífuga) y modela el desplazamiento del licor madre retenido entre los
  cristales: la humedad de la torta no cambia, cambia de qué es ese líquido.
  Con η = 0,9 la impureza retenida baja diez veces. Si no hay corriente de lavado
  conectada, el separador se comporta exactamente como antes. El balance de masa
  cierra en los cuatro casos, y si el agua no alcanza para desplazar lo que η
  pide, el lavado queda a medias y el mensaje lo avisa en vez de fingir que
  limpió. **De paso arregla un fallo latente:** `_pick_feed` no saltaba los
  puertos de lavado, así que el agua podía tomarse como alimentación del filtro.
  19 pruebas.
  - [ ] E4.1 El lavado desplaza licor pero **no disuelve producto**: la pérdida
    real de sólido en el agua de lavado no está modelada, así que el rendimiento
    que sale es optimista. Necesita la curva de E2. *Requiere: E2.*
  - [ ] E4.2 El inspector no expone todavía `wash_efficiency`: hoy se declara en
    el JSON del diagrama, que es lo que hace E6. Persiste bien en el guardado.
- [x] ✅ 2026-12-31 (PR #269) **E5 Tope de temperatura del secador.** `solve_dryers` avisa
  cuando la T de operación iguala o pasa el punto de fusión del producto, y
  también cuando queda a menos de 10 K (margen declarado, no publicado: un
  sólido orgánico se apelmaza o se descompone unos grados antes de fundir, y la
  aspirina funde a 135 °C y se descompone hacia 140). Para que el motor lo
  pudiera ver hubo que hacer legible el punto de fusión: `Tm:` ya estaba escrito
  en el markdown de cinco componentes (glucosa, sacarosa, maltosa y los dos
  ácidos de E1) y el parser no lo leía. Ahora `ComponentThermo.tm_c` lo expone.
  El aviso no toca el balance, el agua de humedad no cuenta como producto, con
  varios sólidos manda el que funde antes, y sin `T_op_K` o sin Tm no avisa
  nada: el único ejemplo con secador, `sugar`, tiene `T_op_K = 0`. 20 pruebas.
  - [ ] E5.1 El centinela de «sin dato» de `tm_c` es 0.0, que es también el Tm
    real del agua. No molesta porque el agua es el componente de humedad, pero
    conviene un `Optional[float]` si algún día se seca hielo.
- [x] ✅ 2026-12-31 (PR #270) **E6 Ejemplo de la aspirina de punta a punta.** `aspirin` en
  `data/examples/`, cinco bloques de proceso más tres bombas de alimentación
  (al cerrarse eran seis: E7 quitó el tanque de magma)
  (el repo exige que todo feed líquido entre por un impulsor; el salicílico es
  sólido y va exento): R-101 en `stoich` con R036, MX-101 del temple,
  conversión por 99,01 % de cristalización). Cero avisos del auditor salvo los
  `property_model` de E1, que tienen que estar. `solids_recovery` del filtro
  **se derivó de la curva** (0,9901227119 = 1 − 12,239237/1239,129336): el motor
  trata como sólido todo el componente de `solid_components`, disuelto o no, así
  que con un número redondo el filtro le devolvería al producto la aspirina que
  la curva manda al licor. Tres equipos quedan en el piso de su correlación de
  costo porque a esta escala la planta es chica. 21 pruebas, `aspirin` entra en
  `CLEAN_EXAMPLES`, y `gate_examples.py` da 67/67 con las 66 entradas anteriores
  sin moverse. Detalle en `docs/E6_EJEMPLO_ASPIRINA.md`.
  - [ ] E6.1 La recristalización en etanol-agua no está en el diagrama; entra
    por E2.1, como solubilidad efectiva. *Requiere: E2.1.*
- [x] ✅ 2026-12-31 **E7 Que el cristalizador descargue una torta.** Campo nuevo
  `crystallizer_cake_moisture` en `Block`: la fracción de licor madre que sale
  con los cristales por el puerto de producto. Con más de 0, `solve_crystallizers`
  reparte el licor entre los dos puertos y la descarga viaja como `liquid`, la
  convención del filtro de banda. **El default es 0,0 y deja el comportamiento de
  siempre**: `gate_examples.py` da 67/67 con el motor cambiado y sin tocar ningún
  ejemplo. Ojo con la semántica: es la fracción de LICOR, no de «lo que no es el
  soluto», porque el licor lleva soluto disuelto; para leerla de una corriente
  resuelta hay que usar el agua como trazador. El ejemplo de la aspirina quedó
  con ocho bloques en vez de nueve: fuera el tanque de magma, el licor madre va
  directo a residuo, `solids_recovery` del filtro vuelve a 1 porque ya no inventa
  ninguna pérdida, y el rendimiento pasa de 94,06 a 94,15 %. **La única entrada
  del golden que se mueve es `aspirin`**, y por su diagrama, no por el motor; su
  VPN va de −37,560 a −37,344 M USD (los 0,216 M del tanque que desaparece) y el
  veredicto no cambia. Los otros diez ejemplos con sólidos dan veredicto y VPN
  idénticos al céntimo. 18 pruebas. Detalle en
  `docs/E7_TORTA_DEL_CRISTALIZADOR.md`.
- [ ] **E8 Que el filtro sepa qué venía disuelto.** Lo que E7 dejó sin arreglar:
  `solve_separators` cuenta como sólido todo lo listado en `solid_components`,
  esté disuelto o no, así que el filtrado del ejemplo de la aspirina sale sin
  aspirina. Uno saturado de verdad se llevaría ~1,3 kg/h, un 0,1 % del producto,
  o sea que el rendimiento queda esa décima por encima. Arreglarlo es que
  `solve_separators` lea la curva de solubilidad. **Cuesta**: mete termodinámica
  en un bloque que hoy es puro reparto declarado, y habría que decidir qué pasa
  con los filtros que no tienen curva para su soluto. *Requiere: Karma.*
- [ ] **E9 Precios con fuente para los ejemplos que no los tienen.** Once de los
  68 no declaraban precio de producto, así que su VPN es capex más gastos con signo
  menos y el veredicto no juzga el proceso.
  - [x] ✅ 2026-12-31 **Primer paso: que el motor lo avise.** Campo nuevo
    `veredicto_aviso` en el resultado económico, y el aviso pegado al veredicto
    en el panel. Dos casos distintos: nueve ejemplos sin ingresos **ni ahorro**
    pierden el veredicto y pasan a `SIN JUICIO` (`agitated_blend`, `aspirin`,
    `axial_compressor`, `cw_natural`, `gas_expander`, `lazo_vapor_lacteo`,
    `nuclear`, `rankine`; con E15 se sumó `acetanilide` y con el precio del USGS
    salió `salt_crystal`); dos que viven de una utilidad de costo
    **negativo** lo conservan y lo explican como ahorro (`reformer_whb`,
    `steam_turbine`). El que mejor muestra el problema es `reformer_whb`, que
    daba **VIABLE con VPN +18,8 M USD y cero ingresos**: el número sale de 11,3 M
    USD/año de vapor exportado, o sea un retrofit, no un proyecto que se paga
    solo. En los 57 que sí declaran precios no cambia nada, y eso está probado
    recorriendo el catálogo. Ningún número se mueve; `gate_examples.py` 67/67.
    21 pruebas en `tests/test_e9_aviso_sin_precios.py`. Detalle en
    `docs/E9_AVISO_SIN_PRECIOS.md`.
  - [x] ✅ 2026-12-31 **`salt_crystal`, el primer precio con fuente.** USGS,
    *Mineral Commodity Summaries*, capítulo Salt, febrero de 2026: valor unitario
    medio f.o.b. planta para 2025, **260 USD/t** de sal de evaporación al vacío y
    de paila abierta, y **11 USD/t** de sal en salmuera. El diagrama evapora
    salmuera y cristaliza, así que su producto es de esa categoría y no de la
    solar (150) ni de la de roca (54); hay una prueba que lo vigila. Con el precio
    bueno el veredicto dice algo. Ningún número físico se movió.
    10 pruebas en `tests/test_e9_precio_salt_crystal.py`.
    **Corregido el 2027-01-01, tres errores de esta misma entrada**, al volver a
    la ficha para confirmar el año base: la columna de 2025 es la única que la
    ficha marca como estimada, así que van los **259,69** y **10,56** de 2024, que
    es además el año base del motor; la cita decía «f.o.b. planta» y la tabla dice
    **f.o.b. mina y planta**; y el peor, la **base de la salmuera**, porque el
    *Minerals Yearbook* dice que los datos de salmuera «representan sólo el
    contenido de sal anhidra y no el peso del agua», así que los 10,56 son por
    tonelada de **sal contenida** y a una corriente de salmuera al 26 % le toca
    10,56 × 0,26 = **2,7456 USD/t**. Con eso **cae lo que decía esta entrada**: el
    diagrama **sí paga su materia prima**, casi dos veces, 52 000 USD/año contra
    27 456. Lo que lo hunde es la **mano de obra**, 700 000 USD/año, catorce veces
    sus ingresos, con una inversión de 400 719. El diagnóstico de fondo no cambia,
    sigue siendo el diseño de un solo paso que recupera el 7,7 % del cloruro, pero
    ahora se ve por dónde: es demasiado chico para el personal que necesita.
    12 pruebas, una de ellas una guardia para que nadie ponga los 10,56 en crudo.
  - [x] ✅ 2027-01-01 **No son diez precios que faltan.** Mirando los once uno
    por uno, el planteo original de esta tarea estaba mal. Reparto de verdad:
    **SIN JUICIO es la respuesta final**, no un hueco, para `agitated_blend`, que
    es la demostración del agitador y cuyo producto es un jarabe intermedio sin
    mercado, y para `lazo_vapor_lacteo`, que es un lazo de calentamiento donde
    entra leche cruda y sale la misma leche a 72 °C. **SIN JUICIO es provisional**
    para `rankine`, `nuclear` y `gas_expander`, porque producir trabajo es su
    razón de ser y podrán recibir veredicto en cuanto haya precio de **venta** de
    electricidad, que no es el mismo que el de compra. **Son servicios internos**
    `cw_natural` y `axial_compressor`, y ahí lo útil no son ingresos ficticios
    sino el costo unitario del servicio, que el motor ya da: 0,33 USD/t de agua
    circulante y 4,35 USD/t de aire, con el 89 % de lo segundo en electricidad.
    **Quedan como están** `reformer_whb` y `steam_turbine`. Así que los precios de
    producto que de verdad faltan son **dos**, `aspirin` y `acetanilide`, y los dos
    esperan datos de fuera.
  - [x] ✅ 2027-01-01 **La base de los siete precios de utilidades.** Ninguno tiene
    fuente. Queda fijada la base en que hay que ponerlos, costo **entregado** a la
    planta con el capital dentro, que no es lo mismo que el costo de generarla y
    la diferencia llega a un factor de cuatro. El agua de enfriamiento es la única
    contrastable sin fuente externa, porque `cw_natural` es una torre: entrega
    agua circulante a entre **0,26 y 0,33 USD/t** según el plazo, así que el 0,30
    del default queda dentro de la horquilla, lo que es compatible con él y no una
    validación. Se buscó **doble cobro** en los 68 y no hay: los que tienen torre
    pagan la electricidad de mover el agua, no el agua, y `boiler_ft` compra
    combustible para su caldera, que es lo que hace una caldera. Ningún precio se
    movió. Detalle en `docs/E9_PRECIOS_DE_UTILIDADES.md`.
  - [ ] **Lo que espera datos de fuera.** Los precios peruanos de electricidad y
    de gas natural, y los valores unitarios de importación de la aspirina y sus dos
    materias primas, con los códigos ya confirmados. Los tres encargos están en
    `docs/TRABAJOS_SIN_ACCESO.md` con la consulta lista para copiar.
    *Requiere: Karma.*

- [ ] **E11 El Cp sólido medido de la aspirina.** El que está cargado es
  **estimado** con la correlación de Laštovka-Fulem-Becerra-Shaw, y E1 ya avisa de
  que queda del orden de un 10 % bajo. El mismo trabajo de E10 lo mide de 78 a
  383 K. Desde el entorno de trabajo solo se pudo leer el resumen, no la tabla ni
  los coeficientes del ajuste; evaluando el polinomio que cita el resumen salen
  del orden de 218 J/(mol·K) a 298,15 K frente a los 189,4 estimados, pero **ese
  número no se cargó**, porque es una cuenta sobre un resumen y no el valor que
  reporta el trabajo. Hay que conseguir el texto completo. Mueve el Cp de la
  aspirina en `caloric_condensed.json` y con él la corrección de Kirchhoff de
  R036 y el duty de los equipos del ejemplo. **Y el sesgo es asimétrico, que es lo
  que faltaba aquí**: el Cp del ácido salicílico SÍ está anclado a su valor medido
  (×1,113643) y el de la aspirina no, y los dos entran en ΔCp_rxn con signo
  opuesto, así que el sesgo no se cancela sino que se suma. Medido: ΔCp_rxn vale
  −42,7 J/mol·K como está y −18,5 con la aspirina anclada por el mismo factor que
  el salicílico, o −10,6 si se le da el ~218 del resumen de Xu; ΔH(373 K) pasa de
  −5,97 a −4,19 o −3,59 kJ/mol. O sea que la dependencia con T de R036 está
  exagerada como en un factor dos hasta que entre este dato. No cambia ninguna
  conclusión de diseño (hay que calentar el reactor en todo el intervalo), y la
  acetanilida de E12 no tiene el problema porque su Cp sí está anclado. La tabla
  está en la entrada R036 de `data/reactions_db.md`. Está en la lista de
  `docs/TRABAJOS_SIN_ACCESO.md`, con los otros que harían falta bajar de una
  sentada. *Requiere: Karma.*

- [x] ✅ 2026-12-31 **E12 Componentes de la acetilación de la anilina.** Entra la
  **acetanilida** a `thermo_db.md` y a `caloric_condensed.json`, y la **anilina**
  deja de tener su Capa 3 sin fuente. Es el primer paso del segundo laboratorio
  de orgánica, y el contrario del de la aspirina: aquí los números están medidos
  y concuerdan. ΔfH°(s) = **−209,4 ± 1,0** (Johnson 1975, combustión en bomba),
  con una segunda determinación de −209,5 ± 1,5 (Sato-Toshima y col. 1983) que
  cae a 0,1 kJ/mol. Cp sólido **estimado pero anclado**: la correlación de
  Laštovka queda 8,1 % baja frente a los 179,3 J/mol·K medidos a 298,15 K
  (Nilsson y Wadsö 1986), así que se multiplica por 1,081433; y la curva anclada
  promedia 193,8 entre 0 y 100 °C contra los 191,6 que midieron Satoh y Sogabe
  (1941), **1,1 % sobre un rango que el anclaje no vio**. La anilina pasa a 31,3
  y 87,03 kJ/mol (Hatton, Hildenbrand y col. 1962), que se comprueban con el
  calor de combustión del mismo trabajo; antes declaraba 31,0 y 87,0 sin citar a
  nadie. No mueve nada: `gate_examples.py` 67/67, porque ningún ejemplo ni
  reacción usa todavía estos componentes. 18 pruebas en
  `tests/test_e12_componentes_acetanilida.py`. Detalle en
  `docs/E12_COMPONENTES_ACETANILIDA.md`.

- [x] ✅ 2026-12-31 **E13 La reacción de acetilación de la anilina.** Entra
  **R037**: C6H7N(l) + C4H6O3(l) → C8H9NO(s) + C2H4O2(l). Tiene lo que R036 no
  tenía: el calor de reacción está **medido de frente**, −100,9 ± 0,3 kJ/mol
  (Wadsö 1962, vía NIST SRD69), no derivado. Se carga el medido. Por Hess con las
  cuatro entalpías de la base salen −99,2, o sea **1,7 de diferencia**, cuando el
  anhídrido solo ya pone ±3,4: la concordancia confirma el valor medido y de paso
  que las cuatro entalpías de formación son consistentes. Sobre la etiqueta
  «liquid phase» del NIST, que podría leerse como producto líquido: no lo es, y
  lo demuestra que la diferencia con el Hess del sólido es 1,7 y no una entalpía
  de fusión entera (21,4); queda escrito como lectura, no como dato, porque es el
  tipo de detalle que en E10 costó caro. Es **mucho más exotérmica que R036**,
  −100,9 contra −2,8, y la diferencia es química: amida contra éster de fenol. Se
  añadieron los alias de fórmula `C6H7N` y `C8H9NO` para que la corrección de
  Kirchhoff opere (va de −100,90 a 298,15 K a −103,68 a 373,15 K). Marcada
  irreversible, con conversión declarada. No mueve nada: `gate_examples.py`
  67/67. 15 pruebas en `tests/test_e13_reaccion_acetanilida.py`. Detalle en
  `docs/E13_REACCION_ACETANILIDA.md`.

- [ ] **E14 La curva de solubilidad de la acetanilida en agua.** Es lo que falta
  para poder montar la cristalización, porque el laboratorio recristaliza en agua
  caliente. Los puntos que se consiguieron no concuerdan entre sí: por tramos, la
  van't Hoff da ΔH de disolución de +11,05 kJ/mol de 16 a 25 °C y +36,85 de 25 a
  30 °C, un factor tres, con tres investigadores distintos de tres décadas
  distintas (Greenish y Smith 1903, Holleman y Antusch 1894, Seidell 1907,
  compilados en Seidell 1919). Hay una medición moderna de 288,15 a 313,15 K
  (Pawar y Kale) que **no se pudo leer** desde el entorno de trabajo: ni
  academia.edu, ni Semantic Scholar, ni el PDF de la revista respondieron. La
  tabla de lo que hay está en `docs/E12_COMPONENTES_ACETANILIDA.md`, y el trabajo
  que falta, en `docs/TRABAJOS_SIN_ACCESO.md`. *Requiere: Karma.*

- [x] ✅ 2026-12-31 **E15 El laboratorio de la acetanilida, de punta a punta.**
  Ejemplo nuevo `acetanilide`: ocho bloques, quince corrientes, acetilación de la
  anilina por el método de Lumière-Barbier a 1000 t/año de anilina (114 kg/h).
  Encadena E12, E13, E7, E4 y E5. **No esperó a E14**, y eso es lo que hay que
  entender: la acetanilida apenas se disuelve en agua (0,005429 kg/kg a 25 °C) y
  la reacción fabrica unas cien veces más de la que el medio sostiene, así que la
  sobresaturación la crea la reacción y no el enfriamiento. El bloque declara la
  solubilidad como **escalar** a su temperatura de operación y el ejemplo no
  necesita S(T). El escalar sale de 0,54 g por 100 g de **disolución** saturada
  (Holleman y Antusch 1894, vía Seidell 1919), o sea 0,54/(100 − 0,54), con dos
  confirmaciones independientes (HSDB 5,4 g/L; Rytting 2005, 5,38 g/L). Sale
  **1379,5 t/año al 99,18 %, el 94,28 % de lo teórico** sobre la anilina. Al
  reactor **hay que enfriarlo**, −17,13 kW, que es la diferencia de diseño con la
  aspirina: R037 libera 100,9 kJ/mol y R036, 2,8. Cero avisos del auditor más allá
  del `property_model` honesto, así que entra en `CLEAN_EXAMPLES`; el golden solo
  lo añade a él y los otros 67 no se mueven. 19 pruebas en
  `tests/test_e15_ejemplo_acetanilida.py`. Lo que no modela, escrito en el
  documento: el exceso de anhídrido sale sin hidrolizar, faltan el acetato de
  sodio y el clorhídrico, y la recristalización en agua caliente es justo la parte
  que sí necesita E14. Detalle en `docs/E15_EJEMPLO_ACETANILIDA.md`.

- [x] ✅ 2027-01-01 **E17 El año base de costos: eran seis sitios a mano, no tres.**
  Auditoría del Frente E. El PR #281 unificó el año base en
  `econ_defaults.AÑO_BASE_DEFAULT` y dejó escrito que «ahora ésta es la única, y
  la leen los tres», pero quedaron **seis** funciones del camino de costeo con el
  año escrito a mano: `capex.compute_fci`, `capex.intercooler_cost`,
  `flowsheet_export.collect_equipment_rows`,
  `flowsheet_export.compute_turton_costing` y las dos llamadas de `export_xlsx`.
  El grave es `compute_fci`, que es la única fuente de verdad del FCI: lo llaman
  sin año `simulate_engine` (dos veces), `flowsheet_qt`, `montecarlo_headless` y
  **`export_examples`, que es el que regenera el golden**, mientras que
  `simulate_engine` lo llama una tercera vez CON año. O sea que el mismo módulo
  podía costear en dos años distintos. Hoy no movía nada, porque el año a mano y
  el de `econ_defaults` son los dos 2024; la trampa era para el día que alguien
  suba el año base. Y se vería rotulada: el año va dentro del nombre de las
  columnas del libro (`Cp USD (2024)`, `CBM USD (2024)`) y en la fila «Año CEPCI»,
  así que el libro se habría rotulado solo con un año distinto del panel. Las
  seis pasan a `None` y resuelven a `AÑO_BASE_DEFAULT`. Se respeta el 2001 de
  `equipment_costs`, que no es el año base del repo sino el de las correlaciones
  de Turton. 10 pruebas nuevas en `tests/test_ano_base_unico.py`, una de ellas
  por módulo contra firmas con el año literal: fue la que encontró
  `compute_fci`, que se le había escapado al grep porque su valor por defecto va
  en su propia línea y con anotación de tipo. Ningún número se mueve: golden
  intacto y cero fallos nuevos en el barrido.

- [x] ✅ 2027-01-01 **E16 Las notas de dos ejemplos contradecían lo que el repo ya
  había corregido.** Auditoría del Frente E. Tres afirmaciones en
  `data/examples/aspirin.json` se quedaron en la versión anterior a E7 y E10: que
  el tren tiene «seis bloques de proceso» (son cinco desde que E7 quitó el tanque
  de magma), que un filtrado saturado se llevaría «1,3 kg/h» (son 1,3 t/año, que
  es lo que hace que sean el 0,1 % del producto que la misma nota declara), y que
  la entalpía de formación de la aspirina «es derivada del calor de hidrólisis de
  Nelander 1964», que es justo lo que E10 vino a desmentir: desde E10 se carga el
  valor medido de Xu y col. 2004. El mismo descuadre estaba en el docstring de
  `tests/test_e6_ejemplo_aspirina.py`, que además avisaba contra poner al filtro
  «un número redondo» en `solids_recovery` cuando el diseño de E7 lo lleva
  justamente en 1. Y en `data/examples/salt_crystal.json`, la nota seguía diciendo
  que el diagrama «no puede pagar su propia salmuera», que el PR #279 ya había
  retractado por escrito en la bitácora y en `docs/E9_AVISO_SIN_PRECIOS.md` («era
  falso, y era mi error»): con la base buena de la salmuera, 52 000 USD/año de
  ingresos contra 27 456, la paga casi dos veces, y hay una prueba que lo afirma,
  `test_si_paga_su_materia_prima`. O sea que el repo llevaba a la vez la
  corrección y lo corregido, y la copia que el usuario ve en el simulador era la
  equivocada. Y un quinto, del mismo tipo, en el aviso que el usuario ve en cada
  costeo: `cepci._valor_cepci` sigue diciendo que «Chemical Engineering Magazine no
  ha publicado promedio anual para 2024 aún», cuando el PR #280 averiguó que los
  promedios de 2024 y 2025 **sí** están publicados, sólo que tras suscripción, y
  arregló la cabecera del archivo pero no el texto del aviso. Solo notas, un
  docstring y un mensaje de aviso: ningún número se mueve, el golden no se toca y
  no hay fallos nuevos.

- [x] ✅ 2027-01-01 **E18 El signo de R036 no está establecido, y su corrección de
  Kirchhoff está sesgada.** Auditoría del Frente E; **PR sin mergear, espera a
  Karma**. Dos cosas que el repo decía y que sus propios números no sostienen.
  La entrada R036 declara ±4 kJ/mol sobre un ΔH de −2,8 y dos líneas después
  afirmaba que el signo «es firme»; propagadas en cuadratura las cuatro
  incertidumbres declaradas salen ±3,9, así que el cero cae dentro de una sigma y
  el signo no está establecido. E10 lo decía igual («sigue exotérmica en todo el
  rango»). Lo que sí se sostiene es la conclusión de diseño, que no depende del
  signo: a 0,2181 kW por kJ/mol el reactor necesita calor en todo el intervalo.
  Y el ΔCp de la reacción mezcla el Cp del salicílico, **anclado** a su valor
  medido, con el de la aspirina, **sin anclar**, que entran con signo opuesto: el
  sesgo se suma y la dependencia con T queda exagerada como en un factor dos
  (ΔH(373 K) de −5,97 a −4,19 o −3,59 según cómo se ancle). Es el hueco de E11,
  que no decía que el sesgo fuera asimétrico. No se cambió ningún Cp ni ningún
  ΔH: solo se escribió lo que los números dicen, con la tabla de antes y después
  en la entrada R036. R037 no tiene el problema. Y un tercero del mismo tipo: la
  pendiente de la curva de solubilidad de la aspirina son los 22,9 kJ/mol de
  van't Hoff, pero el mismo trabajo **mide** 11,1 ± 0,6 por calorimetría y dice que
  difieren significativamente; la elección cargada es la correcta porque son
  magnitudes distintas, pero no estaba escrita. Con 11,1 el rendimiento del
  ejemplo bajaría de 94,15 a 93,80 %. 9 pruebas nuevas, una de ellas roja a
  propósito el día que E11 cierre. *Requiere: Karma.*

- [x] ✅ 2027-01-01 **E19 La prueba que faltaba: el agua de lavado no es la
  alimentación.** Prueba de mutación del Frente E, hecha con `scipy` instalado
  (lo autorizó Karma). Se rompió a propósito, una por una, cada línea de motor que
  el frente tocó, para ver si la prueba que dice cubrirla se pone roja. Siete de
  ocho roturas salieron rojas con las pruebas que les tocan por nombre. **La que
  sobrevivió**: quitarle el `skip_ports=_WASH_PORTS` a la llamada de `_pick_feed`
  en `solve_separators` —justo el arreglo que E4 anuncia en su propio mensaje de
  commit— dejaba en verde los doce módulos que tocan separadores, comparados
  contra main limpio. Por qué se escapaba: `_pick_feed` devuelve la PRIMERA
  entrada con masa y composición, en el orden del diccionario, y todas las
  fixturas de E4 y los dos ejemplos del catálogo meten el agua de lavado DESPUÉS
  de la alimentación, así que la alimentación gana por orden y el arreglo nunca se
  ejercita. Con el lavado declarado primero —que es legítimo, el orden del JSON no
  significa nada— el filtro toma las 50 unidades de agua pura como alimentación,
  no ve sólidos, sale en pass-through y la torta se va sin producto. 3 pruebas
  nuevas en `tests/test_e4_lavado_de_torta.py`, comprobadas en los dos sentidos:
  verdes sobre main y rojas con la rotura puesta, por el motivo esperado. Solo
  pruebas: ningún número se mueve.

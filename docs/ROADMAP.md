# ROADMAP — qué sigue en el proyecto

> Documento vivo para los agentes (Codex/ChatGPT, Claude) que trabajan aquí
> todos los días. Escrito el 2026-11-30 a partir del estado real del repo.
> Cuando cierres una tarea, márcala con ✅, pon la fecha y el número del PR.
> Si una tarea resulta mal planteada, corrígela aquí en el mismo PR; no la
> saltes en silencio.

## 0. Estado al 2026-11-30 (verificado)

> Actualización 2026-12-11: `main` ya es la rama por defecto (tarea 0.3).
> Lo de abajo describe el estado del 2026-11-30.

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
- No existía un roadmap ni un documento de visión. Lo más cercano es
  `docs/CONCEPTO_FICHA_SIMULABLE.md`, que se declara a sí mismo «concepto,
  no plan».

## 1. Reglas de trabajo para el agente diario

1. **Base:** parte siempre de la rama por defecto del repo, que desde el
   2026-12-11 es `main` (antes fue `claude/understand-document-improve-g8xoM`,
   que queda congelada como historial). Nunca hagas push directo a la rama
   por defecto: siempre rama propia + PR.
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
5. **Formato de tareas (lo lee `docs/tablero.html`):** `- [ ]` pendiente,
   `- [~]` en curso, `- [x]` hecha (con ✅, fecha y PR). Cada tarea empieza
   con su código (`A1`, `A3.2`, `B4`…) y declara sus dependencias al final
   con `*Requiere: A1, A3.7.*`. Una tarea con subtareas se cuenta por sus
   subtareas. No hace falta tocar el tablero: se rellena solo leyendo este
   archivo y la bitácora.
6. **Documenta al cerrar:** actualiza el doc del área y este roadmap en el
   mismo PR. Agrega una línea a `docs/BITACORA.md` (fecha, tarea, PR,
   resultado, qué quedó pendiente).
7. Si algo requiere una decisión de Karma (alcance, negocio, gasto), no la
   tomes tú: déjala en la sección 8 como pregunta abierta y sigue con otra
   tarea.

## 2. Fase 0 — Higiene de ramas (primero, 1–2 días)

- [ ] **0.1 Integrar `claude/friendly-sagan-w4gsyt`.** PR contra la rama por
  defecto. Resolver el conflicto de `tests/test_component_balance.py`
  conservando las correcciones físicas de #151. Correr la suite completa
  (incluye los nuevos `tests/test_auditoria_ui3_*.py` y
  `tests/test_cake_moisture.py`) y el barrido físico.
- [x] ✅ 2026-12-11 **0.2 CI:** `.github/workflows/physics-tests.yml` se
  disparaba solo en PR hacia tres ramas `codex/*` ya mergeadas y hacia la
  antigua rama por defecto. Ahora corre en PR hacia `main` y en cada push a
  `main`.
- [x] ✅ 2026-12-11 **0.3 Rama por defecto (decisión de Karma).** `main` se adelantó por
  fast-forward a la antigua rama por defecto más este roadmap y quedó como
  rama por defecto del repo.
- [~] **0.4 Limpieza:** listar las ramas remotas ya mergeadas (más de 80) en
  un PR de documentación; borrarlas solo si Karma lo aprueba. La lista está
  en `docs/AUDITORIA_REPO_2026-12.md` (2026-12-11); falta el visto bueno de
  Karma para borrar.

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

- [~] **A1 Tablas de vapor IAPWS-IF97.** (2026-12-11: hecho en la rama
  `claude/nice-carson-n7qncf`, 24/24 valores oficiales; falta PR y merge. Ver
  `docs/LAZO_VAPOR_PILOTO_LACTEO.md`.) Módulo `steam_tables.py` (regiones
  1, 2, 4; h, s, v, T_sat, P_sat). Usar la librería `iapws` o implementación
  propia, pero **verificada contra las tablas de verificación oficiales de
  IAPWS-IF97** en un `gate_steam_tables.py`. Medir cuánto se desvía el
  modelo actual (Antoine + Cp) y documentarlo.
- [ ] **A2 Conectar IF97 al solver** para corrientes de agua pura
  (vapor/condensado/BFW), sin romper los goldens de los ejemplos que no son
  de vapor. Regenerar goldens solo con justificación escrita. *Requiere: A1.*
- [ ] **A3 Bloques nuevos**, uno por PR, cada uno con glifo ISA (lo exige
  `tests/test_glyph_coverage.py`), puertos, balance de masa y energía,
  evidencia en el inspector y fuente:
  - [ ] A3.1 Trampa de vapor (termodinámica, flotador, termostática): descarga
    condensado; modo «trampa fallada abierta» con pérdida de vapor por
    orificio (ecuación de Napier).
  - [ ] A3.2 Tanque flash de revaporizado: condensado a alta P → vapor flash a
    baja P + condensado (fracción de flash por balance de entalpía con IF97).
    *Requiere: A1.*
  - [ ] A3.3 Desaireador: mezcla retorno + makeup + vapor de calentamiento,
    venteo; BFW saturado a la presión del desaireador. *Requiere: A1.*
  - [ ] A3.4 Estación reductora (PRV) y desobrecalentador (inyección de agua).
  - [ ] A3.5 Recuperación de calor de purga de caldera (flash + intercambiador
    al makeup).
  - [ ] A3.6 Economizador de gases de chimenea (precalienta BFW).
  - [ ] A3.7 Válvula de seguridad (PSV) como equipo de proceso: puerto de
    entrada, descarga a venteo, presión de ajuste y capacidad declarada.
    Va **antes de A4** para que el ejemplo nazca con su seguridad puesta
    donde corresponde y no se parche después.
  - [ ] A3.8 Mirilla/visor de flujo, sin balance propio (paso directo con
    ΔP despreciable), para ubicarla aguas abajo de las trampas.
- [ ] **A4 Ejemplo del lazo en la planta láctea piloto** (Karma eligió la
  industria láctea como piloto el 2026-12-11; base: `leche_gloria`, que ya
  tiene pasteurización, evaporadores EV-101/102 y esterilización UHT E-107,
  y `pasteurizer` como caso chico): caldera → cabezales HP/MP/LP → usuarios
  (intercambiadores, camisas) → trampas → flash → retorno → desaireador →
  bomba BFW → caldera. Balance de masa y energía cerrado, incluidos makeup,
  purga, venteos y pérdidas. Incluye desde el inicio las PSV (caldera,
  aguas abajo de cada PRV, tanques flash) y las mirillas aguas abajo de las
  trampas. Clasificarlo como «adaptación documentada» con la fuente de cada
  parámetro. *Requiere: A2, A3.1, A3.2, A3.3, A3.4, A3.7, A3.8.*
- [ ] **A5 Indicadores y escenarios de ahorro:** eficiencia de caldera,
  % de retorno de condensado, vapor flash recuperado, costo del vapor ($/t)
  con `econ_defaults.py`, y un comparador «caso base vs. medida» para cada
  medida (recuperar flash, retornar condensado, reparar trampas, economizador,
  recuperar purga, aislar líneas). Fuentes sugeridas: hojas técnicas de
  vapor del U.S. DOE (Steam Tip Sheets, Steam System Assessment Tool),
  manuales técnicos de fabricantes de equipos de vapor. Citar página.
  *Requiere: A4, A3.5, A3.6.*
- [ ] **A6 Seguridad del lazo** (los bloques PSV y mirilla ya existen
  desde A3.7 y A3.8; aquí se calcula y se vigila):
  - Dimensionamiento del área de la PSV para vapor según API 520 Parte I /
    ASME (Napier), verificado con un ejemplo resuelto publicado.
  - Advertencias del validador: PRV sin PSV aguas abajo, trampa ausente en
    un punto bajo o al final de un cabezal (riesgo de golpe de ariete), flash
    sin venteo, retorno contra contrapresión excesiva.
  *Requiere: A3.7, A4.*
- [ ] **A7 Catálogo de máquinas actuales del mercado** (siguiendo la cultura
  de `data/equipos_comerciales.json` y `docs/BRIEF_CATALOGO_COMERCIAL.md`):
  trampas con monitoreo inalámbrico, bombas de condensado accionadas por
  vapor (sin electricidad), termocompresores (TVR), recompresión mecánica de
  vapor (MVR), economizadores de condensación, recuperadores de purga.
  Cada entrada con PDF del fabricante, página y estado de certeza. Sin PDF
  verificado no entra.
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

- [ ] B1 `AtomBalanceCard._element_block` (`book_table.py`): apilar IN/OUT
  bajo ~360 px. *Requiere: 0.1.*
- [ ] B2 La nota de Wang-Henke muestra el nombre interno `_wh_result`. *Requiere: 0.1.*
- [ ] B3 `hx_inspector`: «Sinnott 2024» vs «Sinnott '19»; rango WHB sin unidad;
  8000 h/año vs 8760 h del sistema de unidades. *Requiere: 0.1.*
- [ ] B4 Header colapsable de `RigorousBlock` sin teclado ni tooltip. *Requiere: 0.1.*
- [ ] B5 `book_table.py` hardcodea «IBM Plex Mono» en vez de usar tokens. *Requiere: 0.1.*
- [ ] B6 Chip «auto» gris sobre gris en tema oscuro. *Requiere: 0.1.*
- [ ] B7 Badge de TB-101 (turbina de vapor) dice «PUMP». *Requiere: 0.1.*
- [ ] B8 Agrupar por marca las entradas del combo comercial. *Requiere: 0.1.*

## 5. Frente C — Solver transitorio (continuidad del trabajo de Codex)

Secuencia de `docs/VERIFICACION_SOLVER_TRANSITORIO.md`, con los pendientes
que los propios documentos dejaron escritos:

- [ ] C1 La calibración (`dynamic_calibration.py`) solo admite casos
  v1/v2; admitir el formato v3 del circuito térmico.
- [ ] C2 Cerrar el hito del intercambiador: reproducir **un caso publicado
  completo** (mismas ecuaciones, propiedades, inicialización y
  perturbaciones), no una adaptación.
- [ ] C3 Adaptador PFD estacionario → red transitoria: hoy el editor no deduce
  inventarios ni condiciones iniciales del lienzo (pendiente en
  `REDES_TRANSITORIAS.md`, `REDES_CON_INTERCAMBIADOR.md` e
  `INTERCAMBIADOR_TRANSITORIO.md`).
- [ ] C4 Reactor con cinética y energía acopladas (balances elementales,
  calor de reacción, casos rígidos).
- [ ] C5 Presión dinámica, determinación de caudales y cambio de fase
  (prerrequisito de A9).
- [ ] C6 Comparación **ejecutada** contra otro simulador (OpenModelica o
  DWSIM instalados), no solo leer su código.

## 6. Frente D — Límites del motor estacionario

- [ ] D1 Entalpía residual a alta presión: existe `eos.py` (Peng-Robinson)
  pero `stream_enthalpy.py` declara que no representa desviaciones de
  presión. Conectarlo donde importa (metanol integrado a 80 bar, HDA).
- [ ] D2 Falta un ejemplo dedicado al compresor axial (lo dice
  `AUDITORIA_MOTOR_2026-11.md`).
- [ ] D3 Revisar los 10 ejemplos en `warning` y decidir, uno por uno, si la
  advertencia es honesta (se queda) o arreglable (se arregla).
- [ ] D4 Centrífuga: `S-slurry` sin entalpía resoluble.

## 7. Visión (no es plan todavía)

`docs/CONCEPTO_FICHA_SIMULABLE.md`: la ficha del fabricante como bloque
simulable (modo rating), con escalera declarado → escalado → calculado. El
propio documento sugiere empezar por **bombas** (curva H–Q publicada) y
`dynamic_hydraulics.solve_circuit` ya intersecta curvas. El Frente A es un
buen terreno para probarlo: trampas y bombas de condensado tienen curvas de
capacidad publicadas. **No empezar sin decisión de Karma.**

## 8. Preguntas abiertas para Karma

Respondidas el 2026-12-11:

- `main` se adelantó y es la rama por defecto (tarea 0.3).
- **No es una tesis.** El repo se llama `Pedro-Tesis` por historia, pero el
  proyecto es un simulador industrial. No hay alcance ni fecha de tesis que
  cuidar; el criterio es el producto.
- La industria piloto del lazo de vapor es la **láctea** (A4).

Siguen abiertas:

- Lazo de vapor: ¿qué significa exactamente «ojos de seguridad»
  (¿mirillas/visores, válvulas de seguridad u otra cosa?) y cuál fue la
  conversación donde se vio «cómo tenían que entrar al proceso»? Pegarla
  aquí cuando se tenga.

## 9. Ritual diario sugerido para el agente

1. Leer este archivo y la última entrada de `docs/BITACORA.md`.
2. Tomar la primera tarea sin marcar en este orden: Fase 0 (0.1 y 0.2),
   luego Frente A, y después B, C y D, salvo que Karma indique otra.
3. Rama nueva desde la rama por defecto, cambio chico, pruebas, PR.
4. Actualizar este roadmap y la bitácora en el mismo PR.

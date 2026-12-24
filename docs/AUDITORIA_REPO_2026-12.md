# Auditoría del repositorio — 2026-12-11

Repaso completo de PRs, issues, ramas y mensajes dejados por otras sesiones
(Claude, Codex/ChatGPT). **No se borró ninguna rama**: las candidatas a borrar
están listadas abajo y esperan el visto bueno de Karma (tarea 0.4 del roadmap).

> **Nota 2026-12-15 (rescatado del PR #158):** este documento es una foto del
> 2026-12-11. Dos cosas cambiaron o estaban mal: (1) la §1 decía que `main`
> ya era la rama por defecto; `gh api repos/Eltiokarma/Pedro-Tesis --jq
> .default_branch` devuelve todavía `claude/understand-document-improve-g8xoM`
> el 2026-12-15 (ver tarea 0.3 del roadmap); (2) el inventario de ramas al
> día, con el cruce contra `ramas_a_borrar.txt`, está en
> [`RAMAS_REMOTAS_2026-12.md`](RAMAS_REMOTAS_2026-12.md). Se conserva este
> archivo porque registra la aprobación de Karma del 2026-12-11 que cita
> `ramas_a_borrar.txt`.

## 1. Ramas por defecto

- `main` se adelantó por fast-forward a la antigua rama por defecto
  (`claude/understand-document-improve-g8xoM`) más el roadmap corregido.
  `main` no tenía commits propios. *(Corregido el 2026-12-15: el ajuste
  «Default branch» de GitHub no se cambió; sigue apuntando a la antigua
  rama. Lo cambia Karma en Settings → General.)*
- La antigua rama por defecto queda congelada como historial. Ya no recibe
  PRs: CI corre solo en PR y push a `main`.

## 2. PRs e issues

- **Abiertos: 0 PRs, 0 issues.**
- 157 PRs en total. Cerrados sin merge, los tres con explicación:
  - #60 `main → claude/understand-document-improve-g8xoM`: intento viejo de
    sincronizar ramas; lo resuelve el fast-forward de hoy.
  - #64 `claude/gifted-planck-OPkT4`: scroll del panel económico; lo que
    servía entró por #59, #61–#63 y luego por `econ-panel-scroll-fix`.
  - #73 `claude/pr-a2-1-purge-role-filter`: Karma lo cerró «Superado por #74».
- Único comentario reciente en PRs: el de #73. No hay hilos sin responder.

## 3. Ramas (95 remotas: `main`, la de esta sesión y 93 más)

### 3.1 Contenidas por completo en `main` (49) — se pueden borrar sin perder nada

`ambient-pressure-anchor`, `aux-placement-and-crash-fix`,
`econ-panel-scroll-fix`, `econ-tab-navfix`, `ports-colors-more`,
`vent-gas-to-ambient`, `zero-validation-issues`, las seis `codex/*`
(`coupled-thermal-loop`, `dynamic-calibration`, `dynamic-instrumentation`,
`dynamic-network-connections`, `dynamic-tank-pilot`,
`industrial-physics-audit`), `claude/understand-document-improve-g8xoM`
(idéntica a un ancestro de `main`) y 35 `claude/*`: `adoring-hamilton-eopxjz`,
`analisis-convergencia-grupos-kujnop`, `analisis-pendientes-8aud7k`,
`arrows-project-layout-ilrk8f`, `batch-placeholders-quimica`,
`canvas-interaction-fixes`, `ciclo-hx-4puertos`, `columnas-capa1-terminales`,
`columnas-capa3-hda-vivo`, `columnas-que-no-separan`, `continue-prompt-z3akjk`,
`corrientes-auxiliares-ui-bugs-xr3xrx`, `cosecha-catalogo-comercial-xp9mu0`,
`eloquent-johnson-urbmpa`, `examples-audit-pump-current-w7qa3l`,
`exciting-cori-h239th`, `fichas-tecnicas-equipo-tp1qw5`,
`frontend-audit-design-k48oko`, `hno3-e203-oxidacion`,
`inspector-evidence-figures`, `mantenimiento-inventario-test-hda`,
`multitear-capa6-encender`, `pending-review-pxib13`, `plan-ciclo-4-r8nshm`,
`pr-g1-wegstein-vectorial`, `project-continuation-nxkwhj`,
`prompt-design-ciclo4-merge-yfp4am`, `propagacion-hx-4puertos`,
`second-ui-audit-7uag58`, `serene-planck-gfhdci`, `solver-service-loops`,
`talara-v101-split-fix`, `tear-selection-estructural`,
`vigilant-franklin-d52kgo`, `wonderful-faraday-xkelr3`.

### 3.2 Integradas por PR mergeado, aunque git las vea «adelante» (38)

Su PR se mergeó con squash o sobre una historia reescrita, así que sus commits
no aparecen tal cual en `main`, pero su contenido sí entró. También se pueden
borrar: `aux-pump-real-opex` (#51), `column-mccabe-diagram` (#44),
`diagnostico-v2-balances` (#49), `econ-panel-redesign` (#66),
`examples-feasibility-audit` (#53), `hydraulics-breakdown-widget` (#43),
`inspector-evidence-port` (#48), `mixer-pressure-validation` (#52),
`pfd-aux-closed-cycle` (#50), `ui-evidence-all-equipment` (#47),
`ui-graphs-text-fallback` (#46), `wanghenke-profile-panel` (#45),
`claude/nifty-hawking-vD2nZ` (#1–#20), `claude/trusting-feynman-zSlVN`
(#21–#42), `claude/eos-peng-robinson-pr1` (#85), `claude/eos-flash-pr2` (#86),
`claude/magical-bardeen-wavpw8` (#84), `claude/multitear-design` (#88),
`claude/multitear-capa1…5` (#89–#93), `claude/s1-s2-recycle-live-loops` (#87),
`claude/pr-a2-purge-abs` (#72), `claude/pr-a2-2-purge-composition` (#74),
`claude/pr-b-costing-honesto` (#76), `claude/pr-b2-horno-material` (#77),
`claude/pr-e-trazabilidad-thermo` (#82), `claude/pr-g2a-industrial-servicios`
(#75), `claude/t29a…t29d`, `claude/t30-propagacion-composicion` (#78–#83),
`claude/qpainter-window-geometry-iwxr9o` (#140), y las dos cerradas sin merge
de la sección 2 (`gifted-planck-OPkT4`, `pr-a2-1-purge-role-filter`).

### 3.3 Con trabajo sin integrar y sin PR (6) — **no borrar sin decidir**

| Rama | Fecha | Qué tiene | Recomendación |
|---|---|---|---|
| `claude/friendly-sagan-w4gsyt` | 2026-11-06 | 27 commits: Auditoría UI 3 §3, §4.1, §4.2 (selector comercial, humedad de torta, segfault al cerrar, unidades en diálogos). Un conflicto, en `tests/test_component_balance.py`. | Integrar: tarea 0.1 del roadmap. |
| `claude/solver-convergence-warnings-j3hri6` | 2026-07-14 | 7 commits que cierran warnings del barrido (HX de 4 puertos, presión de columna, CDU) y tocan 13 goldens. Conflictos con `main`. | El PR #124 (18 de julio) rehízo la propagación de presión del HX de 4 puertos y #151 corrigió balances: buena parte está superada. Revisar commit por commit antes de rescatar algo; no mergear entera. |
| `claude/columnas-capa3-hda` | 2026-06-16 | Diagnóstico: el lazo de `hda` no converge vivo con T-101 (doc nuevo). | Solo documentación. Leer y archivar en `docs/` si sigue vigente o borrar la rama. |
| `claude/hda-full-tolueno` | 2026-06-16 | Diagnóstico de `hda_full`: el bloqueo era la propagación de masa no port-aware en el HX de 4 puertos. | Probablemente obsoleto: la propagación port-aware entró después (`e3600ea`). |
| `claude/hda-full-vivo` | 2026-06-16 | Otro diagnóstico del mismo archivo, con otra causa (la purga a masa fija). | Choca con el anterior: mismo nombre de archivo, causas distintas. Conservar uno solo si sigue vigente. |
| `claude/inventario-hardcode-scan` | 2026-06-14 | Una versión distinta de `docs/inventario_hardcode.md`, que ya existe en `main`. | Comparar con la de `main`; casi seguro superada por `docs/AUDITORIA_HARDCODEO_2026.md`. |

## 4. Avances de Codex/ChatGPT (lazo térmico, instrumentación, transitorio)

Las seis ramas `codex/*` están **integradas** (PR #151–#155 y #157, CI verde).
Lo que había de desorden no era código suelto sino falta de mapa: 30 archivos
`dynamic_*` en la raíz, 8 documentos y 7 gates sin un índice que los una. Se
agregó [`TRANSITORIO_INDICE.md`](TRANSITORIO_INDICE.md) con módulo, documento,
gate, pruebas y pendientes de cada pieza.

Lo que **no** existe todavía, para no confundirlo con lo que sí:

- **Lazo de vapor:** hay caldera, expansor de vapor y servicios automáticos,
  pero no trampas, flash de revaporizado, desaireador ni PSV como bloques, y
  el agua usa Antoine + Cp, no IAPWS-IF97 (Frente A del roadmap).
- **Seguridad:** la PSV solo existe como partida de costo (`"Valve — relief"`).
  En el transitorio no hay enclavamientos, disparos ni alarmas: el piloto se
  detiene en límites de masa, temperatura o hidráulica, pero eso es un corte
  de la simulación, no un sistema de seguridad modelado.
- **Instrumentación transitoria:** sensor de primer orden, válvula con
  retraso, PI muestreado con anti-windup y calibración contra mediciones.
  No hay ruido, tiempo muerto puro, stiction ni fallas (lo declara su doc).
- **Balances transitorios:** tanque, circuito térmico finito, redes de
  inventarios líquidos e intercambiador distribuido, con balances cerrados y
  referencias independientes. Faltan reactor (C4), cambio de fase y presión
  dinámica (C5), y el adaptador del PFD estacionario (C3).

## 5. Mensajes dejados por otras sesiones

- `docs/BITACORA.md`: una entrada (2026-11-30), la del roadmap.
- `docs/ROADMAP.md` §8: preguntas para Karma. Hoy se respondieron tres
  (rama por defecto, no es tesis, piloto lácteo); sigue abierta qué significa
  «ojos de seguridad».
- `docs/AUDITORIA_FRONTEND_UX.md` se presenta como «handoff para fase
  Design»; sus puntos se trabajaron en los ciclos de rediseño 2–5 y en las
  auditorías UI 2 y 3. Lo vivo de eso está en `AUDITORIA_UI_3.md` de la rama
  `friendly-sagan` (Frente B del roadmap).
- `docs/TRABAJOS_FUTUROS.md` está cerrado al 100 %; su ítem 9 (trampa,
  desaireador) se reabre con el Frente A.

## 6. Pendiente de decisión de Karma

1. Borrar las 87 ramas de 3.1 y 3.2 (todas integradas).
2. Qué hacer con las 4 ramas de diagnóstico de 3.3.
3. Qué significa «ojos de seguridad» en el lazo de vapor.

# Inventario de ramas remotas — 2026-12-15

Tarea 0.4 del `docs/ROADMAP.md`. Solo inventario: **no se borró ninguna
rama.** Borrar requiere la aprobación de Karma.

## Método

- Ramas: `git ls-remote --heads origin` (96 ramas, contando `main`).
- `main` = `origin/main` en `aa7547c` (antes del merge de la tarea 0.1).
- «Fusionada» = la punta de la rama es ancestro de `main`
  (`git merge-base --is-ancestor`, equivalente a `git branch -r --merged`).
- «Integrada vía PR» = la punta de la rama es exactamente la cabeza de un PR
  que GitHub marca como fusionado (API pública
  `GET /repos/Eltiokarma/Pedro-Tesis/pulls?state=all`, 158 PR). Su contenido
  entró por squash/rebase o por una historia reescrita, por eso no aparece
  como ancestro. Casi todos esos PR apuntaban a la antigua rama por defecto
  `claude/understand-document-improve-g8xoM` (abreviada «understand-document»),
  que sí está fusionada en `main`.
- `gh api .../compare` no se pudo usar en esta sesión (`gh` sin token); los
  conteos delante/detrás salen de `git rev-list --count`, que da lo mismo
  para ramas con base común.

## Resumen

| Grupo | Ramas | ¿Se puede borrar sin perder trabajo? |
|---|---:|---|
| A. Fusionadas en `main` (ancestro; sin contar `main`) | 49 | Sí |
| B. Integradas vía PR fusionado (punta = cabeza del PR) | 34 | Sí |
| C. Con commits que no están en `main` ni en un PR fusionado | 12 | Revisar una por una (tabla C) |

Las ramas sin base común con `main` (historia anterior a una reescritura)
aparecen como «sin base común»; todas menos `claude/nifty-hawking-vD2nZ`
tienen la punta igual a la de su PR fusionado.

### Relación con el PR #158 (`claude/nice-carson-n7qncf`, abierto)

Ese PR trae `docs/ramas_a_borrar.txt` con 87 ramas que Karma aprobó borrar
el 2026-12-11. Cruce con este inventario:

- Las 87 existen todavía en el remoto.
- Fuera de esa lista quedan: `main`, `claude/friendly-sagan-w4gsyt`,
  `claude/nice-carson-n7qncf`, `claude/practical-allen-sbj0cz`,
  `claude/solver-convergence-warnings-j3hri6`, `claude/columnas-capa3-hda`,
  `claude/hda-full-tolueno`, `claude/hda-full-vivo` y
  `claude/inventario-hardcode-scan`.
- Cuatro ramas de la lista tienen commits que no están en `main` ni en un PR
  fusionado: `claude/gifted-planck-OPkT4`, `claude/nifty-hawking-vD2nZ`,
  `claude/pr-a2-1-purge-role-filter` y
  `claude/qpainter-window-geometry-iwxr9o`. En la tabla C se explica por qué
  parecen superadas; conviene que Karma lo confirme antes de borrarlas.

## C. Ramas con trabajo no integrado

| Rama | Punta | Último commit | Delante / detrás de `main` | PR | Nota |
|---|---|---|---|---|---|
| `claude/columnas-capa3-hda` | `e5f1bf5` | 2026-06-16 | 1 / 325 | — | 1 commit de diagnóstico (docs) sin PR. |
| `claude/friendly-sagan-w4gsyt` | `ad1b447` | 2026-11-06 | 27 / 32 | — | Tarea 0.1. Fusionada en esta rama de trabajo (merge commit pendiente de PR a `main`). |
| `claude/gifted-planck-OPkT4` | `54cbbe4` | 2026-06-01 | 13 / 309 | #59–#64 (5 PR fusionados) | 1 commit tras el último PR (scroll del panel económico); `main` tiene el mismo arreglo vía #65 (`fd952e8`). Probablemente superado. |
| `claude/hda-full-tolueno` | `a001a91` | 2026-06-16 | 1 / 318 | — | 1 commit de diagnóstico (docs) sin PR. |
| `claude/hda-full-vivo` | `bd23a63` | 2026-06-16 | 1 / 318 | — | 1 commit de diagnóstico (docs) sin PR. |
| `claude/inventario-hardcode-scan` | `048f575` | 2026-06-14 | 1 / 345 | — | 1 commit: inventario de hardcode en los 41 ejemplos (docs) sin PR. |
| `claude/nice-carson-n7qncf` | `65ab4cb` | 2026-12-11 | 8 / 0 | #158 abierto→main | PR #158 abierto: auditoría del repo, A1 (IAPWS-IF97) y `docs/ramas_a_borrar.txt` (87 ramas). |
| `claude/nifty-hawking-vD2nZ` | `9be402f` | 2026-05-23 | 266 / 348 (sin base común) | #1–#20 (20 PR fusionados) | Historia sin base común con `main`; 1 commit tras el último PR (docs AUDIT/ROADMAP/DECISIONS + `audit_phase2.py`), no está en `main`. Probablemente obsoleto. |
| `claude/pr-a2-1-purge-role-filter` | `a57d56a` | 2026-06-13 | 3 / 261 | #73 cerrado→understand-document | PR #73 cerrado sin fusionar (filtro de rol en [W-PURGE-ABS]); `main` usa la versión de PR-A2.2 (#74). Probablemente superado. |
| `claude/practical-allen-sbj0cz` | `b2e6c89` | 2026-12-15 | 6 / 0 | — | Trabajo en curso del 2026-12-15 (red transitoria). No tocar. |
| `claude/qpainter-window-geometry-iwxr9o` | `f3a10a3` | 2026-07-23 | 1 / 83 | #140 fusionado→understand-document | 2 commits tras #140 (merge + `f3a10a3`, corrientes de frontera invisibles); `main` lo arregló en `7387299` (#149). Probablemente superado. |
| `claude/solver-convergence-warnings-j3hri6` | `a554b31` | 2026-07-14 | 7 / 282 | — | 7 correcciones del solver/ejemplos (2026-07-14) sin PR. Revisar si `main` ya las cubre antes de borrar. |

## B. Integradas vía PR fusionado

| Rama | Punta | Último commit | Delante / detrás de `main` | PR |
|---|---|---|---|---|
| `aux-pump-real-opex` | `dea2827` | 2026-05-30 | 388 / 348 (sin base común) | #51 fusionado→understand-document |
| `claude/eos-flash-pr2` | `bab8b7b` | 2026-06-14 | 23 / 261 | #86 fusionado→understand-document |
| `claude/eos-peng-robinson-pr1` | `83cc5e7` | 2026-06-14 | 21 / 261 | #85 fusionado→understand-document |
| `claude/magical-bardeen-wavpw8` | `2d6b616` | 2026-06-14 | 19 / 261 | #84 fusionado→understand-document |
| `claude/multitear-capa1-particion` | `9c6e71d` | 2026-06-14 | 29 / 261 | #89 fusionado→understand-document |
| `claude/multitear-capa2-tear-aware` | `c03200d` | 2026-06-14 | 31 / 261 | #90 fusionado→understand-document |
| `claude/multitear-capa3-broyden` | `82cb8c4` | 2026-06-14 | 33 / 261 | #91 fusionado→understand-document |
| `claude/multitear-capa4-no-deduccion` | `bb4c286` | 2026-06-14 | 35 / 261 | #92 fusionado→understand-document |
| `claude/multitear-capa5-s2c` | `dbc6afa` | 2026-06-14 | 37 / 261 | #93 fusionado→understand-document |
| `claude/multitear-design` | `445d937` | 2026-06-14 | 27 / 261 | #88 fusionado→understand-document |
| `claude/pr-a2-2-purge-composition` | `637d30b` | 2026-06-13 | 3 / 261 | #74 fusionado→understand-document |
| `claude/pr-a2-purge-abs` | `eb40afe` | 2026-06-13 | 1 / 261 | #72 fusionado→understand-document |
| `claude/pr-b-costing-honesto` | `675a117` | 2026-06-13 | 7 / 261 | #76 fusionado→understand-document |
| `claude/pr-b2-horno-material` | `c66cdb1` | 2026-06-13 | 9 / 261 | #77 fusionado→understand-document |
| `claude/pr-e-trazabilidad-thermo` | `dee496f` | 2026-06-13 | 16 / 261 | #82 fusionado→understand-document |
| `claude/pr-g2a-industrial-servicios` | `de572f3` | 2026-06-13 | 5 / 261 | #75 fusionado→understand-document |
| `claude/s1-s2-recycle-live-loops` | `482cedd` | 2026-06-14 | 25 / 261 | #87 fusionado→understand-document |
| `claude/t29a-reaccion-hda` | `2722150` | 2026-06-13 | 9 / 261 | #78 fusionado→understand-document |
| `claude/t29b-hdafull-quimica-real` | `4179355` | 2026-06-13 | 13 / 261 | #79 fusionado→understand-document |
| `claude/t29c-hdafull-loop-vivo` | `28fadc2` | 2026-06-14 | 17 / 261 | #83 fusionado→understand-document |
| `claude/t29d-sugar-calentador` | `e41efed` | 2026-06-13 | 15 / 261 | #81 fusionado→understand-document |
| `claude/t30-propagacion-composicion` | `2d5d1a1` | 2026-06-13 | 14 / 261 | #80 fusionado→understand-document |
| `claude/trusting-feynman-zSlVN` | `0e42ffb` | 2026-05-26 | 345 / 348 (sin base común) | #21–#42 (22 PR fusionados) |
| `column-mccabe-diagram` | `ffb41c4` | 2026-05-26 | 374 / 348 (sin base común) | #44 fusionado→understand-document |
| `diagnostico-v2-balances` | `08061e6` | 2026-05-30 | 384 / 348 (sin base común) | #49 fusionado→understand-document |
| `econ-panel-redesign` | `b5bd255` | 2026-06-01 | 4 / 304 | #66 fusionado→understand-document |
| `examples-feasibility-audit` | `8324131` | 2026-05-30 | 392 / 348 (sin base común) | #53 fusionado→understand-document |
| `hydraulics-breakdown-widget` | `bbabcd2` | 2026-05-26 | 346 / 348 (sin base común) | #43 fusionado→understand-document |
| `inspector-evidence-port` | `462fbf3` | 2026-05-29 | 382 / 348 (sin base común) | #48 fusionado→understand-document |
| `mixer-pressure-validation` | `02bc227` | 2026-05-30 | 390 / 348 (sin base común) | #52 fusionado→understand-document |
| `pfd-aux-closed-cycle` | `6d6e39c` | 2026-05-30 | 385 / 348 (sin base común) | #50 fusionado→understand-document |
| `ui-evidence-all-equipment` | `8190375` | 2026-05-29 | 380 / 348 (sin base común) | #47 fusionado→understand-document |
| `ui-graphs-text-fallback` | `7bb9411` | 2026-05-29 | 378 / 348 (sin base común) | #46 fusionado→understand-document |
| `wanghenke-profile-panel` | `c59e8d7` | 2026-05-29 | 376 / 348 (sin base común) | #45 fusionado→understand-document |

## A. Fusionadas en `main`

| Rama | Punta | Último commit | Delante / detrás de `main` | PR |
|---|---|---|---|---|
| `ambient-pressure-anchor` | `2995210` | 2026-05-30 | 0 / 340 | #57 fusionado→understand-document |
| `aux-placement-and-crash-fix` | `e8c0ca6` | 2026-05-30 | 0 / 338 | #58 fusionado→understand-document |
| `claude/adoring-hamilton-eopxjz` | `e3600ea` | 2026-06-18 | 0 / 317 | #105 fusionado→understand-document |
| `claude/analisis-convergencia-grupos-kujnop` | `4fbbd0f` | 2026-07-22 | 0 / 213 | #123–#137 (15 PR fusionados) |
| `claude/analisis-pendientes-8aud7k` | `93b586c` | 2026-07-18 | 0 / 150 | #120–#122 (3 PR fusionados) |
| `claude/arrows-project-layout-ilrk8f` | `6ece65a` | 2026-07-23 | 0 / 81 | #141 fusionado→understand-document |
| `claude/batch-placeholders-quimica` | `f7f4f88` | 2026-06-15 | 0 / 329 | #101 fusionado→understand-document |
| `claude/canvas-interaction-fixes` | `2efe741` | 2026-06-11 | 0 / 297 | — |
| `claude/ciclo-hx-4puertos` | `523e3a8` | 2026-06-16 | 0 / 320 | #106 fusionado→understand-document |
| `claude/columnas-capa1-terminales` | `ee51964` | 2026-06-15 | 0 / 326 | #102 fusionado→claude/adoring-hamilton-eopxjz |
| `claude/columnas-capa3-hda-vivo` | `2ea6c3c` | 2026-06-16 | 0 / 324 | #103 fusionado→claude/adoring-hamilton-eopxjz |
| `claude/columnas-que-no-separan` | `5cb7479` | 2026-06-15 | 0 / 331 | #100 fusionado→understand-document |
| `claude/continue-prompt-z3akjk` | `65ef668` | 2026-07-22 | 0 / 204 | #138–#139 (2 PR fusionados) |
| `claude/corrientes-auxiliares-ui-bugs-xr3xrx` | `7387299` | 2026-07-25 | 0 / 44 | #149 fusionado→understand-document |
| `claude/cosecha-catalogo-comercial-xp9mu0` | `deee485` | 2026-07-24 | 0 / 47 | #148 fusionado→main, #147 fusionado→main |
| `claude/eloquent-johnson-urbmpa` | `beb9820` | 2026-11-30 | 0 / 5 | — |
| `claude/examples-audit-pump-current-w7qa3l` | `12f03b2` | 2026-07-07 | 0 / 296 | #108–#110 (3 PR fusionados) |
| `claude/exciting-cori-h239th` | `d867552` | 2026-06-11 | 0 / 296 | — |
| `claude/fichas-tecnicas-equipo-tp1qw5` | `076b17e` | 2026-07-24 | 0 / 58 | #142–#146 (5 PR fusionados) |
| `claude/frontend-audit-design-k48oko` | `8089645` | 2026-07-17 | 0 / 272 | #113–#117 (5 PR fusionados) |
| `claude/hno3-e203-oxidacion` | `03ebf44` | 2026-06-15 | 0 / 333 | #99 fusionado→understand-document |
| `claude/inspector-evidence-figures` | `4645392` | 2026-06-11 | 0 / 297 | #68 fusionado→understand-document |
| `claude/mantenimiento-inventario-test-hda` | `73fc5d1` | 2026-06-15 | 0 / 335 | #98 fusionado→understand-document |
| `claude/multitear-capa6-encender` | `f8878b7` | 2026-06-14 | 0 / 347 | #94 fusionado→understand-document |
| `claude/pending-review-pxib13` | `32435c1` | 2026-07-25 | 0 / 33 | #150 fusionado→understand-document |
| `claude/plan-ciclo-4-r8nshm` | `cc769fb` | 2026-07-23 | 0 / 88 | — |
| `claude/pr-g1-wegstein-vectorial` | `723631f` | 2026-06-13 | 0 / 262 | #71 fusionado→understand-document |
| `claude/project-continuation-nxkwhj` | `8ba3925` | 2026-07-13 | 0 / 283 | #112 fusionado→main, #111 fusionado→understand-document |
| `claude/prompt-design-ciclo4-merge-yfp4am` | `ab61662` | 2026-07-23 | 0 / 86 | — |
| `claude/propagacion-hx-4puertos` | `e3600ea` | 2026-06-18 | 0 / 317 | #107 fusionado→understand-document |
| `claude/second-ui-audit-7uag58` | `b92152b` | 2026-07-17 | 0 / 255 | #118 fusionado→understand-document |
| `claude/serene-planck-gfhdci` | `0eeb2e5` | 2026-06-15 | 0 / 345 | #95–#96 (2 PR fusionados) |
| `claude/solver-service-loops` | `d5e695a` | 2026-06-11 | 0 / 298 | — |
| `claude/talara-v101-split-fix` | `3193076` | 2026-06-15 | 0 / 337 | #97 fusionado→understand-document |
| `claude/tear-selection-estructural` | `01c18d4` | 2026-06-16 | 0 / 322 | #104 fusionado→claude/adoring-hamilton-eopxjz |
| `claude/understand-document-improve-g8xoM` | `cf4b4d3` | 2026-11-26 | 0 / 6 | #119 fusionado→main, #70 fusionado→main |
| `claude/vigilant-franklin-d52kgo` | `82be6b6` | 2026-06-12 | 0 / 334 | #69 fusionado→understand-document |
| `claude/wonderful-faraday-xkelr3` | `27c6dfd` | 2026-11-16 | 0 / 13 | #156 fusionado→understand-document |
| `codex/coupled-thermal-loop` | `daf6ffc` | 2026-11-16 | 0 / 17 | #155 fusionado→understand-document |
| `codex/dynamic-calibration` | `06c7216` | 2026-11-16 | 0 / 23 | #153 fusionado→understand-document |
| `codex/dynamic-instrumentation` | `684eccc` | 2026-11-16 | 0 / 22 | #154 fusionado→understand-document |
| `codex/dynamic-network-connections` | `57b64af` | 2026-11-22 | 0 / 13 | #157 fusionado→understand-document |
| `codex/dynamic-tank-pilot` | `519c1e7` | 2026-11-16 | 0 / 24 | #152 fusionado→understand-document |
| `codex/industrial-physics-audit` | `38473d3` | 2026-11-15 | 0 / 30 | #151 fusionado→understand-document |
| `econ-panel-scroll-fix` | `6337e79` | 2026-06-01 | 0 / 305 | #65 fusionado→understand-document |
| `econ-tab-navfix` | `3cc484a` | 2026-06-01 | 0 / 302 | #67 fusionado→understand-document |
| `ports-colors-more` | `d0aeb45` | 2026-05-30 | 0 / 342 | #56 fusionado→understand-document |
| `vent-gas-to-ambient` | `66af39f` | 2026-05-30 | 0 / 347 | #54 fusionado→understand-document |
| `zero-validation-issues` | `c299148` | 2026-05-30 | 0 / 344 | #55 fusionado→understand-document |

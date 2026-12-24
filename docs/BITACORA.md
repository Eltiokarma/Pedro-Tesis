# Bitácora de trabajo diario

Una línea por tarea cerrada o intentada: fecha · tarea del roadmap · PR ·
resultado · qué quedó pendiente.

- 2026-11-30 · Roadmap inicial · (este PR) · Se revisó el estado del repo:
  `main` desactualizado (39 commits detrás de la rama por defecto), trabajo de
  Codex #151–#157 integrado, rama `claude/friendly-sagan-w4gsyt` sin PR. Se
  creó `docs/ROADMAP.md` con el lazo de vapor como prioridad 1.
- 2026-12-15 · C4, C5 (avance), C3 (adaptador del piloto), C2 (avance) ·
  rama `claude/practical-allen-sbj0cz` · Cuatro módulos nuevos con gate:
  reactor CSTR de Seborg (7/7, tres criterios revisados sin relajar umbrales;
  nominal = punto de silla; ciclo límite de 131,6 s a T_c = 305 K), tanques
  por gravedad (Johansson 2000; h3 publicado 1,8 cm frente a 1,63 cm
  calculado, discrepancia de la fuente), piloto compilado a red (≤ 2,7e-6 K
  frente al tanque) y soplo único de Anzelius–Schumann (orden 0,98;
  Richardson 7,9e-4) · pendiente: cotejo de Seborg y Johansson con la fuente
  primaria; intercambiador de dos corrientes publicado.
- 2026-12-15 · 0.1 + 0.4 (inventario) · misma rama · Merge de
  `friendly-sagan` sin squash; suite con Qt 1656 → 1780 passed, 0 fallos;
  barrido 64/64 con los mismos 10 `warning` · pendiente: Frente B (B1–B8),
  decidir el borrado de ramas, revisar `solver-convergence-warnings-j3hri6`.
- 2026-12-15 · A1 · misma rama · `steam_tables.py` + gate; 44/44 filas
  oficiales de R7-97(2012); `iapws` coincide ≤ 7,6e-11; el modelo actual
  sobrestima h_fg hasta +10,7 % a 40 bar · pendiente: A2, regiones 3 y 5;
  implementación y referencia las hizo un mismo agente.
- 2026-12-15 · C1 · misma rama · Calibración v3: trayectoria frente a `expm`
  3,7e-7 K; recuperación con ruido 0,31 % / 0,17 %; bloque v1 del gate
  idéntico · pendiente: diálogo Qt para v3.
- 2026-12-15 · C3a (red multifluido) · misma rama · `dynamic-network/v3`:
  `expm` de dos circuitos 4,5e-6 K, ε–NTU con Cr = 0,754 de orden 0,996,
  cotejo con el intercambiador aislado 1,2e-5 K; v1/v2 y gates dependientes
  idénticos · pendiente: adaptador del lienzo, Cp(T), editor Qt v3.
- 2026-12-15 · B1–B8 (Auditoría UI 3 §4.3) · PR #164 · Ocho arreglos, un
  commit cada uno, con test en `tests/test_auditoria_ui3_menores.py` y
  capturas antes/después; el chip «auto» en oscuro pasa de 1,2:1 a 6,2:1;
  B5 sin cambio visual (0 píxeles) · pendiente: fila de totales del
  balance de átomos (~296 px contra 280), decisión de diseño.
- 2026-12-15 · A3.7 + A3.8 · #163 · rama `claude/zealous-johnson-qqt4r9-a3-psv-mirilla` ·
  PSV (`Valve — relief`) como equipo de proceso: abre a P ≥ ajuste, alivia
  hasta la capacidad declarada y advierte si no alcanza; mirilla
  `Sight glass — flow` de paso directo; glifos, inspector, 21 tests nuevos;
  gates 64/64, mismos 10 `warning` · pendiente: área API 520 (A6), confirmar
  «ojos de seguridad» = mirilla con Karma, costo de la mirilla es supuesto.
- 2026-12-15 · A2.1 y A2.2 (IF97 en el solver) · PR #162 · el vapor de
  agua pura (≤ 1 ppm de otras especies) usa IF97 con H_REF = 104,838 kJ/kg;
  turbina y compresor de vapor por IF97; 16/64 goldens movidos, todos con
  vapor de agua pura, justificados en `docs/A2_IF97_SOLVER.md`; barrido
  físico 64/64 con los mismos 10 warnings · pendiente: A2.3–A2.6 y revisar
  ejemplos con vapor bajo su saturación.
- 2026-12-15 · D3 · PR #161 · Los 10 `warning` revisados sin tocar umbrales:
  `feed_effluent` y `hen` arreglados (intercambiadores sobreespecificados),
  4 honestos, 2 a D3.1 (bug de Underwood que también mueve `ethylene_crk`),
  `centrifuge` a D4 y `boiler_ft` a A2; barrido 64/64 con 8 `warning` ·
  pendiente: D3.1 a D3.4.
- 2026-12-15 · Tablero + corrección de 0.3 · PR #160 · `docs/tablero.html`
  rescatado de #158 y su parser adaptado al roadmap y la bitácora de `main`
  (regla 7 nueva; dependencias en A4–A9); 0.3 desmarcada: la rama por
  defecto en GitHub sigue siendo la antigua; rescatados y corregidos cuatro
  docs de #158; suite 2142 passed, 3 skipped, salida 0 · pendiente: Karma
  cambia la rama por defecto y decide si cierra #158; Pages sin publicar.
- 2026-12-17 · Prueba frágil del fixture de instrumentación (fuera del
  roadmap) · rama `claude/zealous-johnson-qqt4r9-prueba-instrumentacion` ·
  `test_instrumentation_example_regenerates_portable_fixture` compara ahora
  los números del CSV con 1,5e-9 de tolerancia y el texto exacto; reproduce
  el fallo del CI de #161 (…653 frente a …654) y deja de fallar ·
  pendiente: nada.
- 2026-12-24 · D4 Centrífuga · PR #167 · `centrifuge` usa `limestone` en vez de `'calcium carbonate'` (único nombre sin resolver de los 64 ejemplos) y pasa a `ok`; golden movido solo en `centrifuge` (status, hash de composición, canario de energía); barrido 64/64 con 7 `warning`; suite 2216 passed, 3 skipped, salida 0 · pendiente: D4.1 humedad de torta con fuente, D4.2 rótulo de fase de la torta, D4.3 inspector de corrientes.
- 2026-12-24 · D2 Compresor axial · PR #179 · ejemplo nuevo `axial_compressor` (Saravanamuttoo et al., cap. 5: 20 kg/s, r = 4,15, η∞ = 0,90) que sale `ok` con T de salida 450,5 K contra 452,5 K; el axial ya no se parte en etapas interenfriadas (antes inventaba 1,5 MW de interenfriado); ningún golden existente se movió; barrido 65/65 con 7 `warning`; suite 2220 passed, 3 skipped, salida 0 · pendiente: D2.1 Cp de gas del argón, D2.2 costo fuera del rango de Turton.
- 2026-12-24 · D1 Entalpía residual · PR #183 · el vapor de mezclas suma H^R de Peng-Robinson a toda presión (Karma pidió quitar la rampa 5–10 bar; agua pura sigue por IF97) y el compresor usa S^R y H^R; verificado con la identidad de ln φ y CoolProp PR (≤ 1,4e-4) y con pasos de ±0,1 bar en 5 y 10 bar (W = v·Δp ± 0,1 %); 32 goldens movidos (14 nuevos a 1–5 bar, ≤ 0,9 % del duty por bloque), `haber_rec` pasa a `warning` por el Joule-Thomson de la purga, 8 avisos `[W-EOS-RESIDUAL]` nuevos sin cambio de estado; barrido 65/65 con 8 `warning`; suite SUITE_PLACEHOLDER · pendiente: D1.1 Z de PR en el inspector, D1.2 k_ij, D1.3 caso publicado, D1.4 datos de ejemplos, D1.5 constantes faltantes.

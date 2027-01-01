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
- 2026-12-24 · A3.1 · PR #169 · Trampa de vapor (`Steam trap`): descarga
  revaporizada con la h del solver (Σṁh a 1e-12), vapor retenido y fallada
  abierta con Napier (C = 0,60 del DOE, diámetro supuesto); título frente
  a IF97 puro 0,068 % de h_fg; 20 tests; gates 64/64, 8 `warning` ·
  pendiente: verificar la página del DOE contra el PDF, decidir si la fuga
  tira vapor del cabezal (§8).
- 2026-12-24 · A3.2 · PR #177 (apilado sobre #169) · Tanque flash de
  revaporizado (`Flash tank — condensate`): fracción de flash por balance
  de entalpía con la h del solver, vapor y condensado saturados IF97;
  13,345 % frente a 13,399 % de IF97 puro (7 bar g → atm); 17 tests; suite
  2250 passed, gates 64/64, 8 `warning` · pendiente: cotejar un ejemplo
  publicado de revaporizado (DOE o fabricante) con página.
- 2026-12-24 · A3.4 (estación reductora) · PR #168 · PRV («Valve — pressure
  reducing», PCV) isoentálpica con IF97 (10 → 4 bar a: 160,874 °C, igual a
  IF97) y aviso «PRV sin PSV aguas abajo»; desobrecalentador («Attemperator —
  spray», DSH) por balance de entalpía, reproduce Spirax 15.1 (1 208,6 frente
  a 1 208 kg/h); 20 tests nuevos; gates 64/64 con los mismos 8 `warning` ·
  pendiente: página del ejemplo de Spirax sin verificar (red bloqueada),
  costos supuestos, resto de A6.
- 2026-12-24 · A3.3 (desaireador) · PR #175 (apilado sobre #168) ·
  «Deaerator — tray» (DA): BFW saturado a la P del tanque, vapor por balance
  de entalpía (límite IF97: 1 061,3 frente a 1 062,0 kg/h), venteo como
  fracción declarada; avisa sobra y falta de vapor; el vapor calculado sube
  por la PRV que lo alimenta; 10 tests nuevos; gates 64/64 con los mismos 8
  `warning` · pendiente: ejemplo publicado con página (DOE #18 o Spirax,
  red bloqueada), valor de venteo con fuente, costo supuesto.
- 2026-12-24 · A3.5 · PR #182 (apilado sobre #177) · Recuperación de purga
  componiendo caldera + tanque flash + placas; purga nueva en la caldera
  (`boiler_blowdown.py`, fracción declarada o por TDS, saturada IF97);
  15 tests; suite 2265 passed, gates 64/64, 64/64, 41/41 e IF97 en verde ·
  pendiente: cotejar el ejemplo del DOE Tip Sheet #10 con página.
- 2026-12-24 · A3.6 · PR #184 (apilado sobre #182) · Economizador
  («Heat exch. — economizer», E): agua por (h, P) con la h del solver,
  avisos de rocío ácido declarado, extremo frío y ebullición; 14 tests;
  suite 2311 passed, gates 64/64, 64/64, 41/41 e IF97 en verde ·
  pendiente: ejemplo del DOE Tip Sheet #3 con página, costo supuesto.
- 2026-12-24 · D4 Centrífuga · PR #167 · `centrifuge` usa `limestone` en vez de `'calcium carbonate'` (único nombre sin resolver de los 64 ejemplos) y pasa a `ok`; golden movido solo en `centrifuge` (status, hash de composición, canario de energía); barrido 64/64 con 7 `warning`; suite 2216 passed, 3 skipped, salida 0 · pendiente: D4.1 humedad de torta con fuente, D4.2 rótulo de fase de la torta, D4.3 inspector de corrientes.
- 2026-12-24 · D2 Compresor axial · PR #179 · ejemplo nuevo `axial_compressor` (Saravanamuttoo et al., cap. 5: 20 kg/s, r = 4,15, η∞ = 0,90) que sale `ok` con T de salida 450,5 K contra 452,5 K; el axial ya no se parte en etapas interenfriadas (antes inventaba 1,5 MW de interenfriado); ningún golden existente se movió; barrido 65/65 con 7 `warning`; suite 2220 passed, 3 skipped, salida 0 · pendiente: D2.1 Cp de gas del argón, D2.2 costo fuera del rango de Turton.
- 2026-12-24 · A6.1 Área de orificio de la PSV (API 520-I, vapor) · PR #180 ·
  `safety_valve.psv_sizing` + orificio API 526 en el inspector; Ejemplo 4
  de API 520-I 7.ª ed. reproducido (1 099 frente a 1 103 mm², orificio K) e
  igual a fluids 1.3.1 en la tabla K_SH 10.ª ed.; ningún golden cambia ·
  pendiente: A6.2 (validador del lazo) espera a A4; leer API 520-I o un
  manual de fabricante con página (§8).
- 2026-12-24 · A2.5 · PR #171 · el inspector muestra ρ y Cp por IF97 y μ por
  IAPWS R12-08 (Tabla 4: 11/11; iapws ≤ 1e-9) para agua pura de una fase,
  cada fila con su fuente; mezclas sin cambio, ningún golden movido ·
  pendiente: conductividad R15-11, A2.3 y decidir si la hidráulica usa IF97
  (sección 8).
- 2026-12-24 · D3.4 · PR #166 · rama `claude/zealous-johnson-qqt4r9-d3-4-informe` · el informe del solver cuenta y lista `consistency_warnings` y `hx_warnings` (contador = avisos listados; `glass` 0→2, `talara` 0→2) y `model_scope` dice «cracking» solo en FCC/coquizador; goldens sin cambio, suite 2219 passed, gates 64/64 con 8 warning · pendiente: fondo claro del cuerpo del diálogo en oscuro (Frente B).
- 2026-12-24 · Decisiones de Karma (0.3 y A3.8) · PR #176 · 0.3 queda aplazada
  por Karma (rama por defecto sin cambiar, «hay que dejarlo») y ya no figura
  como pendiente suya. «Ojos de seguridad» = mirillas, confirmado («creo que
  sí se refiere a las mirillas»): el inspector de la mirilla deja de mostrar
  la advertencia de suposición (capturas `a3_8_confirmada_{antes,despues}_*`).
- 2026-12-24 · CI: plazo de la suite completa · PR #190 · el push a `main` de
  3ce6e0d (merge de #184) falló con exit 124: el `timeout 15m` externo cortó
  la suite al 94 % (`test_t30_passthrough_composition`), sin ningún test
  fallado. La suite pasó de 2135 pruebas (15-12) a ~2370 y el CI de #184 ya
  rozaba el límite (~14,7 min el job). Plazo de la suite 15 → 25 min y del job
  25 → 40 min; el plazo externo se conserva para atrapar cuelgues de Qt.
- 2026-12-24 · D3.3 Cp con fuente para `quicklime` y `sodium_oleate` · PR #170 ·
  CaO con el Shomate de NIST (298 a 3200 K), oleato estimado por Laštovka y
  otros (2008) con incertidumbre declarada; fuera de rango, Cp del límite y
  aviso; `cement` pasa a `ok` y `soap` sigue en `warning` por decisión de
  Karma, con un aviso de Cp estimado que sale de la marca `data_quality`
  del dato (quedan 7 `warning`), golden solo de esas dos claves ·
  pendiente: Karma decide si `limestone` y `soap` avisan (D3.5).
- 2026-12-24 · D1 Entalpía residual · PR #183 · el vapor de mezclas suma H^R de Peng-Robinson a toda presión (Karma pidió quitar la rampa 5–10 bar; agua pura sigue por IF97) y el compresor usa S^R y H^R; verificado con la identidad de ln φ y CoolProp PR (≤ 1,4e-4) y con pasos de ±0,1 bar en 5 y 10 bar (W = v·Δp ± 0,1 %); 33 goldens movidos (15 nuevos a 1–5 bar, ≤ 0,9 % del duty por bloque; la torre de enfriamiento suma la residual del aire para seguir cerrando), `haber_rec` pasa a `warning` por el Joule-Thomson de la purga, 8 avisos `[W-EOS-RESIDUAL]` nuevos sin cambio de estado; barrido 65/65 con 8 `warning`; suite 2313 passed, 3 skipped, salida 0 · pendiente: D1.1 Z de PR en el inspector, D1.2 k_ij, D1.3 caso publicado, D1.4 datos de ejemplos, D1.5 constantes faltantes.
- 2026-12-24 · D4.3 Inspector: M, ρ y Cp con la fuente del solver · PR #186 ·
  S-slurry de `centrifuge` pasa de M = 18,02 a 20,54 g/mol y de Cp 3,555 a
  3,681 kJ/(kg·K) (el del solver); ρ y μ, sin dato para la caliza, salen
  «parcial» diciendo qué falta (15 % en masa). Corriente sin faltantes,
  idéntica. Pendiente para Karma (§8): el solver usa M = 1 g/mol y la
  hidráulica 800 kg/m³ supuestos para especies sin dato.
- 2026-12-24 · D3.2 (detector) · PR #187 · el auditor marca fase imposible (`phase_saturation`, `info`): líquido bajo p_burbuja o vapor sobre p_rocío con Antoine en rango o Peng-Robinson y margen 5 %; 34 corrientes en 15 ejemplos (`feed_effluent` tolueno 250 °C: 16,8 frente a 5,0 bar), 28 coinciden con `_infer_phase_from_TP` y ninguna lo contradice; ningún ejemplo, estado ni golden cambió · pendiente: Karma decide `warning` o `info` y cómo corregir los ejemplos (sección 8).
- 2026-12-24 · Propuesta rocío del economizador (A3.6, §8) · PR #188 · rama `claude/zealous-johnson-qqt4r9-econ-rocio` · el límite del extremo frío sale del combustible declarado (gas natural: rocío del agua IF97, 57,7 °C en el gas tipo; fuel oil/carbón con S: Verhoff-Banchero, 144–155 °C, sin página verificada; sin declarar: 120 °C con aviso de supuesto); ningún ejemplo usa economizador, goldens sin cambio; suite 2382 passed, 3 skipped, salida 0; gates 65/65 · pendiente: decisión de Karma y verificar Verhoff-Banchero con página.
- 2026-12-24 · A2.6 Calderas y servicios de vapor con IF97 · PR #189 · 10
  sitios con latente o T fija medidos y reemplazados por IF97 a la P declarada
  del servicio (h del solver): consumo de vapor LP +5,43 %, MP +0,64 %, HP
  −0,63 %; WHB HP −1,18 %; caldera de boiler_ft S −9,19 %; E-DESAL de talara
  −16,6 % de área (vapor a T_sat). 3 ISBL movidos, ningún estado cambia; 17
  pruebas nuevas contra IF97 puro. Queda: BFW saturado como supuesto de los
  WHB, η 0,95/0,85 sin fuente, la caldera cobrada como consumidora de su
  propio vapor (economía).
- 2026-12-24 · Propuesta trampa fallada que saca vapor del cabezal (A3.1, §8) · PR #191 · rama `claude/zealous-johnson-qqt4r9-trampa-cabezal` · con entrada de vapor libre, la fuga de Napier es una demanda que se propaga aguas arriba por pasos 1-1 hasta el cabezal (o se descuenta del usuario si el vapor del cabezal está fijado); masa y energía cierran a 1e-9/1e-12; ningún ejemplo tiene trampas, goldens sin cambio; suite 2378 passed, 3 skipped, salida 0; gates 65/65 · pendiente: decisión de Karma, entradas de dos fases y trampas tras un usuario.
- 2026-12-24 · A4 Lazo de vapor lácteo · PR #193 · ejemplo nuevo `lazo_vapor_lacteo` (caldera con purga y economizador, HP/MP/LP con PRV y DSH, E-107/E-102/E-101/E-104 de `leche_gloria`, trampas + mirillas, flash a LP, desaireador, 4 PSV) que sale `ok` sin advertencias; makeup 35,450 kg/h = purga 7,015 + venteos 3,025 + no retornado 25,409; tres ajustes del solver con test (mirilla bifásica, re-reparto de splitter activo, lazo de vapor exento de Wegstein); ningún golden existente se movió; barrido 66/66 con 7 `warning` · pendiente: evaporadores sin puertos de vapor, controles de presión y nivel declarados como caudales, costos en el mínimo de Turton (§8).
- 2026-12-24 · C6 (comparación ejecutada contra otro simulador) · PR #172 ·
  OpenModelica 1.28.0-dev.beta.2 instalado por apt; modelos Modelica propios
  de 3 redes v1 y 2 intercambiadores; IDA y DASSL contra BDF: máx. 3,7e-5 K
  nominal (umbral 1e-4 K) y 1,2e-7 K estricto (umbral 1e-6 K); control +1 %
  detectado en los 5 (criterio original ×10 con `met: false` en EnergyPlus);
  sin omc el script informa «omitido» · pendiente: v2/v3, gravedad, reactor,
  ejemplo MSL con componentes y trabajo de CI con omc.
- 2026-12-24 · C3 (C3b adaptador del lienzo + C3c editor v3) · PR #173 · rama
  `claude/zen-pasteur-83xy9y-c3` · `dynamic_pfd_network.py` traduce el lienzo
  resuelto a `dynamic-network/v3` con procedencia por valor; `hydraulic`,
  `pasteurizer` y un caso tolueno/agua arrancan en estacionario (deriva 0 K) y
  un escalón coincide con una exponencial matricial (≤ 3,3e-6 K); 10/10
  rechazos con motivo. El editor de redes abre, edita y simula v3 e importa el
  lienzo mostrando los supuestos; capturas `docs/capturas/C3_*` · pendiente:
  intercambiador de dos corrientes como componente distribuido (hoy agrupado).
- 2026-12-24 · C2 (avance) · PR #174 · intercambiador de dos corrientes con
  pared dominante contra su solución continua por Laplace (Talbot/Euler):
  3 casos (contracorriente equilibrado y desequilibrado con escalón frío,
  cocorriente), orden L1 0,994–0,996 con N = 16–128, Richardson 64/128
  ≤ 1,8e-5, BDF/Radau y expm ≤ 3e-6 K, energía 5e-15; gate 16/16, salida 0;
  `dynamic_heat_exchanger.py` sin cambios · pendiente: es `analytical_limit`
  (parámetros propios); para cerrar C2 hay que cotejar Romie 1984 u otra
  fuente con la misma formulación y comparar con sus valores tabulados.
- 2026-12-24 · C5a (presiones nodales) · PR #178 · `dynamic-pressure-network/v1`:
  cargas de unión y caudales algebraicos (gradiente global), tanques con gas
  fijo o colchón cerrado, bombas con curva y retención, válvulas Kv,
  diagnóstico sub/sobredeterminado; gate 10/10 (vaciado presurizado 7e-12,
  Hardy Cross 2e-14, `solve_circuit` 6e-16, Kron + `expm` 7e-10, cociente de
  linealización 4,0; desbalance de uniones ≤ 2e-19 m³/s); hallazgo: la
  jacobiana por diferencias con arranque en caliente rompía la conservación
  (1,4 % con BDF rtol 1e-6), corregido con memoria por nivel · pendiente:
  cambio de fase (C5b), red mallada publicada, inercia del fluido.
- 2026-12-24 · C5b (cambio de fase) · PR #181 · `dynamic-phase-vessel/v1`:
  recipiente rígido de agua en equilibrio líquido-vapor con IF97, estados
  (M, U), eventos de fase explícitos (secado, desaparición/aparición de vapor,
  condensación); gate 9/9 (tiempos de frontera cerrados 9e-16, venteo
  adiabático contra integración en T 6,7e-9 con flash 86,5 % del vapor
  venteado, domo de Åström y Bell en (V_w, p) 1,5e-10, conservación ≤ 1e-15);
  Gibbs y Clapeyron miden la consistencia interna de IF97 (5e-6, 1,4e-4), que
  el modelo no usa · pendiente: acoplar el recipiente a la red de presiones,
  cotejar Åström y Bell con la fuente, «swell», región 3.
- 2026-12-24 · C5c (recipiente bifásico en la red de presiones) · PR #185 ·
  `dynamic-pressure-network/v2` (`dynamic_phase_network.py`): recipientes de
  C5b como referencias de presión con puertos de domo (vapor) y fondo
  (líquido), leyes de v1 por unidad de peso del fluido donante, índice 1 con
  punto fijo de densidades aguas arriba; gate 8/8 (venteo por tubería 2,4e-10
  y por válvula Kv 6,4e-11 contra cuadratura, recipiente aislado 1,4e-10,
  estacionario de domo con bomba 2e-14, tanque flash con leyes recalculadas
  1,4e-14, conservación ≤ 9e-16); v1 de la red y del recipiente sin cambios;
  C5 cerrado · pendiente: lazo de vapor (A9), flujo crítico del vapor, flash
  en las líneas, cotejo de Åström y Bell, «swell», región 3.
- 2026-12-24 · Cobro de vapor de calderas · PR #194 · rama `claude/zealous-johnson-qqt4r9-cobro-vapor` · a las calderas ya no se les cobra el vapor que generan (boiler_ft paga fuel gas: CUT 1,01 → 0,54 M USD/año; rankine, industrial F-301 y nuclear GV-101 sin cobro de vapor, su calor ya va en opex_extras); goldens sin cambio · pendiente (Karma): hornos de proceso cobrados con vapor, torre de `cooling`, HI sobre combustible.
- 2026-12-24 · Masa molar y densidad de sólidos (§8, propuesta) · PR #195 · rama `claude/zealous-johnson-qqt4r9-masa-molar` · M por una sola cadena (thermo_db → components.py → aviso [W-PROP], nunca M = 1) y ρ de sólidos desde `data/condensed_density.json` con fuente, o con aviso si no hay dato; `leche_gloria` pasa de ok a warning (S-mid a +0,10 K de la saturación), cyclone ISBL −0,011 %, sum_duty de 8 ejemplos; sin dato de ρ queda el supuesto 800 kg/m³, ahora con aviso (crudo de talara) · pendiente para Karma: ρ del crudo de talara, eximición de saturación (másica) frente a inferencia (molar), M media aritmética con fracciones másicas, verificar las páginas de las fuentes (`docs/MASA_MOLAR_SOLIDOS.md`).
- 2026-12-25 · D3.2 Fase imposible: corrección de ejemplos y detector en `warning` · PR #197 · rama `claude/zealous-johnson-qqt4r9-d3-2-ejemplos` · con aprobación de Karma: presión (`feed_effluent` P-101 a 21 bar, `hen` a 41 bar), fase o presión de columna (`hda` S-2 líquido y T-101 a 1 atm; `hda_full` S-9 vapor y tope de T-102 a 1 atm) y bifásicas con reparto que satura el vapor según IF97 (`reformer_whb`, `talara`, `quimpac`, `hno3` A11); `phase_saturation` pasa a `warning` sin tocar el margen del 5 %; 9 goldens movidos y 5 solo de estado; barrido 66/66 con 13 `warning` · pendiente: separadores con gas sobresaturado y vapor bajo saturación (D3.6: `haber_rec`, `industrial`, `hno3` A9b, `smr_eq`, `boiler_ft`) y T calculadas por el solver (D3.7: `sidedraw`, `nested_recycle`, `double_effect`).
- 2026-12-25 · A4 Evaporadores en el lazo lácteo · PR #196 · rama `claude/zealous-johnson-qqt4r9-a4-evaporador` · `Evaporator — vertical` suma `steam_in`/`cond_out`; con ellos su vapor sale por entalpía (IF97 para el vapor) como en los intercambiadores, sin ellos queda igual; EV-101 y EV-102 entran a `lazo_vapor_lacteo` con trampa y mirilla, el ramal pasivo SP-105 toma la suma de sus demandas; caldera 812,3 kg/h = 7 116 t/año frente a las 15 000 declaradas (antes 1 168), makeup 223,98 kg/h; solo se movió ese golden; suite 2477 passed, 3 skipped, salida 0; gates 66/66 · pendiente: doble efecto, conciliar las 15 000 t/año, makeup automático (otro PR).
- 2026-12-25 · A4.1 Makeup y alimentación automáticos · PR #198 · rama `claude/zealous-johnson-qqt4r9-a4-makeup-auto` · la alimentación de la caldera sale de la demanda de vapor aguas abajo (`steam_station.steam_demand`) y el makeup del balance del desaireador (control de nivel, `deaerator.solve_auto_makeup`); los caudales fijados por el usuario se respetan; `lazo_vapor_lacteo` ya no declara S-211 ni S-217 y da lo mismo (< 3e-7 kg/h); E-102 × 1,5 sigue `ok` (makeup 36,320, alimentación 143,988 kg/h, agua cerrada a 1e-10) sin re-correr el script; inspector con tarjeta «Makeup»; solo se movió el golden del lazo (duty de bombas < 3e-4 kW); suite 2478 passed, 3 skipped, salida 0; gates 66/66 · pendiente: duty de bombas fijado antes del lazo térmico (P-101 0,080 contra 0,068 kW), caudal de humos declarado.
- 2026-12-25 · A5.1 Indicadores y comparador de ahorro de vapor · PR #218 · rama `claude/zealous-johnson-qqt4r9-a5-ahorro` · `steam_savings.py` + `tools/a5_ahorro_vapor.py`: η de caldera, retorno, makeup, flash y costo del vapor (lácteo en `main` con evaporadores: 94,23 %, 75,2 %, 6,83 kg/h recuperados, 15,35 USD/t); seis medidas aplicadas a copias del flowsheet y re-resueltas con el lazo cerrado (flash 0,96 %, retorno 95 % 2,2 %, trampa 1/16 in 0,99 %, economizador 4,2 %, purga 1,4 %, aislamiento por correlación 3,3 % del combustible); `propagate_demand_upstream` cruza un intercambiador; goldens sin cambio; 38 pruebas, también sobre el lazo sin evaporadores · pendiente: panel A5.2, fuentes DOE con página, retorno al 100 % (divisor con salida en cero a 25 °C).
- 2026-12-25 · C7a (revisión independiente del transitorio, parte 1) · PR #210 ·
  rama `claude/zen-pasteur-83xy9y-c7a` · 11 módulos leídos (redes v1/v2/v3,
  intercambiador y sus referencias, piloto en red, adaptador del lienzo, tanque,
  lazo térmico, hidráulica): 4 hallazgos reproducidos y arreglados, cada uno con
  su test (`docs/REVISION_TRANSITORIO_C7.md`). H1: con UA al ambiente el
  adaptador del lienzo no arrancaba en el estacionario (0,0151 K/s); H2:
  opciones sin validar; H3: balance por bloque y no por inventario; H4:
  `tracking_time_s` ignorado sin declarar en v3. Los núcleos de red,
  intercambiador, tanque e hidráulica, sin hallazgos; 4 puntos no confirmados ·
  gates y goldens sin cambios · pendiente: C7b.
- 2026-12-25 · B9 Auditoría UI 4 (documento) · PR #245 (une #204 y #207) ·
  `docs/AUDITORIA_UI_4.md`: 64 hallazgos quedan en 46, todos vigentes en `main`;
  46 fragmentos corridos desde el documento; diez contradicciones medidas de
  nuevo; los siete críticos, probados con sus PR (#236 a #242) uno por uno · pendiente:
  probar esos PR juntos, ver dos hallazgos en un escritorio real y que Karma
  elija entre las 13 tareas propuestas.
- 2026-12-25 · D5 Auditoría de los 66 ejemplos (documento) · PR #244 (une #206
  y #208) · `docs/auditoria_ejemplos_2026-12/`: 295 hallazgos quedan en 167 y 89
  dudas en 73; cada caso corrido en `main` y con los PR abiertos encima (18 se
  corrigen y 16 en parte); 314 fragmentos corridos desde los documentos finales;
  ningún código ni ejemplo cambió · pendiente: Karma decide qué pasa a tareas;
  #234 deja sin cobrar el rehervidor de `dist_eth_az`; tabla A.2 de Turton.
- 2026-12-25 · A7 (candidatos, sin cargar el catálogo) · PR #243 (une #200 y
  #202) · `docs/A7_CANDIDATOS_VAPOR.md`: 22 fichas con los PDF bajados de nuevo,
  SHA-256 y cada cifra cotejada con su página; siete diferencias entre los dos
  PR resueltas; GEA queda en reserva (su sitio responde 403) · pendiente: las
  ocho decisiones de §7 y un PDF de economizador de condensación.
- 2026-12-25 · D1.3 Caso publicado de entalpía residual · PR #235 (une #201 y
  #203) · `eos.py` reproduce el oxígeno con PR de Sandler y Furst, Table 6.4-4,
  y el n-butano de Smith-Van Ness-Abbott, Table 13.7, por fuente secundaria
  (−0,07 %); frente a NIST WebBook, 10 % de H^R en 4 de 9 fluidos y 0,10·RT en
  los 9 (es error del modelo, no reproducción); los nueve estados se bajaron de
  nuevo y coinciden; `eos.py` sin cambio · pendiente: cotejar la Table 13.7 con
  el libro (página) y Goodwin NBSIR 79-1621 (host bloqueado).
- 2026-12-25 · C1b (diálogo Qt de calibración con v3) · PR #209 · rama
  `claude/zen-pasteur-83xy9y-c1b` · el piloto ya no bloquea «Calibrar con
  ensayos…» con el circuito cerrado y el diálogo carga, ajusta y exporta
  estudios `dynamic-tank/v3` (demostración v3, alcance del circuito, etiquetas
  en español, 7 rechazos propios de v3 explicados con el detalle original);
  ajuste real de la demostración en el hilo del diálogo: 40,12 W/K y 0,9015
  (verdad sintética 40 W/K y 0,90); `gate_dynamic_calibration.py` idéntico;
  capturas `docs/capturas/C1b_*` · pendiente: nada propio de C1b; los datos
  siguen siendo sintéticos (caso límite analítico, sin validación experimental).
- 2026-12-25 · C6b (comparación contra OpenModelica ampliada) · PR #211 ·
  presiones nodales v1 (dos tanques; planta con bomba, válvulas, gas cerrado
  y eventos), reactor (Seborg, lote adiabático, ciclo límite), gravedad
  (cuádruple tanque, mezcla) y recipiente bifásico con IF97 de la MSL 4.1.0
  (instalada desde la caché apt `omlibrary`); nueve casos pasan con IDA y
  DASSL; cinco criterios revisados con el original en `met: false`; hallazgo:
  `h_g` de la MSL no reproduce la tabla 15 de IF97 en la octava cifra (cotejo
  pendiente). Evidencia `outputs/comparacion_openmodelica_c6b.json`.
- 2026-12-25 · C7b (revisión del código transitorio, parte 2) · PR #213 · rama
  `claude/zen-pasteur-83xy9y-c7b` · Cuatro hallazgos reproducidos con prueba que
  falla en la base y arreglados: bomba parada contada como ley de carga (caso
  aceptado que perdía 1e-3 m³/s), isla sin referencia con tuberías en q = 0
  (auditoría de energía 2,4e-2 → 5e-16), signo de `energy_flow_W` bajo
  273,15 K y entradas de `steady_states` del reactor sin validar. Gates de
  presiones, red bifásica y reactor sin cambios numéricos · pendiente: dos
  puntos no confirmados (`docs/REVISION_TRANSITORIO_C7.md`).
- 2026-12-25 · C4b (red de reacciones y camisa dinámica) · PR #214 ·
  `dynamic-reactor/v2` (`dynamic_reactor_v2.py`): N especies con fórmula, R
  reacciones con ν, órdenes, Arrhenius y ΔH propios, camisa prescrita o con
  inventario; v1 y su gate sin cambios; gate 8/8, salida 0 (v1 a 2,9e-10 K;
  camisa despreciable → v1 con UA_eff con cocientes 2,00 y Richardson
  5,9e-6 K; elementos ≤ 9e-15; Bateman 4e-10; Van de Vusse de Klatt y Engell
  a 0,009 K del nominal publicado; expm 4,00; BDF/Radau 1,1e-7 K); un
  criterio revisado con `met: false` · pendiente: cotejar Klatt y Engell,
  CLI/lienzo para v2, gas, equilibrio químico.
- 2026-12-25 · C5d (vapor compresible por válvulas) · PR #215 · válvulas de la
  red v2 con `compressible: true` y `xT`: factor de expansión Y y flujo
  crítico de IEC 60534-2-1 con γ = cp/cv de IF97 o declarada; por omisión el
  gate de C5c da el mismo JSON; gate nuevo 9/9 (ejemplo de la norma transcrito
  de memoria, K_v 62,700 frente a 62,7, cotejo pendiente; x → 0 a 5e-15 de Y;
  crítico idéntico con dos p₂; γ 6e-9 contra cp/cv por otra identidad; venteo
  crítico→subcrítico contra cuadratura 2,2e-9; BDF 1,5e-7, Radau 7,1e-9;
  conservación ≤ 7,8e-16) · pendiente: cotejar el ejemplo con la norma, F_P,
  F_R, Fanno en tuberías; cp/cv del vapor saturado de alta presión es grande
  (1,8 a 6 MPa) frente al exponente isentrópico: A9 decidirá qué γ declarar.
- 2026-12-25 · C3d (intercambiador de dos corrientes distribuido) · PR #217 · rama
  `claude/zen-pasteur-83xy9y-c3d` · el adaptador del lienzo traduce los
  intercambiadores tube/shell a `dynamic-heat-exchanger/v1` (20 celdas,
  contracorriente salvo indicación, área S del bloque) con UA ajustado para que
  el estacionario de las celdas dé las temperaturas del PFD; arranca en reposo
  (dT/dt ≤ 2,2e-13 K/s, deriva ≤ 6,3e-13 K); UA ajustado/UA ε-NTU − 1 = 6,5 % →
  0,38 % de 8 a 128 celdas (orden 1,00); escalón frente a exponencial matricial
  ≤ 5,8e-6 K (BDF), 3,2e-7 K (Radau); agrupado con `exchanger_model="lumped"`;
  atol 1e-4 con distribuidos (con 1e-9 el libro externo en reposo daba pasos de
  centésimas de segundo); capturas `docs/capturas/C3d_*` · pendiente: el bloque
  del lienzo no guarda disposición ni coeficientes de película; pasos múltiples
  y mezcla transversal fuera.
- 2026-12-25 · B14 Coma decimal en los inspectores · PR #236 · rama `claude/keen-keller-9sos5i-ui-coma` · los dos `_parse_num` leen con `flowsheet_units.normalizar_numero`: «1,5» es 1,5 y no 15; prueba `tests/test_ui4_coma_decimal.py` (falla en `main`, pasa aquí)
- 2026-12-25 · D11 OPEX doble (auditoría 3, hallazgo 5) · PR #234 · rama `claude/zealous-johnson-qqt4r9-opex-doble` · un extra de servicios se omite solo si declara `"utility"` y `"consumidor"` y el solver cobra ese servicio a ese bloque (aviso `opex_overlap`, warning); si no, o por nombre, se cobra con `info`; `"complementa_duties"` marca lo no dibujado; 8 ejemplos dejan de declarar el extra repetido, comprobado bloque por bloque (CUT de `ethylene_crk` 53 145 → 9 945, `urea` 67 670 → 29 270, `dist_eth_az` 78 850 → 25 458 USD/año; también `ethane_pfr`, `glass`, `nuclear`, `rankine` (tras entrar #194), `hno3`); corregido en el mismo PR: el vapor del rehervidor de T-101 de `dist_eth_az` se había quitado y el solver no cobra la torre, así que volvió con `complementa_duties` y una prueba, y por decisión de Karma (2026-12-27) baja de 5 000 a 884 t/año de vapor MP (52,91 kW × 8 760 h, Δh IF97 1 987,3 kJ/kg, η 0,95; −49 392 USD/año); ningún estado ni golden cambia; tabla en `docs/D11_OPEX_DOBLE.md` · pendiente para Karma (D11.1, §8): `talara`, `leche_gloria`, `desal`, `cement`; anotados sin arreglar: enfriadores de aire que cobran agua y un «kettle reboiler» con duty negativo en `dist_eth_az`.
- 2026-12-26 · Roadmap: D14 a D34 · PR #246 · 140 hallazgos de la auditoría de los
  ejemplos (D5) agrupados en 21 tareas; detalle en
  `docs/D14_D34_TAREAS_EJEMPLOS.md` · pendiente: Karma decide el año base de
  los precios (D26), el factor 0,40 (D27) y los tamaños fijados (D28).
- 2026-12-26 · D16 Electricidad de máquinas · PR #249 · el duty de las máquinas de
  gas ya es eléctrico y se cobra tal cual (`duty_ya_es_electrico`); 27 ejemplos
  cambian, ningún veredicto ni valor de referencia; nueve pruebas que fallan en
  `main` · pendiente: potencia del agitador (D16.1); el 0,85 de las bombas no
  tiene fuente.
- 2026-12-25 · B15 Deshacer la edición de un bloque · PR #237 · rama `claude/keen-keller-9sos5i-ui-deshacer` · el estado previo se toma antes de escribir en el bloque; Ctrl+Z ya no borra el diagrama; prueba `tests/test_ui4_deshacer_bloque.py` (falla en `main`, pasa aquí)
- 2026-12-25 · B16 Lo escrito sobrevive al cambio de sección · PR #238 · rama `claude/keen-keller-9sos5i-ui-secciones` · el inspector de bloque guarda lo escrito como pendiente, sin tocar el modelo, hasta «Guardar»; prueba `tests/test_ui4_cambio_de_seccion.py` (falla en `main`, pasa aquí)
- 2026-12-25 · B17 Preguntar antes de perder cambios · PR #239 · rama `claude/keen-keller-9sos5i-ui-cerrar` · cerrar la ventana o abrir otro archivo con cambios sin guardar ofrece Guardar / Descartar / Cancelar; prueba `tests/test_ui4_cerrar_sin_guardar.py` (falla en `main`, pasa aquí)
- 2026-12-25 · B18 Campo de caudal en las corrientes · PR #240 · rama `claude/keen-keller-9sos5i-ui-caudal` · campo «Caudal másico» en Termodinámica, en la unidad activa; escribirlo fija el caudal y «auto» lo libera; prueba `tests/test_ui4_campo_caudal.py` (falla en `main`, pasa aquí)
- 2026-12-27 · C3e (tolerancia absoluta por estado y motivo de falla en el gate del
  adaptador) · PR #255 · rama `claude/zen-pasteur-83xy9y-c3e` · el atol 1e-4
  del #217 tapaba que el núcleo de redes integraba sus seis libros de auditoría
  (parten de 0) con el mismo atol escalar que los inventarios; en un estacionario
  la tasa del libro de energía es ruido de redondeo y gobernaba el paso. Medido
  en la red sintética del lienzo (20 celdas, 464 s) con atol 1e-9: BDF 126 832
  evaluaciones, Radau `evaluation_budget_exceeded` a 200 001. Ahora cada libro
  integra a max(atol, rtol × escala inicial), 100 veces más fino que lo que la
  auditoría exige; el adaptador vuelve a atol 1e-9 sin supuesto extra: BDF 502,
  Radau 1 434 evaluaciones; gate del adaptador 42 s → 9 s. Los 19 gates del
  índice salen con código 0; 14 dan JSON idéntico a main y 5 cambian
  (`network`, `network_components`, `network_multifluid`, `pilot_network`,
  `pfd_network`): el mayor aumento es el error de pared de `pilot_network`
  frente al tanque de referencia, 2,5e-6 → 1,5e-5 K (tolerancia 2e-4 K), porque
  los libros finos ya no aprietan el paso de los inventarios. El gate
  `gate_dynamic_pfd_network.py` guarda `solver` (status, stop_reason, tiempo
  alcanzado, evaluaciones, diagnóstico) por corrida, una lista `failures` por
  check y en el informe, y la imprime en stderr. El `error` de
  `synthetic_two_fluid/closure` en el CI del #237 (run 51878384585) no se
  reprodujo: ok con main y con esta rama, en Python 3.13/scipy 1.18.1 y en
  Python 3.11/scipy 1.17.1/numpy 2.4.6 (las del CI); la causa sigue sin
  confirmar, y si vuelve el gate dirá cuál fue.
- 2026-12-25 · D13 Hornos a combustible, servicio factible e interenfriadores · PR #232 · rama `claude/zealous-johnson-qqt4r9-hornos-combustible` · todo horno de fuego directo paga fuel gas en vez de vapor (bypass, feed_effluent, haber_rec, hen, talara; talara 9,80 → 8,14 M USD/año de servicios), sin doble cobro en cement (ethane_pfr, ethylene_crk y glass: gana D11 #234, que quita su fila de `opex_extras`), y la torre CT-101 de `cooling` ya no paga su propia agua; goldens sin cambio; además el servicio se elige por factibilidad (vapor con T_sat sobre la salida, CW solo sobre su suministro; hno3 E-501 pasa a fuel gas, leche a 4 °C a refrigeración), un cruce con el servicio se avisa en vez de dimensionarse con ΔT_lm = 40 K, y los interenfriadores de compresores se cobran y costean (ISBL de 16 ejemplos en el golden, methanol 5,21 → 6,00 M USD) · pendiente (Karma): HI ×0,40 sobre el combustible, fila de combustible de cement, η de horno, costo de la torre sola, acercamientos mínimos, cobro partido CW/refrigeración, agua helada, T de interenfriamiento.
- 2026-12-25 · B19 Editar alimentaciones y productos · PR #241 · rama `claude/keen-keller-9sos5i-ui-alimentaciones` · un extremo `<= 0` es frontera y no se valida como conexión, igual que en el solver; prueba `tests/test_ui4_alimentaciones.py` (falla en `main`, pasa aquí)
- 2026-12-26 · Roadmap: D14 a D34 · PR #246 · 140 hallazgos de la auditoría de los
  ejemplos (D5) agrupados en 21 tareas; detalle en
  `docs/D14_D34_TAREAS_EJEMPLOS.md` · pendiente: Karma decide el año base de
  los precios (D26), el factor 0,40 (D27) y los tamaños fijados (D28).
- 2026-12-26 · D14 Datos mal escritos en los ejemplos · PR #247 · ocho datos con
  fuente en `docs/D14_DATOS_EJEMPLOS.md`; nueve pruebas que fallan en `main`;
  gates en verde, se mueve el ISBL de `industrial` en `_golden.json` ·
  pendiente: el VIABLE de `industrial` depende del metanol a 1 100 USD/t (D26).
- 2026-12-26 · D15 Consumibles al costo · PR #248 · una sola función clasifica
  el OPEX en `simulate` y en el Excel; 2,62 M USD/año en 26 ejemplos, ningún
  veredicto cambia; `hno3` y `water_treat` con su fila corregida; seis pruebas
  que fallan en `main`; gates en verde · pendiente: las cantidades y precios de
  los otros consumibles no se verificaron.
- 2026-12-26 · D17 Válvulas isentálpicas · PR #251 · seis T de salida liberadas,
  duty 0 en toda válvula y aviso `[W-VALVULA]`; cinco ejemplos y sus valores de
  referencia cambian; ocho pruebas que fallan en `main` · pendiente: el VIABLE
  de `gas_sweet` es engañoso hasta D19 (17 473 kW de T-102 sin cobrar).
- 2026-12-26 · D18 Constante de equilibrio con ΔCp · PR #250 · K(T) integra ΔCp
  con los Cp de gas de `thermo_db`; cinco ejemplos y sus valores de referencia
  cambian, ningún veredicto; 99 pruebas, 91 fallan en `main` · pendiente:
  D18.1, D18.2, el Cp de SO₃, Cl₂ y HCl, y regenerar el ISBL de `industrial`
  al unir con D14.
- 2026-12-27 · D16.1 Agitador de `agitated_blend` · PR #252 · 1,19 kW fijados en
  el ejemplo, 981 USD/año; tres pruebas; solo cambia ese ejemplo · pendiente:
  el floculador de `water_treat` sigue comprado con 30 kW y sin consumo.
- 2026-12-27 · D18.1 Conversiones de `sulfuric` y `talara` · PR #253 · tres
  reactores bajan al equilibrio, sin avisos `[W-XEQ]`; ningún veredicto cambia;
  cinco pruebas · pendiente: el ácido de `sulfuric` queda en 97 % porque el agua
  de absorción está fijada.
- 2026-12-25 · B15 Deshacer la edición de un bloque · PR #237 · rama `claude/keen-keller-9sos5i-ui-deshacer` · el estado previo se toma antes de escribir en el bloque; Ctrl+Z ya no borra el diagrama; prueba `tests/test_ui4_deshacer_bloque.py` (falla en `main`, pasa aquí)
- 2026-12-25 · B16 Lo escrito sobrevive al cambio de sección · PR #238 · rama `claude/keen-keller-9sos5i-ui-secciones` · el inspector de bloque guarda lo escrito como pendiente, sin tocar el modelo, hasta «Guardar»; prueba `tests/test_ui4_cambio_de_seccion.py` (falla en `main`, pasa aquí)
- 2026-12-25 · B17 Preguntar antes de perder cambios · PR #239 · rama `claude/keen-keller-9sos5i-ui-cerrar` · cerrar la ventana o abrir otro archivo con cambios sin guardar ofrece Guardar / Descartar / Cancelar; prueba `tests/test_ui4_cerrar_sin_guardar.py` (falla en `main`, pasa aquí)
- 2026-12-27 · D18.2 Cp del CO según NIST · PR #254 · Shomate de la WebBook, y Cp
  retenido en el límite fuera de su tabla; cinco ejemplos cambian, ningún
  veredicto; 19 pruebas · pendiente: Cp de gas de SO₃, Cl₂ y HCl.
- 2026-12-27 · D19.1 Vapor del regenerador de `gas_sweet` · PR #258 · una torre
  o recipiente que declara su servicio paga según su duty; T-102 paga 2,22 M
  USD/año y el ejemplo vuelve a INVIABLE (−7,36 M USD); cuatro pruebas, solo
  cambia ese ejemplo · pendiente: calor de desorción, E-103 con carga 0, el
  signo de T-101 y el resto de D19.
- 2026-12-27 · CI (sin tarea propia) · rama
  `claude/keen-keller-9sos5i-ci-limite` · Plazo del job 40 → 60 min y de la
  suite 25 → 40 min. En una máquina lenta el CI del #241 se cortó a los 40 min
  sin ninguna prueba fallida (la suite llevaba 23 min); lo normal son 18 a 27.
  Los plazos por prueba no cambian y el externo se conserva para atrapar
  cuelgues de Qt · pendiente: la causa del fallo de `gate_dynamic_pfd_network`
  en el CI del #237 no es el plazo y sigue sin confirmar.
- 2026-12-25 · B20 Guardar una corriente no cambia sus puertos · PR #242 · rama `claude/keen-keller-9sos5i-ui-puertos` · el combo muestra el puerto del modelo aunque no esté en la lista del equipo; antes guardaba el primero; prueba `tests/test_ui4_puertos_intactos.py` (falla en `main`, pasa aquí)
- 2026-12-27 · D19.2 Todo calor externo se cobra o se avisa · PR #261 · siete
  bloques declaran su servicio, seis columnas pagan su condensador y lo demás
  avisa con `[W-CALOR]`; 11 ejemplos cambian, ningún veredicto; el signo de
  T-101 en `gas_sweet` es correcto, falta el calor de absorción · pendiente:
  D19.3, las fases que causan los avisos y ese calor de absorción con fuente.
- 2026-12-27 · B21 Dos huecos de los inspectores · PR #259 · rama `claude/keen-keller-9sos5i-ui-huecos` · confirmado que el inspector de bloque guardaba un tamaño negativo (y 0 o -2 unidades en paralelo): ahora avisa y no guarda; el de corriente pregunta al abrir otra, cerrar con la X, cerrar la ventana o abrir otro archivo, y «Cancelar» ya no borra lo guardado en otros equipos; pruebas `tests/test_ui4_tamano_negativo.py` y `tests/test_ui4_corriente_sin_guardar.py` (fallan en `main`, pasan aquí); barrido de 800 corrientes de los 66 ejemplos sin avisos falsos · pendiente: la X del inspector de bloque cierra sin preguntar; una conexión inválida al guardar una corriente restaura todo el diagrama.
- 2026-12-27 · C3e cerrado en el roadmap · PR #260 · rama
  `claude/zen-pasteur-83xy9y-c3e-roadmap` · el #255 entró a main (f35ed1b) con CI
  verde; se marca C3e ✅. Sigue sin causa confirmada el `error` de
  `synthetic_two_fluid/closure` en el CI del #237.
- 2026-12-31 · D26.1 Metanol a 355 USD/t · PR #264 · `methanol` e `industrial`
  venden al precio medio realizado por Methanex en 2024 y pasan a INVIABLE; las
  cifras se leyeron en extractos de un buscador: abrir el documento original
  antes de citarlas en la tesis · **documento abierto el 2027-01-01 y la cifra
  confirmada**: Methanex Corporation, *Management's Discussion and Analysis*
  (Exhibit 99.2) del informe anual 2024, «Our average realized price in 2024 was
  $355 per tonne compared to $333 per tonne in 2023», y la misma cifra en su
  tabla de Financial Highlights. Moneda: «We use the United States dollar as our
  reporting currency». El precio medio realizado lo define como ingresos entre
  volumen total de ventas. O sea que el número estaba bien y ya se puede citar ·
  pendiente: el resto de D26 y D19.4 (calor de absorción y desorción de la amina
  en `gas_sweet`).
- 2026-12-31 · B22 Guardar una corriente no borra lo guardado en otros equipos · PR #263 · rama `claude/keen-keller-9sos5i-ui-huecos2` · el inspector de corriente usaba una foto del diagrama tomada al abrirse: una conexión inválida, o Ctrl+Z tras guardar, borraba lo guardado mientras tanto en otros equipos; ahora el «antes» se toma al guardar y una conexión rechazada deja el inspector abierto con lo escrito; la X del inspector de bloque pregunta; prueba `tests/test_ui4_guardar_y_cerrar.py` (7 de 9 fallan en `main`, las otras 2 cuidan que no pregunte de más).
- 2026-12-31 · E1 Componentes de la aspirina (frente nuevo) · PR #265 · rama
  `claude/e1-componentes-aspirina` · Ácido salicílico y ácido acetilsalicílico
  en la base, con Cp sólido en `caloric_condensed.json`, más la entalpía del
  anhídrido acético líquido que estaba en N/A y cuatro fórmulas en
  `FORMULA_TO_THERMO`. El salicílico va entero con fuente NIST; de la aspirina
  la ΔfH°(s) es derivada del calor de hidrólisis de Nelander 1964 (−762,6
  kJ/mol, ±1,4) y el Cp es estimado con Laštovka, los dos marcados y con aviso
  del auditor. La correlación sin anclar queda 10,2 % baja sobre el salicílico
  medido, y ese es el error que se le atribuye a la aspirina. Calor de
  acetilación derivado: −29,0 kJ/mol. Ningún ejemplo usa estos componentes, así
  que el barrido no cambia; 35 pruebas nuevas · pendiente: el valor medido de
  ΔfH° de la aspirina (artículo no accesible), un Cp medido suyo, el par
  gas/líquido del anhídrido antes de vaporizarlo, y unificar las dos entradas
  de ácido acético de `thermo_db.md`.
- 2026-12-27 · A5.2 Panel del comparador de ahorro de vapor · PR #262 · rama `claude/a5-2-panel-ahorro` · pane «♨ Vapor» del panel económico con los indicadores, las seis medidas (USD/año y % del combustible; aislamiento «no re-resuelto») y los supuestos de `steam_savings`; «Calcular» en un `QThread` sobre una copia; mensaje sin lazo; capturas `docs/capturas/a5_2_*.png` claro y oscuro; prueba `tests/test_a5_2_panel_ahorro.py` · pendiente: Karma decide el rótulo «Vapor» (no cabe «Ahorro de vapor») y el punto decimal de la UI frente a la coma de los informes
- 2026-12-31 · E2 Solubilidad como curva · PR #266 · rama `claude/e2-solubilidad-curva` ·
  el cristalizador lee la curva S(T) del par soluto/disolvente cuando el bloque
  no declara el escalar; precedencia escalar, curva, modelo empírico; una curva
  inferida nunca convierte en error un diagrama que funcionaba, y fuera de rango
  se mantiene en el límite. Salicílico 0 a 40 °C con ajuste propio al 6,6 %
  (cortado ahí porque con los cinco puntos publicados el mismo ajuste llega a
  43 %); aspirina con entalpía publicada anclada en un punto medido, +13 % de
  cotejo. Barrido local de los 145 módulos que corren sin scipy: lista de fallos
  idéntica a `main`, cero regresiones; 24 pruebas nuevas · pendiente: E2.1
  mezcla etanol-agua, E2.2 densidad del agua bajo 10 °C, y una serie medida de
  la aspirina corregida por hidrólisis.
- 2026-12-31 · E3 Reacción de acetilación (R036) · PR #267 · rama
  `claude/e3-reaccion-acetilacion` · la acetilación del ácido salicílico entra
  como R036, irreversible y sin cinética, resuelta por conversión declarada en
  modo `stoich`; marcada NO DERIVADA DE CAPA 3 porque el motor no guarda
  entalpía de formación de sólidos y dos de las cuatro especies lo son. ΔH
  −29,0 kJ/mol por Hess (tres ΔHf° del NIST y uno derivado en E1), exotérmica en
  todo el rango, y la corrección de Kirchhoff opera gracias al Cp sólido de E1
  (−31,7 kJ/mol a 363 K). La irreversibilidad se apoya en la química, no en un
  Keq: falta S° de la aspirina y del anhídrido. Reactor sintético con la receta
  2,05:1 del manual: masa conservada, duty exotérmico, conversión aplicada al
  limitante; 18 pruebas · pendiente: E3.1 entalpía de formación de sólidos en
  Capa 3, E3.2 cinética si aparece publicada.
- 2026-12-31 · E4 Lavado de torta · PR #268 · rama `claude/e4-lavado-de-torta` ·
  `solve_separators` lee el puerto de lavado que llevaba ahí desde siempre sin
  que nadie lo leyera (`util_in` en el filtro, `agua_lavado` en la centrífuga) y
  modela el desplazamiento del licor madre: con η = 0,9 la impureza retenida en
  la torta baja diez veces, sin cambiar ni la masa de la torta ni su contenido
  de producto. Sin agua de lavado conectada, todo igual que antes; con poca
  agua, el lavado queda a medias y el mensaje lo dice. Arregla de paso que
  `_pick_feed` pudiera tomar el agua de lavado como alimentación. Balance de
  masa exacto en los cuatro casos probados; 19 pruebas · pendiente: E4.1 el
  lavado no disuelve producto, así que el rendimiento es optimista (necesita la
  curva de E2), y E4.2 el inspector no expone todavía la eficiencia.
- 2026-12-31 · E5 Tope de temperatura del secador · PR #269 · rama
  `claude/e5-tope-secador` · `solve_dryers` avisa si opera en el punto de fusión
  del producto o a menos de 10 K de él. Hizo falta primero hacer legible el
  punto de fusión: `Tm:` llevaba escrito en el markdown de cinco componentes sin
  que el parser lo leyera, y ahora está en `ComponentThermo.tm_c`. Inerte para
  el catálogo: el único ejemplo con secador, `sugar`, no declara `T_op_K`, y la
  sacarosa funde a 186 °C. El aviso no toca el balance y el agua de humedad no
  cuenta como producto; con varios sólidos manda el que funde antes; 20 pruebas
  · pendiente: E5.1, el centinela 0.0 de `tm_c` coincide con el Tm real del
  agua.
- 2026-12-31 · E6 Ejemplo de la aspirina de punta a punta · rama
  `claude/e6-ejemplo-aspirina` · `aspirin` en `data/examples/`, seis bloques que
  encadenan E1 a E5: reactor en `stoich` con R036, temple, cristalizador leyendo
  la curva, tanque de magma, filtro con lavado y secador. Con 1000 t/año de
  salicílico salen 1236,0 t/año al 99,26 %, el 94,06 % de lo teórico; cero avisos
  del auditor salvo los `property_model` de E1, que tienen que estar, y `aspirin`
  entra en `CLEAN_EXAMPLES`. Dos cosas que conviene no olvidar: TK-101 está
  porque el bloque `Crystallizer` descarga cristales secos y licor por puertos
  distintos, y `solids_recovery` del filtro se derivó de la curva porque el motor
  trata como sólido todo lo listado en `solid_components`, disuelto o no. Golden
  regenerado, `gate_examples.py` 67/67 con las 66 anteriores sin moverse; 20
  pruebas · pendiente: E7, que el cristalizador descargue torta (con las dos
  salidas y su costo en el roadmap), y E6.1, la recristalización en etanol-agua.
- 2026-12-31 · E7 El cristalizador descarga una torta · rama
  `claude/e7-cristalizador-torta` · campo nuevo `crystallizer_cake_moisture`: la
  fracción de licor madre que sale con los cristales. Con más de 0 el solver
  reparte el licor entre los dos puertos y la descarga viaja como `liquid`;
  **el default es 0,0 y no mueve nada**, `gate_examples.py` da 67/67 con el motor
  cambiado antes de tocar ningún ejemplo. Arregla el hueco que E6 tapó con un
  tanque de magma: el ejemplo de la aspirina bajó a ocho bloques, el licor madre
  va directo a residuo, `solids_recovery` del filtro vuelve a 1 porque ya no
  inventa ninguna pérdida, y toda la pérdida de producto la explica la curva de
  solubilidad (rendimiento de 94,06 a 94,15 %). La única entrada del golden que
  se mueve es `aspirin`, y por su diagrama, no por el motor: VPN de −37,560 a
  −37,344 M USD (los 0,216 M del tanque que desaparece), veredicto sin cambio, y
  los otros diez ejemplos con sólidos idénticos al céntimo. Cuidado con la semántica: la humedad es la fracción de LICOR, no de
  «lo que no es el soluto»; para leerla de una corriente hay que usar el agua
  como trazador. 18 pruebas nuevas y 24 de E6 adaptadas · pendiente: E8, que el
  filtro sepa qué venía disuelto (hoy el filtrado sale sin aspirina, un 0,1 % del
  producto), y E9, precios con fuente para los once ejemplos que no los declaran.
- 2026-12-31 · E10 La entalpía de formación de la aspirina, medida · rama
  `claude/e10-dh-r036-en-duda` · empezó como una sospecha y terminó en un número.
  Reuniendo los datos de la acetanilida apareció el caso de control que faltaba:
  el NIST da su acetilación **medida** en −100,9 ± 0,3 (Wadsö 1962) y por Hess con
  las ΔfH° publicadas sale −98,90, así que el juego de entalpías es bueno; pero
  tabula su hidrólisis en −42,0 ± 0,3 (Wadsö 1965) y por Hess sale **+42,73**,
  misma magnitud y signo contrario. En esas entradas el signo tabulado es el de la
  reacción inversa a como está escrita la ecuación. La ΔfH°(s) de la aspirina de
  E1 se derivó justo de una entrada de ese tipo, así que primero se marcó como
  dudosa, sin mover ningún número, porque una analogía dice que hay un problema,
  no cuál es el valor. Después se consiguió leer el trabajo que la mide: Xu y
  col., *J. Therm. Anal. Calorim.* **76** (2004) 481-489, DOI
  `10.1023/B:JTAN.0000028027.37960.8A`, **ΔfH°(ASA, s) = −736,41 ± 1,30 kJ/mol**
  por bomba calorimétrica. Lo que zanja el asunto es que midieron también el calor
  de combustión, **−3945,26 ± 2,63**, y solo el valor medido lo reproduce
  (−3948,50, contra −3922,34 del derivado y −3867,94 del derivado con el signo
  invertido). **La hipótesis del signo invertido era falsa**, y queda escrita como
  tal: el valor medido está del otro lado. **R036 pasó de −29,0 a −2,8 kJ/mol**,
  casi termoneutra, lo que sorprende frente a los −100,9 medidos de la acetilación
  de la anilina, pero son enlaces distintos, una amida contra un éster de fenol.
  Sigue exotérmica, así que la marca de irreversible se sostiene; el rendimiento
  del ejemplo `aspirin` no se movió, porque resuelve por conversión declarada, y
  el duty de R-101 pasó de +2,04 a +7,75 kW. Único campo del golden que cambió, el
  de `aspirin` (`sum_duty` y `max_energy_imbalance`); los otros 66 ejemplos,
  idénticos. 42 pruebas en `tests/test_e10_dh_de_la_aspirina_medido.py`, que
  vigilan el valor, su DOI en los cinco sitios y que el camino derivado quede
  escrito para que no se recorra otra vez. En el mismo PR se corrigió una unidad
  mal puesta en la documentación de E6, que venía de main: `mass_flow` del motor
  es **t/año**, no kg/h, así que el ejemplo es de 1000 t/año (114 kg/h) de
  salicílico y 1236,0 t/año (141 kg/h) de producto. Los números y los tamaños de
  equipo no cambian, porque se sacaron de los caudales del motor; lo que estaba
  mal era la etiqueta · pendiente: E11, el Cp sólido medido, que está en ese mismo
  trabajo y del que solo se pudo leer el resumen; y por qué falla el camino
  derivado (Nelander, el salicílico de Sabbah y Le, u otra cosa), que es una
  inconsistencia real entre datos publicados.
- 2026-12-31 · Lista de trabajos sin acceso · rama
  `claude/lista-de-trabajos-sin-acceso` · `docs/TRABAJOS_SIN_ACCESO.md`, con los
  cuatro artículos publicados que harían falta para cerrar tareas abiertas y que
  el entorno de trabajo no pudo abrir: la curva de solubilidad de la acetanilida
  (Pawar y Kale), el Cp sólido medido de la aspirina (Xu y col. 2004, del que sí
  se sacó el resumen y con él se cerró E10), la solubilidad y sublimación de
  Perlovich y col., y el trabajo de Held y col. 2018, que interesa por la
  bibliografía que cita y no por sus predicciones. Cada entrada dice qué tarea
  desbloquea, **qué dato exacto hace falta**, qué se consiguió ya y por dónde se
  intentó, para no repetir la búsqueda. También quedan anotados los muros del
  entorno: archive.org no acepta descargas pero sí lectura de página (así se
  consiguió Seidell 1919, de dominio público), PubChem responde con comprobación
  de navegador, y academia.edu, ResearchGate y Semantic Scholar rechazan siempre ·
  pendiente: bajarlos con acceso institucional, en una sola sentada.
- 2026-12-31 · E9 (primer paso) Aviso cuando un ejemplo no declara precios ·
  rama `claude/e9-aviso-sin-precios` · once de los 67 ejemplos no declaran precio
  de producto, así que su VPN es capex más gastos con signo menos, y el motor
  devolvía igual un VIABLE o un INVIABLE a secas. La misma palabra significaba
  cosas distintas según el ejemplo. Este paso **no les pone precio**, que es lo
  caro y va uno a uno: avisa. Campo nuevo `veredicto_aviso` en el resultado
  económico, y el aviso pegado al veredicto en el panel, en ámbar, para que no se
  pueda leer la palabra sin la salvedad. Son **dos casos distintos**: nueve
  ejemplos sin ingresos ni ahorro pierden el veredicto y pasan a `SIN JUICIO`;
  dos que viven de una utilidad de costo **negativo** lo conservan y lo explican
  como ahorro. El que mejor muestra el problema es `reformer_whb`, que daba
  **VIABLE con VPN +18,8 M USD y cero ingresos declarados**: el número sale de
  11,3 M USD/año de vapor exportado, o sea un retrofit y no un proyecto que se
  paga solo. En los 56 que sí declaran precios el aviso es `None` y no cambia
  nada, probado recorriendo el catálogo entero, porque un aviso que sale siempre
  deja de leerse. Ningún número se mueve: `profitability_indicators` sigue
  devolviendo VIABLE/INVIABLE y el aviso se arma en `simulate_engine`, que es
  donde se conoce el desglose de opex; `gate_examples.py` 67/67. 21 pruebas ·
  pendiente: el resto de E9, ponerle precio con fuente a los once, uno a uno.
- 2026-12-31 · E12 Componentes de la acetilación de la anilina · rama
  `claude/e12-componentes-acetanilida` · arranca el segundo laboratorio de
  orgánica. Entra la **acetanilida** y la **anilina** deja de tener la Capa 3 sin
  fuente. Es el caso contrario al de la aspirina: ΔfH°(s) = −209,4 ± 1,0
  (Johnson 1975) con una segunda determinación independiente de −209,5 ± 1,5
  (Sato-Toshima y col. 1983) que cae a **0,1 kJ/mol**; eso es lo que a la
  aspirina le faltaba. El Cp sólido sigue siendo de la correlación de Laštovka,
  pero **anclada**: queda 8,1 % baja frente a los 179,3 J/mol·K medidos a
  298,15 K (Nilsson y Wadsö 1986), así que se multiplica por 1,081433. La
  comprobación que vale es otra: la curva anclada promedia 193,8 entre 0 y 100 °C
  contra los 191,6 que Satoh y Sogabe (1941) midieron como valor medio en ese
  mismo intervalo, **1,1 % sobre un rango que el anclaje no vio**. Con el 10,2 %
  que E1 vio sobre el salicílico, el sesgo del método para aromáticos sólidos ya
  aparece en tres compuestos. La anilina pasa de 31,0 y 87,0 **sin fuente** a
  31,3 ± 0,84 y 87,03 ± 0,88 (Hatton, Hildenbrand y col. 1962), que cuadran con
  el calor de combustión del mismo trabajo (−3393,1 medido, −3392,8 calculado) y
  dejan una vaporización creíble de 55,7 kJ/mol. No mueve nada:
  `gate_examples.py` 67/67, porque ningún ejemplo usa todavía estos componentes.
  18 pruebas · pendiente: E13, la reacción (su calor **está medido**, −100,9 ±
  0,3, Wadsö 1962, frente a −99,2 por Hess), y E14, la curva de solubilidad en
  agua, que es lo único que bloquea la cristalización: los tres puntos
  compilados en Seidell 1919 dan ΔH de disolución de +11,05 y +36,85 kJ/mol en
  tramos contiguos, un factor tres, y la medición moderna de Pawar y Kale no se
  pudo leer desde el entorno de trabajo.
- 2026-12-31 · E13 La acetilación de la anilina (R037) · rama
  `claude/e13-reaccion-acetanilida` · segunda mitad del laboratorio de la
  acetanilida. Lo que hace distinta a esta entrada es que su calor de reacción
  está **medido**, −100,9 ± 0,3 kJ/mol (Wadsö 1962, vía NIST), y no derivado como
  el de R036. Se carga el medido. Por Hess con las cuatro entalpías de la base
  salen −99,2: **1,7 de diferencia**, cuando el anhídrido solo ya pone ±3,4. La
  concordancia sirve en las dos direcciones, confirma el valor medido y confirma
  que las cuatro entalpías de formación son consistentes entre sí. Sobre la
  etiqueta «liquid phase» del NIST: no quiere decir producto líquido, y lo
  demuestra que la diferencia con el Hess del sólido es 1,7 y no una entalpía de
  fusión entera (21,4); queda escrita como lectura y no como dato, porque es
  justo el tipo de etiqueta que en E10 costó caro. R037 es **mucho más
  exotérmica que R036**, −100,9 contra −2,8, y la diferencia es química, amida
  contra éster de fenol: el reactor de aspirina hay que calentarlo y éste hay que
  enfriarlo. Hubo que añadir los alias de fórmula `C6H7N` y `C8H9NO` a
  `reactions_db.py`, porque sin ellos las especies no encuentran su Cp y la
  corrección de Kirchhoff no operaba. `gate_examples.py` 67/67, no mueve nada. 15
  pruebas · pendiente: E14, la curva de solubilidad en agua, que sigue siendo lo
  único que bloquea el diagrama.
- 2026-12-31 · E9 Primer precio con fuente: `salt_crystal` · rama
  `claude/e9-precio-salt-crystal` · el primero de los once, porque tenía la fuente
  más limpia: la sal es un mineral que el USGS publica todos los años, gratis y
  con método. *Mineral Commodity Summaries*, capítulo Salt, febrero de 2026, valor
  unitario medio f.o.b. planta para 2025: **260 USD/t** de sal de evaporación al
  vacío y de paila abierta, **11 USD/t** de sal en salmuera. El diagrama evapora
  salmuera y cristaliza, así que su producto es de esa categoría; usar los 150 de
  la solar o los 54 de la de roca sería barato y estaría mal, y hay una prueba que
  lo vigila. **Con el precio bueno el veredicto dice algo**: 52 062 USD/año de
  ingresos contra 110 000 de salmuera, o sea que no paga ni su materia prima,
  antes de contar utilidades ni mano de obra. Y no es el precio de la sal: es que
  el diagrama es de un solo paso, tira el licor madre con el 26,4 % de sal y
  recupera el 7,7 % del cloruro que entra; una planta real lo recircula. El
  veredicto ahora señala el diseño, que es para lo que sirve. Ningún número físico
  se movió, el golden no cambia y `gate_examples.py` da 67/67. Sale de la lista de
  los que avisan: quedan diez. 10 pruebas · pendiente: de los diez, dos no
  necesitan precio de producto (`reformer_whb` y `steam_turbine` viven de un
  ahorro) y cinco son equipos de servicio, a los que les falta un precio de
  electricidad o de agua de enfriamiento; con producto de mercado quedan `aspirin`
  y `agitated_blend`.
- 2026-12-31 · E15 El laboratorio de la acetanilida, de punta a punta · rama
  `claude/e15-ejemplo-acetanilida` · ejemplo nuevo `acetanilide`, ocho bloques y
  quince corrientes, acetilación de la anilina por Lumière-Barbier a 1000 t/año de
  anilina (114 kg/h), encadenando E12, E13, E7, E4 y E5. **No esperó a E14**: la
  acetanilida apenas se disuelve en agua (0,005429 kg/kg a 25 °C) y la reacción
  fabrica unas cien veces más de la que el medio sostiene, así que la
  sobresaturación la crea la reacción y no el enfriamiento; el bloque declara la
  solubilidad como escalar y el ejemplo no necesita la curva. El escalar sale de
  0,54 g por 100 g de **disolución** saturada (Holleman y Antusch 1894, vía
  Seidell 1919), o sea 0,54/(100 − 0,54) y no 0,0054, con dos confirmaciones
  independientes (HSDB 5,4 g/L; Rytting 2005, 5,38 g/L). Salen **1379,5 t/año al
  99,18 %, el 94,28 % de lo teórico** sobre la anilina, y la pérdida son 10,5
  t/año disueltas en el licor madre, que es justo lo que el escalar dice que cabe.
  Al reactor **hay que enfriarlo**, −17,13 kW: R037 libera 100,9 kJ/mol y R036,
  2,8, así que donde el de aspirina pide calefacción éste pide refrigeración. El
  lavado de E4 se ve trabajando, el acético cae de 6,53 % en la torta húmeda a
  0,22 % en la lavada. Cero avisos del auditor más allá del `property_model`
  honesto, entra en `CLEAN_EXAMPLES`, y el golden solo lo añade a él. 19 pruebas ·
  pendiente: E14 sigue abierta para la recristalización en agua caliente, que es
  la única parte que necesita la curva; y modelar la hidrólisis del exceso de
  anhídrido, que hoy sale como anhídrido sin reaccionar.

- 2026-12-31 · Una sola constante del año base, que además ahora se lee · rama
  `claude/ano-base-una-sola-constante` · al ir a confirmar en qué año están los
  precios salió que el año base estaba escrito tres veces y **ninguna de las dos
  constantes se leía**: `econ_defaults.CEPCI_YEAR_TARGET = 2026` y
  `cepci.AÑO_BASE_DEFAULT = 2024`, las dos con cero usos fuera de su propia línea.
  El año que usaba de verdad el motor era 2024, a mano, en `simulate_engine.py`,
  `flowsheet_qt.py` y `economics_panel.py`. Lo malo no era la repetición sino el
  2026: hacía creer que los costos estaban escalados a 2026 cuando en realidad
  están clavados al índice de 2023, que es el último cargado. Queda una sola,
  `econ_defaults.AÑO_BASE_DEFAULT = 2024`, y la leen los tres sitios. **No mueve
  ningún número**, y está comprobado: `gate_examples.py` 68/68, el VPN de
  `salt_crystal` idéntico al céntimo, y el corte económico de la suite con los
  mismos 26 fallos previos que main, cero nuevos y cero arreglados.
- 2026-12-31 · E9 Corrección del precio de la sal: la columna de 2024 · rama
  `claude/e9-sal-valor-2024` · al volver a la misma ficha del USGS para confirmar
  el año base salieron dos errores míos, uno de número y uno de cita. El de
  número: la ficha da cinco columnas, 2021 a 2025, y **solo la de 2025 lleva la
  «e» de estimada**. Había tomado esa. La de 2024 es medida y es además el año
  base con el que el motor escala los costos de capital, así que precio e
  inversión ahora quedan en el mismo año: **259,69 USD/t** de sal de evaporación
  al vacío y de paila abierta en vez de 260, y **10,56 USD/t** de sal en salmuera
  en vez de 11. El de cita: escribí «f.o.b. planta» y la tabla dice **f.o.b. mina
  y planta**, a granel, en perdigones y envasada. El VPN pasa de −13 218 293 a
  −13 185 420 USD y **mejora aunque el precio del producto baje**, porque la
  salmuera que entra pesa mucho más que la sal que sale: 10 000 t/año contra
  200,24, así que los 44 céntimos menos por tonelada de salmuera ahorran más de
  lo que cuestan los 31 céntimos menos por tonelada de sal.
  **Y un tercer error, el peor, que salió al revisar la base del precio de la
  salmuera.** El *Minerals Yearbook* dice que «los datos de producción y consumo
  de salmuera representan sólo el contenido de sal anhidra y no el peso del
  agua», y la comprobación cuadra: en 2019, 135 millones de dólares entre 17,9
  millones de toneladas dan 7,54 USD/t contra los 7,56 de su tabla. O sea que los
  10,56 son por tonelada de **sal contenida**, y esta corriente es salmuera al
  26 %, así que le toca 10,56 × 0,26 = **2,7456 USD/t**. Cobrarle 10,56 cobraba
  también el agua: 105 600 USD/año en vez de 27 456. Con eso **cae la afirmación
  principal del PR #278**, que yo había escrito: dije que el diagrama no podía
  pagar ni su propia materia prima, y es falso. Sí la paga, casi dos veces: 52 000
  USD/año de ingresos contra 27 456 de salmuera. Lo que lo hunde es la **mano de
  obra**, 700 000 USD/año, catorce veces sus ingresos, con una inversión de
  400 719. El diagnóstico de fondo no cambia, sigue siendo el diseño de un solo
  paso que recupera el 7,7 % del cloruro, pero ahora se ve por dónde: es demasiado
  chico para el personal que necesita. El VPN va de −13 218 293 a −13 185 420 al
  pasar a 2024, y de ahí a **−12 594 822** al cobrar sólo la sal contenida. El
  veredicto no se mueve en ninguno de los dos, sigue INVIABLE, y el golden
  tampoco: un precio no es una magnitud. 12 pruebas, dos de ellas nuevas: una
  guardia para que nadie ponga los 10,56 en crudo, y la que dice qué lo hunde de
  verdad.
- 2026-12-31 · El CEPCI de 2024 y 2025 sí está publicado, tras suscripción · rama
  `claude/cepci-anos-publicados` · el comentario de `cepci.py` decía «2024+: NO hay
  valor anual oficial publicado al momento», y estaba mal, no sólo viejo: lo
  consultado era de 2025-02 y estamos a fines de 2026. Chemical Engineering
  publicó los promedios anuales de 2024 y de 2025; lo que pasa es que piden
  cuenta. Jenkins, S., «Inflationary pressures push 2025 CEPCI annual average
  higher than 2024», 2 de abril de 2026. De lo abierto se lee una sola cifra: el
  promedio de 2025 quedó **1,6 % sobre el de 2024**, revirtiendo dos años de
  bajadas. **No se derivan**: se podría intentar con el 797,9 oficial de 2023 y
  ese 1,6 %, pero sin el valor de 2024 no sale ninguno de los dos, y rellenar con
  una cuenta sobre un resumen es lo que costó el ΔfH° de la aspirina. Así que no
  cambia ningún número: cambia lo que el archivo dice de sí mismo. Entran
  primeros de `docs/TRABAJOS_SIN_ACCESO.md`, que ahora va **ordenado por lo que
  desbloquea frente a lo que cuesta**, porque éste cuesta 99 centavos y desbloquea
  el capital de los 68 ejemplos a la vez, que hoy corren clavados al índice de
  2023 con warning.


- 2027-01-01 · E9 replanteada: la base de las utilidades y el reparto de los once ·
  rama `claude/e9-base-de-utilidades` · dos cosas. **Los once SIN JUICIO no son
  once precios que faltan.** Mirándolos uno por uno: `agitated_blend` y
  `lazo_vapor_lacteo` no tienen producto de mercado y SIN JUICIO es su respuesta
  final; `rankine`, `nuclear` y `gas_expander` lo tienen provisional hasta que haya
  precio de **venta** de electricidad, que no es el de compra; `cw_natural` y
  `axial_compressor` son servicios internos, y ahí lo útil es el costo unitario
  que el motor ya da; `reformer_whb` y `steam_turbine` quedan como están. Los
  precios de producto que faltan de verdad son **dos**. **Y los siete precios de
  utilidades no tienen fuente ninguna**, así que queda fijada la base, costo
  entregado con capital dentro, y escrito el único contraste que no necesita
  fuente externa: la torre de `cw_natural` entrega agua circulante a entre 0,26 y
  0,33 USD/t según el plazo, contra el default de 0,30, lo que es compatible y no
  una validación. Se buscó doble cobro en los 68 y **no hay**. Queda contado
  también el error de la primera versión de esa cuenta, que dio 0,0852 y la
  conclusión contraria por comparar un costo de operación con uno completo.
  Ningún número se mueve. Tres encargos nuevos en `docs/TRABAJOS_SIN_ACCESO.md`,
  que se reordena por alcance, y la nota del metanol de D26.1 cerrada con el
  informe de Methanex abierto.

- 2027-01-01 · C8 anotada: el gate de la red bifásica se cae solo de vez en cuando ·
  rama `claude/prueba-inestable-del-ci` · `test_refinement_and_methods` reventó
  contra el timeout de 90 s que el workflow pone por prueba, y no fue una
  regresión: el mismo código había pasado en verde en la corrida anterior de la
  misma rama, y de las últimas doce corridas del repo ésa fue la única que falló.
  Medido acá, el check tarda **24 s** contra los 90, o sea 3,7 veces de margen, y
  casi todo ese tiempo es una sola cosa: `check_methods_and_refinement` corre dos
  casos por tres ajustes y **cada una de las seis corridas recalcula su
  referencia**, un `solve_ivp` con Radau y `rtol=1e-12`. Una referencia sola tarda
  5,33 s en `vent_pipe` y 2,53 en `vent_valve`, o sea **23,6 s de los 24**. Y dos
  tercios sobran, porque `_vent_solution` solo lee la gravedad, el elemento, el
  estado inicial del recipiente y el *header*, y `with_settings` solo cambia
  `rtol` y `method`: la referencia es idéntica en los tres ajustes del mismo caso,
  comprobado campo por campo. Cachearla por caso base bajaría a unos 8 s y el
  margen a unas 11 veces, sin tocar método ni tolerancias. Queda anotado también
  que `rerun-failed-jobs` devuelve 403 desde el entorno, así que una corrida
  inestable solo se relanza empujando trabajo real o desde GitHub. Solo
  documentación: ningún número se mueve.

- 2027-01-01 · E17 El año base de costos estaba a mano en seis sitios ·
  rama `claude/auditoria-ano-base-unico` · el PR #281 dejó escrito que
  `econ_defaults.AÑO_BASE_DEFAULT` es «la única, y la leen los tres», y era
  verdad de los tres que miró. Quedaban otros seis: `capex.compute_fci`,
  `capex.intercooler_cost`, `flowsheet_export.collect_equipment_rows`,
  `flowsheet_export.compute_turton_costing` y las dos llamadas de `export_xlsx`.
  El que importa es `compute_fci`, la fuente de verdad del FCI, porque lo llaman
  sin año `simulate_engine` (dos veces), `flowsheet_qt`, `montecarlo_headless` y
  `export_examples` —el que regenera el golden— mientras `simulate_engine` lo
  llama una tercera vez con año: dos años distintos en el mismo módulo en cuanto
  el año base se mueva. Hoy coinciden los dos en 2024, así que no se mueve ningún
  número; lo que se quita es la trampa, y una que se vería rotulada, porque el
  año va dentro del nombre de las columnas del libro de Excel y en su fila «Año
  CEPCI». Las seis pasan a `None` y resuelven a `AÑO_BASE_DEFAULT`; el 2001 de
  `equipment_costs` se queda, que ése es el año de Turton y no el del repo.
  10 pruebas en `tests/test_ano_base_unico.py`; la que barre firmas por módulo
  fue la que encontró `compute_fci`, invisible al grep porque su default va en
  línea aparte y con anotación de tipo. Golden intacto, cero fallos nuevos.

- 2027-01-01 · E16 Las notas de dos ejemplos contradecían al propio repo ·
  rama `claude/auditoria-notas-desactualizadas` · auditando el Frente E
  aparecieron cuatro afirmaciones que el repo ya había corregido en otro sitio y
  que se quedaron sin corregir donde el usuario las lee. En
  `data/examples/aspirin.json`: «seis bloques de proceso» (cinco desde E7),
  «~1,3 kg/h» de filtrado saturado (1,3 t/año, y por eso es el 0,1 % que la nota
  dice) y la entalpía de formación «derivada del calor de hidrólisis de Nelander
  1964», que es exactamente lo que E10 desmintió al cargar el valor **medido** de
  Xu y col. 2004. El docstring de `tests/test_e6_ejemplo_aspirina.py` arrastraba
  las dos últimas y además avisaba contra darle al filtro un `solids_recovery`
  «redondo», que es lo que el diseño de E7 hace a propósito. En
  `data/examples/salt_crystal.json`, la nota seguía afirmando que el diagrama «no
  puede pagar su propia salmuera» aunque el PR #279 lo retractó por escrito en
  esta misma bitácora y en `docs/E9_AVISO_SIN_PRECIOS.md`, y aunque
  `test_si_paga_su_materia_prima` afirma lo contrario desde entonces. Ninguna es
  un error de cálculo: las cuatro son documentación que no siguió al código.
  Y una quinta, la peor situada, porque el usuario la lee en cada costeo: el aviso
  de `cepci._valor_cepci` sigue diciendo que CE Magazine «no ha publicado promedio
  anual para 2024 aún», que es justo lo que el PR #280 desmintió (sí están
  publicados, tras suscripción); #280 arregló la cabecera del archivo y dejó el
  aviso. Ningún número se mueve, el golden no se toca, cero fallos nuevos.

- 2027-01-01 · E18 El signo de R036 no está establecido, y la corrección de
  Kirchhoff está sesgada · rama `claude/auditoria-incertidumbre-r036` ·
  **PR sin mergear, espera decisión de Karma** · dos hallazgos de la auditoría
  del Frente E, ninguno de los cuales cambia un número cargado. (1) La entrada
  R036 declara ±4 kJ/mol de incertidumbre sobre un ΔH de −2,8 y dos líneas
  después decía que «el signo [...] es firme». No lo es: sumando en cuadratura
  las cuatro incertidumbres declaradas salen ±3,9, así que el cero cae dentro de
  una sigma. E10 decía lo mismo con otras palabras («sigue exotérmica en todo el
  rango»). Lo que sí se sostiene, y ahora está escrito, es que la conclusión de
  diseño no depende del signo: a 0,2181 kW por kJ/mol, en todo el intervalo la
  reacción va de 1,5 kW cedidos a 0,2 absorbidos contra los +7,75 kW que el
  reactor necesita, así que hay que calentarlo en los dos extremos. La marca de
  irreversible tampoco dependía del signo: la propia entrada dice que se apoya en
  la química y en la práctica. (2) El ΔCp_rxn de R036 mezcla dos Cp de la misma
  correlación con distinto trato: el del salicílico está anclado a su valor
  medido (×1,113643) y el de la aspirina no, y entran con signo opuesto, así que
  el sesgo se suma en lugar de cancelarse. ΔCp a 335 K: −42,7 J/mol·K como está,
  −18,5 con la aspirina anclada por el factor del salicílico, −10,6 con el ~218
  del resumen de Xu; ΔH(373 K) pasa de −5,97 a −4,19 o −3,59. O sea que la
  dependencia con T está exagerada como en un factor dos. Es el hueco de E11, que
  ya decía que movería la corrección de Kirchhoff pero no que el sesgo fuera
  asimétrico. R037 no lo tiene, porque el Cp de la acetanilida sí está anclado.
  **No se cambió ningún Cp**: anclar la aspirina con el factor del salicílico
  sería estimar sobre una estimación, y los 218 son una cuenta sobre un resumen,
  que es exactamente lo que costó el ΔH de E1. 7 pruebas nuevas en
  `tests/test_e10_dh_de_la_aspirina_medido.py`, una de ellas se pondrá roja el día
  que E11 cargue el Cp medido, para que nadie olvide rehacer la tabla.
  (3) Tercer hallazgo del mismo tipo, en la curva de solubilidad de la aspirina:
  el trabajo del que sale el ancla **mide** una entalpía de disolución de
  11,1 ± 0,6 kJ/mol por calorimetría y dice que difiere significativamente de los
  22,9 de van't Hoff que se cargaron como pendiente. La elección cargada es la
  correcta, porque son magnitudes distintas —la de van't Hoff ES la pendiente de
  ln(S) frente a 1/T y la calorimétrica es el calor de disolución a dilución
  infinita, sin la dependencia con T de los coeficientes de actividad—, pero eso
  no estaba escrito en ningún sitio, así que quien abriera la fuente se encontraba
  el otro número sin explicación. Ahora está, con lo que cuesta: con 11,1 la curva
  daría 2,872 g/L a 5 °C en vez de 2,040 y el rendimiento del ejemplo bajaría de
  94,15 a 93,80 %, sin que ningún golden del catálogo lo delate, porque `aspirin`
  es el único ejemplo que lee esta curva. 2 pruebas más en
  `tests/test_e2_solubilidad_curva.py`. **Karma lo zanjó el 2027-01-01**,
  preguntado entre las dos: se queda van't Hoff.

- 2027-01-01 · E19 La prueba que faltaba, encontrada rompiendo el motor a
  propósito · rama `claude/auditoria-prueba-que-faltaba` · con `scipy` instalado
  (lo autorizó Karma) se pudo hacer lo que faltaba de la auditoría: romper cada
  línea de motor del Frente E y ver si su prueba se pone roja. Siete de ocho
  salieron rojas, y con las pruebas que les tocan por nombre: el lavado de E4
  (8 rojas), su tope de agua (1), la lectura de la curva de E2 (9), la torta de E7
  (21), su tope de licor (1), el parseo del `Tm:` (13) y el margen de 10 K del
  secador (2). Y de paso, devolverle al filtro del ejemplo el `solids_recovery`
  hilado a mano de antes de E7 pone 5 en rojo, así que ese número está vigilado.
  **Sobrevivió una**: quitar el `skip_ports=_WASH_PORTS` de `_pick_feed`, que es
  el arreglo que E4 anuncia en su commit, no rompe nada en los doce módulos que
  tocan separadores (comparado contra main limpio: los mismos 4 fallos de PySide6
  en los dos lados). La causa es de orden: `_pick_feed` coge la primera entrada
  con masa y composición, y todas las fixturas meten el lavado después de la
  alimentación. Con el lavado declarado primero, el filtro toma agua pura como
  alimentación y sale en pass-through. Quedan 3 pruebas que lo cubren, verdes
  sobre main y rojas con la rotura, por el motivo esperado. Solo pruebas.

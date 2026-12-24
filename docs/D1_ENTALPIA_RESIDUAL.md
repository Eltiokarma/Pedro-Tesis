# D1 — Entalpía residual de Peng-Robinson a alta presión

**Fecha:** 2026-12-24 · **Tarea:** D1 del `docs/ROADMAP.md` · **Base:**
`claude/zealous-johnson-qqt4r9-d2-axial` (PR #179, apilado sobre #167).
Código en `eos.py` (sección «Entalpía residual»), `stream_enthalpy.py`
(sección «Entalpía residual de Peng-Robinson para el vapor»),
`compressor_thermo.py` (`_real_gas_machine`) y el aviso
`[W-EOS-RESIDUAL]` de `flowsheet_solver._compute_awareness_warnings`.
Pruebas en `tests/test_eos_residual.py` y `tests/test_d1_residual_enthalpy.py`;
medición reproducible con `python tools/d1_impacto_residual.py`.

## 1. El problema

`stream_enthalpy.py` declaraba que su modelo no representa desviaciones de
presión: el vapor de cualquier mezcla era un gas ideal (salto de referencia
a 25 °C más ∫Cp_gi dT). El repo ya tenía `eos.py` (Peng-Robinson, usado por
el flash φ-φ), pero nadie le pedía la entalpía. A 80 bar, en el lazo de
metanol, el gas ideal se equivoca en decenas de kJ/kg.

## 2. Qué cambia

La referencia no cambia: gas ideal más el salto del modelo actual
(ΔH_f gas − líquido, o ΔH_vap en T_b) y líquido a 25 °C = 0, la convención
de A2 (`docs/A2_IF97_SOLVER.md`). A la **fase vapor** de las corrientes que
**no son agua pura** se le suma

    h = h_gi(T) + peso(p) · H^R(T, p, y_vapor)

con H^R de Peng y Robinson (1976), ec. 13, y la misma regla de mezcla de
van der Waals del flash (k_ij = 0):

    H^R = R·T·(Z − 1) + (T·da_m/dT − a_m)/(2√2·b_m) · ln[(Z + (1+√2)B)/(Z + (1−√2)B)]

| Caso | Modelo |
|---|---|
| Vapor de una mezcla (o de un compuesto que no es agua) con p > 5 bar | h_gi + peso·H^R, raíz de vapor (mayor Z) |
| p ≤ 5 bar | Sin cambio (peso 0) |
| Dos fases | Solo la parte vapor; su composición sale de `component_vapor_fractions` o, si no hay, de la fracción global |
| Líquido | Sin cambio (pregunta abierta, §8) |
| Agua pura en vapor | Sin cambio: ya va por IF97 con el desfase H_REF (A2); no se dobla |
| Mezcla con vapor de agua (smr_eq, reformer_whb, talara) | El agua entra a PR como un componente más |
| ΔH_vap manual (`delta_h_vap_override`) | Sin cambio, como en A2 |
| Partículas (especies con Cp de fase condensada) | No forman parte del vapor |
| Falta Tc, Pc u ω de alguna especie del vapor | Sin residual y aviso `[W-EOS-RESIDUAL]` (no se inventan constantes) |
| PR no tiene raíz de vapor: una sola raíz con V < V_c,PR = 3,951·b y T < Σ y_i·Tc_i (regla de Kay) | Sin residual y aviso: la corriente rotulada vapor es un líquido comprimido para la EOS |

El aviso va por el canal de conciencia física (`awareness_warnings`): se
muestra en el informe del solver y **no** cambia el estado del ejemplo.

### Activación: rampa de 5 a 10 bar

`peso(p) = 0` hasta 5 bar, `1` desde 10 bar y lineal entre ambos
(`stream_enthalpy.RESIDUAL_RAMP_BAR`). Se descartaron dos alternativas:

- **Siempre activo.** Movería además los goldens de hasta 18 ejemplos que
  solo tienen vapor a 1–5 bar (los hashes de T se redondean a 1e-6). La tabla de §3 muestra que
  ahí H^R vale como máximo 5,6 kJ/kg (vapores orgánicos casi saturados a
  1,5–1,6 bar: `nested_recycle`, `solvent_rec`) y el mayor efecto en un
  bloque es 10,6 kW, el 1,06 % del condensador E-102 de `solvent_rec`. Para
  aire o gases permanentes a 1 atm es ≤ 0,4 kJ/kg. Es del orden del error
  del ΔH_vap por Clausius-Clapeyron que usa el modelo. Queda como pregunta
  (§8).
- **Escalón en 10 bar.** Produce un salto de h en p del tamaño de
  H^R(10 bar). Se probó: en una expansión de metano de 10 a 9,9 bar el
  salto (2,7 kJ/kg) supera al Δh isentrópico real (≈ 1,6 kJ/kg) y la
  turbina «consumía» trabajo. Con la rampa la pendiente añadida es
  H^R(10 bar)/5 bar, muy por debajo de v = (∂h/∂p)_s, y esa expansión
  entrega trabajo (prueba `test_primera_ley_con_gas_real`).
- **Por ejemplo (bandera del diagrama).** `stream_enthalpy_kW` recibe una
  corriente, no el diagrama; la bandera tendría que viajar en cada
  corriente o en un estado global, y el inspector podría mostrar una h
  distinta de la del solver. Se descartó.

### Máquinas: compresor y expansor de gas real

`compressor_thermo.gas_machine_for_stream` evaluaba las tres entalpías de
la máquina (entrada, isentrópica y salida) a la presión de entrada: con
gas ideal da igual, con H^R no. Si la residual se aplica en algún extremo,
cada etapa se resuelve ahora a su presión, con la entropía residual de PR:

    ∫Cp_gi/T dT − R·ln(p₂/p₁) + S^R(T₂s, p₂) − S^R(T₁, p₁) = 0
    S^R = R·ln(Z − B) + (da_m/dT)/(2√2·b_m) · ln[(Z + (1+√2)B)/(Z + (1−√2)B)]

con el mismo peso que H^R. Como las etapas ya no son iguales, trabajo y
calor de interenfriado se suman etapa por etapa y
H_sal − H_ent = W_gas − Q_interenfriado se cumple a 1e-8 kW. Bajo 5 bar en
ambos extremos la máquina sigue por el camino de gas ideal, sin un bit de
cambio (por eso `axial_compressor` y `blower` no se movieron).

### Parámetros

- **Tc, Pc y ω:** los de `data/thermo_db.md` (sección «IDs» de cada
  componente), los mismos que ya usaban el flash φ-φ y `gate_eos.py`. Para
  las especies de los ejemplos de alta presión se compararon con las de
  CoolProp 8.1.0 (que toma las de sus ecuaciones de referencia): Tc dentro
  de 0,8 K, Pc dentro del 1,5 % (metanol 80,9 frente a 82,16 bar) y ω
  dentro de 0,011 (H₂S 0,090 frente a 0,101).

  | Especie | Tc [K] repo / CoolProp | Pc [bar] repo / CoolProp | ω repo / CoolProp |
  |---|---|---|---|
  | hydrogen | 33,15 / 33,14 | 12,90 / 12,96 | −0,219 / −0,219 |
  | nitrogen | 126,25 / 126,19 | 33,90 / 33,96 | 0,037 / 0,037 |
  | co | 132,95 / 132,86 | 35,00 / 34,98 | 0,045 / 0,050 |
  | co2 | 304,15 / 304,13 | 73,80 / 73,77 | 0,225 / 0,224 |
  | methane | 190,55 / 190,56 | 45,90 / 45,99 | 0,011 / 0,011 |
  | methanol | 512,55 / 513,38 | 80,90 / 82,16 | 0,566 / 0,565 |
  | ammonia | 405,55 / 405,56 | 112,80 / 113,63 | 0,250 / 0,256 |
  | ethylene | 283,05 / 282,35 | 50,40 / 50,42 | 0,089 / 0,087 |
  | water | 647,05 / 647,10 | 220,60 / 220,64 | 0,344 / 0,344 |
  | benzene | 562,15 / 562,02 | 48,90 / 49,06 | 0,211 / 0,211 |
  | toluene | 591,75 / 591,75 | 41,00 / 41,26 | 0,263 / 0,266 |
  | h2s | 373,55 / 373,10 | 89,90 / 89,99 | 0,090 / 0,101 |
  | ethane | 305,35 / 305,32 | 48,70 / 48,72 | 0,099 / 0,099 |

- **k_ij = 0** para todos los pares, igual que el flash: el repo no tiene
  parámetros binarios de PR con fuente. Pregunta abierta (§8).
- **Sin constantes:** en los 65 ejemplos solo faltan para `glucose`,
  `crude_oil`, `atmospheric_residue`, `limestone`, `quicklime` y `silica`,
  todas en corrientes a ≤ 1,5 bar (sin efecto). Sobre 5 bar no falta
  ninguna.

## 3. Medición previa: dónde importa

`tools/d1_impacto_residual.py` resuelve cada ejemplo con el modelo de
antes y evalúa, sobre ese estado, H^R de PR con **peso 1 a cualquier
presión** en el vapor de cada corriente. «ΔH^R» es Σ_sal ṁ·H^R − Σ_ent ṁ·H^R
del bloque con mayor valor absoluto (sin fuentes ni sumideros): lo que
movería su balance si nada más cambiara. Es estático; el cambio real tras
resolver está en §5. Ejemplos sin vapor fuera de agua pura no aparecen.

| Ejemplo | p máx. vapor [bar] | H^R máx. [kJ/kg] (corriente) | Bloque con mayor ΔH^R | ΔH^R [kW] | duty [kW] | % duty |
|---|---|---|---|---|---|---|
| ldpe | 2000,00 | −316,33 (S-eth-stage3-in) | K-103 | +6,236 | 11,172 | +55,82 |
| ammonia | 200,00 | +22,16 (S-2) | E-101 | +4,663 | 266,155 | +1,75 |
| haber_rec | 200,00 | −176,16 (S-gases) | V-101 | −21,089 | −255,658 | +8,25 |
| urea | 150,00 | −81,39 (S-CO2-stage4-hot) | E-CO2-4 | +3,334 | −13,213 | −25,23 |
| talara | 85,00 | −22,62 (C-syngas-enfriado) | F-RCA | −28,319 | 1857,449 | −1,52 |
| methanol | 80,30 | −47,10 (S-3) | R-101 | −20,974 | −778,887 | +2,69 |
| industrial | 80,00 | −70,28 (S-5) | E-103 | +147,642 | 0,000 | — |
| gas_sweet | 50,00 | −54,09 (S-gas-acido) | T-101 | +178,646 | 3405,309 | +5,25 |
| acetic | 35,00 | −4,63 (S-vap) | M-101 | +0,097 | 8,805 | +1,11 |
| hda_full | 31,00 | −57,46 (S-2) | F-101 | +219,102 | 8235,554 | +2,66 |
| hda | 25,00 | −13,98 (S-purga-H2) | F-101 | −2,313 | 409,275 | −0,57 |
| reformer_whb | 25,00 | −62,94 (S-frio) | E-202 | −808,677 | −10808,316 | +7,48 |
| smr_eq | 25,00 | −61,83 (S-mix) | M-101 | −8,039 | 7,288 | −110,30 |
| ethylene_crk | 12,00 | −19,89 (S-etileno) | K-101 | −0,256 | 11,343 | −2,25 |
| hno3 | 11,00 | −9,88 (A2-NH3-vap) | R-301 | −1,927 | −164,145 | +1,17 |
| gas_expander | 10,01 | −1,02 (S-aire-c) | K-101 | −2,809 | 1198,385 | −0,23 |
| quimpac | 7,00 | −5,71 (S-cl2-hp) | E-302 | +0,110 | −5,830 | −1,89 |
| air_sep | 6,00 | −1,63 (S-cool) | E-102 licuefacción externa | +0,049 | −13,463 | −0,37 |
| axial_compressor | 4,19 | −0,42 (S-aire-comb) | K-101 | −2,290 | 3489,362 | −0,07 |
| ethane_pfr | 2,00 | −3,19 (S-C2H6-k) | F-101 | +0,086 | 49,755 | +0,17 |
| solvent_rec | 1,61 | −5,55 (S-comp) | E-102 | +10,566 | −1000,803 | −1,06 |
| nested_recycle | 1,51 | −5,56 (S-rec-vap2) | M-101 | +9,074 | 0,000 | — |
| chloralkali_hcl | 1,50 | −1,50 (S-Cl2-wet-product) | V-101-MEM | −0,030 | 7,732 | −0,39 |
| sulfuric | 1,20 | −1,08 (S-SO2-k) | E-101T | −0,046 | −10,233 | +0,45 |
| blower | 1,16 | −0,29 (S-air-p) | FN-101 | −0,025 | 69,454 | −0,04 |
| cw_loop | 1,01 | −0,34 (S-humid-air) | CT-101 | −0,257 | 0,000 | — |
| beer | 1,01 | −0,96 (S-CO2) | V-101 | −0,002 | 0,500 | −0,43 |
| bread | 1,01 | −2,22 (S-vapor) | H-101 | −0,012 | 25,454 | −0,05 |
| cdu | 1,01 | −2,82 (S-kero-h) | T-101 | −3,292 | −1103,486 | +0,30 |
| cement | 1,01 | 0,00 (S-CO2-emit) | V-101 | +0,000 | −7,749 | −0,00 |
| cw_natural | 1,01 | −0,34 (S-humid-air) | CT-301 | −7,702 | 0,000 | — |
| dist_eth_az | 1,01 | −4,24 (S-vap-tope) | T-101 | −0,167 | 53,079 | −0,31 |
| distillation | 1,01 | −2,89 (S-4) | T-101 | −0,459 | 188,185 | −0,24 |
| ethanol | 1,01 | −1,03 (S-CO2) | V-101 | −0,008 | 1,822 | −0,43 |
| glass | 1,01 | +0,06 (S-CO2) | F-GLASS horno de fusión | +0,000 | 124,940 | +0,00 |
| rxn_flash_col | 1,01 | −2,56 (S-CO2-vapor) | V-101 | −0,096 | 31,274 | −0,31 |

Lectura:

- **Donde importa:** el metanol a 80 bar (`methanol`: −47,1 kJ/kg en el
  efluente del reactor, 2,7 % del duty del reactor; `industrial`: −70,3
  kJ/kg en S-5, 148 kW en el enfriador del efluente), el amoníaco a 200
  bar, la urea a 150 bar, el LDPE (etileno supercrítico a 159 y 2000 bar),
  el gas ácido a 50 bar y las corrientes de reformado a 25 bar con mucho
  vapor de agua. En HDA el efecto es chico (≤ 2,7 % del horno en
  `hda_full`) porque el gas es casi todo H₂ a 25–31 bar.
- **El H^R positivo de `ammonia`** (+22 kJ/kg en S-2) es del hidrógeno:
  muy por encima de su temperatura de Boyle, H^R > 0.
- **A ≤ 5 bar** H^R no pasa de 5,6 kJ/kg ni de 10,6 kW por bloque (1,06 %
  del duty), y se deja fuera (§2).
- `hda` S-2 (tolueno a 200 °C y 25 bar; p_sat ≈ 7,5 bar por Antoine) y S-8
  (benceno a 85 °C y 25 bar; p_sat ≈ 1,2 bar) están rotuladas vapor pero
  son líquidos comprimidos: PR solo encuentra una raíz de líquido
  (Z = 0,087 y 0,078) y H^R valdría −316 y −386 kJ/kg, casi el calor
  latente. Ahí no se suma la residual (se duplicaría el latente que el
  rótulo ya omite) y el solver avisa `[W-EOS-RESIDUAL]`. El dato del
  ejemplo queda para Karma (§8).

## 4. Verificación

| Comprobación | Clasificación | Resultado |
|---|---|---|
| H^R = −R·T²·Σ y_i (∂ln φ_i/∂T)_p,y con los φ_i de `fugacity_coeff_mix` (el código del flash), diferencia central con δT = 0,01 K; metano a 300 K y 80 bar, S-3 de `methanol` y S-gases de `haber_rec` | Caso límite analítico (identidad termodinámica) | Error relativo < 1e-6 |
| S^R = (H^R − R·T·Σ y_i ln φ_i)/T en los mismos tres estados | Caso límite analítico | Error < 1e-9·\|H^R\| |
| H^R → 0 a 1 Pa | Caso límite analítico | \|H^R\| < 1e-3 J/mol |
| Backend PR de CoolProp 8.1.0 con sus Tc, pc y ω: CH₄ (300 y 500 K, 80 bar), N₂ (300 K, 80 bar), CO₂ (400 K, 50 bar), H₂ (500 K, 80 bar) y mezclas CH₄/H₂ 0,3/0,7 (500 K, 80 bar) y CH₄/CO₂ 0,6/0,4 (350 K, 50 bar, k_ij = 0) | Comparación entre simuladores (ejecutada) | H^R y S^R dentro de 1,4e-4 relativo; la diferencia es R (8,314 en el repo, 8,314462618 en CoolProp) |
| Primera ley de la máquina de gas real (10→80, 5→9,9, 80→10 y 10→9,9 bar) e isentrópica con η = 1 | Caso límite analítico | Cierre < 1e-8 kW; Δs < 1e-7 kJ/kg·K |

Valores de CoolProp (copiados en `tests/test_eos_residual.py`):

| Estado | H^R repo [J/mol] | H^R CoolProp PR [J/mol] | Relativo |
|---|---|---|---|
| CH₄ 300 K, 80 bar | −1427,724 | −1427,821 | −6,8e-5 |
| CH₄ 500 K, 80 bar | −508,572 | −508,609 | −7,2e-5 |
| N₂ 300 K, 80 bar | −526,539 | −526,578 | −7,4e-5 |
| CO₂ 400 K, 50 bar | −1305,240 | −1305,312 | −5,6e-5 |
| H₂ 500 K, 80 bar | +45,766 | +45,760 | +1,4e-4 |
| CH₄/H₂ 0,3/0,7, 500 K, 80 bar | −56,132 | −56,144 | −2,2e-4 |
| CH₄/CO₂ 0,6/0,4, 350 K, 50 bar | −1030,040 | −1030,100 | −5,8e-5 |

(Para la mezcla CH₄/H₂ la tolerancia de la prueba es 3e-4: el H^R es
pequeño frente a sus dos términos, que se cancelan.) CoolProp entrega S^R a
(T, ρ); se compara con S^R(T, p) − R·ln Z. Para el metanol el backend PR
de CoolProp no coincide (−0,3 % a 300 K, +0,7 % a 500 K): no usa la
misma función α que Peng-Robinson 1976 para ese fluido. No se investigó
más y no se usa en las pruebas.

**Error del modelo PR frente a ecuaciones de referencia.** Las
ecuaciones de referencia que CoolProp implementa (Setzmann y Wagner 1991
para CH₄; Span y Wagner 1996 para CO₂; Span et al. 2000 para N₂; Leachman
et al. 2009 para H₂) son las mismas que usa NIST REFPROP. No es validación
experimental, pero mide cuánto se aparta PR:

| Estado | PR [J/mol] | Referencia [J/mol] | PR − ref |
|---|---|---|---|
| CH₄ 300 K, 80 bar | −1427,7 | −1284,3 | +11,2 % |
| CH₄ 500 K, 80 bar | −508,6 | −423,6 | +20,1 % |
| N₂ 300 K, 80 bar | −526,5 | −450,2 | +16,9 % |
| CO₂ 400 K, 50 bar | −1305,2 | −1161,6 | +12,4 % |
| H₂ 500 K, 80 bar | +45,8 | +119,5 | −61,7 % |

PR sobrestima \|H^R\| de los gases livianos en 11–20 % y subestima el H^R
positivo del H₂ (es un efecto pequeño: 23 frente a 59 kJ/kg). Frente al
gas ideal (H^R = 0, error de 100 %) es una mejora de un orden de magnitud,
pero no es de precisión de tablas.

**Agua en mezclas (PR frente a IF97).** El vapor de agua de las mezclas
pasa por PR. Desviación de IF97 tomada como h(T, p) − h(T, 0,1 kPa) con
`steam_tables`:

| T [°C] | p [bar] | IF97 [kJ/kg] | PR [kJ/kg] |
|---|---|---|---|
| 200 | 10 | −51,8 | −28,7 |
| 300 | 20 | −52,7 | −42,6 |
| 450 | 60 | −81,3 | −86,6 |

PR subestima la desviación del agua cerca de la saturación. Aun así, en
los equipos que juntan vapor de agua pura (IF97) con mezclas (A2.4:
`smr_eq` M-101, `talara` R-SMR) la diferencia entre ambos lados se achica.

**Lo que no se pudo hacer.** NIST WebBook (Fluid Properties) no es
accesible desde este entorno (el proxy devuelve 403 para
`webbook.nist.gov`), y no hay en el entorno una copia de Smith, Van Ness y
Abbott ni de Poling, Prausnitz y O'Connell para reproducir un ejemplo
resuelto con su página. No se cita ninguno. La reproducción de un ejemplo
publicado queda pendiente (D1.3).

## 5. Goldens movidos (18 de 65)

Se regeneró `data/examples/_golden.json` con `python export_examples.py`
y se comprobó que **solo** cambian estas 18 claves; las otras 47 quedan
byte-idénticas. Los 18 son exactamente los ejemplos con vapor de una
mezcla sobre 5 bar. `sum_duty` es una suma con signo de duties distintos:
su porcentaje no es una medida física; la explicación está en la tabla
por bloque.

| Ejemplo | Campo | Golden anterior | Golden nuevo | Cambio |
|---|---|---|---|---|
| acetic | hash_temperature | `922501dfd081b0e3` | `05c00958e253ced9` | — |
| acetic | sum_abs_temperature | 1 383,654577 | 1 384,013302 | +0,03 % |
| acetic | sum_duty | −100,043417 | −99,946313 | +0,10 % |
| air_sep | hash_temperature | `0b694b78182fe2ca` | `9dde32a9d80baaab` | — |
| air_sep | max_energy_imbalance | 4,075331 | 4,075328 | −0,00 % |
| air_sep | sum_abs_temperature | 836,245095 | 836,40435 | +0,02 % |
| air_sep | sum_duty | −10,244389 | −10,244391 | −0,00 % |
| ammonia | hash_temperature | `3f9e11580e5973cf` | `d8c999341274e1ed` | — |
| ammonia | max_energy_imbalance | 630,743253 | 636,540416 | +0,92 % |
| ammonia | sum_abs_temperature | 1 272,068237 | 1 274,308867 | +0,18 % |
| ammonia | sum_duty | 369,675457 | 375,47262 | +1,57 % |
| ethylene_crk | hash_temperature | `cea06626e9e195b2` | `6d32403740a0eaf4` | — |
| ethylene_crk | sum_abs_temperature | 2 482,783207 | 2 485,280748 | +0,10 % |
| ethylene_crk | sum_duty | 83,663904 | 83,297106 | −0,44 % |
| gas_expander | ISBL | 4 177 888,41 | 4 179 961,51 | +0,05 % |
| gas_expander | hash_temperature | `5332fe2a7da03a9b` | `20c92185e41b603d` | — |
| gas_expander | max_energy_imbalance | 629,151993 | 629,189228 | +0,01 % |
| gas_expander | sum_abs_temperature | 239,684368 | 240,849029 | +0,49 % |
| gas_expander | sum_duty | 584,145943 | 584,228642 | +0,01 % |
| gas_sweet | sum_duty | 4 448,501382 | 4 627,147407 | +4,02 % |
| haber_rec | hash_temperature | `9e5aa6683e216c43` | `5f9b47866c91817d` | — |
| haber_rec | **overall_status** | **ok** | **warning** | — |
| haber_rec | sum_abs_temperature | 1 554,899669 | 1 557,235459 | +0,15 % |
| haber_rec | sum_duty | −60,872571 | −60,280226 | +0,97 % |
| hda | hash_temperature | `210d857407ce2068` | `fc17a1b37cbe4801` | — |
| hda | sum_abs_temperature | 2 211,158784 | 2 211,593114 | +0,02 % |
| hda | sum_duty | 70,514349 | 69,792467 | −1,02 % |
| hda_full | hash_temperature | `14b3a160c4d79476` | `5a0a5c06d2a3ad8f` | — |
| hda_full | sum_abs_temperature | 4 062,335205 | 4 072,919637 | +0,26 % |
| hda_full | sum_duty | 633,146305 | 625,056339 | −1,28 % |
| hno3 | hash_temperature | `ac4bff5fbf60d8ac` | `b84c7d42b929f782` | — |
| hno3 | sum_abs_temperature | 4 226,893785 | 4 229,327612 | +0,06 % |
| hno3 | sum_duty | −585,899415 | −586,028884 | −0,02 % |
| industrial | ISBL | 244 101 768,95 | 244 101 849,71 | +0,00 % |
| industrial | hash_mass_flow | `c6cdb7fd72e9c020` | `38c761b7083f74f3` | — |
| industrial | hash_temperature | `99660ffe0c6fdf9a` | `67621d3ebd413d15` | — |
| industrial | sum_abs_mass_flow | 16 934 897,55 | 16 046 330,83 | −5,25 % |
| industrial | sum_abs_temperature | 2 854,347933 | 2 855,464968 | +0,04 % |
| industrial | sum_duty | −3 824,485019 | −3 810,704707 | +0,36 % |
| ldpe | hash_temperature | `6d595f5cba1adcab` | `73ba00aa9bef2095` | — |
| ldpe | sum_abs_temperature | 1 769,31613 | 1 762,01457 | −0,41 % |
| ldpe | sum_duty | −5,375518 | −7,557162 | −40,58 % |
| methanol | hash_temperature | `9ecd64e1a8530cf3` | `e825f1282de06b97` | — |
| methanol | sum_abs_temperature | 1 068,755131 | 1 069,648108 | +0,08 % |
| methanol | sum_duty | −509,726205 | −505,894387 | +0,75 % |
| quimpac | hash_temperature | `1eaf7bf0ea83036f` | `d99482b623547b2d` | — |
| quimpac | sum_abs_temperature | 1 764,186094 | 1 766,097731 | +0,11 % |
| quimpac | sum_duty | 11,636201 | 11,634854 | −0,01 % |
| reformer_whb | ISBL | 21 515 967,35 | 21 794 058,08 | +1,29 % |
| reformer_whb | sum_duty | −14 188,996669 | −15 132,321178 | −6,65 % |
| smr_eq | hash_temperature | `34571c5ed7bfa51b` | `fd912c5d19fa372b` | — |
| smr_eq | sum_abs_temperature | 2 272,651726 | 2 274,500532 | +0,08 % |
| smr_eq | sum_duty | −20,970836 | −21,38065 | −1,95 % |
| talara | ISBL | 50 957 046,24 | 50 956 787,25 | −0,00 % |
| talara | hash_temperature | `2d9a7b8de2e30675` | `cf16c0cb443f1cf6` | — |
| talara | sum_abs_temperature | 18 648,975083 | 18 644,453038 | −0,02 % |
| talara | sum_duty | 6 235,624528 | 6 227,815148 | −0,13 % |
| urea | hash_temperature | `f101bd8b85f029d1` | `8bfe9252a1aaf5bd` | — |
| urea | sum_abs_temperature | 1 703,302596 | 1 712,990942 | +0,57 % |
| urea | sum_duty | 28,568839 | 27,637917 | −3,26 % |

### Duties de bloque que cambiaron (kW, |Δ| ≥ 0,1 kW)

| Ejemplo | Bloque | Anterior | Nuevo | Explicación física |
|---|---|---|---|---|
| methanol | R-101 (reactor de síntesis, 80 bar) | −778,89 | −799,86 | El efluente S-3 (260 °C; CO, H₂ y 33 % molar de metanol) tiene H^R = −47,1 kJ/kg y la alimentación S-2 (230 °C) +0,15: el reactor cede 21,0 kW más. |
| methanol | E-102 (caldera de recuperación del efluente) | −312,77 | −291,86 | Su salida S-4-hot (200 °C) no tiene fase declarada y el modelo la evalúa como líquido, sin residual: los 20,9 kW de H^R de S-3 se restan enteros del calor que hay que retirar. |
| methanol | K-101 | 738,19 | 741,96 | Compresión de gas de síntesis a 80,3 bar con S^R y H^R: la descarga sale 0,9 K más caliente (169,6 °C). |
| industrial | E-304 (aeroenfriador del agua de enfriamiento) | −2 656,08 | −2 508,44 | E-103 enfría el efluente de metanol S-5 (251,9 °C, 80 bar, H^R = −70,3 kJ/kg) hasta S-6 (40 °C, dos fases) con agua de enfriamiento, cuyo caudal sale del balance: hacen falta 147,6 kW menos y el agua baja de 4 011 350 a 3 788 374 t/a (−5,56 %; es el −5,25 % de `sum_abs_mass_flow`). E-304, que devuelve esa agua de 35 a 30 °C, retira los mismos 147,6 kW menos. |
| industrial | R-101 | −4 309,92 | −4 452,06 | El reactor cede 142,1 kW más (residual del efluente). Ese calor genera más vapor de media: 17 780 → 18 257 t/a, y por eso cambian F-301 (+37,0 kW), E-306 (−9,8 kW) y P-302 (−0,5 kW). |
| industrial | K-101, E-101, V-201, PCV-203 | 2 657,99; −565,65; −146,69; 0 | 2 670,43; −586,07; −158,24; 1,05 | Compresor de gas real, posenfriador a 80 bar, separador del lazo y la válvula de purga de 79 bar a baja presión (efecto Joule-Thomson: con T de salida fijada, la válvula pide 1,05 kW). |
| ammonia | K-101, E-101, R-101, E-102 | 827,20; 266,16; −92,59; −631,10 | 837,86; 268,32; −95,02; −635,69 | Lazo a 200 bar rico en H₂: H^R > 0 en caliente y < 0 en frío; el compresor de gas real pide 1,3 % más. |
| haber_rec | F-101 (horno), V-101, M-101, R-101, K-101 | 201,90; −255,66; 0,21; −78,92; 86,17 | 222,29; −276,75; 4,39; −82,44; 87,28 | La mezcla S-mix (48 °C, 200 bar, 41 % másico de NH₃) tiene H^R = −126 kJ/kg y S-precal (400 °C) −19: el horno pide 10 % más. |
| ldpe | K-101, K-102, K-103, E-COMP-1/2/3, R-101, V-101 | 11,17 / 11,17 / 11,17; … | 10,97 / 8,85 / 15,09; … | Etileno de 1 a 2000 bar. Entre 13 y 159 bar el gas real se comprime con menos trabajo (Z < 1); de 159 a 2000 bar con más (Z > 1 a densidad de líquido). PR a 2000 bar está muy fuera de su zona de ajuste: el número es indicativo (§6). |
| urea | K-102…K-104, E-CO2-2…4 | 4,65 c/u; −4,41 / −4,41 / −13,21 | 4,53 / 4,32 / 3,49; −4,80 / −5,68 / −10,03 | CO₂ en cuatro etapas hasta 150 bar: la última etapa (43→150 bar) pide 25 % menos por la compresibilidad. |
| gas_sweet | T-101 (absorbedora de aminas, 50 bar) | 3 405,31 | 3 583,96 | El gas ácido entra con H^R = −54,1 kJ/kg y el dulce sale con −52,7: el cierre de la columna absorbe 178,6 kW. |
| reformer_whb | H-201, E-201, E-202 | 36 162; −39 543; −10 808 | 36 754; −40 270; −11 617 | Vapor de proceso con metano a 25 bar: S-frio (160 °C, 73 % másico de agua) tiene H^R = −62,9 kJ/kg. Ver §6: esa corriente está bajo su punto de rocío. |
| hda_full | F-101, E-102, V-101, E-102T, R-101, K-101/102 | 8 235,6; 99,7; −5 200,2; −3 361,1; … | 8 453,8; −71,8; −5 241,8; −3 376,4; … | El horno calienta S-2 (340 °C, 31 bar, H^R = −57,5 kJ/kg) a 620 °C (−3,1): +218 kW. En el intercambiador alimentación-efluente E-101 (duty fijado en 0), calentar S-2 hasta 340 °C cuesta más con gas real, así que el efluente S-4b sale más caliente (493,7 → 503,7 °C); E-102 lo enfría hasta S-5-hot, sin fase declarada (evaluada como líquido), y su duty pasa de +99,7 a −71,8 kW. |
| hda | F-101, E-102, V-101 | 409,28; −529,72; −95,54 | 406,87; −527,63; −96,35 | Gas casi todo H₂ a 25 bar: efecto < 1 %. S-2 y S-8 no llevan residual (líquido para PR, aviso). |
| smr_eq | M-101, F-101, R-101 | 7,29; 141,16; 290,94 | −0,91; 147,32; 292,70 | La mezcla vapor + metano a 25 bar (S-mix, H^R = −61,8 kJ/kg) ahora lleva desviación de gas real como el vapor puro de IF97 que entra: el «duty» espurio del mezclador (A2.4) baja de 7,29 a −0,91 kW. |
| talara | F-RCA, E-RCA, E-SYNGAS, V-SYNGAS-AGUA, R-WGS, K-H2-BOOST, … | 1 857,4; −3 180,8; −627,6; −559,9; −1 431,0; 201,0 | 1 829,1; −3 153,2; −639,6; −546,9; −1 434,4; 204,0 | Hidrógeno y gas de síntesis a 20–85 bar. R-SMR casi no cambia (+0,07 kW): A2.4 queda acotado. |
| ethylene_crk | K-101, E-103, T-101 | 11,34; −5,39; 3,53 | 11,20; −5,73; 3,64 | Gas craqueado comprimido a 12 bar. |
| hno3 | R-301, E-501, R-401 | −164,15; 144,03; −176,15 | −166,82; 145,22; −174,71 | NO_x y NH₃ a 11 bar. |
| gas_expander | K-101, TB-101 | 1 198,39; −491,39 | 1 199,13; −492,05 | Aire comprimido a 10 bar (H^R = −1 kJ/kg). |
| acetic | M-101 | 8,81 | 8,89 | CO a 35 bar. |

Los cambios de `quimpac` (Cl₂ a 7 bar, peso 0,4) y `air_sep` (6 bar, peso
0,2) son de centésimas de kW.

### haber_rec pasa de `ok` a `warning`

V-102 reparte S-gases (40 °C, 200 bar) entre el reciclo (200 bar) y la
purga, que sale a 1,013 bar hacia la atmósfera con T fijada en 40 °C. Con
gas real, la purga adiabática se enfriaría por Joule-Thomson hasta
−24,5 °C; el solver respeta la T declarada, le asigna a V-102 un duty de
0,28 kW y emite el aviso de energía que cambia el estado. El aviso es
físico. Pero su tamaño viene de un dato del ejemplo: S-gases lleva 49,6 %
másico (33 % molar) de NH₃ a 200 bar, una presión parcial de 66 bar frente
a la p_sat del NH₃ a 40 °C de 15,5 bar (Antoine de `thermo_db`). En el
separador V-101 ese amoníaco ya habría condensado; con un vapor de
separador coherente el enfriamiento sería mucho menor. No se cambia el
ejemplo (es un dato, pregunta para Karma en §8). La prueba
`tests/test_wegstein_vectorial.py::test_recycle_converge_a_5000` pide
ahora exactamente esos dos avisos.

### Barrido físico

`python gate_physical_examples.py`: 65/65, con 8 ejemplos en `warning`
(los 7 de antes más `haber_rec`).

## 6. Limitaciones

- **Solo el vapor.** El líquido sigue con Cp integrado a presión
  constante; a 80–200 bar su desviación (v − T·∂v/∂T)·Δp no se representa.
- **k_ij = 0.** Para H₂–CH₄, CO₂–CH₄ o NH₃–H₂ hay binarios de PR
  publicados; sin ellos el error de mezcla se suma al de §4.
- **PR fuera de su zona.** `ldpe` lleva etileno a 2000 bar (densidad de
  líquido); PR sin traslación de volumen es poco fiable ahí.
- **Estados metaestables.** La EOS no decide la fase: si la corriente está
  rotulada vapor y la cúbica tiene raíz de vapor, se usa. `reformer_whb`
  S-frio (160 °C, 25 bar) tiene una presión parcial de agua de 18,2 bar
  frente a p_sat = 6,2 bar (IF97); `haber_rec` S-gases, ver §5. Su H^R es
  el de un vapor sobresaturado. Las corrientes sin raíz de vapor (`hda`
  S-2, S-8) se avisan.
- **Referencia por T_b.** Cuando no hay ΔH_f de las dos fases, el salto de
  referencia usa ΔH_vap en T_b, que llega al vapor saturado real a 1 atm,
  no al gas ideal. Sumarle H^R sobre 5 bar cuenta dos veces H^R(T_b,
  1 atm), del orden del 1 % del latente.
- **Inspector.** La «h específica» ya incluye H^R (es la misma función que
  el solver), pero la densidad y el caudal volumétrico siguen siendo de gas
  ideal (Z = 1): en S-3 de `methanol` PR da Z = 0,976.

## 7. Capturas

Inspector de S-3 de `methanol` (260 °C, 80 bar), sección «Propiedades»:
la h específica pasa de 1203,9 a 1156,8 kJ/kg (−47,1 = H^R).

- `docs/capturas/d1_corriente_antes_claro.png`, `…_despues_claro.png`,
  `…_antes_oscuro.png`, `…_despues_oscuro.png`

Informe del solver de `hda`: la tarjeta «Conciencia física del solver»
lista los dos `[W-EOS-RESIDUAL]` (antes no existía); el estado sigue
«Convergió».

- `docs/capturas/d1_informe_antes_claro.png`, `…_despues_claro.png`,
  `…_antes_oscuro.png`, `…_despues_oscuro.png`

Generadas con `tools/capturas_d1.py` (offscreen, `widget.grab()`, sin
estilos nuevos); el «antes» importa los módulos de la rama base con
`--raiz`.

## 8. Preguntas abiertas (para el roadmap)

1. ¿Activar H^R a cualquier presión? Movería los goldens de hasta 18
   ejemplos más, a 1–5 bar, por efectos ≤ 1,1 % del duty.
2. ¿Extender la residual al líquido (y a la entalpía de mezcla)?
3. ¿Incorporar k_ij de PR con fuente (p. ej. tablas de Knapp et al. o de
   la DECHEMA) para los pares de los lazos de H₂, CO₂ y NH₃?
4. Datos de ejemplos: `hda` S-2 y S-8 (rotuladas vapor, son líquidos
   comprimidos), `haber_rec` S-gases (NH₃ sobresaturado en el vapor del
   separador) y `reformer_whb` S-frio (bajo su punto de rocío). Es la
   misma familia que «ejemplos con vapor bajo saturación» de A2.

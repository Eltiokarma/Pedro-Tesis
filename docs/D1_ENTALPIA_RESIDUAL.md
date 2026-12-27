# D1 — Entalpía residual de Peng-Robinson a alta presión

**Fecha:** 2026-12-24 · **Tarea:** D1 del `docs/ROADMAP.md` · **Base:**
`main` (se escribió sobre `claude/zealous-johnson-qqt4r9-d2-axial`, PR #179,
ya mergeado; los goldens de `main` son los mismos de esa base).
Código en `eos.py` (sección «Entalpía residual»), `stream_enthalpy.py`
(sección «Entalpía residual de Peng-Robinson para el vapor»),
`compressor_thermo.py` (`_real_gas_machine`), `cooling_tower.py`
(residual del aire húmedo en el balance de la torre) y el aviso
`[W-EOS-RESIDUAL]` de `flowsheet_solver._compute_awareness_warnings`.
Pruebas en `tests/test_eos_residual.py`, `tests/test_d1_residual_enthalpy.py`,
`tests/test_d1_3_caso_publicado.py` (D1.3, §4.1) y
`tests/test_eos_residual_publicado.py` (§4.2);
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

    h = h_gi(T) + H^R(T, p, y_vapor)

con H^R de Peng y Robinson (1976), ec. 13, y la misma regla de mezcla de
van der Waals del flash (k_ij = 0):

    H^R = R·T·(Z − 1) + (T·da_m/dT − a_m)/(2√2·b_m) · ln[(Z + (1+√2)B)/(Z + (1−√2)B)]

| Caso | Modelo |
|---|---|
| Vapor de una mezcla (o de un compuesto que no es agua), a cualquier presión | h_gi + H^R, raíz de vapor (mayor Z) |
| Sin presión (`pressure_bar` ausente o ≤ 0) | Sin cambio (gas ideal) |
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

### Activación: a toda presión (decisión de Karma, 2026-12-24)

H^R se suma **entera a cualquier presión**, sin umbral ni peso. El gas
ideal es el límite p → 0 de H^R y H^R es continua en p, así que no hace
falta ningún corte: a 1 atm el término es pequeño (≤ 5,6 kJ/kg en los 65
ejemplos, §3) y el modelo es uno solo en todo el rango.

Historia. La primera versión de este PR aplicaba
`h = h_gi + peso(p)·H^R`, con peso 0 hasta 5 bar, 1 desde 10 bar y lineal
entre ambos, para no mover los goldens de los ejemplos que solo tienen
vapor a 1–5 bar. La rampa nació porque un **escalón** en 10 bar producía
un salto de h en p del tamaño de H^R(10 bar): en una expansión de metano
de 10 a 9,9 bar el salto (2,7 kJ/kg) superaba al Δh isentrópico real
(≈ 1,6 kJ/kg) y la turbina «consumía» trabajo. Sin escalón ni rampa ese
problema no existe; `test_pasos_chicos_cerca_de_5_y_10_bar` comprime y
expande metano ±0,1 bar a ambos lados de 5 y de 10 bar: el trabajo tiene
el signo de Δp, el trabajo isentrópico vale v·Δp (v del gas real, con el
Z de PR a la presión media) dentro del 0,1 % y la primera ley de la
máquina cierra a 1e-8 kW. Karma decidió quitar la rampa y aceptar los
goldens que se mueven, justificados en §5.

Se descartó también una **bandera por ejemplo**: `stream_enthalpy_kW`
recibe una corriente, no el diagrama; la bandera tendría que viajar en
cada corriente o en un estado global, y el inspector podría mostrar una h
distinta de la del solver.

### Máquinas: compresor y expansor de gas real

`compressor_thermo.gas_machine_for_stream` evaluaba las tres entalpías de
la máquina (entrada, isentrópica y salida) a la presión de entrada: con
gas ideal da igual, con H^R no. Si la residual se aplica en algún extremo,
cada etapa se resuelve ahora a su presión, con la entropía residual de PR:

    ∫Cp_gi/T dT − R·ln(p₂/p₁) + S^R(T₂s, p₂) − S^R(T₁, p₁) = 0
    S^R = R·ln(Z − B) + (da_m/dT)/(2√2·b_m) · ln[(Z + (1+√2)B)/(Z + (1−√2)B)]

Como las etapas ya no son iguales, trabajo y calor de interenfriado se
suman etapa por etapa y H_sal − H_ent = W_gas − Q_interenfriado se cumple
a 1e-8 kW. El camino de gas ideal queda solo para los gases sin
residual (agua pura, especies sin constantes, ΔH_vap manual); por eso
ahora también se mueven `axial_compressor` y `blower` (§5.2). A 1–4 bar
el trabajo con residual difiere del de gas ideal en menos del 1 %
(`test_baja_presion_tiende_al_gas_ideal`).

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
  todas en corrientes a ≤ 1,5 bar. Como la residual ya rige a toda
  presión, esas corrientes siguen con gas ideal y llevan el aviso
  `[W-EOS-RESIDUAL]` (§5.3). Sobre 5 bar no falta ninguna.

## 3. Medición previa: dónde importa

`tools/d1_impacto_residual.py` resuelve cada ejemplo con el modelo de
antes y evalúa, sobre ese estado, H^R de PR **a cualquier presión** (como
el modelo final) en el vapor de cada corriente. «ΔH^R» es Σ_sal ṁ·H^R − Σ_ent ṁ·H^R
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
  del duty). Ahora también se suma (§2); el efecto tras resolver está en
  §5.2.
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
| Continuidad en p: h(T, p) − h_gi = H^R de PR a 1,013, 5, 7,5 y 10 bar; pendiente local en 5 y 10 bar; H^R(1e-6 bar) → 0 | Caso límite analítico | Igualdad a 1e-9 kJ/kg; \|H^R(1e-6 bar)\| < 1e-5 kJ/kg |
| Pasos de ±0,1 bar de metano alrededor de 5 y de 10 bar (compresión y expansión, η = 0,75) | Caso límite analítico (dh_s = v·dp) | Signo de W igual al de Δp; W_isen = v·Δp ± 0,1 %; cierre < 1e-8 kW |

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

### 4.1 Caso publicado (D1.3, 2026-12-25)

Pruebas en `tests/test_d1_3_caso_publicado.py`. Son dos preguntas
distintas: si nuestra PR reproduce un H^R publicado que se calculó con PR
(verificación de la implementación) y cuánto se aparta PR de una ecuación
de referencia (error del modelo).

**Fuentes.**

| | Caso | Dónde se leyó | Alcance |
|---|---|---|---|
| A | Oxígeno con PR: Sandler y Furst, *Chemical, Biochemical, and Engineering Thermodynamics*, 6.ª ed., Table 6.4-4; ec. 6.4-29 (H) y 6.4-30 (S); Tc = 154,6 K, Pc = 5,046 MPa, ω = 0,021 (Table 6.6-1) | Repositorio de material del libro, mantenido por el autor: [emfurst/cbet6e](https://github.com/emfurst/cbet6e), commit `6fcde0a`, `code/ch6/PR_properties_table_O2_example.ipynb` y `code/ch6/output/Table_6.4-4.csv` | Publicación del autor en línea. No se abrió el libro impreso. |
| B | n-Butano a 500 K y 50 bar: Smith, Van Ness y Abbott, Example 13.5 y Table 13.7; Tc = 425,1 K, Pc = 37,96 bar, ω = 0,200 | **Fuente secundaria:** transcripción en las pruebas de [RickyKimani/zfactor](https://github.com/RickyKimani/zfactor), commit `0d2360d`, `cubic/residual_test.go` y `substance/table.go` | No se abrió el libro; la transcripción no da página ni edición. |

**Tolerancias.** Salen del redondeo de cada fuente. En A, medio dígito
impreso (Z ± 0,00005; H ± 0,005 J/mol), y el doble al restar dos celdas.
En B, el libro redondea Tr = 1,176, Pr = 1,317 y Z a cuatro cifras;
propagar esos redondeos por la fórmula de PR da una cota de 0,14 % en Z,
0,29 % en H^R y 0,31 % en S^R. La transcripción usa 0,1 % en su propia
prueba, y ese dato se conocía al fijar la cota; nuestro resultado también
cumple ese 0,1 %.

**A. Oxígeno: reproducción publicada.** El cero de H es el gas ideal a
25 °C, así que la columna de 25 °C es H^R sin ninguna otra contribución. En
las demás temperaturas se compara H(T, p) − H(T, 1 bar), donde el Cp de gas
ideal se cancela. Parte de la columna de 25 °C (H^R en J/mol):

| p [bar] | Z libro | Z repo | H^R libro | H^R repo (R = 8,314) | Diferencia | H^R repo con la R del libro |
|---|---|---|---|---|---|---|
| 1 | 0,9991 | 0,9991 | −9,45 | −9,45 | 0,00 | −9,45 |
| 10 | 0,9910 | 0,9910 | −93,96 | −93,95 | +0,01 | −93,96 |
| 50 | 0,9603 | 0,9603 | −456,33 | −456,30 | +0,03 | −456,33 |
| 100 | 0,9348 | 0,9348 | −869,48 | −869,43 | +0,05 | −869,48 |

Los 143 estados de la tabla (13 presiones, 11 temperaturas) coinciden a
5e-16 en Z y a 3e-12 J/mol en H contra el CSV de precisión completa, una vez
aplicado el cociente de las R (8,31446…/8,314 = 1 + 5,6e-5). Sin ese
cociente la diferencia máxima es 0,19 J/mol (−100 °C, 100 bar). La prueba
guarda 39 de esos estados. Con las constantes del repo (Tc = 154,55 K,
Pc = 50,40 bar, ω = 0,022) la diferencia no pasa del 0,2 %.

**B. n-Butano: reproducción publicada, por fuente secundaria.**

| Fila | Z | H^R [J/mol] | S^R [J/(mol·K)] |
|---|---|---|---|
| Table 13.7, PR | 0,6907 | −4988 | −7,426 |
| Repo, constantes de la fuente | 0,6909 (+0,03 %) | −4984,7 (−0,07 %) | −7,421 (−0,07 %) |
| Repo, además con Tr = 1,176 y Pr = 1,317 | 0,6907 (0,00 %) | −4987,5 (−0,01 %) | −7,425 (−0,01 %) |
| Repo, constantes de `thermo_db` (425,15 K; 38,0 bar; 0,200) | 0,6911 (+0,05 %) | −4980,9 (−0,14 %) | −7,415 (−0,15 %) |

La diferencia de 3,3 J/mol se explica casi toda por el redondeo de Tr y Pr
en el libro. La tabla trae también van der Waals (−3937 J/mol), RK (−4505)
y SRK (−4824). No se comparan con PR: la prueba resuelve cada una con su
propia ecuación, fuera de `eos.py`, y las cuatro filas salen dentro de la
misma cota. Eso hace improbable un error de copia, pero no sustituye abrir
el libro.

**Error del modelo.** PR frente a las ecuaciones de referencia de CoolProp
8.1.0 (n-butano, Bücker y Wagner 2006; oxígeno, Schmidt y Wagner 1985 y
Stewart et al. 1991, según las claves que informa CoolProp):

| Estado | H^R PR [J/mol] | H^R referencia [J/mol] | PR frente a ref. |
|---|---|---|---|
| n-Butano 500 K, 50 bar | −4984,7 | −4827,7 | +3,3 % |
| O₂ −100 °C, 50 bar | −1387,0 | −1322,9 | +4,8 % |
| O₂ −100 °C, 100 bar | −3445,5 | −3559,5 | −3,2 % |
| O₂ 25 °C, 50 bar | −456,3 | −391,2 | +16,6 % |
| O₂ 25 °C, 100 bar | −869,4 | −764,2 | +13,8 % |
| O₂ 150 °C, 100 bar | −412,7 | −342,4 | +20,5 % |

A 25 °C o más, el O₂ se aparta lo mismo que los gases livianos de arriba
(11 a 20 %); cerca de su temperatura crítica, menos. Es un límite de PR, no
un fallo del código, y la comparación no es validación experimental.

**Qué queda sin ver.** El impreso de las dos obras (en B, para confirmar
los valores con página) y las tablas de n-butano de Goodwin, NBSIR 79-1621
(https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nbsir79-1621.pdf), que darían
la entalpía a 500 K y 50 bar desde una fuente independiente de CoolProp. El
proxy bloquea `nvlpubs.nist.gov`.

### 4.2 Comparación con datos publicados del NIST WebBook (D1.3, 2026-12-25)

Es el complemento de §4.1: no cierra D1.3, mide cuánto se aparta PR de la
ecuación de referencia de cada fluido. Prueba:
`tests/test_eos_residual_publicado.py`.

**Criterio, fijado antes de calcular** (commit propio, previo a las
descargas de los demás fluidos y a cualquier evaluación de `eos.py` en
estos estados). H^R publicado = h(T, p) − h(T, p → 0) de la isoterma del
WebBook; H^R nuestro = `eos.residual_enthalpy_J_mol` con las constantes de
`data/thermo_db.md`. Los umbrales son decisión de este trabajo, no de una
norma:

- **C1 (relativo):** \|PR − NIST\| ≤ 10 % de \|H^R NIST\|.
- **C2 (absoluto):** \|PR − NIST\| ≤ 0,10·R·T.

Estados: n-butano 500 K y 50 bar; propano 400 K y 40 bar; etileno 350 K y
50 bar; amoníaco 500 K y 100 bar; metanol 550 K y 50 bar; metano 300 K y
80 bar; CO₂ 400 K y 50 bar; N₂ 300 K y 80 bar; H₂ 500 K y 80 bar. No es
una elección a ciegas en todos: la tabla de §4 ya anticipaba que CH₄, CO₂,
N₂ y H₂ no cumplen C1 (11–62 %), y para el n-butano se conocía ya el
valor de NIST y un resumen de búsqueda con el orden de magnitud de PR. Los
otros cuatro no se habían mirado.

**Resultado: C1 no se cumple en su conjunto (4 de 9 estados); C2 sí (9 de
9).** Clasificación: **comparación con datos publicados**. No es una
reproducción de Peng-Robinson (NIST usa una ecuación multiparámetro por
fluido) ni validación experimental.

| Especie | T [K], p [bar] | h(p → 0) NIST [kJ/mol] | h(p) NIST [kJ/mol] | H^R NIST [J/mol] | H^R nuestro [J/mol] | Desviación | \|Δ\|/RT | C1 | C2 | PR con Tc, pc, ω del WebBook |
|---|---|---|---|---|---|---|---|---|---|---|
| n-butano (`butane`) | 500, 50 | 61,789474 | 56,961803 | −4827,7 | −4980,9 | +3,2 % | 0,037 | sí | sí | +3,3 % |
| propano | 400, 40 | 36,423280 | 32,891486 | −3531,8 | −3679,1 | +4,2 % | 0,044 | sí | sí | +3,8 % |
| etileno | 350, 50 | 20,897482 | 19,048695 | −1848,8 | −2023,9 | +9,5 % | 0,060 | sí | sí | +8,5 % |
| amoníaco | 500, 100 | 36,728301 | 34,127017 | −2601,3 | −2693,6 | +3,5 % | 0,022 | sí | sí | +2,9 % |
| metanol | 550, 50 | 48,216813 | 44,988857 | −3228,0 | −3619,0 | +12,1 % | 0,086 | **no** | sí | +11,8 % |
| metano | 300, 80 | 14,680180 | 13,395928 | −1284,3 | −1430,2 | +11,4 % | 0,059 | **no** | sí | +11,2 % |
| CO₂ | 400, 50 | 26,307652 | 25,146019 | −1161,6 | −1305,3 | +12,4 % | 0,043 | **no** | sí | +12,4 % |
| N₂ | 300, 80 | 8,7238826 | 8,2736489 | −450,2 | −528,2 | +17,3 % | 0,031 | **no** | sí | +16,9 % |
| H₂ | 500, 80 | 13,807420 | 13,926920 | +119,5 | +46,0 | −61,5 % | 0,018 | **no** | sí | −61,7 % |

La desviación es la de H^R (PR/NIST − 1). La última columna repite el
cálculo con las constantes críticas y ω que publica el propio WebBook:
cambia a lo sumo 1 punto porcentual, así que la diferencia viene de la
**forma de la ecuación** y no de `data/thermo_db.md`. PR exagera \|H^R\| en
los ocho estados con H^R negativo. No se encontró un defecto en `eos.py`:
con esas constantes reproduce el PR de CoolProp dentro de 1,4e-4 en CH₄,
CO₂, N₂ y H₂ (tabla de arriba).

**Fuente.** NIST Chemistry WebBook, NIST Standard Reference Database 69,
«Isothermal Properties», abierto con curl el 2026-12-25. URL (cambian ID, T
y la presión final, que va en `PHigh` y en `PInc`):

    https://webbook.nist.gov/cgi/fluid.cgi?Action=Data&Wide=on&ID=C106978&Type=IsoTherm&Digits=8&PLow=0&PHigh=50&PInc=50&T=500&RefState=DEF&TUnit=K&PUnit=bar&DUnit=mol%2Fl&HUnit=kJ%2Fmol&WUnit=m%2Fs&VisUnit=uPa*s&STUnit=N%2Fm

La fila de 0 bar es el límite de gas ideal (volumen `infinite`); la
referencia de h se cancela al restar. Con `Action=Load` la misma URL da las
constantes y la ecuación de estado que el WebBook cita (no se abrieron los
artículos; lo de abajo es la cita del WebBook):

| Especie | ID | Tc [K], pc [bar], ω (WebBook) | Ecuación de estado citada |
|---|---|---|---|
| n-butano | C106978 | 425,125; 37,960; 0,201 | Bücker y Wagner, J. Phys. Chem. Ref. Data 35(2):929-1019 (2006) |
| propano | C74986 | 369,89; 42,512; 0,1521 | Lemmon, McLinden y Wagner, J. Chem. Eng. Data 54(12):3141-3180 (2009) |
| etileno | C74851 | 282,35; 50,418; 0,0866 | Smukala, Span y Wagner, J. Phys. Chem. Ref. Data 29(5):1053-1122 (2000) |
| amoníaco | C7664417 | 405,56; 113,634; 0,256 | Gao, Wu, Bell y Lemmon, «to be submitted to J. Phys. Chem. Ref. Data, 2018» (así lo cita) |
| metanol | C67561 | 512,6; 81,035; 0,5625 | de Reuck y Craven, International Thermodynamic Tables of the Fluid State-12, IUPAC/Blackwell (1993) |
| metano | C74828 | 190,564; 45,992; 0,01142 | Setzmann y Wagner, J. Phys. Chem. Ref. Data 20(6):1061-1155 (1991) |
| CO₂ | C124389 | 304,1282; 73,773; 0,22394 | Span y Wagner, J. Phys. Chem. Ref. Data 25(6):1509-1596 (1996) |
| N₂ | C7727379 | 126,192; 33,958; 0,0372 | Span, Lemmon, Jacobsen, Wagner y Yokozeki, J. Phys. Chem. Ref. Data 29(6):1361-1433 (2000) |
| H₂ | C1333740 | 33,145; 12,964; −0,219 | Leachman, Jacobsen, Penoncello y Lemmon, J. Phys. Chem. Ref. Data 38(3):721-748 (2009) |

**Prueba.** `tests/test_eos_residual_publicado.py` exige signo, C2 en los
nueve y que incumplan C1 exactamente los cinco declarados. Se comprobó que
falla al cambiar en `eos.py` el signo de a_m o el de T·da_m/dT en H^R,
0,37464 → 0,47464 solo en da/dT, y 0,45724 → 0,47724 o 0,45924 en a. Un
error menor puede escapársele; para eso están las pruebas contra CoolProp
(2e-4). No se añadió a `gate_eos.py` para no duplicar los datos.

**Coherencia con §4.1.** El estado común es el n-butano a 500 K y 50 bar: el
WebBook da −4827,7 J/mol y CoolProp, usado en §4.1, −4827,7. La desviación es
+3,3 % con las constantes de Smith, Van Ness y Abbott y +3,2 % con las de
`data/thermo_db.md`.

## 5. Goldens movidos (33 de 65)

Se regeneró `data/examples/_golden.json` con `python export_examples.py`
y se compararon todas las claves con el golden de la rama base (#179):
cambian **33 ejemplos**; los otros 32 quedan byte-idénticos. Son los 18
que ya se movían con la rampa (vapor de una mezcla sobre 5 bar) y 15
nuevos, que solo tienen vapor a 1–5 bar. Ningún ejemplo cambia de estado
salvo `haber_rec` (`ok` → `warning`, ya con la rampa; §5.4). No se tocó
ningún umbral ni se silenció ningún aviso. `sum_duty` es una suma con
signo de duties distintos: su porcentaje no es una medida física; la
explicación está en las tablas por bloque.

### 5.1 Los 18 que ya se movían con la rampa

«Con rampa» es el golden de la primera versión de este PR («=» si quitar
la rampa no lo cambia). Quitarla mueve tres cosas: las corrientes entre 5
y 10 bar llevan ahora H^R entera (antes una fracción), las de ≤ 5 bar de
estos mismos ejemplos (sobre todo columnas, flashes y líneas de baja)
llevan ahora H^R, y las máquinas que arrancan bajo 5 bar pasan al camino
de gas real. Los ejemplos cuyo vapor está todo sobre 10 bar
(`industrial`, `methanol` en T, `reformer_whb`, `haber_rec` en T) apenas
cambian respecto de la rampa.

| Ejemplo | Campo | Base (#179) | Con rampa (antes) | Sin rampa (ahora) | Cambio vs base |
|---|---|---|---|---|---|
| acetic | hash_temperature | `922501dfd081b0e3` | = | `05c00958e253ced9` | — |
| acetic | sum_abs_temperature | 1 383,654577 | = | 1 384,013302 | +0,03 % |
| acetic | sum_duty | −100,043417 | −99,946313 | −99,95256 | +0,09 % |
| air_sep | hash_temperature | `0b694b78182fe2ca` | `9dde32a9d80baaab` | `7d424fc79720c4d9` | — |
| air_sep | max_energy_imbalance | 4,075331 | 4,075328 | 4,087776 | +0,31 % |
| air_sep | sum_abs_temperature | 836,245095 | 836,40435 | 836,288919 | +0,01 % |
| air_sep | sum_duty | −10,244389 | −10,244391 | −10,222536 | +0,21 % |
| ammonia | hash_temperature | `3f9e11580e5973cf` | = | `d8c999341274e1ed` | — |
| ammonia | max_energy_imbalance | 630,743253 | 636,540416 | 636,346082 | +0,89 % |
| ammonia | sum_abs_temperature | 1 272,068237 | = | 1 274,308867 | +0,18 % |
| ammonia | sum_duty | 369,675457 | 375,47262 | 375,340874 | +1,53 % |
| ethylene_crk | hash_temperature | `cea06626e9e195b2` | `6d32403740a0eaf4` | `63f68e203361d336` | — |
| ethylene_crk | sum_abs_temperature | 2 482,783207 | 2 485,280748 | 2 483,713517 | +0,04 % |
| ethylene_crk | sum_duty | 83,663904 | 83,297106 | 83,437362 | −0,27 % |
| gas_expander | ISBL | 4 177 888,41 | 4 179 961,51 | 4 176 845,51 | −0,02 % |
| gas_expander | hash_temperature | `5332fe2a7da03a9b` | `20c92185e41b603d` | `899bf536089cfe98` | — |
| gas_expander | max_energy_imbalance | 629,151993 | 629,189228 | 631,455454 | +0,37 % |
| gas_expander | sum_abs_temperature | 239,684368 | 240,849029 | 239,12362 | −0,23 % |
| gas_expander | sum_duty | 584,145943 | 584,228642 | 584,580566 | +0,07 % |
| gas_sweet | sum_duty | 4 448,501382 | 4 627,147407 | 4 621,696558 | +3,89 % |
| haber_rec | hash_temperature | `9e5aa6683e216c43` | = | `5f9b47866c91817d` | — |
| haber_rec | **overall_status** | **ok** | = | **warning** | — |
| haber_rec | sum_abs_temperature | 1 554,899669 | = | 1 557,235459 | +0,15 % |
| haber_rec | sum_duty | −60,872571 | −60,280226 | −60,295571 | +0,95 % |
| hda | hash_temperature | `210d857407ce2068` | `fc17a1b37cbe4801` | `b6f85782dbae14ca` | — |
| hda | sum_abs_temperature | 2 211,158784 | 2 211,593114 | 2 211,446501 | +0,01 % |
| hda | sum_duty | 70,514349 | 69,792467 | 69,139188 | −1,95 % |
| hda_full | hash_temperature | `14b3a160c4d79476` | `5a0a5c06d2a3ad8f` | `a2be26317740d60e` | — |
| hda_full | sum_abs_temperature | 4 062,335205 | 4 072,919637 | 4 072,883517 | +0,26 % |
| hda_full | sum_duty | 633,146305 | 625,056339 | 624,936527 | −1,30 % |
| hno3 | hash_temperature | `ac4bff5fbf60d8ac` | `b84c7d42b929f782` | `c8f45aea325a1d6f` | — |
| hno3 | sum_abs_temperature | 4 226,893785 | 4 229,327612 | 4 226,718559 | −0,00 % |
| hno3 | sum_duty | −585,899415 | −586,028884 | −585,695957 | +0,03 % |
| industrial | ISBL | 244 101 768,95 | = | 244 101 849,71 | +0,00 % |
| industrial | hash_mass_flow | `c6cdb7fd72e9c020` | = | `38c761b7083f74f3` | — |
| industrial | hash_temperature | `99660ffe0c6fdf9a` | = | `67621d3ebd413d15` | — |
| industrial | sum_abs_mass_flow | 16 934 897,54638 | = | 16 046 330,83052 | −5,25 % |
| industrial | sum_abs_temperature | 2 854,347933 | = | 2 855,464968 | +0,04 % |
| industrial | sum_duty | −3 824,485019 | −3 810,704707 | −3 811,261048 | +0,35 % |
| ldpe | hash_temperature | `6d595f5cba1adcab` | `73ba00aa9bef2095` | `fca45cb0fcd36b29` | — |
| ldpe | sum_abs_temperature | 1 769,31613 | 1 762,01457 | 1 759,674145 | −0,54 % |
| ldpe | sum_duty | −5,375518 | −7,557162 | −7,40874 | −37,82 % |
| methanol | hash_temperature | `9ecd64e1a8530cf3` | = | `e825f1282de06b97` | — |
| methanol | sum_abs_temperature | 1 068,755131 | = | 1 069,648108 | +0,08 % |
| methanol | sum_duty | −509,726205 | −505,894387 | −506,035166 | +0,72 % |
| quimpac | hash_temperature | `1eaf7bf0ea83036f` | `d99482b623547b2d` | `e41e632e5eb92af6` | — |
| quimpac | sum_abs_temperature | 1 764,186094 | 1 766,097731 | 1 764,242651 | +0,00 % |
| quimpac | sum_duty | 11,636201 | 11,634854 | 11,655574 | +0,17 % |
| reformer_whb | ISBL | 21 515 967,35 | = | 21 794 058,08 | +1,29 % |
| reformer_whb | sum_duty | −14 188,996669 | = | −15 132,321178 | −6,65 % |
| smr_eq | hash_temperature | `34571c5ed7bfa51b` | `fd912c5d19fa372b` | `51250dc9e6a0ef49` | — |
| smr_eq | sum_abs_temperature | 2 272,651726 | 2 274,500532 | 2 273,615404 | +0,04 % |
| smr_eq | sum_duty | −20,970836 | −21,38065 | −21,312808 | −1,63 % |
| talara | ISBL | 50 957 046,24 | 50 956 787,25 | 50 957 053,99 | +0,00 % |
| talara | hash_temperature | `2d9a7b8de2e30675` | `cf16c0cb443f1cf6` | `3851a6d76fd5070b` | — |
| talara | sum_abs_temperature | 18 648,975083 | 18 644,453038 | 18 643,264628 | −0,03 % |
| talara | sum_duty | 6 235,624528 | 6 227,815148 | 6 218,904936 | −0,27 % |
| urea | hash_temperature | `f101bd8b85f029d1` | `8bfe9252a1aaf5bd` | `3f5912ed87c5d651` | — |
| urea | sum_abs_temperature | 1 703,302596 | 1 712,990942 | 1 710,404888 | +0,42 % |
| urea | sum_duty | 28,568839 | 27,637917 | 27,676481 | −3,12 % |

Duties de bloque que cambiaron (kW, |Δ| ≥ 0,1 kW respecto de la base).
Cuando quitar la rampa movió el número en ≥ 0,1 kW se indica entre
paréntesis el valor con rampa.

| Ejemplo | Bloque | Base | Ahora | Explicación física |
|---|---|---|---|---|
| methanol | R-101 (reactor de síntesis, 80 bar) | −778,89 | −799,86 | El efluente S-3 (260 °C; CO, H₂ y 33 % molar de metanol) tiene H^R = −47,1 kJ/kg y la alimentación S-2 (230 °C) +0,15: el reactor cede 21,0 kW más. |
| methanol | E-102 (caldera de recuperación del efluente) | −312,77 | −291,86 | Su salida S-4-hot (200 °C) no tiene fase declarada y el modelo la evalúa como líquido, sin residual: los 20,9 kW de H^R de S-3 se restan enteros del calor que hay que retirar. |
| methanol | K-101 | 738,19 | 741,82 (741,96) | Compresión de gas de síntesis a 80,3 bar con S^R y H^R: la descarga sale 0,9 K más caliente (169,6 °C). Sin rampa la succión también lleva residual. |
| industrial | E-304 (aeroenfriador del agua de enfriamiento) | −2 656,08 | −2 508,44 | E-103 enfría el efluente de metanol S-5 (251,9 °C, 80 bar, H^R = −70,3 kJ/kg) hasta S-6 (40 °C, dos fases) con agua de enfriamiento, cuyo caudal sale del balance: hacen falta 147,6 kW menos y el agua baja de 4 011 350 a 3 788 374 t/a (−5,56 %; es el −5,25 % de `sum_abs_mass_flow`). E-304, que devuelve esa agua de 35 a 30 °C, retira los mismos 147,6 kW menos. |
| industrial | R-101 | −4 309,92 | −4 452,06 | El reactor cede 142,1 kW más (residual del efluente). Ese calor genera más vapor de media: 17 780 → 18 257 t/a, y por eso cambian F-301 (+37,0 kW), E-306 (−9,8 kW) y P-302 (−0,5 kW). |
| industrial | K-101, E-101, V-201, PCV-203 | 2 657,99; −565,65; −146,69; 0 | 2 669,92 (2 670,43); −586,07; −158,24; 1,04 | Compresor de gas real, posenfriador a 80 bar, separador del lazo y la válvula de purga de 79 bar a baja presión (efecto Joule-Thomson: con T de salida fijada, la válvula pide 1,04 kW). |
| ammonia | K-101, E-101, R-101, E-102 | 827,20; 266,16; −92,59; −631,10 | 837,73 (837,86); 268,32; −95,02; −635,69 | Lazo a 200 bar rico en H₂: H^R > 0 en caliente y < 0 en frío; el compresor de gas real pide 1,3 % más. |
| haber_rec | F-101 (horno), V-101, M-101, R-101, K-101 | 201,90; −255,66; 0,21; −78,92; 86,17 | 222,29; −276,75; 4,39; −82,44; 87,26 | La mezcla S-mix (48 °C, 200 bar, 41 % másico de NH₃) tiene H^R = −126 kJ/kg y S-precal (400 °C) −19: el horno pide 10 % más. |
| ldpe | K-101, K-102, K-103, E-COMP-1/2/3, R-101, V-101 | 11,17 / 11,17 / 11,17; −5,31 / −5,31 / 1,78; 29,20; −56,15 | 10,97 / 8,85 / 15,09; −5,67 (−5,82) / −10,52 / 3,45; 32,56; −59,03 | Etileno de 1 a 2000 bar. Entre 13 y 159 bar el gas real se comprime con menos trabajo (Z < 1); de 159 a 2000 bar con más (Z > 1 a densidad de líquido). PR a 2000 bar está muy fuera de su zona de ajuste: el número es indicativo (§6). |
| urea | K-101…K-104, E-CO2-1…4, V-101 | 4,65 c/u; −4,41 / −4,41 / −4,41 / −13,21; 1,67 | 4,62 / 4,55 (4,53) / 4,32 / 3,49; −4,49 / −4,68 (−4,80) / −5,68 / −10,03; 0,82 | CO₂ en cuatro etapas hasta 150 bar: la última (43→150 bar) pide 25 % menos por la compresibilidad. Sin rampa también se mueven la primera etapa (succión a 1 atm) y la segunda (succión bajo 10 bar). |
| gas_sweet | T-101 (absorbedora de aminas, 50 bar) | 3 405,31 | 3 583,96 | El gas ácido entra con H^R = −54,1 kJ/kg y el dulce sale con −52,7: el cierre de la columna absorbe 178,6 kW. |
| gas_sweet | VLV-102, T-102, V-102, E-102, V-101 (regeneración, 2 bar) | 5 204,70; 12 283,56; −1 630,50; −2 488,58; −68,32 | 5 179,36; 12 293,16; −1 625,39; −2 483,12; −68,59 | Nuevo sin rampa: la amina rica se expande de 5 a 2 bar en VLV-102 y sale en dos fases (vapor con H^R = −0,31 kJ/kg de corriente); el gas ácido de tope S-top-strip (105 °C, 2 bar) lleva −3,9 kJ/kg. Son ≤ 0,5 % de cada duty. |
| reformer_whb | H-201, E-201, E-202 | 36 162; −39 543; −10 808 | 36 754; −40 270; −11 617 | Vapor de proceso con metano a 25 bar: S-frio (160 °C, 73 % másico de agua) tiene H^R = −62,9 kJ/kg. Ver §6: esa corriente está bajo su punto de rocío. Sin cambio respecto de la rampa. |
| hda_full | F-101, E-102, V-101, E-102T, R-101, K-101/102 | 8 235,6; 99,7; −5 200,2; −3 361,1; −711,1; 66,7 / 559,4 | 8 453,9; −71,8; −5 241,8; −3 376,4; −709,5; 65,5 / 561,0 | El horno calienta S-2 (340 °C, 31 bar, H^R = −57,5 kJ/kg) a 620 °C (−3,1): +218 kW. En el intercambiador alimentación-efluente E-101 (duty fijado en 0), calentar S-2 hasta 340 °C cuesta más con gas real, así que el efluente S-4b sale más caliente (493,7 → 503,7 °C); E-102 lo enfría hasta S-5-hot, sin fase declarada (evaluada como líquido), y su duty pasa de +99,7 a −71,8 kW. |
| hda_full | T-101, T-102, E-106, VLV-HDA | 35,21; 1 589,19; −832,52; 57,57 | 36,28; 1 582,55; −825,89; 56,51 | Nuevo sin rampa: la válvula VLV-HDA (28 → 2 bar, sale en dos fases) y las columnas T-101 (2 bar) y T-102 (1,3 bar); los vapores de tope llevan H^R de −1,9 y −3,7 kJ/kg. |
| hda | F-101, E-102, V-101, T-101 | 409,28; −529,72; −95,54; 203,74 | 406,90; −527,63; −96,35; 203,07 | Gas casi todo H₂ a 25 bar: efecto < 1 %. T-101 (columna a baja presión) es nuevo sin rampa. S-2 y S-8 no llevan residual (líquido para PR, aviso). |
| smr_eq | M-101, F-101, R-101 | 7,29; 141,16; 290,94 | −0,83; 147,32; 292,70 | La mezcla vapor + metano a 25 bar (S-mix, H^R = −61,8 kJ/kg) ahora lleva desviación de gas real como el vapor puro de IF97 que entra: el «duty» espurio del mezclador (A2.4) baja de 7,29 a −0,83 kW (−0,91 con rampa: sin ella también lleva residual la succión del compresor de metano K-101, a 1 atm, y su descarga S-CH4-k cambia). |
| talara | F-RCA, E-RCA, E-SYNGAS, V-SYNGAS-AGUA, R-WGS, K-H2-BOOST | 1 857,4; −3 180,8; −627,6; −559,9; −1 431,0; 201,0 | 1 829,1; −3 153,2; −639,6; −546,9; −1 434,4; 204,0 | Hidrógeno y gas de síntesis a 20–85 bar. Sin cambio respecto de la rampa. |
| talara | R-FCC, R-FCK, R-GAS-FCK, T-101, E-FLEXIGAS, E-GASOLEO, R-SMR | −1 117,4; −872,8; 5 548,1; −5 233,0; −5 025,1; −322,6; 3 355,6 | −1 121,2; −877,5; 5 550,0; −5 235,6; −5 027,5; −320,5; 3 356,3 | Nuevo sin rampa: vapores de craqueo y gasificación a 1,5–2,5 bar (p. ej. nafta de coquización C17b a 180 °C, H^R = −7,0 kJ/kg). Todos < 0,7 % del duty. R-SMR se mueve 0,7 kW: A2.4 sigue acotado. |
| ethylene_crk | K-101, E-103, T-101, E-101, K-102, E-102T | 11,34; −5,39; 3,53; 27,51; 2,63; −21,70 | 11,21 (11,20); −5,58 (−5,73); 3,64; 27,56; 2,61; −21,78 | Gas craqueado comprimido a 12 bar; sin rampa también la succión (1 atm) y la sección de etano reciclado a 2 bar. |
| hno3 | R-301, E-501, R-401 | −164,15; 144,03; −176,15 | −166,09 (−166,82); 145,22; −174,60 | NO_x y NH₃ a 11 bar. |
| hno3 | R-201, E-101, E-201, E-202, V-201 | 49,67; 63,72; −298,55; −110,76; 42,00 | 50,36; 63,40; −298,74; −111,15; 41,79 | Nuevo sin rampa: vaporizador de NH₃ E-101 (A2-NH3-vap, 120 °C, H^R = −9,9 kJ/kg), convertidor R-201 y enfriamiento de gases, todos a 4,5 bar. |
| gas_expander | K-101, TB-101, TB-102 | 1 198,39; −491,39; −122,85 | 1 198,42 (1 199,13); −491,25 (−492,05); −122,59 | Aire de 1 a 10 bar y expansión en dos turbinas. Con la rampa solo el extremo de 10 bar llevaba residual; sin rampa la llevan los dos y el efecto neto casi se cancela (H^R del aire ≤ 1 kJ/kg). |
| acetic | M-101 | 8,81 | 8,89 | CO a 35 bar. |
| quimpac | K-301, E-302, E-301, V-201 | 1,655; −5,830; −0,769; 7,795 | 1,598; −5,720; −0,780; 7,765 | Cl₂ a 7 bar: con rampa llevaba el 40 % de H^R; ahora entera. Centésimas de kW. |
| air_sep | E-101, E-102 | −3,366; −13,463 | −3,392; −13,414 | Aire a 6 bar: con rampa el 20 % de H^R; ahora entera. Centésimas de kW. |

### 5.2 Los 15 nuevos: vapor solo a 1–5 bar

H^R a baja presión es pequeña porque es casi lineal en p (segundo coef.
virial: H^R ≈ (B − T·dB/dT)·p). Los gases permanentes a 1 atm tienen
|H^R| ≤ 0,4 kJ/kg; los vapores orgánicos cerca de su saturación llegan a
4–6 kJ/kg (§3). El efecto más grande en un bloque es de 8,9 kW (0,89 %
del condensador E-102 de `solvent_rec`).

| Ejemplo | Campo | Base (#179) | Ahora | Cambio |
|---|---|---|---|---|
| axial_compressor | hash_temperature | `a7e516a4c64d8821` | `c53e2c1c775c066e` | — |
| axial_compressor | max_energy_imbalance | 174,468115 | 174,485007 | +0,01 % |
| axial_compressor | sum_abs_temperature | 192,198547 | 192,324545 | +0,07 % |
| axial_compressor | sum_duty | 3 489,362294 | 3 489,70014 | +0,01 % |
| beer | sum_duty | −4,453221 | −4,455347 | −0,05 % |
| blower | hash_temperature | `a49043dd26eea688` | `5929d48d0b18f043` | — |
| blower | max_energy_imbalance | 3,47272 | 3,470983 | −0,05 % |
| blower | sum_abs_temperature | 67,112836 | 67,110822 | −0,00 % |
| blower | sum_duty | 69,4544 | 69,419657 | −0,05 % |
| bread | sum_duty | 25,509846 | 25,498068 | −0,05 % |
| cement | sum_duty | 69,193593 | 69,19361 | +0,00 % |
| chloralkali_hcl | sum_duty | −65,032972 | −65,053326 | −0,03 % |
| cw_loop | hash_composition | `863844dbe0216de7` | `505f3e0edc3a1b08` | — |
| cw_loop | hash_mass_flow | `87c33d9c2d34252d` | `0691725ee2f7fe41` | — |
| cw_loop | hash_temperature | `db08ee3fdffc3474` | `218166bf80caa33e` | — |
| cw_loop | sum_abs_temperature | 569,378698 | 569,378703 | +0,00 % |
| cw_loop | sum_duty | 3,681521 | 3,680505 | −0,03 % |
| cw_natural | ISBL | 5 553 210,33 | 5 553 210,2 | −0,00 % |
| cw_natural | hash_composition | `5f5663db23aa6af7` | `56792aa78dc81c2b` | — |
| cw_natural | hash_mass_flow | `12d53dffcfc4d0ce` | `8ae514f8cf46fb76` | — |
| cw_natural | sum_abs_mass_flow | 40 258 090,970603 | 40 257 977,764171 | −0,00 % |
| ethane_pfr | hash_temperature | `28bea7e4ddf59963` | `7454133f8d9214ef` | — |
| ethane_pfr | sum_abs_temperature | 2 159,700261 | 2 159,931857 | +0,01 % |
| ethane_pfr | sum_duty | 74,172232 | 74,155134 | −0,02 % |
| ethanol | sum_duty | 21,82471 | 21,816787 | −0,04 % |
| glass | sum_duty | 82,482072 | 82,482306 | +0,00 % |
| nested_recycle | hash_temperature | `5a5bbf7c93079b6c` | `4e3d5df5a821f52e` | — |
| nested_recycle | max_energy_imbalance | 5,081123 | 5,004818 | −1,50 % |
| nested_recycle | sum_abs_temperature | 1 204,341433 | 1 203,343136 | −0,08 % |
| nested_recycle | sum_duty | 238,041193 | 237,591955 | −0,19 % |
| rxn_flash_col | sum_duty | 149,694993 | 149,598866 | −0,06 % |
| solvent_rec | ISBL | 1 235 988,45 | 1 230 604,84 | −0,44 % |
| solvent_rec | hash_temperature | `516610084d231a88` | `abeb1fbda0235324` | — |
| solvent_rec | max_energy_imbalance | 2,430694 | 2,326183 | −4,30 % |
| solvent_rec | sum_abs_temperature | 356,724504 | 357,175324 | +0,13 % |
| solvent_rec | sum_duty | −1 058,93354 | −1 052,799862 | +0,58 % |
| sulfuric | hash_temperature | `f2b80f6353543f75` | `f1f26831a8d1cda3` | — |
| sulfuric | sum_abs_temperature | 1 446,975219 | 1 446,892128 | −0,01 % |
| sulfuric | sum_duty | −105,502627 | −105,468686 | +0,03 % |

Duties de bloque que cambiaron (kW, |Δ| ≥ 0,01 kW):

| Ejemplo | Bloque | Base | Ahora | Explicación física |
|---|---|---|---|---|
| solvent_rec | K-101, E-102, E-101 | 48,61; −1 000,80; −84,45 | 46,52; −991,92; −85,11 | El compresor de vapor de solvente (S-pre, 72 °C, 1,013 bar, H^R = −3,6 kJ/kg → S-comp, 1,613 bar, −5,5) pide 4,3 % menos: Z < 1 reduce v y el trabajo v·Δp. La descarga sale 0,5 K más caliente (85,2 °C) porque parte del Δh va a la residual. El condensador E-102 retira 8,9 kW menos (0,89 %): la entrada ya trae −5,5 kJ/kg de residual. El ISBL baja 0,44 % por el compresor más chico. |
| nested_recycle | V-101, C-101 | 136,37; 101,62 | 137,45; 100,10 | Vapor de reciclo (S-vap, 77 °C, 1 atm, H^R = −4,3 kJ/kg) comprimido a 1,5 bar: el compresor pide 1,5 % menos y la mezcla del reactor queda 0,6 K más fría. |
| axial_compressor | K-101 | 3 489,36 | 3 489,70 | Aire de 1 a 4,19 bar: +0,01 %; la descarga sale 0,12 K más caliente (177,47 °C). Pasa al camino de gas real. `docs/D2_COMPRESOR_AXIAL.md` (PR #179) cita los valores de gas ideal, 177,35 °C y 3489 kW; frente a la fuente (452,5 K) la diferencia pasa de −2,0 a −1,9 K y su prueba sigue en verde. |
| blower | FN-101 | 69,45 | 69,42 | Aire de 1 a 1,16 bar: −0,05 %. |
| ethane_pfr | F-101, R-101, E-101, E-102, K-101, E-102T | 49,76; 106,17; −52,41; −10,28; 2,63; −21,70 | 49,83; 106,19; −52,43; −10,26; 2,61; −21,78 | Etano y gas craqueado a 1–2 bar (S-C2H6-k, H^R = −3,2 kJ/kg). |
| sulfuric | R-101, R-102, E-101T | −20,82; −57,52; −10,23 | −20,79; −57,47; −10,28 | SO₂/SO₃ y aire a ≤ 1,2 bar. |
| chloralkali_hcl | V-101-MEM | 7,73 | 7,70 | Cl₂ húmedo a 1,5 bar. |
| rxn_flash_col | V-101 | 31,27 | 31,18 | CO₂ de fermentación a 1 atm (−2,6 kJ/kg). |
| bread | H-101 | 25,45 | 25,44 | Vapor del horneado (aire, CO₂, etanol y agua a 1 atm). |
| ethanol | V-101 | 1,82 | 1,81 | CO₂ de fermentación a 1 atm. |
| beer | V-101 | 0,500 | 0,498 | CO₂ de fermentación a 1 atm. |
| cw_loop | CT-101 (torre de enfriamiento), FN-101 | 0; 1,518 | 0; 1,517 | El aire húmedo a 1 atm lleva H^R = −0,31 kJ/kg a la entrada y −0,34 a la salida (más húmeda). La torre calcula la evaporación con su balance de energía, que ahora incluye esa residual (ver abajo): el aire sale con un poco menos de entalpía y se evaporan 3,3 t/a más (+0,09 %), que salen de la purga. |
| cw_natural | CT-301 (torre de tiro natural) | 0 | 0 | Igual que `cw_loop`: H^R del aire −0,31 → −0,34 kJ/kg; se evaporan 99,3 t/a más (8,1 Mt/a de aire × 0,035 kJ/kg / ≈ 2 420 kJ/kg de latente ≈ 117 t/a, mismo orden) y el agua fría y sus repartos bajan lo mismo; el ISBL cambia en el 8.º dígito. |
| cement, glass | V-101; F-GLASS | −7,7494; 124,9400 | −7,7494; 124,9402 | CO₂ de calcinación y de fusión a 1 atm: < 0,001 kW. |

**De la lista de §3 a 1–5 bar no se mueven** `cdu`, `distillation`
y `dist_eth_az`. En las tres columnas el condensador y la columna cambian
en cantidades opuestas (`cdu`: T-101 −3,29 kW, E-102 +1,68, E-103 +1,61;
`distillation`: T-101 −0,46, E-102 +0,46; `dist_eth_az`: T-101 −0,17,
E-102 +0,17), así que `sum_duty` no cambia a 1e-6 y las temperaturas
están fijadas.

**Torre de enfriamiento (`cooling_tower.py`).** El modelo de la torre
calculaba la evaporación sumando entalpías de gas ideal por especie, sin
presión. Con la residual a 1 atm eso dejó de coincidir con
`block_delta_h_kW` de las corrientes (la suite lo detectó: la torre de
`cw_natural` dejaba 7,7 kW sin cerrar, y `cw_loop` 0,26). Ahora la
entrada de aire suma su H^R y la del aire de salida, que depende de la
humedad y por lo tanto de la evaporación, se resuelve por punto fijo
(converge en pocas iteraciones: la residual es de décimas de kJ/kg frente
a ≈ 2 400 kJ/kg de latente). El cierre vuelve a 1e-9 kW
(`tests/test_cooling_tower_physics.py`, sin cambios en la prueba).

### 5.3 Avisos nuevos (sin cambio de estado)

Con la residual a toda presión, el aviso `[W-EOS-RESIDUAL]` aparece en las
corrientes de baja presión que no tienen constantes de PR y siguen con gas
ideal. Son 8 avisos nuevos en 6 ejemplos, todos del canal de conciencia
física, que no cambia el estado:

| Ejemplo | Corriente | p [bar] | Faltan Tc, Pc u ω de |
|---|---|---|---|
| cdu | S-3 | 1,01 | crude_oil |
| cement | S-calciner-out | 1,01 | limestone, quicklime |
| cyclone | S-fluegas, S-fg-c, S-cleangas | 1,01; 1,51; 1,51 | silica |
| ethanol | S-vap | 1,01 | glucose |
| rxn_flash_col | S-etanol | 1,01 | glucose |
| talara | C1c-feed-DP1 | 1,50 | atmospheric_residue, crude_oil |

En `cement` y `cyclone` las especies que faltan son sólidos arrastrados
(caliza, cal, sílice) que no están en `thermo_db`, así que no se pueden
apartar del vapor como partículas; en `cdu` y `talara` son
pseudocomponentes de crudo y en `ethanol` y `rxn_flash_col`, glucosa. El aviso es
correcto (no se inventan constantes) y no se silenció. Completar esos
datos queda para Karma (§8). Los dos avisos de `hda` (S-2 y S-8, líquido
para PR) siguen igual.

### 5.4 haber_rec pasa de `ok` a `warning`

V-102 reparte S-gases (40 °C, 200 bar) entre el reciclo (200 bar) y la
purga, que sale a 1,013 bar hacia la atmósfera con T fijada en 40 °C. Con
gas real, la purga adiabática se enfriaría por Joule-Thomson: el solver
calcula −23,9 °C (−24,5 °C con la rampa, que no ponía residual en la
purga a 1 atm); respeta la T declarada, le asigna a V-102 un duty de
0,28 kW y emite el aviso de energía que cambia el estado. El aviso es
físico. Pero su tamaño viene de un dato del ejemplo: S-gases lleva 49,6 %
másico (33 % molar) de NH₃ a 200 bar, una presión parcial de 66 bar frente
a la p_sat del NH₃ a 40 °C de 15,5 bar (Antoine de `thermo_db`). En el
separador V-101 ese amoníaco ya habría condensado; con un vapor de
separador coherente el enfriamiento sería mucho menor. No se cambia el
ejemplo (es un dato, pregunta para Karma en §8). La prueba
`tests/test_wegstein_vectorial.py::test_recycle_converge_a_5000` pide
ahora exactamente esos dos avisos.

### 5.5 Barrido físico

`python gate_physical_examples.py`: 65/65, con 8 ejemplos en `warning`
(los 7 de la base más `haber_rec`), igual que con la rampa. `gate_examples.py`
(y `--registry`) 65/65; `gate_component_balance.py` 41/41;
`gate_steam_tables.py`, `gate_eos.py` y `gate_eos_flash.py` en verde; todos
con salida 0.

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
  no al gas ideal. Sumarle H^R (ahora a toda presión) cuenta dos veces
  H^R(T_b, 1 atm), del orden del 1 % del latente.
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
`--raiz`. Al quitar la rampa se regeneraron las cuatro «después» y salieron
idénticas píxel a píxel: S-3 está a 80 bar (peso 1 también con la rampa) y
`hda` no gana avisos nuevos.

## 8. Preguntas abiertas (para el roadmap)

1. ~~¿Activar H^R a cualquier presión?~~ Resuelta por Karma
   (2026-12-24): sí, sin rampa; se movieron 15 goldens más (§5.2).
2. ¿Extender la residual al líquido (y a la entalpía de mezcla)?
3. ¿Incorporar k_ij de PR con fuente (p. ej. tablas de Knapp et al. o de
   la DECHEMA) para los pares de los lazos de H₂, CO₂ y NH₃?
4. Datos de ejemplos: `hda` S-2 y S-8 (rotuladas vapor, son líquidos
   comprimidos), `haber_rec` S-gases (NH₃ sobresaturado en el vapor del
   separador) y `reformer_whb` S-frio (bajo su punto de rocío). Es la
   misma familia que «ejemplos con vapor bajo saturación» de A2.
5. Constantes críticas o tratamiento como partícula para las especies de
   §5.3 (`limestone`, `quicklime`, `silica` no están en `thermo_db`;
   `glucose`, `crude_oil` y `atmospheric_residue` no tienen Tc, Pc ni ω):
   hoy esas corrientes siguen con gas ideal y avisan.

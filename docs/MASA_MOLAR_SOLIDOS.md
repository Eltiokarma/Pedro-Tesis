# Masa molar y densidad de especies fuera de `thermo_db`

Pregunta abierta del ROADMAP §8 (vista en D4.3, 2026-12-24), corregida con
aprobación de Karma en PR propio. Este documento dice qué se midió, qué se
cambió y por qué se movió cada golden.

## 1. El problema

Varias funciones del solver leían la masa molar M solo de `thermo_db`. Si
el componente vivía únicamente en `components.py` (caliza, NaCl, almidón,
sólidos lácteos…), usaban **M = 1 g/mol sin avisar**. Con M = 1, una
suspensión con 15 % en masa de caliza en agua daba x(CaCO₃) = 0,761 en
moles en vez de 0,0308: el sólido «dominaba» la composición molar.

En la hidráulica (`pressure_drop._density_kg_m3`), la ρ líquida omitía lo
que no estaba en `thermo_db` y suponía **800 kg/m³** para lo que estaba sin
densidad.

## 2. Medición (antes del cambio, `main` en a5c8a31)

Se resolvió cada ejemplo (más `capex.compute_fci`) con `thermo_db.get`
instrumentado; se anotó, por sitio, qué especie entró sin M. Script:
`measure.py` (en el directorio temporal del agente; no se versiona). Los
sitios que no aparecen en la tabla (`_mol_to_mass`, la rama de varios
componentes de `_infer_phase_from_TP`, `_column_feed_q`, los `_mw` de los
flash EOS y NRTL, la columna Wang-Henke, la rama de gas de
`_density_kg_m3` y la de ΔP compresible) tienen el mismo defecto, pero
**ningún ejemplo actual los ejercita** con una especie sin M.

| Sitio (en a5c8a31) | Especies con M = 1 o con ρ supuesta/omitida | Ejemplos |
|---|---|---|
| `flowsheet_solver.py:362` `_mass_to_mol` (lo usa `_infer_phase_from_TP` y el bubble point de productos de columna) | starch; limestone, quicklime; sodium_chloride, sodium_hydroxide; glass, silica, soda_ash; polyethylene; lactose, milk_ash, milk_fat, milk_protein; biomass, penicillin; pineapple_solids; potato_solids; sodium_oleate; urea; raw_water_solids | bread, cement, chloralkali_hcl, desal, glass, ldpe, leche_gloria, penicillin, pineapple, potato_chips, quimpac, salt_crystal, soap, sugar, talara, urea, water_treat (17) |
| `equipment_sizing.py:128` `_mw_avg_kg_per_mol` (omitía la especie) | silica | cyclone |
| `pressure_drop.py:285` `_density_kg_m3`, líquido: especie omitida | limestone; sodium_chloride; lactose, milk_ash, milk_fat, milk_protein | centrifuge, chloralkali_hcl, leche_gloria, quimpac, salt_crystal, sugar, talara (7) |
| `pressure_drop.py:300` `_density_kg_m3`, líquido: 800 kg/m³ | sucrose; glucose; crude_oil, atmospheric_residue, h2s, methane | agitated_blend, double_effect, sugar, talara (4) |

Todas las especies que caían a M = 1 tienen M en `components.py`: después
del cambio ningún ejemplo deja un hueco de M ([W-PROP] vacío en los 65).

## 3. Cambio 1: una sola cadena para M

`thermo_db.molar_mass(nombre)` → `(M, fuente)` y
`thermo_db.mw_g_mol(nombre, contexto)`:

1. `thermo_db` (con el overlay de estimados y los pseudo);
2. `components.py`;
3. si ninguna tiene M: `None` y el hueco se anota
   (`thermo_db.report_property_gap`). `flowsheet_solver.solve()` vacía el
   registro al empezar y al final lo vuelca como `[W-PROP]` en
   `awareness_warnings` (canal que no cambia `overall_status`).

Qué hace cada sitio cuando no hay M (nunca 1,0):

- `_mass_to_mol`, `_mol_to_mass`, `_column_feed_q`: el componente queda
  fuera de la composición molar.
- Flash NRTL y EOS: el bloque no se flashea y lo dice en sus mensajes.
- Columna Wang-Henke: no se refina; queda FUG con el mensaje «WH falló».
  Antes avisaba y seguía con M = 1.
- `_mw_avg_kg_per_mol`, ρ de gas y ΔP compresible: la especie se omite del
  promedio, como antes, pero ahora queda registrada.

### Origen de las M de `components.py` que ahora entran

| Especie | M (g/mol) | Clase |
|---|---|---|
| limestone (CaCO₃), quicklime (CaO), silica (SiO₂), soda_ash (Na₂CO₃), sodium_chloride, sodium_hydroxide, urea, lactose (C₁₂H₂₂O₁₁), penicillin (C₁₆H₁₈N₂O₄S), sodium_oleate (C₁₈H₃₃NaO₂) | 100,09; 56,08; 60,08; 105,99; 58,44; 40,00; 60,06; 342,30; 334,39; 304,44 | Masa de fórmula (pesos atómicos IUPAC): dato |
| starch | 162,14 | Unidad anhidroglucosa C₆H₁₀O₅: dato por unidad repetitiva |
| polyethylene | 28 000 | Supuesto: largo de cadena elegido; −C₂H₄− = 28,05 por unidad |
| milk_fat, milk_protein | 850; 25 000 | Supuesto: triglicérido típico; caseína del orden de 20–25 kDa |
| glass, milk_ash, raw_water_solids, biomass, pineapple_solids, potato_solids | 60; 100; 100; 100; 180; 150 | Supuesto (pseudocomponente sin molécula) |

Las de la última fila y las de supuesto no son datos publicados. Hasta
ahora entraban como M = 1, que es peor. Si una conversión molar de esos
pseudocomponentes importa, hay que caracterizarlos (pregunta para Karma,
§7).

## 4. Goldens movidos por el cambio 1

Se regeneró `_golden.json` con `export_examples.py` y se comparó clave por
clave con el de `main`. Solo cambian dos ejemplos y una clave en cada uno.

| Ejemplo | Clave | Antes | Después | Δ |
|---|---|---|---|---|
| cyclone | ISBL | 830 692,00 | 830 598,01 | −93,99 (−0,011 %) |
| leche_gloria | overall_status | ok | **warning** | cambio de estado |

**cyclone.** La alimentación del ciclón (S-fluegas, gas) lleva 2 % en masa
de sílice. `_mw_avg_kg_per_mol` la omitía: M = 30,95 g/mol de N₂ + CO₂
renormalizados. Ahora entra con 60,08 g/mol en el promedio aritmético que ya
usaba la función: M = 31,53 g/mol. La ρ de gas ideal sube 1,9 % y el caudal
del ciclón baja de 0,969 a 0,951 m³/s. El caudal físico, solo gas
(0,98·ṁ/ρ_gas), es 0,950 m³/s, así que el nuevo queda a 0,2 % de él. Pero
eso es casualidad: el polvo no es un gas ideal (ver §6).

**leche_gloria: ok → warning.** El aviso nuevo es del auditor de fase:

> [phase] S-mid: declarado phase='liquid' a T=55.0°C, P=0.16bar, pero la
> composición está en phase='two_phase' (V_frac=0.500).

S-mid es el concentrado que sale del primer efecto del evaporador:
P = 0,157 bar, T = 55,0 °C, 85,5 % de agua más lactosa, minerales, grasa y
proteína. Con M = 1 para los sólidos lácteos, estos sumaban el 99 % de los
moles. `_infer_phase_from_TP` iba entonces por la rama de varios
componentes, donde los no volátiles subían el punto de burbuja y la
corriente parecía subenfriada. Con las M reales, el agua es el 99,27 % de
los moles y se aplica la regla de componente dominante. La T de saturación
del agua a 0,157 bar es 54,90 °C, así que la corriente queda 0,10 K por
encima, dentro de la banda de ±0,5 K que el detector clasifica como
`two_phase`. Es lo que pasa en la planta: el líquido que sale de un efecto
está en su punto de ebullición. No se tocaron ni la banda ni el aviso.
Declarar S-mid como líquido saturado o two_phase, o contar la elevación
ebulloscópica de los sólidos (unas décimas de K), es decisión de Karma
(§6).

Ninguna clave del golden cambia en los otros 16 ejemplos que tenían
especies con M = 1.

## 5. Cambio 2 (commit aparte): densidad líquida sin 800 kg/m³ ni omisiones silenciosas

`thermo_db.condensed_density(nombre, T)` → `(ρ, fuente)`:

1. `thermo_db`: líquido saturado por Spencer-Danner-Rackett, como antes;
2. `data/condensed_density.json` (nuevo): ρ = a + b·T del condensado puro,
   con fuente y estado por entrada;
3. sin dato: `pressure_drop._density_kg_m3` usa el supuesto de 800 kg/m³
   (`RHO_SIN_DATO`, sin fuente; el mismo número de antes) y **registra el
   hueco** (`[W-PROP] … sin densidad líquida … se usó el supuesto de
   800 kg/m³, sin fuente`). Antes era silencioso.

   Primero se probó omitir la especie, como con M. En talara, las bombas
   P-VGO y P-RESID mueven crudo y residuo puros (sin ρ en ninguna base) y
   se quedaban sin ρ y con potencia 0. Ese caso lo detecta
   `tests/test_talara_physics_audit.py::test_talara_pressure_changes_have_equipment_and_work`
   (un aumento de presión sin trabajo). Con potencia 0, el dimensionamiento
   les asignaba además su tamaño por defecto de 10 kW (ISBL +0,04 %).
   Un supuesto con aviso es más honesto que un trabajo nulo, así que se
   dejó el supuesto.

| Especie | ρ (kg/m³), T en °C | Fuente | Estado |
|---|---|---|---|
| limestone | 2710 | CRC Handbook of Chemistry and Physics, secc. 4, «Physical Constants of Inorganic Compounds» (calcita) | dato con fuente, página por verificar |
| sodium_chloride | 2170 | CRC, secc. 4 (NaCl) | dato con fuente, página por verificar |
| sucrose, glucose, lactose | 1599,1 − 0,31046·T | Choi y Okos (1986), *Food Engineering and Process Applications*, vol. 1, pp. 93–101 (carbohidrato) | dato con fuente, página por verificar |
| milk_fat | 925,59 − 0,41757·T | Choi y Okos (1986), grasa | ídem |
| milk_protein | 1329,9 − 0,5184·T | Choi y Okos (1986), proteína | ídem |
| milk_ash | 2423,8 − 0,28063·T | Choi y Okos (1986), cenizas | ídem |
| crude_oil, atmospheric_residue | 800 (supuesto) | — | **aviso [W-PROP]** |
| methane, h2s (disueltos, por encima de su Tc) | 800 (supuesto) | — | **aviso [W-PROP]** |

**Sobre las fuentes.** Los valores se citan de memoria: este agente no pudo
abrir los originales (la red del entorno no llega a esos sitios). Por eso
cada entrada lleva el estado «página por verificar» y debe tratarse como
supuesto hasta que alguien confirme tabla y página. Como control, la regla
de volúmenes aditivos con estos valores da 1227 kg/m³ para sacarosa al 50 %
a 20 °C (tabla de sacarosa, ≈1230) y 1119 kg/m³ para salmuera de NaCl al
20 % (≈1148, −2,5 %): mucho más cerca que omitir el soluto o suponerle
800 kg/m³.

### Goldens movidos por el cambio 2

Comparados contra el golden del cambio 1. Ningún ejemplo cambia de estado.

| Ejemplo | Clave | Antes | Después | Causa |
|---|---|---|---|---|
| agitated_blend | sum_duty | 0,929658 | 0,884605 | sacarosa 800 → 1593 kg/m³: sube ρ y baja la potencia de bomba (W = ṁ·ΔP/(ρ·η)) |
| centrifuge | sum_duty, max_energy_imbalance | 0,255366 | 0,231102 | la caliza (15 %) entra en ρ: 997 → 1102 kg/m³ |
| chloralkali_hcl | sum_duty | −65,032972 | −65,036718 | el NaCl entra en ρ |
| double_effect | sum_duty | 5200,350365 | 5200,325135 | sacarosa |
| leche_gloria | sum_duty, max_energy_imbalance | 473,202293 / 0,879141 | 473,171230 / 0,852441 | sólidos lácteos en ρ |
| quimpac | sum_duty | 11,636201 | 11,632207 | NaCl |
| salt_crystal | sum_abs_temperature, hash_temperature | 342,408096 | 342,406955 | NaCl: menos potencia de bomba y menos calentamiento del fluido bombeado (−0,0011 K en suma) |
| sugar | sum_duty, max_energy_imbalance | 44 527,182443 / 1,767882 | 44 527,018507 / 1,603946 | sacarosa, glucosa y caliza |
| talara | sum_duty | 6235,624528 | 6235,596067 | el NaCl (0,25 %) entra en ρ |

**talara.** Ahora tiene cuatro avisos `[W-PROP]` de densidad: crude_oil,
atmospheric_residue, h2s y methane siguen con el supuesto de 800 kg/m³,
pero ya no en silencio. El ISBL no cambia. El estado sigue en `warning`.

## 6. Lo que queda para Karma

- ~~**Promedio de M con fracciones másicas.**~~ Corregido después, en su
  propio PR: ver §7.
- **S-mid de leche_gloria**: ver §4.
- `_reaction_all_species_have_mw` (`flowsheet_solver.py`) y los balances
  atómicos de `reactions_db.py` siguen leyendo M solo de `thermo_db`.
  Deciden si una reacción se puede conectar; no son conversiones masa↔mol
  de corrientes, y cambiarlos tocaría el motor de reacciones.
- Las M de los pseudocomponentes (tabla del §3).
- **Crudo y residuo de talara sin ρ.** Hace falta una ρ con fuente para los
  pseudocomponentes de petróleo, por ejemplo la gravedad API del crudo de
  Talara. Mientras no la haya, siguen con el supuesto de 800 kg/m³ y el
  aviso [W-PROP]. Lo mismo para methane y h2s disueltos en líquido.
- `equipment_sizing` le pone 10 kW por defecto a una bomba con potencia 0,
  sin avisar. Es anterior a este PR, pero apareció en la prueba descrita en
  el §5.
- **leche_gloria salió de `CLEAN_EXAMPLES`** (`tests/test_examples_clean.py`)
  por el aviso de S-mid. El auditor exime a la corriente saturada «casi
  pura» con una fracción **másica** mayor que 0,95. En cambio,
  `_infer_phase_from_TP` decide que hay un componente dominante con una
  fracción **molar** mayor que 0,99. Con sólidos pesados las dos bases no
  coinciden. Unificarlas silenciaría el aviso, y eso no se hizo.
- **Verificar las páginas** de CRC y de Choi y Okos (§5).

## 7. M media de mezclas con fracciones másicas, y el polvo fuera del gas

PR aparte, sobre el anterior (rama
`claude/zealous-johnson-qqt4r9-mw-media-gases`). Era el primer pendiente
del §6.

### El error

Las composiciones del simulador son fracciones **másicas** wᵢ. La masa
molar media de una mezcla es su masa entre sus moles:

    M = Σwᵢ / Σ(wᵢ/Mᵢ)   (= Σyᵢ·Mᵢ con fracciones molares yᵢ)

La ρ de gas del dimensionamiento, la del ΔP de tuberías y el ΔP
compresible usaban **Σwᵢ·Mᵢ**, es decir, trataban las fracciones másicas
como si fueran molares. El error es cero para un gas puro, pequeño si las Mᵢ
se parecen y enorme si no:

| Mezcla (fracciones másicas) | M de antes, Σwᵢ·Mᵢ | M correcta | Error de antes |
|---|---|---|---|
| H₂/CH₄ 50/50 | 9,028 | 3,582 | +152 % |
| Aire húmedo saturado a 40 °C y 1 atm (w_agua = 0,0466) | 28,459 | 28,172 | +1,0 % |
| Gas de síntesis de talara, `C-syngas-seco` (CO₂ 0,806; H₂ 0,150; CH₄ 0,033; CO 0,011) | 36,60 | 10,51 | +248 % |
| Gas agrio de talara, `Gas-agrio-R-HTN` (H₂S 0,805; H₂ 0,195) | 27,82 | 8,30 | +235 % |

Mᵢ de `thermo_db` (H₂ 2,016; CH₄ 16,04; aire 28,97; agua 18,015). El aire
húmedo: p_sat(40 °C) = 7,384 kPa por IAPWS-IF97 (`steam_tables.py`), y =
0,07288, w = y·M_agua/M. Con el promedio de antes la ρ de gas sale
proporcionalmente más alta y el caudal volumétrico más bajo: un recipiente,
una válvula o un ciclón que se dimensiona por caudal queda chico.

### Sitios (grep amplio del repo)

Se buscó todo promedio de M (`+= w * mw`, `.mw *`, `mw_avg`, `mw_mix`,
`MW_v`…) en los `.py` de la raíz.

| Sitio | Qué hacía | Ahora |
|---|---|---|
| `equipment_sizing._mw_avg_kg_per_mol` | Σwᵢ·Mᵢ, polvo incluido | M del gas, `thermo_db.mixture_molar_mass(gas_phase=True)` |
| `equipment_sizing._rho_estimate` (gas) y la ρ_V de `size_tower` | P·M/(R·T) con la M de arriba | `thermo_db.ideal_gas_density` |
| `pressure_drop._density_kg_m3`, rama gas | Σwᵢ·Mᵢ, polvo incluido | `thermo_db.ideal_gas_density` |
| `pressure_drop.stream_pressure_drop`, ΔP compresible | Σwᵢ·Mᵢ, polvo incluido | M efectiva = ρ·R·T/P, la de la ρ de arriba |
| `components.mw_mix` (sin uso en el repo) | Σwᵢ·Mᵢ | delega en `mixture_molar_mass` |
| `compressor_thermo.mixture_molecular_weight` (compresores y expansores, `_compressible_props`) | ya era Σwᵢ/Σ(wᵢ/Mᵢ), con su propia lectura de M | delega en `mixture_molar_mass(strict=True)`; mismo resultado, todas las especies cuentan (ver abajo) |
| `stream_inspector.mix_molar_mass` y la ρ de gas del inspector | ya era Σwᵢ/Σ(wᵢ/Mᵢ) con thermo_db → components.py (D4.3, PR #186), con su propio bucle; la ρ de gas usaba esa M, polvo incluido | el valor sale de `mixture_molar_mass` y las fuentes de `thermo_db.molar_mass`; la ρ de gas, de `ideal_gas_density` |
| `mccabe_thiele` (`MW_v`) | x_D·M_LK + (1 − x_D)·M_HK con x_D **molar** | ya correcto; no se tocó |
| conversiones masa↔mol del solver (`_mass_to_mol`, flash, columnas), `cooling_tower`, `reactions_db` | wᵢ/Mᵢ por especie, no un promedio | sin cambio |

`tests/test_mw_media_gases.py::test_no_queda_promedio_aritmetico_de_m_en_el_codigo`
vigila que no vuelva un `+= w * mw`.

### Una sola función

`thermo_db.mixture_molar_mass(composición, contexto, gas_phase=False,
strict=False)` → g/mol, con Mᵢ por la cadena del §3 (thermo_db →
components.py → hueco [W-PROP]). `strict=True` devuelve None si falta una
Mᵢ (lo que ya hacía el compresor); si no, la especie se omite y queda
registrada.

`thermo_db.ideal_gas_density(composición, T, P)` → kg/m³ de una corriente
gaseosa, con polvo si lo lleva:

- el gas (especies volátiles) es gas ideal: ρ_g = P·M_g/(R·T), con M_g de
  `mixture_molar_mass(gas_phase=True)`;
- el polvo viaja con el gas como masa sin presión parcial (modelo
  homogéneo): 1/ρ = w_g/ρ_g + Σ w_s/ρ_s, con ρ_s de `condensed_density`
  (§5). Si un sólido no tiene ρ_s se desprecia su volumen: con ρ_s de al
  menos 1000 kg/m³ y ρ_g del orden de 1 kg/m³, el error relativo es menor
  que w_s·ρ_g/ρ_s, del orden de 1e-5.

Así ṁ/ρ es el caudal real, el del gas más el del polvo. Antes, en el ciclón
con 2 % de sílice, el polvo contaba como un gas de 60 g/mol.

### Criterio para sacar una especie de la fase gas

`thermo_db.is_nonvolatile(nombre)` es verdadero si:

1. su temperatura normal de ebullición (la de `thermo_db` si la tiene; si
   no, la de `components.py`) es de al menos 1000 °C
   (`NONVOLATILE_TB_C`). `components.py` marca con 99999 °C a lo que no
   hierve (sílice, caliza, cal, sólidos lácteos, almidón, biomasa,
   polietileno…); NaCl (1465 °C) y NaOH (1388 °C) también quedan fuera. A
   las temperaturas de proceso del simulador su presión de vapor es
   despreciable; o
2. no tiene Tc en `thermo_db` y sí tiene ρ de condensado en
   `data/condensed_density.json`: sacarosa, glucosa y lactosa.
   `components.py` les pone como «Tb» 146–186 °C, que es su fusión; se
   descomponen sin hervir.

Una especie sin Tb en ninguna base se trata como volátil, como antes. Los
pseudocomponentes de petróleo (crudo, Tb 280 °C en `components.py`) son
volátiles: la `S-3` de `cdu` es crudo vaporizado.

El compresor no aplica el criterio: su modelo (`compressor_thermo`) aplica
R/M y el Cp a todo el caudal másico, y ahí se dejó la M de la corriente
entera, como antes. El único compresor de los ejemplos con polvo es el
`CP-101` de `cyclone` (2 % de sílice); separar el polvo del trabajo de
compresión es otra pregunta (§8).

### Ejemplos que se mueven

Se regeneró `_golden.json` con `export_examples.py` y se comparó con el
golden de la base (este PR #195 unido con `main` del 2026-12-25, con #186
a #193). Solo cambia la clave `ISBL`, en 8 ejemplos; ningún `overall_status`, `sum_duty` ni hash se mueve
(ningún ejemplo tiene tuberías de gas con `is_pipe`, así que el ΔP
compresible no cambia ningún golden).

| Ejemplo | ISBL antes | ISBL después | Δ |
|---|---|---|---|
| blower | 19 211,36 | 19 217,18 | +0,03 % |
| chloralkali_hcl | 6 692 230,47 | 6 700 764,99 | +0,13 % |
| cw_loop | 630 335,57 | 630 358,30 | +0,004 % |
| cyclone | 830 598,01 | 830 745,01 | +0,02 % |
| hno3 | 10 637 955,30 | 10 640 630,93 | +0,03 % |
| industrial | 244 101 849,71 | 244 108 406,53 | +0,003 % |
| nested_recycle | 3 762 378,35 | 3 893 875,50 | +3,5 % |
| talara | 50 934 365,74 | 53 842 955,71 | **+5,7 %** |

Equipos cuyo tamaño cambia (S del dimensionamiento, misma corriente de
entrada; M en g/mol):

| Ejemplo | Equipo | Corriente | M antes → M gas | S antes → después |
|---|---|---|---|---|
| blower | FN-101 (ventilador) | S-air (N₂/O₂) | 28,85 → 28,76 | 3,2277 → 3,2372 (+0,3 %) |
| cw_loop | FN-101 (ventilador axial) | S-air (1 % agua) | 28,83 → 28,67 | 5,3835 → 5,4125 (+0,5 %) |
| chloralkali_hcl | VLV-Cl2 | S-Cl2-rxn (Cl₂ 0,956; agua) | 68,59 → 62,81 | 6,918 → 7,554 (+9,2 %) |
| chloralkali_hcl | VLV-H2 | S-H2-rxn (H₂ 0,897; agua) | 3,67 → 2,22 | 5,669 → 9,373 (+65 %) |
| chloralkali_hcl | R-202-ABS | S-HCl-gas | 35,56 → 33,95 | 0,7777 → 0,8147 (+4,8 %) |
| cyclone | CY-101 | S-fg-c (N₂/CO₂ + 2 % sílice) | 31,53 → 30,01 (sin sílice) | 0,9513 → 0,9794 (+3,0 %) |
| hno3 | R-401 | A11-NOx-ox (N₂, NO₂, agua) | 30,95 → 29,50 | 2,828 → 2,967 (+4,9 %) |
| industrial | PCV-203 | S-purge (CO, CH₄, H₂, metanol) | 21,01 → 8,20 | 2,917 → 7,474 (+156 %) |
| nested_recycle | V-102 | S-vap (metanol 0,779; agua) | 28,93 → 27,33 | 435,65 → 461,25 (+5,9 %) |
| talara | V-GAS-R-HTN / HTD / HTF (válvulas) | gas agrio H₂S/H₂ | 27,8–29,6 → 8,3–10,5 | ×3,4 / ×2,8 / ×3,2 |
| talara | V-SYNGAS-AGUA | C-syngas-enfriado | 30,79 → 12,08 | 177,3 → 451,9 (×2,5) |
| talara | PSA-H2 | C-syngas-seco | 36,60 → 10,51 | 102,5 → 357,1 (×3,5) |

En talara los recipientes de gas de síntesis y las válvulas de gas agrio
llevan mucho H₂ en moles (el 15 % en masa de H₂ del gas seco es el 78 % en
moles), así que con el promedio de antes su caudal salía 2,5 a 3,5 veces
más chico. En el ciclón, el caudal de diseño pasa a ser el del gas solo:
0,98·ṁ·R·T/(P·M_g), más el volumen del polvo (despreciable). El §4 decía
que el caudal «físico» era 0,950 m³/s, pero se calculó con la M aritmética
del gas (30,95); con la M correcta (30,01) es 0,979.

### Inspector de corrientes (capturas)

`tools/capturas_mw_gases.py`, antes (`main` con D4.3) y después, tema
claro y oscuro, con un gas con 2 % en masa de sílice como la S-fluegas de
`cyclone` (N₂ 0,80; CO₂ 0,18; 185 °C; 1,013 bar; 50 000 t/a): la M de la
mezcla (30,32 g/mol, sílice incluida) y el flujo molar no cambian; la ρ
pasa de 0,806 a 0,815 kg/m³ y el caudal de 7 079,11 a 7 007,67 m³/h
(−1,0 %), porque los moles de sílice ya no cuentan como moles de gas que
ocupan volumen. Capturas:
`docs/capturas/mw_gases_inspector_polvo_{antes,despues}_{claro,oscuro}.png`.
Una corriente sin polvo no cambia.

### Pruebas

`tests/test_mw_media_gases.py`: H₂/CH₄ 50/50 en masa contra el cálculo a
mano (3,5818 g/mol; Σwᵢ·Mᵢ daba 9,028), igualdad con Σyᵢ·Mᵢ, ρ de gas en
la hidráulica, en el dimensionamiento y en la velocidad del ΔP compresible;
sílice y caliza excluidas del gas (con y sin ρ de sólido); el compresor y
`components.mw_mix` usan la misma función; y la guarda contra el promedio
aritmético. En `tests/test_masa_molar_solidos.py` la prueba de la M de
dimensionamiento con sílice pasa a esperar la M del aire (antes esperaba
el promedio aritmético con la sílice).

### Lo que queda para Karma (§8 del ROADMAP)

- **Compresor con polvo.** `compressor_thermo` sigue usando la M de la
  corriente entera (sílice incluida) en R/M. ¿Se separa el polvo del
  trabajo de compresión? Movería el `CP-101` de `cyclone`.
- **Agua líquida en corrientes declaradas gas.** `C-syngas-enfriado` de
  talara está a 40 °C y 20 bar con 31 % en masa de agua, declarada gas; el
  agua debería estar casi toda condensada. Con la M correcta su recipiente
  crece ×2,5. No se tocó la fase.
- `mccabe_thiele` promedia la ρ líquida con fracciones molares
  (x_D·ρ_LK + (1 − x_D)·ρ_HK); lo correcto es 1/Σ(wᵢ/ρᵢ). No es M y no
  se tocó.

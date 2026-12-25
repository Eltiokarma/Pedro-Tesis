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

- **Promedio de M con fracciones másicas.** `_mw_avg_kg_per_mol`, la ρ de
  gas de `_density_kg_m3` y el ΔP compresible promedian M como Σwᵢ·Mᵢ con
  wᵢ **másicas**. El M medio correcto en base másica es 1/Σ(wᵢ/Mᵢ). No se
  cambió porque movería el ISBL y los ΔP de todos los ejemplos con gases
  mezclados, que no tienen nada que ver con esta pregunta. Además, en una
  corriente de gas con polvo el sólido no debería entrar en la ρ de gas
  ideal.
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

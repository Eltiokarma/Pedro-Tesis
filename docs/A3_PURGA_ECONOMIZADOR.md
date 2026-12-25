# A3.5 Recuperación de calor de purga y A3.6 Economizador

Fecha: 2026-12-24 · Ramas: `claude/zealous-johnson-qqt4r9-a3-5-purga`
(A3.5, apilada sobre A3.2) y `claude/zealous-johnson-qqt4r9-a3-6-economizador`
(A3.6, apilada sobre A3.5).

Dos medidas de ahorro del lado de la caldera (roadmap, Frente A). Ninguna
se agregó a los ejemplos existentes: eso es A4. Mismo recorrido que A3.1 y
A3.2 (`docs/A3_TRAMPA_FLASH.md`).

## A3.5 Recuperación de calor de purga de caldera

### Decisión: componer bloques que ya existen

El sistema de recuperación de purga de los manuales es un tanque flash
(su vapor va al desaireador) y un intercambiador de placas que precalienta
el agua de reposición con el condensado del tanque antes del drenaje. Los
dos equipos ya estaban: `"Flash tank — condensate"` (A3.2) y
`"Heat exch. — flat plate"` (catálogo de Turton, 4 puertos que no se
mezclan). Lo que faltaba era **la purga misma**: la caldera tenía el
puerto `blowdown`, pero el solver no sabía repartir el agua de
alimentación (con una corriente en `blowdown` el balance de masa fallaba
con el 100 % de desbalance). Por eso A3.5 no crea un eq_type ni un glifo
nuevos (los tres glifos ya están en `tests/test_glyph_coverage.py`): agrega
el modelo de purga a la caldera y la evidencia de lo que recupera la
cadena. Un bloque compuesto «recuperador de purga» duplicaría el flash y
el intercambiador; si A7 necesita los recuperadores empaquetados del
mercado, serán una entrada de catálogo con este mismo modelo detrás.

### Qué es en el simulador

Calderas `"Boiler — fire tube"` y `"Boiler — water tube"` (puertos de
siempre: `agua_in`, `combustible`, `vapor_out`, `blowdown`, `chimenea`).
Datos nuevos del bloque («Modo especial» del inspector):

| Campo                      | Unidad | Default | Significado |
|----------------------------|--------|---------|-------------|
| `boiler_blowdown_fraction` | — (el inspector la edita en %) | 0 | purga / alimentación; supuesto del usuario |
| `boiler_tds_feed_ppm`      | ppm    | 0       | sólidos disueltos del agua de alimentación (F) |
| `boiler_tds_max_ppm`       | ppm    | 0       | máximo admitido en la caldera (B) |

Con 0 en todo, o sin corriente en `blowdown`, la caldera es la de antes
(ningún ejemplo usa ese puerto: ningún golden se mueve).

### Modelo (`boiler_blowdown.py`)

    f = F/B (si están los dos TDS) o la fracción declarada
    ṁ_purga = f·ṁ_F,   ṁ_vapor = (1 − f)·ṁ_F

F/B sale del balance de sólidos con vapor sin sólidos: F·ṁ_F = B·ṁ_purga,
que es la forma de los manuales, ṁ_purga = F·ṁ_vapor/(B − F). La purga sale
líquida saturada a la presión del domo (la del vapor de salida) a T_sat de
IF97. Si el usuario fija el vapor y no la alimentación, la purga se
escribe y la alimentación la deduce el balance genérico (ṁ_F = ṁ_vapor/(1
− f)). El duty de la caldera sigue saliendo del balance Σ(ṁ·h) con la misma
entalpía del solver, ahora con la purga incluida.

El solver la resuelve en la pasada de masa, en el lazo térmico, tras el
solver hidráulico (P del domo final) y una vez más para los mensajes.

**Recuperación** (`recovery_chain`): sigue la purga aguas abajo por tanques
flash e intercambiadores y suma, con la misma entalpía, la energía que se
lleva el vapor flash, la que entrega cada intercambiador y la que se va al
drenaje, sobre la temperatura del agua de reposición que entra al primer
intercambiador (el límite de lo recuperable; 25 °C si no hay
intercambiador):

    E_purga = E_flash + Σ Q_hx + E_drenaje,    E = H − ṁ·h_l(T_ref)

Cierra a 1e-16. «Recuperado» = 1 − E_drenaje/E_purga.

**Avisos:** purga conectada sin fracción ni TDS (no se calcula), TDS
máximo ≤ TDS de alimentación, fracción ≥ 1, fracción sin corriente en
`blowdown`, alimentación que no es agua pura, P del domo fuera de IF97,
cruce de temperaturas en las placas (la purga sale más fría que la
reposición que entra, o la reposición sale más caliente que la purga).

### Verificación

**No se pudo consultar en esta sesión ningún ejemplo resuelto publicado**
(DOE *Recover Heat from Boiler Blowdown*, Steam Tip Sheet #10; *Minimize
Boiler Blowdown*, #9; Spirax Sarco, *The Steam and Condensate Loop*): la
red de la sesión no alcanza energy.gov, nrel.gov, iapws.org ni
spiraxsarco.com. Los casos se declaran como sigue
(`tests/test_a3_purga.py`; caso tipo: caldera a 10 bar g, 10 t/h de
alimentación a 105 °C, 5 % de purga; flash a 0,2 bar g; 2 t/h de
reposición a 15 °C; drenaje a 25 °C, números elegidos):

| Caso | Clase (VERIFICACION_SOLVER_TRANSITORIO) | Resultado |
|---|---|---|
| f = F/B y ṁ_purga = F·ṁ_vapor/(B − F) con F = 250, B = 3500 ppm | límite analítico (balance de sólidos) | 7,143 %, 714,3 kg/h; identidad a 1e-12 |
| Fracción de flash de la purga 11,013 → 1,213 bar a frente a IF97 puro | límite analítico | 15,122 % frente a 15,195 % (1,6 kJ/kg = 0,073 % de h_fg) |
| h de la purga sobre 25 °C frente a IF97 puro | comparación ejecutada | 674,5 frente a 676,6 kJ/kg (error e del líquido, A2.3) |
| Calor al agua de reposición frente a IF97 puro del lado caliente | comparación ejecutada | 39,52 frente a 39,57 kW (−0,13 %) |
| Σṁ y Σ(ṁ·h) del tanque y de las placas; E_purga = E_flash + Q + E_drenaje | límite analítico (conservación) | ≤ 1e-9; cierre 2e-16 |
| Recuperado en el caso tipo | caso de prueba | 95,0 % (55,0 kW flash + 39,5 kW placas de 99,5 kW) |

Para quien lo verifique contra la fuente: la Tip Sheet #10 del DOE trae un
ejemplo de recuperación con flash + intercambiador y la #9 la purga desde
TDS; Spirax Sarco, bloque 3 (calderas), trae la fórmula F·S/(B − F). Las
páginas no se verificaron en esta sesión.

### Supuestos y límites

- El TDS no es una especie: la purga sigue siendo agua pura para la
  entalpía (unos miles de ppm mueven h menos que el error del líquido del
  modelo, A2.3). Es un dato del bloque.
- Purga continua estacionaria; la de fondo (intermitente) no se modela.
- P del domo = la del vapor de salida (sin pérdida de carga interna).
- La recuperación solo se reconoce si la purga llega sola al tanque flash
  (si se mezcla con otra corriente deja de ser «la purga»).
- La T de drenaje (o la de la reposición caliente) la declara el usuario:
  el intercambiador de placas genérico no tiene modelo de aproximación.
- Del lado del combustible y la chimenea la caldera sigue como antes (la
  combustión no se modela aquí).

### Inspector y capturas

- «Modo especial» de la caldera: fracción de purga (%), TDS de
  alimentación y TDS máximo.
- Diagnóstico: tarjeta «Purga de caldera» (fracción y su origen, purga
  saturada, vapor, energía de la purga, vapor flash, intercambiador,
  recuperado, fuente). La tarjeta «Caldera» sigue mostrando el vapor del
  puerto `vapor_out`, no la purga.
- Capturas (`tools/capturas_a3_vapor.py purga …`, offscreen): «antes» con
  el código de A3.2, donde la caldera no reparte y la cadena queda sin
  caudales; «después», con la purga por TDS y la recuperación:
  `docs/capturas/a3_5_{lienzo,inspector,inspector_especial}_{antes,despues}_{claro,oscuro}.png`.

## A3.6 Economizador de gases de chimenea

### Decisión: un eq_type propio sobre el intercambiador de 4 puertos

En el catálogo no había economizador. Los intercambiadores existentes
resuelven el balance, pero no saben qué lado es el gas ni avisan de lo que
importa en un economizador (rocío ácido, ebullición del agua). Se agrega
`"Heat exch. — economizer"` con los nombres de puerto de los
intercambiadores (`tube_*` para el agua, `shell_*` para el gas): así el
solver lo trata con sus dos lados separados (propagación de masa por lado,
detección de ciclos por lado) sin código nuevo, y lo propio del
economizador vive en `economizer.py`.

### Qué es en el simulador

eq_type `"Heat exch. — economizer"`, tag `E`.

| Puerto      | Lado / posición | Clase       | Para qué                                   |
|-------------|-----------------|-------------|--------------------------------------------|
| `shell_in`  | abajo, 0,50     | proceso in  | gas de combustión de la caldera (`chimenea`) |
| `shell_out` | arriba, 0,50    | proceso out | gas a la chimenea                          |
| `tube_in`   | derecha, 0,30   | proceso in  | agua de alimentación (BFW) del desaireador |
| `tube_out`  | izquierda, 0,70 | proceso out | BFW precalentada a la caldera              |

El agua entra arriba y sale abajo, en contracorriente con el gas que sube.

Datos del bloque («Modo especial» del inspector):

| Campo             | Unidad | Default | Significado |
|-------------------|--------|---------|-------------|
| `econ_gas_out_C`  | °C     | 0       | T de salida del gas; 0 = sin dato (se resuelve como cualquier intercambiador, o con la T fijada en la corriente) |
| `econ_acid_dew_C` | °C     | 120     | límite de rocío ácido **declarado** para los avisos |

### Modelo (`economizer.py`)

    Q = H_gas,in − H_gas,out(T_gas,out)
    h_agua,out = h_agua,in + Q/ṁ_agua   →   estado del agua por (h, P)

con H de la misma función del solver. El estado del agua sale de la
entalpía (`steam_trap.isenthalpic_state`): líquido subenfriado, o mezcla
saturada a T_sat de IF97 con su título si h_out ≥ h_l(P). El solver lo
resuelve en la pasada de masa, en el lazo térmico y tras el solver
hidráulico; la propagación de presión no pisa sus salidas (ΔP = 0,
supuesto). Sin dato de la T del gas, el bloque queda en manos del
intercambiador genérico de 4 puertos y aquí solo se evalúan los avisos.

**Avisos:**

- **Ebullición** (economizador vaporizante, *steaming*): el agua llega a
  h_l(P); sale como mezcla a T_sat con su título.
- **Rocío ácido:** el gas sale bajo el límite declarado; y, aparte, el
  agua *entra* bajo ese límite: con el coeficiente del agua mucho mayor
  que el del gas, el metal del extremo frío queda cerca de la T del agua
  y condensa aunque el gas salga por encima. Con el default de 120 °C y
  BFW de desaireador (~105 °C) este segundo aviso aparece: es correcto
  para un combustible con azufre y conservador para gas natural sin
  azufre, donde el usuario puede bajar el límite a su rocío real.
- Cruce de temperaturas (el gas sale más frío que el agua que entra, o el
  agua sale más caliente que el gas que entra), gas que no se enfría,
  lado de tubos que no es agua pura, salidas sin conectar.

El inspector muestra además la aproximación a la saturación,
T_sat − T_agua,out.

### Verificación

**No se pudo consultar el ejemplo resuelto del DOE** (*Use Feedwater
Economizers for Waste Heat Recovery*, Steam Tip Sheet #3): la red de la
sesión no alcanza energy.gov ni nrel.gov. Tampoco se verificó la regla
práctica de esa hoja (≈ 1 % de eficiencia por cada 40 °F de enfriamiento
del gas); queda para cotejar con el PDF y no se usa en el código. Caso
tipo (`tests/test_a3_economizador.py`, números elegidos): gas de gas
natural (72 % N₂, 15 % CO₂, 11 % H₂O, 2 % O₂ en masa), 11 t/h de 250 a
150 °C; BFW 10 t/h a 105 °C y 11,5 bar a.

| Caso | Clase (VERIFICACION_SOLVER_TRANSITORIO) | Resultado |
|---|---|---|
| Σ(ṁ·h) entra = sale; Q del gas = Q del agua | límite analítico (conservación) | 3,9e-12 (líquido, inversión de T); 1,3e-16 vaporizante |
| T de salida del agua frente a IF97 región 1 con el mismo Q | comparación ejecutada | 134,71 frente a 134,68 °C (Q = 349,9 kW) |
| Umbral de ebullición h_out = h_l(P) | límite analítico | 3 618 kg/h: con +0,1 % de agua sale líquida, con −0,1 % hierve |
| Vaporizante (1 t/h de agua, gas a 110 °C) | caso de prueba | sale a T_sat 186,05 °C con título 0,705 y los tres avisos |

El lado del gas usa el modelo de entalpía de gases del solver; aquí no se
cotejó contra tablas independientes (no es parte de A3.6).

### Supuestos y límites

- Rocío ácido: límite declarado, no calculado (no hay SO₃ en el modelo).
  120 °C (gas natural) y ~150 °C (combustibles con azufre) son los valores
  de diseño usuales que da la literatura de economizadores; no se
  verificó una página en esta sesión.
- Sin pérdidas al ambiente ni caída de presión; no dimensiona el banco
  (aletas, pasos).
- Costo: curva del enfriador por aire de Turton (banco de tubos aleteados
  con gas por fuera), **supuesto**; U = 50 W/m²·K y ΔT_lm = 70 K de
  `equipment_sizing` son órdenes de magnitud supuestos, no datos de un
  fabricante. El catálogo comercial (A7) los reemplaza.

### Glifo, paleta e inspector

- Glifo `economizador`: tramo de ducto vertical con el serpentín del BFW
  cruzándolo, gas de abajo arriba (flecha) y las conexiones de agua en
  contracorriente; tokens de tema y trazos de `glyph_specs`. Grupo de
  paleta «hx», ícono `eq-economizer`, símbolo `hx-air-cooled` de
  `pfd_symbols` (banco de tubos con gas por fuera).
- «Modo especial»: T de salida del gas y límite de rocío ácido.
  Diagnóstico: tarjeta «Economizador» (calor recuperado, gas, agua,
  aproximación, fuente; estado «Sin ebullición»/«Vaporizante» y «Bajo
  rocío ácido»).
- Capturas (`tools/capturas_a3_vapor.py economizador …`): «antes» con el
  código de A3.5 (el bloque es un intercambiador de tubo y coraza con la
  T de la chimenea fijada), «después» con el economizador:
  `docs/capturas/a3_6_{lienzo,paleta,glifos,inspector,inspector_especial}_{antes,despues}_{claro,oscuro}.png`.

## Propuesta (pendiente de Karma): rocío del extremo frío según el combustible

Rama `claude/zealous-johnson-qqt4r9-econ-rocio`. **Propuesta para que
Karma decida; no se adopta sin su aprobación.**

### Problema

Con `econ_acid_dew_C` = 120 °C por defecto y el BFW del desaireador a
~105 °C, el aviso del extremo frío («el agua entra bajo el límite de rocío
ácido») salta **siempre**, también para gas natural sin azufre, donde lo
único que condensa es el agua del gas, a ~55–60 °C.

### Qué cambia

Datos nuevos del bloque («Modo especial»):

| Campo                     | Unidad | Default | Significado |
|---------------------------|--------|---------|-------------|
| `econ_fuel`               | —      | `""`    | `""` no declarado, `gas_natural`, `fuel_oil`, `carbon` |
| `econ_fuel_sulfur_pct`    | % masa | 0       | azufre del combustible (fuel oil, carbón) |
| `econ_so3_conversion_pct` | %      | 2       | SO₂ → SO₃ en la caldera, **supuesto** |
| `econ_acid_dew_C`         | °C     | **0** (antes 120) | límite fijo; 0 = según el combustible |

Regla (`economizer.dew_limit`):

1. `econ_acid_dew_C` > 0: manda el valor del usuario («declarado»).
2. Combustible no declarado: **120 °C, el valor conservador de siempre**,
   con un aviso que dice que es supuesto (estado «Rocío supuesto» en la
   tarjeta).
3. Gas natural (o fuel oil/carbón sin % S): **rocío del agua**,
   T_sat IF97 a p_H2O = y_H2O·P, con y_H2O desde la composición en masa
   del gas y las M de `thermo_db` (límite analítico).
4. Fuel oil o carbón con azufre: **rocío del H₂SO₄ por Verhoff-Banchero**
   con p_H2O del gas y p_SO3 = y_SO3·P. El SO₃ sale, en este orden, del
   SO₃ de la composición del gas, del SO₂ de la composición × conversión,
   o del azufre del combustible de la caldera de origen (la corriente del
   puerto `combustible` del bloque que manda el gas: S → SO₂ completo,
   × conversión). Si no hay cómo estimarlo: 150 °C, supuesto, con aviso.
   El límite nunca baja del rocío del agua.

Verhoff y Banchero (1974), presiones en mmHg y T en K:

    1000/T = 2,276 − 0,0294·ln p_H2O − 0,0858·ln p_SO3
             + 0,0062·ln p_H2O·ln p_SO3

F. H. Verhoff y J. T. Banchero, «Predicting dew points of flue gases»,
*Chem. Eng. Prog.* 70(8), 71–72 (1974). **Fuente no verificada en esta
sesión:** la red no alcanza el original ni las copias (ogj.com, dtic.mil,
iapws.org, atlantis-press.com, unipd.it rechazados); los coeficientes y
las unidades (mmHg) vienen de fuentes secundarias vistas en un buscador,
que además discrepan en el volumen (70 u 78). Tampoco se cotejó un punto
publicado: el de la prueba (10 % H₂O, 10 ppm SO₃ → 137,30 °C) es un
cálculo a mano de la misma ecuación. La literatura posterior indica que
Verhoff-Banchero sobrestima el rocío con más de ~15 % vol de agua.

### Verificación (`tests/test_econ_rocio.py`)

Gas tipo de A3.6 (72 % N₂, 15 % CO₂, 11 % H₂O, 2 % O₂ en masa; 1,05 bar a;
11 t/h), BFW a 105 °C; combustible de la caldera 700 kg/h (números
elegidos).

| Caso | Clase | Resultado |
|---|---|---|
| Gas natural: y_H2O = 0,170, p_H2O = 0,179 bar → T_sat IF97 | límite analítico | 57,7 °C; sin aviso del extremo frío |
| Sin combustible declarado | supuesto (conservador) | 120 °C + aviso «SUPUESTO»; avisa el extremo frío como antes |
| Fuel oil 1 % S (SO₃ = 11,1 ppm con 2 % de conversión) | caso de prueba (Verhoff-Banchero, sin punto publicado) | 144,4 °C |
| Fuel oil 3 % S (33,2 ppm) / carbón 2 % S (22,1 ppm) | caso de prueba | 155,3 / 151,2 °C |
| Verhoff-Banchero a 76 mmHg H₂O y 0,0076 mmHg SO₃ | comparación con cálculo a mano | 137,30 °C |
| Con azufre y sin SO₃ estimable | supuesto | 150 °C + aviso |

### Ejemplos

**Ningún ejemplo usa el economizador** (es de A4): no se mueve ningún
golden. Un flowsheet guardado con A3.6 (PR #184) trae
`econ_acid_dew_C` = 120 y queda como «declarado» (mismo comportamiento que
hoy).

### Alternativas consideradas

- Bajar el default fijo a ~60 °C: sería no conservador para fuel oil.
- Calcular el SO₃ por equilibrio SO₂/SO₃: la conversión real depende del
  exceso de aire, la temperatura y el vanadio de la ceniza; un supuesto
  editable es más honesto.
- Otras correlaciones (Okkes 1987, ZareNezhad 2009, Haase-Borgmann): no se
  pudo leer ninguna con página en esta sesión; Verhoff-Banchero es la
  clásica que pidió Karma.

### Capturas

Inspector del economizador de A3.6 con gas natural declarado, «antes»
(código de `main`: límite fijo de 120 °C y aviso del extremo frío) y
«después» (rocío del agua 58 °C, sin aviso):
`docs/capturas/econ_rocio_{inspector,inspector_especial}_{antes,despues}_{claro,oscuro}.png`
(`tools/capturas_a3_vapor.py econ_rocio …`).

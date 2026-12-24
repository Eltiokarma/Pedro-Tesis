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

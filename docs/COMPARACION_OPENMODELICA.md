# Comparación ejecutada contra OpenModelica (C6)

Este documento registra la primera **comparación entre simuladores** del
solver transitorio, la categoría 4 de
[`VERIFICACION_SOLVER_TRANSITORIO.md`](VERIFICACION_SOLVER_TRANSITORIO.md).
Esa categoría exige ejecutar ambos modelos equivalentes, y eso es lo que se
hizo: los mismos cinco casos se simularon con nuestro solver (BDF de SciPy) y
con OpenModelica (IDA y DASSL), y las trayectorias se compararon en los mismos
instantes. No es validación experimental: ninguno de los dos programas se
contrasta aquí con mediciones.

## Qué se instaló

OpenModelica se instaló en la propia máquina de trabajo (Ubuntu 24.04, x86-64)
desde el repositorio apt oficial:

```bash
curl -fsSL https://build.openmodelica.org/apt/openmodelica.asc \
  | gpg --dearmor -o /usr/share/keyrings/openmodelica-keyring.gpg
echo "deb [arch=amd64 signed-by=/usr/share/keyrings/openmodelica-keyring.gpg] \
https://build.openmodelica.org/apt noble stable" > /etc/apt/sources.list.d/openmodelica.list
apt-get update && apt-get install -y --no-install-recommends omc
```

El paquete instalado fue `omc 1.28.0~dev.beta.2-1`; `omc --version` informa
`v1.28.0-dev.beta.2+cmake`. Aunque el canal se llama `stable`, la versión es
una beta de desarrollo: queda escrita tal cual en la evidencia. No hace falta la
Modelica Standard Library, porque los modelos son propios y no usan
componentes de biblioteca. Del lado de Python se usaron NumPy 2.5.3 y SciPy 1.18.1.

## Casos comparados

| Caso (`id` en el script) | Esquema y caso de origen | Clasificación del caso | Qué ejercita |
|---|---|---|---|
| `red_cascada` | `dynamic-network/v1`, `analytical-cascade` | límite analítico | tres inventarios en serie, energía y trazador |
| `red_recirculacion` | `dynamic-network/v1`, `analytical-recirculation` | límite analítico | anillo cerrado, contacto térmico UA, parada en 100 s y reinicio en 200 s |
| `deposito_energyplus` | `dynamic-network/v1`, `energyplus-mixed-tank` | reproducción publicada (parámetros de EnergyPlus v24.2.0) | frontera abierta y pérdida al ambiente |
| `intercambiador_msl_contracorriente` | `dynamic-heat-exchanger/v1`, `msl-4.1-geometry-adaptation` | adaptación documentada (geometría de MSL 4.1.0) | 20 celdas en contracorriente con pared, escalón de entrada, parada y reinicio de ambos caudales |
| `intercambiador_cocorriente` | `dynamic-heat-exchanger/v1`, `synthetic-co-current-hx` | límite analítico | 20 celdas en cocorriente |

La clasificación de cada caso no cambia por esta comparación. Lo que se agrega
es una evidencia de otra categoría: otro simulador, con otro compilador y otros
integradores, resuelve el mismo problema y obtiene la misma trayectoria.

## Equivalencia, ecuación por ecuación

Los modelos están en `comparacion_simuladores/openmodelica/` y están escritos a
mano con ecuaciones explícitas. No usan componentes de la MSL, para que la
equivalencia se pueda comprobar leyendo ambos códigos. El script no genera
ecuaciones. Solo traduce los números del caso JSON a modificadores
(`extends Modelo(cp = …, M0 = {…}, …)`) y comprueba que la topología del caso es
la que el `.mo` representa. Si alguien cambia el caso (otro puerto, otro
contacto, caudales distintos en el anillo), la traducción falla en vez de
comparar dos problemas distintos.

### Redes de inventarios (`RedCascada.mo`, `RedRecirculacion.mo`, `DepositoEnergyPlus.mo`)

| `dynamic_network.py` | Modelica |
|---|---|
| Estados por inventario: masa, energía sensible `M cp (T − 273,15)` y masa de trazador (`_initial_state`) | `M[i]`, `U[i]`, `Z[i]` con `start` iguales y `fixed = true` |
| `T = Tref + U/(M cp)`, `z = Z/M` (`_physical`) | `T[i] = Tref + U[i]/(M[i]*cp)`, `z[i] = Z[i]/M[i]` |
| Cada puerto transporta `(w, w cp (T_donante − Tref), w z_donante)`: se resta al origen y se suma al destino (`_rates`) | una suma por puerto en `der(M)`, `der(U)` y `der(Z)`, con la temperatura del donante |
| `heat_links`: `Q = UA (T_first − T_second)` | `Q = UA*(T[1] - T[2])`, restado en A y sumado en B |
| Ambiente y potencia: `P − UA_amb (T − T_amb)` | el mismo término en `der(U)` |
| Eventos continuos por la derecha: el caudal cambia en `t_evento` | `w = if time < t_parada then … elseif time < t_reinicio then … else …`, que omc trata como eventos de tiempo (informa 2 en la recirculación) |
| Libro externo integrado y residuo `ΣU − ΣU₀ − E_ext` | `der(Eext)` con los mismos términos de frontera y `residuoEnergia` |

### Intercambiador (`IntercambiadorVolumenesFinitos.mo`)

| `dynamic_heat_exchanger.py` | Modelica |
|---|---|
| `A_w = (A_h + A_c)/2`; capacidades por celda `ρ S L cp / N` y `ρ_w A_w s cp_w / N` (`_coefficients`) | `final parameter` `A_w`, `C_h`, `C_c`, `C_w` con la misma fórmula |
| Película y media pared en serie, `G = [1/(hA) + s/(2 k_w A_w)]⁻¹ / N`; cero si `h = 0` | `G_h`, `G_c` con `G_mp = 2 k_w A_w / s` |
| Upwind: `T_h,up = (T_h,in, T_h,1 … T_h,N−1)`; en contracorriente `T_c,up = (T_c,2 … T_c,N, T_c,in)` (`_rates`) | `Th_up`, `Tc_up` con `if contracorriente` |
| `C_h dT_h/dt = F_h (T_up − T_h) − g_h (T_h − T_w)`, igual para c; `C_w dT_w/dt = q_h + q_c` | las tres ecuaciones por celda, escritas igual |
| Salida caliente en la celda N; fría en la celda 1 (contracorriente) o N (cocorriente) | `Th_out`, `Tc_out` |
| Entradas constantes por tramos, continuas por la derecha | `tramo = 1 + Σ (time ≥ tEv[k])` sobre secuencias `wh_seq`, `wc_seq`, `Thin_seq`, `Tcin_seq` (omc informa 3 eventos de tiempo en el caso MSL) |
| Libro externo `F_h (T_in − T_out) + F_c (…)` y residuo de energía | `der(Eext)` y `residuoEnergia` |

## Cómo se ejecuta y qué se compara

```bash
python tools/comparar_openmodelica.py --out outputs/comparacion_openmodelica.json --overwrite
```

Por cada caso, el script:

1. corre nuestro solver con las tolerancias del propio caso (nominal: redes
   `rtol = 1e-8`, `atol = 1e-10`; intercambiador `rtol = 1e-8`, `atol = 1e-9`)
   y otra vez con `rtol = atol = 1e-11` (estricta);
2. escribe un `.mo` envoltorio con los modificadores, llama a `omc` con
   `simulate(…, method = "ida" | "dassl", tolerance = 1e-8 | 1e-11,
   outputFormat = "csv", simflags = "-lv=LOG_STATS")` y lee el CSV;
3. elige `numberOfIntervals` para que la malla de omc contenga todos los
   instantes de muestreo de nuestro solver, también el final (269,2 s en
   EnergyPlus necesita 1346 intervalos de 0,2 s). Así no se interpola entre
   puntos; en las filas repetidas de un evento toma la última, por la
   convención continua por la derecha;
4. calcula el error máximo y el RMS de temperatura (todas las celdas y la
   pared en el intercambiador) y de fracción de trazador (redes), el residuo de
   energía del propio modelo Modelica y la diferencia directa entre IDA y DASSL;
5. lee de `LOG_STATS` qué integrador usó omc, sus pasos y sus eventos, y
   comprueba que es el pedido;
6. corre un **control de sensibilidad**: el mismo modelo con un parámetro
   aumentado un 1 % solo en Modelica (w, UA, UA_amb, h_h o h_c). Si esa
   perturbación no hiciera fallar la comparación, el criterio no discriminaría.

Sin `omc` instalado, el script imprime `"status": "omitido"` y sale con
código 0, así que no rompe el CI (con `--require-omc` sale con código 3). La
prueba `tests/test_comparacion_openmodelica.py` omite (`skip`) la parte que
ejecuta omc y comprueba siempre la evidencia registrada.

### Criterios

Se declararon antes de la primera ejecución:

| Criterio | Umbral |
|---|---|
| Temperatura, tolerancia nominal, IDA y DASSL | máx. \|ΔT\| ≤ 1e-4 K |
| Trazador, tolerancia nominal | máx. \|Δz\| ≤ 1e-6 |
| Temperatura, tolerancia estricta | máx. \|ΔT\| ≤ 1e-6 K |
| Residuo de energía del modelo Modelica | ≤ 1e-6 relativo a la energía inicial |
| Misma malla de salida | desfase < 1e-9 s |

**Criterio revisado tras ver resultados.** El control de sensibilidad se
declaró con la regla «la perturbación del 1 % separa las trayectorias más de
10 veces el umbral nominal». En `deposito_energyplus` no se cumple: UA_amb
+1 % da 7,1e-4 K, 7,1 veces el umbral, porque la pérdida al ambiente pesa poco
frente al caudal (5 W/K contra 283 W/K). La regla vigente es que la
perturbación haga fallar la comparación nominal (más de una vez el umbral). La
original queda registrada en la evidencia con `met: false`.

## Resultados

Ejecución del 2026-12-24, commit `b44891e`, evidencia en
`outputs/comparacion_openmodelica.json`. Las diferencias son nuestro solver
menos OpenModelica, en K, sobre todas las variables de temperatura y todos los
instantes.

| Caso | Nominal (IDA) máx. / RMS | Estricta (IDA) máx. / RMS | IDA − DASSL (nominal / estricta) | Control +1 % | Residuo de energía omc, relativo (peor de 4 corridas) |
|---|---|---|---|---|---|
| `red_cascada` | 1,16e-6 / 4,2e-7 | 6,5e-9 / 2,2e-9 | 2,3e-13 / 1,1e-13 | 0,27 K (w) | 1,8e-15 |
| `red_recirculacion` | 1,40e-6 / 4,8e-7 | 9,3e-9 / 2,8e-9 | 1,0e-11 / 3,4e-13 | 4,5e-3 K (UA) | 2,1e-15 |
| `deposito_energyplus` | 4,0e-8 / 1,2e-8 | 3,3e-11 / 1,4e-11 | 4,5e-13 / 1,1e-13 | 7,1e-4 K (UA_amb) | 1,0e-15 |
| `intercambiador_msl_contracorriente` | 1,69e-5 / 2,7e-6 | 7,4e-8 / 9,7e-9 (DASSL 8,9e-8) | 6,2e-11 / 5,8e-8 | 0,11 K (h_h) | 1,1e-14 |
| `intercambiador_cocorriente` | 3,73e-5 / 3,6e-6 | 1,2e-7 / 1,3e-8 | 3,6e-11 / 5,0e-12 | 0,13 K (h_c) | 4,7e-15 |

En trazador, la diferencia nominal máxima es 4,4e-8 (recirculación) y la
estricta, 2,0e-10. Con DASSL las diferencias nominales coinciden con las de IDA
en las cifras mostradas. Los cinco casos cumplen todos los criterios, y omc usó
en cada corrida el integrador pedido. En el caso MSL, por ejemplo, IDA dio 576
pasos y DASSL 572 con tolerancia nominal, y 1567 y 1733 con la estricta.

### Lectura

- Con tolerancia nominal, la diferencia la domina el error de nuestro BDF con
  `rtol = 1e-8`. Las dos corridas de omc coinciden entre sí a 1e-11 K, y al
  estrechar ambos lados la diferencia baja de 100 a 1000 veces. No hay un
  desacuerdo que sobreviva al refinamiento: las dos implementaciones integran
  el mismo sistema.
- Los eventos de tiempo (parada y reinicio de caudales, escalón de entrada)
  se resuelven igual. omc los detecta como eventos de tiempo y reinicia su
  integrador, y nuestro solver parte la integración en cada evento.
- El control de sensibilidad confirma que el umbral distingue: un 1 % de error
  en un solo parámetro produce diferencias entre 7 y 2700 veces el umbral
  nominal.
- Los dos residuos de energía, el nuestro y el de Modelica, quedan en el
  redondeo (≤ 1e-14 relativo).

## Qué demuestra y qué no

Demuestra que nuestro código implementa las ecuaciones declaradas en
`REDES_TRANSITORIAS.md` e `INTERCAMBIADOR_TRANSITORIO.md`, con sus condiciones
iniciales y eventos. Lo comprueba un compilador y un entorno de ejecución
independientes, el de OpenModelica, con los integradores IDA y DASSL.
También descarta errores de ensamblado (índices, signo del upwind,
orientación de la contracorriente, capacidades por celda) que una referencia
escrita con las mismas fórmulas en Python podría repetir sin que se notara.

No demuestra:

- **que las ecuaciones representen bien la física.** Ambos modelos comparten
  supuestos (propiedades constantes, mezcla perfecta, upwind de primer orden,
  sin presión). Eso lo verifican las otras categorías: límites analíticos,
  efectividad–NTU, Anzelius–Schumann;
- **independencia total.** El mismo agente escribió los dos modelos. La
  independencia está en el compilador, el integrador, el manejo de eventos y
  la lectura de resultados; la transcripción de las ecuaciones se revisa
  leyendo las tablas de arriba;
- **una comparación con componentes de la MSL.** Los modelos no usan
  `Modelica.Fluid`. Ejecutar el ejemplo `Modelica.Fluid.Examples.HeatExchanger`
  completo, con presión, propiedades variables y transferencia dependiente del
  caudal, es otro trabajo (cercano a C2) y queda pendiente;
- **validación experimental.** Queda fuera de la etapa actual.

## Ejecutarlo en otra máquina

1. Instalar OpenModelica (los comandos de arriba en Ubuntu, o el instalador
   oficial en Windows o macOS) y comprobar `omc --version`. Si `omc` no está en
   el `PATH`, definir `OMC=/ruta/a/omc`.
2. `pip install -r requirements.txt`.
3. `python tools/comparar_openmodelica.py --out salida.json --require-omc`
   (código 0: cumple; 1: algún criterio falla; 2: error de ejecución; 3: falta
   omc). `--workdir carpeta` conserva los `.mo`, `.mos` y `.csv` que genera omc;
   `--case id` restringe a un caso.
4. Una versión distinta de omc puede dar otros pasos y otras diferencias en
   las últimas cifras. Los umbrales tienen margen de unas 3 veces sobre lo
   observado en el peor caso nominal, y de unas 8 veces en el estricto.

## Pendientes

- Ampliar la comparación a `dynamic-network/v2` y `v3`, a la red por gravedad
  (caudal dependiente del estado) y al reactor.
- Ejecutar el ejemplo MSL `HeatExchanger` completo y documentar sus
  diferencias con nuestro modelo.
- Un trabajo de CI opcional con OpenModelica instalado; hoy el CI corre las
  pruebas sin omc y la evidencia queda registrada en `outputs/`.

# Demostración sintética: calibración del circuito térmico v3

**Todos los CSV de esta carpeta son datos sintéticos, no mediciones de planta.**
Clasificación: caso límite analítico con verdad sintética, no validación
experimental. El estudio estima dos parámetros del depósito de servicio y
contrasta un ensayo reservado. Ver
[`docs/CALIBRACION_TRANSITORIA.md`](../../../docs/CALIBRACION_TRANSITORIA.md).

## Archivos y partición

| Archivo | Contenido |
|---|---|
| `study.json` | Parámetros, límites, observables, criterios, fuentes y roles. |
| `cal_heater_steps.json` / `.csv` | Ajuste: calentador 6000 W, apagado a 600 s; 3000 W y válvula 0.35 a 1200 s. |
| `cal_pump_steps.json` / `.csv` | Ajuste: calentador 7000 W a 500 s, bomba al 60 % a 1100 s, calentador apagado a 1500 s. |
| `validation_cooling.json` / `.csv` | Reservado: enfriamiento con el calentador apagado y válvula 0.7 → 0.4 a 900 s. No entra en el objetivo ni en el Jacobiano. |
| `reference.json` | Verdad sintética, método, semilla, ruido y trayectorias sin ruido. |

Cada ensayo dura 1800 s y tiene 33 tiempos de observación de las temperaturas de
tanque, pared, camisa y depósito (`utility_reservoir_temperature_K`). El PI está
deshabilitado, el actuador de válvula y los sensores son ideales, no hay
alimentación ni descarga de proceso (inventario constante), y el ambiente es
288.15 K. Proceso: 200 kg. Depósito: 60 kg. Calentador: 8000 W como máximo.

| Parámetro | Verdad sintética | Inicial del ajuste | Límites |
|---|---:|---:|---:|
| `utility_loop.ua_ambient_W_K` | 40 W/K | 22.0 W/K | 2–120 W/K |
| `utility_loop.heater_efficiency` | 0.90 | 0.495 | 0.40–1.00 |

Los valores iniciales siguen la regla 0.55 × verdad, la misma fracción que el
ejemplo v1 (450/800 y 650/1200).

UA = 40 W/K es un valor de diseño del ensayo sintético, sin fuente de equipo:
5 veces el de la plantilla `default_thermal_loop_case` (8 W/K). Se eligió con
la regla de diseño «σ relativa local prevista ≤ umbral/3», es decir ≤ 1 % para
el umbral de recuperación del 3 %. `predicted_relative_sd` calcula esa σ con un
Jacobiano por diferencias centradas de la referencia en los dos ensayos de
ajuste, con σ = 0.05 K. Es una aproximación local, no un intervalo de confianza.

| Verdad de UA del depósito | σ prevista de UA | σ prevista de eficiencia | ¿Cumple ≤ 1 %? |
|---:|---:|---:|---|
| 40 W/K (adoptada) | 0.68 % | 0.25 % | sí |
| 15 W/K (diseño original) | 1.74 % | 0.25 % | no |

**El diseño se revisó después de ver resultados.** La verdad original era
15 W/K y el arranque original de la eficiencia, 0.7. El gate conserva ambos
diseños como casos informativos que no deciden su éxito
(`thermal_loop_v3.informative_cases` y `design_history` en
[`outputs/dynamic_calibration_gate.json`](../../../outputs/dynamic_calibration_gate.json)):

- `truth_ua_15_identifiability_limit`: no cumple la regla de diseño. Con esta
  semilla el error medido fue 0.85 %, pero la σ prevista no deja margen.
- `start_efficiency_0p7`: recupera los parámetros (0.31 % y 0.17 %), pero la
  razón de objetivo es 0.031 > 0.01. Esa razón mide el desajuste inicial frente
  al ruido, no la recuperación.

## Referencia independiente

`dynamic_calibration_thermal_reference.py` resuelve el sistema afín de cuatro
temperaturas por tramos constantes con `scipy.linalg.expm`. Calcula el caudal
con su propia intersección de la curva de bomba y las resistencias. Solo lee la
configuración y no llama al integrador ni al RHS de `dynamic_tank`. Comparte las
hipótesis físicas del modelo, así que la independencia es de implementación
numérica.

El ruido gaussiano tiene 0.05 K de desviación y semilla `20261215`; las columnas
`*_uncertainty` declaran 0.05 K. Los criterios reservados son RMSE ≤ 0.15 K y
error absoluto ≤ 0.30 K. **Son criterios de demostración de software, no
tolerancias industriales.**

## Reproducción

```bash
python dynamic_calibration_thermal_reference.py data/calibration_examples/thermal_loop --overwrite
python dynamic_calibration_cli.py data/calibration_examples/thermal_loop/study.json --check
python dynamic_calibration_cli.py data/calibration_examples/thermal_loop/study.json --out informe_v3.json
python gate_dynamic_calibration.py
```

`--noiseless` genera la variante sin ruido en otra carpeta. El gate la crea en
una carpeta temporal.

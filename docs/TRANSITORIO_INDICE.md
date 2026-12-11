# Índice del simulador transitorio

Mapa de lo que construyeron Codex/ChatGPT (PR #151–#155 y #157) y dónde vive
cada pieza. No reemplaza a los documentos de cada hito: los ordena. Si agregas
un hito transitorio, agrégalo aquí en el mismo PR.

Regla común: [`VERIFICACION_SOLVER_TRANSITORIO.md`](VERIFICACION_SOLVER_TRANSITORIO.md)
define la evidencia exigida y la clasificación obligatoria de cada caso
(reproducción publicada, adaptación documentada, límite analítico,
comparación ejecutada, validación experimental). Ningún caso actual es
validación experimental.

## Hitos, en el orden en que se construyeron

| # | Hito (doc) | PR | Módulos | Gate | Pruebas |
|---|---|---|---|---|---|
| 1 | [Tanque con camisa](PILOTO_TRANSITORIO.md) | #152 | `dynamic_tank.py`, `dynamic_hydraulics.py`, `dynamic_measurements.py`, `dynamic_cli.py`, `dynamic_tank_dialog.py`, datos en `data/dynamic_examples/` | `gate_dynamic_pilot.py` | `test_dynamic_tank*.py`, `test_dynamic_hydraulics.py`, `test_dynamic_measurements.py`, `test_dynamic_sampling.py`, `test_dynamic_cli.py` |
| 2 | [Calibración térmica](CALIBRACION_TRANSITORIA.md) | #153 | `dynamic_calibration.py`, `dynamic_study.py`, `dynamic_calibration_cli.py`, `dynamic_calibration_dialog.py`, `calibration_example.py` | `gate_dynamic_calibration.py` | `test_dynamic_calibration*.py`, `test_dynamic_study.py` |
| 3 | [Instrumentación y actuador](INSTRUMENTACION_TRANSITORIA.md) | #154 | `dynamic_instrumentation.py`, `instrumentation_example.py` (sobre `dynamic_tank.py`) | `gate_dynamic_instrumentation.py` | `test_dynamic_instrumentation*.py` |
| 4 | [Circuito térmico finito](CIRCUITO_TERMICO_TRANSITORIO.md) | #155 | `dynamic_thermal_loop.py`, `thermal_loop_examples.py` | `gate_dynamic_thermal_loop.py` | `test_dynamic_thermal_*.py` |
| 5 | [Redes de inventarios líquidos](REDES_TRANSITORIAS.md) | #157 | `dynamic_network.py`, `dynamic_network_examples.py`, `dynamic_network_cli.py` | `gate_dynamic_network.py` | `test_dynamic_network.py`, `test_dynamic_network_benchmarks.py`, `test_dynamic_network_cli.py` |
| 6 | [Intercambiador distribuido](INTERCAMBIADOR_TRANSITORIO.md) | #157 | `dynamic_heat_exchanger.py`, `dynamic_heat_exchanger_examples.py`, `dynamic_heat_exchanger_cli.py` | `gate_dynamic_heat_exchanger.py` | `test_dynamic_heat_exchanger*.py` |
| 7 | [Redes con intercambiador](REDES_CON_INTERCAMBIADOR.md) | #157 | `dynamic_network_components.py`, `dynamic_network_component_examples.py`, `dynamic_network_dialog.py` | `gate_dynamic_network_components.py` | `test_dynamic_network_components*.py` |

La auditoría física industrial (#151) corrigió balances del motor
**estacionario**; no es parte del transitorio, pero es la base de la que este
partió.

## Cómo correr todo lo transitorio

```bash
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_dynamic_*.py -q
d=$(mktemp -d)
for g in pilot calibration instrumentation thermal_loop network heat_exchanger network_components; do
  python gate_dynamic_$g.py --out "$d/$g.json" || echo "FALLA $g"
done
```

Es lo mismo que corre CI en su primer paso.

## Lo que no existe todavía (dicho por los propios documentos)

- **Adaptador PFD estacionario → red transitoria:** el editor no deduce
  inventarios ni condiciones iniciales del lienzo (roadmap C3).
- **Reactor** con cinética y energía acopladas (C4).
- **Presión dinámica, caudales desconocidos y cambio de fase** (C5). Es
  prerrequisito del transitorio del lazo de vapor (A9).
- **Caso publicado completo** del intercambiador: hoy hay adaptaciones y
  límites analíticos (C2).
- **Comparación ejecutada** contra DWSIM, OpenModelica o IDAES: hasta ahora
  solo se citaron sus modelos (C6).
- **Seguridad:** no hay enclavamientos, disparos ni alarmas modelados. Los
  límites de masa, temperatura e hidráulica detienen la simulación; no son un
  sistema de seguridad.
- **Instrumentación:** sin ruido, tiempo muerto puro, stiction ni fallas.
- **Calibración:** solo admite los casos v1/v2 del tanque, no el formato v3
  del circuito térmico (C1). Los datos incluidos son sintéticos.

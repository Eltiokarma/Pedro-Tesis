# Índice del simulador transitorio

Mapa de lo que construyeron Codex/ChatGPT (PR #151–#155 y #157) y Claude
(PR #159) y dónde vive cada pieza. No reemplaza a los documentos de cada
hito: los ordena. Si agregas un hito transitorio, agrégalo aquí en el mismo
PR.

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
| 8 | [Reactor agitado](REACTOR_TRANSITORIO.md) (C4) | #159 | `dynamic_reactor.py`, `dynamic_reactor_examples.py`, `dynamic_reactor_cli.py` | `gate_dynamic_reactor.py` | `test_dynamic_reactor*.py` |
| 9 | [Tanques por gravedad](REDES_POR_GRAVEDAD.md) (C5, avance) | #159 | `dynamic_gravity_network.py`, `dynamic_gravity_network_examples.py`, `dynamic_gravity_network_cli.py` | `gate_dynamic_gravity_network.py` | `test_dynamic_gravity_network*.py` |
| 10 | [Piloto compilado a red](PILOTO_EN_RED.md) (C3) | #159 | `dynamic_pilot_network.py`, `dynamic_pilot_network_cli.py` | `gate_dynamic_pilot_network.py` | `test_dynamic_pilot_network*.py` |
| 11 | [Soplo único de Anzelius–Schumann](INTERCAMBIADOR_SOPLO_UNICO.md) (C2, avance) | #159 | `dynamic_heat_exchanger_single_blow.py` (sobre `dynamic_heat_exchanger.py` sin cambios) | `gate_dynamic_heat_exchanger_single_blow.py` | `test_dynamic_heat_exchanger_single_blow*.py` |
| 12 | [Redes con varios fluidos](REDES_MULTIFLUIDO.md) (C3a) | #159 | `dynamic_network.py` (`dynamic-network/v3`), `dynamic_network_multifluid_examples.py` | `gate_dynamic_network_multifluid.py` | `test_dynamic_network_multifluid*.py` |
| 13 | [Comparación contra OpenModelica](COMPARACION_OPENMODELICA.md) (C6) | #172 | `comparacion_simuladores/openmodelica/*.mo`, `tools/comparar_openmodelica.py` (sobre las redes v1 y el intercambiador sin cambios) | el propio script (omite sin `omc`) | `test_comparacion_openmodelica.py` |
| 14 | [Dos corrientes con pared dominante](INTERCAMBIADOR_DOS_CORRIENTES.md) (C2, avance) | #174 | `dynamic_heat_exchanger_two_stream.py` (sobre `dynamic_heat_exchanger.py` sin cambios), datos en `data/two_stream_examples/` | `gate_dynamic_heat_exchanger_two_stream.py` | `test_dynamic_heat_exchanger_two_stream*.py` |
| 15 | [Redes con presiones nodales](REDES_CON_PRESION.md) (C5a) | #178 | `dynamic_pressure_network.py`, `dynamic_pressure_network_examples.py`, `dynamic_pressure_network_cli.py` | `gate_dynamic_pressure_network.py` | `test_dynamic_pressure_network*.py` |
| 16 | [Recipiente con cambio de fase](CAMBIO_DE_FASE.md) (C5b) | #181 | `dynamic_phase_vessel.py`, `dynamic_phase_vessel_examples.py`, `dynamic_phase_vessel_cli.py` | `gate_dynamic_phase_vessel.py` | `test_dynamic_phase_vessel*.py` |
| 17 | [Red de presiones con recipientes bifásicos](CAMBIO_DE_FASE.md#acople-a-la-red-de-presiones-c5c) (C5c) | #185 | `dynamic_phase_network.py` (`dynamic-pressure-network/v2`), `dynamic_phase_network_examples.py` | `gate_dynamic_phase_network.py` | `test_dynamic_phase_network*.py` |
| 18 | [Revisión independiente, parte 1](REVISION_TRANSITORIO_C7.md#parte-1-c7a) (C7a) | #210 | arreglos en `dynamic_pfd_network.py` y `dynamic_pilot_network.py`; el resto, sin cambios | — (gates del lienzo y del piloto sin cambios) | `test_revision_transitorio_c7a.py` |
| 19 | [Comparación contra OpenModelica ampliada](COMPARACION_OPENMODELICA.md#c6b-presiones-nodales-reactor-gravedad-y-recipiente-bifásico) (C6b) | #211 | `comparacion_simuladores/openmodelica/{Presion,Reactor,Gravedad,Recipiente}*.mo`, `tools/comparar_openmodelica_c6b.py` (sobre presiones v1, reactor, gravedad y recipiente sin cambios) | el propio script (omite sin `omc`; el recipiente necesita la MSL) | `test_comparacion_openmodelica_c6b.py` |
| 20 | [Revisión independiente, parte 2](REVISION_TRANSITORIO_C7.md#parte-2-c7b-reactor-gravedad-presiones-cambio-de-fase-calibración-e-instrumentación) (C7b) | #213 | arreglos en `dynamic_pressure_network.py`, `dynamic_phase_network.py`, `dynamic_reactor.py` | — (gates de presiones, red bifásica y reactor sin cambios numéricos) | `test_revision_transitorio_c7b.py` |
| 21 | [Reactor con red de reacciones y camisa dinámica](REACTOR_TRANSITORIO.md#red-de-reacciones-y-camisa-dinámica-dynamic-reactorv2) (C4b) | #214 | `dynamic_reactor_v2.py` (`dynamic-reactor/v2`, sobre `dynamic_reactor.py` sin cambios), `dynamic_reactor_v2_examples.py`, datos en `data/reactor_examples_v2/` | `gate_dynamic_reactor_v2.py` | `test_dynamic_reactor_v2.py` |
| 22 | [Vapor compresible por válvulas](CAMBIO_DE_FASE.md#vapor-compresible-por-válvulas-c5d) (C5d) | #215 | `dynamic_phase_network.py` (campos opcionales de válvula en `dynamic-pressure-network/v2`), `dynamic_phase_network_examples.py` | `gate_dynamic_phase_network_compressible.py` | `test_dynamic_phase_network_compressible.py` |
| 23 | [Lienzo PFD a red con intercambiador distribuido](PFD_A_RED_TRANSITORIA.md#intercambiador-distribuido-c3d) (C3d) | #217 | `dynamic_pfd_network.py`, `dynamic_pfd_network_examples.py` (sobre `dynamic_network_components.py` sin cambios) | `gate_dynamic_pfd_network.py` | `test_dynamic_pfd_network.py` |
| 24 | [Tolerancia absoluta por estado del núcleo de redes](REDES_TRANSITORIAS.md#tolerancia-absoluta-por-estado-c3e) (C3e) | pendiente | `dynamic_network.py` (atol propio de los libros de auditoría), `dynamic_pfd_network.py` (sin el atol 1e-4), `gate_dynamic_pfd_network.py` (motivo de cada falla) | `gate_dynamic_pfd_network.py` y los gates de red | `test_dynamic_pfd_network.py` |

La auditoría física industrial (#151) corrigió balances del motor
**estacionario**; no es parte del transitorio, pero es la base de la que este
partió.

## Cómo correr todo lo transitorio

```bash
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_dynamic_*.py -q
d=$(mktemp -d)
for g in pilot calibration instrumentation thermal_loop network heat_exchanger \
         network_components reactor gravity_network pilot_network \
         heat_exchanger_single_blow network_multifluid heat_exchanger_two_stream \
         pressure_network pfd_network phase_vessel phase_network reactor_v2 \
         phase_network_compressible; do
  python gate_dynamic_$g.py --out "$d/$g.json" || echo "FALLA $g"
done
```

Es lo mismo que corre CI en su primer paso.

## Lo que no existe todavía (dicho por los propios documentos)

Actualizado el 2026-12-24, después de C5c (#185).

- **Adaptador PFD estacionario → red transitoria:** desde C3 (#173) el editor
  deduce inventarios y condiciones iniciales del lienzo y abre casos v3; desde
  C3d (#217) el intercambiador de dos corrientes es distribuido, pero el bloque
  del lienzo no guarda disposición ni coeficientes de película (contracorriente
  y h iguales quedan como supuestos).
- **Reactor:** una reacción con camisa prescrita (hito 8, C4) y red de
  reacciones con camisa dinámica (hito 18, C4b), ambos en líquido. Fase gas,
  equilibrio químico y enumeración de estacionarios múltiples en v2 quedan
  fuera.
- **Lazo de vapor transitorio** (A9). Desde el hito 15 (C5c) los recipientes
  bifásicos se acoplan a la red de presiones: válvulas, tuberías y bombas fijan
  sus caudales con la presión del domo. Faltan el lazo completo (caldera,
  cabezal, consumidores, trampas y retorno de condensado), «swell» del nivel,
  región 3 de IF97, flujo crítico o factor de expansión del vapor, flash en
  las líneas e inercia del fluido.
- **Caso publicado completo** del intercambiador de dos corrientes (C2):
  hoy hay adaptaciones, límites analíticos y el soplo único de un fluido
  más pared (hito 11).
- **Comparación ejecutada** contra otros simuladores: desde C6 (#172) hay
  cinco casos de redes v1 e intercambiador contra OpenModelica; faltan el
  resto de los módulos, DWSIM e IDAES.
- **Seguridad:** no hay enclavamientos, disparos ni alarmas modelados. Los
  límites de masa, temperatura e hidráulica detienen la simulación; no son un
  sistema de seguridad.
- **Instrumentación:** sin ruido, tiempo muerto puro, stiction ni fallas.
- **Calibración:** admite v1/v2 del tanque y, desde #159, `dynamic-tank/v3`
  (C1); el diálogo Qt también desde C1b. Los datos incluidos son
  sintéticos.

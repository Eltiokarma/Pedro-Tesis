# Casos del recipiente con cambio de fase

Todos producen datos teóricos/sintéticos; no contienen mediciones de planta.
Unidades SI: presiones absolutas en Pa, temperaturas en K, masas en kg,
energías en J, caudales másicos en kg/s, calor en W. Propiedades IAPWS-IF97
de `steam_tables.py`.

| Archivo | Escenario | Evento de fase | Referencia | Clasificación |
|---|---|---|---|---|
| `heated_dryout.json` | Recipiente cerrado, v = 0,03 m³/kg, calentado | `dryout` (x = 1) | U = U0 + Q t; v_g(T) = v | `analytical_limit` |
| `heated_fill.json` | Recipiente cerrado, v = 0,0015 m³/kg, calentado | `vapor_disappears` (x = 0) | U = U0 + Q t; v_f(T) = v | `analytical_limit` |
| `cooled_condensation.json` | Vapor sobrecalentado enfriado | `condensation_starts` | U = U0 − |Q| t; v_g(T) = v | `analytical_limit` |
| `drained_liquid.json` | Líquido comprimido purgado | `vapor_appears` | continuidad de estado en el evento; M = M0 − m t | `analytical_limit` |
| `vented_drum.json` | Venteo adiabático de vapor | — (parada por presión mínima) | dU = h_g dM integrado en T | `analytical_limit` |
| `astrom_bell_drum.json` | Domo con escalón de +10 % en el vapor | — | ecuaciones (V_w, p) de Åström y Bell (2000) | `documented_adaptation` |

El domo usa volumen total, masa y calor específico del metal transcritos de
Åström y Bell (2000) sin la fuente a mano: **adaptación documentada; transcrito,
cotejo pendiente**. Presión, inventario, caudales y escalón son escenario propio.

```console
python dynamic_phase_vessel_cli.py data/phase_vessel_examples/astrom_bell_drum.json --check
python dynamic_phase_vessel_cli.py data/phase_vessel_examples/heated_dryout.json --out corrida.json --csv corrida.csv
python gate_dynamic_phase_vessel.py --out outputs/dynamic_phase_vessel_gate.json --overwrite
```

Los archivos se regeneran desde `dynamic_phase_vessel_examples.example_cases()`
y una prueba exige que coincidan.

[Modelo, ecuaciones, criterios y límites](../../docs/CAMBIO_DE_FASE.md).

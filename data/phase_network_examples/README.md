# Casos de la red de presiones con recipientes bifásicos

Esquema `dynamic-pressure-network/v2` (`dynamic_phase_network.py`). Todos
producen datos teóricos/sintéticos; no contienen mediciones de planta.
Unidades SI: presiones absolutas en Pa, temperaturas en K, masas en kg,
energías en J, caudales másicos en kg/s, calor en W. Propiedades IAPWS-IF97
de `steam_tables.py`.

| Archivo | Escenario | Referencia | Clasificación |
|---|---|---|---|
| `vent_pipe.json` | Domo venteado por tubería lineal a un cabezal de vapor | dU = h_g dM integrado en T; tiempo por cuadratura con w = Δp/(g r) | `analytical_limit` |
| `vent_valve.json` | Domo venteado por válvula Kv; parada en la presión mínima | misma, con la definición de Kv | `analytical_limit` |
| `astrom_bell_drum.json` | Domo de C5b con caudales impuestos por fuentes de caudal | recipiente aislado `dynamic-phase-vessel/v1` | `documented_adaptation` |
| `pumped_drum.json` | Domo calentado, bomba + válvula de alimentación, válvula de vapor; escalón de calor | estado estacionario de dos ecuaciones algebraicas | `analytical_limit` |
| `flash_tank.json` | Purga del domo a un tanque flash con venteo y drenaje | libro mayor global, leyes de elemento recalculadas | `analytical_limit` |
| `pump_fill.json` | Recipiente cerrado llenado por bomba hasta `vapor_disappears` | continuidad del estado en el evento | `analytical_limit` |

`astrom_bell_drum.json` hereda la procedencia del caso de C5b: volumen total,
masa y calor específico del metal transcritos de Åström y Bell (2000) sin la
fuente a mano (**adaptación documentada; transcrito, cotejo pendiente**).

```console
python gate_dynamic_phase_network.py --out outputs/dynamic_phase_network_gate.json --overwrite
```

Los archivos se regeneran desde `dynamic_phase_network_examples.example_cases()`
y una prueba exige que coincidan.

[Modelo, ecuaciones, criterios y límites](../../docs/CAMBIO_DE_FASE.md) (sección del acople a la red).

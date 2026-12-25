# Casos de redes con presiones nodales

Todos producen datos teóricos/sintéticos; no contienen mediciones de planta.
Unidades SI: niveles y cargas en m, presiones absolutas en Pa, caudales
volumétricos en m³/s, coeficientes k en s²/m⁵ y r en s/m², Kv en m³/h.

| Archivo | Topología | Referencia | Clasificación |
|---|---|---|---|
| `pressurized_drain.json` | Tanque con gas regulado a 3 bar(a) → tubería → unión → válvula → atmósfera | t(q) cerrado y tiempo de parada analítico | `analytical_limit` |
| `two_tanks_pipe.json` | Tanque presurizado y tanque elevado unidos por dos tramos y una unión | Igualación de cargas, t(q) cerrado | `analytical_limit` |
| `loop_network.json` | Dos embalses, cinco uniones, dos mallas, Hazen-Williams y demandas fijas | Hardy Cross por mallas (red propia) | `analytical_limit` |
| `pump_fill.json` | Bomba con curva H–Q y tubería que llenan un tanque | √(c−h) lineal en t | `analytical_limit` |
| `events_plant.json` | Bomba, válvulas, colchón de gas cerrado y tres eventos | Conservación, reinicialización y presiones indeterminadas | `analytical_limit` |

La red mallada tiene la forma de los ejemplos de libro de Hardy Cross, pero sus
valores son propios: no se transcribió un ejemplo publicado.

```console
python dynamic_pressure_network_cli.py data/pressure_network_examples/loop_network.json --check
python dynamic_pressure_network_cli.py data/pressure_network_examples/loop_network.json --state
python dynamic_pressure_network_cli.py data/pressure_network_examples/events_plant.json --out corrida.json --csv nodos.csv
python gate_dynamic_pressure_network.py --out outputs/dynamic_pressure_network_gate.json --overwrite
```

Los archivos se regeneran desde `dynamic_pressure_network_examples.example_cases()`
y una prueba exige que coincidan. Si se modifican parámetros, las referencias del
gate dejan de aplicarse a esa variante y la procedencia debe explicarlo.

[Modelo, ecuaciones, criterios y límites](../../docs/REDES_CON_PRESION.md).

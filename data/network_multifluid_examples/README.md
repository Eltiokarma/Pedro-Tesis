# Casos de redes multifluido (`dynamic-network/v3`)

Todos producen datos teóricos/sintéticos. No se han usado mediciones de planta.
Las propiedades de agua (Cp 4180 J/kg/K, ρ 998 kg/m³) y aceite térmico
(Cp 2100 J/kg/K, ρ 870 kg/m³) son **valores propios ilustrativos** del orden de
esos líquidos, sin fuente tabulada; no describen un producto comercial.

| Archivo | Topología | Referencia |
|---|---|---|
| `oil_water_recirculation.json` | Depósito de aceite y depósito de agua, cada uno recirculando por un lado de un intercambiador de 6 tramos; contacto térmico directo entre depósitos; parada simultánea de ambos circuitos a 40 s, reinicio a 70 s y caudal de agua reducido a 150 s | Exponencial matricial independiente (`recirculation_reference`). |
| `oil_water_feed.json` | Alimentación de aceite (380 K) y de agua (300 K) a un intercambiador en contracorriente con descarga directa | Efectividad–NTU continua con razón de capacidades 0,754 (`effectiveness_ntu`) y el intercambiador aislado (`standalone_equivalent`). |

```console
python dynamic_network_cli.py data/network_multifluid_examples/oil_water_feed.json --check
python dynamic_network_cli.py --example oil_water_recirculation --out corrida.json --csv curva.csv
python gate_dynamic_network_multifluid.py --out outputs/dynamic_network_multifluid_gate.json --overwrite
```

Unidades SI: kg/s, kg, J, W, W/K, s y K. Las referencias del gate corresponden a
los parámetros originales, no a cualquier variante. Si se reemplazan las
propiedades por datos con fuente, cite la fuente en `provenance.notes`.

[Contrato, validación y verificación](../../docs/REDES_MULTIFLUIDO.md).

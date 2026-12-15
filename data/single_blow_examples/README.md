# Casos del soplo único de Anzelius–Schumann

Dos casos autocontenidos `dynamic-heat-exchanger/v1`, regenerables con
`dynamic_heat_exchanger_single_blow.example_cases()` (la prueba
`tests/test_dynamic_heat_exchanger_single_blow.py` exige que el disco coincida
byte a byte con el generador). Se ejecutan con el intercambiador distribuido
de producción sin ningún cambio.

- `single_blow_ntu2.json`: NTU = ξ_L = 2, C_w/C_f = 2, 32 celdas, 150 s.
  El frente de entrada llega a la salida con un salto e^-2 ≈ 0,135.
- `single_blow_ntu8.json`: NTU = ξ_L = 8, C_w/C_f = 2, 32 celdas, 85 s.
  El salto en el frente es e^-8 ≈ 3,4·10^-4; la curva de ruptura es suave.

Ambos: fluido caliente a 300 K con escalón de entrada a 360 K en t = 0, pared
inicial a 300 K, película fría nula (`cold_h_W_m2_K = 0`), de modo que el lado
frío queda inerte y el problema se reduce a un fluido más una pared. El tiempo
de residencia es L/u = 10 s. Las propiedades dimensionales son sintéticas: solo
fijan (ξ, τ). La procedencia es `published_reproduction` de la solución cerrada
publicada; los valores tabulados de las fuentes primarias no se han cotejado.
No contienen mediciones ni representan un intercambiador de dos corrientes
publicado completo.

```bash
python dynamic_heat_exchanger_cli.py data/single_blow_examples/single_blow_ntu8.json --out ntu8.json
python gate_dynamic_heat_exchanger_single_blow.py --out outputs/dynamic_heat_exchanger_single_blow_gate.json --overwrite
```

Derivación, correspondencia de parámetros y resultados en
[la documentación del soplo único](../../docs/INTERCAMBIADOR_SOPLO_UNICO.md).

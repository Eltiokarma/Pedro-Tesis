# D4.4 — T de salida de separadores mecánicos y secadores

Fecha: 2026-12-25. Origen: auditoría del solver 2, hallazgo 2, y auditoría
del solver 1, H3 (scripts de reproducción fuera del repo).

## El problema

1. `_reset_propagated_values` dejaba en 25 °C (`T_REF_C`) toda corriente
   sin `temperature_locked`, **incluidas las alimentaciones de frontera**,
   cuya T no calcula ningún paso del solver. En `cyclone` la entrada se
   declara a 180 °C y se resolvía a 25 °C; lo mismo en `centrifuge` (30 °C),
   `decanter` (40 °C), `double_effect` (60 °C) y `sidedraw` (70 °C).
2. `_solve_energy_iteration` solo propaga T en bloques de una salida, en
   splitters y en PSV. Los separadores mecánicos (filtro, centrífuga,
   decantador, ciclón, separador V-L por fase) y los secadores tienen dos
   salidas y no entraban en ninguna rama: sus salidas quedaban en 25 °C.
   En `cyclone` entraban 71,1 °C y salían 25,0 °C (faltaban 73 kW, −54 %);
   con la alimentación a 60 °C, centrífuga y decantador perdían el 100 %
   de la energía. Solo aparecía `[W-ENERGY-BLOCK]` y el estado quedaba `ok`.

## El cambio (`flowsheet_solver.py`)

- `_is_boundary_feed`: una corriente de materia sin bloque de origen, con
  bloque de destino y que no es auxiliar conserva su T declarada en el
  reinicio, con lock o sin él. Las corrientes internas se siguen
  reiniciando y recalculando.
- `_propagate_T_multi_outlet`, llamada desde `_solve_energy_iteration` para
  bloques con `separator_active`, `cyclone_active`, `mech_sep_active` o
  `dryer_active`:
  - **Entrada.** Con varias entradas a distinta T, se usa su T de mezcla
    adiabática: la T única que conserva Σ H de las entradas, cada una con
    su fase (`_common_temperature`, la misma función de entalpía del
    balance).
  - **Separador mecánico sin duty fijado.** Es adiabático y sin cambio de
    fase, así que cada salida libre sale a la T de la entrada. No se
    resuelve por entalpía porque una fase rotulada distinto a la salida
    (la purga de un separador V-L, hallazgo 3 de la auditoría 2) metería
    un latente que el modelo de separación no calcula.
  - **Con duty fijado por el usuario** (secador, o un separador con duty):
    una T común para las salidas libres que cierra
    Σ H_out = Σ H_in + duty. *Supuesto:* producto y vapor salen en
    equilibrio térmico (secador de contacto). Si no hay solución en
    [−273, 1 500] °C, error explícito en `energy_balance_errors`.
  - **Secador sin duty fijado.** El modelo (`solve_dryers`) solo hace el
    balance de masa: no tiene aire de secado ni vapor de calefacción. Las
    salidas libres quedan a la T de la entrada, el calor de secado no se
    calcula, `solve_dryers` avisa (⚠ en `energy_warnings`) y
    `[W-ENERGY-BLOCK]` sigue vigilando el cierre. Pregunta en la §8.
  - Las salidas con T fijada se respetan (`_try_set`).
- No se tocó el evaporador (D3.7, otro agente) ni la columna modelada como
  splitter de `sidedraw`.

## Goldens (66 ejemplos; cambian 5)

Los que tenían la entrada a 25 °C (o con T fijada) no se mueven. Cambian
los cinco cuya alimentación declarada sin lock se pisaba con 25 °C.

| Ejemplo | Campo | Antes | Después | Por qué |
|---|---|---|---|---|
| `centrifuge` | Σ\|T\| | 100,0 | 120,0 | S-slurry a 30 °C declarados; las 4 corrientes a 30 °C |
| `centrifuge` | sum_duty / max_imb (kW) | 0,255366 | 0,256614 | bomba P-101 con el líquido a 30 °C |
| `cyclone` | Σ\|T\| | 146,14 | 921,38 | S-fluegas a 180 °C; el soplador lo lleva a 247,1 °C y el ciclón conserva esa T |
| `cyclone` | sum_duty (kW) | 77,16 | 117,02 | compresión con la succión a 180 °C (W ∝ T₁) |
| `cyclone` | max_energy_imbalance (kW) | 73,30 | 5,85 | desaparece el −73 kW del ciclón; queda el canario del compresor |
| `cyclone` | ISBL (USD) | 830 692 | 832 953,6 | potencia del soplador |
| `decanter` | Σ\|T\| | 100,0 | 160,0 | S-mix a 40 °C declarados |
| `decanter` | sum_duty / max_imb (kW) | 0,179765 | 0,182657 | bomba P-101 a 40 °C |
| `double_effect` | Σ\|T\| | 150,0 | 220,0 | S-juice a 60 °C declarados; las salidas del evaporador siguen en 25 °C (D3.7) |
| `double_effect` | max_energy_imbalance (kW) | 1 951,48 | 2 121,69 | el evaporador sigue sin T de salida (D3.7) |
| `double_effect` | sum_duty (kW) | 5 200,350 | 5 200,361 | bomba a 60 °C |
| `sidedraw` | Σ\|T\| | 1 115,81 | 1 257,16 | S-feed a 70 °C declarados; la torre-splitter sube sus salidas (D3.7) |
| `sidedraw` | sum_duty / max_imb (kW) | 2 600,7317 / 0,7317 | 2 600,7781 / 0,7781 | bomba a 70 °C |

Más el `hash_temperature` de los cinco. Estados: los cinco siguen `ok`.
`[W-ENERGY-BLOCK]` de CY-101 desaparece; los de EV-101 y EV-102
(`double_effect`) siguen y son de D3.7.

## Lo que queda

- `cyclone`: el ejemplo declara 185 °C a la salida del soplador, pero con
  ΔP = 0,5 bar (1,013 → 1,513 bar) y η = 0,75 la compresión de gas ideal da
  247,1 °C. `[W-T-OVERRIDE]` lo señala (ya lo hacía antes, con 71 °C).
  Corregir el ΔP o la T es un dato del ejemplo (§8).
- `sidedraw`: la torre como splitter con 2 600 kW lleva las salidas a
  353–384 °C con la alimentación a 70 °C (antes 338–366 °C desde 25 °C).
  Es D3.7.
- `penicillin` REC-101 (tren de extracción y cristalización como torre con
  recuperación por componente) tiene dos salidas sin T fijada que no
  entran en esta rama: no hay modelo de energía para ese tren.
- Cristalizador sin solubilidad: sus salidas tampoco tienen T calculada.
  Ningún ejemplo lo usa así (salt_crystal fija las T).

## Capturas

`docs/capturas/t_salida_{corrientes,informe}_{antes,despues}_{claro,oscuro}.png`
(`tools/capturas_t_salida.py`, ejemplo `cyclone`): la tabla de corrientes
pasa de 25,0 °C a 247,1 °C en S-cleangas y S-dust, y el informe de 8 a 6
avisos.

# D19.1 · El regenerador de `gas_sweet` paga su vapor

Corrige el hallazgo CAL-01 de `docs/auditoria_ejemplos_2026-12/CALOR.md`.
Clasificación: balance de energía del propio ejemplo con el precio y el
calor latente que ya usa el repo. No hay comparación con una planta real.

## Causa

T-102 recibe 17 472,5 kW para despojar la amina y no pagaba nada.
`compute_utilities_from_duties` se salta los recipientes y las torres sin
columna activa, porque supone que su calor va en un intercambiador dibujado.
El rehervidor E-103 está dibujado, pero entra y sale a 125 °C y su carga es 0.

## Qué cambia

1. Un recipiente o una torre que **declara su servicio** (`heat_source`) ya no
   se salta: paga según el duty que calcula el solver.
2. T-102 declara vapor de baja presión (`steam_LP`). El vapor del repo satura
   a 159 °C y el fondo está a 125 °C, así que alcanza para calentarlo.

El cobro sale del duty, no de una cifra fija en `opex_extras`: si cambia la
carga del regenerador, cambia el vapor.

Ningún otro ejemplo declara servicio en una torre o un recipiente, así que
los demás no se mueven (comprobado en los 66).

## Antes y después

| `gas_sweet` | Antes | Después |
|---|---:|---:|
| Vapor de T-102 (t/año, sin factor 0,40) | sin cobrar | 277 958 |
| Vapor de T-102 (USD/año, con factor 0,40) | 0 | 2 223 663 |
| Servicios, CUT (USD/año) | 1 298 874 | 3 522 538 |
| VPN (M USD) | +2,69 | −7,36 |
| Veredicto | VIABLE | INVIABLE |

El +2,69 era un efecto de D17: al dejar de cobrar calor en la válvula VLV-102,
esa carga pasó a T-102, donde nadie la pagaba. CAL-01 estimaba −7,25 M USD;
la diferencia son los consumibles que D15 suma ahora al costo.

## Pendiente

- **El vapor puede quedar corto.** El motor no modela el calor de desorción
  del CO₂ y del H₂S de la amina (`docs/AUDITORIA_PROCESOS_INDUSTRIALES_2026-11.md`).
- **E-103 sigue con carga 0** aunque se compra. Pasarle el calor pide dibujar
  el retorno de vapor a T-102.
- **T-101 pide 3 584 kW que nadie paga.** El signo es sospechoso, porque
  absorber CO₂ y H₂S libera calor: cobrarlo taparía ese error.
- **El resto de D19**: los demás recipientes, torres, divisores y flashes con
  calor sin pagar, en los otros ejemplos, y el aviso cuando falte el equipo.

# D4 — Centrífuga: `S-slurry` sin entalpía resoluble

**Fecha:** 2026-12-24 · **Tarea:** D4 del `docs/ROADMAP.md` · **Base:** `main`
con los PR #160 a #165 ya mergeados.

## El problema

El ejemplo `centrifuge` (centrífuga de discos que deshidrata un lodo de
CaCO₃) quedaba en `warning` con cuatro avisos iguales:

> [thermo_missing] S-slurry / S-slurry-p / S-cake / S-centrate: entalpia no
> disponible; el balance de energia no puede verificarse.

`docs/D3_EJEMPLOS_WARNING.md` ya había encontrado la causa: el JSON escribía
el CaCO₃ como `'calcium carbonate'`, con espacio. Ese nombre no existe en
`components.py` ni en `thermo_db`. `thermo_db.get` lo normaliza a
`calcium_carbonate`, que tampoco existe, y `components.get` busca la clave
exacta. `stream_enthalpy_kW` devolvía `None` y el balance de energía del
ejemplo no se verificaba.

## Decisión: corregir el ejemplo, no agregar un alias

Se buscaron todos los nombres de componente de todos los JSON de `data/`
(composiciones, `main_component`, `solid_components`, `moisture_component`,
`solute_component`, `volatile_component` y claves de columna) que no
resuelven ni en `thermo_db` ni en `components.py`. **Hay uno solo:
`'calcium carbonate'`, y solo en `centrifuge`.** No es una carencia del
catálogo que afecte a varios ejemplos, es una errata de un ejemplo.

El repo ya tiene un nombre canónico para el CaCO₃, y es `limestone`:

- `components.py` lo define como «Caliza (CaCO₃)», MW 100,09.
- `reactions_db.py` traduce la fórmula `CaCO3` a `limestone`.
- `cement` lo usa con ese nombre.

Un alias `calcium carbonate → limestone` habría dejado dos nombres para la
misma especie dentro del repo, con el riesgo de que un balance por
componente los cuente como dos. Por eso se corrigió el ejemplo: las cuatro
apariciones de `"calcium carbonate"` en `data/examples/centrifuge.json`
pasan a `"limestone"` (dos composiciones, el `main_component` de `S-cake` y
`solid_components` de CF-101). No cambia ningún otro campo.

Para que la errata no se repita en otro ejemplo, la prueba
`tests/test_d4_centrifuga.py::test_todos_los_componentes_de_los_ejemplos_resuelven`
recorre los 64 JSON y falla si algún nombre no resuelve. Con el JSON de la
base, las tres pruebas del archivo fallan; con el corregido, pasan.

El Cp que ahora se usa para el CaCO₃ es el de `components.py`: 0,840
kJ/(kg·K), constante. Coincide con el Cp de la calcita a 25 °C (83,5
J/(mol·K) en el *CRC Handbook of Chemistry and Physics*, tabla de
propiedades termodinámicas de sustancias inorgánicas, que con MW 100,09 da
0,834 kJ/(kg·K)). Que no varíe con T ya está anotado en D3.3 («decidir si
`limestone` debe avisar igual que `quicklime`»). Aquí el ejemplo opera a
25 °C, así que la diferencia no pesa.

## Qué cambió en el golden

El golden se regeneró con `python export_examples.py`. El diff de
`_golden.json` toca **solo** tres claves de `centrifuge`; ningún otro
ejemplo se movió.

| Clave | Antes | Después | Por qué |
|---|---|---|---|
| `overall_status` | warning | ok | Desaparecen los cuatro `[thermo_missing]`. |
| `hash_composition` | 06147db43d5c8e36 | 7f8f945f0c49b2e1 | El nombre de la especie forma parte del hash. Las fracciones son las mismas. |
| `max_energy_imbalance` | 0,0 kW | 0,255 kW | Antes el canario se saltaba los bloques sin entalpía y daba 0 sin medir nada. Ahora mide P-101: los 0,255 kW de trabajo de la bomba no se convierten en aumento de T del lodo (sería ΔT = 0,255 / (0,951 kg/s · 3,68 kJ/(kg·K)) = 0,07 K). Es la misma convención que en `hydraulic` (0,58 kW) y `decanter` (0,18 kW). `energy_errors` sigue en 0. |

Caudales, temperaturas, presiones, `sum_duty` e ISBL (84 746,71 USD) no
cambian: la separación es la misma (torta 4140 t/a = 30 000 × 0,15 × 0,92;
centrado 25 860 t/a).

Capturas (Qt offscreen, `widget.grab()`, sin estilos nuevos, con
`tools/capturas_d4.py`):

- Informe del solver: «Convergió con advertencias» pasa a «Convergió».
  `docs/capturas/d4_informe_antes_claro.png` /
  `d4_informe_despues_claro.png` y sus versiones `_oscuro`. Ojo: el
  informe «antes» muestra **Advertencias = 0** aunque haya cuatro; es el
  hallazgo que ya está en D3.4.
- Inspector de la corriente S-slurry, sección «Propiedades»: «h específica»
  pasa de «n/d» a 0,0 kJ/kg (25 °C es la referencia de entalpía).
  `docs/capturas/d4_corriente_antes_claro.png` /
  `d4_corriente_despues_claro.png` y sus versiones `_oscuro`.

## Lo que no se arregló aquí, y por qué

Las tres cosas siguientes salieron al revisar el ejemplo. Ninguna tiene un
arreglo claro con fuente dentro de este PR, así que quedan como subtareas
de D4 en el roadmap.

### D4.1 La torta sale seca: la humedad de 0,30 no está activa

D3 anotó que «la torta `S-cake` sale como CaCO₃ puro aunque el bloque tiene
`cake_moisture`». El `cake_moisture = 0.3` del JSON es el valor por
omisión de la clase `Block` (`flowsheet_model.py:259`); también lo tiene la
bomba P-101. CF-101 usa el modelo unificado (`mech_sep_active`), que lee
`mech_sep_cake_moisture`, y ese campo no está en el JSON: vale 0 y la torta
sale seca. Es el comportamiento documentado en `docs/AUDITORIA_UI_3.md`
§4.2: `cake_moisture` solo se siembra en bloques *legacy*, para no cambiar
los números de los `mech_sep` ya guardados.

Darle humedad a la torta pide un número con fuente para una centrífuga de
discos con CaCO₃, y no lo hay en el repo. Además, una centrífuga de discos
descarga un concentrado que todavía fluye, no una torta, y se usa con
alimentaciones de pocos sólidos; para un lodo de 15 % en masa lo habitual
es un decantador centrífugo. Elegir el equipo y su humedad con una fuente
es la subtarea, y moverá el golden de `centrifuge`.

### D4.2 La torta se declara `liquid`

`_sep_by_phase` (`flowsheet_solver.py`, rótulo de la salida objetivo)
rotula la salida sólida como `liquid` siempre que el portador sea líquido.
El comentario lo dice: «cake húmedo del filtro se mantiene 'liquid' como
antes para no alterar los goldens existentes». No es un dato del ejemplo
sino una regla del solver que comparten filtros y centrífugas, así que
cambiarla mueve otros ejemplos y pide su propio PR. Para el CaCO₃ no
cambia la entalpía (en `components.py` el Cp de líquido y de vapor es el
mismo, 0,840), pero la etiqueta es falsa para una torta seca.

### D4.3 El inspector de la corriente ignora el CaCO₃ en M, ρ y Cp

La sección «Propiedades» del inspector de corrientes
(`stream_inspector.py`, `_sec_propiedades_calc`) calcula la masa molar, la
densidad y el Cp de la mezcla solo con `thermo_db`, y `limestone` está solo
en `components.py`. Lo salta sin avisar: muestra M = 18,02 g/mol (la del
agua) en vez de 20,54 g/mol, y Cp = 3,555 kJ/(kg·K) en vez del 3,681 que usa
el solver. El aviso «sin MW para …» solo aparece cuando *ningún* componente
tiene MW. Pasaba igual antes de D4. Es interfaz (Frente B): que el
inspector use el mismo resolvedor que el solver o que diga qué componente
dejó fuera.

**Resuelto el 2026-12-24 (PR #PRNUM).** El inspector resuelve cada componente
con la cadena del solver: M de `thermo_db` y, si no está, de `components.py`;
Cp con `stream_enthalpy._resolve_cp` (`thermo_db` → `components.py` → Cp
manual). S-slurry muestra M = 1 / (0,15/100,09 + 0,85/18,015) = 20,54 g/mol
y Cp = 3,681 kJ/(kg·K), el mismo del solver. La caliza no tiene densidad ni
viscosidad en ninguna base, así que ρ (993,4 kg/m³, la del agua), μ y el
caudal volumétrico salen marcados «parcial» con la línea «sin ρ: limestone
(15.0 % en masa) · valor calculado con el resto». Capturas
`docs/capturas/d4_3_slurry_{antes,despues}_{claro,oscuro}.png`; la corriente
`S-caldo` de `dist_eth_az` (todo en `thermo_db`) queda idéntica píxel a píxel
(`d4_3_caldo_*`). Lo que el solver usa incompleto (M = 1 g/mol en las
conversiones masa↔mol, 800 kg/m³ supuestos en la hidráulica) quedó como
pregunta en la §8 del roadmap, sin cambiar.

### Una observación, no una tarea

El JSON declara el lodo a 30 °C con `temperature_locked = false`, así que
el solver lo trata como valor inicial y lo lleva a 25 °C (`T_REF_C`), como
a toda corriente sin T fijada. Las entalpías de las cuatro corrientes valen
0 porque 25 °C es la referencia. El balance de energía ahora sí se
verifica; con el lodo a 30 °C la entalpía de S-slurry sería
18,4 kJ/kg. Fijar los 30 °C sería otra decisión de diseño del ejemplo, sin
fuente, y no se tomó aquí.

## Cómo reproducir

```bash
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_d4_centrifuga.py -q
QT_QPA_PLATFORM=offscreen python gate_physical_examples.py
QT_QPA_PLATFORM=offscreen python gate_examples.py
QT_QPA_PLATFORM=offscreen python gate_examples.py --registry
QT_QPA_PLATFORM=offscreen python gate_component_balance.py

# Capturas (antes: con el JSON de la base)
git show 520ef6b:data/examples/centrifuge.json > /tmp/cf_antes.json
QT_QPA_PLATFORM=offscreen python tools/capturas_d4.py antes claro --json /tmp/cf_antes.json
QT_QPA_PLATFORM=offscreen python tools/capturas_d4.py despues claro
```

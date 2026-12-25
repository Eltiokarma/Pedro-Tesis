# Auditoría UI 4: recorrido del editor en claro y oscuro

Fecha: 2026-12-25 · rama `claude/peaceful-ramanujan-lo0qsc-auditoria-ui4`.
Este documento solo registra hallazgos. No se corrigió código.

## 1. Resultado

Se registran 32 hallazgos: 8 de gravedad alta, 16 media y 8 baja.
Los dos más serios son funcionales, no visuales: el inspector rechaza cualquier
edición de una alimentación o un producto de los ejemplos (UI4-01), y guardar
una corriente sin tocarla puede cambiar sus puertos y romper el cálculo
(UI4-02). Varios problemas del tema oscuro comparten causa: el programa no
define la paleta de Qt y hereda la del sistema (UI4-06, 10, 11 y 12).

Criterio de gravedad: **alta** si impide una tarea, altera datos o vuelve
ilegible un valor; **media** si estorba o confunde, pero hay salida; **baja** si
es de consistencia o acabado.

## 2. Método

- Se abrió el editor real con Qt sin pantalla (`offscreen`), a 96 ppp y con las
  fuentes IBM Plex del repositorio. La ventana base fue de 1400×820 px; se probó
  además 1280×720, y 1920×1080 con escala 1,5.
- El contraste se calculó con la fórmula de WCAG sobre los píxeles dibujados: el
  color más frecuente es el fondo y el más alejado con presencia suficiente, el
  texto. Los umbrales (4,5:1 para texto normal, criterios 2.1.1, 2.4.7 y 2.5.8)
  se citan de memoria, sin haber abierto la norma en esta sesión.
- El recorte se midió comparando el ancho o el alto que pide el texto con el que
  tiene el control. El foco, comparando la imagen del botón con y sin foco.
- Se comparó con `AUDITORIA_UI_2.md`, `AUDITORIA_UI_3.md`, el Frente B del
  roadmap y la bitácora. Lo que reaparece se marca como regresión.

## 3. Cobertura

**Recorrido.** Lienzo en ambos temas con `industrial`, `talara`,
`lazo_vapor_lacteo`, `boiler_ft` y `methanol`, y ajuste y paleta en los 66
ejemplos; estados de error, aviso y selección (forzados sobre los equipos);
inspectores de turbina, reactor, intercambiador, columna y trampa, y de
corriente; tabla de corrientes; Economía antes y después de calcular; informe
del solver, validación de grados de libertad, Preferencias, Perfil económico,
OPEX extras, Nueva reacción, tanque y red transitorios, instrumentación,
calibración y bienvenida.

**No recorrido.** Windows o macOS reales, con su gestor de ventanas y su tema
oscuro nativo (solo se simuló la paleta); lectores de pantalla; exportaciones y
diálogos de archivo; el panel de reactividad acoplable; resultados de la red
transitoria, y los de una calibración. El formulario de fila de OPEX, el del
tanque después de simular y el de instrumentación se midieron, pero sin
revisión visual detallada.

**Revisado sin problema.** No hay etiquetas de texto montadas entre sí en
`talara` (145), `lazo_vapor_lacteo` (59), `methanol` (24) ni `hda_full` (61).
Los estados llevan símbolo además de color. A 1920×1080 con escala 1,5 la paleta
y los diálogos caben.

## 4. Tabla resumen

| ID | Gravedad | Hallazgo | Estado |
|---|---|---|---|
| UI4-01 | alta | No se puede editar ninguna alimentación ni producto de los ejemplos | confirmado |
| UI4-02 | alta | Guardar una corriente sin tocar nada le cambia los puertos | confirmado |
| UI4-03 | alta | La paleta y el zoom se van de la vista al cargar o desplazar | confirmado |
| UI4-04 | alta | En los ejemplos grandes el zoom no responde después de «Ajustar» | confirmado |
| UI4-05 | alta | Los campos numéricos muestran solo las últimas cifras | confirmado |
| UI4-06 | alta | Parámetros y Monte Carlo son ilegibles si el tema no coincide con el del sistema | confirmado |
| UI4-07 | alta | La tabla de corrientes queda mitad clara y mitad oscura al cambiar de tema | confirmado |
| UI4-08 | alta | Las secciones del inspector y los equipos no se alcanzan con el teclado | confirmado |
| UI4-09 | media | El foco no se ve en los botones | confirmado |
| UI4-10 | media | El conteo de la barra de estado no se lee en oscuro | confirmado |
| UI4-11 | media | Franja blanca entre la barra superior y el lienzo en oscuro | confirmado |
| UI4-12 | media | Los diálogos nativos no siguen el tema oscuro | confirmado |
| UI4-13 | media | El inspector de equipo necesita desplazamiento horizontal a su ancho inicial | confirmado |
| UI4-14 | media | El inspector de corriente ocupa más de la mitad de la ventana | confirmado |
| UI4-15 | media | Con los dos inspectores abiertos la ventana no cabe en 1920×1080 | confirmado |
| UI4-16 | media | A 1280×720 la paleta no cabe y el zoom la tapa | confirmado |
| UI4-17 | media | Tres diálogos nacen más altos que una pantalla de 720 px | confirmado |
| UI4-18 | media | El aviso de grados de libertad se corta | confirmado (regresión parcial de UI 3 §3.1) |
| UI4-19 | media | La cabecera de Economía recorta sus textos | confirmado |
| UI4-20 | media | Los colores secundarios no llegan al contraste mínimo | confirmado |
| UI4-21 | media | El perfil económico muestra precios con una unidad equivocada | confirmado |
| UI4-22 | media | El tipo de los equipos de vapor nuevos sale como «BLOCK» | confirmado (B7 incompleto) |
| UI4-23 | media | La sección Reactividad corta nombres y no sigue el tema | confirmado |
| UI4-24 | media | Los números usan formatos distintos y Propiedades ignora las unidades elegidas | confirmado |
| UI4-25 | baja | Quedan textos en inglés, internos o sin tilde | confirmado |
| UI4-26 | baja | La barra superior siempre dice «Diagrama de proceso» | confirmado |
| UI4-27 | baja | Las etiquetas no se leen al ajustar los ejemplos grandes | confirmado |
| UI4-28 | baja | Hay parches de fondo y piezas que no siguen el tema | confirmado |
| UI4-29 | baja | El combo «Tipo» de la trampa no tiene el estilo del resto | confirmado |
| UI4-30 | baja | Varios controles miden menos de 24 px | confirmado |
| UI4-31 | baja | Los botones de solo icono no tienen nombre accesible | confirmado |
| UI4-32 | baja | Textos tenues en la bienvenida | confirmado |

## 5. Hallazgos

### Gravedad alta

#### UI4-01 · No se puede editar ninguna alimentación ni producto de los ejemplos

- **Dónde:** Inspector de corriente, «Guardar cambios» · `flowsheet_qt.py:8265-8279`
- **Qué pasa:** Los ejemplos guardan el extremo libre de una corriente como `0`. El guardado solo reconoce `-1` como extremo libre, así que valida la conexión contra un bloque inexistente, muestra «Conexión inválida: Bloque no existe» y revierte toda la edición. El usuario no puede cambiar la temperatura, la presión, la composición ni el precio de una alimentación desde el inspector.
- **Medido y esperado:** 245 de 785 corrientes, en los 66 ejemplos (95 alimentaciones, 95 productos, 53 residuos, 2 de servicio). En `methanol`, `S-feed`: se escribe 40 °C, se guarda y sigue en 25 °C. Control: `S-2`, entre dos equipos, sí pasa de 230 a 240 °C. Esperado: 0 corrientes bloqueadas. El conteo se hizo sobre los JSON; el fallo se ejecutó con `S-feed` y con `S-NaOH-32` de `chloralkali_hcl`.
- **Cómo reproducirlo:** Fragmento de la sección 6, línea «UI4-01».
- **Sugerencia:** Tratar como extremo libre todo `src` o `dst` que no esté en `fs.blocks`, y agregar una prueba que edite una alimentación de un ejemplo.
- **Estado:** confirmado.

#### UI4-02 · Guardar una corriente sin tocar nada le cambia los puertos

- **Dónde:** Inspector de corriente, Identidad · `stream_inspector.py:948-971` y `:1833-1836`
- **Qué pasa:** Si el puerto actual no está en la lista del equipo, el combo deja elegido el primero. Al guardar, ese primer valor se escribe en el modelo sin avisar. La cabecera del mismo panel sigue mostrando el puerto verdadero.
- **Medido y esperado:** 238 corrientes de 48 ejemplos quedarían guardadas con otro puerto (conteo con la misma regla del combo y de la validación). En `chloralkali_hcl`, abrir y guardar `S-Cl2-rxn` cambia `chlorine_burner → entrada` por `alimentacion → alimentacion`, y al resolver el estado pasa de «ok» a «error» con caudal 0 (antes 209 tm/año). Lo mismo ocurre con `S-H2-rxn`. Deshacer lo recupera. En los otros 12 ejemplos sondeados el estado y los resultados no cambiaron.
- **Captura:** [`ui4_puerto_inspector.png`](capturas/ui4_puerto_inspector.png), [`ui4_puerto_informe_error.png`](capturas/ui4_puerto_informe_error.png)
- **Cómo reproducirlo:** Fragmento de la sección 6, línea «UI4-02».
- **Sugerencia:** Agregar al combo el puerto actual aunque no esté en la lista, y no escribir el campo si el usuario no lo cambió.
- **Estado:** confirmado.

#### UI4-03 · La paleta y el zoom se van de la vista al cargar o desplazar

- **Dónde:** Lienzo · `editor_chrome.py:1722-1790`
- **Qué pasa:** Son hijos del `viewport`, y el desplazamiento de Qt mueve también a los widgets hijos. Nada los devuelve a su lugar hasta el próximo cambio de tamaño, y entonces pueden quedar encima de los equipos.
- **Medido y esperado:** Ventana de 1400×820: tras cargar cada ejemplo desde el menú, la paleta queda con menos del 50 % visible en 63 de 66 y movida en 66 de 66. En `methanol` queda en (1006, 923) con un viewport de unos 1386×699 px. Arrastrar el lienzo (−300, −150) mueve la paleta de (14, 14) a (−286, −136). Esperado: posición fija respecto de la ventana.
- **Captura:** [`ui4_paleta_perdida.png`](capturas/ui4_paleta_perdida.png)
- **Cómo reproducirlo:** Abrir el programa y cargar `methanol`; o la línea «UI4-03» del fragmento.
- **Sugerencia:** Colgar la paleta y el zoom de la vista en vez del viewport, o reposicionarlos en `scrollContentsBy`.
- **Estado:** confirmado.

#### UI4-04 · En los ejemplos grandes el zoom no responde después de «Ajustar»

- **Dónde:** Lienzo · `flowsheet_qt.py:5794-5796`, `:5936-5966`
- **Qué pasa:** «Ajustar» no respeta los límites de zoom. Si el resultado queda por debajo del mínimo, el paso siguiente también, y tanto «+» como «−», Ctrl+rueda y el menú descartan el cambio.
- **Medido y esperado:** Mínimo 0,30. «Ajustar» deja 0,174 en `talara`, 0,216 en `industrial`, 0,228 en `hno3` y 0,258 en `lazo_vapor_lacteo`; pulsar «+» no cambia el valor. En otros 10 ejemplos el ajuste supera el máximo de 3,00 (hasta 3,93) y «+» no responde, aunque «−» sí.
- **Captura:** [`ui4_zoom_trabado_lazo.png`](capturas/ui4_zoom_trabado_lazo.png)
- **Cómo reproducirlo:** Línea «UI4-04» del fragmento.
- **Sugerencia:** Permitir siempre el paso que acerca el zoom al rango válido, y bajar el mínimo o limitar el ajuste.
- **Estado:** confirmado.

#### UI4-05 · Los campos numéricos muestran solo las últimas cifras

- **Dónde:** Inspector de equipo a 520 px (ancho inicial) · `block_inspector.py:234-398`
- **Qué pasa:** El campo reparte el ancho entre valor, unidad y botón «spec/auto», y al valor le quedan 32 a 38 px. El texto se desplaza al final, de modo que se pierden el signo y las primeras cifras sin ninguna señal de recorte.
- **Medido y esperado:** `steam_turbine`, TB-101: C_BM de 923 790 USD pide 56 px, tiene 32 y se lee «790»; ΔP de −36,000 se lee «000»; Duty de −636,4 se lee «36.4». También en R-101 de `methanol` (Duty −2393,4) y T-101 de `talara` (C_BM 390 437). Esperado: ancho del campo ≥ ancho del texto.
- **Captura:** [`ui4_valores_cortados_termo.png`](capturas/ui4_valores_cortados_termo.png), [`ui4_valores_cortados_costo.png`](capturas/ui4_valores_cortados_costo.png)
- **Cómo reproducirlo:** Cargar `steam_turbine`, resolver, doble clic en TB-101, secciones Termodinámica y Economía.
- **Sugerencia:** Dar un ancho mínimo al valor, pasar la unidad a la etiqueta si no cabe y mostrar el inicio del número.
- **Estado:** confirmado.

#### UI4-06 · Parámetros y Monte Carlo son ilegibles si el tema no coincide con el del sistema

- **Dónde:** Economía · `economics_panel.py:97-235` y `:382-442`
- **Qué pasa:** Etiquetas, casillas y campos toman el color de texto del sistema, mientras el fondo toma el del programa.
- **Medido y esperado:** Tema oscuro con sistema claro: 1,13:1 en etiquetas y campos (`#000000` sobre `#16130f`), 1,46:1 en «Correr Monte Carlo». Tema claro con sistema oscuro (paleta simulada): 1,11:1 en etiquetas y 2,0:1 en campos. Esperado: 4,5:1.
- **Captura:** [`ui4_econ_parametros_oscuro.png`](capturas/ui4_econ_parametros_oscuro.png), [`ui4_econ_montecarlo_oscuro.png`](capturas/ui4_econ_montecarlo_oscuro.png), [`ui4_so_oscuro_app_clara.png`](capturas/ui4_so_oscuro_app_clara.png)
- **Cómo reproducirlo:** Vista › Preferencias › Oscuro; Economía › Parámetros; calcular y abrir Monte Carlo.
- **Sugerencia:** Aplicar a la aplicación una `QPalette` hecha con los tokens del tema. Corrige también UI4-10, 11 y 12.
- **Estado:** confirmado.

#### UI4-07 · La tabla de corrientes queda mitad clara y mitad oscura al cambiar de tema

- **Dónde:** Tabla de corrientes · `streams_table.py:533-571`
- **Qué pasa:** El cambio de tema repinta las filas, pero la barra y los contenedores conservan los estilos con que se crearon.
- **Medido y esperado:** Tras pasar de claro a oscuro: caudales y nombres a 1,23:1 (`#efe7d6` sobre `#ffffff`), rutas a 2,77:1. Si el programa arranca en oscuro la tabla se ve bien, salvo el texto de ayuda de la búsqueda (1,13:1). Esperado: 4,5:1.
- **Captura:** [`ui4_tabla_estado_franja_oscuro.png`](capturas/ui4_tabla_estado_franja_oscuro.png)
- **Cómo reproducirlo:** Abrir la tabla en claro (o tenerla creada), pasar a oscuro en Preferencias.
- **Sugerencia:** Reconstruir los estilos de la barra y del contenedor en la señal de cambio de tema.
- **Estado:** confirmado.

#### UI4-08 · Las secciones del inspector y los equipos no se alcanzan con el teclado

- **Dónde:** Inspectores y lienzo · `block_inspector.py:935-945`
- **Qué pasa:** Las filas de navegación son `QFrame` que solo atienden el ratón y no aceptan foco. En el lienzo, Tab no selecciona equipos, y Enter o Espacio no abren el equipo seleccionado.
- **Medido y esperado:** 0 de las filas de navegación reciben foco en los dos inspectores. Esperado: todo lo que se hace con ratón se hace con teclado (WCAG 2.1.1).
- **Cómo reproducirlo:** Abrir TB-101 y recorrer con Tab: el foco nunca llega a «Termodinámica».
- **Sugerencia:** Usar botones para las filas y abrir el inspector con Enter.
- **Estado:** confirmado.

### Gravedad media

#### UI4-09 · El foco no se ve en los botones

- **Dónde:** Barra superior, paleta e inspectores
- **Qué pasa:** Los botones reciben el foco, pero su dibujo no cambia. Los campos de texto sí lo muestran.
- **Medido y esperado:** Píxeles que cambian al recibir foco: Resolver 0, Validar DOF 4, Guardar cambios 4, Cancelar 0, «spec/auto» 2, paleta 2 y deshacer 0, sobre 5 700 a 17 000 por botón. Esperado: indicador visible (WCAG 2.4.7).
- **Cómo reproducirlo:** Comparar la imagen del botón antes y después de `setFocus`.
- **Sugerencia:** Agregar un borde de acento de 2 px para `:focus` en el estilo común de botones.
- **Estado:** confirmado.

#### UI4-10 · El conteo de la barra de estado no se lee en oscuro

- **Dónde:** Barra de estado · `flowsheet_qt.py:6911-6942`
- **Qué pasa:** El texto «13 equipos · 18 corrientes» va en una etiqueta sin color propio y sale en negro.
- **Medido y esperado:** 1,23:1 (`#000000` sobre `#1f1b16`). Esperado: 4,5:1.
- **Captura:** [`ui4_tabla_estado_franja_oscuro.png`](capturas/ui4_tabla_estado_franja_oscuro.png)
- **Cómo reproducirlo:** Tema oscuro con sistema claro y cualquier ejemplo.
- **Sugerencia:** Asignar el color `ink` a la etiqueta; ver UI4-06.
- **Estado:** confirmado.

#### UI4-11 · Franja blanca entre la barra superior y el lienzo en oscuro

- **Dónde:** Ventana principal · `flowsheet_qt.py:6015-6035`
- **Qué pasa:** El contenedor desplazable mide 60 px y la barra 52. La diferencia deja ver el fondo del sistema. La esquina de las barras de desplazamiento y los separadores tienen el mismo problema.
- **Medido y esperado:** 8 px de `#efefef` entre superficies `#1f1b16` y `#221d15`.
- **Captura:** [`ui4_tabla_estado_franja_oscuro.png`](capturas/ui4_tabla_estado_franja_oscuro.png)
- **Cómo reproducirlo:** Tema oscuro con sistema claro.
- **Sugerencia:** Pintar el contenedor con el fondo de la barra; ver UI4-06.
- **Estado:** confirmado.

#### UI4-12 · Los diálogos nativos no siguen el tema oscuro

- **Dónde:** Preferencias `block_inspector.py:4045-4155`, Nueva reacción `flowsheet_qt.py:369`, OPEX extras `:1204`, Perfil económico `:7794`, informe del solver `solver_report.py:355`, tanque, red e instrumentación
- **Qué pasa:** El fondo queda claro y los textos usan los colores claros del tema oscuro, o el diálogo entero queda claro.
- **Medido y esperado:** Títulos de Preferencias a 1,07:1 y de Nueva reacción con los mismos colores (`#efe7d6` sobre `#efefef`); subtítulos de Nueva reacción y texto inicial de OPEX extras a 2,41:1. El informe del solver alterna tarjetas oscuras sobre fondo claro. Esperado: 4,5:1.
- **Captura:** [`ui4_preferencias_oscuro.png`](capturas/ui4_preferencias_oscuro.png), [`ui4_reaccion_oscuro.png`](capturas/ui4_reaccion_oscuro.png), [`ui4_opex_oscuro.png`](capturas/ui4_opex_oscuro.png), [`ui4_perfil_oscuro.png`](capturas/ui4_perfil_oscuro.png), [`ui4_informe_solver_oscuro.png`](capturas/ui4_informe_solver_oscuro.png)
- **Cómo reproducirlo:** Tema oscuro con sistema claro y abrir cada diálogo.
- **Sugerencia:** La misma paleta global de UI4-06.
- **Estado:** confirmado.

#### UI4-13 · El inspector de equipo necesita desplazamiento horizontal a su ancho inicial

- **Dónde:** Inspector de equipo · `block_inspector.py:1315-1332`
- **Qué pasa:** La ayuda y los botones «spec/auto» quedan cortados a la derecha.
- **Medido y esperado:** Contenido oculto: TB-101 Identidad 113 px sobre 334 visibles, Predictor 123, Utility 55, Diagnóstico 48; E-102 Identidad 142 sobre 349; T-101 de `talara` Diagnóstico 192 sobre 342. Esperado: 0 px.
- **Captura:** [`ui4_desborde_identidad.png`](capturas/ui4_desborde_identidad.png), [`ui4_dof_cortado_talara.png`](capturas/ui4_dof_cortado_talara.png)
- **Cómo reproducirlo:** `steam_turbine`, TB-101, sección Identidad.
- **Sugerencia:** Bajar el mínimo de las etiquetas y dejar que la nota de rango salte de línea.
- **Estado:** confirmado.

#### UI4-14 · El inspector de corriente ocupa más de la mitad de la ventana

- **Dónde:** Inspector de corriente · `stream_inspector.py:1996`
- **Qué pasa:** Se abre a 778 px en vez de los 520 del inspector de equipo.
- **Medido y esperado:** A 1280 px deja 496 px de lienzo y saca «Resolver» y «Economía» de la barra visible.
- **Captura:** [`ui4_1280x720_dos_inspectores.png`](capturas/ui4_1280x720_dos_inspectores.png)
- **Cómo reproducirlo:** Doble clic en `S-3` de `methanol` con la ventana a 1280×720.
- **Sugerencia:** Fijar 520 px de ancho inicial y permitir que la tira origen-destino se reduzca.
- **Estado:** confirmado.

#### UI4-15 · Con los dos inspectores abiertos la ventana no cabe en 1920×1080

- **Dónde:** Ventana principal
- **Qué pasa:** Los paneles se apilan y suman sus altos mínimos.
- **Medido y esperado:** Alto mínimo de la ventana: 1134 px (852×1134). Pedida a 1280×680, queda en 1280×1134.
- **Captura:** [`ui4_1280x720_dos_inspectores.png`](capturas/ui4_1280x720_dos_inspectores.png)
- **Cómo reproducirlo:** Abrir E-102 y luego `S-3` en `methanol`.
- **Sugerencia:** Mostrarlos como pestañas, o hacer desplazable la tira de corrientes.
- **Estado:** confirmado.

#### UI4-16 · A 1280×720 la paleta no cabe y el zoom la tapa

- **Dónde:** Lienzo · `editor_chrome.py:1755-1790`
- **Qué pasa:** Tanque y «+» (catálogo completo) quedan fuera y no hay desplazamiento.
- **Medido y esperado:** Paleta de 617 px contra 559 px de viewport; el control de zoom tapa 50×34 px de la paleta.
- **Captura:** [`ui4_1280x720_paleta.png`](capturas/ui4_1280x720_paleta.png)
- **Cómo reproducirlo:** Ventana a 1280×720 y `methanol`.
- **Sugerencia:** Repartir la paleta en dos columnas cuando no quepa.
- **Estado:** confirmado.

#### UI4-17 · Tres diálogos nacen más altos que una pantalla de 720 px

- **Dónde:** Economía, `dynamic_tank_dialog.py:247` y red transitoria
- **Qué pasa:** El tamaño inicial es fijo y no mira la pantalla disponible.
- **Medido y esperado:** 760×700, 1180×760 y 1160×760 px. Los mínimos sí caben (506, 272 y 340 px de alto).
- **Cómo reproducirlo:** Pantalla de 1280×720 y abrir cada diálogo.
- **Sugerencia:** Limitar el tamaño inicial al área disponible.
- **Estado:** confirmado.

#### UI4-18 · El aviso de grados de libertad se corta

- **Dónde:** Barra lateral de los inspectores · `block_inspector.py:895-906`
- **Qué pasa:** Con paneles bajos se lee «Sistema» sin «determinado», o «2 specs · 2» sin «libre(s)». Es una regresión parcial de UI 3 §3.1.
- **Medido y esperado:** Pide 40 px y tiene 19 en T-101 de `talara`, R-101 de `methanol` y a 1280×720.
- **Captura:** [`ui4_dof_cortado_talara.png`](capturas/ui4_dof_cortado_talara.png), [`ui4_reactividad_oscuro.png`](capturas/ui4_reactividad_oscuro.png)
- **Cómo reproducirlo:** `talara`, resolver y abrir T-101.
- **Sugerencia:** Fijar el alto con `heightForWidth` o hacer desplazable la navegación.
- **Estado:** confirmado (regresión parcial de UI 3 §3.1).

#### UI4-19 · La cabecera de Economía recorta sus textos

- **Dónde:** Economía · `econ_richview.py:86`, `:164`
- **Qué pasa:** La cabecera y la tira de indicadores tienen un alto fijo menor que el que piden sus textos.
- **Medido y esperado:** «Rentabilidad del flowsheet» pide 27 px y tiene 14; el NPV pide 46 y tiene 27; TIR 17 contra 15; subtextos 19 contra 14.
- **Captura:** [`ui4_econ_cabecera_oscuro.png`](capturas/ui4_econ_cabecera_oscuro.png)
- **Cómo reproducirlo:** Economía › Calcular, en `methanol`.
- **Sugerencia:** Quitar los 64 px fijos y dejar que mande el contenido.
- **Estado:** confirmado.

#### UI4-20 · Los colores secundarios no llegan al contraste mínimo

- **Dónde:** `tokens.py:41-61` y `:358-363`
- **Qué pasa:** Unidades, rótulos, rangos, ayudas y estados usan colores que quedan por debajo del mínimo en ambos temas.
- **Medido y esperado:** `ink_soft`: 2,91 a 3,39 en claro y 2,86 a 3,32 en oscuro. `ink_ghost`: 1,65 a 2,10. `auto_ink`: 3,05 y 4,35. `amber` sobre `amber_bg`: 2,80 en claro («convergido con warnings»). `green` sobre `green_bg`: 3,68 en claro. Esperado: 4,5:1.
- **Captura:** [`ui4_1280x720_paleta.png`](capturas/ui4_1280x720_paleta.png), [`ui4_talara_oscuro.png`](capturas/ui4_talara_oscuro.png)
- **Cómo reproducirlo:** Calcular el contraste con los valores de `tokens.py`.
- **Sugerencia:** Ajustar los tokens; no hace falta tocar pantalla por pantalla.
- **Estado:** confirmado.

#### UI4-21 · El perfil económico muestra precios con una unidad equivocada

- **Dónde:** Perfil económico · `flowsheet_qt.py:7794-7897`
- **Qué pasa:** La línea antepone la unidad de cantidad al precio y muestra los nombres internos de las variables.
- **Medido y esperado:** «steam_LP = 20.0 tm/u», «electricity = 0.08 kWh/u», `salary_per_operator_usd_yr`. Esperado: USD/tm y USD/kWh, con rótulos en español.
- **Captura:** [`ui4_perfil_oscuro.png`](capturas/ui4_perfil_oscuro.png)
- **Cómo reproducirlo:** Simulación › Perfil económico.
- **Sugerencia:** Escribir `USD/{unidad}` y un diccionario de rótulos.
- **Estado:** confirmado.

#### UI4-22 · El tipo de los equipos de vapor nuevos sale como «BLOCK»

- **Dónde:** Inspector de equipo · `block_inspector.py:191-205`
- **Qué pasa:** La función que elige el rótulo no conoce caldera, trampa, reductora, atemperador, desaireador ni válvula de alivio. Es la misma clase de fallo que B7, ya cerrado para las turbinas.
- **Medido y esperado:** 29 de los tipos del catálogo caen en «BLOCK», entre ellos 2 de caldera, 4 de válvula y la trampa.
- **Captura:** [`ui4_trampa_combo_oscuro.png`](capturas/ui4_trampa_combo_oscuro.png)
- **Cómo reproducirlo:** `lazo_vapor_lacteo`, abrir ST-107.
- **Sugerencia:** Leer el rótulo de la categoría de `EQUIPMENT_DATA`.
- **Estado:** confirmado (B7 incompleto).

#### UI4-23 · La sección Reactividad corta nombres y no sigue el tema

- **Dónde:** Inspector de reactor · `block_inspector.py:495-499`
- **Qué pasa:** El rótulo «Reactividad» y los nombres largos de reacción se cortan, y la insignia de confianza queda crema en oscuro.
- **Medido y esperado:** Rótulo: pide 79 px y tiene 68 a 71. R006: pide 361 y tiene 234 a 520 px de panel.
- **Captura:** [`ui4_reactividad_oscuro.png`](capturas/ui4_reactividad_oscuro.png)
- **Cómo reproducirlo:** `methanol` en oscuro, abrir R-101 › Reactividad.
- **Sugerencia:** Dejar saltar de línea el nombre y evaluar los tokens al pintar.
- **Estado:** confirmado.

#### UI4-24 · Los números usan formatos distintos y Propiedades ignora las unidades elegidas

- **Dónde:** Inspectores y tabla · `stream_inspector.py:1427-1528`, `flowsheet_units.py:75`
- **Qué pasa:** La misma cantidad cambia de forma y de unidad según el panel. UI 3 §2 ya había tratado las unidades.
- **Medido y esperado:** Un mismo caudal aparece como «498,750.000 tm/a», «4.988e+05 tm/año» y «498 750». Con unidades imperiales activas, Propiedades sigue en t/a y kg/s mientras el pie va en lb/h.
- **Captura:** [`ui4_dof_cortado_talara.png`](capturas/ui4_dof_cortado_talara.png)
- **Cómo reproducirlo:** `talara`, T-101 y la corriente de alimentación; Vista › Unidades › Imperial.
- **Sugerencia:** Pasar todo por un solo formateador de `flowsheet_units`.
- **Estado:** confirmado.

### Gravedad baja

#### UI4-25 · Quedan textos en inglés, internos o sin tilde

- **Dónde:** Toda la interfaz
- **Qué pasa:** Conviven dos idiomas en el mismo panel.
- **Medido y esperado:** BLOCK, COLUMN, Sizing, Utility, spec/auto, INTERNAL/FEED/PRODUCT/WASTE, «convergido con warnings», «datos stale», «Pan», «Heat integration», «read-only», «Cash flow», «ORIGEN · src»; botones «OK» y «Cancel»; «Duracion», «Metodo», «Fluido comun», «sinteticos» y «recirculacion» en `dynamic_network_dialog.py:58-193`.
- **Captura:** [`ui4_perfil_oscuro.png`](capturas/ui4_perfil_oscuro.png), [`ui4_puerto_inspector.png`](capturas/ui4_puerto_inspector.png)
- **Cómo reproducirlo:** Recorrido normal.
- **Sugerencia:** Hacer una pasada de textos e instalar la traducción de Qt al español.
- **Estado:** confirmado.

#### UI4-26 · La barra superior siempre dice «Diagrama de proceso»

- **Dónde:** `flowsheet_qt.py:6627`
- **Qué pasa:** No cambia al cargar un ejemplo, así que no se sabe qué está abierto.
- **Medido y esperado:** Mismo título en todos los ejemplos capturados.
- **Captura:** [`ui4_zoom_trabado_lazo.png`](capturas/ui4_zoom_trabado_lazo.png)
- **Cómo reproducirlo:** Cargar cualquier ejemplo.
- **Sugerencia:** Mostrar el nombre del ejemplo o del archivo.
- **Estado:** confirmado.

#### UI4-27 · Las etiquetas no se leen al ajustar los ejemplos grandes

- **Dónde:** Lienzo
- **Qué pasa:** El tamaño baja con el zoom sin límite inferior.
- **Medido y esperado:** Altura aproximada del tag: 2,3 px en `talara`, 2,9 en `industrial`, 3,0 en `hno3` y 3,4 en `lazo_vapor_lacteo`; menos de 7 px en 13 de 66.
- **Captura:** [`ui4_talara_oscuro.png`](capturas/ui4_talara_oscuro.png), [`ui4_zoom_trabado_lazo.png`](capturas/ui4_zoom_trabado_lazo.png)
- **Cómo reproducirlo:** Cargar y ajustar.
- **Sugerencia:** Mostrar al pasar el ratón un rótulo de tamaño fijo, u ocultar las etiquetas secundarias.
- **Estado:** confirmado.

#### UI4-28 · Hay parches de fondo y piezas que no siguen el tema

- **Dónde:** `block_inspector.py:234-398`, lienzo, `inspector_evidence.py:3032`
- **Qué pasa:** La unidad del campo se pinta con otro fondo, y el cabezal de servicio (HDR-shell) queda blanco en oscuro. En una turbina aparece un «Diagrama de compresión» vacío.
- **Medido y esperado:** Observado en las capturas.
- **Captura:** [`ui4_valores_cortados_termo.png`](capturas/ui4_valores_cortados_termo.png), [`ui4_estados_oscuro.png`](capturas/ui4_estados_oscuro.png)
- **Cómo reproducirlo:** TB-101 › Termodinámica; `methanol` en oscuro.
- **Sugerencia:** Fondo transparente en la unidad y ocultar la tarjeta que no aplica.
- **Estado:** confirmado.

#### UI4-29 · El combo «Tipo» de la trampa no tiene el estilo del resto

- **Dónde:** `block_inspector.py:2332`
- **Qué pasa:** Se crea un `QComboBox` sin estilo junto a campos que sí lo tienen.
- **Medido y esperado:** `styleSheet()` vacío.
- **Captura:** [`ui4_trampa_combo_oscuro.png`](capturas/ui4_trampa_combo_oscuro.png)
- **Cómo reproducirlo:** `lazo_vapor_lacteo`, ST-107 › Modo especial.
- **Sugerencia:** Usar el combo común del inspector.
- **Estado:** confirmado.

#### UI4-30 · Varios controles miden menos de 24 px

- **Dónde:** Inspectores
- **Qué pasa:** Botones pequeños difíciles de acertar.
- **Medido y esperado:** Quitar componente 22×22; flotar y cerrar panel 18×14; casillas de 18 a 20 px de alto. Esperado: 24×24 (WCAG 2.2, 2.5.8, que admite excepciones por separación).
- **Cómo reproducirlo:** Medir `size()` de cada control.
- **Sugerencia:** Ampliar el área activa sin agrandar el icono.
- **Estado:** confirmado.

#### UI4-31 · Los botones de solo icono no tienen nombre accesible

- **Dónde:** `editor_chrome.py`
- **Qué pasa:** La paleta depende del texto de ayuda.
- **Medido y esperado:** 0 llamadas a `setAccessibleName` en `editor_chrome.py`, `block_inspector.py` y `stream_inspector.py`. No se probó con un lector de pantalla.
- **Cómo reproducirlo:** Buscar `setAccessibleName`.
- **Sugerencia:** Asignar el mismo texto de la ayuda.
- **Estado:** confirmado.

#### UI4-32 · Textos tenues en la bienvenida

- **Dónde:** `welcome_qt.py:200`, `:341`
- **Qué pasa:** Los textos secundarios casi no se distinguen en oscuro.
- **Medido y esperado:** «v0.4 · IBM Plex» 1,77:1; «Empezá con un ejemplo» 2,86:1; «RECIENTES» 3,32:1. El hueco grande de esa pantalla ya está registrado en UI 3 §3.1.
- **Cómo reproducirlo:** Bienvenida en oscuro.
- **Sugerencia:** Se corrige con UI4-20.
- **Estado:** confirmado.

## 6. Fragmento para reproducir

Se ejecuta desde la raíz del repositorio con el Python que tiene PySide6. No
escribe en `data/`. La configuración de pantalla evita que Qt sin pantalla use
una de 800×800. Para el tema oscuro, agregar `tema("dark")` tras crear la ventana.

```python
import json, os, sys, tempfile
json.dump({"screens": [{"name": "s", "x": 0, "y": 0, "width": 1920,
          "height": 1080, "logicalDpi": 96, "dpr": 1}]},
          open("/tmp/ui4.json", "w"))
os.environ["QT_QPA_PLATFORM"] = "offscreen:configfile=/tmp/ui4.json"
os.environ["HOME"] = tempfile.mkdtemp()      # no pisa las preferencias
sys.path.insert(0, os.getcwd())
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox
app = QApplication([])
import pfd_fonts; pfd_fonts.load_all()
import tokens, flowsheet_qt as fq
QDialog.exec = lambda self: 1                # informes sin bloquear
def aviso(*a, **k):
    print("AVISO", a[1:3]); return QMessageBox.Yes
for m in ("critical", "warning", "information", "question"):
    setattr(QMessageBox, m, staticmethod(aviso))
def pump(n=10):
    for _ in range(n): app.processEvents()
def tema(t):                                 # "light" / "dark", en vivo
    tokens.apply_preferences(theme=t); tokens._PrefsBus.emit(); pump()
w = fq.FlowsheetMainWindow(); w.resize(1400, 820); w.show(); pump()
sel = lambda n: next(s for s in w.fs.streams.values() if s.name == n)

def guardar(corriente, T=None):              # UI4-01 y UI4-02
    w.edit_stream(sel(corriente)); pump()
    p = w._stream_inspector_dock.panel
    if T:
        p._sidebar._on_click("termo"); pump()
        p._fields["temperature"]._input.setText(T)
    p._save_btn.click(); pump()
w.action_load_example("methanol"); w.action_solve()
guardar("S-feed", "40"); print("UI4-01", sel("S-feed").temperature)
w.action_load_example("chloralkali_hcl"); w.action_solve()
print("antes", w._last_overall_status, sel("S-Cl2-rxn").src_port)
guardar("S-Cl2-rxn"); w.action_solve()
print("UI4-02", w._last_overall_status, sel("S-Cl2-rxn").src_port)
w.action_load_example("lazo_vapor_lacteo"); w.view.zoom_fit(); pump()
print("UI4-03", w._palette_widget.geometry(), w.view.viewport().size())
z = w.view._zoom; w.view.wheelEvent_like(+1); print("UI4-04", z, w.view._zoom)
w.grab().save("/tmp/ui4.png")
w.close(); os._exit(0)
```

Salida obtenida el 2026-12-25 (sin los avisos):

```
UI4-01 25.0
antes ok chlorine_burner
UI4-02 error alimentacion
UI4-03 PySide6.QtCore.QRect(391, -42, 50, 617) PySide6.QtCore.QSize(1386, 699)
UI4-04 0.2581723625557207 0.2581723625557207
```

## 7. Orden sugerido

1. UI4-01 y UI4-02, con una prueba que guarde cada corriente de los 66 ejemplos.
2. UI4-03 y UI4-04, que afectan el primer minuto de uso.
3. Paleta de Qt según el tema (UI4-06, 10, 11 y 12) y tabla (UI4-07).
4. Ancho de campos (UI4-05) y desborde del inspector (UI4-13).
5. Teclado y foco (UI4-08 y UI4-09); después, los tokens (UI4-20) y el resto.

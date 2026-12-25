# Auditoría UX/UI del frontend — ciclo 4

**Fecha:** 2026-12-25 · **Alcance:** lienzo, inspectores, tablas, diálogos y
tema oscuro sobre `main` en `eda2553`. Solo documento: no se corrigió código.
Se ejecutó la aplicación real (`FlowsheetMainWindow`) con Qt offscreen y los
ejemplos `methanol`, `talara` y `lazo_vapor_lacteo`; para contrastar el estado
del solver se recorrieron los 66 ejemplos.

## 0. Veredicto

La presentación en reposo está cuidada, pero la edición no es segura: hay
cinco caminos por los que se pierde trabajo o se guarda un valor distinto del
escrito, y desde la interfaz no se puede declarar el caudal de una corriente.
En segundo lugar, la pantalla contradice al motor en varios puntos
(intercambiadores «no activos» que transfieren calor, ejemplos `ok` que al
resolverlos en la ventana dan error).

| Gravedad | Criterio | Cantidad |
|---|---|---|
| Crítica | Se pierde trabajo o se guarda un dato distinto del escrito, sin aviso; o la tarea principal no se puede hacer | 5 |
| Alta | La pantalla informa algo que contradice al modelo, o una parte necesaria queda ilegible o inaccesible | 9 |
| Media | Se puede trabajar, pero con información cortada, engañosa en lo secundario o con pasos de más | 11 |
| Baja | Terminación, rótulos y consistencia | 7 |

Las líneas citadas son la causa **probable**, leída en el código; no se probó
ninguna corrección. «Inspector» sin más es el de bloque.

## 1. Cómo se reprodujo

Arnés mínimo (los fragmentos de abajo parten de aquí; `HOME` temporal para no
tocar preferencias):

```python
# QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg HOME=$(mktemp -d) python rep.py
from PySide6 import QtWidgets as QW
app = QW.QApplication([])
QW.QDialog.exec = QW.QMessageBox.exec = lambda self, *a: (self.show(), app.processEvents(), self.hide(), 1)[-1]
for k in ("information", "warning", "critical", "question"):
    setattr(QW.QMessageBox, k, staticmethod(lambda *a, k=k, **kw: (print(k, a[1:3]), QW.QMessageBox.Yes)[1]))
import tokens; tokens.apply_preferences(theme="light")      # o "dark"
import flowsheet_qt as fq
win = fq.FlowsheetMainWindow(); win.resize(1400, 820); win.show()
app.processEvents()
tokens._PrefsBus.emit()
blk = lambda n: next(b for b in win.fs.blocks.values() if b.name == n)
st = lambda n: next(s for s in win.fs.streams.values() if s.name == n)
def campo(p, k, v): p._fields[k].findChildren(QW.QLineEdit)[0].setText(v)
def abrir(n): win.edit_block(blk(n)); return win._inspector_dock.panel
```

El contraste se calculó con la fórmula WCAG 2 sobre los colores de
`tokens.TOK` y de la paleta del widget, no sobre píxeles. Umbrales: 4,5:1 para
texto normal, 3:1 para texto grande.

**Artefactos del modo offscreen, no contados como fallas:** la paleta de
sistema es siempre clara (se repitió con una `QPalette` oscura, ver UI4-10 y
UI4-11) y no hay gestor de ventanas que limite el tamaño (ver UI4-18).

## 2. Críticas

### UI4-01 · No se puede declarar el caudal de una corriente
- **Pantalla:** inspector de corriente, tabla de corrientes; ambos temas.
- **Pasa:** toda corriente nueva nace con `mass_flow = 0.0` y ningún control lo
  cambia: entre los campos editables del inspector no hay caudal y la tabla es
  de solo lectura. Un tanque unido a una bomba termina en «No convergió ·
  Flujos sin resolver (1) S-1», con la pista «probablemente faltan specs».
- **Debería:** haber un campo de caudal con spec/auto (el encabezado de
  `stream_inspector.py:16` lo anuncia) y el informe enlazar a él.
- **Dónde:** `stream_inspector.py:16`; `flowsheet_qt.py:8417` y `:8914`.
- **Reproducir:** `win._add_block_of_type("Storage tank — cone roof", x=100, y=200)`,
  lo mismo con `"Pump — centrifugal"`, `win._add_stream(id1, id2)`, abrir la
  corriente, recorrer sus secciones y Resolver.

### UI4-02 · La coma decimal multiplica el valor en silencio
- **Pantalla:** inspectores de bloque y de corriente; ambos temas.
- **Pasa:** `S = "1,5"` guarda **15.0**; `T = "80,5"` guarda **805 °C**;
  `"1.234,5"` guarda **1.2345**. `"abc"` se descarta sin mensaje y `S = -50` se
  acepta. La composición, en cambio, sí entiende la coma.
- **Debería:** aceptar la coma como decimal en todos los campos y marcar en el
  propio campo lo que no se entienda o no sea físico.
- **Dónde:** `block_inspector.py:3979` y `stream_inspector.py:1946`
  (`replace(",", "")`); `block_inspector.py:3719` (`except … pass`).
- **Reproducir:** `win.action_load_example("methanol"); p = abrir("E-101");
  p._switch_section("identidad"); campo(p, "S", "1,5"); p._do_save();
  print(blk("E-101").S)` → `15.0`.

### UI4-03 · Guardar un bloque no se puede deshacer y Ctrl+Z borra el diagrama
- **Pantalla:** inspector de bloque y lienzo; ambos temas.
- **Pasa:** tras guardar `n = 3` la pila de deshacer no crece (1 → 1). Ctrl+Z
  deshace entonces la acción anterior, «Cargar ejemplo»: quedan 0 bloques y 0
  corrientes. Rehacer devuelve el ejemplo con `n = 1`: la edición se perdió.
- **Debería:** cada guardado ser un paso de deshacer.
- **Dónde:** `flowsheet_qt.py`, `edit_block._on_save` (~8222): la copia «antes»
  se toma cuando el panel ya modificó el bloque; antes y después son iguales y
  no se apila nada.
- **Reproducir:** `campo(p, "n", "3"); p._do_save(); win.undo_stack.undo();
  print(len(win.fs.blocks))` → `0`.

### UI4-04 · Cambiar de sección o de bloque descarta lo escrito
- **Pantalla:** inspector de bloque; ambos temas.
- **Pasa:** escribir `n = 3` en Identidad, pasar a Termodinámica y pulsar
  «Guardar cambios» deja `n = 1`. Abrir otro bloque también descarta sin avisar.
- **Debería:** conservar lo pendiente entre secciones, como ya hace el inspector
  de corriente (`_stash_current_section`), y avisar al cambiar de bloque.
- **Dónde:** `block_inspector.py:1341` (`_build_section_content`).
- **Reproducir:** `campo(p, "n", "3"); p._switch_section("termo"); p._do_save();
  print(blk("E-101").n)` → `1`.

### UI4-05 · Cerrar la ventana o abrir un archivo pierde los cambios sin preguntar
- **Pantalla:** menú Archivo y cierre de ventana; ambos temas.
- **Pasa:** con cambios sin guardar, ni cerrar la ventana ni «Abrir» preguntan.
  «Nuevo» y «Cargar ejemplo» sí preguntan. «Guardar» pide la ruta cada vez.
- **Debería:** preguntar guardar/descartar/cancelar y guardar sobre el archivo
  abierto.
- **Dónde:** `flowsheet_qt.py:6165` (`closeEvent`), `:7025`, `:7048`.
- **Reproducir:** editar un bloque, `win.close()`: no aparece ningún mensaje.

## 3. Altas

### UI4-06 · Resolver en la ventana cambia el estado de ejemplos que dan `ok`
- **Pantalla:** Resolver e informe; ambos temas.
- **Pasa:** comparando `solve()` sobre el JSON con el botón Resolver, en los 66
  ejemplos: 33 siguen `ok`, 7 ya eran `warning`, **22 pasan de `ok` a
  `warning`** y **4 de `ok` a `error`** (`quimpac`, `bread`, `leche_gloria`,
  `air_sep`). En los cuatro, el error aparece al materializar los auxiliares de
  servicio: quedan «Flujos sin resolver» (`leche_gloria`: U-aux-16/17/18). Muchos
  avisos nuevos son `[pressure_source] HDR-shell … P sube 6.01→115.71 bar`, sobre
  equipos que el usuario no dibujó. En `methanol` el chip dice «convergido con
  warnings» con todos los bloques en estado `ok`.
- **Debería:** abrir un ejemplo correcto y resolverlo dar el mismo estado, o
  explicar que el aviso es del circuito auxiliar agregado.
- **Dónde:** `flowsheet_qt.py:6524` (`_ensure_hx_auxiliaries`), `:7631`;
  `hydraulic_defaults.apply_example_hydraulics`; `equipment_auxiliaries.py:359`.
- **Captura:** `docs/capturas/ui4_06_leche_gloria_error.png`.
- **Reproducir:** `flowsheet_solver.solve(examples_registry.load_example("leche_gloria")).overall_status`
  → `ok`; `win.action_load_example("leche_gloria"); win.action_solve()` → «No convergió».

### UI4-07 · Intercambiadores que transfieren calor figuran como «no activos»
- **Pantalla:** inspector del intercambiador y del economizador, Termodinámica;
  ambos temas.
- **Pasa:** en `lazo_vapor_lacteo`, E-101, E-102, E-104, E-107 y E-108 dicen «Este
  intercambiador no está activo. El duty es 0 kW». En E-108 la misma pantalla
  muestra gases de 230 a 150 °C y agua de 105,1 a 126,3 °C.
- **Debería:** mostrar el calor que resulta de las corrientes, o decir que el
  bloque no calcula duty; nunca que no hay transferencia.
- **Dónde:** `hx_inspector.py:163` (`hx_empty_state`, decide por
  `block.duty == 0`).
- **Captura:** `docs/capturas/ui4_05_economizador_inactivo.png`.
- **Reproducir:** cargar y resolver el ejemplo; `abrir("E-108")._switch_section("termo")`.

### UI4-08 · Cifras recortadas que se leen como otro número
- **Pantalla:** inspector, Economía y Termodinámica; ambos temas, ventanas de
  1100 y 1400.
- **Pasa:** el C_BM de E-101 (`methanol`) se lee «**858** USD»; el pie de la misma
  pantalla dice $126 858. En K-101 se cortan el duty («79.287») y el signo menos
  de ΔP («0.300»).
- **Debería:** verse el número completo o una marca de recorte.
- **Dónde:** `block_inspector.py:3174` y el campo spec/auto (`:245`): el
  `QLineEdit` queda en unos 50 px y muestra el final del texto.
- **Captura:** `docs/capturas/ui4_02_cbm_recortado.png`.
- **Reproducir:** cargar y resolver `methanol`; `abrir("E-101")._switch_section("economia")`.

### UI4-09 · La paleta y el control de zoom se van con el lienzo
- **Pantalla:** lienzo; ambos temas.
- **Pasa:** dos pasos largos de rueda llevan la paleta de y = 2 a y = −664 (fuera
  de la vista) y el zoom de 709 a 43. No vuelven hasta cambiar el tamaño de la
  ventana. También ocurre al cargar un ejemplo que desplaza la vista.
- **Debería:** quedar fijos sobre el lienzo.
- **Dónde:** `editor_chrome.py:1722` (`_Overlay` solo escucha Resize, Show y
  LayoutRequest); el desplazamiento de la vista mueve a los hijos del viewport.
- **Captura:** `docs/capturas/ui4_01_paleta_perdida.png` (la paleta ya no está).
- **Reproducir:** cargar `methanol` y repetir tres veces `sb = win.view.verticalScrollBar();
  sb.setValue(sb.value() + 300); app.processEvents(); print(win._palette_widget.pos())`:
  y baja 300 por vez (el primer movimiento puede absorberlo un reacomodo
  pendiente). Observado solo en offscreen; falta verlo en
  un escritorio real.

### UI4-10 · Con tema de app y sistema opuestos, parámetros económicos ilegibles
- **Pantalla:** panel de Economía (Parámetros y Monte Carlo) y barra de estado.
- **Pasa:** app oscura con sistema claro: rótulos y valores negros sobre
  `#1f1b16`, contraste **1,23:1**; igual «13 equipos · 18 corrientes» en la barra
  de estado. App clara con sistema oscuro: texto blanco sobre fondo claro, también
  ilegible en Parámetros. Cuando ambos coinciden, Parámetros se lee bien.
- **Debería:** depender solo del tema de la app.
- **Dónde:** `economics_panel.py:97` (`_build_params_widget`, sin color de
  texto); `flowsheet_qt.py:6938` (`QLabel` sin color).
- **Capturas:** `docs/capturas/ui4_08_economia_parametros_oscuro.png`,
  `docs/capturas/ui4_07_barra_estado_oscuro.png`.
- **Reproducir:** tema `dark` con la paleta por omisión y abrir
  `EconomicsPanel(win.fs, win)`; para el caso inverso, tema `light` y
  `app.setPalette(QPalette(QColor("#2d2d2d"), QColor("#202020")))`.

### UI4-11 · Diálogos que mezclan la paleta del sistema con la de la app
- **Pantalla:** Preferencias, Nueva reacción, OPEX extras y su fila, Perfil
  económico, Auto-size, Tanque transitorio y Red transitoria; app oscura con
  sistema claro.
- **Pasa:** se abren claros. En Preferencias, «Tema», «Densidad» y «Color de
  acento» quedan crema sobre `#efefef`, **1,07:1**. Con app clara y sistema oscuro
  esos mismos rótulos quedan oscuros sobre oscuro. Las demás ventanas se leen,
  pero no siguen el tema.
- **Debería:** todo diálogo tomar fondo y texto de `tokens`.
- **Dónde:** `block_inspector.py:4045` (`PreferencesDialog`);
  `flowsheet_qt.py:369`, `:1115`, `:1204`, `:7474`, `:7794`.
- **Capturas:** `docs/capturas/ui4_09_preferencias_oscuro.png`,
  `docs/capturas/ui4_10_opex_oscuro.png`.
- **Reproducir:** tema `dark`; `win._open_preferences()`; `win.action_opex_extras()`.

### UI4-12 · Cambiar de tema con el inspector abierto lo deja a medias
- **Pantalla:** inspector de bloque, cambio en vivo de claro a oscuro.
- **Pasa:** cabecera, barra lateral y fondo quedan claros; los campos, oscuros.
  Los nombres de sección pasan a crema sobre crema y no se leen.
- **Debería:** repintarse entero.
- **Dónde:** `block_inspector.py:1018` (estilos fijados al construir) y `:1168`
  (`_on_prefs_changed` solo recarga el bloque).
- **Captura:** `docs/capturas/ui4_04_tema_en_vivo.png`.
- **Reproducir:** `abrir("E-101"); tokens.apply_preferences(theme="dark"); tokens._PrefsBus.emit()`.

### UI4-13 · Cruce térmico imposible con todo en verde
- **Pantalla:** inspector de E-101 (`methanol`), informe y lienzo; ambos temas.
- **Pasa:** el inspector avisa «Cruce térmico imposible ΔT1=-42.0, ΔT2=18.4»
  (servicio a 188 °C para calentar hasta 230 °C), pero el bloque está en verde,
  `hx_warnings` está vacío y el informe no lo menciona. El pie muestra además
  ΔT_lm·F = 40.0 K y área 220 m², calculados con el valor de respaldo.
- **Debería:** el aviso llegar al informe y al color del bloque, y el pie no
  presentar como resultado un ΔT_lm de respaldo.
- **Dónde:** `hx_inspector.py:72` (`build_hx_viewmodel`). La detección en el
  motor pertenece a otra sesión; aquí solo se registra la contradicción.
- **Captura:** `docs/capturas/ui4_03_cruce_no_informado.png`.
- **Reproducir:** cargar y resolver `methanol`; `abrir("E-101")._switch_section("termo")`
  y bajar hasta «Avisos termodinámicos».

### UI4-14 · En plantas grandes el zoom por botones no responde
- **Pantalla:** lienzo; `talara` (1400 y 1920) y `lazo_vapor_lacteo`.
- **Pasa:** «Ajustar» deja `talara` en 17 % (24 % a 1920). Desde ahí + y − no
  hacen nada: 0,173 × 1,15 sigue bajo el mínimo de 0,30 y se rechaza. Tampoco
  la rueda con ese mismo paso.
- **Debería:** permitirse acercar siempre, o ajustar el mínimo al encuadre.
- **Dónde:** `flowsheet_qt.py:5794`, `:5863`, `:5939`, `:5944`.
- **Reproducir:** `win.action_load_example("talara"); win.view.zoom_fit();
  win.view.wheelEvent_like(1); print(win.view.transform().m11())`: no cambia.

## 4. Medias

| ID | Pantalla y tema | Qué pasa | Qué debería pasar | Dónde (probable) | Reproducir |
|---|---|---|---|---|---|
| UI4-15 | Inspector, Termodinámica; trampa, separador, desaireador, PRV, PSV, economizador, caldera; ambos | «P de operación 1.00 bar **spec**» en equipos que trabajan a 2–13 bar. Es el valor por omisión, no algo declarado; la Ficha de ST-107 dice 2.01 bar | Mostrar «auto» y la presión calculada si nadie la declaró | `block_inspector.py:1535` | `abrir("ST-107")` en `lazo_vapor_lacteo`; se ve también en `ui4_05` |
| UI4-16 | Inspector de corriente; ambos | «Cancelar» sin haber tocado nada pasa todos los bloques de `ok` a `stale`; el chip y la barra siguen diciendo que convergió | Cancelar no cambiar nada | `flowsheet_qt.py:8301`, `:8635` | Resolver `methanol`, `win.edit_stream(st("S-1"))`, Cancelar, leer `_status` de `win.scene.block_items` |
| UI4-17 | Ambos inspectores a ancho por omisión (528–576 px); ambos | Contenido más ancho que el panel, con barra horizontal: Identidad 39–101 px, Diagnóstico hasta 192, Reactividad 52–88 con unos 30 nombres de reacción cortados; en corriente (ventana de 1280), Identidad 224–255 y Propiedades 316–335 | Ajustarse al ancho | Secciones de `block_inspector.py` y `stream_inspector.py` | `abrir("E-101")` y leer el máximo de la barra horizontal de `p._content_scroll`; se ve en `ui4_03` |
| UI4-18 | Ventana con los dos inspectores a la vez; ambos | El alto mínimo sube a 1189 px (pantalla de 800–880): el pie con «Guardar» queda fuera. El de corriente solo ya ocupa 755 de 1400 px | Mínimo que quepa en un portátil | Pila de docks en `flowsheet_qt.py:8207` y `:8242` | Abrir E-101 y S-1; `win.minimumSizeHint()` → 829 × 1189. El mínimo es real; que la ventana crezca más que la pantalla depende del gestor de ventanas |
| UI4-19 | Panel de Economía; ambos | Cabecera con «ECONOMÍA», «Rentabilidad del flowsheet» y la línea siguiente encimadas y cortadas; pide «presioná Calcular» y el botón dice «Re-correr análisis»; tablas limitadas a unas 5 filas con espacio libre debajo; barras negativas en verde; rótulo de payback sobre la barra | Cabecera legible, un solo nombre para la acción, signo distinguible | `economics_panel.py:54`; `econ_figures.py:76` | `EconomicsPanel(win.fs, win).show()`; cabecera visible en `ui4_08` |
| UI4-20 | Unidades, sistema «Imperial (US)»; ambos | Cambian Termodinámica y Ficha, pero siguen fijos: Diagnóstico del compresor (kW, °C, bar, tm/año), insignias de duty del lienzo (kW), Propiedades de corriente (t/a, kg/s, kJ/kg) e informe («1.4e+04 tm/año», «169.6 °C») | Todo en el sistema elegido, o indicar que esa vista es siempre SI | `solver_report.py:231`, `:238`; `stream_inspector.py:1528`; `inspector_evidence.py` | `win._set_unit_system("Imperial (US)")` y abrir K-101 y S-1 |
| UI4-21 | Archivo y barra superior; ambos | Al abrir un archivo tras resolver queda el chip del diagrama anterior («convergido con warnings»). Al cargar un ejemplo después, el título sigue siendo el del archivo («mio.json · abierto»); un ejemplo cargado se llama «Diagrama de proceso» | Título y estado del diagrama visible | `flowsheet_qt.py:7025`, `:7075` | Resolver `talara`, abrir un `.json`, cargar `hda` |
| UI4-22 | Diagrama T-Q de E-101 y otros; ambos | «Faltan temperaturas de un lado… materializar las corrientes auxiliares (Ctrl+U)» cuando las cuatro corrientes ya están y se ven arriba | Dibujarlo, o decir el motivo real | `inspector_evidence.py:2928` | Igual que UI4-13; captura `ui4_03` |
| UI4-23 | Inspectores, teclado; ambos | Las secciones no reciben foco: Tab pasa de los campos a Cancelar y Guardar. B4 resolvió solo el encabezado de `RigorousBlock` | Secciones alcanzables con Tab y activables con Enter | `block_inspector.py:843` | `abrir("E-101")` y recorrer con Tab; o leer `focusPolicy()` de los ítems |
| UI4-24 | Contraste de tokens; ambos | `ink_soft`, usado en ayudas y rótulos: 3,39:1 claro y 3,07:1 oscuro sobre `bg_elev`. `ink_ghost`, usado en avisos vacíos y placeholders: 2,10 y 1,77. `amber` sobre `amber_bg` en claro (chip del solver): 2,80. Blanco sobre `accent` en oscuro («Guardar cambios», etiqueta central): 2,11 | ≥ 4,5:1 en texto que informa | `tokens.py`; `block_inspector.py:1155` y `:2519`; `stream_inspector.py:773` | Fórmula WCAG sobre `tokens.TOK`. `Resolver` en oscuro ya usa texto oscuro y no está afectado |
| UI4-25 | Lienzo, encuadre; ambos | «Ajustar» solo mira bloques: tras cargar quedan fuera 3 corrientes en `methanol`, 1 en `talara` y 1 en el lazo | Encuadrar también corrientes | `flowsheet_qt.py:5944` | Cargar `methanol` a 1400 × 820 y comparar con `sceneBoundingRect()` de las corrientes |

## 5. Bajas

| ID | Pantalla y tema | Qué pasa | Dónde (probable) y reproducción |
|---|---|---|---|
| UI4-26 | Ventana, oscuro con sistema claro | Franja blanca de unos 8 px bajo la barra superior y esquina blanca entre las barras de desplazamiento | `flowsheet_qt.py:6017`; `ui4_07` |
| UI4-27 | Lienzo, oscuro | Los rótulos SUP/RET de los cabezales de servicio conservan fondo claro | Glifo de `Utility header`; `ui4_07` |
| UI4-28 | Informe, Economía, inspectores; ambos | Líneas y parches de fondo tras los textos porque el estilo del contenedor baja a sus hijos: subrayados bajo el titular del informe, celdas de unidad y diagrama T-Q | `solver_report.py` (`_build_dialog`); `ui4_03`, `ui4_05`, `ui4_06` |
| UI4-29 | Inspector de bloques de vapor; ambos | El chip de tipo dice «BLOCK» para trampa, desaireador, PRV, desobrecalentador, PSV y mirilla (B7 corrigió solo turbina y compresor); las etiquetas PRV-101, DSH-101 y PSV-101 se cortan en el cuadro central de 56 px | `block_inspector.py:191`, `:808`; `abrir("ST-107")` |
| UI4-30 | Textos; ambos | Inglés mezclado: «convergido con warnings», «read-only», «Heat integration», Auto-size entero («Old», «New», «in range», «clamped»), «two_phase» en la mirilla. Nombres internos: «steam_LP = 20.0 tm/u», «Editá econ_defaults.py», «supuesto_A3.1_curva_valvula_alivio». Tildes: «SIN CATALOGO COMERCIAL», «tamano», «diseno», «masicos», «cinetica», «Duracion». «Ver 1 corrientes» para avisos que no son corrientes | `editor_chrome.py:1028`; `flowsheet_qt.py:7809`; `equipment_sizing.py:1037`; `flowsheet_consistency_audit.py:1073`; `solver_report.py:484` |
| UI4-31 | Números; ambos | Coma y punto conviven: «14,000 t/a» y «14 000 tm/año» para la misma corriente; «51,45» en Modo especial y «51,5» en Diagnóstico de la trampa | `stream_inspector.py:1528`; `steam_trap.py:89`, `:107` |
| UI4-32 | Tabla de corrientes, ventana de 1280 y baja; ambos | Destino cortado («R-101.alimenta…»); con poca altura el control de zoom queda sobre la paleta | `streams_table.py`; `editor_chrome.py:1756` |

En bajas, lo esperado es lo contrario de lo descrito: seguir el tema, español
completo, un solo formato numérico y texto entero.

## 6. Ya registrado que sigue vivo

- **Cuerpo claro del informe del solver en tema oscuro** (ROADMAP D3.4). Se
  reproduce con sistema claro. Con paleta oscura del sistema el cuerpo sale
  oscuro, y con app clara y sistema oscuro sale oscuro bajo tarjetas blancas:
  es la misma dependencia de UI4-10 y UI4-11.
- **Hueco vertical de la bienvenida** (AUDITORIA_UI_3): sin cambios.

## 7. Lo que se revisó y está bien

- Inspectores de vapor (trampa, flash, desaireador, PRV, desobrecalentador,
  PSV): el Diagnóstico concuerda con las corrientes mostradas.
- Etiquetas del lienzo sin recortes en `methanol` a 1400 y el lazo a 1280.
- Bienvenida sin recortes. Validar DOF de `talara`: 86/86.
- El inspector de corriente se abre bien en oscuro y conserva lo escrito al
  cambiar de sección.
- La simulación del tanque transitorio con el caso por omisión termina
  («Completado · t = 3600 s») y dibuja sus curvas sin recortes.

## 8. No confirmado

- **Paleta que se desplaza (UI4-09)** en Windows o con composición real: el
  mecanismo es de Qt, pero solo se vio en offscreen.
- **S-condensado E-107** figura LIQ a 184,1 °C y 10,5 bar mientras la trampa
  muestra T_sat 182,1 °C. Puede ser del ejemplo o del motor, no de la
  interfaz; no se investigó.
- **DOF de corriente** «0 specs · 4 libre(s)» en ámbar con el sistema resuelto.
  Puede ser intencional (cuenta especificaciones de esa corriente), aunque se
  lee como algo pendiente.

## 9. No recorrido

- Arrastre real con ratón, menús desplegados y atajos, salvo Tab, deshacer y
  rehacer.
- Exportaciones (PDF, SVG, PNG, Excel, fichas) y «Registrar revisión».
- Instrumentación, calibración y comparación con mediciones de los transitorios;
  Red transitoria solo se abrió, no se simuló.
- Contenido de las plantillas (`templates.py`) y resultado de Monte Carlo.
- Burbujas de corriente e intercambiador: solo se miró una vez que se dibujen.
- Densidades compacta y amplia, y acentos distintos de Teal.
- PRV, desobrecalentador, desaireador, mirilla y economizador en tema oscuro.
- Lectores de pantalla, Windows, escalas fraccionarias y varios monitores.

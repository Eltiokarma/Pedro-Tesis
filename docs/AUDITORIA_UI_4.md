# Auditoría UI 4: recorrido de la interfaz

Fecha: 2026-12-25 · código revisado: `main` en `f47d5c8`.
Este documento une dos auditorías hechas en paralelo sobre `eda2553`: la del
PR #207 (32 hallazgos) y la del PR #204 (32 hallazgos). Las dos usaban los mismos
números para fallas distintas, así que aquí la numeración es nueva, U4-01 a
U4-46. La sección 8 dice adónde fue cada hallazgo original. Solo se registra: no
se corrigió código.

## 1. Resultado

Los 64 hallazgos originales quedan en 46: 7 de gravedad crítica, 11 alta,
17 media y 11 baja. Cada uno se volvió a correr contra el `main` actual y los
**46 siguen vigentes** en `main`; ninguno se corrigió entre `eda2553` y `f47d5c8`. En ese tramo
los inspectores, el lienzo, Economía, los tokens y la tabla de corrientes no
cambiaron, salvo una línea de color de corrientes en `flowsheet_qt.py` y textos del
evaporador, el desaireador y la purga en `inspector_evidence.py`. Sí cambiaron el
diálogo de red transitoria, `equipment_sizing.py`, la auditoría de consistencia, el
solver y los ejemplos, y por eso algunas cifras son otras. Unas pocas cifras
parciales no se reprodujeron: están en la sección 6.

Mientras se escribía este documento, `main` avanzó a `cf2b905`. De los archivos
citados solo cambió `dynamic_tank_dialog.py`; U4-14 y U4-27 se repitieron allí y dan
lo mismo.

Lo más urgente es la edición: hay siete caminos por los que se pierde trabajo, se
guarda un valor distinto del escrito o no se puede hacer la tarea. Después, la
pantalla contradice al motor (U4-08, U4-09 y U4-17). La mayor parte del tema oscuro
tiene una sola causa: el programa no define la paleta de Qt y hereda la del
sistema (U4-13, U4-14 y U4-36).

### Arreglos con PR abierto

Las siete críticas ya tienen un PR abierto cada una. Se midieron el 2026-12-25 corriendo
el fragmento del hallazgo con cada PR encima de `main` (`cf2b905`). Ese día
ninguno estaba mergeado; #236 entró a `main` después. No se midieron todos juntos.

| Hallazgo | PR | Resultado del fragmento |
|---|---|---|
| U4-01 | #237 | Corregido: Ctrl+Z conserva los 13 bloques y rehacer devuelve `n = 3` |
| U4-02 | #236 | Corregida la coma: `1,5` da 1,5, `1.234,5` da 1234,5 y `80,5` da 80,5. `S = -50` todavía se acepta |
| U4-03 | #242 | Corregido en la primera corriente probada: guardada sin tocar, sigue en su puerto y en `ok`. El fragmento se corta después, porque el guardado sin cambios ya no deja un paso que deshacer y el Ctrl+Z deshace la carga del ejemplo |
| U4-04 | #241 | Corregido: la alimentación acepta el cambio de 25 a 40 °C. #242 da lo mismo |
| U4-05 | #240 | El inspector ya ofrece el campo de caudal (`mass_flow`) |
| U4-06 | #238 | Corregido: `n = 3` se conserva al cambiar de sección y al abrir otro equipo |
| U4-07 | #239 | Corregido: abrir y cerrar preguntan antes de perder cambios |

U4-20 y U4-31 no cambian con ninguno de los siete. Los otros 37 no se corrieron con
esos PR.

### Criterio de gravedad

| Gravedad | Cuándo |
|---|---|
| Crítica | Se pierde trabajo o se guarda un dato distinto del escrito, sin aviso; o la tarea principal no se puede hacer |
| Alta | La pantalla contradice al modelo, o una parte necesaria queda ilegible o inaccesible |
| Media | Se puede trabajar, pero con información cortada, engañosa en lo secundario o con pasos de más |
| Baja | Terminación, rótulos y consistencia |

Es la escala de #204. Se eligió porque separa la pérdida de datos del resto; la de
#207 tenía tres niveles (alta, media y baja) y ponía ambas cosas en «alta». Donde las
gravedades difieren, el hallazgo explica la elección. Dentro de cada nivel van
primero los que alteran datos y los que afectan a más pantallas.

## 2. Método y arnés

Se abrió el editor real (`FlowsheetMainWindow`) con Qt sin pantalla
(`offscreen`), a 96 ppp, en una pantalla simulada de 1920×1080 y con una ventana de
1400×820 si no se dice otra cosa. El contraste usa la fórmula de WCAG sobre los
píxeles dibujados: el color más frecuente es el fondo, y el más alejado que aparece
al menos tres veces, el texto. Los criterios WCAG se citan de memoria.

En `offscreen` la paleta del sistema es siempre clara (la oscura se simula con una
`QPalette`) y no hay gestor de ventanas que limite el tamaño.

Todos los fragmentos se pegan después de este arnés (solos o uno tras otro), desde
la raíz del repositorio. No escriben en el repositorio ni tocan las preferencias.
Con la variable `CENSO=1`, U4-08, U4-11, U4-12 y U4-40 recorren los 66 ejemplos; sin
ella usan una muestra. En las salidas, las líneas de más de 260 caracteres se
cortan con «…».

```python
import collections, json, os, sys, tempfile, warnings
warnings.filterwarnings("ignore")
TMP = tempfile.mkdtemp()                     # nada se escribe en el repositorio
json.dump({"screens": [{"name": "s", "x": 0, "y": 0, "width": 1920,
          "height": 1080, "logicalDpi": 96, "dpr": 1}]}, open(TMP + "/p.json", "w"))
os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={TMP}/p.json"
os.environ.update(HOME=TMP, MPLBACKEND="Agg", QT_LOGGING_RULES="*=false")
sys.path.insert(0, os.getcwd())
from PySide6 import QtCore, QtGui, QtWidgets as QW
from PySide6.QtCore import Qt
app = QW.QApplication.instance() or QW.QApplication([])
PALETA = QtGui.QPalette(app.palette())       # sistema claro: la de offscreen
import pfd_fonts; pfd_fonts.load_all()
import tokens, flowsheet_qt as fq, flowsheet_solver as fsolv
import block_inspector                       # como la app: antes de aplicar el tema
import examples_registry as reg, flowsheet_units as funits
EJEMPLOS = [e["clave"] for e in reg.list_examples()]
avisos, dialogos = [], []                    # mensajes y diálogos que se abrieron
def _exec(self, *a):
    self.show(); pump(); dialogos.append(self); return 1
QW.QDialog.exec = QW.QMessageBox.exec = _exec
for k in ("information", "warning", "critical", "question"):
    setattr(QW.QMessageBox, k, staticmethod(
        lambda *a, **kw: (avisos.append(a[1:3]), QW.QMessageBox.Yes)[1]))
def pump(n=8):
    for _ in range(n): app.processEvents()
def tema(t, sistema="claro"):                # tema de la app y del sistema
    app.setPalette(PALETA if sistema == "claro" else
                   QtGui.QPalette(QtGui.QColor("#2d2d2d"), QtGui.QColor("#202020")))
    tokens.apply_preferences(theme=t); tokens._PrefsBus.emit(); pump()
def nueva(t="light", ancho=1400, alto=820, ejemplo=None, resolver=True, sistema="claro"):
    global win
    pump()
    for w in app.topLevelWidgets(): w.hide(); w.deleteLater()
    app.sendPostedEvents(None, QtCore.QEvent.DeferredDelete); pump()
    avisos.clear(); dialogos.clear(); funits.set_system("Modelo (tm/año)")
    tema(t, sistema)
    win = fq.FlowsheetMainWindow(); win.resize(ancho, alto); win.show(); pump()
    if ejemplo:
        win.action_load_example(ejemplo); pump()
        if resolver: win.action_solve(); pump()
    return win
blk = lambda n: next(b for b in win.fs.blocks.values() if b.name == n)
st = lambda n: next(s for s in win.fs.streams.values() if s.name == n)
def abrir(n, seccion=None):                  # inspector de equipo
    win.edit_block(blk(n)); p = win._inspector_dock.panel
    if seccion: p._switch_section(seccion)
    pump(); return p
def corriente(n, seccion=None):              # inspector de corriente
    win.edit_stream(st(n)); p = win._stream_inspector_dock.panel
    if seccion: p._sidebar._on_click(seccion)
    pump(); return p
def campo(p, k, v): p._fields[k]._input.setText(v)
def cabe(i):                                 # ancho útil de un QLineEdit
    o = QW.QStyleOptionFrame(); i.initStyleOption(o)
    return i.style().subElementRect(QW.QStyle.SE_LineEditContents, o, i).width() - 4
def textos(w, clase=QW.QLabel): return [x.text() for x in w.findChildren(clase) if x.isVisible()]
def razon(a, b):                             # contraste WCAG entre dos colores
    def lum(c):
        c = QtGui.QColor(c).getRgbF()[:3]
        c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
        return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
    x, y = sorted((lum(a), lum(b))); return round((y + .05) / (x + .05), 2)
def contraste(w, borde=0):                   # texto y fondo realmente dibujados
    q = w.parentWidget()
    while q:                                 # traerlo a la vista si hay desplazamiento
        if isinstance(q, QW.QScrollArea): q.ensureWidgetVisible(w)
        q = q.parentWidget()
    pump(); o = w.mapTo(w.window(), QtCore.QPoint(0, 0))
    r = w.visibleRegion().boundingRect().adjusted(borde, borde, -borde, -borde)
    if r.isEmpty(): return 99.0, "", "(no visible)"
    im = w.window().grab(r.translated(o)).toImage()
    c = collections.Counter(im.pixelColor(x, y).name()
                            for x in range(im.width()) for y in range(im.height()))
    fondo = c.most_common(1)[0][0]
    tinta = max((k for k, n in c.items() if n >= 3), key=lambda k: razon(k, fondo))
    return razon(tinta, fondo), tinta, fondo
```

## 3. Tabla resumen

| ID | Gravedad | Hallazgo | Origen | Estado en `main` |
|---|---|---|---|---|
| U4-01 | crítica | Guardar un equipo no se puede deshacer, y Ctrl+Z borra el diagrama | #204 UI4-03 | vigente |
| U4-02 | crítica | La coma decimal multiplica el valor en silencio | #204 UI4-02 | vigente |
| U4-03 | crítica | Guardar una corriente sin tocarla le cambia los puertos | #207 UI4-02 | vigente |
| U4-04 | crítica | No se puede editar ninguna alimentación ni producto de los ejemplos | #207 UI4-01 | vigente |
| U4-05 | crítica | No se puede declarar el caudal de una corriente | #204 UI4-01 | vigente |
| U4-06 | crítica | Cambiar de sección o de equipo descarta lo escrito | #204 UI4-04 | vigente |
| U4-07 | crítica | Cerrar la ventana o abrir un archivo pierde los cambios sin preguntar | #204 UI4-05 | vigente |
| U4-08 | alta | Resolver en la ventana empeora el estado de ejemplos que el motor da por buenos | #204 UI4-06 | vigente |
| U4-09 | alta | Intercambiadores que transfieren calor figuran como «no activos» | #204 UI4-07 | vigente |
| U4-10 | alta | Los campos numéricos se recortan y se leen como otro número | #207 UI4-05, #204 UI4-08 | vigente |
| U4-11 | alta | La paleta y el control de zoom se van con el lienzo | #207 UI4-03, #204 UI4-09 | vigente |
| U4-12 | alta | En los ejemplos grandes el zoom no responde después de «Ajustar» | #207 UI4-04, #204 UI4-14 | vigente |
| U4-13 | alta | Parámetros, Monte Carlo y la barra de estado son ilegibles si el tema no coincide con el del sistema | #207 UI4-06, #207 UI4-10, #204 UI4-10 | vigente |
| U4-14 | alta | Los diálogos nativos mezclan la paleta del sistema con la de la app | #207 UI4-12, #204 UI4-11 | vigente |
| U4-15 | alta | La tabla de corrientes queda mitad clara y mitad oscura al cambiar de tema | #207 UI4-07 | vigente |
| U4-16 | alta | Cambiar de tema con el inspector abierto lo deja a medias | #204 UI4-12 | vigente |
| U4-17 | alta | Cruce térmico imposible con todo en verde | #204 UI4-13 | vigente |
| U4-18 | alta | Las secciones de los inspectores y los equipos no se alcanzan con el teclado | #207 UI4-08, #204 UI4-23 | vigente |
| U4-19 | media | «P de operación 1.00 bar spec» en equipos que trabajan a otra presión | #204 UI4-15 | vigente |
| U4-20 | media | «Cancelar» en una corriente deja todo el diagrama como desactualizado | #204 UI4-16 | vigente |
| U4-21 | media | El título y el estado de la barra superior no son los del diagrama visible | #207 UI4-26, #204 UI4-21 | vigente |
| U4-22 | media | El diagrama T-Q dice que faltan temperaturas que están a la vista | #204 UI4-22 | vigente |
| U4-23 | media | El inspector de equipo necesita desplazamiento horizontal a su ancho inicial | #207 UI4-13, #204 UI4-17 | vigente |
| U4-24 | media | El inspector de corriente ocupa más de la mitad de la ventana | #207 UI4-14 | vigente |
| U4-25 | media | Con los dos inspectores abiertos la ventana no cabe en la pantalla | #207 UI4-15, #204 UI4-18 | vigente |
| U4-26 | media | A 1280×720 la paleta no cabe y el zoom la tapa | #207 UI4-16 | vigente |
| U4-27 | media | Tres diálogos nacen más altos que una pantalla de 720 px | #207 UI4-17 | vigente |
| U4-28 | media | El aviso de grados de libertad se corta | #207 UI4-18 | vigente |
| U4-29 | media | La cabecera de Economía recorta sus textos, y el panel tiene rótulos que confunden | #207 UI4-19, #204 UI4-19 | vigente |
| U4-30 | media | Los colores secundarios no llegan al contraste mínimo | #207 UI4-20, #204 UI4-24 | vigente |
| U4-31 | media | El foco no se ve en los botones | #207 UI4-09 | vigente |
| U4-32 | media | Varias vistas ignoran el sistema de unidades elegido | #207 UI4-24, #204 UI4-20 | vigente |
| U4-33 | media | El perfil económico muestra precios con una unidad equivocada | #207 UI4-21 | vigente |
| U4-34 | media | La sección Reactividad corta nombres y no sigue el tema | #207 UI4-23 | vigente |
| U4-35 | media | «Ajustar» solo encuadra equipos y deja corrientes fuera | #204 UI4-25 | vigente |
| U4-36 | baja | Franja blanca entre la barra superior y el lienzo en oscuro | #207 UI4-11, #204 UI4-26 | vigente |
| U4-37 | baja | El tipo de muchos equipos sale como «BLOCK» | #207 UI4-22, #204 UI4-29 | vigente |
| U4-38 | baja | Quedan textos en inglés, internos o sin tilde | #207 UI4-25, #204 UI4-30 | vigente |
| U4-39 | baja | La misma cantidad se escribe con formatos distintos | #204 UI4-31 | vigente |
| U4-40 | baja | Las etiquetas no se leen al ajustar los ejemplos grandes | #207 UI4-27 | vigente |
| U4-41 | baja | Hay parches de fondo y piezas que no siguen el tema | #207 UI4-28, #204 UI4-27, #204 UI4-28 | vigente |
| U4-42 | baja | La tabla de corrientes corta el origen y el destino | #204 UI4-32 | vigente |
| U4-43 | baja | El combo «Tipo» de la trampa no tiene el estilo del resto | #207 UI4-29 | vigente |
| U4-44 | baja | Varios controles miden menos de 24 px | #207 UI4-30 | vigente |
| U4-45 | baja | Los botones de solo icono no tienen nombre accesible | #207 UI4-31 | vigente |
| U4-46 | baja | Textos tenues en la bienvenida | #207 UI4-32 | vigente |

## 4. Hallazgos

### Gravedad crítica

#### U4-01 · Guardar un equipo no se puede deshacer, y Ctrl+Z borra el diagrama

- **Gravedad:** crítica. #204 UI4-03: crítica.
- **Dónde:** Inspector de equipo · `flowsheet_qt.py:8225-8240` (`edit_block._on_save`)
- **Qué pasa:** La copia «antes» se toma cuando el panel ya modificó el equipo. Antes y después salen iguales y no se apila ningún paso. Ctrl+Z deshace entonces la acción anterior, que suele ser «Cargar ejemplo», y el lienzo queda vacío. Rehacer devuelve el ejemplo sin la edición.
- **Debería:** Cada guardado es un paso de deshacer.
- **Sugerencia:** Tomar la copia al abrir el inspector, como ya hace `edit_stream` (`flowsheet_qt.py:8266`).
- **Estado:** vigente.

```python
nueva(ejemplo="methanol")
p = abrir("E-101", "identidad"); antes = win.undo_stack.count()
campo(p, "n", "3"); p._do_save()
print("n =", blk("E-101").n, "· pila", antes, "→", win.undo_stack.count())
win.undo_stack.undo(); print("tras Ctrl+Z:", len(win.fs.blocks), "bloques")
win.undo_stack.redo(); print("tras rehacer: n =", blk("E-101").n)
```

Salida obtenida:

```text
n = 3 · pila 1 → 1
tras Ctrl+Z: 0 bloques
tras rehacer: n = 1
```

#### U4-02 · La coma decimal multiplica el valor en silencio

- **Gravedad:** crítica. #204 UI4-02: crítica.
- **Dónde:** Inspectores de equipo y de corriente · `block_inspector.py:3979-3987`, `stream_inspector.py:1946-1949`
- **Qué pasa:** El lector de números borra las comas antes de convertir. Un «1,5» se guarda como 15 y «80,5 °C» como 805 °C. «abc» se descarta sin mensaje y una S negativa se acepta. La composición sí entiende la coma (`stream_inspector.py:1904`).
- **Debería:** La coma vale como decimal en todos los campos, y el campo marca lo que no se entiende o no es físico.
- **Sugerencia:** Un solo lector de números para los dos inspectores, con validación por campo.
- **Estado:** vigente.

```python
nueva(ejemplo="methanol")
for v in ("1,5", "1.234,5", "abc", "-50"):
    p = abrir("E-101", "identidad"); campo(p, "S", v); p._do_save()
    print("S", repr(v), "→", blk("E-101").S)
p = corriente("S-2", "termo"); campo(p, "temperature", "80,5"); p._save_btn.click()
print("T '80,5' →", st("S-2").temperature, "· avisos:", avisos)
```

Salida obtenida:

```text
S '1,5' → 15.0
S '1.234,5' → 1.2345
S 'abc' → 1.2345
S '-50' → -50.0
T '80,5' → 805.0 · avisos: []
```

#### U4-03 · Guardar una corriente sin tocarla le cambia los puertos

- **Gravedad:** crítica. #207 UI4-02: alta. #207 no tenía nivel crítico; se guarda un dato distinto sin aviso, así que sube.
- **Dónde:** Inspector de corriente, Identidad · `stream_inspector.py:941-970` y `:1836-1838`
- **Qué pasa:** Si el puerto actual no está en la lista del equipo, el combo deja elegido el primero y al guardar ese valor se escribe en el modelo. La cabecera del mismo panel sigue mostrando el puerto verdadero. En `chloralkali_hcl` la planta pasa de «ok» a «error» y la corriente de 209 tm/año a 0. #207 sondeó otros 12 ejemplos y en ellos el estado y los resultados no cambiaron; ese sondeo no se repitió.
- **Debería:** Guardar sin tocar no cambia nada.
- **Sugerencia:** Agregar al combo el puerto actual aunque no esté en la lista, y escribir el campo solo si el usuario lo cambió.
- **Captura:** [`ui4_03_puerto_inspector.png`](capturas/ui4_03_puerto_inspector.png), [`ui4_03_puerto_informe.png`](capturas/ui4_03_puerto_informe.png)
- **Estado:** vigente.

```python
import equipment_ports as ep
n = 0; ejemplos = set()
for e in EJEMPLOS:
    f = reg.load_example(e)
    for s in f.streams.values():
        for lado, puerto in ((s.src, s.src_port), (s.dst, s.dst_port)):
            if s.src not in f.blocks or s.dst not in f.blocks: continue    # esas las bloquea U4-04
            b = f.blocks[lado]; lista = list(ep.get_ports(b.eq_type))
            if lista and (puerto or "") not in lista:
                n += 1; ejemplos.add(e); break
print(n, "corrientes con puerto fuera de lista en", len(ejemplos), "ejemplos")
for nombre in ("S-Cl2-rxn", "S-H2-rxn"):
    nueva(ejemplo="chloralkali_hcl"); s = st(nombre)
    print(nombre, win._last_overall_status, s.src_port, "→", s.dst_port, round(s.mass_flow))
    corriente(nombre)._save_btn.click(); win.action_solve(); s = st(nombre)
    print("  guardada sin tocar:", win._last_overall_status, s.src_port, "→", s.dst_port, round(s.mass_flow))
    win.undo_stack.undo(); win.action_solve(); print("  deshacer:", win._last_overall_status, st(nombre).src_port)
```

Salida obtenida:

```text
238 corrientes con puerto fuera de lista en 48 ejemplos
S-Cl2-rxn ok chlorine_burner → entrada 209
  guardada sin tocar: error alimentacion → alimentacion 0
  deshacer: ok chlorine_burner
S-H2-rxn ok hydrogen_burner → entrada 7
  guardada sin tocar: error alimentacion → alimentacion 0
  deshacer: ok hydrogen_burner
```

#### U4-04 · No se puede editar ninguna alimentación ni producto de los ejemplos

- **Gravedad:** crítica. #207 UI4-01: alta. #207 no tenía nivel crítico; la tarea principal no se puede hacer, así que sube.
- **Dónde:** Inspector de corriente, «Guardar cambios» · `flowsheet_qt.py:8268-8282`
- **Qué pasa:** Los ejemplos guardan el extremo libre como `0` y el guardado solo reconoce `-1`. Valida la conexión contra un bloque inexistente, muestra «Conexión inválida: Bloque no existe» y revierte la edición completa: temperatura, presión, composición y precio. El conteo se hace sobre los JSON; el fallo se ejecutó con `S-feed`, y #207 lo ejecutó también con `S-NaOH-32` de `chloralkali_hcl`. En eda2553 eran 245 de 785 corrientes; los ejemplos cambiaron después.
- **Debería:** Cero corrientes bloqueadas.
- **Sugerencia:** Tratar como extremo libre todo `src` o `dst` que no esté en `fs.blocks`, y agregar una prueba que edite una alimentación de un ejemplo.
- **Estado:** vigente.

```python
c = collections.Counter(); total = 0
for e in EJEMPLOS:
    f = reg.load_example(e)
    for s in f.streams.values():
        total += 1
        if (s.src not in f.blocks and s.src != -1) or (s.dst not in f.blocks and s.dst != -1):
            c[s.role] += 1
print(sum(c.values()), "de", total, dict(c))
nueva(ejemplo="methanol")
for nombre, T in (("S-feed", "40"), ("S-2", "240")):
    antes = st(nombre).temperature; avisos.clear()
    p = corriente(nombre, "termo"); campo(p, "temperature", T); p._save_btn.click()
    print(nombre, antes, "→", st(nombre).temperature, avisos)
```

Salida obtenida:

```text
249 de 800 {'feed': 96, 'product': 96, 'waste': 55, 'utility': 2}
S-feed 25.0 → 25.0 [('Conexión inválida', 'Bloque no existe\n\nLa edición se revierte.')]
S-2 230 → 240.0 []
```

#### U4-05 · No se puede declarar el caudal de una corriente

- **Gravedad:** crítica. #204 UI4-01: crítica.
- **Dónde:** Inspector y tabla de corrientes · `stream_inspector.py:16` (el encabezado lo anuncia), `flowsheet_qt.py:8420` y `:8917`
- **Qué pasa:** Toda corriente nueva nace con `mass_flow = 0.0` y ningún control lo cambia: el inspector no tiene ese campo y la tabla es de solo lectura. Un tanque unido a una bomba termina en «Flujos sin resolver», con la pista de que «probablemente faltan specs».
- **Debería:** Hay un campo de caudal con spec/auto y el informe enlaza a él.
- **Sugerencia:** Agregar el campo en Termodinámica, atado a `mass_flow_locked`.
- **Estado:** vigente.

```python
nueva()
win._add_block_of_type("Storage tank — cone roof", x=100, y=200)
win._add_block_of_type("Pump — centrifugal", x=400, y=200)
win._add_stream(*list(win.fs.blocks)); s = list(win.fs.streams.values())[-1]
claves = set()
for k in ("identidad", "termo", "composicion", "hidraulica", "propiedades", "geometria"):
    p = corriente(s.name, k); claves |= set(p._fields)
print("caudal", s.mass_flow, "· campos:", sorted(claves))
win.action_solve()
print(win._last_overall_status, [t for t in textos(dialogos[-1]) if "sin resolver" in t or "faltan specs" in t])
```

Salida obtenida:

```text
caudal 0.0 · campos: ['cp', 'delta_h_vap_override', 'display_number', 'pipe_K_local', 'pipe_diameter_mm', 'pipe_length_m', 'pipe_roughness_mm', 'pressure_bar', 'target_temperature', 'temperature']
error ['Flujos sin resolver  (1)', 'El solver no pudo deducir estos flujos: probablemente faltan specs o el lazo tiene grados de libertad de más.']
```

#### U4-06 · Cambiar de sección o de equipo descarta lo escrito

- **Gravedad:** crítica. #204 UI4-04: crítica.
- **Dónde:** Inspector de equipo · `block_inspector.py:1341-1351` (`_build_section_content`)
- **Qué pasa:** Escribir en Identidad, pasar a Termodinámica y pulsar «Guardar cambios» deja el valor viejo. Abrir otro equipo también descarta sin avisar. El inspector de corriente sí conserva lo escrito.
- **Debería:** Lo pendiente se conserva entre secciones y hay aviso al cambiar de equipo.
- **Sugerencia:** Copiar el mecanismo `_stash_current_section` del inspector de corriente.
- **Estado:** vigente.

```python
nueva(ejemplo="methanol")
p = abrir("E-101", "identidad"); campo(p, "n", "3")
p._switch_section("termo"); p._do_save(); print("cambiar de sección y guardar: n =", blk("E-101").n)
p = abrir("E-101", "identidad"); campo(p, "n", "3"); avisos.clear()
abrir("K-101"); print("abrir otro equipo: n =", blk("E-101").n, "· avisos", avisos)
p = corriente("S-2", "identidad"); campo(p, "display_number", "7")
p._sidebar._on_click("termo"); p._save_btn.click()
print("control, inspector de corriente:", st("S-2").display_number)
```

Salida obtenida:

```text
cambiar de sección y guardar: n = 1
abrir otro equipo: n = 1 · avisos []
control, inspector de corriente: 7
```

#### U4-07 · Cerrar la ventana o abrir un archivo pierde los cambios sin preguntar

- **Gravedad:** crítica. #204 UI4-05: crítica.
- **Dónde:** Menú Archivo y cierre · `flowsheet_qt.py:6168` (`closeEvent`), `:7028` (`action_open`), `:7051` (`action_save`)
- **Qué pasa:** Con cambios sin guardar, ni cerrar ni «Abrir» preguntan; «Nuevo» y «Cargar ejemplo» sí. «Guardar» pide la ruta cada vez.
- **Debería:** Se pregunta guardar, descartar o cancelar, y se guarda sobre el archivo abierto.
- **Sugerencia:** Recordar la ruta y usar el estado limpio de la pila de deshacer (depende de U4-01).
- **Estado:** vigente.

```python
nueva(ejemplo="methanol")
p = abrir("E-101", "identidad"); campo(p, "n", "3"); p._do_save()
ruta = TMP + "/mio.json"; pedidas = []
QW.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (pedidas.append("guardar"), (ruta, ""))[1])
QW.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (ruta, ""))
win.action_save(); win.action_save(); print("rutas pedidas en dos guardados:", len(pedidas))
abrir("E-101", "identidad"); campo(p, "n", "4"); p._do_save()
avisos.clear(); win.action_open(); print("Abrir con cambios:", avisos, "· n =", blk("E-101").n)
p = abrir("E-101", "identidad"); campo(p, "n", "5"); p._do_save()
avisos.clear(); print("cerrar:", win.close(), avisos)
win.show(); win.action_new(); print("control, Nuevo:", avisos)
```

Salida obtenida:

```text
rutas pedidas en dos guardados: 2
Abrir con cambios: [] · n = 3
cerrar: True []
control, Nuevo: [('Nuevo diagrama', '¿Descartar el diagrama actual y empezar vacío?')]
```

### Gravedad alta

#### U4-08 · Resolver en la ventana empeora el estado de ejemplos que el motor da por buenos

- **Gravedad:** alta. #204 UI4-06: alta.
- **Dónde:** Resolver e informe · `flowsheet_qt.py:6527` (`_ensure_hx_auxiliaries`), `:7634` (`action_solve`); `equipment_auxiliaries.py:290`
- **Qué pasa:** Al cargar un ejemplo la ventana le agrega circuitos de servicio que el JSON no trae. Con los 66 ejemplos: 29 siguen «ok», 14 ya eran «warning», **19 pasan de «ok» a «warning»**, 3 de «ok» a «error» (`quimpac`, `bread`, `air_sep`) y 1 de «warning» a «error» (`leche_gloria`: quedan sin resolver U-aux-16, 17 y 18). En eda2553 eran 33 «ok», 7 «warning», 22 de «ok» a «warning» y 4 de «ok» a «error». Muchos avisos nuevos son `[pressure_source] HDR-shell … P sube 6.01→115.71 bar`, sobre equipos que el usuario no dibujó. En `methanol` el chip dice «convergido con warnings» con todos los equipos en «ok».
- **Debería:** Un ejemplo correcto da el mismo estado en la ventana, o el informe explica que el aviso es del circuito auxiliar.
- **Sugerencia:** Separar en el informe los avisos de los auxiliares, y revisar el caudal de servicio de los cuatro ejemplos en error.
- **Captura:** [`ui4_08_leche_gloria_error.png`](capturas/ui4_08_leche_gloria_error.png)
- **Estado:** vigente.

```python
# CENSO=1 recorre los 66 ejemplos (unos 100 s); sin eso, una muestra
MUESTRA = ["quimpac", "bread", "leche_gloria", "air_sep", "methanol", "steam_turbine"]
lista = EJEMPLOS if os.environ.get("CENSO") else MUESTRA
cambios = collections.Counter(); peores = []
nueva()
for e in lista:
    motor = fsolv.solve(reg.load_example(e)).overall_status
    win.action_load_example(e); win.action_solve(); v = win._last_overall_status
    cambios[motor + "→" + v] += 1
    if v != motor: peores.append(f"{e}: {motor}→{v}")
    for d in dialogos: d.hide(); d.deleteLater()
    dialogos.clear()
print(dict(cambios)); print(peores)
win.action_load_example("leche_gloria"); win.action_solve()
print([t for t in textos(dialogos[-1]) if "U-aux" in t or "HDR-shell" in t][:4])
win.action_load_example("methanol"); win.action_solve()
print("methanol:", win._last_overall_status, {b.model.name: b._status for b in win.scene.block_items.values() if b._status != "ok"})
```

Salida obtenida:

```text
{'ok→error': 3, 'warning→error': 1, 'ok→warning': 1, 'ok→ok': 1}
['quimpac: ok→error', 'bread: ok→error', 'leche_gloria: warning→error', 'air_sep: ok→error', 'methanol: ok→warning']
['·  U-aux-16', '·  U-aux-17', '·  U-aux-18', '·  [pressure_source] HDR-shell (Utility header): P sube 6.01→115.71 bar (+109.70) sin ser rotativo ni columna — presión CREADA sin dispositivo. Mover el salto a la bomba/compresor/soplador del tren (P_op_bar o de…
methanol: warning {}
```

#### U4-09 · Intercambiadores que transfieren calor figuran como «no activos»

- **Gravedad:** alta. #204 UI4-07: alta.
- **Dónde:** Inspector de intercambiador, Termodinámica · `hx_inspector.py:163` (`hx_empty_state`), texto en `:419`
- **Qué pasa:** En `lazo_vapor_lacteo`, E-101, E-102, E-104, E-107 y E-108 dicen «Este intercambiador no está activo. El duty es 0 kW». En E-108 la misma pantalla muestra gases de 230 a 150 °C y agua de 105,1 a 126,3 °C. La función decide por `block.duty == 0`.
- **Debería:** Se muestra el calor que resulta de las corrientes, o se dice que el equipo no calcula duty.
- **Sugerencia:** Calcular el calor desde las corrientes conectadas antes de declarar el estado vacío.
- **Captura:** [`ui4_09_economizador_inactivo.png`](capturas/ui4_09_economizador_inactivo.png)
- **Estado:** vigente.

```python
nueva(ejemplo="lazo_vapor_lacteo")
for n in ("E-101", "E-102", "E-104", "E-107", "E-108"):
    p = abrir(n, "termo"); b = blk(n)
    vacio = [t for t in textos(p) if "no está activo" in t]
    print(n, "duty", b.duty, vacio, [(s.name, round(s.temperature, 1)) for s in win.fs.streams.values() if b.id in (s.src, s.dst)])
```

Salida obtenida:

```text
E-101 duty 0.0 ['Este intercambiador no está activo'] [('S-leche cruda a E-101', 4.0), ('S-leche cruda 40 °C', 40.0), ('S-vapor E-101', 125.4), ('S-condensado E-101', 120.4)]
E-102 duty 0.0 ['Este intercambiador no está activo'] [('S-leche std. a E-102', 40.0), ('S-leche std. 72 °C', 72.0), ('S-vapor E-102', 165.9), ('S-condensado E-102', 151.9)]
E-104 duty 0.0 ['Este intercambiador no está activo'] [('S-crema a E-104', 40.0), ('S-crema 85 °C', 85.0), ('S-vapor E-104', 125.4), ('S-condensado E-104', 120.4)]
E-107 duty 0.0 ['Este intercambiador no está activo'] [('S-concentrado a E-107', 50.0), ('S-concentrado 140 °C', 140.0), ('S-vapor E-107', 184.1), ('S-condensado E-107', 184.1)]
E-108 duty 0.0 ['Este intercambiador no está activo'] [('S-217 alimentación caldera', 105.1), ('S-218 BFW precalentada', 126.3), ('S-220 gases de combustión', 230.0), ('S-221 gases a chimenea', 150.0)]
```

#### U4-10 · Los campos numéricos se recortan y se leen como otro número

- **Gravedad:** alta. #207 UI4-05: alta; #204 UI4-08: alta.
- **Dónde:** Inspector de equipo a su ancho inicial · `block_inspector.py:234-398` (`SpecField`), `:3148` (Economía)
- **Qué pasa:** El campo reparte el ancho entre valor, unidad y botón, y al valor le quedan unos 20 a 40 px. El `QLineEdit` muestra el final del texto, sin señal de recorte: se pierden el signo y las primeras cifras. El C_BM de E-101 se lee «858» mientras el pie dice $126 858. Con ventanas de 1100 y 1400 px el panel mide lo mismo. #207 midió unos 12 px más de espacio en TB-101 (C_BM leído «790», duty «36.4»).
- **Debería:** Se ve el número completo, o una marca de recorte.
- **Sugerencia:** Dar un ancho mínimo al valor, pasar la unidad a la etiqueta si no cabe y mostrar el inicio del número.
- **Captura:** [`ui4_10_cbm_recortado.png`](capturas/ui4_10_cbm_recortado.png), [`ui4_10_termo_recortado.png`](capturas/ui4_10_termo_recortado.png)
- **Estado:** vigente.

```python
for e, n, secs in (("steam_turbine", "TB-101", ("termo", "economia")), ("methanol", "E-101", ("termo", "economia")),
                   ("methanol", "K-101", ("termo",)), ("methanol", "R-101", ("termo",)), ("talara", "T-101", ("economia",))):
    nueva(ejemplo=e)
    for sec in secs:
        p = abrir(n, sec)
        for k, f in p._fields.items():
            i = f._input; pide = i.fontMetrics().horizontalAdvance(i.text()); hay = cabe(i)
            if pide > hay:
                t = i.text()
                while i.fontMetrics().horizontalAdvance(t) > hay: t = t[1:]
                print(e, n, k, repr(i.text()), "pide", pide, "tiene", hay, "· se lee", repr(t))
```

Salida obtenida:

```text
steam_turbine TB-101 P_op_bar '1.00' pide 31 tiene 25 · se lee '.00'
steam_turbine TB-101 delta_p_bar '-36.000' pide 55 tiene 20 · se lee '00'
steam_turbine TB-101 duty '-636.4' pide 46 tiene 26 · se lee '6.4'
steam_turbine TB-101 CBM_readonly '923\u202f790' pide 56 tiene 20 · se lee '90'
methanol E-101 CBM_readonly '126\u202f858' pide 56 tiene 28 · se lee '858'
methanol K-101 P_op_bar '1.00' pide 31 tiene 27 · se lee '.00'
methanol K-101 delta_p_bar '79.287' pide 49 tiene 20 · se lee '87'
methanol K-101 duty '741.8' pide 40 tiene 28 · se lee '1.8'
methanol R-101 P_op_bar '80.00' pide 40 tiene 34 · se lee '0.00'
methanol R-101 delta_p_bar '-1.000' pide 46 tiene 24 · se lee '00'
methanol R-101 duty '-799.9' pide 46 tiene 35 · se lee '99.9'
methanol R-101 heat_of_reaction '-2393.4' pide 55 tiene 20 · se lee '.4'
talara T-101 CBM_readonly '390\u202f437' pide 56 tiene 40 · se lee '0\u202f437'
```

#### U4-11 · La paleta y el control de zoom se van con el lienzo

- **Gravedad:** alta. #207 UI4-03: alta; #204 UI4-09: alta.
- **Dónde:** Lienzo · `editor_chrome.py:1722-1790` (`_Overlay`)
- **Qué pasa:** Son hijos del `viewport`, y el desplazamiento de Qt mueve también a los widgets hijos. `_Overlay` solo escucha cambios de tamaño, así que nada los devuelve a su lugar; cuando vuelven, la paleta puede quedar encima de los equipos. Con ventana de 1400×820, al cargar cada uno de los 66 ejemplos la paleta queda movida en 66 y con menos de la mitad visible en 62. #207 midió 63 de 66 en eda2553. #207 midió también que arrastrar el lienzo (−300, −150) lleva la paleta de (14, 14) a (−286, −136), y #204 que dos pasos largos de rueda llevan la paleta de y = 2 a −664 y el zoom de 709 a 43. Solo se vio en `offscreen`: falta mirarlo en un escritorio real.
- **Debería:** Quedan fijos sobre el lienzo.
- **Sugerencia:** Colgarlos de la vista en vez del viewport, o reposicionarlos en `scrollContentsBy`.
- **Captura:** [`ui4_11_paleta_perdida.png`](capturas/ui4_11_paleta_perdida.png)
- **Estado:** vigente.

```python
# CENSO=1 recorre los 66 ejemplos (unos 25 s); sin eso, una muestra
lista = EJEMPLOS if os.environ.get("CENSO") else ["methanol", "talara", "lazo_vapor_lacteo", "steam_turbine"]; mov = tapada = 0
for e in lista:
    nueva(ejemplo=e, resolver=False); g = win._palette_widget.geometry(); vp = win.view.viewport().rect()
    v = g.intersected(vp); mov += (g.x(), g.y()) != (14, 14); tapada += v.width() * v.height() < .5 * g.width() * g.height()
    if e == "methanol": print(e, g.getRect(), "viewport", vp.size().toTuple())
print("movida en", mov, "· menos de la mitad visible en", tapada, "de", len(lista))
nueva(ejemplo="methanol")
for _ in range(3):
    b = win.view.verticalScrollBar(); b.setValue(b.value() + 300); pump()
    print("paleta", win._palette_widget.pos().toTuple(), "zoom", win._zoom_widget.pos().toTuple())
win.resize(1401, 820); pump(); print("tras cambiar el tamaño", win._palette_widget.pos().toTuple(), win._zoom_widget.pos().toTuple())
```

Salida obtenida:

```text
methanol (1006, 923, 50, 617) viewport (1386, 699)
movida en 4 · menos de la mitad visible en 3 de 4
paleta (1006, 623) zoom (1020, 1274)
paleta (1006, 323) zoom (1020, 974)
paleta (1006, 23) zoom (1020, 674)
tras cambiar el tamaño (1006, 23) (14, 651)
```

#### U4-12 · En los ejemplos grandes el zoom no responde después de «Ajustar»

- **Gravedad:** alta. #207 UI4-04: alta; #204 UI4-14: alta.
- **Dónde:** Lienzo · `flowsheet_qt.py:5796-5798`, `:5860-5869`, `:5939-5969`
- **Qué pasa:** «Ajustar» no respeta los límites de zoom, y los pasos se rechazan si el resultado sigue fuera del rango. Por debajo del mínimo fallan «+», «−», Ctrl+rueda y el menú. Por encima del máximo falla «+», y «−» también si un solo paso no alcanza a volver al rango. Con los 66 ejemplos quedan trabados por debajo `talara` (0,174; 0,239 a 1920 px), `lazo_vapor_lacteo` (0,214), `industrial` (0,216) y `hno3` (0,228). Diez superan el máximo: `cyclone`, `decanter`, `centrifuge`, `cooling`, `pfr`, `boiler_ft`, `letdown`, `blower`, `steam_turbine` y `axial_compressor` (de 3,13 a 3,93). #207 anotó 0,258 en `lazo_vapor_lacteo`; el ejemplo creció.
- **Debería:** Siempre se puede acercar el zoom al rango válido.
- **Sugerencia:** Aceptar todo paso que acerque al rango, y bajar el mínimo o limitar el ajuste.
- **Captura:** [`ui4_12_talara_17_por_ciento.png`](capturas/ui4_12_talara_17_por_ciento.png)
- **Estado:** vigente.

```python
# CENSO=1 recorre los 66 ejemplos (unos 25 s); sin eso, una muestra
lista = EJEMPLOS if os.environ.get("CENSO") else ["methanol", "talara", "lazo_vapor_lacteo", "steam_turbine"]
nueva(); bajo, alto = {}, {}; V = fq.FlowsheetView
for e in lista:
    win.action_load_example(e); win.view.zoom_fit(); z = win.view._zoom
    if z * V.ZOOM_STEP < V.ZOOM_MIN: bajo[e] = round(z, 3)
    if z / V.ZOOM_STEP > V.ZOOM_MAX or z > V.ZOOM_MAX: alto[e] = round(z, 2)
print("límites", V.ZOOM_MIN, V.ZOOM_MAX); print("por debajo:", bajo); print("por encima:", len(alto), alto)
for e in ("talara", "lazo_vapor_lacteo", "steam_turbine"):
    win.action_load_example(e); win.view.zoom_fit(); z = win.view._zoom
    win.view.zoom_in(); mas = win.view._zoom; win.view.zoom_out(); print(e, round(z, 3), "+", round(mas, 3), "−", round(win.view._zoom, 3))
nueva(ancho=1920, alto=1040, ejemplo="talara", resolver=False); win.view.zoom_fit(); print("talara a 1920:", round(win.view._zoom, 3))
```

Salida obtenida:

```text
límites 0.3 3.0
por debajo: {'talara': 0.174, 'lazo_vapor_lacteo': 0.214}
por encima: 1 {'steam_turbine': 3.93}
talara 0.174 + 0.174 − 0.174
lazo_vapor_lacteo 0.214 + 0.214 − 0.214
steam_turbine 3.931 + 3.931 − 3.931
talara a 1920: 0.239
```

#### U4-13 · Parámetros, Monte Carlo y la barra de estado son ilegibles si el tema no coincide con el del sistema

- **Gravedad:** alta. #207 UI4-06: alta; #207 UI4-10: media; #204 UI4-10: alta. #207 separó la barra de estado como media; se une porque la causa es la misma.
- **Dónde:** Economía · `economics_panel.py:97-235` y `:355-442`; barra de estado · `flowsheet_qt.py:6914-6945`
- **Qué pasa:** Etiquetas, casillas, campos y el conteo de equipos toman el color de texto del sistema, mientras el fondo toma el del programa. Cuando los dos temas coinciden se leen bien. #207 midió 1,46:1 en «Correr Monte Carlo» y 2,0:1 en los campos con la app clara; aquí salen 1,21 y 1,11, igual de ilegibles.
- **Debería:** Contraste de 4,5:1 o más, según el tema de la app.
- **Sugerencia:** Aplicar a la aplicación una `QPalette` hecha con los tokens. Corrige también U4-14 y U4-36.
- **Captura:** [`ui4_13_parametros_app_oscura.png`](capturas/ui4_13_parametros_app_oscura.png), [`ui4_13_parametros_app_clara.png`](capturas/ui4_13_parametros_app_clara.png), [`ui4_13_montecarlo_app_oscura.png`](capturas/ui4_13_montecarlo_app_oscura.png), [`ui4_15_tabla_en_vivo.png`](capturas/ui4_15_tabla_en_vivo.png)
- **Estado:** vigente.

```python
from economics_panel import EconomicsPanel
def etiqueta(w, t): return next(x for x in w.findChildren(QW.QLabel) if x.text().startswith(t))
for app_, so in (("dark", "claro"), ("dark", "oscuro"), ("light", "claro"), ("light", "oscuro")):
    nueva(app_, ejemplo="methanol", resolver=False, sistema=so); barra = contraste(win._status_label_rich)
    d = EconomicsPanel(win.fs, win); d.show(); pump()
    r = {"Vida del proyecto": contraste(etiqueta(d, "Vida del proyecto")), "campo Vida": contraste(d.spin_life.lineEdit())}
    d._run(); d._rich.set_pane(4); pump()
    m = d._mc_pane
    r["Correr Monte Carlo"] = contraste(m.btn_run, 5)
    r["barra de estado"] = barra
    print("app", app_, "· sistema", so, r)
```

Salida obtenida:

```text
app dark · sistema claro {'Vida del proyecto': (1.13, '#000000', '#16130f'), 'campo Vida': (1.12, '#030202', '#16130f'), 'Correr Monte Carlo': (1.21, '#000000', '#1d1a16'), 'barra de estado': (1.23, '#000000', '#1f1b16')}
app dark · sistema oscuro {'Vida del proyecto': (18.52, '#ffffff', '#16130f'), 'campo Vida': (17.74, '#fafafa', '#16130f'), 'Correr Monte Carlo': (17.33, '#ffffff', '#1d1a16'), 'barra de estado': (17.12, '#ffffff', '#1f1b16')}
app light · sistema claro {'Vida del proyecto': (18.95, '#000000', '#f6f3ec'), 'campo Vida': (14.71, '#20201f', '#f6f3ec'), 'Correr Monte Carlo': (19.96, '#000000', '#faf9f7'), 'barra de estado': (21.0, '#000000', '#ffffff')}
app light · sistema oscuro {'Vida del proyecto': (1.11, '#ffffff', '#f6f3ec'), 'campo Vida': (1.11, '#ffffff', '#f6f3ec'), 'Correr Monte Carlo': (1.05, '#f5f4f0', '#faf9f7'), 'barra de estado': (1.0, '#ffffff', '#ffffff')}
```

#### U4-14 · Los diálogos nativos mezclan la paleta del sistema con la de la app

- **Gravedad:** alta. #207 UI4-12: media; #204 UI4-11: alta. Hay títulos a 1,07:1, es decir, una parte necesaria ilegible: queda en alta.
- **Dónde:** Preferencias `block_inspector.py:4045`; Nueva reacción, fila de OPEX, OPEX extras, Auto-size y Perfil económico `flowsheet_qt.py:369`, `:1115`, `:1204`, `:7477`, `:7797`; informe `solver_report.py:268`; tanque y red `dynamic_tank_dialog.py:247`, `dynamic_network_dialog.py:64`
- **Qué pasa:** Con la app oscura y el sistema claro el fondo queda claro. En Preferencias y Nueva reacción los títulos salen crema sobre gris claro; el texto de OPEX extras y los subtítulos de Nueva reacción quedan a 2,41:1. El informe del solver pone tarjetas oscuras sobre fondo claro. Con los temas al revés falla igual.
- **Debería:** Todo diálogo toma fondo y texto de `tokens`.
- **Sugerencia:** La misma paleta global de U4-13.
- **Captura:** [`ui4_14_preferencias.png`](capturas/ui4_14_preferencias.png), [`ui4_14_nueva_reaccion.png`](capturas/ui4_14_nueva_reaccion.png), [`ui4_14_opex_extras.png`](capturas/ui4_14_opex_extras.png), [`ui4_14_informe_solver.png`](capturas/ui4_14_informe_solver.png), [`ui4_33_perfil_economico.png`](capturas/ui4_33_perfil_economico.png)
- **Estado:** vigente.

```python
from block_inspector import PreferencesDialog
from dynamic_tank_dialog import DynamicTankDialog
from dynamic_network_dialog import DynamicNetworkDialog
from solver_report import show_solver_report
def medir(d, *inicios):
    d.show(); pump(); [x.setText(x.text().replace("✨", "").strip()) for x in d.findChildren(QW.QLabel) if "✨" in x.text()]; f = d.grab().toImage().pixelColor(3, 3).name(); print(type(d).__name__, d.windowTitle(), "fondo", f)
    for x in d.findChildren(QW.QLabel):
        if x.isVisible() and any(x.text().startswith(i) for i in inicios): print("   ", x.text()[:28].replace("\n", " "), contraste(x))
for app_, so in (("dark", "claro"), ("light", "oscuro")):
    nueva(app_, ejemplo="methanol", sistema=so); print("== app", app_, "· sistema", so)
    medir(PreferencesDialog(win), "Tema", "Densidad", "Color")
    medir(fq.CustomReactionDialog(win), "Nueva", "Elegí", "Reactivos")
    medir(fq.OpexExtrasDialog(win, win.fs), "Costos"); medir(fq.OpexExtraRowDialog(win))
    dialogos.clear(); win.action_econ_profile(); win.action_autosize(); [medir(d, "Estas") for d in dialogos if type(d) is QW.QDialog]
    medir(DynamicTankDialog(win)); medir(DynamicNetworkDialog(win)); nueva(app_, ejemplo="methanol", sistema=so); d = dialogos[-1]; s = d.findChild(QW.QScrollArea)
    print("informe del solver, detrás de las tarjetas", d.grab().toImage().pixelColor(s.mapTo(d, QtCore.QPoint(4, 4))).name(), "· tema", tokens.TOK["bg_elev"])
```

Salida obtenida:

```text
== app dark · sistema claro
PreferencesDialog Preferencias fondo #efefef
    Tema (1.07, '#efe7d6', '#efefef')
    Densidad (1.07, '#efe7d6', '#efefef')
    Color de acento (1.07, '#efe7d6', '#efefef')
    Tema, densidad y acento se a (13.88, '#efefef', '#26211b')
CustomReactionDialog Nueva reacción fondo #efefef
    Nueva reacción (1.07, '#efe7d6', '#efefef')
    Elegí reactivos y productos. (4.86, '#6f6759', '#efefef')
    Reactivos (2.41, '#a59a89', '#efefef')
OpexExtrasDialog OPEX extras — utilidades, consumibles, materias primas fondo #efefef
    Costos operativos variables  (2.41, '#a59a89', '#efefef')
OpexExtraRowDialog Nuevo OPEX extra fondo #efefef
QDialog Perfil económico + perillas fondo #efefef
    Estas tres perillas controla (18.26, '#000000', '#efefef')
QDialog Auto-size — resultados fondo #efefef
DynamicTankDialog Tanque transitorio — piloto fondo #efefef
DynamicNetworkDialog Red transitoria: tanques e intercambiadores fondo #efefef
informe del solver, detrás de las tarjetas #efefef · tema #1f1b16
== app light · sistema oscuro
PreferencesDialog Preferencias fondo #202020
    Tema (1.1, '#1a1714', '#202020')
    Densidad (1.1, '#1a1714', '#202020')
    Color de acento (1.1, '#1a1714', '#202020')
    Tema, densidad y acento se a (13.95, '#202020', '#f1ede4')
CustomReactionDialog Nueva reacción fondo #202020
    Nueva reacción (1.1, '#1a1714', '#202020')
    Elegí reactivos y productos. (4.8, '#948a7c', '#202020')
    Reactivos (2.72, '#6b6256', '#202020')
OpexExtrasDialog OPEX extras — utilidades, consumibles, materias primas fondo #202020
    Costos operativos variables  (2.72, '#6b6256', '#202020')
OpexExtraRowDialog Nuevo OPEX extra fondo #202020
QDialog Perfil económico + perillas fondo #202020
    Estas tres perillas controla (16.29, '#ffffff', '#202020')
QDialog Auto-size — resultados fondo #202020
DynamicTankDialog Tanque transitorio — piloto fondo #202020
DynamicNetworkDialog Red transitoria: tanques e intercambiadores fondo #202020
informe del solver, detrás de las tarjetas #202020 · tema #ffffff
```

#### U4-15 · La tabla de corrientes queda mitad clara y mitad oscura al cambiar de tema

- **Gravedad:** alta. #207 UI4-07: alta.
- **Dónde:** Tabla de corrientes · `streams_table.py:533-571` y siguientes
- **Qué pasa:** El cambio de tema repinta las filas, pero la barra y los contenedores conservan los estilos con que se crearon. Caudales y nombres quedan crema sobre blanco (1,23:1); #207 midió además las rutas a 2,77:1. Si el programa arranca en oscuro la tabla se ve bien, salvo el texto de ayuda de la búsqueda.
- **Debería:** Se repinta entera.
- **Sugerencia:** Reconstruir los estilos de la barra y del contenedor en la señal de cambio de tema.
- **Captura:** [`ui4_15_tabla_en_vivo.png`](capturas/ui4_15_tabla_en_vivo.png)
- **Estado:** vigente.

```python
for caso in ("cambio en vivo", "arranque en oscuro"):
    nueva("light" if caso == "cambio en vivo" else "dark", ejemplo="methanol")
    t = win.streams_dock; t.show(); pump(); tema("dark"); t.refresh(); pump(); print(caso)
    ls = [x for x in t.widget().findChildren(QW.QLabel) if x.isVisible() and not x.visibleRegion().isEmpty() and x.width() > 8]
    malos = sorted((contraste(x) + (x.text()[:24],) for x in ls if x.text().strip() and "<" not in x.text()), key=lambda r: r[0])
    print("  etiquetas bajo 4,5:1:", sum(m[0] < 4.5 for m in malos), "de", len(malos), malos[:4])
    print("  búsqueda", contraste(t._search))
```

Salida obtenida:

```text
cambio en vivo
  etiquetas bajo 4,5:1: 16 de 22 [(1.23, '#efe7d6', '#ffffff', '14 000 tm/año'), (1.23, '#efe7d6', '#ffffff', '14 000 tm/año'), (1.23, '#efe7d6', '#ffffff', 'S-1'), (1.6, '#d4ccb8', '#ffffff', '🔍')]
  búsqueda (4.0, '#7f7f7f', '#ffffff')
arranque en oscuro
  etiquetas bajo 4,5:1: 14 de 22 [(2.76, '#686053', '#1f1b16', '→'), (3.07, '#6f6759', '#1f1b16', '18'), (3.07, '#6f6759', '#1f1b16', 'Σ PRODUCT'), (3.07, '#6f6759', '#1f1b16', 'Σ FEED')]
  búsqueda (1.13, '#100e0b', '#1f1b16')
```

#### U4-16 · Cambiar de tema con el inspector abierto lo deja a medias

- **Gravedad:** alta. #204 UI4-12: alta.
- **Dónde:** Inspector de equipo · `block_inspector.py:1018-1084` (estilos fijados al construir) y `:1168` (`_on_prefs_changed`)
- **Qué pasa:** Cabecera, barra lateral y fondo quedan claros y los campos oscuros; los nombres de sección pasan a crema sobre crema. Dato nuevo de esta revisión: el inspector de corriente falla igual, con sus rótulos oscuros sobre la fila activa oscura (`stream_inspector.py:334-385`).
- **Debería:** Se repinta entero.
- **Sugerencia:** Volver a aplicar los estilos de cabecera, barra y cuerpo en `_on_prefs_changed`.
- **Captura:** [`ui4_16_inspector_en_vivo.png`](capturas/ui4_16_inspector_en_vivo.png)
- **Estado:** vigente.

```python
nueva(ejemplo="methanol"); p = abrir("E-101", "termo"); q = corriente("S-2"); win._inspector_dock.raise_(); tema("dark")
for nombre, pan in (("equipo", p), ("corriente", q)):
    for k, fila in pan._sidebar._items.items():
        l = fila.findChildren(QW.QLabel)[1]
        if k in ("identidad", "termo"): print(nombre, l.text(), contraste(l))
    print("  barra lateral", pan._sidebar.styleSheet()[:42], "· tema", tokens.TOK["bg_mute"])
```

Salida obtenida:

```text
equipo Identidad (1.05, '#efe7d6', '#f1ede4')
equipo Termodinámica (13.92, '#efe7d6', '#1f1b16')
  barra lateral #insSidebar { background: #f1ede4; border- · tema #26211b
corriente Identidad (1.04, '#1a1714', '#1f1b16')
corriente Termodinámica (15.28, '#1a1714', '#f1ede4')
  barra lateral #strSidebar { background:#f1ede4; border-r · tema #26211b
```

#### U4-17 · Cruce térmico imposible con todo en verde

- **Gravedad:** alta. #204 UI4-13: alta.
- **Dónde:** Inspector de E-101 (`methanol`), informe y lienzo · `hx_inspector.py:72` (`build_hx_viewmodel`)
- **Qué pasa:** El inspector avisa «Cruce térmico imposible» (servicio a 188 °C para calentar hasta 230 °C), pero el equipo está en verde, `hx_warnings` está vacío y el informe no lo menciona. El pie presenta como resultado un ΔT_lm·F de 40 K y 220 m² que salen del valor de respaldo. La detección en el motor no es de interfaz: aquí solo se registra la contradicción.
- **Debería:** El aviso llega al informe y al color del equipo, y el pie no presenta un valor de respaldo como resultado.
- **Sugerencia:** Publicar los avisos del view-model en el resultado y marcar «respaldo» en el pie.
- **Captura:** [`ui4_17_cruce_termico.png`](capturas/ui4_17_cruce_termico.png)
- **Estado:** vigente.

```python
nueva(ejemplo="methanol"); informe = " ".join(textos(dialogos[-1])); b = blk("E-101"); p = abrir("E-101", "termo")
print([t for t in textos(p) if "ruce" in t or "ΔT1" in t]); r = fsolv.solve(win.fs)
print("hx_warnings", getattr(r, "hx_warnings", None), "· bloque", win.scene.block_items[b.id]._status, "· «cruce» en el informe:", "ruce" in informe)
print("pie:", p._stat_hxdt_val.text(), p._stat_hxA_val.text(), "· origen", b._hx_diagnostics.get("data_source"), "dTlm", b._hx_diagnostics.get("dTlm"))
print([(s.name, round(s.temperature, 1)) for s in win.fs.streams.values() if b.id in (s.src, s.dst)])
```

Salida obtenida:

```text
['Cruce térmico imposible', "cruce térmico: ΔT1=-42.0, ΔT2=18.4 (ΔT_lm indefinido para flujo 'counter')"]
hx_warnings [] · bloque ok · «cruce» en el informe: False
pie: 40.0 K 220 m² · origen hardcoded_fallback dTlm 40.0
[('S-2', 230), ('S-1', 169.6), ('U-aux-2', 188.0), ('U-aux-3', 188.0)]
```

#### U4-18 · Las secciones de los inspectores y los equipos no se alcanzan con el teclado

- **Gravedad:** alta. #207 UI4-08: alta; #204 UI4-23: media. Es una parte necesaria inaccesible sin ratón, que el criterio pone en alta.
- **Dónde:** Inspectores y lienzo · `block_inspector.py:922-950`, `stream_inspector.py:360-380`
- **Qué pasa:** Las filas de navegación son `QFrame` que solo atienden el ratón y no aceptan foco. En el lienzo, Tab no selecciona equipos, y Enter o Espacio no abren el equipo seleccionado. La tarea B4 del roadmap resolvió solo el encabezado de `RigorousBlock`.
- **Debería:** Todo lo que se hace con ratón se hace con teclado (WCAG 2.1.1).
- **Sugerencia:** Usar botones para las filas y abrir el inspector con Enter.
- **Estado:** vigente.

```python
from PySide6.QtTest import QTest
nueva(ejemplo="methanol")
for p in (abrir("E-101"), corriente("S-2")):
    f = p._sidebar._items.values()
    print(type(p).__name__, "filas", len(f), "· con foco posible", sum(x.focusPolicy() != Qt.NoFocus for x in f))
win._stream_inspector_dock.hide(); p = abrir("E-101"); win.activateWindow(); p._fields["S"]._input.setFocus(); pump(); vistos = []
for _ in range(40):
    QTest.keyClick(app.focusWidget() or win, Qt.Key_Tab); w = app.focusWidget(); vistos.append(w.text() if hasattr(w, "text") else type(w).__name__)
print("40 Tab, ¿pasa por una sección?:", any(v in vistos for v in ("Termodinámica", "Sizing")), "· recorrido:", list(dict.fromkeys(vistos))); win._inspector_dock.hide(); win.scene.clearSelection(); win.view.setFocus(); pump()
QTest.keyClick(win.view, Qt.Key_Tab); print("Tab en el lienzo selecciona", len(win.scene.selectedItems()))
win.scene.block_items[blk("E-101").id].setSelected(True); win.view.setFocus()
for t in (Qt.Key_Return, Qt.Key_Space): QTest.keyClick(win.view, t); pump(); print("tecla", t.name, "abre el inspector:", win._inspector_dock.isVisible())
```

Salida obtenida:

```text
BlockInspectorPanel filas 8 · con foco posible 0
StreamInspectorPanel filas 6 · con foco posible 0
40 Tab, ¿pasa por una sección?: False · recorrido: ['spec', '1', 'Validar DOF', '▶  Resolver', 'Economía', 'QScrollArea', 'FlowsheetView', '', '+', '−', '76%', '⤢', 'Deshacer Cargar ejemplo: methanol', 'Marco PFD', 'Animación de flujo', 'E-101', '✕', 'Cancela…
Tab en el lienzo selecciona 0
tecla Key_Return abre el inspector: False
tecla Key_Space abre el inspector: False
```

### Gravedad media

#### U4-19 · «P de operación 1.00 bar spec» en equipos que trabajan a otra presión

- **Gravedad:** media. #204 UI4-15: media.
- **Dónde:** Inspector, Termodinámica · `block_inspector.py:1533-1539`
- **Qué pasa:** El valor por omisión se muestra como si alguien lo hubiera declarado. En `lazo_vapor_lacteo` le pasa a la trampa, el flash, el desaireador, la reductora, la válvula de alivio, el economizador y la caldera, con corrientes de 1,05 a 13 bar. La Ficha de ST-107 dice 2.01 bar.
- **Debería:** Dice «auto» y la presión calculada si nadie la declaró.
- **Sugerencia:** Distinguir el valor declarado del valor por omisión en el modelo.
- **Captura:** [`ui4_09_economizador_inactivo.png`](capturas/ui4_09_economizador_inactivo.png)
- **Estado:** vigente.

```python
nueva(ejemplo="lazo_vapor_lacteo"); import re
for n in ("ST-107", "V-201", "DA-101", "PRV-101", "PSV-101", "E-108", "B-101"):
    b = blk(n); f = abrir(n, "termo")._fields["P_op_bar"]; P = [s.pressure_bar for s in win.fs.streams.values() if b.id in (s.src, s.dst)]
    print(n, "|", b.eq_type, "|", f.value(), "bar", f.state(), "| corrientes de", round(min(P), 2), "a", round(max(P), 2), "bar")
p = abrir("ST-107", "ficha"); print("Ficha de ST-107:", [(i.text(), f._unit_lbl.text()) for f in p.findChildren(type(win._inspector_dock.panel._fields.get("x", QW.QFrame()))) if hasattr(f, "_unit_lbl") for i in [f._input]][:6], [re.sub("<[^>]+>", "", t)[:60] for t in textos(p) if "2.01" in t][:4])
```

Salida obtenida:

```text
ST-107 | Steam trap | 1.00 bar spec | corrientes de 2.01 a 10.51 bar
V-201 | Flash tank — condensate | 1.00 bar spec | corrientes de 2.01 a 2.01 bar
DA-101 | Deaerator — tray | 1.00 bar spec | corrientes de 1.21 a 3.0 bar
PRV-101 | Valve — pressure reducing | 1.00 bar spec | corrientes de 5.01 a 11.01 bar
PSV-101 | Valve — relief | 1.00 bar spec | corrientes de 11.01 a 11.01 bar
E-108 | Heat exch. — economizer | 1.00 bar spec | corrientes de 1.05 a 13.0 bar
B-101 | Boiler — fire tube | 1.00 bar spec | corrientes de 11.01 a 13.0 bar
Ficha de ST-107: [] ['T 120.4 °C · P 2.01 bar · ṁ 449 tm/año', '2.01 bar']
```

#### U4-20 · «Cancelar» en una corriente deja todo el diagrama como desactualizado

- **Gravedad:** media. #204 UI4-16: media.
- **Dónde:** Inspector de corriente · `flowsheet_qt.py:8304-8323` (`_on_cancel`), `:8638` (`_apply_snapshot`)
- **Qué pasa:** Cancelar sin haber tocado nada reconstruye la escena y pasa todos los equipos de «ok» a «stale», mientras el chip y la barra siguen diciendo que convergió.
- **Debería:** Cancelar no cambia nada.
- **Sugerencia:** Restaurar solo la corriente, y solo si cambió.
- **Estado:** vigente.

```python
nueva(ejemplo="methanol"); est = lambda: dict(collections.Counter(b._status for b in win.scene.block_items.values()))
print("antes", est()); p = corriente("S-1"); p._cancel_btn.click(); pump()
print("después de Cancelar", est(), "· chip:", win.editor_topbar._solver_label.text(), "· barra:", win._status_label_rich.text()[-60:])
```

Salida obtenida:

```text
antes {'ok': 13}
después de Cancelar {'stale': 13} · chip: convergido con warnings · barra: ⚠ Balance con warnings</span>  ·  13 equipos · 18 corrientes
```

#### U4-21 · El título y el estado de la barra superior no son los del diagrama visible

- **Gravedad:** media. #207 UI4-26: baja; #204 UI4-21: media. #204 encontró además un estado de otro diagrama, que engaña: queda en media.
- **Dónde:** Barra superior · `flowsheet_qt.py:6630`, `:7028-7049`, `:7078`
- **Qué pasa:** Un ejemplo cargado se llama siempre «Diagrama de proceso». Al abrir un archivo después de resolver queda el chip del diagrama anterior. Al cargar luego un ejemplo, el título sigue siendo el del archivo.
- **Debería:** Título y estado del diagrama visible.
- **Sugerencia:** Llamar a `set_project` y reiniciar el chip en un solo punto al cambiar de diagrama.
- **Captura:** [`ui4_11_paleta_perdida.png`](capturas/ui4_11_paleta_perdida.png)
- **Estado:** vigente.

```python
nueva(ejemplo="methanol"); tb = win.editor_topbar; ver = lambda q: print(q, "|", tb._project.text(), "·", tb._sub.text(), "| chip:", tb._solver_label.text())
ver("ejemplo methanol"); ruta = TMP + "/mio.json"; json.dump(reg.load_example("hda").to_dict(), open(ruta, "w"))
QW.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (ruta, ""))
win.action_open(); ver("abrir mio.json (sin resolver)"); win.action_load_example("hda"); ver("cargar ejemplo hda")
```

Salida obtenida:

```text
ejemplo methanol | Diagrama de proceso · sin guardar | chip: convergido con warnings
abrir mio.json (sin resolver) | mio.json · abierto | chip: convergido con warnings
cargar ejemplo hda | mio.json · abierto | chip: en espera
```

#### U4-22 · El diagrama T-Q dice que faltan temperaturas que están a la vista

- **Gravedad:** media. #204 UI4-22: media.
- **Dónde:** Inspector de intercambiador · `inspector_evidence.py:3058`
- **Qué pasa:** «Faltan temperaturas de un lado del HX… materializar las corrientes auxiliares (Ctrl+U)» cuando las cuatro corrientes ya existen y se ven arriba. Pasa en E-101 de `methanol` y en E-101 y E-108 de `lazo_vapor_lacteo`; en E-102T y E-103 de `methanol` no aparece.
- **Debería:** Se dibuja, o se dice el motivo real (cruce térmico, duty no calculado).
- **Sugerencia:** Pasar al mensaje el motivo que ya conoce el diagnóstico.
- **Captura:** [`ui4_17_cruce_termico.png`](capturas/ui4_17_cruce_termico.png)
- **Estado:** vigente.

```python
previo = ""
for e, n in (("methanol", "E-101"), ("methanol", "E-102T"), ("methanol", "E-103"), ("lazo_vapor_lacteo", "E-108"), ("lazo_vapor_lacteo", "E-101")):
    if e != previo: nueva(ejemplo=e); previo = e
    p = abrir(n, "termo"); b = blk(n)
    print(e, n, [(s.name, round(s.temperature, 1)) for s in win.fs.streams.values() if b.id in (s.src, s.dst)], [t[:60] for t in textos(p) if "altan temperaturas" in t])
```

Salida obtenida:

```text
methanol E-101 [('S-2', 230), ('S-1', 169.6), ('U-aux-2', 188.0), ('U-aux-3', 188.0)] ['◌ faltan temperaturas de un lado del HX (T_h_in, T_h_out, T_']
methanol E-102T [('S-4', 40), ('S-4-hot', 200.0), ('U-aux-8', 30.0), ('U-aux-9', 45.0)] []
methanol E-103 [('S-5', 60), ('S-MeOH', 45), ('U-aux-5', 30.0), ('U-aux-6', 45.0)] []
lazo_vapor_lacteo E-108 [('S-217 alimentación caldera', 105.1), ('S-218 BFW precalentada', 126.3), ('S-220 gases de combustión', 230.0), ('S-221 gases a chimenea', 150.0)] ['◌ faltan temperaturas de un lado del HX (T_h_in, T_h_out, T_']
lazo_vapor_lacteo E-101 [('S-leche cruda a E-101', 4.0), ('S-leche cruda 40 °C', 40.0), ('S-vapor E-101', 125.4), ('S-condensado E-101', 120.4)] ['◌ faltan temperaturas de un lado del HX (T_h_in, T_h_out, T_']
```

#### U4-23 · El inspector de equipo necesita desplazamiento horizontal a su ancho inicial

- **Gravedad:** media. #207 UI4-13: media; #204 UI4-17: media.
- **Dónde:** Inspector de equipo · `block_inspector.py:1296-1332`
- **Qué pasa:** La ayuda y los botones «spec/auto» quedan cortados a la derecha en casi todas las secciones. #204 midió de 39 a 101 px en Identidad y de 52 a 88 en Reactividad, y #207 113 y 142 en Identidad; el rango depende del equipo. La parte de #204 sobre el panel de corriente va en U4-24 y la de nombres de reacción en U4-34.
- **Debería:** 0 px ocultos.
- **Sugerencia:** Bajar el mínimo de las etiquetas y dejar que la nota de rango salte de línea.
- **Captura:** [`ui4_23_desborde_identidad.png`](capturas/ui4_23_desborde_identidad.png), [`ui4_28_dof_cortado.png`](capturas/ui4_28_dof_cortado.png)
- **Estado:** vigente.

```python
for e, n in (("steam_turbine", "TB-101"), ("methanol", "E-101"), ("methanol", "E-102"), ("methanol", "R-101"), ("talara", "T-101")):
    nueva(ejemplo=e); r = {}; p = abrir(n)
    for k in p._sidebar._items:
        p._switch_section(k); pump(); m = p._content_scroll.horizontalScrollBar().maximum()
        if m: r[k] = m
    print(e, n, "panel", win._inspector_dock.width(), "visible", p._content_scroll.viewport().width(), "· oculto", r)
```

Salida obtenida:

```text
steam_turbine TB-101 panel 520 visible 322 · oculto {'identidad': 113, 'predictor': 123, 'utility': 55, 'diagnostico': 48}
methanol E-101 panel 528 visible 330 · oculto {'identidad': 101, 'termo': 65, 'predictor': 115, 'sizing': 10, 'utility': 47, 'diagnostico': 40}
methanol E-102 panel 535 visible 337 · oculto {'identidad': 142, 'termo': 58, 'predictor': 108, 'sizing': 47, 'utility': 40, 'diagnostico': 35}
methanol R-101 panel 520 visible 322 · oculto {'identidad': 95, 'termo': 9, 'reactividad': 108, 'predictor': 117, 'sizing': 57, 'utility': 55, 'diagnostico': 48}
talara T-101 panel 540 visible 342 · oculto {'identidad': 84, 'columna': 85, 'predictor': 103, 'sizing': 39, 'utility': 35, 'diagnostico': 192}
```

#### U4-24 · El inspector de corriente ocupa más de la mitad de la ventana

- **Gravedad:** media. #207 UI4-14: media.
- **Dónde:** Inspector de corriente · `stream_inspector.py:190` (`_PathStrip`), `:1980`
- **Qué pasa:** El contenido impone un mínimo de 755 a 778 px, contra los 520 del inspector de equipo. A 1280 px deja 496 px de lienzo y saca «Validar DOF», «Resolver» y «Economía» de la barra visible. Aun así Identidad y Propiedades desbordan. #204 midió 755 px y desbordes de 224–255 y 316–335 px a 1280; esos desbordes no se reprodujeron (sección 6).
- **Debería:** 520 px de ancho inicial, sin desborde.
- **Sugerencia:** Permitir que la tira origen-destino se reduzca.
- **Captura:** [`ui4_25_dos_inspectores.png`](capturas/ui4_25_dos_inspectores.png)
- **Estado:** vigente.

```python
for ancho, alto, c in ((1400, 820, "S-1"), (1400, 820, "S-3"), (1280, 720, "S-1"), (1280, 720, "S-3")):
    nueva(ancho=ancho, alto=alto, ejemplo="methanol"); p = corriente(c); r = {}
    for k in p._sidebar._items: p._sidebar._on_click(k); pump(); r[k] = p._content_scroll.horizontalScrollBar().maximum()
    print(ancho, c, "panel", win._stream_inspector_dock.width(), "· lienzo", win.view.width(), "· mínimo del panel", p.minimumSizeHint().width(), "· oculto", r)
    vis = win._topbar_scroll.viewport().width(); tb = win.editor_topbar
    print("  fuera de la barra:", [b.text() for b in (tb._btn_validate, tb._btn_solve, tb._btn_economics) if b.mapTo(tb, QtCore.QPoint(b.width(), 0)).x() - win._topbar_scroll.horizontalScrollBar().value() > vis])
```

Salida obtenida:

```text
1400 S-1 panel 755 · lienzo 639 · mínimo del panel 755 · oculto {'identidad': 44, 'termo': 0, 'composicion': 0, 'hidraulica': 0, 'propiedades': 124, 'geometria': 0}
  fuera de la barra: ['Validar DOF', '▶  Resolver', 'Economía']
1400 S-3 panel 778 · lienzo 616 · mínimo del panel 778 · oculto {'identidad': 21, 'termo': 0, 'composicion': 0, 'hidraulica': 0, 'propiedades': 101, 'geometria': 0}
  fuera de la barra: ['Validar DOF', '▶  Resolver', 'Economía']
1280 S-1 panel 755 · lienzo 519 · mínimo del panel 755 · oculto {'identidad': 44, 'termo': 0, 'composicion': 0, 'hidraulica': 0, 'propiedades': 136, 'geometria': 0}
  fuera de la barra: ['Validar DOF', '▶  Resolver', 'Economía']
1280 S-3 panel 778 · lienzo 496 · mínimo del panel 778 · oculto {'identidad': 21, 'termo': 0, 'composicion': 0, 'hidraulica': 0, 'propiedades': 113, 'geometria': 0}
  fuera de la barra: ['Validar DOF', '▶  Resolver', 'Economía']
```

#### U4-25 · Con los dos inspectores abiertos la ventana no cabe en la pantalla

- **Gravedad:** media. #207 UI4-15: media; #204 UI4-18: media.
- **Dónde:** Ventana principal · `flowsheet_qt.py:8210` y `:8245`
- **Qué pasa:** Los paneles se apilan y suman sus altos mínimos, y el pie con «Guardar cambios» puede quedar fuera. El mínimo es real; que la ventana crezca más que la pantalla depende del gestor de ventanas, que en `offscreen` no existe.
- **Debería:** Un mínimo que quepa en un portátil.
- **Sugerencia:** Mostrarlos como pestañas, o hacer desplazable la tira de corrientes.
- **Captura:** [`ui4_25_dos_inspectores.png`](capturas/ui4_25_dos_inspectores.png)
- **Estado:** vigente.

```python
for a, b in (("E-101", "S-1"), ("E-102", "S-3"), ("S-3", "E-102")):
    nueva(ancho=1280, alto=680, ejemplo="methanol"); print("antes", win.size().toTuple(), end=" · ")
    for n in (a, b): (corriente if n[0] == "S" else abrir)(n)
    print(a, "+", b, "→ mínimo", win.minimumSizeHint().toTuple(), "· ventana", win.size().toTuple())
```

Salida obtenida:

```text
antes (1280, 680) · E-101 + S-1 → mínimo (829, 1189) · ventana (1280, 1189)
antes (1280, 680) · E-102 + S-3 → mínimo (852, 1134) · ventana (1280, 1134)
antes (1280, 680) · S-3 + E-102 → mínimo (852, 1134) · ventana (1280, 1134)
```

#### U4-26 · A 1280×720 la paleta no cabe y el zoom la tapa

- **Gravedad:** media. #207 UI4-16: media.
- **Dónde:** Lienzo · `editor_chrome.py:1756-1790`
- **Qué pasa:** El «+» del catálogo completo queda fuera, y también Tanque si una barra de tareas de 40 px deja la ventana en 680. No hay desplazamiento. El control de zoom cae sobre la paleta; #204 lo vio también con poca altura (su UI4-32).
- **Debería:** Todos los botones se alcanzan.
- **Sugerencia:** Repartir la paleta en dos columnas cuando no quepa.
- **Captura:** [`ui4_26_paleta_1280.png`](capturas/ui4_26_paleta_1280.png)
- **Estado:** vigente.

```python
nueva(ancho=1280, alto=680, ejemplo="methanol"); vp = win.view.viewport(); pal = win._palette_widget; o = win._chrome_overlay   # 720 menos una barra de tareas de 40
for alto in (680, 720):
    win.resize(1280, alto); pump(); o._palette_positioned = False; o._reposition(); pump(); c = pal.geometry().intersected(win._zoom_widget.geometry())
    print(alto, "viewport", vp.size().toTuple(), "· paleta", pal.geometry().getRect(), "· zoom sobre la paleta", c.size().toTuple(), end=" · ")
    print("botones cortados:", [b.toolTip().split("\n")[0][:30] for b in pal.findChildren(QW.QToolButton) if b.isVisible() and b.mapTo(vp, QtCore.QPoint(0, b.height())).y() > vp.height()])
```

Salida obtenida:

```text
680 viewport (1266, 559) · paleta (14, 14, 50, 617) · zoom sobre la paleta (50, 34) · botones cortados: ['Tanque', 'Catálogo completo de equipos']
720 viewport (1266, 599) · paleta (14, 14, 50, 617) · zoom sobre la paleta (50, 34) · botones cortados: ['Catálogo completo de equipos']
```

#### U4-27 · Tres diálogos nacen más altos que una pantalla de 720 px

- **Gravedad:** media. #207 UI4-17: media.
- **Dónde:** Economía `economics_panel.py:67`, tanque `dynamic_tank_dialog.py:247`, red transitoria `dynamic_network_dialog.py:64`
- **Qué pasa:** El tamaño inicial es fijo y no mira la pantalla disponible. Economía (700 px) entra en 720 solo si no hay barra de tareas ni marco. Los mínimos sí caben; el del tanque es 560 px porque el código lo fija, no los 272 que anotó #207.
- **Debería:** El tamaño inicial no supera el área disponible.
- **Sugerencia:** Limitar el tamaño inicial a `availableGeometry()`.
- **Estado:** vigente.

```python
from economics_panel import EconomicsPanel
from dynamic_tank_dialog import DynamicTankDialog
from dynamic_network_dialog import DynamicNetworkDialog
nueva(ejemplo="methanol")
for d in (EconomicsPanel(win.fs, win), DynamicTankDialog(win), DynamicNetworkDialog(win)):
    d.show(); pump(); print(type(d).__name__, "nace", d.size().toTuple(), "· mínimo", d.minimumSizeHint().expandedTo(d.minimumSize()).toTuple())
```

Salida obtenida:

```text
EconomicsPanel nace (760, 700) · mínimo (620, 506)
DynamicTankDialog nace (1180, 760) · mínimo (840, 560)
DynamicNetworkDialog nace (1160, 760) · mínimo (732, 340)
```

#### U4-28 · El aviso de grados de libertad se corta

- **Gravedad:** media. #207 UI4-18: media.
- **Dónde:** Barra lateral de los inspectores · `block_inspector.py:876-907`
- **Qué pasa:** Con paneles bajos se lee «Sistema» sin «determinado», o «2 specs · 2» sin «libre(s)». Es una regresión parcial de UI 3 §3.1. En R-101 a 820 px de alto solo ocurre con la tabla de corrientes abierta.
- **Debería:** El texto entero.
- **Sugerencia:** Fijar el alto con `heightForWidth` o hacer desplazable la navegación.
- **Captura:** [`ui4_28_dof_cortado.png`](capturas/ui4_28_dof_cortado.png), [`ui4_34_reactividad.png`](capturas/ui4_34_reactividad.png), [`ui4_25_dos_inspectores.png`](capturas/ui4_25_dos_inspectores.png)
- **Estado:** vigente.

```python
for e, n, alto, tabla in (("talara", "T-101", 820, False), ("methanol", "R-101", 820, False), ("methanol", "R-101", 820, True)):
    nueva(alto=alto, ejemplo=e, resolver=False); win.streams_dock.setVisible(tabla); pump(); l = abrir(n)._sidebar._dof_text
    print(e, n, "ventana", alto, "tabla abierta" if tabla else "", "· pide", l.heightForWidth(l.width()), "tiene", l.height(), l.text())
nueva(ancho=1280, alto=720, ejemplo="methanol"); a = abrir("E-102")._sidebar._dof_text; b = corriente("S-3")._sidebar._dof_text
for l in (a, b): print("1280×720, dos paneles · pide", l.heightForWidth(l.width()), "tiene", l.height(), l.text())
```

Salida obtenida:

```text
talara T-101 ventana 820  · pide 40 tiene 19 Sistema <b>determinado</b>
methanol R-101 ventana 820  · pide 40 tiene 40 Sistema <b>determinado</b>
methanol R-101 ventana 820 tabla abierta · pide 40 tiene 25 Sistema <b>determinado</b>
1280×720, dos paneles · pide 40 tiene 19 Sistema <b>determinado</b>
1280×720, dos paneles · pide 40 tiene 19 <b>2</b> specs · 2 libre(s)
```

#### U4-29 · La cabecera de Economía recorta sus textos, y el panel tiene rótulos que confunden

- **Gravedad:** media. #207 UI4-19: media; #204 UI4-19: media.
- **Dónde:** Economía · `econ_richview.py:86`, `:164`; `econ_figures.py:67-77`
- **Qué pasa:** La cabecera y la tira de indicadores tienen 64 px fijos, menos de lo que piden sus textos. El pie pide «presioná Calcular» y el botón dice «Re-correr análisis». Los años negativos de operación salen en verde, porque el color es de la fase y no del signo. Las tablas desplazan con espacio libre debajo. #204 vio además el rótulo de payback sobre la barra; no se volvió a medir.
- **Debería:** Cabecera legible, un solo nombre para la acción y signo distinguible.
- **Sugerencia:** Quitar el alto fijo, igualar los nombres y colorear por signo.
- **Captura:** [`ui4_29_cabecera_economia.png`](capturas/ui4_29_cabecera_economia.png)
- **Estado:** vigente.

```python
from economics_panel import EconomicsPanel
nueva(ejemplo="methanol"); d = EconomicsPanel(win.fs, win); d.show(); pump(); print("pie antes de calcular:", [t for t in textos(d) if "Calcular" in t], "· botón:", [t for t in textos(d, QW.QPushButton) if "nálisis" in t])
d._run(); pump()
for l in d._rich.findChildren(QW.QLabel):
    if l.isVisible() and l.sizeHint().height() > l.height() + 1 and l.text().strip(): print(repr(l.text()[:28]), "pide", l.sizeHint().height(), "tiene", l.height())
import econ_figures as ef
fig, _ = ef.cashflow_figure([{"year": 1, "cf": -5e6, "phase": "op"}, {"year": 2, "cf": 5e6, "phase": "op"}], 1.5)
print("barras de operación −5 y +5:", [QtGui.QColor.fromRgbF(*b.get_facecolor()).name() for b in fig.axes[0].patches], "· verde", tokens.TOK["green"])
for k, n in ((2, "OPEX"), (3, "Cash flow"), (5, "Contabilidad")):
    d._rich.set_pane(k); pump(); print(n, [(type(t).__name__, t.height(), "desplaza", t.verticalScrollBar().maximum()) for t in d._rich.findChildren(QW.QAbstractScrollArea) if t.isVisible() and t.verticalScrollBar().maximum() > 0], "alto del pane", d._rich._tabs.height())
```

Salida obtenida:

```text
pie antes de calcular: ['Configurá y presioná «Calcular».', 'configurá Parámetros y presioná Calcular'] · botón: ['Re-correr análisis']
'ECONOMÍA' pide 17 tiene 14
'Rentabilidad del flowsheet' pide 26 tiene 14
'flowsheet · CEPCI 2024' pide 20 tiene 14
'10.3' pide 46 tiene 27
'TIR' pide 17 tiene 15
'30.0 %' pide 20 tiene 15
'hurdle 10 %' pide 20 tiene 14
'PAYBACK' pide 17 tiene 15
'3.1 años' pide 20 tiene 15
'desde arranque' pide 20 tiene 14
'ROI' pide 17 tiene 15
'26.9 %' pide 20 tiene 15
'anual medio' pide 20 tiene 14
barras de operación −5 y +5: ['#4d8742', '#4d8742'] · verde #4d8742
OPEX [('FinancialTable', 192, 'desplaza', 4)] alto del pane 494
Cash flow [('FinancialTable', 144, 'desplaza', 7)] alto del pane 494
Contabilidad [('FinancialTable', 192, 'desplaza', 2)] alto del pane 494
```

#### U4-30 · Los colores secundarios no llegan al contraste mínimo

- **Gravedad:** media. #207 UI4-20: media; #204 UI4-24: media.
- **Dónde:** `tokens.py:28-60` y `:350-378`; blanco sobre acento en `block_inspector.py:1155`, `:811` y `stream_inspector.py:773`
- **Qué pasa:** Unidades, rótulos, ayudas, marcadores y estados usan colores por debajo de 4,5:1 en ambos temas. El blanco sobre el acento oscuro («Guardar cambios», etiqueta central) queda en 2,11:1; «Resolver» ya usa texto oscuro y no está afectado.
- **Debería:** 4,5:1 en todo texto que informa.
- **Sugerencia:** Ajustar los tokens; no hace falta tocar pantalla por pantalla.
- **Captura:** [`ui4_26_paleta_1280.png`](capturas/ui4_26_paleta_1280.png), [`ui4_12_talara_17_por_ciento.png`](capturas/ui4_12_talara_17_por_ciento.png)
- **Estado:** vigente.

```python
pares = (("ink_soft", "bg_elev"), ("ink_soft", "bg_mute"), ("ink_soft", "bg_sunk"), ("ink_ghost", "bg_elev"), ("ink_ghost", "bg_sunk"), ("auto_ink", "auto_bg"), ("amber", "amber_bg"), ("green", "green_bg"))
for t in ("light", "dark"):
    tokens.apply_preferences(theme=t); T = tokens.TOK
    print(t, {f"{a}/{b}": razon(T[a], T[b]) for a, b in pares}, "blanco/accent", razon("#ffffff", T["accent"]))
```

Salida obtenida:

```text
light {'ink_soft/bg_elev': 3.39, 'ink_soft/bg_mute': 2.91, 'ink_soft/bg_sunk': 2.73, 'ink_ghost/bg_elev': 2.1, 'ink_ghost/bg_sunk': 1.69, 'auto_ink/auto_bg': 3.05, 'amber/amber_bg': 2.8, 'green/green_bg': 3.68} blanco/accent 5.97
dark {'ink_soft/bg_elev': 3.07, 'ink_soft/bg_mute': 2.86, 'ink_soft/bg_sunk': 3.45, 'ink_ghost/bg_elev': 1.77, 'ink_ghost/bg_sunk': 1.99, 'auto_ink/auto_bg': 4.35, 'amber/amber_bg': 6.92, 'green/green_bg': 6.12} blanco/accent 2.11
```

#### U4-31 · El foco no se ve en los botones

- **Gravedad:** media. #207 UI4-09: media.
- **Dónde:** Barra superior, paleta e inspectores · estilos en `editor_chrome.py:941-985` y `block_inspector.py:1139-1158`
- **Qué pasa:** Los botones reciben el foco, pero su dibujo no cambia. Los campos de texto sí lo muestran. #207 midió entre 0 y 4 píxeles de diferencia; aquí salen 0.
- **Debería:** Indicador visible (WCAG 2.4.7).
- **Sugerencia:** Un borde de acento de 2 px para `:focus` en el estilo común de botones.
- **Estado:** vigente.

```python
nueva(ejemplo="methanol"); p = abrir("E-101"); win.activateWindow(); pump()
def cambia(b):
    app.focusWidget() and app.focusWidget().clearFocus(); pump(); a = b.grab().toImage(); b.setFocus(Qt.TabFocusReason); pump(); c = b.grab().toImage()
    return sum(a.pixel(x, y) != c.pixel(x, y) for x in range(a.width()) for y in range(a.height())), a.width() * a.height(), b.hasFocus()
tb = win.editor_topbar
for n, b in (("Resolver", tb._btn_solve), ("Validar DOF", tb._btn_validate), ("Guardar cambios", p._save_btn), ("Cancelar", p._cancel_btn), ("spec/auto", p._fields["S"]._toggle), ("paleta", win._palette_widget.findChildren(QW.QToolButton)[2]), ("campo S (control)", p._fields["S"]._input)): print(n, "píxeles que cambian, total, foco:", cambia(b))
```

Salida obtenida:

```text
Resolver píxeles que cambian, total, foco: (0, 3955, True)
Validar DOF píxeles que cambian, total, foco: (0, 3885, True)
Guardar cambios píxeles que cambian, total, foco: (0, 4247, True)
Cancelar píxeles que cambian, total, foco: (0, 2370, True)
spec/auto píxeles que cambian, total, foco: (0, 1440, True)
paleta píxeles que cambian, total, foco: (0, 1600, True)
campo S (control) píxeles que cambian, total, foco: (1180, 3234, True)
```

#### U4-32 · Varias vistas ignoran el sistema de unidades elegido

- **Gravedad:** media. #207 UI4-24: media; #204 UI4-20: media.
- **Dónde:** `stream_inspector.py:731`, `:1528`; `solver_report.py:231`, `:238`; `inspector_evidence.py` (textos de diagnóstico)
- **Qué pasa:** Con «Imperial (US)» cambian Termodinámica, la Ficha y la tira origen-destino. Siguen fijos el Diagnóstico del compresor, Propiedades y el pie de la corriente, y el informe del solver; #204 anotó también las insignias de duty del lienzo (kW). Los formatos numéricos distintos, que #207 incluía aquí, van en U4-39.
- **Debería:** Todo en el sistema elegido, o un rótulo que diga que esa vista es siempre SI.
- **Sugerencia:** Pasar todo por `flowsheet_units`.
- **Estado:** vigente.

```python
nueva(ejemplo="methanol"); win._set_unit_system("Imperial (US)"); pump()
print("K-101 Termodinámica:", [f._unit_lbl.text() for f in abrir("K-101", "termo")._fields.values()])
print("K-101 Diagnóstico:", [t.replace("\n", " · ")[:90] for t in textos(abrir("K-101", "diagnostico")) if any(u in t for u in ("kW", "°C", "bar", "tm/"))][:6])
p = corriente("S-1", "propiedades"); print("S-1 Propiedades:", [t for t in textos(p) if t.split()[-1:] and t.split()[-1] in ("t/a", "kg/s", "kJ/kg", "°C", "bar", "lb/h")], "· pie", p._stat_flow_val.text(), p._stat_flow_unit.text())
dialogos.clear(); win.action_solve(); print("informe:", [t[:60] for d in dialogos for t in textos(d) + [x.text() for x in d.findChildren(QW.QLabel)] if "tm/año" in t or "°C" in t][:3])
```

Salida obtenida:

```text
K-101 Termodinámica: ['°F', 'psi', 'psi', 'MMBtu/h']
K-101 Diagnóstico: ['kW', '°C', 'kW', 'kW', 'bar', 'tm/año']
S-1 Propiedades: ['3 523 lb/h', '14,000 t/a', '0.4439 kg/s', '394.7 kJ/kg'] · pie 14 000 tm/año
informe: ['·  [W-T-OVERRIDE] S-1: T declarada 82°C fue recalculada a 17', '·  S-1  →  1.4e+04 tm/año', '·  S-2  →  1.4e+04 tm/año']
```

#### U4-33 · El perfil económico muestra precios con una unidad equivocada

- **Gravedad:** media. #207 UI4-21: media.
- **Dónde:** Perfil económico · `flowsheet_qt.py:7797-7900`, línea `:7866`
- **Qué pasa:** La línea escribe la unidad de cantidad donde va la del precio, y muestra nombres internos de variables. #204 lo citó dentro de su UI4-30.
- **Debería:** USD/tm y USD/kWh, con rótulos en español.
- **Sugerencia:** Escribir `USD/{unidad}` y un diccionario de rótulos.
- **Captura:** [`ui4_33_perfil_economico.png`](capturas/ui4_33_perfil_economico.png)
- **Estado:** vigente.

```python
nueva(); win.action_econ_profile(); t = dialogos[-1].findChild(QW.QTextEdit).toPlainText()
print("\n".join(l.strip() for l in t.splitlines() if "/u" in l or "salary" in l))
```

Salida obtenida:

```text
salary_per_operator_usd_yr       = 25000
steam_LP       =       20.0 tm/u
steam_MP       =       25.0 tm/u
steam_HP       =       28.0 tm/u
fuel_gas       =      300.0 tm/u
cooling_water  =        0.3 tm/u
refrigeration  =        8.0 tm/u
electricity    =       0.08 kWh/u
```

#### U4-34 · La sección Reactividad corta nombres y no sigue el tema

- **Gravedad:** media. #207 UI4-23: media.
- **Dónde:** Inspector de reactor · `block_inspector.py:494-515`, `:550-560`
- **Qué pasa:** El rótulo «Reactividad» se corta en la barra lateral y 30 de 35 nombres de reacción no caben (#204 contó «unos 30» en su UI4-17). La insignia de confianza guarda los colores al importar el módulo y queda crema en oscuro.
- **Debería:** Nombres completos e insignia del tema.
- **Sugerencia:** Dejar saltar de línea el nombre y leer los tokens al pintar.
- **Captura:** [`ui4_34_reactividad.png`](capturas/ui4_34_reactividad.png)
- **Estado:** vigente.

```python
nueva("dark", ejemplo="methanol"); p = abrir("R-101", "reactividad")
r = next(l for l in p._sidebar._items["reactividad"].findChildren(QW.QLabel) if l.text().startswith("React")); print("rótulo pide", r.sizeHint().width(), "tiene", r.width())
from block_inspector import ConfidenceBadge
nom = [l for l in p.findChildren(QW.QLabel) if " · " in l.text() and l.text().startswith("R0")]; c = [l for l in nom if l.fontMetrics().horizontalAdvance(l.text()) > l.width()]
print("nombres cortados", len(c), "de", len(nom), [(l.text()[:40], l.fontMetrics().horizontalAdvance(l.text()), l.width()) for l in c if l.text().startswith("R006")])
print("insignia MEDIA en oscuro", ConfidenceBadge.PALETTE["media"], "· tema", tokens.TOK["amber"], tokens.TOK["amber_bg"])
```

Salida obtenida:

```text
rótulo pide 79 tiene 68
nombres cortados 30 de 35 [('R006 · Oxidación de SO2 a SO3 (proceso d', 361, 234)]
insignia MEDIA en oscuro ('#b8841a', '#f4ecd1', 'MEDIA') · tema #d8aa3a #2e2618
```

#### U4-35 · «Ajustar» solo encuadra equipos y deja corrientes fuera

- **Gravedad:** media. #204 UI4-25: media.
- **Dónde:** Lienzo · `flowsheet_qt.py:5947-5969` (`zoom_fit`)
- **Qué pasa:** El encuadre se calcula con los equipos; las corrientes que salen de ese rectángulo quedan cortadas. Hoy queda una en cada ejemplo probado. #204 contó 3 en `methanol`; ese número no se reprodujo (sección 6).
- **Debería:** Encuadra equipos y corrientes.
- **Sugerencia:** Unir también los `StreamItem` al rectángulo.
- **Captura:** [`ui4_11_paleta_perdida.png`](capturas/ui4_11_paleta_perdida.png)
- **Estado:** vigente.

```python
for e in ("methanol", "talara", "lazo_vapor_lacteo"):
    nueva(ejemplo=e, resolver=False)
    for cuando in ("al cargar", "tras Ajustar"):
        if cuando == "tras Ajustar": win.view.zoom_fit(); pump()
        z = win.view.mapToScene(win.view.viewport().rect()).boundingRect()
        fuera = [i.model.name for i in win.scene.stream_items.values() if not z.contains(i.sceneBoundingRect())]; print(e, cuando, len(fuera), "corrientes con parte fuera", fuera[:4])
```

Salida obtenida:

```text
methanol al cargar 1 corrientes con parte fuera ['S-purge']
methanol tras Ajustar 1 corrientes con parte fuera ['S-purge']
talara al cargar 1 corrientes con parte fuera ['C-gasolina-mezclada-sin-octano-certificado']
talara tras Ajustar 1 corrientes con parte fuera ['C-gasolina-mezclada-sin-octano-certificado']
lazo_vapor_lacteo al cargar 1 corrientes con parte fuera ['S-202 revaporizado al LP']
lazo_vapor_lacteo tras Ajustar 1 corrientes con parte fuera ['S-202 revaporizado al LP']
```

### Gravedad baja

#### U4-36 · Franja blanca entre la barra superior y el lienzo en oscuro

- **Gravedad:** baja. #207 UI4-11: media; #204 UI4-26: baja. No estorba ninguna tarea: es acabado, así que queda en baja.
- **Dónde:** Ventana principal · `flowsheet_qt.py:6018-6032`
- **Qué pasa:** El contenedor desplazable mide 60 px y la barra 52. La diferencia deja ver el fondo del sistema, igual que la esquina de las barras de desplazamiento.
- **Debería:** El color de la barra.
- **Sugerencia:** Pintar el contenedor con el fondo de la barra; ver U4-13.
- **Captura:** [`ui4_15_tabla_en_vivo.png`](capturas/ui4_15_tabla_en_vivo.png), [`ui4_12_talara_17_por_ciento.png`](capturas/ui4_12_talara_17_por_ciento.png)
- **Estado:** vigente.

```python
nueva("dark", ejemplo="methanol"); im = win.grab().toImage(); s = win._topbar_scroll; y0 = s.mapTo(win, QtCore.QPoint(0, 0)).y()
col = [im.pixelColor(300, y).name() for y in range(y0, y0 + s.height() + 4)]; print("contenedor", s.height(), "barra", win.editor_topbar.height(), "· filas #efefef:", col.count("#efefef"))
v = win.view; e = v.mapTo(win, QtCore.QPoint(v.width() - 4, v.height() - 4)); print("esquina de las barras", im.pixelColor(e).name(), "· barra superior", tokens.TOK["bg_elev"], "· lienzo", tokens.TOK["canvas_bg"])
```

Salida obtenida:

```text
contenedor 60 barra 52 · filas #efefef: 8
esquina de las barras #efefef · barra superior #1f1b16 · lienzo #221d15
```

#### U4-37 · El tipo de muchos equipos sale como «BLOCK»

- **Gravedad:** baja. #207 UI4-22: media; #204 UI4-29: baja. El rótulo no informa, pero el tipo completo está al lado: es rotulado, baja.
- **Dónde:** Inspector de equipo · `block_inspector.py:191-206` y `:808`
- **Qué pasa:** La función que elige el rótulo no conoce caldera, trampa, reductora, atemperador, desaireador, válvula de alivio, mirilla y otros. Es la misma falla que B7 cerró para turbinas y compresores. Los nombres de 7 letras o más se cortan en el cuadro central de 56 px.
- **Debería:** El rótulo de su categoría y el nombre entero.
- **Sugerencia:** Leer el rótulo de la categoría de `EQUIPMENT_DATA`.
- **Captura:** [`ui4_37_trampa_block.png`](capturas/ui4_37_trampa_block.png)
- **Estado:** vigente.

```python
import block_inspector as bi, equipment_costs as ec
b = [t for t in ec.EQUIPMENT_DATA if bi._type_short(t) == "BLOCK"]; print(len(b), "de", len(ec.EQUIPMENT_DATA), "tipos salen como BLOCK"); print(sorted(b))
nueva(ejemplo="lazo_vapor_lacteo", resolver=False); q = next(l for l in abrir("ST-107")._streams.findChildren(QW.QLabel) if l.text() == "ST-107" and l.width() == 56)
for n in [b.name for b in win.fs.blocks.values() if len(b.name) >= 6 and not getattr(b, "auto_aux", False)]:
    w = q.fontMetrics().horizontalAdvance(n)
    if w > 56: print(n, "pide", w, "tiene 56")
```

Salida obtenida:

```text
29 de 67 tipos salen como BLOCK
['Attemperator — spray', 'Boiler — fire tube', 'Boiler — water tube', 'Centrifuge — decanter', 'Centrifuge — disc stack', 'Cooling tower — induced draft', 'Cooling tower — natural draft', 'Crystallizer', 'Cyclone — gas/solid', 'Deaerator — tray', 'Decanter — …
PSV-101 pide 60 tiene 56
PSV-102 pide 60 tiene 56
PRV-101 pide 60 tiene 56
PRV-102 pide 60 tiene 56
DSH-101 pide 62 tiene 56
PSV-103 pide 60 tiene 56
PSV-201 pide 60 tiene 56
ST-EV101 pide 67 tiene 56
FG-EV101 pide 69 tiene 56
ST-EV102 pide 67 tiene 56
FG-EV102 pide 69 tiene 56
```

#### U4-38 · Quedan textos en inglés, internos o sin tilde

- **Gravedad:** baja. #207 UI4-25: baja; #204 UI4-30: baja.
- **Dónde:** Toda la interfaz · `editor_chrome.py:1051`, `flowsheet_qt.py:7812`, `equipment_sizing.py:1039-1058`, `flowsheet_consistency_audit.py:1075`, `solver_report.py:484`, `dynamic_network_dialog.py:49-204`, `equipment_costs.py:450`, `data/equipos_a_pedido.json:5`
- **Qué pasa:** Inglés: BLOCK, COLUMN, Sizing, Utility, spec/auto, INTERNAL/FEED/PRODUCT/WASTE, «convergido con warnings», «datos stale», «Pan», «Heat integration», «read-only», «Cash flow», «ORIGEN · src», «OK», «Cancel», Auto-size («Old», «New», «in range», «clamped»), «two_phase» en la mirilla. Internos: «Editá econ_defaults.py», «supuesto_A3.1_curva_valvula_alivio». Sin tilde: «Duracion», «Metodo», «Fluido comun», «sinteticos», «recirculacion», «masicos», «cinetica», «SIN CATALOGO COMERCIAL», «tamano», «diseno». «Ver 1 corrientes» para avisos que no son corrientes. El fragmento comprueba una muestra; «datos stale», «sinteticos» y «two_phase» en pantalla no se volvieron a buscar.
- **Debería:** Español completo.
- **Sugerencia:** Una pasada de textos e instalar la traducción de Qt al español.
- **Captura:** [`ui4_33_perfil_economico.png`](capturas/ui4_33_perfil_economico.png), [`ui4_03_puerto_inspector.png`](capturas/ui4_03_puerto_inspector.png)
- **Estado:** vigente.

```python
import re, equipment_sizing as es
nueva(ejemplo="methanol"); vistos = set(textos(win.editor_topbar)); dialogos.clear(); win.action_autosize(); vistos |= set(dialogos[-1].findChild(QW.QTextEdit).toPlainText().split())
win.action_econ_profile(); vistos |= set(textos(dialogos[-1])) | set(textos(dialogos[-1], QW.QPushButton)); p = corriente("S-2"); vistos |= set(textos(p)) | set(textos(p, QW.QPushButton))
from economics_panel import EconomicsPanel; d = EconomicsPanel(win.fs, win); d.show(); pump(); vistos |= set(textos(d)) | set(textos(d, QW.QPushButton)) | {g.title() for g in d.findChildren(QW.QGroupBox)}
from dynamic_network_dialog import DynamicNetworkDialog; r = DynamicNetworkDialog(win); r.show(); pump(); vistos |= set(textos(r)) | {c.itemText(i) for c in r.findChildren(QW.QComboBox) for i in range(c.count())}
for b in ("convergido con warnings", "Old", "New", "clamped", "OK", "Cancel", "INTERNAL", "ORIGEN · src", "Heat integration:", "Perfil económico activo (read-only)", "Cash flow", "Duracion (s)", "Metodo", "Dos circuitos con recirculacion"): print(b, "→", any(b in v for v in vistos))
for f in ("flowsheet_consistency_audit.py", "dynamic_network_dialog.py", "solver_report.py", "equipment_costs.py", "economizer.py", "datasheet.py", "steam_trap.py", "flowsheet_qt.py"):
    for i, l in enumerate(open(f, encoding="utf-8"), 1):
        if re.search("rendimientos masicos|sinteticos|Ver \\{n\\} corrientes|supuesto_A3.1_curva|SIN CATALOGO|Editá econ_defaults|two_phase[\"'].*Fase", l): print(f"{f}:{i}", l.strip()[:90])
```

Salida obtenida:

```text
convergido con warnings → True
Old → True
New → True
clamped → True
OK → True
Cancel → True
INTERNAL → True
ORIGEN · src → True
Heat integration: → True
Perfil económico activo (read-only) → True
Cash flow → True
Duracion (s) → True
Metodo → True
Dos circuitos con recirculacion → True
flowsheet_consistency_audit.py:1075 message=f"{block.name}: rendimientos masicos especificados; no predicen cinetica, equilibr
dynamic_network_dialog.py:263 self.status_label.setText("Cambios pendientes de simular. Las exportaciones corresponden a
solver_report.py:484 toggle = QPushButton(f"▸ Ver {n} corrientes")
solver_report.py:497 else f"▸ Ver {n} corrientes"))
equipment_costs.py:450 source="supuesto_A3.1_curva_valvula_alivio"),
flowsheet_qt.py:7812 "'Análisis económico →'.  Editá econ_defaults.py para más fino."))
```

#### U4-39 · La misma cantidad se escribe con formatos distintos

- **Gravedad:** baja. #204 UI4-31: baja.
- **Dónde:** `stream_inspector.py:1528`, `:1737`; `steam_trap.py:107`; `inspector_evidence.py`
- **Qué pasa:** Un mismo caudal de `talara` aparece como «498,750.000», «4.988e+05» y «498 750». En `methanol` conviven «14,000 t/a», «14 000 tm/año» y «1.4e+04 tm/año». El coeficiente de Napier es «51,45» en Modo especial y «51,5» en Diagnóstico. #207 lo registró dentro de su UI4-24.
- **Debería:** Un solo formato.
- **Sugerencia:** Un solo formateador en `flowsheet_units`.
- **Captura:** [`ui4_28_dof_cortado.png`](capturas/ui4_28_dof_cortado.png)
- **Estado:** vigente.

```python
import re
sin = lambda t: re.sub("<[^>]+>", "", t)
nueva(ejemplo="methanol"); p = corriente("S-1", "propiedades"); print("S-1, inspector:", sorted({t for t in textos(p) if re.match(r"14\D?000", t)}), "· informe:", [t[:40] for t in [x.text() for x in dialogos[-1].findChildren(QW.QLabel)] if "S-1  →" in t][:1])
nueva(ejemplo="talara"); s = st("C1c-feed-DP1"); print(s.name, s.mass_flow)
p = abrir("T-101", "identidad"); print("  tarjeta del equipo:", [sin(t)[-19:] for t in textos(p) if "988e" in sin(t)][:1])
for k in ("ficha", "diagnostico"): p._switch_section(k); pump(); print(" ", k, sorted({m for t in textos(p) for m in re.findall(r"498\D?750[^ ]* ?[a-z/ñ]*|4\.98[^ ]* [a-z/ñ]*", sin(t))}))
p = corriente(s.name, "propiedades"); print("  inspector de corriente:", sorted({t for t in textos(p) if re.match(r"498\D?750", t)}))
nueva(ejemplo="lazo_vapor_lacteo")
for k in ("especial", "diagnostico"): print("ST-107", k, [re.findall(r"51[.,]\d+", t) for t in textos(abrir("ST-107", k)) if re.search(r"51[.,]\d", t)])
```

Salida obtenida:

```text
S-1, inspector: ['14 000 tm/año', '14,000 t/a', '14\u202f000'] · informe: ['·  S-1  →  1.4e+04 tm/año']
C1c-feed-DP1 498750.0
  tarjeta del equipo: [' ṁ 4.988e+05 tm/año']
  ficha ['4.988e+05 tm/año']
  diagnostico ['4.988e+05 tm/año', '498,750.000', '498750.0']
  inspector de corriente: ['498,750 t/a', '498\u202f750']
ST-107 especial [['51,45']]
ST-107 diagnostico [['51,5']]
```

#### U4-40 · Las etiquetas no se leen al ajustar los ejemplos grandes

- **Gravedad:** baja. #207 UI4-27: baja.
- **Dónde:** Lienzo · `flowsheet_qt.py:5947-5969`
- **Qué pasa:** El tamaño baja con el zoom sin límite inferior. El tag queda por debajo de 7 px en 13 de los 66 ejemplos: 2,3 px en `talara`, 2,9 en `industrial` y `lazo_vapor_lacteo`, 3,0 en `hno3`. #207 anotó 13 de 66 y 3,4 px en `lazo_vapor_lacteo`.
- **Debería:** Al menos 7 px, o un rótulo de tamaño fijo.
- **Sugerencia:** Mostrar un rótulo de tamaño fijo al pasar el ratón, u ocultar las etiquetas secundarias.
- **Captura:** [`ui4_12_talara_17_por_ciento.png`](capturas/ui4_12_talara_17_por_ciento.png)
- **Estado:** vigente.

```python
# CENSO=1 recorre los 66 ejemplos (unos 25 s); sin eso, una muestra
lista = EJEMPLOS if os.environ.get("CENSO") else ["methanol", "talara", "lazo_vapor_lacteo", "steam_turbine"]
nueva(); h = {}
for e in lista:
    win.action_load_example(e); win.view.zoom_fit(); z = win.view._zoom
    tam = [t.font().pointSizeF() if t.font().pointSizeF() > 0 else t.font().pixelSize() * .75 for b in win.scene.block_items.values() for t in b.childItems() if hasattr(t, "font") and (getattr(t, "text", lambda: "")() or getattr(t, "toPlainText", lambda: "")()) == b.model.name]
    if tam: h[e] = round(max(tam) * 96 / 72 * z, 1)
print(len([v for v in h.values() if v < 7]), "de", len(h), "con el tag bajo 7 px:", dict(sorted(h.items(), key=lambda t: t[1])[:6]))
```

Salida obtenida:

```text
2 de 4 con el tag bajo 7 px: {'talara': 2.3, 'lazo_vapor_lacteo': 2.9, 'methanol': 10.1, 'steam_turbine': 52.4}
```

#### U4-41 · Hay parches de fondo y piezas que no siguen el tema

- **Gravedad:** baja. #207 UI4-28: baja; #204 UI4-27: baja; #204 UI4-28: baja.
- **Dónde:** Unidad del campo `block_inspector.py:270-275`; cabezal de servicio `pfd_symbols.py:901-925`; tarjeta de compresión `block_inspector.py:1591-1600`; informe `solver_report.py:268-310`
- **Qué pasa:** La unidad se pinta con otro fondo que el campo. Los rótulos SUP/RET del cabezal de servicio tienen los colores fijos en el SVG y quedan claros en oscuro. El estilo de los contenedores baja a sus hijos y deja líneas bajo el titular del informe y parches en el diagrama T-Q. En una turbina aparece un «Diagrama de compresión» vacío.
- **Debería:** Fondos del tema, y ninguna tarjeta que no aplica.
- **Sugerencia:** Fondo transparente en la unidad, selectores por nombre y tokens en el SVG.
- **Captura:** [`ui4_41_cabezal_servicio.png`](capturas/ui4_41_cabezal_servicio.png), [`ui4_08_leche_gloria_error.png`](capturas/ui4_08_leche_gloria_error.png), [`ui4_10_termo_recortado.png`](capturas/ui4_10_termo_recortado.png)
- **Estado:** vigente.

```python
nueva("dark", ejemplo="methanol"); i = next(b for b in win.scene.block_items.values() if b.model.name == "HDR-shell")
win.view.resetTransform(); win.view.scale(2, 2); win.view.centerOn(i); pump(); im = win.view.viewport().grab(win.view.mapFromScene(i.sceneBoundingRect()).boundingRect()).toImage()
c = collections.Counter(im.pixelColor(x, y).name() for x in range(im.width()) for y in range(im.height())); print("HDR-shell:", [(k, n) for k, n in c.most_common(2)], "· lienzo", tokens.TOK["canvas_bg"])
nueva(ejemplo="steam_turbine"); p = abrir("TB-101", "termo"); print([t for t in textos(p) if "compres" in t.lower()])
for k in ("P_op_bar", "duty"):
    f = p._fields[k]; g = win.grab().toImage(); m = lambda w, x: g.pixelColor(w.mapTo(win, QtCore.QPoint(x, 3))).name(); print(k, "fondo del valor", m(f._input, 3), "· de la unidad", m(f._unit_lbl, 1))
```

Salida obtenida:

```text
HDR-shell: [('#f6eadf', 2053), ('#dfe9f6', 2029)] · lienzo #221d15
['Diagrama de compresión', '◌ el bloque no es un compresor/ventilador']
P_op_bar fondo del valor #eef1ff · de la unidad #ffffff
duty fondo del valor #f3efe5 · de la unidad #ffffff
```

#### U4-42 · La tabla de corrientes corta el origen y el destino

- **Gravedad:** baja. #204 UI4-32: baja.
- **Dónde:** Tabla de corrientes · `streams_table.py:293-320`
- **Qué pasa:** A 1280 px se corta casi la mitad de las rutas («R-101.alimenta…»). A 1920 px caben todas. La segunda parte del hallazgo original, el zoom sobre la paleta, va en U4-26.
- **Debería:** Ruta entera o recorte con «…» y texto de ayuda.
- **Sugerencia:** Recorte por el centro y la ruta completa en el texto de ayuda.
- **Captura:** [`ui4_15_tabla_en_vivo.png`](capturas/ui4_15_tabla_en_vivo.png)
- **Estado:** vigente.

```python
for ancho in (1280, 1400, 1920):
    nueva(ancho=ancho, ejemplo="methanol"); t = win.streams_dock; t.show(); pump(); ls = [l for l in t._rows_host.findChildren(QW.QLabel) if "." in l.text() and l.font().family().endswith("Mono") and any(l.text().startswith(b.name + ".") for b in win.fs.blocks.values())]
    c = [l for l in ls if l.fontMetrics().horizontalAdvance(l.text()) > l.width()]; print(ancho, len(c), "rutas cortadas de", len(ls), [(l.text(), l.fontMetrics().horizontalAdvance(l.text()), l.width()) for l in c[:3]])
```

Salida obtenida:

```text
1280 15 rutas cortadas de 33 [('E-101.tube_out', 109, 108), ('R-101.alimentacion', 140, 108), ('R-101.producto', 109, 108)]
1400 7 rutas cortadas de 33 [('R-101.alimentacion', 140, 136), ('E-102T.proceso_out', 140, 123), ('V-101.alimentacion', 140, 123)]
1920 0 rutas cortadas de 33 []
```

#### U4-43 · El combo «Tipo» de la trampa no tiene el estilo del resto

- **Gravedad:** baja. #207 UI4-29: baja.
- **Dónde:** Inspector de trampa · `block_inspector.py:2332-2338`
- **Qué pasa:** Se crea un `QComboBox` sin estilo junto a campos que sí lo tienen.
- **Debería:** El combo común.
- **Sugerencia:** Usar el combo común del inspector.
- **Captura:** [`ui4_37_trampa_block.png`](capturas/ui4_37_trampa_block.png)
- **Estado:** vigente.

```python
nueva("dark", ejemplo="lazo_vapor_lacteo"); p = abrir("ST-107", "especial")
print("Tipo de la trampa:", repr(p._extras["trap_type"].styleSheet())); p = abrir("ST-107", "utility"); print("control, combo de Utility:", len(p._extras["heat_source"].styleSheet()), "caracteres de estilo")
```

Salida obtenida:

```text
Tipo de la trampa: ''
control, combo de Utility: 646 caracteres de estilo
```

#### U4-44 · Varios controles miden menos de 24 px

- **Gravedad:** baja. #207 UI4-30: baja.
- **Dónde:** `stream_inspector.py:1292`, `block_inspector.py:1794`; casillas de los inspectores; botones del título de «Corrientes»
- **Qué pasa:** Quitar componente mide 22×22, los botones de flotar y cerrar el panel de corrientes 18×14, y las casillas de 18 a 20 px de alto.
- **Debería:** 24×24 (WCAG 2.2, 2.5.8, que admite excepciones por separación).
- **Sugerencia:** Ampliar el área activa sin agrandar el icono.
- **Estado:** vigente.

```python
nueva(ejemplo="methanol"); r = collections.Counter()
for p, ks in ((abrir("R-101"), ("identidad", "reactividad", "predictor")), (corriente("S-2"), ("composicion", "hidraulica"))):
    for k in ks:
        p._sidebar._on_click(k); p._switch_section(k); pump()
        for b in p.findChildren(QW.QAbstractButton):
            if b.isVisible() and min(b.width(), b.height()) < 24: r[type(p).__name__[:6], type(b).__name__, b.text()[:14], b.width(), b.height()] += 1
win.streams_dock.show(); pump(); r.update(("botones del título de Corrientes", b.objectName(), "", b.width(), b.height()) for b in win.streams_dock.findChildren(QW.QAbstractButton) if b.objectName().startswith("qt_dockwidget"))
for k, n in r.most_common(): print(n, "×", *k)
```

Salida obtenida:

```text
2 × Stream QToolButton ✕ 22 22
1 × Stream QCheckBox Composición fi 327 20
1 × Stream QCheckBox Tratar como tu 199 18
1 × botones del título de Corrientes qt_dockwidget_floatbutton  18 14
1 × botones del título de Corrientes qt_dockwidget_closebutton  18 14
```

#### U4-45 · Los botones de solo icono no tienen nombre accesible

- **Gravedad:** baja. #207 UI4-31: baja.
- **Dónde:** Paleta, zoom y barra superior · `editor_chrome.py`
- **Qué pasa:** Dependen del texto de ayuda, y Qt entrega un nombre vacío a la capa de accesibilidad. No se probó con un lector de pantalla.
- **Debería:** Cada botón se anuncia por su nombre.
- **Sugerencia:** Asignar con `setAccessibleName` el mismo texto de la ayuda.
- **Estado:** vigente.

```python
nueva(); b = [x for w in (win._palette_widget, win._zoom_widget, win.editor_topbar) for x in w.findChildren(QW.QAbstractButton)]; i = [x for x in b if not x.text().strip()]
print("botones de solo icono", len(i), "· con nombre accesible", sum(bool(x.accessibleName()) for x in i)); print({f: open(f, encoding="utf-8").read().count("setAccessibleName") for f in ("editor_chrome.py", "block_inspector.py", "stream_inspector.py")})
q = [QtGui.QAccessible.queryAccessibleInterface(x).text(QtGui.QAccessible.Name) for x in i]; print("nombre que Qt entrega al lector:", q[:4])
```

Salida obtenida:

```text
botones de solo icono 13 · con nombre accesible 0
{'editor_chrome.py': 0, 'block_inspector.py': 0, 'stream_inspector.py': 0}
nombre que Qt entrega al lector: ['', '', '', '']
```

#### U4-46 · Textos tenues en la bienvenida

- **Gravedad:** baja. #207 UI4-32: baja.
- **Dónde:** Bienvenida · `welcome_qt.py:200-203`, `:341-344`
- **Qué pasa:** Los textos secundarios casi no se distinguen en oscuro, y en claro tampoco llegan al mínimo.
- **Debería:** 4,5:1.
- **Sugerencia:** Se corrige con U4-30.
- **Estado:** vigente.

```python
from welcome_qt import WelcomeWindow
for t in ("dark", "light"):
    nueva(t); w = WelcomeWindow(); w.resize(1100, 760); w.show(); pump()
    print(t, [(l.text()[:24], contraste(l)) for l in w.findChildren(QW.QLabel) if l.text().startswith(("v0.4", "Empezá con un", "RECIENTES", "Recientes"))]); w.hide()
```

Salida obtenida:

```text
dark [('v0.4 · IBM Plex', (1.77, '#4a4438', '#1f1b16')), ('RECIENTES', (3.32, '#6f6759', '#16130f')), ('Empezá con un ejemplo ↓', (2.86, '#6f6759', '#26211b'))]
light [('v0.4 · IBM Plex', (2.1, '#bab2a3', '#ffffff')), ('RECIENTES', (3.06, '#948a7c', '#f6f3ec')), ('Empezá con un ejemplo ↓', (2.91, '#948a7c', '#f1ede4'))]
```

## 5. Contradicciones resueltas

Ninguna auditoría negaba un hallazgo de la otra. Se contradecían en estos datos, y
cada uno se volvió a medir.

| Tema | #207 | #204 | Qué se sostiene |
|---|---|---|---|
| Diálogos en oscuro (U4-14) | Nueva reacción y OPEX extras son ilegibles o casi | Fuera de Preferencias, «las demás ventanas se leen» | #207. El título de Nueva reacción está a 1,07:1 y el texto de OPEX extras a 2,41:1. Perfil económico sí se lee (18,26:1). |
| Contraste de Parámetros (U4-13) | 1,13:1 | 1,23:1 | #207. El fondo dibujado es `#16130f`. #204 calculó con `#1f1b16`, que es el fondo de la barra de estado, donde sí da 1,23:1. |
| Pie de la corriente en imperial (U4-32) | El pie va en lb/h | No lo menciona | Ninguno: el pie sigue en tm/año. Lo que pasa a lb/h es la tira origen-destino. |
| Botón «−» por encima del zoom máximo (U4-12) | «−» sí responde | No lo menciona | Solo en parte: por encima de 3,45 un paso no alcanza a volver a 3,00 y «−» también se rechaza. Pasa en `centrifuge`, `letdown`, `blower`, `steam_turbine` y `axial_compressor`. |
| Ancho del panel de corriente (U4-24) | 778 px | 755 px | Los dos: depende de la corriente (778 con `S-3`, 755 con `S-1`). |
| Alto mínimo con dos inspectores (U4-25) | 1134 px | 1189 px | Los dos: E-102 con `S-3` da 1134, y E-101 con `S-1`, 1189. |
| Campo recortado de K-101 (U4-10) | No lo menciona | Duty «79.287» y ΔP «0.300» | Las cifras son de otros campos: en K-101, 79.287 es el ΔP y el duty es 741.8. El −0.300 es el ΔP de E-101, que a 1400 px cabe. El recorte sí ocurre en K-101. |
| Alto mínimo del tanque (U4-27) | 272 px | No lo menciona | 560 px, porque el diálogo fija ese mínimo. |
| Aviso de grados de libertad en R-101 (U4-28) | Se corta | No lo menciona | Depende del alto: a 820 px solo se corta con la tabla de corrientes abierta. |
| Recorrido con Tab (U4-18) | Nunca llega a las secciones | De los campos pasa a Cancelar y Guardar | Coinciden en lo que importa: en 40 pulsaciones ninguna sección recibe el foco. Entre los campos y Cancelar el foco pasa antes por la barra superior y el lienzo. |

## 6. No confirmado

- **Desborde del panel de corriente a 1280 px (U4-24).** #204 midió 224–255 px en
  Identidad y 316–335 en Propiedades. Con el código actual y tres ejemplos salen de
  20 a 156 y de 100 a 248; tampoco se llegó a esas cifras con el código de `eda2553`
  y la pantalla de 800×800 que usa `offscreen` por omisión. El desborde existe; esas
  cifras no.
- **Tres corrientes fuera de cuadro en `methanol` (U4-35).** Sale una, también en
  `eda2553`. Con la tabla de corrientes abierta son cuatro.
- **Paleta que se desplaza (U4-11) en un escritorio real.** El mecanismo es de Qt,
  pero solo se vio en `offscreen`.
- **Rótulo de payback sobre la barra (U4-29), insignias de duty en kW (U4-32) y
  algunos textos de U4-38.** Se conservan como los registró #204 (y #207 en U4-38), sin
  volver a comprobarlos.
- **DOF de corriente «0 specs · 4 libre(s)» en ámbar con el sistema resuelto** (#204
  §8). Puede ser intencional: cuenta las especificaciones de esa corriente.
- **S-condensado E-107** (#204 §8) figura LIQ a 184,1 °C y 10,5 bar, mientras la
  saturación a 10,51 bar es 182,1 °C. Es la temperatura de saturación a 11,0 bar, la
  presión que trae el JSON; la ventana baja la presión y no la temperatura. Parece
  del ejemplo o del motor, no de la interfaz.

## 7. Cobertura

**Recorrido.** Lienzo en ambos temas con `industrial`, `talara`,
`lazo_vapor_lacteo`, `boiler_ft` y `methanol`; carga, ajuste y estado del solver en
los 66 ejemplos; inspectores de turbina, compresor, reactor, intercambiador, columna,
equipos de vapor y corriente; tabla de corrientes; Economía antes y después de
calcular; informe del solver; grados de libertad; Preferencias, Perfil económico,
OPEX extras, Auto-size, Nueva reacción, tanque y red transitorios, y bienvenida.

**No recorrido.** Windows y macOS reales, con su gestor de ventanas y su tema
oscuro; lectores de pantalla; escalas fraccionarias fuera de 1,5 y varios monitores;
arrastre real con ratón, menús desplegados y atajos, salvo Tab, deshacer y rehacer;
exportaciones y «Registrar revisión»; resultados de la red transitoria y de una
calibración; contenido de las plantillas; densidades compacta y amplia, y acentos
distintos de Teal.

**Revisado sin problema por las auditorías originales** (no se repitió). No hay
etiquetas montadas entre sí en `talara` (145), `lazo_vapor_lacteo` (59), `methanol`
(24) ni `hda_full` (61). Los estados llevan símbolo además de color. A 1920×1080 con
escala 1,5 la paleta y los diálogos caben. El Diagnóstico de los equipos de vapor
concuerda con sus corrientes. Validar DOF de `talara` da 86/86. El inspector de
corriente se ve bien si se abre ya en oscuro. La simulación del tanque por omisión
termina en t = 3600 s y dibuja sus curvas sin recortes.

**Ya registrado que sigue vivo.** El cuerpo claro del informe del solver en oscuro
(ROADMAP D3.4) es la misma dependencia de U4-14. El hueco vertical de la bienvenida
está en `AUDITORIA_UI_3.md`.

## 8. Equivalencias

Cada hallazgo original está en un solo hallazgo nuevo. La última columna señala
partes menores que se citan en otro.

### PR #207

| Original | Gravedad original | Nuevo | Notas |
|---|---|---|---|
| UI4-01 | alta | U4-04 |  |
| UI4-02 | alta | U4-03 |  |
| UI4-03 | alta | U4-11 |  |
| UI4-04 | alta | U4-12 |  |
| UI4-05 | alta | U4-10 |  |
| UI4-06 | alta | U4-13 |  |
| UI4-07 | alta | U4-15 |  |
| UI4-08 | alta | U4-18 |  |
| UI4-09 | media | U4-31 |  |
| UI4-10 | media | U4-13 |  |
| UI4-11 | media | U4-36 |  |
| UI4-12 | media | U4-14 |  |
| UI4-13 | media | U4-23 |  |
| UI4-14 | media | U4-24 |  |
| UI4-15 | media | U4-25 |  |
| UI4-16 | media | U4-26 |  |
| UI4-17 | media | U4-27 |  |
| UI4-18 | media | U4-28 |  |
| UI4-19 | media | U4-29 |  |
| UI4-20 | media | U4-30 |  |
| UI4-21 | media | U4-33 |  |
| UI4-22 | media | U4-37 |  |
| UI4-23 | media | U4-34 |  |
| UI4-24 | media | U4-32 | formatos numéricos, también en U4-39 |
| UI4-25 | baja | U4-38 |  |
| UI4-26 | baja | U4-21 |  |
| UI4-27 | baja | U4-40 |  |
| UI4-28 | baja | U4-41 |  |
| UI4-29 | baja | U4-43 |  |
| UI4-30 | baja | U4-44 |  |
| UI4-31 | baja | U4-45 |  |
| UI4-32 | baja | U4-46 |  |

### PR #204

| Original | Gravedad original | Nuevo | Notas |
|---|---|---|---|
| UI4-01 | crítica | U4-05 |  |
| UI4-02 | crítica | U4-02 |  |
| UI4-03 | crítica | U4-01 |  |
| UI4-04 | crítica | U4-06 |  |
| UI4-05 | crítica | U4-07 |  |
| UI4-06 | alta | U4-08 |  |
| UI4-07 | alta | U4-09 |  |
| UI4-08 | alta | U4-10 |  |
| UI4-09 | alta | U4-11 |  |
| UI4-10 | alta | U4-13 |  |
| UI4-11 | alta | U4-14 |  |
| UI4-12 | alta | U4-16 |  |
| UI4-13 | alta | U4-17 |  |
| UI4-14 | alta | U4-12 |  |
| UI4-15 | media | U4-19 |  |
| UI4-16 | media | U4-20 |  |
| UI4-17 | media | U4-23 | panel de corriente en U4-24, reacciones en U4-34 |
| UI4-18 | media | U4-25 | ancho del panel en U4-24 |
| UI4-19 | media | U4-29 |  |
| UI4-20 | media | U4-32 |  |
| UI4-21 | media | U4-21 |  |
| UI4-22 | media | U4-22 |  |
| UI4-23 | media | U4-18 |  |
| UI4-24 | media | U4-30 |  |
| UI4-25 | media | U4-35 |  |
| UI4-26 | baja | U4-36 |  |
| UI4-27 | baja | U4-41 |  |
| UI4-28 | baja | U4-41 |  |
| UI4-29 | baja | U4-37 |  |
| UI4-30 | baja | U4-38 | precios del perfil en U4-33 |
| UI4-31 | baja | U4-39 |  |
| UI4-32 | baja | U4-42 | zoom sobre la paleta en U4-26 |

## 9. Tareas propuestas

Son propuestas de agrupación, en orden sugerido. No están en el roadmap.

- **Edición segura.** Cada guardado es un paso de deshacer; cambiar de sección no
  descarta; cancelar no altera nada; cerrar y abrir preguntan; guardar recuerda la
  ruta (U4-01, 06, 07, 20).
- **Guardar lo que se escribió.** Un solo lector de números con coma decimal y
  validación; puertos y extremos libres sin cambios ocultos; una prueba que abra y
  guarde cada corriente de los 66 ejemplos (U4-02, 03, 04).
- **Caudal editable en el inspector de corriente** (U4-05).
- **La pantalla dice lo que dice el motor.** Avisos de auxiliares aparte,
  intercambiadores activos, cruce térmico en el informe, motivo real del T-Q, presión
  declarada o por omisión, y título y estado del diagrama visible (U4-08, 09, 17, 19,
  21, 22).
- **Paleta de Qt según el tema.** Una `QPalette` global con los tokens (U4-13, 14,
  36).
- **Cambio de tema en vivo y piezas con color fijo** (U4-15, 16, 34, 41, 43).
- **Lienzo.** Paleta y zoom fijos, límites de zoom que no traben, encuadre con
  corrientes, etiquetas legibles y paleta en pantallas bajas (U4-11, 12, 26, 35, 40).
- **Inspectores que caben.** Ancho de los campos numéricos, desborde horizontal,
  ancho del panel de corriente, dos paneles a la vez y aviso de grados de libertad
  (U4-10, 23, 24, 25, 28).
- **Teclado, foco y accesibilidad** (U4-18, 31, 44, 45).
- **Contraste de los tokens secundarios** (U4-30, 46).
- **Unidades y formato numérico únicos** (U4-32, 33, 39).
- **Economía y diálogos en pantallas chicas** (U4-27, 29).
- **Textos y rótulos en español** (U4-37, 38, 42).

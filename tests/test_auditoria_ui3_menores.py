"""tests/test_auditoria_ui3_menores.py — auditoría UI 3, §4.3 «Menores».

Un test (o un grupo chico) por ítem del Frente B del roadmap (B1–B8).
Como en `tests/test_auditoria_ui3_superficies.py`, lo de layout se
prueba MIDIENDO y lo de comportamiento ejerciendo el widget real.
Capturas antes/después: `tools/capturas_frente_b.py`.
"""
import os
import sys

import pytest

_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")

import tokens

# Ancho que recibe una tarjeta del Diagnóstico con el inspector a su
# ancho por defecto (mismo valor que test_auditoria_ui3_superficies).
_ANCHO_TARJETA = 280


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def tema_restaurado():
    previo = tokens._PREFS["theme"]
    yield
    tokens.apply_preferences(theme=previo)
    tokens._PrefsBus.emit()


@pytest.fixture(scope="module")
def spec_atomos(app):
    import examples_registry as reg
    import flowsheet_solver as fsv
    import inspector_evidence as ev
    fs = reg.load_example("sulfuric")
    fsv.solve(fs)
    r = next(b for b in fs.blocks.values() if b.name == "R-101")
    return ev.atom_balance_book_spec(r, fs)


# ─────────────── B1 · IN/OUT del balance de átomos se apilan ───────────────

def test_b1_balance_de_atomos_cabe_en_la_tarjeta(app, spec_atomos):
    """Las cajas IN/OUT lado a lado pedían 300-337 px contra los 280 de
    la tarjeta: el Diagnóstico scrolleaba de costado.  Bajo ~360 px se
    apilan; con espacio vuelven a ir lado a lado.

    Lo que queda —la fila de totales, ~296 px por la grilla del bundle
    (1.05 · .8 · .8 · .62 · 40 px)— no es de B1 y está anotado en el
    roadmap: acá se exige que la procedencia ya no sea la que manda."""
    from PySide6.QtWidgets import QBoxLayout
    from book_table import AtomBalanceCard
    w = AtomBalanceCard(spec_atomos)
    bloques = [w.layout().itemAt(i).widget()
               for i in range(w.layout().count())]
    provs = [b.layout().itemAt(1).widget() for b in bloques
             if b.layout() is not None and b.layout().count() == 2
             and b.layout().itemAt(1).widget().layout() in w._prov_lays]
    assert provs, "no se encontraron las cajas de procedencia"
    for prov in provs:
        assert prov.minimumSizeHint().width() <= _ANCHO_TARJETA, \
            f"IN/OUT exigen {prov.minimumSizeHint().width()} px"
    totales = max(b.layout().itemAt(0).widget().minimumSizeHint().width()
                  for b in bloques if b.layout() is not None
                  and b.layout().count() == 2
                  and b.layout().itemAt(1).widget() in provs)
    assert w.minimumSizeHint().width() <= max(totales, _ANCHO_TARJETA) + 2
    w.resize(_ANCHO_TARJETA, w.sizeHint().height())
    w.show()
    app.processEvents()
    assert w._prov_lays
    assert all(pg.direction() == QBoxLayout.TopToBottom
               for pg in w._prov_lays)
    w.resize(480, w.sizeHint().height())
    app.processEvents()
    assert all(pg.direction() == QBoxLayout.LeftToRight
               for pg in w._prov_lays)
    w.close()


# ─────────────── B2 · la nota de Wang-Henke no muestra internos ───────────────

def test_b2_nota_wang_henke_sin_nombre_interno():
    """La nota decía «misma fuente de datos: _wh_result»: un atributo
    privado de Python impreso para el estudiante."""
    import types
    import distillation_wanghenke as wh
    import inspector_evidence as ev
    comps = ["benzene", "toluene"]
    r = wh.wang_henke(comps, [0.5, 0.5], F=10.0 / 3600.0, T_feed_K=380.0,
                      P_bar=1.013, N=8, feed_stage=4, D_over_F=0.5,
                      R=1.8, max_iter=80)
    r.update(feed_stage=4, _comps=comps)
    b = types.SimpleNamespace(_wh_result=r, column_LK="benzene",
                              column_HK="toluene", column_active=True)
    spec = ev.wh_stage_book_spec(b, None)
    visibles = [spec["note"], spec["source"], spec["kicker"]] + \
        [str(v) for _k, v in spec["context"]]
    assert not any("_wh_result" in t for t in visibles), visibles
    assert "Wang-Henke" in spec["note"]


# ─────────────── B3 · hx_inspector: edición, unidad y horas ───────────────

def _textos(w):
    from PySide6.QtWidgets import QAbstractButton, QLabel
    return ([l.text() for l in w.findChildren(QLabel)]
            + [b.text() for b in w.findChildren(QAbstractButton)])


@pytest.fixture(scope="module")
def whb_methanol(app):
    """(fs, E-102) de `methanol`: WHB packaged, correlación Sinnott."""
    from export_examples import _headless_mocks
    _headless_mocks()
    import examples_registry as reg
    import flowsheet_solver as fsv
    fs = reg.load_example("methanol")
    fsv.solve(fs)
    return fs, next(b for b in fs.blocks.values() if b.name == "E-102")


def test_b3_badge_y_tarjeta_citan_la_misma_edicion(app, whb_methanol):
    """El badge de Economía decía «Sinnott 2024» y la tarjeta WHB
    «Sinnott '19».  La edición citada en equipment_costs es la 6ª de
    Sinnott & Towler (2019); Turton es la 5ª (2018)."""
    import equipment_costs as ec
    import hx_inspector as hx
    fs, b = whb_methanol
    assert ec.EQUIPMENT_DATA[b.eq_type]["source"].startswith("Sinnott_2019")
    fila = hx.make_correlation_badges(b, None)
    badge = " ".join(fila.findChildren(hx.CorrelationBadge)[0]
                     .text().split())
    vm = hx.build_hx_viewmodel(b, fs)
    tarjeta = _textos(hx.WHBSubcomponent(vm["whb"], None))
    assert badge == "Sinnott 2019", badge
    assert "Sinnott 2019" in tarjeta, tarjeta
    assert not any("2024" in t or "'19" in t for t in tarjeta + [badge])
    # y Turton cita el año de su `source` (Turton_2018_AppA)
    assert hx.EDICION_CORRELACION["turton"] in \
        ec.EQUIPMENT_DATA["Heat exch. — fixed tube"]["source"]


def test_b3_rango_whb_con_unidad_y_horas_del_sistema(app, whb_methanol):
    """El rango «5 000 – 50 000» no decía en qué; y el vapor exportado
    usaba 8000 h/año contra las 8760 del sistema de unidades."""
    import flowsheet_units as funits
    import hx_inspector as hx
    fs, b = whb_methanol
    vm = hx.build_hx_viewmodel(b, fs)
    w = vm["whb"]
    assert w["steam_exported_t_y"] == pytest.approx(
        w["steam_kg_per_h"] * funits.HOURS_PER_YEAR / 1000.0)
    textos = [t.replace("⁠", "")
              for t in _textos(hx.WHBSubcomponent(w, None))]
    assert any(t.startswith("Rango ") and t.endswith("(kg/h)")
               for t in textos), textos


# ─────────────── B4 · header de RigorousBlock por teclado ───────────────

def _vm_hx():
    return {"dTlm": 38.5, "F": 1.0, "U_eff": 900.0, "approach": 16.0,
            "dT_min": 10.0, "data_source": "partial_from_utility_range",
            "n_shell": 1, "n_tube": 2, "service": "condensación de vapor",
            "T_h_in": 260.0, "T_h_out": 200.0, "T_c_in": 184.0,
            "T_c_out": 184.0, "duty": -305.5, "warnings": [], "whb": None,
            "is_cross": False}


@pytest.mark.parametrize("tecla", ["Key_Return", "Key_Enter", "Key_Space"])
def test_b4_header_riguroso_enfocable_y_con_teclado(app, tecla):
    """El header colapsable solo respondía al clic: sin foco de Tab, sin
    Enter/Espacio y sin tooltip que dijera qué hace."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    import hx_inspector as hx
    rb = hx.RigorousBlock(_vm_hx())
    rb.show()
    app.processEvents()
    hd = rb._hd
    assert hd.focusPolicy() & Qt.TabFocus, "el header no entra con Tab"
    assert hd.toolTip().startswith("Mostrar")
    assert not rb._body.isVisible()
    QTest.keyClick(hd, getattr(Qt, tecla))
    assert rb._body.isVisible(), f"{tecla} no abre el bloque"
    assert hd.toolTip().startswith("Ocultar")
    QTest.keyClick(hd, getattr(Qt, tecla))
    assert not rb._body.isVisible()
    # el clic sigue funcionando
    QTest.mouseClick(hd, Qt.LeftButton)
    assert rb._body.isVisible()
    rb.close()


def test_b4_foco_usa_el_estilo_de_foco_del_inspector():
    """El foco se pinta con los tokens del foco de los campos del
    inspector (bg_mute + borde accent), no con un estilo nuevo."""
    import hx_inspector as hx
    rb = hx.RigorousBlock(_vm_hx())
    qss = rb._hd.styleSheet()
    foco = qss.split(":focus", 1)[1]
    assert tokens.TOK["accent"] in foco and tokens.TOK["bg_mute"] in foco


# ─────────────── B5 · book_table sin la familia escrita a mano ───────────────

def test_b5_book_table_no_hardcodea_la_fuente():
    """Las fichas IN/OUT y el «A = …» escribían «IBM Plex Mono» literal
    en vez de pasar por los tokens: sin el fallback de pfd_fonts."""
    import book_table
    with open(book_table.__file__, encoding="utf-8") as f:
        src = f.read()
    assert "IBM Plex" not in src


def test_b5_fichas_moleculares_usan_la_familia_del_token(app, spec_atomos):
    from PySide6.QtWidgets import QLabel
    from book_table import AtomBalanceCard
    fam = tokens.qfont(tokens.FONT_VALUE).family()
    w = AtomBalanceCard(spec_atomos)
    chips = [l for l in w.findChildren(QLabel) if "font-family" in l.text()]
    assert chips
    assert all(f"font-family:'{fam}'" in l.text() for l in chips)
    pesos = [l for l in w.findChildren(QLabel) if l.text().startswith("A = ")]
    assert pesos and all(l.font().family() == fam for l in pesos)


# ─────────────── B6 · chip «auto» legible en oscuro ───────────────

def _luminancia(c):
    def lin(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return (0.2126 * lin(c.red()) + 0.7152 * lin(c.green())
            + 0.0722 * lin(c.blue()))


def _contraste(a, b):
    la, lb = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@pytest.mark.parametrize("tema", ["dark", "light"])
@pytest.mark.parametrize("estado", ["auto", "spec"])
def test_b6_chip_del_campo_tiene_contraste(app, tema_restaurado, tema,
                                           estado):
    """El chip «auto» pintaba un blanco al 50 % sobre auto_bg: en oscuro
    eso es gris, y el texto ink_mute quedaba gris sobre gris (~1,2:1).
    Se mide sobre el render real: fondo muestreado del chip contra la
    tinta del texto, ≥ 4,5:1 (WCAG AA, texto chico)."""
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QWidget, QVBoxLayout
    tokens.apply_preferences(theme=tema)
    tokens._PrefsBus.emit()
    from block_inspector import SpecField
    host = QWidget()
    host.setStyleSheet(f"background:{tokens.TOK['bg_elev']};")
    lay = QVBoxLayout(host)
    f = SpecField("38.7", "kW", state=estado)
    lay.addWidget(f)
    host.resize(300, 60)
    host.show()
    app.processEvents()
    assert "rgba(" not in f.styleSheet(), "color literal fuera de tokens"
    t = f._toggle
    img = t.grab().toImage()
    fondo = img.pixelColor(6, t.height() // 2 - 3)
    tinta = QColor(tokens.TOK["ink_mute"])
    assert _contraste(fondo, tinta) >= 4.5, \
        f"{tema}/{estado}: {fondo.name()} vs {tinta.name()} " \
        f"= {_contraste(fondo, tinta):.2f}:1"
    host.close()


# ─────────────── B7 · el chip de tipo no llama «PUMP» a todo ───────────────

@pytest.mark.parametrize("eq_type,esperado", [
    ("Turbine — steam", "TURBINE"),
    ("Turbine — gas (axial)", "TURBINE"),
    ("Turbine — radial expander", "TURBINE"),
    ("Compressor — centrifugal", "COMPRESSOR"),
    ("Pump — centrifugal", "PUMP"),
])
def test_b7_chip_de_tipo(eq_type, esperado):
    import block_inspector as bi
    assert bi._type_short(eq_type) == esperado


def test_b7_header_de_tb101_no_dice_pump(app):
    """Sobre el inspector real: el header de TB-101 (steam_turbine)."""
    from export_examples import _headless_mocks
    _headless_mocks()
    import examples_registry as reg
    import flowsheet_solver as fsv
    from block_inspector import BlockInspectorPanel
    fs = reg.load_example("steam_turbine")
    fsv.solve(fs)
    b = next(x for x in fs.blocks.values() if x.name == "TB-101")
    panel = BlockInspectorPanel()
    panel.load_block(b, fs, lambda: None)
    panel.resize(520, 700)
    panel.show()
    app.processEvents()
    chip = panel._header._chip
    assert chip.text() == "TURBINE"
    # el chip se lee entero en el header
    assert chip.width() >= chip.fontMetrics().horizontalAdvance(chip.text())
    panel.close()


# ─────────────── B8 · combo comercial agrupado por marca ───────────────

def _combo_tb101(app):
    from export_examples import _headless_mocks
    _headless_mocks()
    import examples_registry as reg
    import flowsheet_solver as fsv
    from block_inspector import BlockInspectorPanel
    fs = reg.load_example("steam_turbine")
    fsv.solve(fs)
    b = next(x for x in fs.blocks.values() if x.name == "TB-101")
    b.equipo_comercial = ""
    panel = BlockInspectorPanel()
    panel.load_block(b, fs, lambda: None)
    panel.show()
    panel._switch_section("ficha")
    app.processEvents()
    return panel, panel._extras["equipo_comercial"]


def test_b8_combo_comercial_agrupado_por_marca(app):
    """Las 12 turbinas de vapor (Siemens Energy y Elliott Group) iban en
    una lista plana.  Ahora cada marca abre con un rótulo no elegible y
    sus modelos van todos juntos debajo."""
    import datasheet as ds
    panel, cb = _combo_tb101(app)
    entradas = ds.entradas_para("Turbine — steam")
    marcas = list(dict.fromkeys(e["marca"] for e in entradas))
    assert len(marcas) >= 2
    rotulos = [i for i in range(1, cb.count())
               if not cb.model().item(i).isEnabled()]
    assert [cb.itemText(i).split(" · ")[0] for i in rotulos] == \
        [m.upper() for m in marcas]
    for k, i in enumerate(rotulos):
        assert not cb.model().item(i).isSelectable()
        assert cb.itemData(i) is None
        fin = rotulos[k + 1] if k + 1 < len(rotulos) else cb.count()
        modelos = [cb.itemData(j) for j in range(i + 1, fin)]
        assert modelos and all(m.startswith(marcas[k] + "|")
                               for m in modelos)
        assert cb.itemText(i).endswith(f"· {len(modelos)}")
    # el rótulo de marca usa la tipografía de kicker del sistema
    f = cb.model().item(rotulos[0]).font()
    assert f.pointSizeF() == tokens.FONT_LABEL[1]
    panel.close()


def test_b8_el_teclado_salta_los_rotulos(app):
    """Con flechas no se puede caer en un rótulo de marca."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    panel, cb = _combo_tb101(app)
    cb.setFocus()
    cb.setCurrentIndex(0)
    for _ in range(cb.count()):
        QTest.keyClick(cb, Qt.Key_Down)
        assert cb.model().item(cb.currentIndex()).isEnabled(), \
            f"quedó en el rótulo «{cb.currentText()}»"
    panel.close()

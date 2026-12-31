"""A5.2 — pane «Ahorro de vapor» del panel económico.

El pane muestra lo que calcula steam_savings.py (A5.1), sin cálculos
propios: indicadores del lazo, las seis medidas con su ahorro en USD/año
y en % del combustible (aislamiento «no re-resuelto»), los supuestos, y un
mensaje claro cuando el flowsheet no tiene lazo.  Colores solo de los
tokens del tema, en claro y en oscuro; miles sin coma.
"""
import os
import re

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QWidget

import examples_registry as reg
import steam_savings as ss
import tokens
from steam_savings_pane import SteamSavingsPane, MSG_SIN_LAZO, _num
from econ_widgets import FinancialTable
from econ_richview import EconRichView

_app = QApplication.instance() or QApplication([])

_HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")


@pytest.fixture(scope="module")
def lacteo():
    """Pane de lazo_vapor_lacteo calculado una vez (~15 s)."""
    tokens.apply_preferences(theme="light")
    fs = reg.load_example("lazo_vapor_lacteo")
    pane = SteamSavingsPane(get_flowsheet=lambda: fs)
    comp = pane.calcular_sync()
    assert comp is not None and comp.get("base") is not None
    return fs, pane, comp


def _textos(w):
    out = [lb.text() for lb in w.findChildren(QLabel)]
    for t in w.findChildren(FinancialTable):
        m = t.model()
        for r in range(m.rowCount()):
            for c in range(m.columnCount()):
                out.append(m.item(r, c).text())
    return out


def test_pane_muestra_indicadores_de_steam_savings(lacteo):
    _fs, pane, comp = lacteo
    i = comp["base"]["ind"]
    esperado = {
        "eta": _num(100 * i["eta"], 2),
        "retorno": _num(i["retorno_pct"], 1),
        "makeup": _num(i["makeup_pct"], 1),
        "purga": _num(i["purga_pct"], 1),
        "flash": _num(i["flash_recuperado_kgh"], 2),
        "costo": _num(i["costo_vapor_usd_t"], 2),
    }
    for k, v in esperado.items():
        assert pane.cards[k]._value == v, k
    # % de retorno sobre el vapor generado (decisión de Karma).
    assert i["retorno_pct"] == pytest.approx(
        100 * i["retorno_kgh"] / i["vapor_kgh"])
    assert pane.cards["retorno"]._unit == "% del vapor"
    assert pane.cards["costo"]._unit == "USD/t"
    # Valores de referencia del lácteo (docs/A5_AHORRO_VAPOR.md §2).
    assert pane.cards["costo"]._value == "15.35"
    assert pane.cards["eta"]._value == "94.23"


def test_pane_muestra_las_seis_medidas(lacteo):
    _fs, pane, comp = lacteo
    comb0 = comp["base"]["ind"]["combustible_kgh"]
    filas = {k: (et, ah, pct) for k, et, ah, pct in pane.filas_medidas}
    assert len(filas) == 6
    for f in comp["medidas"]:
        et, ah, pct = filas[f["clave"]]
        assert ah == _num(f["ahorro_usd_a"], 0)
        assert pct == _num(100 * f["dcombustible_kgh"] / comb0, 2)
        if f["clave"] == "aislamiento":
            assert et.endswith("no re-resuelto")
        else:
            assert "no re-resuelto" not in et
            assert et.endswith(f["estado_base"])
    # La tabla visible tiene exactamente esas celdas.
    m = pane.tabla_medidas.model()
    assert m.rowCount() == 6
    assert [m.item(r, 1).text() for r in range(6)] == \
        [ah for _k, _e, ah, _p in pane.filas_medidas]


def test_supuestos_visibles(lacteo):
    _fs, pane, _comp = lacteo
    txt = " | ".join(_textos(pane))
    assert "1 USD/t" in txt                       # agua de reposición
    assert "95 %" in txt                          # retorno con la medida
    assert "1/16 in" in txt                       # trampa fallada
    assert "10 m" in txt                          # tramo por cabezal


def test_miles_sin_coma(lacteo):
    _fs, pane, comp = lacteo
    ahorros = [ah for _k, _e, ah, _p in pane.filas_medidas]
    # Hay ahorros de miles de USD/año y se escriben con espacio.
    assert any(re.fullmatch(r"\d \d{3}", a) for a in ahorros), ahorros
    for t in _textos(pane):
        assert not re.search(r"\d,\d{3}", t), t
    assert _num(106837.2, 0) == "106 837"
    assert _num(1234567.891, 2) == "1 234 567.89"


def _colores_fuera_de_tokens(w):
    validos = {v.lower() for v in tokens.TOK.values()
               if isinstance(v, str) and v.startswith("#")}
    malos = []
    for x in [w] + w.findChildren(QWidget):
        ss_txt = x.styleSheet() or ""
        assert "rgb(" not in ss_txt and "rgba(" not in ss_txt, ss_txt
        for h in _HEX.findall(ss_txt):
            if h.lower() not in validos:
                malos.append((type(x).__name__, h))
    return malos


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_colores_solo_de_tokens(lacteo, tema):
    _fs, pane, _comp = lacteo
    try:
        tokens.apply_preferences(theme=tema)
        tokens._PrefsBus.emit()
        _app.processEvents()
        assert pane.cards                      # se re-renderizó con datos
        assert _colores_fuera_de_tokens(pane) == []
    finally:
        tokens.apply_preferences(theme="light")
        tokens._PrefsBus.emit()


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_sin_lazo_mensaje_claro(tema):
    try:
        tokens.apply_preferences(theme=tema)
        fs = reg.load_example("methanol")
        assert ss.detectar_lazo(fs) is None
        pane = SteamSavingsPane(get_flowsheet=lambda: fs)
        assert pane.tiene_lazo is False
        txt = " | ".join(_textos(pane))
        assert MSG_SIN_LAZO in txt
        assert "no tiene lazo de vapor" in MSG_SIN_LAZO
        assert pane.btn_calc.isHidden() or not pane._bar.isVisibleTo(pane)
        assert not pane.findChildren(FinancialTable)
        assert _colores_fuera_de_tokens(pane) == []
        pane.calcular()                          # no hace nada
        assert not pane.calculando()
    finally:
        tokens.apply_preferences(theme="light")


def test_calcular_en_hilo_no_bloquea(monkeypatch, lacteo):
    """«Calcular» corre el comparador en un QThread sobre una copia; el
    resultado llega por señal y repinta el pane."""
    fs, _pane, comp = lacteo
    llamados = []

    def _falso(f):
        llamados.append(f)
        return comp
    monkeypatch.setattr(ss, "comparar", _falso)
    pane = SteamSavingsPane(get_flowsheet=lambda: fs)
    assert pane.last_comp is None
    pane.calcular()
    assert pane.calculando()
    assert not pane.btn_calc.isEnabled()
    pane._worker.wait(10000)
    for _ in range(20):
        _app.processEvents()
        if not pane.calculando():
            break
    assert not pane.calculando()
    assert pane.last_comp is comp
    assert pane.btn_calc.isEnabled()
    assert llamados and llamados[0] is not fs     # trabaja sobre una copia
    assert pane.cards["costo"]._value == _num(
        comp["base"]["ind"]["costo_vapor_usd_t"], 2)


def test_pane_en_el_panel_economico():
    """El pane vive en el panel económico como 8.º ítem del sidebar."""
    from economics_panel import EconomicsPanel
    p = EconomicsPanel(reg.load_example("lazo_vapor_lacteo"))
    rv = p._rich
    assert rv._tabs.count() == 8
    assert rv._side._labels[EconRichView.PANE_VAPOR].text().strip() \
        .endswith("Vapor")
    rv.set_pane(EconRichView.PANE_VAPOR)
    assert rv._tabs.currentIndex() == EconRichView.PANE_VAPOR
    assert p._vapor_pane in rv.findChildren(SteamSavingsPane)
    # Sin vapor_widget, la vista sigue con sus 7 panes.
    assert EconRichView(None)._tabs.count() == 7

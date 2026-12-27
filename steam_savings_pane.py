"""steam_savings_pane.py — pane «Ahorro de vapor» del panel económico
(roadmap A5.2).

Presentación pura de ``steam_savings.py`` (A5.1): no recalcula nada.

  · Indicadores del lazo: eficiencia de caldera, % de retorno sobre el
    vapor generado, % de makeup y de purga, vapor flash y costo del vapor
    en USD/t.
  · Tabla de las seis medidas: ahorro en USD/año y en % del combustible.
    El aislamiento va marcado «no re-resuelto» (es una correlación).
  · Supuestos visibles: precio del agua, retorno con la medida, orificio
    de la trampa fallada y tramo desnudo por cabezal, leídos del módulo.
  · Sin lazo de vapor: un mensaje y nada más.

Las medidas re-resuelven copias del flowsheet (10 a 35 s), así que el
cálculo es diferido: botón «Calcular», como el pane Monte Carlo, y corre
en un QThread sobre una copia (el patrón de los diálogos transitorios),
para no congelar la interfaz.  ``calcular_sync`` hace lo mismo en el hilo
principal (pruebas y capturas).

Estilo: tarjetas de evidencia, MetricCard/MetricGrid y FinancialTable del
panel económico; color desde tokens.TOK en caliente, suscrito a _PrefsBus.
Números con el patrón del repo para la UI: punto decimal y miles con
espacio (``f"{x:,.0f}".replace(",", " ")``, como streams_table y
flowsheet_units), nunca con coma.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (QWidget, QLabel, QVBoxLayout, QHBoxLayout,
                               QPushButton, QApplication)

from tokens import _PrefsBus, qfont, FONT_UI, FONT_HINT
from inspector_widgets import _tok, MetricCard, MetricGrid
from econ_widgets import FinancialTable


def _num(x, dec=2):
    """Número para la UI: punto decimal, miles con espacio (sin coma)."""
    if x is None:
        return "—"
    return f"{float(x):,.{dec}f}".replace(",", " ")


MSG_SIN_LAZO = ("Este flowsheet no tiene lazo de vapor: ninguna caldera "
                "(Boiler — fire/water tube) con salida de vapor de agua "
                "pura.  No hay indicadores ni medidas de ahorro.")


class _ComparadorTask(QThread):
    """steam_savings.comparar sobre una copia del flowsheet."""
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, fs, parent=None):
        super().__init__(parent)
        self._fs = copy.deepcopy(fs)

    def run(self):
        try:
            import steam_savings as ss
            self.completed.emit(ss.comparar(self._fs))
        except Exception as exc:                     # pragma: no cover
            self.failed.emit(f"{type(exc).__name__}: {exc}")


def supuestos():
    """Filas (etiqueta, valor) de los supuestos de steam_savings."""
    import steam_savings as ss
    try:
        prec = ss.precios()
    except Exception:                                # pragma: no cover
        prec = {"agua_usd_t": ss.PRECIO_AGUA_DEFAULT,
                "combustible_usd_t": None, "electricidad_usd_kwh": None,
                "perfil": "—"}
    ret = 100.0 * ss.RetornarCondensado.retorno_objetivo
    d_mm = ss.RepararTrampas.orificio_mm
    d_in = d_mm / 25.4
    frac = f"1/{round(1.0 / d_in):d} in" if d_in > 0 else "—"
    return [
        ("Agua de reposición (supuesto)", f"{_num(prec['agua_usd_t'], 0)} USD/t"),
        ("Retorno de condensado con la medida (supuesto)",
         f"{_num(ret, 0)} %"),
        ("Trampa fallada abierta: orificio (supuesto)",
         f"{frac} ({_num(d_mm, 2)} mm)"),
        ("Tramo sin aislar por cabezal (supuesto)",
         f"{_num(ss.L_TRAMO_M, 0)} m"),
        (f"Combustible, gas natural (perfil {prec['perfil']})",
         f"{_num(prec['combustible_usd_t'], 0)} USD/t"),
        (f"Electricidad (perfil {prec['perfil']})",
         f"{_num(prec['electricidad_usd_kwh'], 2)} USD/kWh"),
    ]


def _fit_height(tbl):
    """La tabla muestra todas sus filas sin barra propia (el pane ya
    scrollea)."""
    tbl.resizeRowsToContents()
    h = tbl.horizontalHeader().height() + 2 * tbl.frameWidth() + 2
    for r in range(tbl.model().rowCount()):
        h += tbl.rowHeight(r)
    tbl.setFixedHeight(h)
    tbl.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return tbl


class SteamSavingsPane(QWidget):
    """Pane huésped de EconRichView.  ``get_flowsheet`` devuelve el
    Flowsheet vivo; el pane trabaja siempre sobre copias."""
    computed = Signal()

    def __init__(self, get_flowsheet, parent=None):
        super().__init__(parent)
        self._get_fs = get_flowsheet
        self._worker = None
        self.last_comp = None
        self.last_error = None
        self.tiene_lazo = self._detectar()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        self._root = root
        self._intro = QLabel(
            "Indicadores del lazo de vapor y seis medidas de ahorro "
            "(steam_savings.py).  Cada medida, salvo el aislamiento, "
            "re-resuelve una copia del flowsheet: el cálculo tarda de 10 "
            "a 35 s.  Ahorro = costo(sin) − costo(con).")
        self._intro.setWordWrap(True)
        self._intro.setFont(qfont(FONT_HINT))
        root.addWidget(self._intro)
        bar = QHBoxLayout(); bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(10)
        self.btn_calc = QPushButton("Calcular")
        self.btn_calc.setCursor(Qt.PointingHandCursor)
        self.btn_calc.setFont(qfont(FONT_UI))
        self.btn_calc.clicked.connect(self.calcular)
        bar.addWidget(self.btn_calc)
        self.lbl_status = QLabel("Presioná «Calcular» para comparar las "
                                 "medidas.")
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setFont(qfont(FONT_HINT))
        bar.addWidget(self.lbl_status, stretch=1)
        self._bar = QWidget(); self._bar.setLayout(bar)
        root.addWidget(self._bar)
        self._body = QWidget()
        self._body_lay = QVBoxLayout(self._body)
        self._body_lay.setContentsMargins(0, 0, 0, 0)
        self._body_lay.setSpacing(12)
        root.addWidget(self._body)
        root.addStretch(1)
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._esperar_hilo)
        _PrefsBus.signal().connect(self._on_theme)
        self._render()

    # ── estado ────────────────────────────────────────────────────────
    def _detectar(self):
        try:
            import steam_savings as ss
            return ss.detectar_lazo(self._get_fs()) is not None
        except Exception:                            # pragma: no cover
            return False

    def calculando(self):
        return self._worker is not None

    def calcular(self):
        """Lanza el comparador en un hilo, sobre una copia."""
        if self._worker is not None or not self.tiene_lazo:
            return
        self.btn_calc.setEnabled(False)
        self.lbl_status.setText("Calculando… re-resolviendo las variantes "
                                "del lazo (10 a 35 s).")
        w = _ComparadorTask(self._get_fs(), self)
        w.completed.connect(self._on_completed)
        w.failed.connect(self._on_failed)
        w.finished.connect(self._on_finished)
        self._worker = w
        w.start()

    def calcular_sync(self):
        """Lo mismo que «Calcular», en el hilo principal."""
        import steam_savings as ss
        try:
            comp = ss.comparar(copy.deepcopy(self._get_fs()))
        except Exception as exc:                     # pragma: no cover
            self._on_failed(f"{type(exc).__name__}: {exc}")
            return None
        self._on_completed(comp)
        return comp

    def _on_completed(self, comp):
        self.last_comp = comp
        self.last_error = None
        if comp.get("base") is None:
            self.tiene_lazo = False
        self._render()
        self.computed.emit()

    def _on_failed(self, msg):
        self.last_error = msg
        self._render()

    def _on_finished(self):
        w, self._worker = self._worker, None
        if w is not None:
            w.deleteLater()
        self.btn_calc.setEnabled(self.tiene_lazo)

    def _esperar_hilo(self):
        if self._worker is not None:
            self._worker.wait()

    def _on_theme(self):
        try:
            self._render()
        except RuntimeError:                         # widget ya destruido
            pass

    # ── render ────────────────────────────────────────────────────────
    def _clear_body(self):
        while self._body_lay.count():
            it = self._body_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def _render(self):
        from econ_richview import _evidence_card, _placeholder
        self._clear_body()
        self._intro.setStyleSheet(f"color:{_tok('ink_mute')};")
        self.lbl_status.setStyleSheet(f"color:{_tok('ink_soft')}; "
                                      f"font-style:italic;")
        if not self.tiene_lazo:
            self._intro.setVisible(False)
            self._bar.setVisible(False)
            self.sin_lazo_label = _placeholder(MSG_SIN_LAZO)
            self._body_lay.addWidget(self.sin_lazo_label)
            return
        self._intro.setVisible(True)
        self._bar.setVisible(True)
        if self.last_error:
            self.lbl_status.setText(f"Error al calcular: {self.last_error}")
            self.lbl_status.setStyleSheet(f"color:{_tok('danger')};")
        comp = self.last_comp
        if comp and comp.get("base"):
            self._render_resultados(comp, _evidence_card)
        elif not self.last_error and self._worker is None:
            self.lbl_status.setText("Presioná «Calcular» para comparar las "
                                    "medidas.")
        # Supuestos: visibles siempre, antes y después de calcular.
        rows = [{"cells": [a, b]} for a, b in supuestos()]
        tbl = _fit_height(FinancialTable(headers=["Supuesto", "Valor"],
                                         rows=rows))
        self._body_lay.addWidget(_evidence_card(
            "Supuestos del comparador", [("steam_savings.py", "neutral")],
            tbl))
        nota = QLabel("Fuentes del U.S. DOE (Steam Tip Sheets) citadas de "
                      "memoria, sin página: ver docs/A5_AHORRO_VAPOR.md §5.")
        nota.setWordWrap(True)
        nota.setFont(qfont(FONT_HINT))
        nota.setStyleSheet(f"color:{_tok('ink_mute')}; font-style:italic;")
        self._body_lay.addWidget(nota)

    def _render_resultados(self, comp, _evidence_card):
        rb = comp["base"]
        i = rb["ind"]
        self.lbl_status.setText(
            f"Caso base re-resuelto: estado {rb['estado']} · cierre "
            f"{rb['cierre']['cierre']}.")
        # Indicadores
        grid = MetricGrid()
        eta_sub = ("supuesta: el flowsheet no tiene humos"
                   if i["eta_supuesta"] else
                   f"PCI, por chimenea · directa "
                   f"{_num(None if i['eta_directa'] is None else 100 * i['eta_directa'], 2)} %")
        cards = [
            ("eta", "Eficiencia de caldera", _num(100 * i["eta"], 2), "%",
             "warn" if i["eta_supuesta"] else "auto", eta_sub),
            ("retorno", "Retorno de condensado", _num(i["retorno_pct"], 1),
             "% del vapor", "auto",
             f"{_num(i['retorno_kgh'], 1)} de {_num(i['vapor_kgh'], 1)} "
             f"kg/h generados"),
            ("makeup", "Makeup", _num(i["makeup_pct"], 1),
             "% de la alim.", "auto", f"{_num(i['makeup_kgh'], 1)} kg/h"),
            ("purga", "Purga", _num(i["purga_pct"], 1), "% de la alim.",
             "auto", f"{_num(i['purga_kgh'], 1)} kg/h"),
            ("flash", "Vapor flash recuperado",
             _num(i["flash_recuperado_kgh"], 2), "kg/h", "auto",
             f"venteado {_num(i['flash_venteado_kgh'], 2)} kg/h"),
            ("costo", "Costo del vapor", _num(i["costo_vapor_usd_t"], 2),
             "USD/t", "accent",
             f"{_num(i['costo_total_usd_a'], 0)} USD/año en total"),
        ]
        self.cards = {}
        for key, lab, val, unit, st, sub in cards:
            c = MetricCard(key=key, label=lab, value=val, unit=unit,
                           state=st, sub=sub)
            self.cards[key] = c
            grid.add(c)
        badges = [(f"solver {rb['estado']}",
                   "ok" if rb["estado"] == "ok" else "warn"),
                  (f"caldera {i['caldera']}", "neutral")]
        self._body_lay.addWidget(_evidence_card(
            "Indicadores del lazo · caso base", badges, grid))
        # Medidas
        comb0 = i["combustible_kgh"]
        rows = []
        self.filas_medidas = []
        for f in comp["medidas"]:
            if f["estado_base"] == "no aplica":
                etiqueta = f"{f['nombre']} · no aplica"
                ah = pct = "—"
            else:
                marca = ("no re-resuelto"
                         if f["modelo"] != "re-resuelto"
                         else f["estado_base"])
                etiqueta = f"{f['nombre']} · {marca}"
                ah = _num(f.get("ahorro_usd_a"), 0)
                p = (100.0 * f["dcombustible_kgh"] / comb0
                     if comb0 and f.get("dcombustible_kgh") is not None
                     else None)
                pct = _num(p, 2)
            rows.append({"cells": [etiqueta, ah, pct]})
            self.filas_medidas.append((f["clave"], etiqueta, ah, pct))
        self.tabla_medidas = _fit_height(FinancialTable(
            headers=["Medida · en el caso base", "Ahorro (USD/año)",
                     "% del combustible"], rows=rows))
        self._body_lay.addWidget(_evidence_card(
            "Medidas de ahorro · sin medida / con medida",
            [("6 medidas", "info")], self.tabla_medidas))
        n = QLabel("«presente»: el caso base ya tiene la medida y la "
                   "variante «sin» se la quita; «ausente»: la variante "
                   "«con» se la pone.  «no re-resuelto»: el aislamiento va "
                   "por correlación (convección natural + radiación), "
                   "porque el solver no tiene pérdidas de calor en "
                   "tuberías.  Cada medida se evalúa sola contra el caso base: "
                   "los ahorros no se suman.")
        n.setWordWrap(True)
        n.setFont(qfont(FONT_HINT))
        n.setStyleSheet(f"color:{_tok('ink_mute')}; font-style:italic;")
        self._body_lay.addWidget(n)


__all__ = ["SteamSavingsPane", "MSG_SIN_LAZO", "supuestos"]

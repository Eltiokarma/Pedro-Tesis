"""
BLOCK INSPECTOR — rediseño hi-fi del BlockEditDialog (PySide6).

Reemplaza el QFormLayout plano del antiguo BlockEditDialog por un panel
slide-out con header, streams strip, sidebar contextual, content
scrolleable y footer con live preview de CAPEX/OPEX.

Átomos:
  · SpecField    — input con tres estados (spec / auto / empty)
                   bg azul cobalto, gris cálido o punteado.  Reemplaza
                   el patrón `QLineEdit + QCheckBox(🔒)` del dialog antiguo.
  · StreamPill   — pildora read-only de un stream conectado.
  · StreamsStrip — fila IN → [block] → OUT.
  · ReactionRow  — fila clickable con id, ecuación, ΔH chip, badge confianza.
  · DofIndicator — semáforo de DOF en el bottom del sidebar.

Composición:
  · BlockInspectorPanel — el widget con todo el layout.
  · BlockInspectorDock  — QDockWidget contenedor (slide-out a la derecha
                          del flowsheet, no modal).

El dock se construye una sola vez y se reusa via show_for(block, fs, ...).
"""

from __future__ import annotations

import copy
from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, Signal, QSize, QEvent
from PySide6.QtGui import (
    QColor, QFont, QPalette, QPainter, QPen, QBrush, QFontMetrics,
    QPixmap, QIcon,
)
from PySide6.QtWidgets import (
    QWidget, QDockWidget, QHBoxLayout, QVBoxLayout, QFormLayout, QGridLayout,
    QLabel, QLineEdit, QPushButton, QToolButton, QFrame, QScrollArea,
    QSizePolicy, QSpacerItem, QComboBox, QTextEdit, QMessageBox, QCheckBox,
    QButtonGroup, QApplication, QStyle,
)

import pfd_fonts
import equipment_costs as eq
# El inspector muestra magnitudes del solver, que son canónicas: la
# unidad que se pinta la decide el sistema de unidades activo, no el
# formateo de cada f-string (auditoría UI 3 §2.1).
import flowsheet_units as funits


# ════════════════════════════════════════════════════════
#  TOKENS — promovidos a tokens.py (artboard 1a del rediseño)
# ════════════════════════════════════════════════════════
# La paleta TOK, los temas/acentos/densidades, el bus de preferencias y
# su persistencia viven ahora en tokens.py — fuente canónica del sistema
# de diseño.  Este módulo re-exporta los mismos objetos por
# compatibilidad con los imports históricos (`from block_inspector
# import TOK, _PrefsBus, ...`).

import tokens as _tokens
from tokens import (
    TOK, PANEL_W, PANEL_MIN, dock_default_width,
    qfont, FONT_TITLE, FONT_UI, FONT_VALUE, FONT_HINT, FONT_LABEL,
    THEME_LIGHT, THEME_DARK, ACCENTS, ACCENTS_DARK, DENSITIES,
    current_prefs, apply_preferences, _PrefsBus, _PREFS, _PREFS_PATH,
    load_prefs_from_disk, save_prefs_to_disk,
)


def __getattr__(name):
    # ROW_PAD / SECT_GAP se re-vinculan en tokens.apply_preferences;
    # delegamos el acceso para que block_inspector.ROW_PAD siga fresco.
    if name in ("ROW_PAD", "SECT_GAP"):
        return getattr(_tokens, name)
    raise AttributeError(f"module 'block_inspector' has no attribute {name!r}")



# ════════════════════════════════════════════════════════
#  HELPERS
# ════════════════════════════════════════════════════════

def _is_reactor(eq_type: str) -> bool:
    return "Reactor" in (eq_type or "")

def _is_hx(eq_type: str) -> bool:
    try:
        if eq.EQUIPMENT_DATA.get(eq_type, {}).get("categoria") == "Heat exchangers":
            return True
    except Exception:
        pass
    t = (eq_type or "").lower()
    return ("heat exchang" in t or "exchanger" in t or "intercambiador" in t
            or "cooler" in t or "heater" in t or "reboiler" in t
            or "condenser" in t)

def _is_tower(eq_type: str) -> bool:
    return "Tower" in (eq_type or "")

def _is_vessel_flash(eq_type: str) -> bool:
    t = (eq_type or "").lower()
    return "vessel" in t or "tanque" in t or "flash" in t

def _is_pump_compressor(eq_type: str) -> bool:
    t = (eq_type or "").lower()
    return ("pump" in t or "compress" in t or "bomba" in t
            or "compresor" in t or "turbin" in t)

def _is_mixer(eq_type: str) -> bool:
    t = (eq_type or "").lower()
    return "mixer" in t or "mezclador" in t

# A3.2
def _is_flash_tank(eq_type: str) -> bool:
    """Tanque flash de revaporizado (A3.2, flash_tank.FLASH_EQ_TYPE)."""
    return (eq_type or "") == "Flash tank — condensate"

def _is_flash_vessel(eq_type: str) -> bool:
    """Flash VLE aplica a Vessels (verticales/horizontales) y Flash drums."""
    t = (eq_type or "").lower()
    if _is_flash_tank(eq_type):
        return False        # A3.2: su modelo es el revaporizado, no NRTL
    return ("vessel" in t or "tanque" in t or "flash" in t) and "tower" not in t

def _is_mech_separator(eq_type: str) -> bool:
    """Filtro o centrífuga — separación sólido/líquido mecánica."""
    t = (eq_type or "").lower()
    return "filter" in t or "centrifuge" in t

def _is_dryer(eq_type: str) -> bool:
    return "dryer" in (eq_type or "").lower()

def _is_crystallizer(eq_type: str) -> bool:
    return "crystallizer" in (eq_type or "").lower()

def _is_evaporator(eq_type: str) -> bool:
    return "evaporator" in (eq_type or "").lower()

def _is_cyclone(eq_type: str) -> bool:
    return "cyclone" in (eq_type or "").lower()

def _is_decanter(eq_type: str) -> bool:
    return "decanter" in (eq_type or "").lower()

def _is_mech_sep_any(eq_type: str) -> bool:
    """Cualquier separador mecánico unificado (modelo mech_sep_active):
    filtro, centrífuga, ciclón o decanter."""
    return (_is_mech_separator(eq_type) or _is_cyclone(eq_type)
            or _is_decanter(eq_type))

# A3.4 — estación reductora (steam_station.PRV_EQ_TYPE / DSH_EQ_TYPE).
def _is_prv(eq_type: str) -> bool:
    return (eq_type or "") == "Valve — pressure reducing"

def _is_dsh(eq_type: str) -> bool:
    return (eq_type or "") == "Attemperator — spray"

# A3.3 — desaireador (deaerator.DA_EQ_TYPE).
def _is_deaerator(eq_type: str) -> bool:
    return (eq_type or "") == "Deaerator — tray"

def _is_psv(eq_type: str) -> bool:
    """Válvula de seguridad (A3.7, safety_valve.PSV_EQ_TYPE)."""
    return (eq_type or "") == "Valve — relief"

# A3.1
def _is_steam_trap(eq_type: str) -> bool:
    """Trampa de vapor (A3.1, steam_trap.TRAP_EQ_TYPE)."""
    return (eq_type or "") == "Steam trap"

# A3.5
def _is_boiler(eq_type: str) -> bool:
    """Caldera con purga (A3.5, boiler_blowdown.BOILER_EQ_TYPES)."""
    return (eq_type or "") in ("Boiler — fire tube", "Boiler — water tube")

# A3.6
def _is_economizer(eq_type: str) -> bool:
    """Economizador de gases de chimenea (A3.6, economizer.ECON_EQ_TYPE)."""
    return (eq_type or "") == "Heat exch. — economizer"

def _has_special_mode(eq_type: str) -> bool:
    """True si el eq_type tiene un modelo automático nicho (separador
    mecánico, secador, cristalizador, evaporador, válvula de seguridad,
    trampa de vapor)."""
    return (_is_mech_sep_any(eq_type) or _is_dryer(eq_type)
            or _is_crystallizer(eq_type) or _is_evaporator(eq_type)
            or _is_prv(eq_type) or _is_dsh(eq_type)
            or _is_deaerator(eq_type)
            or _is_psv(eq_type) or _is_steam_trap(eq_type)
            or _is_flash_tank(eq_type) or _is_boiler(eq_type)
            or _is_economizer(eq_type))

def _type_short(eq_type: str) -> str:
    """Etiqueta corta tipo 'REACTOR', 'HX', 'PUMP' para el chip del header."""
    if _is_reactor(eq_type):      return "REACTOR"
    if _is_tower(eq_type):        return "COLUMN"
    if _is_hx(eq_type):           return "HX"
    # _is_pump_compressor agrupa bombas, compresores y turbinas porque
    # comparten la sección del inspector, pero el chip dice QUÉ es: la
    # turbina TB-101 se rotulaba «PUMP» (auditoría UI 3 §4.3, B7).
    t = (eq_type or "").lower()
    if "turbin" in t:             return "TURBINE"
    if "compress" in t or "compresor" in t: return "COMPRESSOR"
    if _is_pump_compressor(eq_type): return "PUMP"
    if _is_vessel_flash(eq_type): return "FLASH"
    if _is_mixer(eq_type):        return "MIXER"
    return "BLOCK"


def _sections_for(eq_type: str) -> List[str]:
    """Devuelve qué secciones aplican a este tipo de bloque."""
    secs = ["identidad", "termo"]
    if _is_reactor(eq_type):
        secs.append("reactividad")
    if _is_tower(eq_type):
        secs.append("columna")
    if _is_flash_vessel(eq_type):
        secs.append("flash")
    if _has_special_mode(eq_type):
        secs.append("especial")
    # Predictor de reacciones (Fase 8): aplica a TODO bloque (opt-in vía
    # allow_reactions), no solo a reactores.  Migrado del BlockEditDialog.
    secs.append("predictor")
    secs.append("sizing")
    secs.append("ficha")
    secs.append("utility")
    secs.append("economia")
    secs.append("diagnostico")
    return secs


# ════════════════════════════════════════════════════════
#  ÁTOMOS — SpecField, StreamPill, ReactionRow, etc.
# ════════════════════════════════════════════════════════

class SpecField(QFrame):
    """Campo numérico con tres estados: spec / auto / empty.

    Reemplaza el patrón `QLineEdit + QCheckBox(🔒)` del dialog antiguo.

    Layout horizontal:
      [ribbon 4px] [input (transparent)] [unit label] [toggle "spec/auto"]

    Estados:
      · spec   — bg azul, ribbon azul, texto mono normal.  Editable.
      · auto   — bg crema, ribbon cálido, texto mono italic.  Read-only.
      · empty  — bg transparente con borde punteado, placeholder "—".

    Señales:
      · valueChanged(str) — texto cambió (solo cuando el field está activo).
      · stateChanged(str) — usuario alternó spec/auto vía el toggle.
    """

    valueChanged = Signal(str)
    stateChanged = Signal(str)   # "spec" o "auto"

    def __init__(self, value: str = "", unit: str = "",
                 state: str = "spec", parent=None,
                 placeholder: str = "—", allow_toggle: bool = True):
        super().__init__(parent)
        self._state = state
        self._unit  = unit
        self._allow_toggle = allow_toggle
        self.setObjectName("specField")
        self.setFixedHeight(34)
        self.setFrameShape(QFrame.NoFrame)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # ribbon
        self._ribbon = QFrame(self)
        self._ribbon.setFixedWidth(4)
        self._ribbon.setObjectName("specRibbon")
        lay.addWidget(self._ribbon)

        # input
        self._input = QLineEdit(self)
        self._input.setObjectName("specInput")
        self._input.setFrame(False)
        self._input.setFont(qfont(FONT_VALUE))
        self._input.setPlaceholderText(placeholder)
        self._input.textEdited.connect(self._on_edited)
        self._input.setText(str(value) if value is not None else "")
        lay.addWidget(self._input, 1)

        # unit
        self._unit_lbl = QLabel(unit, self)
        self._unit_lbl.setObjectName("specUnit")
        self._unit_lbl.setContentsMargins(2, 0, 6, 0)
        self._unit_lbl.setFont(qfont(FONT_VALUE))
        lay.addWidget(self._unit_lbl)

        # toggle
        self._toggle = QToolButton(self)
        self._toggle.setObjectName("specToggle")
        self._toggle.setText("spec")
        self._toggle.setCursor(Qt.PointingHandCursor)
        self._toggle.setFont(qfont(FONT_LABEL))
        self._toggle.setFixedHeight(24)  # 20→24: el texto del toggle creció 8→10 pt (2g)
        self._toggle.clicked.connect(self._on_toggle_clicked)
        lay.addWidget(self._toggle)
        lay.addSpacing(4)

        self._apply_state_style()

    # ---- API pública ----
    def value(self) -> str:
        return self._input.text().strip()

    def setValue(self, v):
        self._input.setText("" if v is None else str(v))

    def state(self) -> str:
        return self._state

    def setState(self, st: str):
        self._state = st
        self._apply_state_style()

    def setAllowToggle(self, flag: bool):
        self._allow_toggle = flag
        self._toggle.setEnabled(flag)
        self._apply_state_style()

    # ---- internals ----
    def _on_toggle_clicked(self):
        if not self._allow_toggle:
            return
        new = "auto" if self._state == "spec" else "spec"
        self.setState(new)
        self.stateChanged.emit(new)

    def _on_edited(self, txt: str):
        # Promueve auto/empty → spec en cuanto el usuario escribe.
        if self._state in ("auto", "empty") and txt.strip():
            self.setState("spec")
            self.stateChanged.emit("spec")
        self.valueChanged.emit(txt)

    def _apply_state_style(self):
        s = self._state
        if s == "spec":
            bg, rib, ink = TOK["spec_bg"], TOK["spec_ribbon"], TOK["spec_ink"]
            italic, ro = False, False
            toggle_text = "spec"
            border = TOK["line_strong"]
        elif s == "auto":
            bg, rib, ink = TOK["auto_bg"], TOK["auto_ribbon"], TOK["auto_ink"]
            italic, ro = True, True
            toggle_text = "auto"
            border = TOK["line_strong"]
        else:  # empty
            bg, rib, ink = "transparent", "transparent", TOK["ink_ghost"]
            italic, ro = True, False
            toggle_text = "auto"
            border = TOK["line"]

        self.setStyleSheet(f"""
            #specField {{
                background: {bg};
                border: 1px {"dashed" if s == "empty" else "solid"} {border};
                border-radius: 7px;
            }}
            #specRibbon {{
                background: {rib};
                border-top-left-radius: 6px;
                border-bottom-left-radius: 6px;
            }}
            #specInput {{
                background: transparent;
                color: {ink};
                font-style: {"italic" if italic else "normal"};
                padding: 0 6px;
                selection-background-color: {TOK["accent_soft"]};
            }}
            #specUnit {{
                color: {TOK["ink_soft"]};
            }}
            #specToggle {{
                /* bg_elev, no un blanco al 50 %: en oscuro ese blanco
                   sobre auto_bg daba gris y el texto ink_mute quedaba
                   gris sobre gris (1,2:1).  Con bg_elev: 6,2:1 en
                   oscuro y 6,0:1 en claro (auditoría UI 3 §4.3, B6). */
                background: {TOK["bg_elev"]};
                color: {TOK["ink_mute"]};
                border: 1px solid {TOK["line"]};
                border-radius: 4px;
                padding: 1px 6px;
                margin: 4px;
            }}
            #specToggle:hover {{
                background: {TOK["bg_elev"]};
                color: {TOK["accent_deep"]};
            }}
        """)
        self._input.setReadOnly(ro)
        self._toggle.setText(toggle_text)


class StreamPill(QFrame):
    """Pildora read-only de un stream conectado (dot, nombre, fase, meta)."""

    doubleClicked = Signal()

    def __init__(self, name: str, phase: str, T: float, P: float, mdot: float,
                 direction: str = "in", parent=None):
        super().__init__(parent)
        self._direction = direction
        self.setObjectName("streamPill")
        self.setCursor(Qt.PointingHandCursor)

        lay = QGridLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setHorizontalSpacing(6)
        lay.setVerticalSpacing(1)

        # dot (color por dirección)
        dot = QLabel(self)
        dot.setFixedSize(8, 8)
        dot_color = TOK["accent"] if direction == "in" else TOK["orange"]
        dot.setStyleSheet(f"background:{dot_color}; border-radius:4px;")
        lay.addWidget(dot, 0, 0)

        # nombre stream (mono)
        nm = QLabel(name, self)
        nf = qfont(FONT_VALUE)
        nf.setBold(True)
        nm.setFont(nf)
        nm.setStyleSheet(f"color:{TOK['ink']};")
        lay.addWidget(nm, 0, 1)

        # phase chip
        ph = QLabel(phase.upper() if phase else "?", self)
        pf = qfont(FONT_HINT)
        pf.setBold(True)
        ph.setFont(pf)
        ph.setAlignment(Qt.AlignCenter)
        ph.setStyleSheet(
            f"background:{TOK['bg_sunk']}; color:{TOK['ink_mute']}; "
            f"border-radius:3px; padding:0 5px;"
        )
        lay.addWidget(ph, 0, 2, alignment=Qt.AlignLeft)
        lay.setColumnStretch(3, 1)

        # meta row
        meta = QLabel(self)
        meta.setTextFormat(Qt.RichText)
        soft = TOK["ink_soft"]; ink = TOK["ink_mute"]
        # El pill recibe T en K, P en bar y ṁ en kg/s —la proyección de
        # proceso de _stream_dict— y los imprimía así SIEMPRE.  Se vuelve
        # a canónico y se pinta en la unidad activa: si no, el header del
        # panel contradice a la ficha que está tres centímetros más abajo
        # (auditoría UI 3 §2.1).
        T_s, T_u = (funits.partes_canonica(funits.de_kelvin(T), "°C") if T
                    else ("—", funits.unidad_activa_de("°C")))
        P_s, P_u = (funits.partes_canonica(P, "bar") if P
                    else ("—", funits.unidad_activa_de("bar")))
        m_s, m_u = (funits.partes_canonica(funits.de_kg_s(mdot), "tm/año")
                    if mdot else ("—", funits.unidad_activa_de("tm/año")))
        meta.setText(
            # micro-tipografía de chip de datos (px): escala de densidad, no tipografía (excepción 2g)
            f'<span style="color:{soft};font-size:9px;">T</span> '
            f'<b style="color:{ink};font-size:10px;font-family:\'{pfd_fonts.MONO}\';">{T_s}</b>'
            f'<span style="color:{soft};font-size:9px;"> {T_u} · </span>'
            f'<span style="color:{soft};font-size:9px;">P</span> '
            f'<b style="color:{ink};font-size:10px;font-family:\'{pfd_fonts.MONO}\';">{P_s}</b>'
            f'<span style="color:{soft};font-size:9px;"> {P_u} · </span>'
            f'<span style="color:{soft};font-size:9px;">ṁ</span> '
            f'<b style="color:{ink};font-size:10px;font-family:\'{pfd_fonts.MONO}\';">{m_s}</b>'
            f'<span style="color:{soft};font-size:9px;"> {m_u}</span>'
        )
        lay.addWidget(meta, 1, 0, 1, 4)

        self._apply_style()

    def _apply_style(self):
        self.setStyleSheet(f"""
            #streamPill {{
                background: {TOK["bg_elev"]};
                border: 1px solid {TOK["line"]};
                border-radius: 7px;
            }}
            #streamPill:hover {{
                border: 1.5px solid {TOK["accent_soft"]};
                background: {TOK["accent_tint"]};
            }}
        """)

    def mouseDoubleClickEvent(self, e):
        self.doubleClicked.emit()
        super().mouseDoubleClickEvent(e)


class ConfidenceBadge(QLabel):
    """Badge ALTA/MEDIA/BAJA/N/A con dot + texto (sin emoji)."""

    PALETTE = {
        "alta":  (TOK["green"],  TOK["green_bg"],  "ALTA"),
        "media": (TOK["amber"],  TOK["amber_bg"],  "MEDIA"),
        "baja":  (TOK["orange"], TOK["orange_bg"], "BAJA"),
        "na":    (TOK["ink_soft"], TOK["bg_mute"], "N/A"),
    }

    def __init__(self, level: str, parent=None):
        super().__init__(parent)
        ink, bg, label = self.PALETTE.get(level, self.PALETTE["na"])
        f = qfont(FONT_HINT)
        f.setBold(True)
        self.setFont(f)
        self.setText(f"●  {label}")
        self.setStyleSheet(
            f"background:{bg}; color:{ink}; "
            f"border-radius:4px; padding:2px 6px;"
        )


class ReactionRow(QFrame):
    """Fila clickable con check + ecuación + ΔH chip + confianza."""

    toggled = Signal(bool)

    def __init__(self, rxn_id: str, equation: str, name: str,
                 confidence: str, dh: Optional[float],
                 active: bool = False, applicable: bool = True,
                 parent=None):
        super().__init__(parent)
        self._on = bool(active)
        self._applicable = applicable
        self.setObjectName("rxnRow")
        self.setCursor(Qt.PointingHandCursor if applicable else Qt.ArrowCursor)
        self.setMinimumHeight(52)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(10)

        # check
        self._check = QLabel(self)
        self._check.setFixedSize(18, 18)
        self._check.setAlignment(Qt.AlignCenter)
        lay.addWidget(self._check)

        # main col (id + eq)
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(1)
        idn = QLabel(f"{rxn_id} · {name}", self)
        idn.setFont(qfont(FONT_VALUE))
        idn.setStyleSheet(f"color:{TOK['ink_soft']};")
        idn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        col.addWidget(idn)
        eq_lbl = QLabel(equation, self)
        eq_lbl.setFont(qfont(FONT_VALUE))
        eq_lbl.setStyleSheet(f"color:{TOK['ink']};")
        eq_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        col.addWidget(eq_lbl)
        lay.addLayout(col, 1)

        # right col (ΔH chip + badge) — ancho mínimo fijo para que no se clipee
        rwrap = QFrame(self)
        rwrap.setMinimumWidth(96)
        rcol = QVBoxLayout(rwrap)
        rcol.setContentsMargins(0, 0, 0, 0)
        rcol.setSpacing(4)
        rcol.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        if dh is not None:
            kind_color = TOK["orange"] if dh < 0 else TOK["spec"]
            sign = "+" if dh > 0 else ""
            dh_lbl = QLabel(f"ΔH {sign}{dh:.0f}", self)
            dh_lbl.setFont(qfont(FONT_VALUE))
            dh_lbl.setStyleSheet(f"color:{kind_color};")
            dh_lbl.setAlignment(Qt.AlignRight)
            rcol.addWidget(dh_lbl)
        rcol.addWidget(ConfidenceBadge(confidence, self),
                       alignment=Qt.AlignRight)
        lay.addWidget(rwrap)

        self._refresh()

    def isOn(self) -> bool:
        return self._on

    def mousePressEvent(self, e):
        if self._applicable and e.button() == Qt.LeftButton:
            self._on = not self._on
            self._refresh()
            self.toggled.emit(self._on)
        super().mousePressEvent(e)

    def _refresh(self):
        if not self._applicable:
            self.setStyleSheet(
                f"#rxnRow {{ background: transparent; border: 1px solid {TOK['line']}; "
                f"border-radius: 7px; }} #rxnRow * {{ color: {TOK['ink_ghost']}; }}"
            )
            self._check.setText("")
            self._check.setStyleSheet("")
            return
        if self._on:
            self.setStyleSheet(
                f"#rxnRow {{ background: {TOK['bg_elev']}; "
                f"border: 1px solid {TOK['accent_soft']}; border-left: 3px solid {TOK['accent']}; "
                f"border-radius: 7px; }}"
            )
            self._check.setText("✓")
            self._check.setFont(qfont(FONT_LABEL))
            self._check.setStyleSheet(
                f"background:{TOK['accent']}; color:white; border-radius:9px;"
            )
        else:
            self.setStyleSheet(
                f"#rxnRow {{ background: transparent; "
                f"border: 1px solid {TOK['line']}; border-radius: 7px; }}"
                f"#rxnRow:hover {{ background: {TOK['bg_mute']}; }}"
            )
            self._check.setText("")
            self._check.setStyleSheet(
                f"background:transparent; border:1.5px solid {TOK['ink_ghost']}; "
                f"border-radius:9px;"
            )


# ════════════════════════════════════════════════════════
#  PIEZAS COMPUESTAS — Header, StreamsStrip, Sidebar
# ════════════════════════════════════════════════════════

class _InspectorHeader(QFrame):
    """Header: icon + tag editable + chip de tipo + descripción + kebab + close."""

    closeRequested = Signal()
    tagChanged = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("insHeader")
        self.setFixedHeight(64)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 12, 12)
        lay.setSpacing(10)

        self._icon = QLabel(self)
        self._icon.setFixedSize(36, 36)
        self._icon.setAlignment(Qt.AlignCenter)
        self._icon.setStyleSheet(
            f"background:{TOK['accent_tint']}; color:{TOK['accent']}; "
            f"border-radius:9px; border:1px solid {TOK['accent_soft']};"
        )
        f = qfont(FONT_TITLE)
        self._icon.setFont(f)
        lay.addWidget(self._icon)

        # titles col
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)

        self._tag = QLineEdit(self)
        self._tag.setFrame(False)
        tf = qfont(FONT_VALUE)
        tf.setWeight(QFont.Medium)
        self._tag.setFont(tf)
        self._tag.setStyleSheet(
            f"QLineEdit {{ background: transparent; color: {TOK['ink']}; "
            f"padding: 1px 4px; border-radius: 4px; }} "
            f"QLineEdit:hover {{ background: {TOK['bg_mute']}; }} "
            f"QLineEdit:focus {{ background: {TOK['bg_mute']}; "
            f"border: 1px solid {TOK['accent']}; }}"
        )
        self._tag.editingFinished.connect(
            lambda: self.tagChanged.emit(self._tag.text().strip())
        )
        col.addWidget(self._tag)

        sub_row = QHBoxLayout()
        sub_row.setContentsMargins(4, 0, 0, 0)
        sub_row.setSpacing(6)
        self._chip = QLabel(self)
        cf = qfont(FONT_HINT)
        cf.setBold(True)
        self._chip.setFont(cf)
        self._chip.setStyleSheet(
            f"background:{TOK['tag_bg']}; color:{TOK['tag_ink']}; "
            f"padding:1px 7px; border-radius:4px; letter-spacing:1px;"
        )
        sub_row.addWidget(self._chip)
        # Chip "átomos" (artboard 2f.3): auditoría elemental C/H/O por
        # bloque — color + símbolo (✓/✗/–), daltónico-safe.
        self._atoms = QLabel(self)
        af = qfont(FONT_HINT); af.setBold(True)
        self._atoms.setFont(af)
        self._atoms.setVisible(False)
        sub_row.addWidget(self._atoms)
        dot = QLabel("·", self); dot.setStyleSheet(f"color:{TOK['ink_soft']};")
        sub_row.addWidget(dot)
        self._desc = QLabel(self)
        df = qfont(FONT_HINT)
        self._desc.setFont(df)
        self._desc.setStyleSheet(f"color:{TOK['ink_mute']};")
        sub_row.addWidget(self._desc, 1)
        col.addLayout(sub_row)
        lay.addLayout(col, 1)

        # actions
        self._close_btn = QToolButton(self)
        self._close_btn.setText("✕")
        self._close_btn.setFixedSize(28, 28)
        self._close_btn.setStyleSheet(
            f"QToolButton {{ background: transparent; color: {TOK['ink_mute']}; "
            # glifo-ícono: tamaño geométrico, no tipografía (excepción 2g)
            f"border: 0; border-radius: 6px; font-size: 14px; }} "
            f"QToolButton:hover {{ background: {TOK['danger_bg']}; "
            f"color: {TOK['danger']}; }}"
        )
        self._close_btn.clicked.connect(self.closeRequested.emit)
        lay.addWidget(self._close_btn)

        self.setStyleSheet(
            f"#insHeader {{ background: {TOK['bg_elev']}; "
            f"border-bottom: 1px solid {TOK['line']}; }}"
        )

    def setBlock(self, tag: str, type_short: str, description: str, icon_letter: str):
        self._tag.setText(tag)
        self._chip.setText(type_short)
        self._desc.setText(description)
        self._icon.setText(icon_letter)

    def set_atoms(self, state: str, detail: str = ""):
        """Chip de balance elemental: 'ok' | 'bad' | 'na' | '' (oculto)."""
        if not state:
            self._atoms.setVisible(False)
            return
        text, ink, bg = {
            "ok":  ("átomos ✓", TOK["green"],    TOK["green_bg"]),
            "bad": ("átomos ✗", TOK["danger"],   TOK["danger_bg"]),
        }.get(state, ("átomos –", TOK["ink_soft"], TOK["bg_mute"]))
        self._atoms.setText(text)
        self._atoms.setStyleSheet(
            f"background:{bg}; color:{ink}; "
            f"padding:1px 7px; border-radius:4px;")
        self._atoms.setToolTip(detail or "Auditoría elemental C/H/O")
        self._atoms.setVisible(True)

    def tag(self) -> str:
        return self._tag.text().strip()


class _StreamsStrip(QFrame):
    """Fila IN → [block square] → OUT."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("insStreams")
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(14, 10, 14, 10)
        self._lay.setSpacing(8)
        self.setStyleSheet(
            f"#insStreams {{ background: {TOK['bg_mute']}; "
            f"border-bottom: 1px solid {TOK['line']}; }}"
        )

    def populate(self, streams_in, streams_out, block_tag: str):
        # limpiar — recursivo para layouts anidados
        def _clear_layout(lay):
            while lay.count():
                it = lay.takeAt(0)
                w = it.widget()
                if w:
                    w.setParent(None)
                    w.deleteLater()
                else:
                    inner = it.layout()
                    if inner is not None:
                        _clear_layout(inner)
        _clear_layout(self._lay)

        # col entradas
        col_in = QVBoxLayout(); col_in.setSpacing(4)
        lbl_in = QLabel(f"ENTRADAS · {len(streams_in)}")
        lbl_in.setFont(qfont(FONT_LABEL))
        lbl_in.setStyleSheet(
            f"color:{TOK['ink_soft']}; letter-spacing:1.5px;"
        )
        col_in.addWidget(lbl_in)
        if not streams_in:
            empty = QLabel("(sin entradas)"); empty.setStyleSheet(
                f"color:{TOK['ink_ghost']}; font-style:italic; "
                f"font-size:{FONT_HINT[1]}pt;")
            col_in.addWidget(empty)
        for s in streams_in:
            pill = StreamPill(
                s.get("name", "?"), s.get("phase", ""),
                s.get("T", 0.0), s.get("P", 0.0), s.get("mdot", 0.0),
                direction="in",
            )
            col_in.addWidget(pill)
        col_in.addStretch(1)
        self._lay.addLayout(col_in, 1)

        # centro: block square con flechas
        mid = QVBoxLayout(); mid.setSpacing(2); mid.setAlignment(Qt.AlignCenter)
        arrow_up = QLabel("→"); arrow_up.setAlignment(Qt.AlignCenter)
        # glifo-ícono: tamaño geométrico, no tipografía (excepción 2g)
        arrow_up.setStyleSheet(f"color:{TOK['ink_soft']}; font-size:14px;")
        sq = QLabel(block_tag)
        sq.setFixedSize(56, 56); sq.setAlignment(Qt.AlignCenter)
        sq.setFont(qfont(FONT_VALUE))
        sq.setStyleSheet(
            f"background:{TOK['accent']}; color:white; "
            f"border-radius:10px;"
        )
        mid.addStretch(1)
        mid.addWidget(sq, alignment=Qt.AlignCenter)
        mid.addStretch(1)
        self._lay.addLayout(mid)

        # col salidas
        col_out = QVBoxLayout(); col_out.setSpacing(4)
        lbl_out = QLabel(f"SALIDAS · {len(streams_out)}")
        lbl_out.setFont(qfont(FONT_LABEL))
        lbl_out.setStyleSheet(
            f"color:{TOK['ink_soft']}; letter-spacing:1.5px;"
        )
        col_out.addWidget(lbl_out)
        if not streams_out:
            empty = QLabel("(sin salidas)"); empty.setStyleSheet(
                f"color:{TOK['ink_ghost']}; font-style:italic; "
                f"font-size:{FONT_HINT[1]}pt;")
            col_out.addWidget(empty)
        for s in streams_out:
            pill = StreamPill(
                s.get("name", "?"), s.get("phase", ""),
                s.get("T", 0.0), s.get("P", 0.0), s.get("mdot", 0.0),
                direction="out",
            )
            col_out.addWidget(pill)
        col_out.addStretch(1)
        self._lay.addLayout(col_out, 1)


class _InspectorSidebar(QFrame):
    """Sidebar contextual con secciones + DOF indicator al fondo."""

    sectionChanged = Signal(str)

    SECTION_LABEL = {
        "identidad":   "Identidad",
        "termo":       "Termodinámica",
        "reactividad": "Reactividad",
        "columna":     "Etapas y reflujo",
        "flash":       "Flash VLE",
        "especial":    "Modo especial",
        "predictor":   "Predictor rxn",
        "sizing":      "Sizing",
        "ficha":       "Ficha técnica",
        "utility":     "Utility",
        "economia":    "Economía",
        "diagnostico": "Diagnóstico",
    }
    SECTION_ICON = {
        "identidad":   "T",
        "termo":       "θ",
        "reactividad": "R",
        "columna":     "≡",
        "flash":       "V",
        "especial":    "★",
        "predictor":   "P",
        "sizing":      "□",
        "ficha":       "▤",
        "utility":     "♨",
        "economia":    "$",
        "diagnostico": "i",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("insSidebar")
        self.setFixedWidth(186)   # FONT_UI/HINT (12/11pt) necesita +18px
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(8, 12, 8, 12)
        self._lay.setSpacing(2)

        self._items: Dict[str, QPushButton] = {}
        self._badges: Dict[str, QLabel] = {}
        self._active: Optional[str] = None

        self._lay.addStretch(1)
        self._dof = QFrame(self)
        self._dof.setObjectName("dofRow")
        df_lay = QHBoxLayout(self._dof)
        df_lay.setContentsMargins(8, 8, 8, 8); df_lay.setSpacing(6)
        self._dof_dot = QLabel(self._dof); self._dof_dot.setFixedSize(8, 8)
        self._dof_text = QLabel("Sistema determinado", self._dof)
        self._dof_text.setFont(qfont(FONT_HINT))
        # El sidebar es de ancho fijo (186 px) y deja ~140 px al texto:
        # «Sistema determinado» y «N sobre-especificado» piden ~155 px en
        # una línea y Qt los cortaba a mitad de palabra («Sistema
        # determin»).  Con word-wrap el chip crece en alto y parte en un
        # límite de palabra; nunca recorta.
        self._dof_text.setWordWrap(True)
        df_lay.addWidget(self._dof_dot)
        df_lay.addWidget(self._dof_text, 1)
        self._lay.addWidget(self._dof)
        self.set_dof("ok", 0)

        self.setStyleSheet(
            f"#insSidebar {{ background: {TOK['bg_mute']}; "
            f"border-right: 1px solid {TOK['line']}; }}"
        )

    def set_sections(self, sections: List[str], active: Optional[str] = None):
        # clear existing buttons (preserve stretch + dof)
        for key, btn in list(self._items.items()):
            self._lay.removeWidget(btn)
            btn.setParent(None)
            btn.deleteLater()
        self._items.clear()
        self._badges.clear()

        for i, key in enumerate(sections):
            row = QFrame(self)
            row.setObjectName(f"navItem_{key}")
            rlay = QHBoxLayout(row); rlay.setContentsMargins(8, 6, 8, 6)
            rlay.setSpacing(8)

            ico = QLabel(self.SECTION_ICON.get(key, "•"), row)
            ico.setFixedWidth(14); ico.setAlignment(Qt.AlignCenter)
            ico.setFont(qfont(FONT_VALUE))
            ico.setStyleSheet(f"color:{TOK['ink_mute']};")
            rlay.addWidget(ico)
            lbl = QLabel(self.SECTION_LABEL.get(key, key), row)
            lbl.setFont(qfont(FONT_HINT))
            lbl.setStyleSheet(f"color:{TOK['ink']};")
            rlay.addWidget(lbl, 1)
            badge = QLabel("", row)
            badge.setFont(qfont(FONT_VALUE))
            badge.setStyleSheet(
                f"color:{TOK['ink_soft']}; background:{TOK['bg_sunk']}; "
                f"border-radius:8px; padding:1px 6px;"
            )
            badge.setVisible(False)
            rlay.addWidget(badge)
            self._badges[key] = badge

            row.setCursor(Qt.PointingHandCursor)
            row.mousePressEvent = (lambda ev, k=key: self._on_click(k))
            # store button-like reference
            self._items[key] = row
            # insert above the stretch (index = i)
            self._lay.insertWidget(i, row)

        self._refresh_styles()
        if active and active in sections:
            self._active = active
        elif sections:
            self._active = sections[0]
        self._refresh_styles()

    def _on_click(self, key: str):
        if self._active == key:
            return
        self._active = key
        self._refresh_styles()
        self.sectionChanged.emit(key)

    def active(self) -> Optional[str]:
        return self._active

    def set_badge(self, key: str, text: str):
        b = self._badges.get(key)
        if not b: return
        if text:
            b.setText(text); b.setVisible(True)
        else:
            b.setVisible(False)

    def set_dof(self, state: str, n: int):
        if state == "ok":
            color = TOK["green"]; bg = TOK["green_bg"]
            text = "Sistema <b>determinado</b>"
        elif state == "warn":
            color = TOK["amber"]; bg = TOK["amber_bg"]
            text = f"<b>{n}</b> grado{'s' if abs(n)!=1 else ''} libre{'s' if abs(n)!=1 else ''}"
        else:
            color = TOK["danger"]; bg = TOK["danger_bg"]
            text = f"<b>{abs(n)}</b> sobre-especificado"
        self._dof.setStyleSheet(
            f"#dofRow {{ background: {bg}; border-radius: 7px; }}"
        )
        self._dof_dot.setStyleSheet(
            f"background:{color}; border-radius:4px;"
        )
        self._dof_text.setText(text)
        self._dof_text.setStyleSheet(f"color:{color};")

    def _refresh_styles(self):
        for key, row in self._items.items():
            if key == self._active:
                row.setStyleSheet(
                    f"QFrame#navItem_{key} {{ background: {TOK['bg_elev']}; "
                    f"border-left: 2.5px solid {TOK['accent']}; "
                    f"border-radius: 6px; }}"
                )
            else:
                row.setStyleSheet(
                    f"QFrame#navItem_{key} {{ background: transparent; "
                    f"border-radius: 6px; }} "
                    f"QFrame#navItem_{key}:hover {{ background: {TOK['bg_sunk']}; }}"
                )


# ════════════════════════════════════════════════════════
#  PANEL PRINCIPAL — BlockInspectorPanel
# ════════════════════════════════════════════════════════

class BlockInspectorPanel(QWidget):
    """Panel completo: header + streams + sidebar + content + footer.

    No es modal. Se popula con un Block via load_block(block, fs, on_save_cb).
    Al pulsar "Guardar cambios" persiste todos los specs al Block y llama
    a on_save_cb() para que el FlowsheetMainWindow refresque y solverize.
    """

    closeRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.block = None
        self.fs = None
        self._on_save = None
        self._on_before_save = None
        self._fields: Dict[str, SpecField] = {}
        self._extras: Dict[str, object] = {}   # widgets no-SpecField
        self._reaction_rows: List[Tuple[str, ReactionRow]] = []
        # (rxn_id, QCheckBox) de la sección Predictor rxn
        self._predictor_rows: List[Tuple[str, QCheckBox]] = []
        # Equipo comercial elegido en la Ficha y todavía NO guardado
        # (None = sin tocar).  Vive en el panel, no en el Block, para que
        # «Cancelar» lo descarte (auditoría UI 3 §4.1).
        self._equipo_pendiente: Optional[str] = None
        # Resto de lo escrito y no guardado al cambiar de sección:
        # {atributo del Block: valor}.  También vive en el panel, para que
        # «Cancelar» lo descarte.  `_base_seccion` es lo que daría guardar
        # la sección recién pintada, sin que el usuario toque nada.
        self._pendientes: Dict[str, object] = {}
        self._base_seccion: Optional[dict] = None
        # Suscribirse al bus de prefs para re-construir el panel al
        # cambiar tema/densidad/acento (Vista > Preferencias…).
        try:
            _PrefsBus.signal().connect(self._on_prefs_changed)
        except Exception:
            pass

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)

        self._header = _InspectorHeader(self)
        self._header.closeRequested.connect(self._on_close_requested)
        outer.addWidget(self._header)

        self._streams = _StreamsStrip(self)
        outer.addWidget(self._streams)

        body = QFrame(self); body.setObjectName("insBody")
        body.setStyleSheet(f"#insBody {{ background:{TOK['bg_elev']}; }}")
        body_lay = QHBoxLayout(body)
        body_lay.setContentsMargins(0, 0, 0, 0); body_lay.setSpacing(0)
        self._sidebar = _InspectorSidebar(self)
        self._sidebar.sectionChanged.connect(self._switch_section)
        body_lay.addWidget(self._sidebar)
        self._content_scroll = QScrollArea(self)
        self._content_scroll.setWidgetResizable(True)
        self._content_scroll.setFrameShape(QFrame.NoFrame)
        self._content_scroll.setStyleSheet(f"background:{TOK['bg_elev']};")
        self._content = QWidget()
        self._content.setStyleSheet(f"background:{TOK['bg_elev']};")
        self._content_lay = QVBoxLayout(self._content)
        self._content_lay.setContentsMargins(20, 18, 20, 18)
        self._content_lay.setSpacing(_tokens.SECT_GAP)
        self._content_lay.addStretch(1)
        self._content_scroll.setWidget(self._content)
        body_lay.addWidget(self._content_scroll, 1)
        outer.addWidget(body, 1)

        self._footer = self._build_footer()
        outer.addWidget(self._footer)

        self.setStyleSheet(
            self.styleSheet() +
            f"QWidget {{ font-family: '{pfd_fonts.SANS}'; color: {TOK['ink']}; }}"
        )

    # ---- footer ----
    def _build_footer(self) -> QFrame:
        ft = QFrame(self); ft.setObjectName("insFooter")
        ft.setFixedHeight(58)
        lay = QHBoxLayout(ft)
        lay.setContentsMargins(14, 8, 10, 8); lay.setSpacing(9)

        # stats
        self._stat_capex_lbl = QLabel("CAPEX (CBM)")
        self._stat_capex_val = QLabel("—")
        self._stat_opex_lbl  = QLabel("OPEX")
        self._stat_opex_val  = QLabel("—")
        self._stat_conv_lbl  = QLabel("Conv.")
        self._stat_conv_val  = QLabel("—")

        for caps, val in [
            (self._stat_capex_lbl, self._stat_capex_val),
            (self._stat_opex_lbl,  self._stat_opex_val),
            (self._stat_conv_lbl,  self._stat_conv_val),
        ]:
            col = QVBoxLayout(); col.setContentsMargins(0,0,0,0); col.setSpacing(1)
            caps.setFont(qfont(FONT_LABEL))
            caps.setStyleSheet(
                f"color:{TOK['ink_soft']}; letter-spacing:1px;"
            )
            val.setFont(qfont(FONT_VALUE))
            val.setStyleSheet(f"color:{TOK['ink']};")
            col.addWidget(caps); col.addWidget(val)
            lay.addLayout(col)

        # stats derivados HX (Área/Steam + ΔT_lm·F) — color atenuado
        self._stat_hxA_lbl   = QLabel("Área")
        self._stat_hxA_val   = QLabel("—")
        self._stat_hxdt_lbl  = QLabel("ΔT_lm·F")
        self._stat_hxdt_val  = QLabel("—")
        for caps, val in [
            (self._stat_hxA_lbl,  self._stat_hxA_val),
            (self._stat_hxdt_lbl, self._stat_hxdt_val),
        ]:
            col = QVBoxLayout(); col.setContentsMargins(0,0,0,0); col.setSpacing(1)
            caps.setFont(qfont(FONT_LABEL))
            caps.setStyleSheet(f"color:{TOK['ink_soft']}; letter-spacing:1px;")
            val.setFont(qfont(FONT_VALUE))
            val.setStyleSheet(f"color:{TOK['ink_mute']};")
            col.addWidget(caps); col.addWidget(val)
            lay.addLayout(col)
            caps.setVisible(False); val.setVisible(False)
        lay.addStretch(1)

        # cancel
        self._cancel_btn = QPushButton("Cancelar")
        self._cancel_btn.setCursor(Qt.PointingHandCursor)
        self._cancel_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {TOK['ink_mute']}; "
            f"border: 1px solid {TOK['line']}; border-radius: 6px; "
            f"padding: 6px 14px; }} "
            f"QPushButton:hover {{ background: {TOK['bg_mute']}; }}"
        )
        self._cancel_btn.clicked.connect(self.closeRequested.emit)
        lay.addWidget(self._cancel_btn)

        # save
        self._save_btn = QPushButton("Guardar cambios")
        self._save_btn.setCursor(Qt.PointingHandCursor)
        sf = qfont(FONT_LABEL)
        self._save_btn.setFont(sf)
        self._save_btn.setStyleSheet(
            f"QPushButton {{ background: {TOK['accent']}; color: white; "
            f"border: 0; border-radius: 6px; padding: 7px 16px; }} "
            f"QPushButton:hover {{ background: {TOK['accent_deep']}; }}"
        )
        self._save_btn.clicked.connect(self._do_save)
        lay.addWidget(self._save_btn)

        ft.setStyleSheet(
            f"#insFooter {{ background: {TOK['bg_mute']}; "
            f"border-top: 1px solid {TOK['line']}; }}"
        )
        return ft

    def _on_prefs_changed(self):
        """Callback de Vista > Preferencias…  Reconstruye el panel
        entero para que el nuevo tema / densidad / acento se aplique
        a todos los widgets hijos.  Sin block cargado → no-op."""
        if self.block is None or self.fs is None:
            return
        active = self._sidebar.active() or "identidad"
        self._registrar_seccion()
        pendientes = self._pendientes
        tag = self._header.tag()
        pendiente = self._equipo_pendiente
        self.load_block(self.block, self.fs, on_save=self._on_save,
                        on_before_save=self._on_before_save)
        # cambiar de tema no es cancelar: la elección sin guardar sigue
        self._equipo_pendiente = pendiente
        self._pendientes = pendientes
        self._base_seccion = None      # lo recién pintado no son ediciones
        if tag:
            self._header._tag.setText(tag)
        # restaurar sección activa
        try:
            self._switch_section(active)
        except Exception:
            pass

    # ─── API pública ─────────────────────────────────────
    def load_block(self, block, flowsheet, on_save: Optional[Callable] = None,
                   on_before_save: Optional[Callable] = None):
        """Carga un Block en el panel. on_save() se invoca tras un Guardar OK;
        on_before_save() justo ANTES de escribir en el Block, para que la
        ventana tome el estado al que vuelve «Deshacer»."""
        self.block = block
        self.fs = flowsheet
        self._on_save = on_save
        self._on_before_save = on_before_save
        self._hx_vm_cache = None
        self._fields.clear()
        self._extras.clear()
        self._reaction_rows.clear()
        self._predictor_rows.clear()
        self._equipo_pendiente = None
        self._pendientes = {}
        self._base_seccion = None

        eq_type = block.eq_type
        type_short = _type_short(eq_type)
        # icon letter: la primera del type_short
        icon_letter = type_short[:1]
        self._header.setBlock(
            tag=block.name,
            type_short=type_short,
            description=eq_type,
            icon_letter=icon_letter,
        )
        # Chip "átomos ✓" (artboard 2f.3) — backend ya existente de la
        # auditoría elemental, por fin visible por bloque.
        try:
            import inspector_evidence as _ev_atoms
            st, detail = _ev_atoms.atom_balance_chip(block, flowsheet)
            self._header.set_atoms(st, detail)
        except Exception:
            self._header.set_atoms("")

        # streams strip — proyección read-only desde el flowsheet
        self._streams.populate(
            self._projected_streams_in(),
            self._projected_streams_out(),
            block_tag=block.name,
        )

        sections = _sections_for(eq_type)
        self._sidebar.set_sections(sections, active="identidad")
        self._build_section_content("identidad")
        self._update_footer()
        self._update_dof_badges()

    def _iter_streams(self):
        """Itera sobre los Stream del flowsheet (acepta dict o list)."""
        st = getattr(self.fs, "streams", None) if self.fs else None
        if st is None:
            return []
        if isinstance(st, dict):
            return st.values()
        return st

    def _projected_streams_in(self) -> List[dict]:
        if not self.fs or not self.block:
            return []
        out = []
        for s in self._iter_streams():
            if getattr(s, "dst", None) == self.block.id:
                out.append(self._stream_dict(s))
        return out

    def _projected_streams_out(self) -> List[dict]:
        if not self.fs or not self.block:
            return []
        out = []
        for s in self._iter_streams():
            if getattr(s, "src", None) == self.block.id:
                out.append(self._stream_dict(s))
        return out

    @staticmethod
    def _stream_dict(s) -> dict:
        # Convertimos a la proyección que espera StreamPill (T en K,
        # P en bar, mdot en kg/s). El modelo guarda T en °C y mass_flow
        # en tm/año; convertimos aquí para mostrar en unidades de proceso.
        T_C = float(getattr(s, "temperature", 0.0) or 0.0)
        T_K = T_C + 273.15
        P_bar = float(getattr(s, "pressure_bar", 0.0) or 0.0)
        # mass_flow en tm/año → kg/s
        tm_yr = float(getattr(s, "mass_flow", 0.0) or 0.0)
        mdot_kg_s = (tm_yr * 1000.0) / (8760.0 * 3600.0) if tm_yr > 0 else 0.0
        phase = getattr(s, "phase", "") or ""
        phase_short = {"liquid": "liq", "vapor": "vap", "gas": "gas",
                       "two_phase": "2ph"}.get(phase, phase[:3] if phase else "")
        return {
            "name":  getattr(s, "name", "?") or "?",
            "phase": phase_short,
            "T":     T_K,
            "P":     P_bar,
            "mdot":  mdot_kg_s,
        }

    # ─── Ediciones sin guardar ───────────────────────────
    def _vista(self):
        """Copia del Block con lo pendiente puesto: lo que muestra el panel."""
        v = copy.deepcopy(self.block)
        for attr, valor in self._pendientes.items():
            setattr(v, attr, copy.deepcopy(valor))
        return v

    def _estado_seccion(self) -> dict:
        """Atributos que quedarían si se guardara la sección a la vista."""
        v = self._vista()
        self._apply_to_block(v)
        d = dict(vars(v))
        # nombre y equipo comercial tienen su propio lugar (header, Ficha)
        d.pop("name", None)
        d.pop("equipo_comercial", None)
        return d

    def _registrar_seccion(self):
        """Pasa a `_pendientes` lo que el usuario cambió en la sección.

        Se compara contra `_base_seccion` y no contra el Block: así el
        redondeo de lo pintado, o un duty que el solver recalculó mientras
        tanto, no se confunden con una edición."""
        base = self._base_seccion
        if self.block is None or base is None:
            return
        for attr, valor in self._estado_seccion().items():
            if valor != base.get(attr):
                self._pendientes[attr] = valor
        self._pendientes = {a: v for a, v in self._pendientes.items()
                            if v != getattr(self.block, a, None)}
        self._base_seccion = None

    def hay_cambios_pendientes(self) -> bool:
        """¿Hay algo escrito en el panel que «Guardar» todavía no aplicó?"""
        if self.block is None:
            return False
        if (self.fs is not None
                and self.fs.blocks.get(self.block.id) is not self.block):
            return False         # el bloque ya no está en el diagrama
        tag = self._header.tag()
        if self._pendientes or (tag and tag != self.block.name):
            return True
        if (self._equipo_pendiente is not None and self._equipo_pendiente
                != (getattr(self.block, "equipo_comercial", "") or "")):
            return True
        return (self._base_seccion is not None
                and self._estado_seccion() != self._base_seccion)

    def resolver_pendientes(self) -> bool:
        """Antes de cerrar o cargar otro: False si el usuario se queda."""
        if not self.hay_cambios_pendientes():
            return True
        ans = QMessageBox.question(
            self, "Cambios sin guardar",
            f"Hay cambios sin guardar en {self.block.name}.\n¿Guardarlos?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            QMessageBox.Save,
        )
        if ans == QMessageBox.Save:
            return self._do_save()
        return ans == QMessageBox.Discard

    def _on_close_requested(self):
        """La X: pregunta si hay algo sin guardar («Cancelar» no)."""
        if self.resolver_pendientes():
            self.closeRequested.emit()

    # ─── Construcción de secciones ───────────────────────
    def _switch_section(self, key: str):
        # lo escrito en la sección que se va a destruir queda pendiente
        self._registrar_seccion()
        # mantener sidebar y content en sync (caller puede ser programático)
        if self._sidebar.active() != key:
            self._sidebar._active = key
            self._sidebar._refresh_styles()
        self._build_section_content(key)

    def _clear_content(self):
        # quita todo menos el stretch final
        while self._content_lay.count() > 1:
            item = self._content_lay.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

    def _section_header(self, title: str, sub: str = "", help_text: str = ""):
        wrap = QVBoxLayout(); wrap.setContentsMargins(0, 0, 0, 0); wrap.setSpacing(4)
        hd = QHBoxLayout(); hd.setContentsMargins(0, 0, 0, 0); hd.setSpacing(8)
        tl = QLabel(title); tl.setFont(qfont(FONT_LABEL))
        tl.setStyleSheet(f"color:{TOK['ink']};")
        hd.addWidget(tl)
        if sub:
            sb = QLabel(sub); sb.setFont(qfont(FONT_HINT))
            sb.setStyleSheet(f"color:{TOK['ink_soft']};")
            hd.addWidget(sb)
        hd.addStretch(1)
        wrap.addLayout(hd)
        if help_text:
            ht = QLabel(help_text); ht.setWordWrap(True)
            ht.setFont(qfont(FONT_HINT))
            ht.setStyleSheet(f"color:{TOK['ink_mute']}; line-height: 1.4em;")
            wrap.addWidget(ht)
        return wrap

    def _row(self, label: str, control, info: str = "") -> QFrame:
        r = QFrame(); r.setObjectName("insRow")
        lay = QHBoxLayout(r); lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        l = QLabel(label); l.setFont(qfont(FONT_HINT))
        l.setStyleSheet(f"color:{TOK['ink_mute']};")
        l.setMinimumWidth(140)
        if info:
            l.setToolTip(info)
        lay.addWidget(l)
        lay.addWidget(control, 1)
        r.setStyleSheet(
            f"#insRow {{ padding: 2px 0; "
            f"border-bottom: 1px solid {TOK['line_soft']}; }}"
        )
        # add padding via fixed margin in layout instead of stylesheet padding
        lay.setContentsMargins(0, _tokens.ROW_PAD//2, 0, _tokens.ROW_PAD//2)
        return r

    def _spec_field(self, key: str, value, unit: str = "",
                    state: str = "spec", allow_toggle: bool = True) -> SpecField:
        sf = SpecField(value=value, unit=unit, state=state,
                       allow_toggle=allow_toggle)
        self._fields[key] = sf
        return sf

    def _build_section_content(self, key: str):
        self._clear_content()
        # los SpecField/extras del set anterior se eliminaron; limpiar refs
        self._fields.clear()
        self._extras.clear()
        self._reaction_rows.clear()
        self._predictor_rows.clear()
        # custom reactions: drop el snapshot local — se re-crea desde el
        # block.custom_reactions cuando se vuelve a entrar a Reactividad
        if hasattr(self, "_custom_rxns_data"):
            del self._custom_rxns_data
        if self.block is None:
            return
        b = self._vista()
        eq_type = b.eq_type

        builders = {
            "identidad":   self._section_identidad,
            "termo":       self._section_termo,
            "reactividad": self._section_reactividad,
            "columna":     self._section_columna,
            "flash":       self._section_flash,
            "especial":    self._section_especial,
            "predictor":   self._section_predictor,
            "sizing":      self._section_sizing,
            "ficha":       self._section_ficha,
            "utility":     self._section_utility,
            "economia":    self._section_economia,
            "diagnostico": self._section_diagnostico,
        }
        fn = builders.get(key)
        if fn:
            sect = fn(b, eq_type)
            self._content_lay.insertWidget(self._content_lay.count() - 1, sect)
        self._base_seccion = self._estado_seccion()

        # El link 'Opciones avanzadas…' y el BlockEditDialog que abría ya
        # no existen (auditoría UI 3 §3.1): todo campo editable del bloque
        # vive en una sección nativa del inspector.  Ver
        # tests/test_auditoria_ui3_blockedit.py.

        # asegurar que el scroll empieza arriba al cambiar de sección
        # (defer un tick para que el layout calcule range primero)
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, lambda: self._content_scroll.verticalScrollBar().setValue(0))

    # ─── HX riguroso (extensión Sinnott/WHB) ─────────────
    def _hx_viewmodel(self):
        """View-model térmico del HX (cacheado por load_block)."""
        if getattr(self, "_hx_vm_cache", None) is not None:
            return self._hx_vm_cache
        try:
            import hx_inspector as hxui
            self._hx_vm_cache = hxui.build_hx_viewmodel(self.block, self.fs)
        except Exception:
            self._hx_vm_cache = None
        return self._hx_vm_cache

    def _open_hx_topic(self, topic: str, ctx: dict = None):
        try:
            import hx_edu
            hx_edu.open_topic(topic, parent=self, ctx=ctx)
        except Exception:
            pass

    def _append_hx_termo(self, l, b):
        """Agrega las subsecciones HX-rigurosas a la sección Termodinámica:
        diseño térmico (4 cards o empty-state), riguroso colapsable y avisos."""
        try:
            import hx_inspector as hxui
        except Exception:
            return
        vm = self._hx_viewmodel()
        if not vm:
            return
        on_open = self._open_hx_topic
        empty = hxui.hx_empty_state(vm, b)

        l.addSpacing(6)
        l.addWidget(hxui._subsect_header(
            "Diseño térmico", "click una card para su explicación"))
        if empty:
            l.addWidget(hxui.make_empty_state(empty))
        else:
            l.addWidget(hxui.make_diagnostic_grid(vm, on_open))
            l.addSpacing(4)
            l.addWidget(hxui.RigorousBlock(vm))

        if vm.get("warnings"):
            n = len(vm["warnings"])
            l.addSpacing(6)
            l.addWidget(hxui._subsect_header(
                "Avisos termodinámicos", f"{n} aviso{'s' if n != 1 else ''}"))
            l.addWidget(hxui.WarningPanel(vm["warnings"], on_open))

    # ─── SECCIONES ───────────────────────────────────────
    def _section_identidad(self, b, eq_type) -> QFrame:
        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
        l.addLayout(self._section_header(
            "Identidad",
            help_text="Tag ISA, tamaño característico y unidades en paralelo. "
                      "El tag y el tipo son lo único que el flowsheet usa para "
                      "identificar este bloque."
        ))

        # Empty state especial para mixer
        if _is_mixer(eq_type):
            empty = self._mixer_empty_state()
            l.addWidget(empty)

        # Tag inline en el header — no se duplica aquí.
        # S
        spec = eq.EQUIPMENT_DATA.get(eq_type, {})
        s_unit = spec.get("S_unit", "·")
        sf = self._spec_field("S", value=f"{float(b.S):.3f}", unit=s_unit, state="spec")
        l.addWidget(self._row("Tamaño S", sf,
                              info="Tamaño característico para escalado de costos"))

        s_min, s_max = spec.get("S_min"), spec.get("S_max")
        if s_min is not None and s_max is not None:
            hint = QLabel(f"Rango válido Turton: [{s_min:g} – {s_max:g}] {s_unit}")
            hint.setFont(qfont(FONT_HINT))
            hint.setStyleSheet(f"color:{TOK['ink_soft']}; padding-left:152px;")
            l.addWidget(hint)

        # n
        sf_n = self._spec_field("n", value=str(int(b.n)), unit="·", state="spec")
        l.addWidget(self._row("Unidades en paralelo", sf_n,
                              info="El solver divide el duty entre n."))
        return sect

    def _mixer_empty_state(self) -> QFrame:
        f = QFrame(); f.setObjectName("mixerEmpty")
        lay = QVBoxLayout(f); lay.setContentsMargins(16, 16, 16, 16); lay.setSpacing(8)
        ico = QLabel("✨"); ico.setFixedSize(56, 56); ico.setAlignment(Qt.AlignCenter)
        ico.setStyleSheet(
            f"background:{TOK['accent_tint']}; color:{TOK['accent']}; "
            # glifo-ícono: tamaño geométrico, no tipografía (excepción 2g)
            f"border-radius:14px; font-size:24px;"
        )
        lay.addWidget(ico, alignment=Qt.AlignCenter)
        ttl = QLabel("No hay nada que configurar acá")
        ttl.setFont(qfont(FONT_LABEL))
        ttl.setStyleSheet(f"color:{TOK['ink']};")
        ttl.setAlignment(Qt.AlignCenter)
        lay.addWidget(ttl)
        body = QLabel(
            "Un mezclador no define transformación propia: el solver calcula "
            "la salida sumando las entradas y aplicando el balance de energía.\n\n"
            "Si quieres añadir una caída de presión, una geometría o un material, "
            "abre Sizing."
        )
        body.setWordWrap(True); body.setAlignment(Qt.AlignCenter)
        body.setFont(qfont(FONT_HINT))
        body.setStyleSheet(f"color:{TOK['ink_mute']};")
        lay.addWidget(body)

        f.setStyleSheet(
            f"#mixerEmpty {{ background:{TOK['bg_mute']}; "
            f"border:1px solid {TOK['line']}; border-radius:9px; }}"
        )
        return f

    def _section_termo(self, b, eq_type) -> QFrame:
        is_reactor = _is_reactor(eq_type)
        is_mixer = _is_mixer(eq_type)

        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
        l.addLayout(self._section_header(
            "Termodinámica",
            help_text=("Para un mezclador la T de salida es resultado del balance "
                       "de mezcla — la lee el solver." if is_mixer else
                       "Fija los parámetros que conoces; el solver calcula el resto. "
                       "Toca cualquier campo y alterna entre spec / auto.")
        ))

        # T de operación
        # CAMPOS EDITABLES: se pintan en la unidad activa y se guardan de
        # vuelta en la del modelo (`_apply` → funits.a_canonica).  El
        # modelo guarda T_op en KELVIN, así que el viaje es
        # K → °C canónico → unidad del usuario, y al revés al guardar.
        T_val = float(getattr(b, "T_op_K", 0.0) or 0.0)
        T_state = "auto" if is_mixer or T_val <= 0 else "spec"
        u_T = funits.active_unit("temp")
        sf_T = self._spec_field(
            "T_op_K",
            value=(f"{funits.conv_temp(funits.de_kelvin(T_val), u_T):.1f}"
                   if T_val > 0 else ""),
            unit=u_T, state=T_state)
        l.addWidget(self._row("T de operación", sf_T,
                              info="0/auto → solver usa T promedio del input."))

        # P de operación
        P_val = float(getattr(b, "P_op_bar", 1.0) or 1.0)
        u_P = funits.active_unit("pressure")
        sf_P = self._spec_field("P_op_bar",
                                value=f"{funits.conv_pressure(P_val, u_P):.2f}",
                                unit=u_P, state="spec")
        l.addWidget(self._row("P de operación", sf_P))

        # ΔP — es una DIFERENCIA de presión, pero la presión convierte por
        # factor puro (sin offset), así que la conversión normal sirve.
        dp = float(getattr(b, "delta_p_bar", 0.0) or 0.0)
        sf_dp = self._spec_field("delta_p_bar",
                                 value=(f"{funits.conv_pressure(dp, u_P):.3f}"
                                        if dp != 0 else ""),
                                 unit=u_P,
                                 state="spec" if dp != 0 else "empty")
        l.addWidget(self._row("ΔP a través del bloque", sf_dp,
                              info=">0 suma presión (bomba), <0 la pierde (HX, columna)"))

        # duty (spec = locked, auto = solver lo computa)
        if not is_mixer:
            duty_val = float(getattr(b, "duty", 0.0) or 0.0)
            duty_state = "spec" if getattr(b, "duty_locked", False) else "auto"
            u_E = funits.active_unit("energy")
            sf_duty = self._spec_field(
                "duty",
                value=(f"{funits.conv_energy(duty_val, u_E):.4g}"
                       if duty_val != 0 else ""),
                unit=u_E, state=duty_state)
            l.addWidget(self._row("Duty", sf_duty,
                                  info=">0 aporta calor · <0 lo extrae · auto = solver lo calcula"))

        # heat_of_reaction (solo reactores)
        if is_reactor:
            hor = float(getattr(b, "heat_of_reaction", 0.0) or 0.0)
            sf_hor = self._spec_field("heat_of_reaction",
                                      value=f"{hor:.1f}" if hor != 0 else "",
                                      unit="kJ/kg",
                                      state="spec" if hor != 0 else "auto")
            l.addWidget(self._row("Calor de reacción", sf_hor,
                                  info="Por kg de input. >0 endo · <0 exo · auto = del catálogo"))

        # Compresores / ventiladores: diagrama de compresión T-r
        # (lazy al abrir Termodinámica — junto a delta_p/η).
        eqs_low = (eq_type or "").lower()
        # Bombas: curva característica H-Q típica anclada al punto de
        # operación (TF §11 — rotulada "no de fabricante").
        if "pump" in eqs_low or "bomba" in eqs_low:
            try:
                import inspector_evidence as _ev
                l.addWidget(self._figure_card(
                    "Curva característica (típica)",
                    _ev.pump_figure(b, self.fs)))
            except Exception as exc:
                l.addWidget(self._diag_placeholder_card(
                    "Curva característica (típica)",
                    f"inspector_evidence no disponible: {exc}"))
        if "compressor" in eqs_low or "fan" in eqs_low or "turbin" in eqs_low:
            try:
                import inspector_evidence as _ev
                l.addWidget(self._figure_card(
                    "Diagrama de compresión",
                    _ev.compressor_figure(b, self.fs)))
            except Exception as exc:
                l.addWidget(self._diag_placeholder_card(
                    "Diagrama de compresión",
                    f"inspector_evidence no disponible: {exc}"))

        # HX riguroso: diseño térmico (cards) + riguroso + avisos
        if _is_hx(eq_type):
            self._append_hx_termo(l, b)
            # Diagrama T-Q — la figura del HX vive aquí, junto al
            # diseño térmico (lazy al abrir Termodinámica).  Corre
            # aunque el viewmodel de hx_inspector no exista: figura o
            # placeholder-con-razón, nunca silencio.
            try:
                import inspector_evidence as _ev
                l.addWidget(self._figure_card(
                    "Diagrama T-Q", _ev.hx_tq_figure(b, self.fs)))
            except Exception as exc:
                l.addWidget(self._diag_placeholder_card(
                    "Diagrama T-Q",
                    f"inspector_evidence no disponible: {exc}"))

        return sect

    def _section_reactividad(self, b, eq_type) -> QFrame:
        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)

        try:
            import reactions_db as rdb
            ids = rdb.list_ids()
        except Exception:
            ids = []
            rdb = None

        active_ids = set(getattr(b, "reactions", []) or [])
        n_active = sum(1 for rid in ids if rid in active_ids)

        l.addLayout(self._section_header(
            "Reactividad",
            sub=f"{n_active} activas · {len(ids)} en catálogo",
            help_text="Marca las reacciones que este reactor cataliza. "
                      "El solver calcula conversión y ΔH a partir de la cinética "
                      "y termodinámica de cada una."
        ))

        # modo del reactor
        mode_row = QHBoxLayout(); mode_row.setSpacing(6)
        mode_lbl = QLabel("Modo")
        mode_lbl.setFont(qfont(FONT_HINT))
        mode_lbl.setStyleSheet(f"color:{TOK['ink_mute']};")
        mode_lbl.setMinimumWidth(140)
        mode_cb = QComboBox()
        mode_cb.addItem("equilibrium — Newton Gibbs", "equilibrium")
        mode_cb.addItem("pfr — RK4 cinética", "pfr")
        mode_cb.addItem("cstr — Newton cinética", "cstr")
        mode_cb.addItem("batch — RK4 dN/dt, V cte", "batch")
        cur = getattr(b, "reactor_mode", "equilibrium") or "equilibrium"
        i = mode_cb.findData(cur)
        if i >= 0: mode_cb.setCurrentIndex(i)
        mode_cb.setStyleSheet(self._combo_style())
        self._extras["reactor_mode"] = mode_cb
        mode_row.addWidget(mode_lbl); mode_row.addWidget(mode_cb, 1)
        row = QFrame(); row.setLayout(mode_row)
        l.addWidget(row)

        # volumen (para pfr/cstr/batch)
        vol = float(getattr(b, "reactor_volume_L", 0.0) or 0.0)
        sf_vol = self._spec_field("reactor_volume_L",
                                  value=f"{vol:.2f}" if vol > 0 else "",
                                  unit="L",
                                  state="spec" if vol > 0 else "empty")
        l.addWidget(self._row("Volumen reactor", sf_vol,
                              info="Solo en modo PFR/CSTR/batch"))

        # batch_time
        bt = float(getattr(b, "batch_time_s", 3600.0) or 3600.0)
        sf_bt = self._spec_field("batch_time_s",
                                 value=f"{bt:.0f}",
                                 unit="s",
                                 state="spec")
        l.addWidget(self._row("Tiempo de tanda", sf_bt,
                              info="Solo modo batch — V cte, P emergente"))

        # tabla de reacciones
        if rdb and ids:
            list_label = QLabel("Catálogo de reacciones")
            list_label.setFont(qfont(FONT_LABEL))
            list_label.setStyleSheet(f"color:{TOK['ink_soft']}; padding-top:8px; letter-spacing:1px;")
            l.addWidget(list_label)
            for rid in ids:
                r = rdb.get(rid)
                if not r: continue
                conf = self._confidence_for(r)
                dh = getattr(r, "dh_rxn_298_kJ_mol", None)
                eq_str = self._equation_string(r)
                row = ReactionRow(rid, eq_str, r.name, conf, dh,
                                  active=(rid in active_ids),
                                  applicable=True)
                self._reaction_rows.append((rid, row))
                l.addWidget(row)
        else:
            warn = QLabel("(Catálogo de reacciones no disponible en este entorno)")
            warn.setStyleSheet(f"color:{TOK['ink_ghost']}; font-style:italic;")
            l.addWidget(warn)

        # ── Reacciones custom ────────────────────────────────
        # Reacciones in-memory que no están en el catálogo .md.  Cada
        # una es un dict {id, name, eq?, dh_rxn_298_kJ_mol?, …}.
        custom_hd = QLabel("Reacciones custom")
        custom_hd.setFont(qfont(FONT_LABEL))
        custom_hd.setStyleSheet(
            f"color:{TOK['ink_soft']}; padding-top:12px; letter-spacing:1px;"
        )
        l.addWidget(custom_hd)

        self._custom_rxn_list_widget = QVBoxLayout()
        self._custom_rxn_list_widget.setContentsMargins(0, 0, 0, 0)
        self._custom_rxn_list_widget.setSpacing(4)
        # Snapshot mutable de las custom rxns del bloque
        self._custom_rxns_data = list(getattr(b, "custom_reactions", []) or [])
        self._refresh_custom_rxn_rows()
        cl_wrap = QFrame(); cl_wrap.setLayout(self._custom_rxn_list_widget)
        l.addWidget(cl_wrap)

        # Botón "+ Añadir reacción custom"
        add_btn = QPushButton("+  Añadir reacción custom")
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.setFont(qfont(FONT_HINT))
        add_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {TOK['accent']}; "
            f"border: 1px dashed {TOK['accent_soft']}; border-radius: 7px; "
            f"padding: 8px; text-align: center; }} "
            f"QPushButton:hover {{ background: {TOK['accent_tint']}; "
            f"color: {TOK['accent_deep']}; border-color: {TOK['accent']}; }}"
        )
        add_btn.clicked.connect(self._on_add_custom_rxn)
        l.addWidget(add_btn)

        # Evidencia gráfica del reactor — lazy al abrir esta sección.
        try:
            import inspector_evidence as _ev
            mode_raw = (getattr(b, "reactor_mode", "") or "").lower()
            mode = mode_raw.upper() or "REACTOR"
            l.addWidget(self._figure_card(
                f"Reactor {mode}", _ev.reactor_figure(b, self.fs)))
            # X_eq vs T — figura de libro para equilibrio/Gibbs
            if mode_raw in ("equilibrium", "gibbs"):
                l.addWidget(self._figure_card(
                    "Equilibrio X_eq vs T",
                    _ev.equilibrium_figure(b, self.fs)))
        except Exception as exc:
            l.addWidget(self._diag_placeholder_card(
                "Reactor", f"inspector_evidence no disponible: {exc}"))

        return sect

    def _refresh_custom_rxn_rows(self):
        """Repuebla la lista visual de custom reactions."""
        lay = self._custom_rxn_list_widget
        # limpiar
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w: w.setParent(None); w.deleteLater()
        if not self._custom_rxns_data:
            empty = QLabel("(ninguna)  ")
            empty.setStyleSheet(f"color:{TOK['ink_ghost']}; font-style:italic; padding:4px;")
            lay.addWidget(empty)
            return
        for idx, d in enumerate(self._custom_rxns_data):
            row = QFrame(); row.setObjectName(f"customRxn_{idx}")
            row.setStyleSheet(
                f"#customRxn_{idx} {{ background: {TOK['bg_mute']}; "
                f"border: 1px solid {TOK['line']}; border-left: 3px solid "
                f"{TOK['spec_ribbon']}; border-radius: 6px; }}"
            )
            rlay = QHBoxLayout(row); rlay.setContentsMargins(10, 6, 6, 6)
            rlay.setSpacing(8)
            # diamante indicador
            dot = QLabel("◆")
            # glifo-ícono: tamaño geométrico, no tipografía (excepción 2g)
            dot.setStyleSheet(f"color:{TOK['spec']}; font-size:11px;")
            rlay.addWidget(dot)
            # nombre + id
            name = d.get("name") or d.get("id", "?")
            rid  = d.get("id", "?")
            nm = QLabel(name)
            nm.setFont(qfont(FONT_VALUE))
            nm.setStyleSheet(f"color:{TOK['ink']};")
            rlay.addWidget(nm, 1)
            rid_lbl = QLabel(rid)
            rid_lbl.setFont(qfont(FONT_VALUE))
            rid_lbl.setStyleSheet(f"color:{TOK['ink_soft']};")
            rlay.addWidget(rid_lbl)
            # botón eliminar
            rm = QToolButton(); rm.setText("✕")
            rm.setCursor(Qt.PointingHandCursor)
            rm.setFixedSize(22, 22)
            rm.setStyleSheet(
                f"QToolButton {{ background: transparent; color: {TOK['ink_mute']}; "
                f"border: 0; border-radius: 4px; }} "
                f"QToolButton:hover {{ background: {TOK['danger_bg']}; "
                f"color: {TOK['danger']}; }}"
            )
            rm.clicked.connect(lambda _=False, i=idx: self._on_remove_custom_rxn(i))
            rlay.addWidget(rm)
            lay.addWidget(row)

    def _on_add_custom_rxn(self):
        """Abre CustomReactionDialog (del flowsheet_qt legacy) y, si el user
        acepta, lo añade a la lista in-memory."""
        try:
            from flowsheet_qt import CustomReactionDialog
        except Exception:
            QMessageBox.warning(self, "No disponible",
                "CustomReactionDialog no está disponible en este entorno.")
            return
        dlg = CustomReactionDialog(self)
        from PySide6.QtWidgets import QDialog as _QDialog
        if dlg.exec() == _QDialog.Accepted and dlg.result_dict is not None:
            self._custom_rxns_data.append(dlg.result_dict)
            self._refresh_custom_rxn_rows()
            self._update_dof_badges()

    def _on_remove_custom_rxn(self, idx: int):
        if 0 <= idx < len(self._custom_rxns_data):
            del self._custom_rxns_data[idx]
            self._refresh_custom_rxn_rows()
            self._update_dof_badges()

    @staticmethod
    def _confidence_for(r) -> str:
        # Heurística simple: si tiene cinética o ΔH y rango T, "alta";
        # si tiene ΔH pero sin cinética, "media"; resto, "baja".
        has_kin = bool(getattr(r, "kinetics", None))
        has_dh  = getattr(r, "dh_rxn_298_kJ_mol", None) is not None
        if has_kin and has_dh: return "alta"
        if has_dh:             return "media"
        return "baja"

    @staticmethod
    def _equation_string(r) -> str:
        try:
            reactants = [(e.nu, e.formula) for e in r.stoich if e.nu < 0]
            products  = [(e.nu, e.formula) for e in r.stoich if e.nu > 0]
            def fmt(parts):
                out = []
                for nu, f in parts:
                    n = abs(nu)
                    if n == 1: out.append(f)
                    else:      out.append(f"{n} {f}")
                return " + ".join(out)
            return f"{fmt(reactants)} → {fmt(products)}"
        except Exception:
            return r.name

    def _section_columna(self, b, eq_type) -> QFrame:
        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
        l.addLayout(self._section_header(
            "Etapas y reflujo",
            help_text="FUG (Fenske-Underwood-Gilliland) o Wang-Henke MESH. "
                      "Activar el diseño automático hace que el solver calcule "
                      "composiciones de destilado/fondo + Q_reb desde el feed."
        ))

        # Toggle FUG/MESH automático
        act = QCheckBox("Activar diseño automático")
        act.setChecked(bool(getattr(b, "column_active", False)))
        act.setFont(qfont(FONT_HINT))
        act.setStyleSheet(self._checkbox_style())
        self._extras["column_active"] = act
        l.addWidget(act)

        # LK / HK por nombre de componente
        lk = QLineEdit(getattr(b, "column_LK", "") or "")
        lk.setPlaceholderText("ethanol, methanol, propane, ...")
        lk.setStyleSheet(self._line_input_style())
        self._extras["column_LK"] = lk
        l.addWidget(self._row("Light key (LK)", lk,
                              info="Componente más volátil. Por nombre canónico."))
        hk = QLineEdit(getattr(b, "column_HK", "") or "")
        hk.setPlaceholderText("water, butane, ...")
        hk.setStyleSheet(self._line_input_style())
        self._extras["column_HK"] = hk
        l.addWidget(self._row("Heavy key (HK)", hk,
                              info="Componente menos volátil."))

        # N etapas
        N = int(getattr(b, "column_N_stages", 0) or 0)
        sf_N = self._spec_field("column_N_stages",
                                value=str(N) if N > 0 else "",
                                unit="·",
                                state="spec" if N > 0 else "empty")
        l.addWidget(self._row("N etapas", sf_N,
                              info="0/empty → solver lo calcula con Gilliland (FUG)"))

        # Pureza destilado / frac fondo
        xD = float(getattr(b, "column_x_D_LK", 0.95) or 0.95)
        sf_xD = self._spec_field("column_x_D_LK", value=f"{xD:.4f}",
                                 unit="·", state="spec")
        l.addWidget(self._row("Pureza LK en destilado", sf_xD))

        xB = float(getattr(b, "column_x_B_LK", 0.05) or 0.05)
        sf_xB = self._spec_field("column_x_B_LK", value=f"{xB:.4f}",
                                 unit="·", state="spec")
        l.addWidget(self._row("Frac LK en fondo", sf_xB))

        # R / Rmin
        Rf = float(getattr(b, "column_R_factor", 1.3) or 1.3)
        sf_Rf = self._spec_field("column_R_factor", value=f"{Rf:.2f}",
                                 unit="·", state="spec")
        l.addWidget(self._row("Relación R / Rmin", sf_Rf,
                              info="Típico 1.2-1.5. R=Rmin requeriría ∞ etapas."))

        # Método combo
        m_cb = QComboBox()
        m_cb.addItem("FUG — shortcut (rápido)", "fug")
        m_cb.addItem("Wang-Henke MESH (riguroso)", "wanghenke")
        idx = m_cb.findData(getattr(b, "column_method", "fug") or "fug")
        if idx >= 0: m_cb.setCurrentIndex(idx)
        m_cb.setStyleSheet(self._combo_style())
        self._extras["column_method"] = m_cb
        l.addWidget(self._combo_row("Método", m_cb))

        # Evidencia gráfica de la columna — lazy: se construye recién
        # al abrir ESTA sección (no al abrir el inspector).  Figura o
        # placeholder-con-razón, nunca silencio.
        try:
            import inspector_evidence as _ev
            l.addWidget(self._figure_card(
                "McCabe-Thiele", _ev.mccabe_figure(b, self.fs)))
            # Perfil tray-by-tray: figura, con toggle a la tabla de
            # etapas Wang-Henke (Design ciclo 4, 4a — misma fuente de
            # datos, _wh_result; el toggle no recomputa nada).
            fig_card = self._figure_card(
                "Perfil tray-by-tray", _ev.profile_figure(b, self.fs))
            wh_spec = None
            try:
                wh_spec = _ev.wh_stage_book_spec(b, self.fs)
            except Exception:
                wh_spec = None
            if wh_spec:
                l.addWidget(self._profile_toggle(fig_card, wh_spec))
            else:
                l.addWidget(fig_card)
        except Exception as exc:
            l.addWidget(self._diag_placeholder_card(
                "Figuras de columna",
                f"inspector_evidence no disponible: {exc}"))

        return sect

    def _profile_toggle(self, fig_card, wh_spec) -> QFrame:
        """Toggle Figura ↔ Tabla del perfil de columna (artboard 4a):
        segmentado de 2 botones sobre un stack — ambos consumen el
        MISMO _wh_result (nada se recomputa al alternar)."""
        from PySide6.QtWidgets import QStackedWidget, QPushButton
        wrap = QFrame()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(0, 0, 0, 0); wl.setSpacing(6)

        seg = QFrame()
        seg.setStyleSheet(
            f"QFrame {{ background:{TOK['bg_elev']}; "
            f"border:1px solid {TOK['line_strong']}; border-radius:6px; }}")
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(2, 2, 2, 2); sl.setSpacing(1)
        stack = QStackedWidget()
        stack.addWidget(fig_card)
        try:
            from book_table import BookTable
            stack.addWidget(BookTable(wh_spec))
        except Exception:
            return fig_card    # sin widget de tabla → figura sola

        def _btn_style(active: bool) -> str:
            if active:
                return (f"QPushButton {{ background:{TOK['accent']}; "
                        f"color:{TOK['bg_elev']}; border:0; "
                        f"border-radius:4px; padding:3px 12px; }}")
            return (f"QPushButton {{ background:transparent; "
                    f"color:{TOK['ink_mute']}; border:0; "
                    f"border-radius:4px; padding:3px 12px; }} "
                    f"QPushButton:hover {{ background:{TOK['bg_mute']}; "
                    f"color:{TOK['ink']}; }}")

        btns = []

        def _pick(idx: int):
            stack.setCurrentIndex(idx)
            for i, bt in enumerate(btns):
                bt.setStyleSheet(_btn_style(i == idx))

        for i, txt in enumerate(("Figura", "Tabla")):
            bt = QPushButton(txt)
            bt.setCursor(Qt.PointingHandCursor)
            bt.setFont(qfont(FONT_LABEL))
            bt.clicked.connect(lambda _=False, i=i: _pick(i))
            btns.append(bt)
            sl.addWidget(bt)
        _pick(0)
        seg_row = QHBoxLayout()
        seg_row.setContentsMargins(0, 0, 0, 0)
        seg_row.addWidget(seg)
        seg_row.addStretch(1)
        wl.addLayout(seg_row)
        wl.addWidget(stack)
        return wrap

    def _section_flash(self, b, eq_type) -> QFrame:
        """Flash isotérmico VLE — Vessels y flash drums."""
        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
        l.addLayout(self._section_header(
            "Flash VLE",
            help_text="Si activo, el solver separa vapor/líquido con flash "
                      "isotérmico NRTL (γ·P_sat) a T_flash, P_flash. Asigna "
                      "vapor al puerto 'vapor' y líquido al 'liquido'."
        ))

        act = QCheckBox("Activar flash automático")
        act.setChecked(bool(getattr(b, "flash_active", False)))
        act.setFont(qfont(FONT_HINT))
        act.setStyleSheet(self._checkbox_style())
        self._extras["flash_active"] = act
        l.addWidget(act)

        # Editables: mismo viaje que los de Termo (el modelo guarda K).
        T_K = float(getattr(b, "flash_T_K", 298.15) or 298.15)
        u_T = funits.active_unit("temp")
        sf_T = self._spec_field(
            "flash_T_K",
            value=f"{funits.conv_temp(funits.de_kelvin(T_K), u_T):.2f}",
            unit=u_T, state="spec")
        l.addWidget(self._row("T_flash", sf_T))

        P_bar = float(getattr(b, "flash_P_bar", 1.013) or 1.013)
        u_P = funits.active_unit("pressure")
        sf_P = self._spec_field(
            "flash_P_bar",
            value=f"{funits.conv_pressure(P_bar, u_P):.3f}",
            unit=u_P, state="spec")
        l.addWidget(self._row("P_flash", sf_P))

        # Evidencia gráfica del flash — lazy al abrir esta sección.
        try:
            import inspector_evidence as _ev
            l.addWidget(self._figure_card(
                "Flash VLE binario", _ev.flash_figure(b, self.fs)))
        except Exception as exc:
            l.addWidget(self._diag_placeholder_card(
                "Flash VLE binario",
                f"inspector_evidence no disponible: {exc}"))

        return sect

    def _section_especial(self, b, eq_type) -> QFrame:
        """Modos especiales según eq_type: filtro/centrífuga, secador,
        cristalizador, evaporador, ciclón. Sólo aparece la sub-pieza
        relevante."""
        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)

        if _is_mech_sep_any(eq_type):
            is_cyc = _is_cyclone(eq_type)
            is_dec = _is_decanter(eq_type)
            sub = ("Cyclone gas/sólido" if is_cyc else
                   "Decanter líquido-líquido" if is_dec else
                   "Filter / Centrifuge")
            help_text = (
                "El solver reparte el feed entre la salida target (la fase "
                "objetivo × η) y la reject.  Para el decanter, target = fase "
                "pesada (split por densidad).")
            l.addLayout(self._section_header(
                "Separación mecánica (η declarada)", sub=sub,
                help_text=help_text))
            init_active = (getattr(b, "mech_sep_active", False)
                           or getattr(b, "separator_active", False)
                           or getattr(b, "cyclone_active", False))
            self._add_active_toggle(l, "mech_sep_active",
                                    "Activar separación automática",
                                    init_active)
            # Eficiencia η — del modelo mech si ya está activo; un bloque
            # legacy (separator/cyclone_active) trae la suya en
            # solids_recovery / collection_efficiency: convertirlo no debe
            # cambiarle la η por el default de mech_sep_efficiency.
            mech_on = bool(getattr(b, "mech_sep_active", False))
            if not mech_on and getattr(b, "separator_active", False):
                eff = float(getattr(b, "solids_recovery", 0.95) or 0.0)
            elif not mech_on and getattr(b, "cyclone_active", False):
                eff = float(getattr(b, "collection_efficiency", 0.90) or 0.0)
            else:
                eff = float(getattr(b, "mech_sep_efficiency", 0.0) or 0.0)
            if eff <= 0:
                eff = float((getattr(b, "collection_efficiency", 0.90) if is_cyc
                             else getattr(b, "solids_recovery", 0.95)) or 0.95)
            l.addWidget(self._row(
                "Eficiencia η",
                self._spec_field("mech_sep_efficiency", value=f"{eff:.3f}",
                                 unit="·", state="spec"),
                info="Fracción de la fase objetivo recuperada en la salida target"))
            # Fase objetivo (combo)
            default_tp = (getattr(b, "mech_sep_target_phase", "") or
                          ("liquid" if is_dec else "solid"))
            tp = QComboBox()
            for ph in ("solid", "liquid", "vapor"):
                tp.addItem(ph, ph)
            try:
                tp.setCurrentIndex(["solid", "liquid", "vapor"].index(default_tp))
            except ValueError:
                tp.setCurrentIndex(0)
            tp.setEnabled(not is_dec)   # decanter siempre pesada-por-densidad
            self._extras["mech_sep_target_phase"] = tp
            l.addWidget(self._row(
                "Fase objetivo", tp,
                info=("Decanter: fase pesada por densidad" if is_dec
                      else "solid / liquid / vapor")))
            if not is_dec:
                sc = QLineEdit(",".join(getattr(b, "solid_components", []) or []))
                sc.setPlaceholderText("sucrose, silica, …  (vacío = heurístico por fase)")
                sc.setStyleSheet(self._line_input_style())
                self._extras["solid_components"] = sc
                l.addWidget(self._row(
                    "Componentes target", sc,
                    info="Override explícito de qué componentes son la fase objetivo"))
            if _is_mech_separator(eq_type) and not is_dec and not is_cyc:
                # Humedad de torta (filtro/centrífuga): líquido arrastrado en
                # la salida target.  Un legacy separator_active la trae en
                # cake_moisture; se pinta en % y se guarda como fracción.
                if not mech_on and getattr(b, "separator_active", False):
                    moist = float(getattr(b, "cake_moisture", 0.0) or 0.0)
                else:
                    moist = float(getattr(b, "mech_sep_cake_moisture", 0.0)
                                  or 0.0)
                txt = f"{moist * 100.0:.2f}"
                sf_m = self._spec_field("mech_sep_cake_moisture", value=txt,
                                        unit="%", state="spec")
                # lo pintado: abrir y guardar sin tocar conserva el valor
                # exacto (el % redondea a 2 decimales).
                sf_m._painted = (txt, moist)
                l.addWidget(self._row(
                    "Humedad de torta", sf_m,
                    info=("Líquido arrastrado en la torta: "
                          "líquido / (sólido + líquido).  0 = torta seca; "
                          "solo con fase objetivo solid")))

        elif _is_dryer(eq_type):
            l.addLayout(self._section_header(
                "Secador (Dryer — drum)",
                help_text="Solver computa producto seco a humedad final + "
                          "venteo del vapor del moisture_component."
            ))
            self._add_active_toggle(l, "dryer_active",
                                    "Activar secador automático",
                                    getattr(b, "dryer_active", False))
            fm = float(getattr(b, "final_moisture", 0.02) or 0.02)
            l.addWidget(self._row("Humedad final",
                                  self._spec_field("final_moisture",
                                                   value=f"{fm:.3f}",
                                                   unit="·", state="spec")))
            mc = QLineEdit(getattr(b, "moisture_component", "water") or "water")
            mc.setStyleSheet(self._line_input_style())
            self._extras["moisture_component"] = mc
            l.addWidget(self._row("Moisture comp.", mc,
                                  info="Componente que se evapora (default: water)"))

        elif _is_crystallizer(eq_type):
            l.addLayout(self._section_header(
                "Cristalizador",
                help_text="Solver extrae solute_component a cristales según "
                          "crystal_yield; el resto va a la madre."
            ))
            self._add_active_toggle(l, "crystallizer_active",
                                    "Activar cristalizador automático",
                                    getattr(b, "crystallizer_active", False))
            sl = QLineEdit(getattr(b, "solute_component", "") or "")
            sl.setPlaceholderText("sucrose, urea, …")
            sl.setStyleSheet(self._line_input_style())
            self._extras["solute_component"] = sl
            l.addWidget(self._row("Solute comp.", sl))
            cy = float(getattr(b, "crystal_yield", 0.80) or 0.80)
            l.addWidget(self._row("Crystal yield",
                                  self._spec_field("crystal_yield",
                                                   value=f"{cy:.3f}",
                                                   unit="·", state="spec")))

        elif _is_evaporator(eq_type):
            l.addLayout(self._section_header(
                "Evaporador",
                help_text="Solver concentra los sólidos según concentration "
                          "factor; el volátil sale como vapor."
            ))
            self._add_active_toggle(l, "evaporator_active",
                                    "Activar evaporador automático",
                                    getattr(b, "evaporator_active", False))
            cf = float(getattr(b, "concentration_factor", 2.0) or 2.0)
            l.addWidget(self._row("Concentration factor",
                                  self._spec_field("concentration_factor",
                                                   value=f"{cf:.2f}",
                                                   unit="·", state="spec"),
                                  info="Ratio sólidos out/in (e.g. 2.0 → masa cae a la mitad)"))
            vc = QLineEdit(getattr(b, "volatile_component", "water") or "water")
            vc.setStyleSheet(self._line_input_style())
            self._extras["volatile_component"] = vc
            l.addWidget(self._row("Volatile comp.", vc))

        elif _is_prv(eq_type):
            l.addLayout(self._section_header(
                "Válvula reductora (PRV)",
                help_text=(
                    "Con presión de ajuste > 0 el solver fija la salida en "
                    "esa presión y estrangula sin calor ni trabajo (h "
                    "constante): el vapor sale sobrecalentado. Si la entrada "
                    "llega bajo el ajuste, la válvula no regula. 0 = sin "
                    "ajuste (paso directo). Presiones en bar absolutos: "
                    "P placa [bar g] + 1,013. Fuente: h del vapor por "
                    "IAPWS-IF97 (A2).")))
            ps = float(getattr(b, "prv_set_pressure_bar", 0.0) or 0.0)
            l.addWidget(self._row(
                "Presión de ajuste",
                self._spec_field("prv_set_pressure_bar", value=f"{ps:g}",
                                 unit="bar a", state="spec"),
                info="Aguas abajo; 0 = sin ajuste"))

        elif _is_dsh(eq_type):
            l.addLayout(self._section_header(
                "Desobrecalentador",
                help_text=(
                    "El solver calcula el agua de inyección para llevar el "
                    "vapor a la T objetivo (o a T_sat + margen si la T "
                    "objetivo es 0). Advierte si el objetivo cae bajo "
                    "saturación o si el agua no alcanza. Agua máxima 0 = "
                    "sin límite. Fuente: balance de entalpía de Spirax "
                    "Sarco, The Steam and Condensate Loop, mód. 15.1.")))
            tt = float(getattr(b, "dsh_target_T_C", 0.0) or 0.0)
            l.addWidget(self._row(
                "T objetivo",
                self._spec_field("dsh_target_T_C", value=f"{tt:g}",
                                 unit="°C", state="spec"),
                info="0 = usar el margen"))
            mg = float(getattr(b, "dsh_sat_margin_K", 0.0) or 0.0)
            l.addWidget(self._row(
                "Margen sobre T_sat",
                self._spec_field("dsh_sat_margin_K", value=f"{mg:g}",
                                 unit="K", state="spec"),
                info="Solo si T objetivo = 0"))
            wm = float(getattr(b, "dsh_water_max_kg_h", 0.0) or 0.0)
            l.addWidget(self._row(
                "Agua máxima",
                self._spec_field("dsh_water_max_kg_h", value=f"{wm:g}",
                                 unit="kg/h", state="spec"),
                info="0 = sin límite"))

        elif _is_deaerator(eq_type):
            l.addLayout(self._section_header(
                "Desaireador",
                help_text=(
                    "Con presión > 0 el solver entrega BFW líquido saturado a "
                    "esa presión y calcula el vapor de calentamiento por "
                    "balance de entalpía; el venteo es la fracción declarada "
                    "del vapor (supuesto). Advierte si falta o sobra vapor. "
                    "Presión en bar absolutos (0,2 bar g = 1,213 bar a, "
                    "diseño típico según Spirax Sarco). Vapor máximo 0 = sin "
                    "límite. Fuente: DOE Steam Tip Sheet #18.")))
            for key, label, unit, info in (
                    ("da_pressure_bar", "Presión del tanque", "bar a",
                     "0 = modelo inactivo"),
                    ("da_vent_fraction", "Venteo / vapor", "—",
                     "Fracción; supuesto"),
                    ("da_steam_max_kg_h", "Vapor máximo", "kg/h",
                     "0 = sin límite")):
                v = float(getattr(b, key, 0.0) or 0.0)
                l.addWidget(self._row(
                    label, self._spec_field(key, value=f"{v:g}", unit=unit,
                                            state="spec"), info=info))

        elif _is_psv(eq_type):
            l.addLayout(self._section_header(
                "Válvula de seguridad (PSV)",
                help_text=(
                    "Con presión de ajuste > 0 el solver la modela como PSV: "
                    "si P de entrada ≥ ajuste descarga por «venteo» el caudal "
                    "a aliviar hasta su capacidad y advierte si no alcanza. "
                    "0 = sin ajuste (paso directo, como antes de A3.7). "
                    "Presiones en bar absolutos: P placa [bar g] + 1,013. "
                    "Fuente: ASME BPVC I / VIII, API 520 / 526 / 521. "
                    "Con la sobrepresión y la contrapresión el diagnóstico "
                    "calcula el área de orificio (API 520-I, vapor) y el "
                    "orificio API 526.")))
            ps = float(getattr(b, "psv_set_pressure_bar", 0.0) or 0.0)
            l.addWidget(self._row(
                "Presión de ajuste",
                self._spec_field("psv_set_pressure_bar", value=f"{ps:g}",
                                 unit="bar a", state="spec"),
                info="0 = sin ajuste declarado"))
            cap = float(getattr(b, "psv_capacity_kg_h", 0.0) or 0.0)
            l.addWidget(self._row(
                "Capacidad declarada",
                self._spec_field("psv_capacity_kg_h", value=f"{cap:g}",
                                 unit="kg/h", state="spec"),
                info="Hoja del fabricante (orificio API 526)"))
            load = float(getattr(b, "psv_relief_load_kg_h", 0.0) or 0.0)
            l.addWidget(self._row(
                "Caudal a aliviar",
                self._spec_field("psv_relief_load_kg_h", value=f"{load:g}",
                                 unit="kg/h", state="spec"),
                info="Escenario API 521; 0 = todo lo que entra"))
            op = float(getattr(b, "psv_overpressure_pct", 10.0) or 0.0)
            l.addWidget(self._row(
                "Sobrepresión",
                self._spec_field("psv_overpressure_pct", value=f"{op:g}",
                                 unit="% ajuste", state="spec"),
                info="Admisible; API 520-I / ASME VIII: 10 % (mín. 3 psi)"))
            bp = float(getattr(b, "psv_backpressure_bar", 0.0) or 0.0)
            l.addWidget(self._row(
                "Contrapresión",
                self._spec_field("psv_backpressure_bar", value=f"{bp:g}",
                                 unit="bar a", state="spec"),
                info="0 = descarga a la atmósfera"))

        # A3.1 — trampa de vapor
        elif _is_steam_trap(eq_type):
            import steam_trap as _trap
            l.addLayout(self._section_header(
                "Trampa de vapor",
                help_text=(
                    "Descarga el condensado a la contrapresión declarada y "
                    "retiene el vapor (sale por el puerto «vapor» si está "
                    "conectado). La descarga revaporiza: su título sale del "
                    "balance de entalpía del solver. Fallada abierta: pierde "
                    "además vapor vivo por el orificio, W = 51,45·C·A·P₁ "
                    "(Napier; lb/h, in², psia). Diámetro y C son supuestos "
                    "del usuario (C = 0,60 es el implícito en el DOE Steam "
                    "Tip Sheet #1). Presiones en bar absolutos.")))
            tt = QComboBox()
            keys = list(_trap.TRAP_TYPES)
            for k in keys:
                tt.addItem(_trap.TRAP_TYPES[k], k)
            cur = getattr(b, "trap_type", "") or "termodinamica"
            tt.setCurrentIndex(keys.index(cur) if cur in keys else 0)
            self._extras["trap_type"] = tt
            l.addWidget(self._row("Tipo", tt,
                                  info="Spirax Sarco, bloque 11"))
            pb = float(getattr(b, "trap_back_pressure_bar", 0.0) or 0.0)
            l.addWidget(self._row(
                "Contrapresión",
                self._spec_field("trap_back_pressure_bar", value=f"{pb:g}",
                                 unit="bar a", state="spec"),
                info="1,013 = retorno venteado"))
            self._add_active_toggle(
                l, "trap_failed_open", "Trampa fallada abierta",
                bool(getattr(b, "trap_failed_open", False)))
            d = float(getattr(b, "trap_orifice_mm", 0.0) or 0.0)
            l.addWidget(self._row(
                "Orificio",
                self._spec_field("trap_orifice_mm", value=f"{d:g}",
                                 unit="mm", state="spec"),
                info="Supuesto del usuario"))
            c = float(getattr(b, "trap_discharge_coef", 0.0) or 0.0)
            l.addWidget(self._row(
                "Coeficiente C",
                self._spec_field("trap_discharge_coef", value=f"{c:g}",
                                 unit="·", state="spec"),
                info="Supuesto (DOE: 0,60)"))

        # A3.2 — tanque flash de revaporizado
        elif _is_flash_tank(eq_type):
            l.addLayout(self._section_header(
                "Tanque flash de revaporizado",
                help_text=(
                    "Separa la entrada en vapor flash y condensado, los dos "
                    "saturados a la presión del tanque. Fracción de flash "
                    "x = (h_m − h_l)/(h_g − h_l) con la entalpía del solver "
                    "y T_sat de IF97. Separación ideal y adiabática "
                    "(supuesto). Presión en bar absolutos; 1,013 = tanque "
                    "venteado.")))
            pt = float(getattr(b, "flash_tank_pressure_bar", 0.0) or 0.0)
            l.addWidget(self._row(
                "Presión del tanque",
                self._spec_field("flash_tank_pressure_bar", value=f"{pt:g}",
                                 unit="bar a", state="spec"),
                info="Cabezal de baja que recibe el vapor flash"))

        # A3.5 — purga continua de caldera
        elif _is_boiler(eq_type):
            l.addLayout(self._section_header(
                "Purga de caldera",
                help_text=(
                    "Con una corriente en el puerto «blowdown» reparte el "
                    "agua de alimentación entre vapor y purga, que sale "
                    "como líquido saturado a la presión del domo (T_sat "
                    "IF97). Fracción de la alimentación declarada, o desde "
                    "los sólidos disueltos: F·ṁ_F = B·ṁ_purga, f = F/B "
                    "(los dos TDS mandan sobre la fracción). La "
                    "recuperación se arma con un tanque flash y un "
                    "intercambiador de placas aguas abajo.")))
            fr = float(getattr(b, "boiler_blowdown_fraction", 0.0) or 0.0)
            l.addWidget(self._row(
                "Fracción de purga",
                self._spec_field("boiler_blowdown_pct",
                                 value=f"{fr * 100:g}", unit="%",
                                 state="spec"),
                info="De la alimentación; supuesto del usuario"))
            tf = float(getattr(b, "boiler_tds_feed_ppm", 0.0) or 0.0)
            l.addWidget(self._row(
                "TDS alimentación",
                self._spec_field("boiler_tds_feed_ppm", value=f"{tf:g}",
                                 unit="ppm", state="spec"),
                info="Análisis del agua de alimentación"))
            tb = float(getattr(b, "boiler_tds_max_ppm", 0.0) or 0.0)
            l.addWidget(self._row(
                "TDS máximo caldera",
                self._spec_field("boiler_tds_max_ppm", value=f"{tb:g}",
                                 unit="ppm", state="spec"),
                info="Límite del fabricante de la caldera"))

        # A3.6 — economizador de gases de chimenea
        elif _is_economizer(eq_type):
            l.addLayout(self._section_header(
                "Economizador de gases de chimenea",
                help_text=(
                    "Banco de tubos en el ducto: el agua de alimentación "
                    "por los tubos y el gas por fuera. Con la T de salida "
                    "del gas como dato, la del agua sale del balance de "
                    "entalpía del solver (líquido, o mezcla saturada a "
                    "T_sat IF97 si llega a hervir). 0 = sin dato: se "
                    "resuelve como cualquier intercambiador. Avisa si el "
                    "gas baja del rocío ácido declarado, si el agua entra "
                    "bajo ese límite (extremo frío) y si el agua hierve. "
                    "El límite sale del combustible: gas natural, rocío "
                    "del agua (T_sat IF97 a la presión parcial del vapor "
                    "del gas); fuel oil o carbón con azufre, rocío del "
                    "H₂SO₄ por Verhoff-Banchero (1974); sin declarar, "
                    "120 °C supuesto.")))
            tg = float(getattr(b, "econ_gas_out_C", 0.0) or 0.0)
            l.addWidget(self._row(
                "T salida del gas",
                self._spec_field("econ_gas_out_C", value=f"{tg:g}",
                                 unit="°C", state="spec"),
                info="0 = la resuelve el intercambiador"))
            import economizer as _eco
            fc = QComboBox()
            fkeys = list(_eco.FUELS)
            for k in fkeys:
                fc.addItem(_eco.FUELS[k], k)
            cur = getattr(b, "econ_fuel", "") or ""
            fc.setCurrentIndex(fkeys.index(cur) if cur in fkeys else 0)
            self._extras["econ_fuel"] = fc
            l.addWidget(self._row(
                "Combustible", fc,
                info="Fija el límite de rocío del extremo frío"))
            sp = float(getattr(b, "econ_fuel_sulfur_pct", 0.0) or 0.0)
            l.addWidget(self._row(
                "Azufre del combustible",
                self._spec_field("econ_fuel_sulfur_pct", value=f"{sp:g}",
                                 unit="% masa", state="spec"),
                info="Fuel oil o carbón; análisis del combustible"))
            cv = float(getattr(b, "econ_so3_conversion_pct", 0.0) or 0.0)
            l.addWidget(self._row(
                "Conversión SO₂ → SO₃",
                self._spec_field("econ_so3_conversion_pct", value=f"{cv:g}",
                                 unit="%", state="spec"),
                info="Supuesto: del orden de 1–5 %"))
            td = float(getattr(b, "econ_acid_dew_C", 0.0) or 0.0)
            l.addWidget(self._row(
                "Rocío (límite fijo)",
                self._spec_field("econ_acid_dew_C", value=f"{td:g}",
                                 unit="°C", state="spec"),
                info="0 = según el combustible"))

        else:
            empty = QLabel("(No hay modos especiales para este tipo de bloque)")
            empty.setStyleSheet(f"color:{TOK['ink_soft']}; font-style:italic;")
            l.addWidget(empty)

        return sect

    # ---- helpers compartidos ----
    def _add_active_toggle(self, layout, key: str, label: str, checked: bool):
        cb = QCheckBox(label)
        cb.setChecked(bool(checked))
        cb.setFont(qfont(FONT_HINT))
        cb.setStyleSheet(self._checkbox_style())
        self._extras[key] = cb
        layout.addWidget(cb)

    def _combo_row(self, label: str, combo) -> QFrame:
        """Row con label + combo (usado en lugar de _row + SpecField)."""
        r = QFrame()
        lay = QHBoxLayout(r); lay.setContentsMargins(0, _tokens.ROW_PAD//2, 0, _tokens.ROW_PAD//2)
        lay.setSpacing(12)
        l = QLabel(label)
        l.setFont(qfont(FONT_HINT))
        l.setStyleSheet(f"color:{TOK['ink_mute']};")
        l.setMinimumWidth(140)
        lay.addWidget(l); lay.addWidget(combo, 1)
        r.setStyleSheet(
            f"#combo_row {{ border-bottom: 1px solid {TOK['line_soft']}; }}"
        )
        return r

    @staticmethod
    def _checkbox_style() -> str:
        return (
            f"QCheckBox {{ color: {TOK['ink']}; spacing: 8px; padding: 4px 0; }} "
            f"QCheckBox::indicator {{ width: 16px; height: 16px; "
            f"border: 1.5px solid {TOK['line_strong']}; "
            f"border-radius: 4px; background: {TOK['bg_elev']}; }} "
            f"QCheckBox::indicator:checked {{ background: {TOK['accent']}; "
            f"border-color: {TOK['accent']}; image: none; }} "
            f"QCheckBox::indicator:hover {{ border-color: {TOK['accent_soft']}; }}"
        )

    @staticmethod
    def _line_input_style() -> str:
        return (
            f"QLineEdit {{ background: {TOK['bg_elev']}; color: {TOK['ink']}; "
            f"border: 1px solid {TOK['line_strong']}; border-radius: 7px; "
            f"padding: 6px 8px; font-family: '{pfd_fonts.SANS}'; "
            f"font-size: {FONT_HINT[1]}pt; }} "
            f"QLineEdit:focus {{ border: 1.5px solid {TOK['accent']}; }} "
            f"QLineEdit::placeholder {{ color: {TOK['ink_ghost']}; }}"
        )

    def _section_predictor(self, b, eq_type) -> QFrame:
        """Predictor de reacciones (Fase 8 / Capa 4b): toggle
        allow_reactions + selección de active_reactions entre las
        reacciones curadas/predichas que dejó el último Solve en
        block.feed_analysis_cache.  Migrado del BlockEditDialog."""
        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
        fa = getattr(b, "feed_analysis_cache", None) or {}
        if fa:
            sub = (f"{fa.get('n_curated', 0)} curadas · "
                   f"{fa.get('n_predicted', 0)} predichas · "
                   f"{fa.get('n_warnings', 0)} warnings")
        else:
            sub = "sin análisis"
        l.addLayout(self._section_header(
            "Predictor de reacciones", sub=sub,
            help_text="Si está permitido, las reacciones marcadas abajo se "
                      "incluyen en el balance al correr Solve; si no, se "
                      "ignoran todas.  El asistente de reactividad puede "
                      "sugerir activarlo."
        ))

        try:
            from chemfx.defaults import default_allow_reactions
            default_allow = default_allow_reactions(eq_type or "")
        except Exception:
            default_allow = False
        allow = QCheckBox("Permitir reacciones en este bloque  "
                          f"(default por tipo: {'ON' if default_allow else 'OFF'})")
        allow.setChecked(bool(getattr(b, "allow_reactions", default_allow)))
        allow.setFont(qfont(FONT_HINT))
        allow.setStyleSheet(self._checkbox_style())
        self._extras["allow_reactions"] = allow
        l.addWidget(allow)

        rows: list = []
        for rid, name in zip(fa.get("curated_ids", []) or [],
                             fa.get("curated_names", []) or []):
            rows.append((rid, name or rid, "ALTA"))
        for r in fa.get("predicted_summary", []) or []:
            rid = r.get("id", "")
            if not rid:
                continue
            rows.append((rid, r.get("display_label", "") or rid,
                         (r.get("confidence_mechanism", "alta")
                          or "alta").upper()))

        if not rows:
            msg = ("El predictor todavía no corrió sobre este bloque: "
                   "apretá Solve balances para activar el análisis."
                   if not fa else
                   "El análisis no detectó reacciones para este bloque.")
            ph = QLabel(msg); ph.setWordWrap(True)
            ph.setFont(qfont(FONT_HINT))
            ph.setStyleSheet(f"color:{TOK['ink_soft']}; font-style:italic;")
            l.addWidget(ph)
            return sect

        lbl = QLabel("Reacciones detectadas")
        lbl.setFont(qfont(FONT_LABEL))
        lbl.setStyleSheet(f"color:{TOK['ink_soft']}; padding-top:8px; "
                          f"letter-spacing:1px;")
        l.addWidget(lbl)
        active = set(getattr(b, "active_reactions", []) or [])
        for rid, label, conf in rows:
            cb = QCheckBox(f"{label[:80]}  · {conf}")
            cb.setToolTip(rid)
            cb.setChecked(rid in active)
            cb.setFont(qfont(FONT_HINT))
            cb.setStyleSheet(self._checkbox_style())
            self._predictor_rows.append((rid, cb))
            l.addWidget(cb)
        return sect

    def _section_sizing(self, b, eq_type) -> QFrame:
        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
        l.addLayout(self._section_header(
            "Sizing",
            help_text="Geometría y overrides físicos del bloque. "
                      "Vacío = el solver usa el default canónico."
        ))

        # HX overrides
        if _is_hx(eq_type):
            # WHB Sinnott: panel especial con barra de rango de escala
            vm = self._hx_viewmodel()
            if vm and vm.get("whb"):
                try:
                    import hx_inspector as hxui
                    l.addWidget(hxui.WHBSubcomponent(vm["whb"], self._open_hx_topic))
                except Exception:
                    pass
            U = float(getattr(b, "U_override", None) or 0.0)
            sf_U = self._spec_field("U_override",
                                    value=f"{U:.1f}" if U > 0 else "",
                                    unit="W/m²K",
                                    state="spec" if U > 0 else "empty")
            l.addWidget(self._row("U_override", sf_U,
                                  info="Coeficiente global. Vacío → usar valor típico de tabla"))
            DT = float(getattr(b, "dtlm_override", None) or 0.0)
            sf_DT = self._spec_field("dtlm_override",
                                     value=f"{DT:.2f}" if DT > 0 else "",
                                     unit="K",
                                     state="spec" if DT > 0 else "empty")
            l.addWidget(self._row("ΔTlm override", sf_DT,
                                  info="Vacío → usar valor típico de tabla"))

        # Tower internos
        if _is_tower(eq_type):
            ts = float(getattr(b, "tray_spacing_m", None) or 0.0)
            sf_ts = self._spec_field("tray_spacing_m",
                                     value=f"{ts:.3f}" if ts > 0 else "",
                                     unit="m",
                                     state="spec" if ts > 0 else "empty")
            l.addWidget(self._row("Tray spacing", sf_ts,
                                  info="Default canónico: 0.6 m (24\")"))
            K = float(getattr(b, "K_souders_brown", None) or 0.0)
            sf_K = self._spec_field("K_souders_brown",
                                    value=f"{K:.4f}" if K > 0 else "",
                                    unit="m/s",
                                    state="spec" if K > 0 else "empty")
            l.addWidget(self._row("K Souders-Brown", sf_K, info="Default canónico: 0.06"))
            head = float(getattr(b, "column_head_height_m", None) or 0.0)
            sf_h = self._spec_field("column_head_height_m",
                                    value=f"{head:.2f}" if head > 0 else "",
                                    unit="m",
                                    state="spec" if head > 0 else "empty")
            l.addWidget(self._row("Head height", sf_h, info="Default canónico: 3 m"))
            # Tipo de interno + eficiencia de plato / HETP (migrados del
            # antiguo BlockEditDialog).  Metros y adimensional: fuera del
            # sistema de unidades, se pintan y guardan tal cual.
            pk = QComboBox()
            pk.addItem("Platos (default)", "")
            pk.addItem("Empaque random", "random")
            pk.addItem("Empaque estructurado", "structured")
            i = pk.findData(getattr(b, "packing_type", "") or "")
            pk.setCurrentIndex(max(0, i))
            pk.setStyleSheet(self._combo_style())
            self._extras["packing_type"] = pk
            l.addWidget(self._row("Tipo interno", pk,
                                  info="Platos: N_real = N/η_plato · spacing. "
                                       "Empaque: H = N·HETP"))
            te = float(getattr(b, "tray_efficiency", None) or 0.0)
            sf_te = self._spec_field("tray_efficiency",
                                     value=f"{te:.3f}" if te > 0 else "",
                                     unit="·",
                                     state="spec" if te > 0 else "empty")
            l.addWidget(self._row("Tray efficiency", sf_te,
                                  info="Solo platos. Default canónico: 1.0"))
            hetp = float(getattr(b, "HETP_m", None) or 0.0)
            sf_hetp = self._spec_field("HETP_m",
                                       value=f"{hetp:.3f}" if hetp > 0 else "",
                                       unit="m",
                                       state="spec" if hetp > 0 else "empty")
            l.addWidget(self._row("HETP (empaque)", sf_hetp,
                                  info="Solo empaque. Default canónico: 0.5 m "
                                       "(estructurado ~0.3 m)"))

        # Pump/Compressor — efficiency
        if _is_pump_compressor(eq_type):
            eta = float(getattr(b, "efficiency", 0.75) or 0.75)
            sf_eta = self._spec_field("efficiency",
                                      value=f"{eta:.3f}",
                                      unit="·", state="spec")
            l.addWidget(self._row("Eficiencia η", sf_eta,
                                  info="η_hidráulica · η_motor (típico bomba 0.75, compresor 0.70)"))

        # Si no hay nada específico, mostrar placeholder
        if not (_is_hx(eq_type) or _is_tower(eq_type) or _is_pump_compressor(eq_type)):
            ph = QLabel("Geometría base (Tamaño S) en la sección Identidad.")
            ph.setFont(qfont(FONT_HINT))
            ph.setStyleSheet(f"color:{TOK['ink_soft']}; font-style:italic;")
            l.addWidget(ph)

        return sect

    # ────────────────────────────────────────────────────
    #  FICHA TÉCNICA — modo selección (artboard 5f)
    # ────────────────────────────────────────────────────

    def _ficha_subheader(self, parent_lay, texto):
        h = QLabel(texto.upper())
        h.setFont(qfont(FONT_LABEL))
        h.setStyleSheet(f"color:{TOK['ink_mute']};letter-spacing:1px;"
                        f"margin-top:6px;")
        parent_lay.addWidget(h)

    _ORIGEN_GLIFO = {"declarado": "▪", "calculado": "◦",
                     "tipico": "≈", "estimado": "~", "pendiente": "…"}

    def _ficha_row(self, parent_lay, label, value, mute=False, label_w=140):
        row = QHBoxLayout()
        l1 = QLabel(label); l1.setFont(qfont(FONT_HINT))
        l1.setStyleSheet(f"color:{TOK['ink_mute']};")
        l1.setMinimumWidth(label_w)
        # Identificadores como «Turton_2018_AppA» no tienen espacios donde
        # cortar: un espacio de ancho cero tras «_» le da al word-wrap un
        # punto de quiebre y la fila deja de exigir más que el viewport
        # del inspector (auditoría UI 3 §4.1).
        l2 = QLabel(str(value).replace("_", "_\u200b"))
        l2.setFont(qfont(FONT_VALUE))
        l2.setStyleSheet(
            f"color:{TOK['ink_mute'] if mute else TOK['ink']};")
        l2.setWordWrap(True)
        row.addWidget(l1); row.addWidget(l2, 1)
        parent_lay.addLayout(row)

    def _ficha_veredicto_card(self, v) -> QFrame:
        """Tarjeta del veredicto según el estado (5f.3/5f.4/5f.5).
        Débil de familia: NUNCA verde macizo, NUNCA rojo — insignia
        atenuada punteada (está poco verificado, no mal)."""
        estado = v.get("estado")
        if estado == "escalar":
            titulo = "APTO — el proceso entra" if v.get("apto") else \
                     "NO ENTRA — el proceso excede el modelo"
            color = TOK['green'] if v.get("apto") else TOK['danger']
            borde = f"2px solid {color}"
        elif estado == "envolvente_modelo":
            ok = v.get("apto")
            titulo = ("DENTRO DE ENVOLVENTE" if ok
                      else "FUERA DE ENVOLVENTE" if ok is False
                      else "ENVOLVENTE SIN EVALUAR")
            color = (TOK['green'] if ok
                     else TOK['danger'] if ok is False else TOK['ink_mute'])
            borde = f"2px solid {color}"
        elif estado == "debil_familia":
            titulo = "VERIFICACIÓN DÉBIL — confianza baja"
            color = TOK['ink_mute']
            borde = f"2px dashed {TOK['line_strong']}"
        elif estado == "desconocido":
            titulo = "REFERENCIA INVÁLIDA"
            color = TOK['amber']
            borde = f"2px solid {TOK['amber']}"
        else:
            return QFrame()

        card = QFrame()
        card.setStyleSheet(
            f"QFrame{{background:{TOK['bg_sunk']};border:{borde};"
            f"border-radius:8px;}} QLabel{{border:none;background:none;}}")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 10, 12, 10); lay.setSpacing(6)
        t = QLabel(titulo); t.setFont(qfont(FONT_LABEL))
        t.setStyleSheet(f"color:{color};")
        # «NO ENTRA — el proceso excede el modelo» mide ~266 px: sin
        # word-wrap la tarjeta exigía más que el viewport del inspector.
        t.setWordWrap(True)
        lay.addWidget(t)

        # Requerido/instalado y los checks llegan en unidades canónicas
        # (kW, bar, °C): se pintan en el sistema activo, igual que la
        # ficha de abajo y que el mensaje que arma datasheet.py — si no,
        # la misma caja mezclaba MMBtu/h con kW (auditoría UI 3 §4.1).
        # Magnitudes fuera del sistema (m², m³/h, m) salen tal cual.
        # Columna de rótulos más angosta que la de la ficha (140 px): la
        # tarjeta tiene ~28 px menos de ancho útil y los valores
        # convertidos («2.344 MMBtu/h», «752.0 > 732.2 °F») se partían.
        _w = 104
        if estado == "escalar" and v.get("utilizacion") is not None:
            self._ficha_row(lay, "Requerido",
                            funits.fmt_canonica(v["S_requerido"],
                                                v["S_unit"]), label_w=_w)
            self._ficha_row(lay, "Instalado",
                            funits.fmt_canonica(v["S_modelo"], v["S_unit"]),
                            label_w=_w)
            self._ficha_row(lay, "Utilización",
                            f"{v['utilizacion'] * 100:.0f}%", label_w=_w)
        for c in v.get("checks", []):
            marca = "✓" if c["ok"] else "✗"
            # El check es requerido ≤ límite: si falló, lo que vale es
            # «>».  Imprimir «≤» siempre afirmaba lo contrario de lo que
            # pasó («✗ Presión 30 ≤ 16 bar», auditoría UI 3 §4.1).
            op = "≤" if c["ok"] else ">"
            tag = "  · FAMILIA" if c.get("familia") else ""
            req, _u = funits.partes_canonica(c["requerido"], c["unidad"])
            self._ficha_row(
                lay, f"{marca} {c['label']}",
                f"{req} {op} "
                f"{funits.fmt_canonica(c['limite'], c['unidad'])}{tag}",
                mute=c.get("familia", False), label_w=_w)
        if v.get("mensaje"):
            m = QLabel(v["mensaje"]); m.setFont(qfont(FONT_HINT))
            m.setStyleSheet(f"color:{TOK['ink_mute']};")
            m.setWordWrap(True)
            lay.addWidget(m)
        # Trazabilidad — no negociable: fuente + fecha siempre visibles.
        if v.get("fuente"):
            # El link toma el acento del tema: el azul por defecto de Qt
            # era casi ilegible sobre la tarjeta en oscuro (auditoría UI 3
            # §4.1).  Inline en el <a> porque el QSS de la etiqueta no
            # alcanza a los anchors del rich text.
            src = QLabel(f"▤ <a href=\"{v['fuente']}\" "
                         f"style=\"color:{TOK['accent']};\">fuente del "
                         f"fabricante</a> · consultado "
                         f"{v.get('fecha_consulta', '')}")
            src.setFont(qfont(FONT_HINT))
            src.setWordWrap(True)
            src.setOpenExternalLinks(True)
            src.setStyleSheet(f"color:{TOK['ink_ghost']};")
            lay.addWidget(src)
        return card

    def _callout_a_pedido(self, motivo: dict) -> QFrame:
        """Aviso PROMINENTE para los tipos sin catálogo comercial.

        No es un mensaje de error ni una disculpa: es la lección.  Dice qué
        fija el tamaño de verdad (la física y el código), por qué no existen
        modelos de catálogo, y cómo se compra el equipo en un proyecto real.
        El contenido vive en data/equipos_a_pedido.json; acá solo se pinta."""
        box = QFrame(); box.setObjectName("aPedido")
        box.setStyleSheet(
            f"#aPedido {{ background: {TOK['amber_bg']}; "
            f"border: 1px solid {TOK['amber']}; "
            f"border-left: 4px solid {TOK['amber']}; border-radius: 6px; }}"
        )
        v = QVBoxLayout(box)
        v.setContentsMargins(12, 10, 12, 11); v.setSpacing(7)

        def _texto(txt, *, bold=False, mute=False, font=FONT_HINT):
            q = QLabel(txt); f = qfont(font); f.setBold(bold)
            q.setFont(f); q.setWordWrap(True)
            q.setStyleSheet(
                f"color:{TOK['ink_mute'] if mute else TOK['ink']};")
            return q

        tit = _texto(motivo.get("titulo") or "SE MANDA A HACER A LA MEDIDA",
                     bold=True, font=FONT_LABEL)
        tit.setStyleSheet(f"color:{TOK['amber']}; letter-spacing:0.6px;")
        v.addWidget(tit)

        for razon in (motivo.get("que_fija_el_tamano") or []):
            v.addWidget(_texto(f"·  {razon}"))

        if motivo.get("por_que"):
            v.addWidget(_texto(motivo["por_que"], mute=True))

        if motivo.get("como_se_compra"):
            v.addWidget(_texto("CÓMO SE COMPRA DE VERDAD",
                               bold=True, font=FONT_LABEL))
            v.addWidget(_texto(motivo["como_se_compra"], mute=True))

        normas = motivo.get("normas") or []
        if normas:
            v.addWidget(_texto("SEGÚN", bold=True, font=FONT_LABEL))
            v.addWidget(_texto(" · ".join(normas), mute=True))
        return box

    def _section_ficha(self, b, eq_type) -> QFrame:
        """Sección Ficha técnica: selector de equipo comercial (5f) +
        veredicto de verificación.  Los datos vienen de datasheet.py
        (Qt-free); acá solo se renderizan."""
        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
        l.addLayout(self._section_header(
            "Ficha técnica",
            help_text="Modo selección: declarar el equipo comercial real y "
                      "verificar lo que el proceso exige contra lo que ese "
                      "equipo aguanta.  El S del catálogo NUNCA pisa el S "
                      "del proceso."
        ))
        try:
            import datasheet as ds
        except Exception as exc:
            err = QLabel(f"datasheet no disponible: {exc}")
            err.setFont(qfont(FONT_HINT)); err.setWordWrap(True)
            l.addWidget(err)
            return sect

        entradas = ds.entradas_para(eq_type)

        # ── Selector (5f.1 / 5f.2 / 5f.2b) ──
        if not entradas:
            # 5f.1 — la ausencia de catálogo NO es un hueco de datos: es un
            # hecho de la ingeniería (el tamaño lo fija el duty, no una
            # talla).  Se dice FUERTE y CON RAZONES, para que el estudiante
            # aprenda por qué este equipo se manda a hacer en vez de
            # encontrar un desplegable vacío.
            l.addWidget(self._callout_a_pedido(ds.motivo_a_pedido(eq_type)))
        else:
            cb = QComboBox()
            cb.addItem("Seleccionar equipo…", "")
            spec_cat = None
            try:
                import equipment_costs as _ec
                spec_cat = _ec.EQUIPMENT_DATA.get(eq_type, {})
            except Exception:
                pass
            s_unit = (spec_cat or {}).get("S_unit", "")
            # Agrupados por fabricante (auditoría UI 3 §4.3, B8): marcas en
            # el orden en que aparecen en el catálogo y, si hay más de
            # una, un rótulo por marca —no seleccionable, en FONT_LABEL y
            # caps como los kickers— antes de sus modelos.  (El color lo
            # pone el QSS del combo: el delegado del popup ignora el
            # ForegroundRole, así que no se fuerza uno.)
            # Cada entrada conserva su texto «Marca · Modelo — S», que es
            # el que queda a la vista y en el tooltip al elegirla.
            por_marca: Dict[str, list] = {}
            for e in entradas:
                por_marca.setdefault(e.get("marca", ""), []).append(e)
            f_grupo = qfont(FONT_LABEL)
            for marca, ents in por_marca.items():
                if len(por_marca) > 1:
                    cb.addItem(f"{marca.upper()} · {len(ents)}")
                    it = cb.model().item(cb.count() - 1)
                    it.setFlags(Qt.NoItemFlags)
                    it.setFont(f_grupo)
                for e in ents:
                    cb.addItem(ds.texto_entrada(e, s_unit), ds.clave_de(e))
            cur = (self._equipo_pendiente
                   if self._equipo_pendiente is not None
                   else getattr(b, "equipo_comercial", "") or "")
            idx = cb.findData(cur) if cur else 0
            cb.setCurrentIndex(max(0, idx))
            cb.setStyleSheet(self._combo_style())
            # Sin esto el combo pide el ancho de su entrada más larga
            # (~420 px: «Siemens Energy · Dresser-Rand AVTTW/GTW — 4500
            # kW») y la sección entera desborda el viewport del inspector
            # (auditoría UI 3 §4.1).  El combo se achica al espacio que
            # le den; el texto completo sigue alcanzable en el popup —
            # que se abre al ancho de la entrada más larga — y en el
            # tooltip de la entrada elegida.
            cb.setSizeAdjustPolicy(
                QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(12)
            fm = cb.view().fontMetrics()
            cb.view().setMinimumWidth(
                max(fm.horizontalAdvance(cb.itemText(i))
                    for i in range(cb.count())) + 32)
            cb.view().setTextElideMode(Qt.ElideNone)
            for i in range(cb.count()):
                cb.setItemData(i, cb.itemText(i), Qt.ToolTipRole)
            cb.setToolTip(cb.currentText())
            cb.currentIndexChanged.connect(
                lambda _i: cb.setToolTip(cb.currentText()))
            self._extras["equipo_comercial"] = cb

            def _on_equipo(_i):
                # NO se escribe en el Block: la elección queda pendiente
                # hasta «Guardar cambios» (_apply_to_block).  La sección
                # se reconstruye para que el veredicto ya la muestre.
                self._equipo_pendiente = cb.currentData() or ""
                from PySide6.QtCore import QTimer
                QTimer.singleShot(0, lambda:
                                  self._build_section_content("ficha"))
            cb.currentIndexChanged.connect(_on_equipo)

            # Rótulo ARRIBA del combo, no en la columna de 140 px de las
            # filas: ahí «Equipo comercial · 12 modelos» se cortaba en
            # «Equipo comercial · 1» y se leía como un solo modelo
            # (auditoría UI 3 §4.1).  Con todo el ancho de la sección y
            # word-wrap como red, el conteo se lee entero.
            col = QVBoxLayout()
            col.setContentsMargins(0, 0, 0, 0); col.setSpacing(4)
            lbl = QLabel(f"Equipo comercial · {len(entradas)} "
                         f"modelo{'s' if len(entradas) != 1 else ''}")
            lbl.setFont(qfont(FONT_HINT))
            lbl.setStyleSheet(f"color:{TOK['ink_mute']};")
            lbl.setWordWrap(True)
            col.addWidget(lbl); col.addWidget(cb)
            wrap = QFrame(); wrap.setLayout(col)
            l.addWidget(wrap)

        # ── Veredicto ──
        # Con una elección pendiente, el veredicto y la ficha se calculan
        # sobre una COPIA del bloque con ese equipo: el Block real no se
        # toca hasta guardar.
        vista = b
        if (self._equipo_pendiente is not None and self._equipo_pendiente
                != (getattr(b, "equipo_comercial", "") or "")):
            import copy
            vista = copy.copy(b)
            vista.equipo_comercial = self._equipo_pendiente
        try:
            v = ds.verificacion(vista, self.fs)
        except Exception as exc:
            v = {"estado": "no_aplica", "mensaje": f"verificación no "
                 f"disponible: {exc}"}
        if v.get("estado") in ("escalar", "envolvente_modelo",
                               "debil_familia", "desconocido"):
            l.addWidget(self._ficha_veredicto_card(v))
        elif v.get("estado") == "sin_declarar" and entradas:
            hint = QLabel("Al declarar un modelo, la ficha verifica "
                          "requerido vs instalado (escalar o por "
                          "envolvente, según lo que el fabricante publica).")
            hint.setFont(qfont(FONT_HINT))
            hint.setStyleSheet(f"color:{TOK['ink_ghost']};")
            hint.setWordWrap(True)
            l.addWidget(hint)

        # ── La ficha completa (contrato §4) — para TODO tipo, con o sin
        #    catálogo comercial: el fallback genérico del agregador
        #    garantiza contenido en los 60 tipos ──
        try:
            spec = ds.datasheet_spec(vista, self.fs)
        except Exception as exc:
            err = QLabel(f"ficha no disponible: {exc}")
            err.setFont(qfont(FONT_HINT)); err.setWordWrap(True)
            l.addWidget(err)
            return sect

        ident = spec.get("identidad", {})
        self._ficha_subheader(l, "Identidad")
        n_par = ident.get("n_paralelo", 1)
        self._ficha_row(l, "Equipo",
                        f"{ident.get('tag', '')} · {ident.get('eq_type', '')}"
                        + (f" · ×{n_par}" if n_par > 1 else ""))
        if ident.get("categoria"):
            self._ficha_row(l, "Categoría", ident["categoria"], mute=True)

        # El spec habla en unidades canónicas (°C/bar/kW); la unidad que
        # se PINTA es la que el usuario eligió.  Sin esto el mismo panel
        # mostraba «T 378.1 K» en las burbujas de corriente y «105 °C»
        # acá abajo — el mismo dato en dos unidades (auditoría UI 3 §2.1).
        cond = spec.get("condiciones", {})
        self._ficha_subheader(l, "Condiciones de operación")
        if cond.get("T_op_C") is not None:
            self._ficha_row(l, "T operación",
                            funits.fmt_canonica(cond["T_op_C"], "°C"))
        if cond.get("P_op_bar") is not None:
            self._ficha_row(l, "P operación",
                            funits.fmt_canonica(cond["P_op_bar"], "bar"))
        if cond.get("duty_kW"):
            self._ficha_row(l, "Duty",
                            funits.fmt_canonica(cond["duty_kW"], "kW"))
        if cond.get("delta_p_bar"):
            self._ficha_row(l, "ΔP equipo",
                            funits.fmt_canonica(cond["delta_p_bar"], "bar"))
        if cond.get("fases"):
            self._ficha_row(l, "Fases", " · ".join(cond["fases"]), mute=True)

        campos = spec.get("diseno", [])
        if campos:
            self._ficha_subheader(l, "Diseño")
            for c in campos:
                glifo = self._ORIGEN_GLIFO.get(c.get("origen", ""), "")
                # Los campos de diseño traen su unidad: las cuatro del
                # sistema se convierten, las demás (m², m³/h, m) salen
                # tal cual — fmt_canonica decide.
                self._ficha_row(
                    l, f"{glifo} {c['label']}".strip(),
                    funits.fmt_canonica(c.get("value"), c.get("unit", "")),
                    mute=(c.get("origen") in ("tipico", "estimado")))

        mat = spec.get("materiales", {})
        if mat.get("material"):
            self._ficha_subheader(l, "Materiales")
            self._ficha_row(
                l, "Material",
                f"{mat['material']} · FM {mat.get('FM', 1.0):g} · "
                f"{mat.get('origen', '')}",
                mute=(mat.get("origen") == "estimado"))

        aux = spec.get("auxiliares", [])
        if aux:
            self._ficha_subheader(l, "Servicios auxiliares")
            for a in aux:
                flecha = "→" if a["direccion"] == "out" else "←"
                srv = a["utility"] or a["fase"]
                lazo = f" (lazo {a['lazo']})" if a.get("lazo") else ""
                self._ficha_row(l, a["puerto"], f"{flecha} {srv}{lazo}",
                                mute=True)

        cos = spec.get("costos", {})
        if cos:
            self._ficha_subheader(l, "Costos (bare module)")
            self._ficha_row(l, f"Cp ({cos.get('year_target', '')})",
                            f"${cos.get('Cp_target', 0):,.0f}")
            self._ficha_row(l, "CBM",
                            f"${cos.get('CBM', 0):,.0f} · "
                            f"FBM {cos.get('FBM', 0):g}")
            if cos.get("source"):
                self._ficha_row(l, "Correlación",
                                f"{cos.get('correlacion', '')} · "
                                f"{cos['source']}", mute=True)

        notas = spec.get("notas", {})
        for w in notas.get("warnings", []):
            wl = QLabel(f"⚠ {w}")
            wl.setFont(qfont(FONT_HINT)); wl.setWordWrap(True)
            wl.setStyleSheet(f"color:{TOK['amber']};")
            l.addWidget(wl)
        if notas.get("pendiente_detalle"):
            pd = QLabel("Ingeniería de detalle pendiente (fuera del alcance "
                        "conceptual): " + ", ".join(notas["pendiente_detalle"])
                        + ".")
            pd.setFont(qfont(FONT_HINT)); pd.setWordWrap(True)
            pd.setStyleSheet(f"color:{TOK['ink_ghost']};")
            l.addWidget(pd)
        return sect

    def _section_utility(self, b, eq_type) -> QFrame:
        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
        l.addLayout(self._section_header(
            "Utility",
            help_text="Servicio que aporta o retira el duty. El costo OPEX "
                      "se calcula con el catálogo del proyecto."
        ))

        # Utility combo
        try:
            import equipment_ports as ep
            keys = list(ep.UTILITIES.keys())
        except Exception:
            keys = []

        cb = QComboBox()
        cb.addItem("(auto — el solver elige)", "")
        for k in keys:
            cb.addItem(k, k)
        cur = getattr(b, "heat_source", "") or ""
        idx = cb.findData(cur) if cur else 0
        cb.setCurrentIndex(max(0, idx))
        cb.setStyleSheet(self._combo_style())
        self._extras["heat_source"] = cb
        u_lay = QHBoxLayout()
        u_lbl = QLabel("Tipo de utility")
        u_lbl.setFont(qfont(FONT_HINT))
        u_lbl.setStyleSheet(f"color:{TOK['ink_mute']};")
        u_lbl.setMinimumWidth(140)
        u_lay.addWidget(u_lbl); u_lay.addWidget(cb, 1)
        wrap = QFrame(); wrap.setLayout(u_lay)
        l.addWidget(wrap)
        return sect

    def _section_economia(self, b, eq_type) -> QFrame:
        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
        l.addLayout(self._section_header(
            "Economía",
            sub="CEPCI · Turton 5ª",
            help_text="Bare Module Cost por bloque, con factores de material y presión. "
                      "El solver lo recalcula al guardar."
        ))

        # HX: badge de correlación (Turton/Sinnott) + chip de instalación
        if _is_hx(eq_type):
            try:
                import hx_inspector as hxui
                badges = hxui.make_correlation_badges(b, self._open_hx_topic)
                if badges:
                    l.addWidget(badges)
            except Exception:
                pass

        # CBM (read-only, derivado)
        cbm = self._compute_cbm(b)
        cbm_str = f"{cbm:,.0f}".replace(",", " ") if cbm else "—"
        sf_cbm = self._spec_field("CBM_readonly",
                                  value=cbm_str,
                                  unit="USD", state="auto", allow_toggle=False)
        l.addWidget(self._row("C_BM (bare module)", sf_cbm))
        return sect

    # ─── Diagnóstico ─────────────────────────────────────
    def _section_diagnostico(self, b, eq_type) -> QFrame:
        """Evidencia textual del solver + figuras matplotlib (cuando aplica).
        Single source of truth: inspector_evidence (modulo Qt-free)."""
        sect = QFrame()
        l = QVBoxLayout(sect); l.setContentsMargins(0, 0, 0, 0); l.setSpacing(8)
        l.addLayout(self._section_header(
            "Diagnóstico",
            help_text="Evidencia textual y gráfica de los cálculos del solver "
                      "para este bloque (T, presión, conversión, ΔP itemizado, "
                      "McCabe-Thiele, perfil tray-by-tray, flash VLE)."
        ))

        try:
            import inspector_evidence as _ev
        except Exception as exc:
            err = QLabel(f"⚠ inspector_evidence no disponible: {exc}")
            err.setWordWrap(True)
            err.setFont(qfont(FONT_HINT))
            err.setStyleSheet(f"color:{TOK['danger']};")
            l.addWidget(err)
            return sect

        fs = self.fs
        any_added = False

        # 1) Bloques de evidencia por tipo de equipo ----------------
        # Por cada familia: si *_metrics() devuelve dict → tarjeta rica
        # (_render_evidence); si None → fallback al *_text() actual.
        # (title, metrics_fn, text_fn) — ambas leen la MISMA fuente.
        evidence_specs = [
            ("Reactor",                lambda: _ev.reactor_metrics(b),
                                       lambda: _ev.reactor_text(b)),
            ("Tabla estequiométrica (Fogler §3.4)",
                                       lambda: None,
                                       lambda: _ev.stoich_table_text(b, fs)),
            ("Intercambiador (HX)",    lambda: _ev.hx_metrics(b),
                                       lambda: _ev.hx_text(b)),
            ("HX — Utility / lazo cerrado", lambda: _ev.utility_aux_metrics(b, fs),
                                       lambda: _ev.utility_aux_text(b, fs)),
            ("Flash",                  lambda: _ev.flash_metrics(b),
                                       lambda: _ev.flash_text(b)),
            ("Flash — reparto por componente (x/y/K)",
                                       lambda: None,
                                       lambda: _ev.flash_split_table_text(b)),
            ("Separador mecánico",     lambda: _ev.mech_sep_metrics(b),
                                       lambda: _ev.mech_sep_text(b)),
            ("Recuperaciones por componente", lambda: _ev.component_recovery_metrics(b, fs),
                                       lambda: _ev.component_recovery_text(b, fs)),
            ("Torre de enfriamiento",  lambda: _ev.cooling_tower_metrics(b, fs),
                                       lambda: _ev.cooling_tower_text(b, fs)),
            ("Splitter",               lambda: _ev.splitter_metrics(b, fs),
                                       lambda: _ev.splitter_text(b, fs)),
            ("Tanque",                 lambda: _ev.tank_metrics(b, fs),
                                       lambda: _ev.tank_text(b, fs)),
            ("Secador",                lambda: _ev.dryer_metrics(b, fs),
                                       lambda: _ev.dryer_text(b, fs)),
            ("Cristalizador",          lambda: _ev.crystallizer_metrics(b, fs),
                                       lambda: _ev.crystallizer_text(b, fs)),
            ("Evaporador",             lambda: _ev.evaporator_metrics(b, fs),
                                       lambda: _ev.evaporator_text(b, fs)),
            ("Caldera",                lambda: _ev.boiler_metrics(b, fs),
                                       lambda: _ev.boiler_text(b, fs)),
            ("Válvula reductora (PRV)", lambda: _ev.prv_metrics(b, fs),
                                       lambda: _ev.prv_text(b, fs)),
            ("Desobrecalentador",      lambda: _ev.desuperheater_metrics(b, fs),
                                       lambda: _ev.desuperheater_text(b, fs)),
            ("Desaireador",            lambda: _ev.deaerator_metrics(b, fs),
                                       lambda: _ev.deaerator_text(b, fs)),
            ("Válvula de seguridad (PSV)", lambda: _ev.psv_metrics(b, fs),
                                       lambda: _ev.psv_text(b, fs)),
            ("Mirilla / visor de flujo", lambda: _ev.sight_glass_metrics(b, fs),
                                       lambda: _ev.sight_glass_text(b, fs)),
            # A3.1
            ("Trampa de vapor",        lambda: _ev.steam_trap_metrics(b, fs),
                                       lambda: _ev.steam_trap_text(b, fs)),
            # A3.2
            ("Tanque flash",           lambda: _ev.flash_tank_metrics(b, fs),
                                       lambda: _ev.flash_tank_text(b, fs)),
            # A3.5
            ("Purga de caldera",       lambda: _ev.boiler_blowdown_metrics(b, fs),
                                       lambda: _ev.boiler_blowdown_text(b, fs)),
            # A3.6
            ("Economizador",           lambda: _ev.economizer_metrics(b, fs),
                                       lambda: _ev.economizer_text(b, fs)),
            ("Válvula",                lambda: _ev.valve_metrics(b, fs),
                                       lambda: _ev.valve_text(b, fs)),
            ("Mixer",                  lambda: _ev.mixer_metrics(b, fs),
                                       lambda: _ev.mixer_text(b, fs)),
            ("Columna — Cargas térmicas", lambda: _ev.column_duties_metrics(b),
                                       lambda: _ev.column_duties_text(b)),
            ("Columna — Diseño FUG / MESH", lambda: None,
                                       lambda: _ev.column_design_text(b, fs)),
            ("Columna — McCabe",       lambda: _ev.mccabe_metrics(b, fs),
                                       lambda: _ev.mccabe_text(b, fs)),
            ("Columna — Perfil",       lambda: _ev.profile_metrics(b, fs),
                                       lambda: _ev.profile_text(b, fs)),
            ("Bomba",                  lambda: _ev.pump_metrics(b, fs),
                                       lambda: _ev.pump_text(b, fs)),
            ("Compresor",              lambda: _ev.compressor_metrics(b, fs),
                                       lambda: _ev.compressor_text(b, fs)),
            ("Hidráulica (ΔP)",        lambda: _ev.hydraulic_breakdown_metrics(b, fs),
                                       lambda: _ev.hydraulic_breakdown_text(b, fs)),
            ("Balance de masa",        lambda: _ev.mass_balance_metrics(b, fs),
                                       lambda: _ev.mass_balance_text(b, fs)),
            ("Balance de energía",     lambda: _ev.energy_balance_metrics(b, fs),
                                       lambda: _ev.energy_balance_text(b, fs)),
        ]
        # Tablas de libro (Design ciclo 4, 4a): el componente BookTable
        # reemplaza el render monoespaciado — el *_text queda de
        # fallback si el widget no puede construirse.
        book_specs = {
            "Tabla estequiométrica (Fogler §3.4)":
                lambda: _ev.stoich_book_spec(b, fs),
            "Flash — reparto por componente (x/y/K)":
                lambda: _ev.flash_book_spec(b),
        }
        for title, metrics_fn, text_fn in evidence_specs:
            bk_fn = book_specs.get(title)
            if bk_fn is not None:
                spec = None
                try:
                    spec = bk_fn()
                except Exception:
                    spec = None
                if spec:
                    try:
                        from book_table import BookTable
                        l.addWidget(BookTable(spec))
                        any_added = True
                        continue
                    except Exception:
                        pass   # cae al fallback de texto
            m = None
            try:
                m = metrics_fn()
            except Exception:
                m = None
            if m and (m.get("metrics") or m.get("status") or m.get("bars")):
                try:
                    l.addWidget(self._render_evidence(title, m))
                    any_added = True
                    continue
                except Exception:
                    pass   # cae al fallback de texto
            try:
                txt = text_fn()
            except Exception:
                txt = None
            if txt:
                l.addWidget(self._diag_text_card(title, txt))
                any_added = True

        # 1b) Balance de átomos (Design ciclo 4, 4f): superficie propia
        # del chequeo elemental C/H/O/N/S — expansión del chip «✓ átomos»
        # del header (chip → tabla, patrón DOF → diálogo).  Aplica a
        # reactores (la química conserva átomos aunque rompa el balance
        # por especie).
        try:
            atom_spec = _ev.atom_balance_book_spec(b, fs)
        except Exception:
            atom_spec = None
        if atom_spec:
            try:
                from book_table import AtomBalanceCard
                l.addWidget(AtomBalanceCard(atom_spec))
                any_added = True
            except Exception:
                pass

        # 2) Figuras — viven en sus secciones temáticas (lazy al abrir
        #    cada sección).  Acá solo el ÍNDICE de qué hay y dónde, para
        #    que el estudiante las descubra sin duplicar canvases.
        idx_txt = self._figures_index(b, eq_type)
        if idx_txt:
            l.addWidget(self._diag_text_card(
                "Figuras disponibles (ver su sección)", idx_txt))
            any_added = True

        if not any_added:
            ph = QLabel("Sin evidencia disponible para este bloque "
                        "(el solver aún no produjo diagnóstico o el tipo "
                        "no tiene métricas asociadas).")
            ph.setWordWrap(True)
            ph.setFont(qfont(FONT_HINT))
            ph.setStyleSheet(f"color:{TOK['ink_soft']}; font-style:italic;")
            l.addWidget(ph)

        return sect

    def _diag_text_card(self, title: str, body: str) -> QFrame:
        """Tarjeta con título + cuerpo monospace para un bloque de evidencia."""
        card = QFrame(); card.setObjectName("diagCard")
        cl = QVBoxLayout(card); cl.setContentsMargins(10, 8, 10, 8); cl.setSpacing(4)
        t = QLabel(title)
        t.setFont(qfont(FONT_LABEL))
        t.setStyleSheet(f"color:{TOK['ink']};")
        cl.addWidget(t)
        body_lbl = QLabel(body)
        body_lbl.setFont(qfont(FONT_VALUE))
        body_lbl.setStyleSheet(f"color:{TOK['ink']};")
        body_lbl.setWordWrap(True)
        body_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        cl.addWidget(body_lbl)
        card.setStyleSheet(
            f"#diagCard {{ background: {TOK['bg_mute']}; "
            f"border: 1px solid {TOK['line']}; border-radius: 6px; }}"
        )
        return card

    def _render_evidence(self, title: str, metrics: dict) -> QFrame:
        """Tarjeta rica de evidencia (handoff §5): StatusBadges + MetricGrid
        (cards + gauges) + DeltaBars.  Reusa el contenedor #diagCard.

        Headless-safe: importa inspector_widgets lazy; si falla, el caller
        cae al _diag_text_card.  La figura NO se embebe acá — sigue saliendo
        de _diag_figures (intacto) para no duplicarla.
        """
        from inspector_widgets import (MetricCard, MetricGrid, StatusBadge,
                                       GaugePill, DeltaBar)
        card = QFrame(); card.setObjectName("diagCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(10, 8, 10, 8); cl.setSpacing(6)
        # título
        t = QLabel(title)
        t.setFont(qfont(FONT_LABEL))
        t.setStyleSheet(f"color:{TOK['ink']};")
        cl.addWidget(t)
        # status badges (header)
        badges = metrics.get("status") or []
        if badges:
            hb = QHBoxLayout(); hb.setSpacing(6); hb.setContentsMargins(0, 0, 0, 0)
            for s in badges:
                hb.addWidget(StatusBadge(s.get("text", ""), s.get("kind", "neutral")))
            hb.addStretch(1)
            hwrap = QFrame(); hwrap.setLayout(hb)
            cl.addWidget(hwrap)
        # grid de cards + gauges
        grid = MetricGrid()
        any_grid = False
        for m in metrics.get("metrics") or []:
            grid.add(MetricCard(**{k: v for k, v in m.items()
                                   if k in ("key", "label", "value", "unit",
                                            "state", "sub", "flag", "span",
                                            "scale")}))
            any_grid = True
        for g in metrics.get("gauges") or []:
            kw = {k: v for k, v in g.items()
                  if k in ("key", "label", "value", "text", "suffix",
                           "marker", "color", "span")}
            kw.setdefault("span", 2)
            grid.add(GaugePill(**kw))
            any_grid = True
        if any_grid:
            cl.addWidget(grid)
        # delta bars
        for b in metrics.get("bars") or []:
            cl.addWidget(DeltaBar(**{k: v for k, v in b.items()
                                     if k in ("label", "frac", "value", "kind")}))
        # warnings (texto, como el _diag_text_card)
        for w in metrics.get("warnings") or []:
            wl = QLabel(f"⚠ {w}")
            wl.setWordWrap(True)
            wl.setFont(qfont(FONT_HINT))
            wl.setStyleSheet(f"color:{TOK['amber']};")
            cl.addWidget(wl)
        card.setStyleSheet(
            f"#diagCard {{ background: {TOK['bg_mute']}; "
            f"border: 1px solid {TOK['line']}; border-radius: 6px; }}"
        )
        return card

    def _figures_index(self, b, eq_type) -> str:
        """Línea-índice de las figuras que aplican a este bloque y en
        qué sección del sidebar viven (descubribilidad sin duplicar
        canvases en Diagnóstico)."""
        items = []
        if _is_tower(eq_type):
            items.append("McCabe-Thiele → Columna")
            items.append("Perfil tray-by-tray → Columna")
        if _is_flash_vessel(eq_type):
            items.append("Flash VLE binario → Flash")
        if _is_reactor(eq_type):
            items.append("Perfil del reactor → Reactividad")
            if (getattr(b, "reactor_mode", "") or "").lower() in (
                    "equilibrium", "gibbs"):
                items.append("Equilibrio X_eq vs T → Reactividad")
        if _is_hx(eq_type):
            items.append("Diagrama T-Q → Termodinámica")
        low = (eq_type or "").lower()
        if "compressor" in low or "fan" in low or "turbin" in low:
            items.append("Diagrama de compresión → Termodinámica")
        return "\n".join(f"· {it}" for it in items)

    def _figure_card(self, title: str, fig_result) -> QWidget:
        """Tarjeta para un resultado de inspector_evidence.*_figure:
        canvas matplotlib si hay figura, o placeholder con la RAZÓN
        específica si no (contrato (fig, data|{'reason': str})).
        Nunca un placeholder genérico ni una figura que desaparece en
        silencio."""
        fig, data = fig_result
        # badge de procedencia (p.ej. Wang-Henke vs McCabe fallback) en
        # el título — el mismo patrón de honestidad para toda figura
        if fig is not None and isinstance(data, dict) and data.get("badge"):
            title = f"{title}  ·  {data['badge']}"
        if fig is not None:
            try:
                import matplotlib
                matplotlib.use("QtAgg")
                from matplotlib.backends.backend_qtagg import (
                    FigureCanvas as _MplCanvas
                )
                return self._diag_canvas_card(title, _MplCanvas(fig))
            except Exception as exc:
                return self._diag_placeholder_card(
                    title, f"backend Qt de matplotlib no disponible "
                           f"({exc}) — la figura existe pero no puede "
                           f"embeberse")
        reason = (data or {}).get("reason") if isinstance(data, dict)             else None
        return self._diag_placeholder_card(
            title, reason or "figura no disponible (sin razón reportada "
                             "— bug del builder, reportalo)")

    def _diag_placeholder_card(self, title: str, reason: str) -> QFrame:
        """Tarjeta placeholder honesta: dice por qué no hay figura y qué
        hacer para obtenerla."""
        card = QFrame(); card.setObjectName("diagCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(10, 8, 10, 8); cl.setSpacing(4)
        t = QLabel(title)
        t.setFont(qfont(FONT_LABEL))
        t.setStyleSheet(f"color:{TOK['ink_soft']};")
        cl.addWidget(t)
        body = QLabel(f"◌ {reason}")
        body.setFont(qfont(FONT_HINT))
        body.setStyleSheet(f"color:{TOK['ink_soft']}; font-style:italic;")
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        cl.addWidget(body)
        card.setStyleSheet(
            f"#diagCard {{ background: {TOK['bg_mute']}; "
            f"border: 1px dashed {TOK['line_strong']}; "
            f"border-radius: 6px; }}"
        )
        return card

    def _diag_figures(self, b, fs) -> List[QWidget]:
        """Crea las tarjetas de figura (canvas o placeholder-con-razón)
        que aplican a este bloque."""
        out: List[QWidget] = []
        try:
            import inspector_evidence as _ev
        except Exception as exc:
            out.append(self._diag_placeholder_card(
                "Figuras", f"inspector_evidence no disponible: {exc}"))
            return out

        # McCabe + Profile para columnas
        if getattr(b, "column_active", False):
            out.append(self._figure_card(
                "McCabe-Thiele", _ev.mccabe_figure(b, fs)))
            out.append(self._figure_card(
                "Perfil tray-by-tray", _ev.profile_figure(b, fs)))

        # Flash binario para Vessels con flash_active
        if getattr(b, "flash_active", False):
            out.append(self._figure_card(
                "Flash VLE binario", _ev.flash_figure(b, fs)))

        # Reactores: perfil PFR, curva batch o barras CSTR/stoich
        if _is_reactor(b.eq_type):
            mode = (getattr(b, "reactor_mode", "") or "").upper() or "REACTOR"
            out.append(self._figure_card(
                f"Reactor {mode}", _ev.reactor_figure(b, fs)))

        # Heat exchangers: diagrama T vs Q
        if _is_hx(b.eq_type):
            out.append(self._figure_card(
                "Diagrama T-Q", _ev.hx_tq_figure(b, fs)))

        return out

    def _diag_canvas_card(self, title: str, canvas) -> QFrame:
        """Tarjeta con título + canvas matplotlib embebido."""
        card = QFrame(); card.setObjectName("diagCard")
        cl = QVBoxLayout(card); cl.setContentsMargins(10, 8, 10, 8); cl.setSpacing(6)
        t = QLabel(title)
        t.setFont(qfont(FONT_LABEL))
        t.setStyleSheet(f"color:{TOK['ink']};")
        cl.addWidget(t)
        canvas.setMinimumHeight(280)
        cl.addWidget(canvas)
        card.setStyleSheet(
            f"#diagCard {{ background: {TOK['bg_elev']}; "
            f"border: 1px solid {TOK['line']}; border-radius: 6px; }}"
        )
        return card

    @staticmethod
    def _combo_style() -> str:
        return f"""
            QComboBox {{
                background: {TOK['bg_elev']};
                color: {TOK['ink']};
                border: 1px solid {TOK['line_strong']};
                border-radius: 6px;
                padding: 5px 8px;
                font-family: '{pfd_fonts.SANS}';
                font-size: {FONT_HINT[1]}pt;
            }}
            QComboBox:hover {{ border: 1px solid {TOK['accent_soft']}; }}
            QComboBox::drop-down {{ border: 0; }}
            QComboBox QAbstractItemView {{
                background: {TOK['bg_elev']};
                border: 1px solid {TOK['line_strong']};
                selection-background-color: {TOK['accent_tint']};
                selection-color: {TOK['ink']};
            }}
        """

    # ─── DOF + Footer ────────────────────────────────────
    def _update_footer(self):
        b = self.block
        if not b:
            return
        cbm = self._compute_cbm(b)
        if cbm:
            s = f"${cbm:,.0f}".replace(",", " ")
            if cbm >= 1e6:
                s = f"${cbm/1e6:.2f}M"
            self._stat_capex_val.setText(s + " USD")
        else:
            self._stat_capex_val.setText("—")

        # OPEX/h — aproximación: si el bloque tiene duty != 0 y heat_source,
        # cost por hora puede estimarse. Por ahora, placeholder.
        self._stat_opex_val.setText("—")

        # Conversión (solo reactores con reacciones activas)
        if _is_reactor(b.eq_type):
            n_act = len(getattr(b, "reactions", []) or [])
            if n_act > 0:
                self._stat_conv_val.setText(f"{n_act} rxn")
            else:
                self._stat_conv_val.setText("—")
            self._stat_conv_lbl.setVisible(True)
            self._stat_conv_val.setVisible(True)
        else:
            self._stat_conv_lbl.setVisible(False)
            self._stat_conv_val.setVisible(False)

        # Stats derivados HX: Área (o Steam si WHB) + ΔT_lm·F efectivo
        hx_stats = getattr(self, "_stat_hxA_lbl", None)
        if hx_stats is not None:
            show = _is_hx(b.eq_type)
            if show:
                vm = self._hx_viewmodel()
                if vm and vm.get("whb"):
                    self._stat_hxA_lbl.setText("Steam")
                    self._stat_hxA_val.setText(
                        f"{int(round(vm['whb']['steam_kg_per_h'])):,}".replace(",", " ")
                        + " kg/h")
                else:
                    self._stat_hxA_lbl.setText("Área")
                    S = float(getattr(b, "S", 0) or 0)
                    self._stat_hxA_val.setText(f"{S:,.0f} m²".replace(",", " ") if S else "—")
                dtlm = (vm or {}).get("dTlm")
                F = (vm or {}).get("F", 1.0)
                if dtlm is not None:
                    eff = dtlm * F
                    bad = (vm and (vm.get("approach") is not None
                           and vm["approach"] < 0 or F < 0.75))
                    self._stat_hxdt_val.setText(f"{eff:.1f} K")
                    self._stat_hxdt_val.setStyleSheet(
                        f"color:{TOK['danger'] if bad else TOK['ink_mute']};")
                else:
                    self._stat_hxdt_val.setText("—")
            # Área/Steam siempre que sea HX; ΔT_lm·F sólo si está disponible
            self._stat_hxA_lbl.setVisible(show)
            self._stat_hxA_val.setVisible(show)
            dt_ok = show and (vm or {}).get("dTlm") is not None
            self._stat_hxdt_lbl.setVisible(dt_ok)
            self._stat_hxdt_val.setVisible(dt_ok)

    def _update_dof_badges(self):
        b = self.block
        if not b:
            return
        # badge "reactividad" = n/total
        if _is_reactor(b.eq_type):
            try:
                import reactions_db as rdb
                total = len(rdb.list_ids())
            except Exception:
                total = 0
            n_act = len(getattr(b, "reactions", []) or [])
            self._sidebar.set_badge("reactividad", f"{n_act}/{total}" if total else f"{n_act}")
            # DOF heurístico: si hay reacciones, OK; si es reactor sin rxn, warn 1
            if n_act == 0:
                self._sidebar.set_dof("warn", 1)
            else:
                self._sidebar.set_dof("ok", 0)
        else:
            self._sidebar.set_dof("ok", 0)
        # badge economía
        self._sidebar.set_badge("economia", "$")

    @staticmethod
    def _compute_cbm(b) -> float:
        try:
            d = eq.bare_module_cost(b.eq_type, float(b.S),
                                    P_op_bar=float(getattr(b, "P_op_bar", 1.0) or 1.0))
            return float(d.get("CBM", 0.0) or 0.0)
        except Exception:
            return 0.0

    # ─── Persistencia ────────────────────────────────────
    def _error_de_datos(self) -> str:
        """Por qué no se puede guardar lo escrito; vacío si está bien.

        El 0 sí vale: es el tamaño de los equipos que todavía no se
        dimensionaron."""
        d = self._estado_seccion()
        if not d["S"] >= 0:      # atrapa también nan
            return "El tamaño S no puede ser negativo."
        if d["n"] < 1:
            return "Las unidades en paralelo tienen que ser 1 o más."
        return ""

    def _do_save(self) -> bool:
        """True si lo escrito quedó guardado."""
        if not self.block:
            return False
        error = self._error_de_datos()
        if error:
            # lo escrito se queda en el panel para que se corrija
            QMessageBox.warning(self, "Dato no válido",
                                f"{error}\n\nNo se guardó nada.")
            return False
        if self._on_before_save:
            self._on_before_save()
        try:
            for attr, valor in self._pendientes.items():
                setattr(self.block, attr, valor)
            self._apply_to_block()
        except Exception as e:
            QMessageBox.critical(
                self, "Error al guardar",
                f"No se pudo aplicar los cambios:\n{e}"
            )
            return False
        if self._on_save:
            self._on_save()
        # guardado: lo que queda a la vista es la nueva línea base
        self._pendientes = {}
        self._equipo_pendiente = None
        self._base_seccion = self._estado_seccion()
        # invalida el view-model HX: S/duty pudieron cambiar tras el solver
        self._hx_vm_cache = None
        # refresca footer post-save (CBM puede haber cambiado por S, P_op)
        self._update_footer()
        self._update_dof_badges()
        # también re-popula streams (T/P pueden haber cambiado tras solver)
        self._streams.populate(
            self._projected_streams_in(),
            self._projected_streams_out(),
            block_tag=self.block.name,
        )
        return True

    def _apply_to_block(self, b=None):
        """Persiste los valores actuales de los SpecField + extras al Block
        (o a `b`, una copia, para saber qué cambiaría sin tocarlo).

        Solo persistimos los campos que están EN el panel actualmente
        renderizado. Para los que no están renderizados, el valor del Block
        permanece intacto.
        """
        if b is None:
            b = self.block
        # Tag (siempre presente en el header)
        nt = self._header.tag()
        if nt:
            b.name = nt

        f = self._fields
        # ─── Identidad ───
        # S es el tamaño del PROCESO (sizing).  Si algún día el modo selección
        # de Fichas Técnicas escribe acá el S de un modelo comercial, el costeo
        # Turton usa el techo del bastidor → CAPEX inflado.  El equipo comercial
        # va en Block.equipo_comercial.  Ver test_equipos_comerciales.py.
        if "S" in f:
            try: b.S = float(self._parse_num(f["S"].value()))
            except Exception: pass
        if "n" in f:
            try: b.n = int(float(self._parse_num(f["n"].value())))
            except Exception: pass
        # ─── Termo ───
        # El usuario escribe en la unidad ACTIVA; el modelo guarda en la
        # suya (T_op en K, el resto en canónicas).  `a_canonica` es la
        # inversa exacta de lo que pintó la sección — las dos direcciones
        # se mueven juntas o el dato se corrompe sin aviso.
        if "T_op_K" in f:
            try:
                v = self._parse_num(f["T_op_K"].value())
                b.T_op_K = (funits.a_kelvin(funits.a_canonica_editada(
                    v, b.T_op_K, "°C", "{:.1f}", de_kelvin_modelo=True))
                    if v else 0.0)
            except Exception: pass
        if "P_op_bar" in f:
            try:
                v = self._parse_num(f["P_op_bar"].value())
                b.P_op_bar = (funits.a_canonica_editada(
                    v, b.P_op_bar, "bar", "{:.2f}") if v else 1.0)
            except Exception: pass
        if "delta_p_bar" in f:
            try:
                v = self._parse_num(f["delta_p_bar"].value())
                b.delta_p_bar = (funits.a_canonica_editada(
                    v, b.delta_p_bar, "bar", "{:.3f}") if v else 0.0)
            except Exception: pass
        if "duty" in f:
            try:
                v = self._parse_num(f["duty"].value())
                b.duty = (funits.a_canonica_editada(
                    v, b.duty, "kW", "{:.4g}") if v else 0.0)
                b.duty_locked = (f["duty"].state() == "spec")
            except Exception: pass
        if "heat_of_reaction" in f:
            try:
                v = self._parse_num(f["heat_of_reaction"].value())
                b.heat_of_reaction = float(v) if v else 0.0
            except Exception: pass
        # ─── Reactividad ───
        if "reactor_volume_L" in f:
            try:
                v = self._parse_num(f["reactor_volume_L"].value())
                b.reactor_volume_L = float(v) if v else 0.0
            except Exception: pass
        if "batch_time_s" in f:
            try:
                v = self._parse_num(f["batch_time_s"].value())
                b.batch_time_s = float(v) if v else 3600.0
            except Exception: pass
        if "reactor_mode" in self._extras:
            cb = self._extras["reactor_mode"]
            b.reactor_mode = cb.currentData() or "equilibrium"
        if self._reaction_rows:
            b.reactions = [rid for rid, row in self._reaction_rows if row.isOn()]
        # custom reactions (lista in-memory de dicts)
        if hasattr(self, "_custom_rxns_data"):
            b.custom_reactions = list(self._custom_rxns_data)
        # ─── Predictor rxn (Fase 8) ───
        if "allow_reactions" in self._extras:
            b.allow_reactions = bool(self._extras["allow_reactions"].isChecked())
        if self._predictor_rows:
            # Solo se decide sobre las reacciones mostradas; un id activo
            # que el último análisis ya no lista se conserva (no se pierde
            # en silencio al guardar).
            shown = {rid for rid, _ in self._predictor_rows}
            kept = [rid for rid in (getattr(b, "active_reactions", []) or [])
                    if rid not in shown]
            b.active_reactions = list(dict.fromkeys(
                kept + [rid for rid, cb in self._predictor_rows
                        if cb.isChecked()]))
        # ─── Columna ───
        for key, attr in (
            ("column_N_stages", "column_N_stages"),
            ("column_x_D_LK", "column_x_D_LK"),
            ("column_x_B_LK", "column_x_B_LK"),
            ("column_R_factor", "column_R_factor"),
        ):
            if key in f:
                try:
                    v = self._parse_num(f[key].value())
                    val = float(v) if v else 0.0
                    if attr == "column_N_stages":
                        setattr(b, attr, int(val))
                    else:
                        setattr(b, attr, val)
                except Exception:
                    pass
        if "column_method" in self._extras:
            cb = self._extras["column_method"]
            b.column_method = cb.currentData() or "fug"
        if "column_active" in self._extras:
            b.column_active = bool(self._extras["column_active"].isChecked())
        if "column_LK" in self._extras:
            b.column_LK = self._extras["column_LK"].text().strip()
        if "column_HK" in self._extras:
            b.column_HK = self._extras["column_HK"].text().strip()
        # ─── Flash VLE ───
        if "flash_active" in self._extras:
            b.flash_active = bool(self._extras["flash_active"].isChecked())
        # Mismo par pintar/guardar que Termo: T_flash vive en K, P en bar.
        for key, canon in (("flash_T_K", "°C"), ("flash_P_bar", "bar")):
            if key in f:
                v = self._parse_num(f[key].value())
                try:
                    if not v:
                        setattr(b, key, 0.0)
                    elif key == "flash_T_K":
                        setattr(b, key, funits.a_kelvin(
                            funits.a_canonica_editada(
                                v, getattr(b, key, 0.0), canon, "{:.2f}",
                                de_kelvin_modelo=True)))
                    else:
                        setattr(b, key, funits.a_canonica_editada(
                            v, getattr(b, key, 0.0), canon, "{:.3f}"))
                except Exception:
                    pass
        # ─── Modos especiales ───
        for key in ("separator_active", "dryer_active", "crystallizer_active",
                    "evaporator_active", "cyclone_active"):
            if key in self._extras:
                setattr(b, key, bool(self._extras[key].isChecked()))
        # Separador mecánico unificado (mech_sep_active): al guardarlo se
        # limpia el legacy separator/cyclone_active → mech es la única fuente.
        if "mech_sep_active" in self._extras:
            b.mech_sep_active = bool(self._extras["mech_sep_active"].isChecked())
            if b.mech_sep_active:
                b.separator_active = False
                b.cyclone_active = False
        if "mech_sep_target_phase" in self._extras:
            cb = self._extras["mech_sep_target_phase"]
            b.mech_sep_target_phase = cb.currentData() or "solid"
        # A3.1 — trampa de vapor
        if "econ_fuel" in self._extras:
            b.econ_fuel = self._extras["econ_fuel"].currentData() or ""
        if "trap_type" in self._extras:
            b.trap_type = self._extras["trap_type"].currentData() or "termodinamica"
        if "trap_failed_open" in self._extras:
            b.trap_failed_open = bool(self._extras["trap_failed_open"].isChecked())
        for key in ("solids_recovery", "cake_moisture", "final_moisture",
                    "crystal_yield", "concentration_factor",
                    "collection_efficiency", "mech_sep_efficiency",
                    # A3.4
                    "prv_set_pressure_bar", "dsh_target_T_C",
                    "dsh_sat_margin_K", "dsh_water_max_kg_h",
                    # A3.3
                    "da_pressure_bar", "da_vent_fraction", "da_steam_max_kg_h",
                    "psv_set_pressure_bar", "psv_capacity_kg_h",
                    "psv_relief_load_kg_h", "psv_overpressure_pct",
                    "psv_backpressure_bar",
                    # A3.1
                    "trap_back_pressure_bar", "trap_orifice_mm",
                    "trap_discharge_coef",
                    # A3.2
                    "flash_tank_pressure_bar",
                    # A3.5
                    "boiler_tds_feed_ppm", "boiler_tds_max_ppm",
                    # A3.6
                    "econ_gas_out_C", "econ_acid_dew_C",
                    "econ_fuel_sulfur_pct", "econ_so3_conversion_pct"):
            if key in f:
                v = self._parse_num(f[key].value())
                try:
                    setattr(b, key, float(v) if v else 0.0)
                except Exception:
                    pass
        # A3.5 — la fracción de purga se edita en %
        if "boiler_blowdown_pct" in f:
            v = self._parse_num(f["boiler_blowdown_pct"].value())
            try:
                pct = float(v) if v else 0.0
            except Exception:
                pct = None
            if pct is not None:
                b.boiler_blowdown_fraction = min(max(pct / 100.0, 0.0), 0.99)
        if "mech_sep_cake_moisture" in f:
            sf_m = f["mech_sep_cake_moisture"]
            txt = str(sf_m.value() or "").strip()
            painted = getattr(sf_m, "_painted", None)
            if painted is not None and txt == painted[0]:
                b.mech_sep_cake_moisture = painted[1]      # sin editar
            else:
                v = self._parse_num(txt)
                try:
                    pct = float(v) if v else 0.0
                except Exception:
                    pct = None
                if pct is not None:
                    # fracción 0 ≤ x < 1 (el solver la acota a 0.95)
                    b.mech_sep_cake_moisture = min(max(pct / 100.0, 0.0), 0.95)
        for key in ("solute_component", "moisture_component", "volatile_component"):
            if key in self._extras:
                setattr(b, key, self._extras[key].text().strip())
        if "solid_components" in self._extras:
            txt = self._extras["solid_components"].text().strip()
            b.solid_components = [t.strip() for t in txt.split(",")
                                  if t.strip()] if txt else []
        # ─── Sizing ───
        if "U_override" in f:
            v = self._parse_num(f["U_override"].value())
            try:
                b.U_override = float(v) if v else None
            except Exception:
                b.U_override = None
        if "dtlm_override" in f:
            v = self._parse_num(f["dtlm_override"].value())
            try:
                b.dtlm_override = float(v) if v else None
            except Exception:
                b.dtlm_override = None
        if "packing_type" in self._extras:
            b.packing_type = self._extras["packing_type"].currentData() or ""
        for key in ("tray_spacing_m", "K_souders_brown", "column_head_height_m",
                    "tray_efficiency", "HETP_m", "efficiency"):
            if key in f:
                v = self._parse_num(f[key].value())
                try:
                    setattr(b, key, float(v) if v else 0.0)
                except Exception:
                    pass
        # ─── Utility ───
        if "heat_source" in self._extras:
            cb = self._extras["heat_source"]
            data = cb.currentData()
            b.heat_source = data if data else ""
        # ─── Ficha técnica: equipo comercial declarado ───
        # Único punto donde la elección del combo llega al Block: elegir
        # un modelo solo la deja pendiente en el panel, y «Cancelar» la
        # descarta.  Si la Ficha no está renderizada (el usuario eligió y
        # cambió de sección) vale la pendiente.
        if "equipo_comercial" in self._extras:
            cb = self._extras["equipo_comercial"]
            data = cb.currentData()
            b.equipo_comercial = data if data else ""
        elif self._equipo_pendiente is not None:
            b.equipo_comercial = self._equipo_pendiente

    @staticmethod
    def _parse_num(s: str) -> str:
        """Coma o punto decimal, con o sin miles; `float()` decide."""
        return funits.normalizar_numero(s)


# ════════════════════════════════════════════════════════
#  DOCK CONTENEDOR
# ════════════════════════════════════════════════════════

class BlockInspectorDock(QDockWidget):
    """QDockWidget slide-out con el BlockInspectorPanel adentro.

    Se construye una sola vez en FlowsheetMainWindow y se reusa via show_for().
    """

    def __init__(self, parent=None):
        super().__init__("Inspector", parent)
        self.setObjectName("BlockInspectorDock")
        self.setAllowedAreas(Qt.RightDockWidgetArea | Qt.LeftDockWidgetArea)
        self.setFeatures(
            QDockWidget.DockWidgetMovable |
            QDockWidget.DockWidgetFloatable |
            QDockWidget.DockWidgetClosable
        )
        # Mínimo REDUCIDO (PANEL_MIN) para que la ventana quepa en pantallas
        # chicas; el ancho por defecto sigue siendo PANEL_W vía resizeDocks
        # en show_for().  (Antes el mínimo era PANEL_W y forzaba la ventana
        # más grande que la pantalla → setGeometry warning + equipos tapados.)
        self.setMinimumWidth(PANEL_MIN)
        # title bar custom — el panel ya tiene su propio header con
        # tag/close, así que escondemos el de Qt para no duplicar.
        # Mantenemos un widget vacío como title para permitir drag.
        empty_tb = QWidget(self); empty_tb.setFixedHeight(0)
        self.setTitleBarWidget(empty_tb)

        self.panel = BlockInspectorPanel(self)
        self.panel.closeRequested.connect(self.hide)
        self.setWidget(self.panel)
        self.hide()

    def hay_cambios_pendientes(self) -> bool:
        return not self.isHidden() and self.panel.hay_cambios_pendientes()

    def show_for(self, block, flowsheet, on_save=None, on_before_save=None):
        if self.hay_cambios_pendientes():
            if block is self.panel.block:
                self.raise_()          # ya está abierto: no pisar lo escrito
                return
            if not self.panel.resolver_pendientes():
                return
        self.panel.load_block(block, flowsheet, on_save=on_save,
                              on_before_save=on_before_save)
        self.show()
        self.raise_()
        # Ancho por defecto = PANEL_W en pantallas grandes, acotado en chicas.
        # Se aplica tras show() para que el dock ya esté acoplado a la ventana.
        try:
            mw = self.parent()
            if mw is not None and hasattr(mw, "resizeDocks"):
                mw.resizeDocks([self], [dock_default_width(mw)], Qt.Horizontal)
        except Exception:
            pass


# ════════════════════════════════════════════════════════
#  PREFERENCIAS — diálogo
# ════════════════════════════════════════════════════════

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QRadioButton


class PreferencesDialog(QDialog):
    """Pequeño diálogo accesible desde Vista > Preferencias…

    Tres grupos exclusivos: Tema (light/dark), Densidad
    (compact/cozy/comfy), Acento (teal/terracota/cobalto/oliva).

    Al pulsar Aplicar: muta TOK + persiste a disco + emite
    PrefsBus.signal() para que widgets vivos se reconstruyan.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Preferencias")
        self.setMinimumWidth(420)
        cur = current_prefs()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20); lay.setSpacing(18)

        # ── Tema ──
        lay.addWidget(self._group_title("Tema"))
        self._theme_group = QButtonGroup(self)
        themes_row = QHBoxLayout(); themes_row.setSpacing(10)
        for key, label in [("light", "Claro"), ("dark", "Oscuro")]:
            rb = QRadioButton(label)
            rb.setChecked(cur["theme"] == key)
            rb.setProperty("value", key)
            self._theme_group.addButton(rb)
            themes_row.addWidget(rb)
        themes_row.addStretch(1)
        wrap = QFrame(); wrap.setLayout(themes_row); lay.addWidget(wrap)

        # ── Densidad ──
        lay.addWidget(self._group_title("Densidad"))
        self._density_group = QButtonGroup(self)
        dens_row = QHBoxLayout(); dens_row.setSpacing(10)
        for key, label in [("compact", "Compacta"), ("cozy", "Cómoda"),
                           ("comfy", "Amplia")]:
            rb = QRadioButton(label)
            rb.setChecked(cur["density"] == key)
            rb.setProperty("value", key)
            self._density_group.addButton(rb)
            dens_row.addWidget(rb)
        dens_row.addStretch(1)
        wrap = QFrame(); wrap.setLayout(dens_row); lay.addWidget(wrap)

        # ── Acento ──
        lay.addWidget(self._group_title("Color de acento"))
        self._accent_group = QButtonGroup(self)
        acc_row = QHBoxLayout(); acc_row.setSpacing(10)
        for key, label in [("teal", "Teal"), ("terracota", "Terracota"),
                           ("cobalto", "Cobalto"), ("oliva", "Oliva")]:
            rb = QRadioButton(label)
            rb.setChecked(cur["accent"] == key)
            rb.setProperty("value", key)
            self._accent_group.addButton(rb)
            # swatch
            swatch_color = ACCENTS[key]["accent"]
            rb.setStyleSheet(
                f"QRadioButton::indicator {{ width: 14px; height: 14px; }} "
                f"QRadioButton {{ padding: 4px 8px; "
                f"border-left: 4px solid {swatch_color}; "
                f"padding-left: 10px; }}"
            )
            acc_row.addWidget(rb)
        acc_row.addStretch(1)
        wrap = QFrame(); wrap.setLayout(acc_row); lay.addWidget(wrap)

        # nota
        note = QLabel(
            "Tema, densidad y acento se aplican en vivo a toda la app "
            "(lienzo, topbar, paneles).  La exportación PDF/SVG/PNG "
            "sale siempre en papel claro salvo que actives «Exportar "
            "como se ve» en Archivo ▸ Exportar."
        )
        note.setWordWrap(True)
        note.setStyleSheet(
            f"color:{TOK['ink_soft']}; font-size:{FONT_HINT[1]}pt; "
            f"background:{TOK['bg_mute']}; padding:8px; border-radius:6px;"
        )
        lay.addWidget(note)

        # botones
        bb = QDialogButtonBox(
            QDialogButtonBox.Apply | QDialogButtonBox.Close, parent=self
        )
        bb.button(QDialogButtonBox.Apply).setText("Aplicar")
        bb.button(QDialogButtonBox.Close).setText("Cerrar")
        bb.button(QDialogButtonBox.Apply).clicked.connect(self._do_apply)
        bb.button(QDialogButtonBox.Close).clicked.connect(self.accept)
        lay.addWidget(bb)

    def _group_title(self, text: str) -> QLabel:
        l = QLabel(text)
        l.setFont(qfont(FONT_LABEL))
        l.setStyleSheet(f"color:{TOK['ink']}; letter-spacing:0.5px;")
        return l

    def _picked(self, group: QButtonGroup) -> Optional[str]:
        btn = group.checkedButton()
        if btn is None: return None
        return btn.property("value")

    def _do_apply(self):
        theme   = self._picked(self._theme_group)
        density = self._picked(self._density_group)
        accent  = self._picked(self._accent_group)
        changed = apply_preferences(theme=theme, density=density, accent=accent)
        if changed:
            save_prefs_to_disk()
            _PrefsBus.emit()

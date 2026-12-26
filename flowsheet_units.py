"""
FLOWSHEET UNITS — conversión de unidades de flujo másico para la UI.

El modelo guarda mass_flow internamente en **tm/año** (siempre).
Para mostrar valores en la UI, convertimos hacia/desde esta unidad
canónica.

API:
  FLOW_UNITS                       lista de (clave, label) en orden de menú
  to_display(value_tm_yr, unit)    tm/año → unidad de display
  from_display(value, unit)        unidad de display → tm/año
  format_flow(value_tm_yr, unit)   string para UI (ej "11.000 tm/año")

Unidades soportadas (sin requerir peso molecular):

    tm/año    tonelada métrica por año            (1)
    kg/h      kilogramo por hora                  (1000/8760)
    kg/s      kilogramo por segundo               (1000/(8760·3600))
    t/d       tonelada por día                    (1/365)
    lb/h      libra por hora                      (2204.62/8760)

Para soportar kmol/hr o flujo en moles habría que extender Stream
con peso molecular del fluido — out of scope.

OPERACIÓN
  asumimos operación continua 8760 h/año (factor de servicio 100%).
  Si el proyecto define operating_hours_per_year en el flowsheet,
  ese override aplica.  Hoy usamos 8760 fijo.
"""

HOURS_PER_YEAR = 8760.0
SEC_PER_YEAR   = HOURS_PER_YEAR * 3600.0


# Factor de conversión: tm/año × factor = unidad_display
# inverso: unidad_display / factor = tm/año
FLOW_FACTORS = {
    "tm/año":  1.0,
    "kg/h":    1000.0 / HOURS_PER_YEAR,
    "kg/s":    1000.0 / SEC_PER_YEAR,
    "t/d":     1.0 / 365.0,
    "lb/h":    2204.6226 / HOURS_PER_YEAR,
}

# Orden de aparición en menús
FLOW_UNITS_ORDER = ["tm/año", "kg/h", "kg/s", "t/d", "lb/h"]


def to_display(value_tm_yr, unit):
    """tm/año (modelo) → valor en la unidad de display."""
    if unit not in FLOW_FACTORS:
        return value_tm_yr
    return float(value_tm_yr) * FLOW_FACTORS[unit]


def from_display(value, unit):
    """unidad de display → tm/año (modelo)."""
    if unit not in FLOW_FACTORS or FLOW_FACTORS[unit] == 0:
        return float(value)
    return float(value) / FLOW_FACTORS[unit]


def format_flow(value_tm_yr, unit):
    """String formateado para UI.  Usa formato adecuado según la
    magnitud de la unidad."""
    v = to_display(value_tm_yr, unit)
    if unit == "kg/s":
        return f"{v:.3g} {unit}"
    if abs(v) < 1:
        return f"{v:.3g} {unit}"
    if abs(v) < 100:
        return f"{v:.2f} {unit}"
    if abs(v) < 100_000:
        return f"{v:,.0f} {unit}".replace(",", " ")
    return f"{v:.3e} {unit}"


# ════════════════════════════════════════════════════════
#  SISTEMA GLOBAL DE UNIDADES (flujo + T + P + energía)
# ════════════════════════════════════════════════════════
# Unidades canónicas del modelo: flujo tm/año · T °C · P bar · energía kW.
# El "sistema activo" elige una unidad de display por magnitud; afecta UI
# y exportación.  Default = unidades del modelo (no cambia el look actual
# hasta que el usuario elija otro sistema con el botón global).

TEMP_UNITS_ORDER     = ["°C", "K", "°F"]
PRESSURE_UNITS_ORDER = ["bar", "kPa", "atm", "psi", "MPa"]
ENERGY_UNITS_ORDER   = ["kW", "MW", "Gcal/h", "MMBtu/h", "hp"]

# bar × factor = unidad
PRESSURE_FACTORS = {
    "bar": 1.0, "kPa": 100.0, "MPa": 0.1,
    "atm": 1.0 / 1.01325, "psi": 14.503773773,
}
# kW × factor = unidad
ENERGY_FACTORS = {
    "kW": 1.0, "MW": 1e-3,
    "Gcal/h": 0.000859845, "MMBtu/h": 0.00341214, "hp": 1.3410220896,
}

# Presets de sistema de unidades (el "botón general")
UNIT_SYSTEMS = {
    "Modelo (tm/año)":      {"flow": "tm/año", "temp": "°C", "pressure": "bar", "energy": "kW"},
    "Métrico (ingeniería)": {"flow": "kg/h",   "temp": "°C", "pressure": "bar", "energy": "kW"},
    "SI estricto":          {"flow": "kg/s",   "temp": "K",  "pressure": "kPa", "energy": "kW"},
    "Imperial (US)":        {"flow": "lb/h",   "temp": "°F", "pressure": "psi", "energy": "MMBtu/h"},
    "Magnitudes grandes":   {"flow": "t/d",    "temp": "°C", "pressure": "bar", "energy": "MW"},
}
UNIT_SYSTEMS_ORDER = ["Modelo (tm/año)", "Métrico (ingeniería)", "SI estricto",
                      "Imperial (US)", "Magnitudes grandes"]

_ACTIVE = dict(UNIT_SYSTEMS["Modelo (tm/año)"])


def active():
    """Copia del dict de unidades activas (flow/temp/pressure/energy)."""
    return dict(_ACTIVE)


def active_unit(quantity):
    return _ACTIVE.get(quantity)


def set_quantity(quantity, unit):
    if quantity in _ACTIVE:
        _ACTIVE[quantity] = unit


def set_system(name):
    """Aplica un preset global.  Devuelve True si existe."""
    if name in UNIT_SYSTEMS:
        _ACTIVE.update(UNIT_SYSTEMS[name])
        return True
    return False


def current_system():
    """Nombre del preset que coincide con el estado activo, o 'Personalizado'."""
    for name, units in UNIT_SYSTEMS.items():
        if all(_ACTIVE.get(k) == v for k, v in units.items()):
            return name
    return "Personalizado"


# ── Temperatura (canónica °C; offset, no factor puro) ──
def conv_temp(value_C, unit=None):
    unit = unit or _ACTIVE["temp"]
    if value_C is None:
        return None
    if unit == "K":
        return float(value_C) + 273.15
    if unit in ("°F", "F"):
        return float(value_C) * 9.0 / 5.0 + 32.0
    return float(value_C)


def fmt_temp(value_C, unit=None):
    unit = unit or _ACTIVE["temp"]
    v = conv_temp(value_C, unit)
    return "—" if v is None else f"{v:.1f} {unit}"


# ── Presión (canónica bar) ──
def conv_pressure(value_bar, unit=None):
    unit = unit or _ACTIVE["pressure"]
    if value_bar is None:
        return None
    return float(value_bar) * PRESSURE_FACTORS.get(unit, 1.0)


def fmt_pressure(value_bar, unit=None):
    unit = unit or _ACTIVE["pressure"]
    v = conv_pressure(value_bar, unit)
    if v is None:
        return "—"
    if abs(v) >= 1000:
        return f"{v:,.0f} {unit}".replace(",", " ")
    return f"{v:.3g} {unit}"


# ── Energía / potencia (canónica kW) ──
def conv_energy(value_kW, unit=None):
    unit = unit or _ACTIVE["energy"]
    if value_kW is None:
        return None
    return float(value_kW) * ENERGY_FACTORS.get(unit, 1.0)


def fmt_energy(value_kW, unit=None):
    unit = unit or _ACTIVE["energy"]
    v = conv_energy(value_kW, unit)
    if v is None:
        return "—"
    if abs(v) >= 10000:
        return f"{v:,.0f} {unit}".replace(",", " ")
    return f"{v:.4g} {unit}"


# ── Flujo (wrappers que usan la unidad activa por default) ──
def conv_flow(value_tm_yr, unit=None):
    return to_display(value_tm_yr, unit or _ACTIVE["flow"])


def fmt_flow(value_tm_yr, unit=None):
    return format_flow(value_tm_yr, unit or _ACTIVE["flow"])


# ── Formateo por unidad CANÓNICA ──────────────────────────────────
# Las capas de datos (datasheet.datasheet_spec, equipment_design, los
# atributos del solver) hablan siempre en unidades canónicas: °C, bar,
# kW, tm/año.  Quien MUESTRA tiene que traducir a la unidad activa, y
# hasta ahora cada superficie se acordaba por su cuenta — o no: el
# inspector imprimía «105 °C» mientras las burbujas del mismo panel
# decían «378.1 K» (auditoría UI 3 §2.1).
#
# `fmt_canonica` es el único punto que hay que llamar: recibe el valor y
# la unidad en que ese valor viene, y devuelve el texto en la unidad que
# el usuario eligió.  Una magnitud sin sistema alternativo (m², m³/h, m,
# kg/h de vapor…) se devuelve tal cual — el sistema de unidades cubre
# cuatro magnitudes, no todas, y fingir lo contrario sería peor que no
# convertir.
_CANONICAS = {
    "°C": lambda v: fmt_temp(v),
    "C":  lambda v: fmt_temp(v),
    "bar": lambda v: fmt_pressure(v),
    "kW": lambda v: fmt_energy(v),
    "tm/año": lambda v: fmt_flow(v),
    "tm/a": lambda v: fmt_flow(v),
    "t/a": lambda v: fmt_flow(v),
}


# Qué magnitud del sistema le corresponde a cada unidad canónica.
_MAGNITUD = {
    "°C": "temp", "C": "temp",
    "bar": "pressure",
    "kW": "energy",
    "tm/año": "flow", "tm/a": "flow", "t/a": "flow",
}


def es_canonica(unit) -> bool:
    """¿Esta unidad participa del sistema de unidades activo?"""
    return (unit or "").strip() in _CANONICAS


def unidad_activa_de(unit_canon):
    """Unidad en la que se va a MOSTRAR algo dado en `unit_canon`."""
    mag = _MAGNITUD.get((unit_canon or "").strip())
    return _ACTIVE[mag] if mag else unit_canon


def partes_canonica(value, unit_canon, fallback="—"):
    """Como `fmt_canonica`, pero devuelve (valor, unidad) por separado.

    Para las superficies que pintan el número y su unidad con estilos
    distintos —burbujas de corriente, celdas de la tabla— y que si no
    tendrían que partir el string formateado, cosa que se rompe con los
    miles separados por espacio ('1 001 kPa')."""
    u = unidad_activa_de(unit_canon)
    txt = fmt_canonica(value, unit_canon, fallback)
    if txt == fallback:
        return fallback, u
    if u and txt.endswith(u):
        txt = txt[:-len(u)].strip()
    return txt, u


def a_canonica(value, unit_canon, unit=None):
    """INVERSA de `fmt_canonica`: lo que el usuario escribió, en la unidad
    activa, de vuelta a la canónica que guarda el modelo.

    Existe para los campos EDITABLES.  Un campo que se pinta convertido y
    se guarda sin convertir corrompe el dato en silencio: el usuario ve
    221.0 rotulado °F, escribe 230 pensando en °F, y el modelo se queda
    con 230 °C.  Por eso las dos direcciones viven juntas acá y se testean
    como round-trip — si alguien toca una, la otra tiene que seguirla."""
    if value is None or value == "":
        return None
    v = float(value)
    mag = _MAGNITUD.get((unit_canon or "").strip())
    if mag is None:
        return v                       # magnitud fuera del sistema
    u = unit or _ACTIVE[mag]
    if mag == "temp":
        if u == "K":
            return v - 273.15
        if u in ("°F", "F"):
            return (v - 32.0) * 5.0 / 9.0
        return v
    if mag == "pressure":
        return v / PRESSURE_FACTORS.get(u, 1.0)
    if mag == "energy":
        return v / ENERGY_FACTORS.get(u, 1.0)
    if mag == "flow":
        return from_display(v, u)
    return v


def normalizar_numero(texto):
    """Texto escrito por el usuario → texto que `float()` entiende.

    Acepta coma o punto decimal y separadores de miles:
      «1,5» → 1.5 · «1.234,5» → 1234.5 · «1,234.5» → 1234.5
      «1 234,5» → 1234.5 · «1.234.567» y «1,234,567» → 1234567

    Un único separador es SIEMPRE el decimal («1,234» → 1.234), igual que
    en la tabla de composición.  Si los grupos de miles no son de tres
    cifras («1,2,3») se devuelve el texto tal cual: `float()` lo rechaza y
    el modelo conserva su valor, en vez de guardar otro número."""
    s = "".join(str(texto or "").split())      # incluye espacios duros y finos
    n_coma, n_punto = s.count(","), s.count(".")
    if n_coma + n_punto <= 1:
        return s.replace(",", ".")
    if n_coma and n_punto:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        miles = "." if dec == "," else ","
        if s.count(dec) > 1:
            return s
        entera, frac = s.split(dec)
    else:
        miles, entera, frac = ("," if n_coma else "."), s, ""
    grupos = entera.lstrip("+-").split(miles)
    if not (1 <= len(grupos[0]) <= 3 and all(len(g) == 3 for g in grupos[1:])
            and all(g.isdigit() for g in grupos)):
        return s
    return entera.replace(miles, "") + (f".{frac}" if frac else "")


def a_canonica_editada(texto, actual_canon, unit_canon, fmt="{:.1f}",
                       de_kelvin_modelo=False):
    """Lo que el usuario dejó en un campo, de vuelta a canónica —
    respetando lo que NO tocó.

    El display redondea: 105 °C se pinta como «378.1» K, y volver de
    378.1 da 104.95 °C.  Abrir el inspector y guardar sin escribir nada
    desplazaría el valor por el solo hecho de haberlo mirado.  Así que
    primero se compara el texto del campo con el que se habría pintado
    desde el valor actual: si son el mismo, el usuario no editó y se
    devuelve el valor del modelo intacto.

    `de_kelvin_modelo`: el valor guardado está en kelvin (Block.T_op_K)."""
    if texto is None or texto == "":
        return None
    base = de_kelvin(actual_canon) if de_kelvin_modelo else actual_canon
    if base is not None:
        mag = _MAGNITUD.get((unit_canon or "").strip())
        if mag == "temp":
            pintado = conv_temp(base)
        elif mag == "pressure":
            pintado = conv_pressure(base)
        elif mag == "energy":
            pintado = conv_energy(base)
        elif mag == "flow":
            pintado = conv_flow(base)
        else:
            pintado = base
        try:
            if fmt.format(pintado).strip() == str(texto).strip():
                return base            # sin editar: el modelo manda
        except (ValueError, TypeError):
            pass
    try:
        return a_canonica(texto, unit_canon)
    except (ValueError, TypeError):
        # Texto que no es un número: NO se toca el modelo.  Los callers ya
        # envuelven esto en try/except, pero dejarlo explícito acá es lo
        # honesto — «no pude leer lo que escribiste» debe conservar el
        # dato, nunca escribir uno inventado.
        return base


def de_kelvin(T_K):
    """K → °C canónico. Varias superficies guardan T en kelvin."""
    return None if T_K is None else float(T_K) - 273.15


def a_kelvin(T_C):
    """°C canónico → K. Inversa de `de_kelvin`, para los campos que el
    modelo guarda en kelvin (`Block.T_op_K`, `flash_T_K`)."""
    return None if T_C is None else float(T_C) + 273.15


# CUIDADO al usar esto con DIFERENCIAS de temperatura (ΔT_LMTD, approach,
# ΔT_min): una diferencia se convierte con el FACTOR pero sin el OFFSET —
# 10 °C de salto son 18 °F, no 50 °F.  `conv_temp`/`a_canonica` aplican el
# offset porque están pensadas para temperaturas ABSOLUTAS.  Hoy ninguna
# diferencia pasa por acá (la memoria de cálculo se queda en las unidades
# del cálculo, ver auditoría UI 3 §2.1); si algún día hace falta, va una
# función aparte y no un parámetro más en esta.


def de_kg_s(mdot_kg_s):
    """kg/s → tm/año canónico (el modelo guarda flujo anual)."""
    if mdot_kg_s is None:
        return None
    return float(mdot_kg_s) / FLOW_FACTORS["kg/s"]


def fmt_canonica(value, unit, fallback="—"):
    """Formatea `value`, expresado en la unidad canónica `unit`, según el
    sistema activo.  Devuelve valor + unidad, listo para pintar."""
    if value is None or value == "":
        return fallback
    u = (unit or "").strip()
    fn = _CANONICAS.get(u)
    if fn is None:
        # Magnitud fuera del sistema: se muestra tal cual vino.
        if isinstance(value, (int, float)):
            txt = f"{float(value):g}"
        else:
            txt = str(value)
        return f"{txt} {u}".strip()
    try:
        return fn(float(value))
    except (TypeError, ValueError):
        return f"{value} {u}".strip()

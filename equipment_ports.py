"""
EQUIPMENT_PORTS — catálogo de puertos por tipo de equipo + tags ISA-5.1.

Cada eq_type del catálogo de equipment_costs.py se mapea a un dict de
puertos:

    {port_name: (side, frac)}

donde:
  side ∈ {'left', 'right', 'top', 'bottom'}
  frac ∈ [0, 1]   posición fraccional sobre ese lado
                  (0 = arriba/izquierda, 1 = abajo/derecha)

Los nombres de puerto siguen convenciones de ingeniería química:

  HX shell-and-tube:  tube_in / tube_out / shell_in / shell_out
  Bomba / compresor:  succion / descarga
  Reactor:            alimentacion / producto / util_in / util_out
  Tanque flash:       alimentacion / vapor / liquido
  Columna:            alimentacion / vapor_tope / liquido_fondo
                      reflujo / reboiler / extraccion_lateral
  Tanque:             entrada / salida
  Horno:              proceso_in / proceso_out / combustible / chimenea

Los tags de bloque siguen ISA-5.1:

  E   = heat exchanger / cooler / condenser / reboiler
  P   = pump
  K   = compressor
  R   = reactor
  T   = tower / column
  V   = vessel / flash drum
  F   = fired heater / furnace
  TK  = storage tank
  FN  = fan / blower
  FL  = filter
  DR  = dryer
  EV  = evaporator
  CR  = crystallizer

Numeración: empieza en 101 (101–199 = unidad de proceso 1).
"""


# ======================================================
# CATÁLOGOS DE PUERTOS POR CATEGORÍA
# ======================================================

# Heat exchanger genérico (shell-and-tube): 4 puertos de proceso/servicio
# + vent del shell + drenaje del shell para flexibilidad de armado.
HX_PORTS = {
    "tube_in":    ("left",   0.30),
    "tube_out":   ("right",  0.30),
    "shell_in":   ("right",  0.70),
    "shell_out":  ("left",   0.70),
    "shell_vent": ("top",    0.5),     # venteo del shell-side
    "shell_drain":("bottom", 0.5),     # drenaje del shell-side
}

# Air cooler: proceso + aire + un par adicional para multi-pass (manifold
# de 2 pasos por tubo, común en air-coolers grandes).
AIR_COOLER_PORTS = {
    "proceso_in":   ("left",   0.30),
    "proceso_out":  ("right",  0.30),
    "proceso_in_2": ("left",   0.70),
    "proceso_out_2":("right",  0.70),
    "aire_in":      ("bottom", 0.5),
    "aire_out":     ("top",    0.5),
}

# Reboiler kettle: lado proceso + lado servicio + vent / drain.
REBOILER_PORTS = {
    "liq_in":      ("left",   0.30),
    "vap_out":     ("right",  0.30),
    "steam_in":    ("left",   0.70),
    "cond_out":    ("right",  0.70),
    "vent":        ("top",    0.50),
    "drain":       ("bottom", 0.50),
}

# Pump
PUMP_PORTS = {
    "succion":   ("left",   0.5),
    "descarga":  ("right",  0.5),
    "drain":     ("bottom", 0.5),     # drenaje de casing
}

# Compressor / Fan — succion, descarga, intercooler tap (gas grande),
# drain del casing.
COMPRESSOR_PORTS = {
    "succion":         ("left",   0.5),
    "descarga":        ("right",  0.5),
    "intercooler_in":  ("top",    0.30),
    "intercooler_out": ("top",    0.70),
    "drain":           ("bottom", 0.5),
}

# Reactor con servicios de utilidad (chaqueta o serpentín).
REACTOR_PORTS = {
    "alimentacion":   ("left",   0.25),
    "alimentacion_2": ("left",   0.50),    # co-feed
    "alimentacion_3": ("left",   0.75),    # third feed (cat., promoter)
    "producto":       ("right",  0.30),
    "producto_2":     ("right",  0.70),    # side draw o purge
    "util_in":        ("top",    0.30),
    "util_out":       ("top",    0.70),
    "venteo":         ("top",    0.50),    # alivio de presión
    "drenaje":        ("bottom", 0.5),
}

# Vessel vertical (flash drum, separador): más puertos para drenaje, vent,
# segunda alimentación, recirculación.
VESSEL_VERT_PORTS = {
    "alimentacion":   ("left",   0.40),
    "alimentacion_2": ("left",   0.70),
    "vapor":          ("top",    0.5),
    "venteo":         ("top",    0.20),    # alivio
    "liquido":        ("bottom", 0.5),
    "drenaje":        ("bottom", 0.20),
    "recirculacion":  ("right",  0.5),
    # Aliases compat con Storage tank (algunos ejemplos viejos usan estos
    # nombres): entrada → alimentacion, salida → liquido.
    "entrada":        ("left",   0.40),
    "salida":         ("bottom", 0.5),
}

# Vessel horizontal (KO drum): similar al vertical pero con vapor + drain
# laterales.
VESSEL_HORZ_PORTS = {
    "alimentacion":   ("left",   0.40),
    "alimentacion_2": ("left",   0.70),
    "vapor":          ("top",    0.70),
    "venteo":         ("top",    0.30),
    "liquido":        ("right",  0.5),
    "drenaje":        ("bottom", 0.20),
    "interfase":      ("bottom", 0.70),    # extracción de interfase
    "entrada":        ("left",   0.40),
    "salida":         ("right",  0.5),
}

# Tower / columna — con múltiples cortes laterales y alimentaciones
# (típico en CDU, hidrocracker, FCC).
TOWER_PORTS = {
    # entradas / salidas principales
    "alimentacion":      ("left",   0.5),
    "vapor_tope":        ("top",    0.5),
    "liquido_fondo":     ("bottom", 0.5),
    "reflujo":           ("top",    0.20),
    "reboiler":          ("bottom", 0.20),
    # extracción lateral por defecto (compat con ejemplos viejos)
    "extraccion_lateral":("right",  0.5),
    # múltiples cortes laterales (alto = liviano, bajo = pesado)
    "extraccion_alta":   ("right",  0.30),    # ~25-30% desde el tope (nafta pesada)
    "extraccion_media":  ("right",  0.50),    # mitad (querosén)
    "extraccion_baja":   ("right",  0.70),    # ~70% (diésel ligero)
    # alimentaciones secundarias (multi-feed columns)
    "alimentacion_alta": ("left",   0.30),
    "alimentacion_baja": ("left",   0.70),
    # entrada de stripping steam (cerca del fondo)
    "stripping_steam":   ("bottom", 0.50),
}

# Storage tank: entradas/salidas + vent + drenaje + recirculación
TANK_PORTS = {
    "entrada":       ("top",    0.30),
    "entrada_2":     ("top",    0.70),     # segunda alimentación (makeup)
    "salida":        ("bottom", 0.30),
    "recirculacion": ("right",  0.5),      # loop de mezcla / circulation
    "venteo":        ("top",    0.5),      # vent atmospheric
    "drenaje":       ("bottom", 0.70),     # drain to sewer
}

# Fired heater / horno: multi-pass + aire de combustión.
FURNACE_PORTS = {
    "proceso_in":    ("left",   0.30),
    "proceso_out":   ("right",  0.30),
    "proceso_in_2":  ("left",   0.70),     # 2do paso de tubo
    "proceso_out_2": ("right",  0.70),
    "combustible":   ("bottom", 0.30),
    "aire_in":       ("bottom", 0.70),     # aire de combustión forzada
    "chimenea":      ("top",    0.5),
}

# Solids: filter, dryer, evaporator, crystallizer.
SOLIDS_PORTS = {
    "alimentacion":   ("left",   0.5),
    "producto":       ("right",  0.30),
    "producto_2":     ("right",  0.70),    # licor madre / segunda fase
    "util_in":        ("top",    0.30),
    "util_out":       ("top",    0.70),
    "venteo":         ("top",    0.5),
    "drenaje":        ("bottom", 0.5),
}

# Evaporador (A4): los puertos de sólidos más el par de calefacción con
# los nombres del rehervidor kettle (steam_in / cond_out, como su
# REBOILER_PORTS: vapor por la izquierda, condensado por la derecha).
# Entran abajo, a la altura de la calandria: el vapor por el mismo lado que
# la alimentación y el condensado hacia el retorno.  Sin esos dos puertos
# conectados el evaporador se comporta como antes (calor como duty).
EVAPORATOR_PORTS = dict(SOLIDS_PORTS)
EVAPORATOR_PORTS.update({
    "steam_in":       ("left",   0.88),    # vapor de calefacción
    "cond_out":       ("right",  0.88),    # condensado de la calandria
})

# Mixer: 4 entradas, 1 salida — para flexibilidad cuando el user
# necesita mezclar más de 2 corrientes.
MIXER_PORTS = {
    "alimentacion_1": ("left",   0.20),
    "alimentacion_2": ("left",   0.45),
    "alimentacion_3": ("left",   0.65),
    "alimentacion_4": ("left",   0.85),
    "producto":       ("right",  0.50),
    # aliases para compat con ejemplos viejos
    "entrada1":       ("left",   0.20),
    "entrada2":       ("left",   0.45),
    "salida":         ("right",  0.50),
}

# Splitter: 1 entrada, 4 salidas (flow divider con varias rutas).
SPLITTER_PORTS = {
    "alimentacion":   ("left",   0.50),
    "producto_1":     ("right",  0.20),
    "producto_2":     ("right",  0.45),
    "producto_3":     ("right",  0.65),
    "producto_4":     ("right",  0.85),
    # aliases compat
    "entrada":        ("left",   0.50),
    "salida_1":       ("right",  0.20),
    "salida_2":       ("right",  0.45),
}

# Cyclone gas/sólido: feed lateral, gas arriba, sólido abajo + venteo extra.
CYCLONE_PORTS = {
    "alimentacion":   ("left",   0.30),
    "alimentacion_2": ("left",   0.70),
    "venteo":         ("top",    0.50),
    "producto":       ("bottom", 0.50),
    "drenaje":        ("bottom", 0.20),
}

# Decanter: 1+ entrada, 2 fases + drenaje de interfase.
DECANTER_PORTS = {
    "alimentacion":   ("left",   0.30),
    "alimentacion_2": ("left",   0.70),
    "fase_liviana":   ("right",  0.30),
    "fase_pesada":    ("right",  0.70),
    "interfase":      ("bottom", 0.50),
    "venteo":         ("top",    0.50),
}

# Centrifuga: líquido + sólido + agua de lavado.
CENTRIFUGE_PORTS = {
    "alimentacion":   ("left",   0.30),
    "agua_lavado":    ("top",    0.30),    # wash water
    "liquido":        ("right",  0.30),
    "solido":         ("bottom", 0.50),
    "drenaje":        ("bottom", 0.80),
}

# Válvulas: 1-in / 1-out + drenaje
VALVE_PORTS = {
    "alimentacion":   ("left",   0.50),
    "producto":       ("right",  0.50),
    "drenaje":        ("bottom", 0.50),
}

# A3.4 — estación reductora (modelo en steam_station.py).
# Válvula reductora (PRV): 1-in / 1-out a la altura del cuerpo del glifo.
PRV_PORTS = {
    "entrada":        ("left",   0.58),
    "salida":         ("right",  0.58),
}
# Desobrecalentador: vapor por la izquierda, agua de inyección desde
# arriba (la boquilla del glifo), vapor desobrecalentado a la derecha.
DESUPERHEATER_PORTS = {
    "entrada":        ("left",   0.50),
    "agua_in":        ("top",    0.50),
    "salida":         ("right",  0.50),
}

# A3.3 — desaireador (modelo en deaerator.py): domo de bandejas sobre el
# tanque de almacenamiento.  Los líquidos (retorno, makeup) entran por el
# domo, el vapor de calentamiento por el tanque, el venteo sale por la
# cima del domo y el BFW saturado por el fondo del tanque.
DEAERATOR_PORTS = {
    "retorno":             ("left",   0.22),
    "makeup":              ("left",   0.40),
    "vapor_calentamiento": ("right",  0.70),
    "venteo":              ("top",    0.38),
    "salida":              ("bottom", 0.70),
}

# Válvula de seguridad (PSV, A3.7 — modelo en safety_valve.py): la PSV
# va en un ramal en T sobre la línea protegida.  entrada/salida son la
# línea (abajo, como el glifo) y venteo es la descarga en ángulo (ISA 5.1
# dibuja la PSV como válvula de ángulo: entra por abajo, sale de costado).
# alimentacion/producto: alias del VALVE_PORTS que tenía la válvula de
# alivio antes de A3.7 (archivos guardados con esos nombres).
PSV_PORTS = {
    "entrada":        ("left",   0.76),
    "salida":         ("right",  0.76),
    "venteo":         ("right",  0.46),
    "alimentacion":   ("left",   0.76),
    "producto":       ("right",  0.76),
}

# Mirilla / visor de flujo en línea (A3.8): paso directo, sin balance
# propio.  Va aguas abajo de las trampas para ver si descargan condensado
# o dejan pasar vapor.
SIGHT_GLASS_PORTS = {
    "entrada":        ("left",   0.50),
    "salida":         ("right",  0.50),
}

# A3.1 — trampa de vapor (modelo en steam_trap.py): entra condensado (y
# el vapor que llegue) por la izquierda, descarga al retorno por la
# derecha y el vapor retenido sigue en el sistema de vapor por arriba
# (opcional: trampa de pierna de drenaje de un cabezal).
STEAM_TRAP_PORTS = {
    "entrada":        ("left",   0.56),
    "descarga":       ("right",  0.56),
    "vapor":          ("top",    0.50),
}

# A3.2 — tanque flash de revaporizado (modelo en flash_tank.py): entra
# condensado de alta presión por la izquierda (varias trampas pueden
# llegar al mismo tanque), sale vapor flash por arriba y condensado por
# abajo, ambos saturados a la presión del tanque.
FLASH_TANK_PORTS = {
    "entrada":        ("left",   0.40),
    "entrada_2":      ("left",   0.65),
    # A4: el receptor de baja recibe cuatro trampas (E-101, E-104 y los
    # dos evaporadores); flash_tank.py mezcla todas las entradas.
    "entrada_3":      ("left",   0.85),
    "entrada_4":      ("bottom", 0.22),
    "vapor":          ("top",    0.50),
    "liquido":        ("bottom", 0.50),
}

# A3.6 — economizador de gases de chimenea (modelo en economizer.py):
# banco de tubos en el ducto; el gas sube por fuera (shell_in abajo →
# shell_out arriba, a la chimenea) y el BFW va por los tubos en
# contracorriente (tube_in arriba a la derecha → tube_out abajo a la
# izquierda).  Nombres de HX para que el solver lo trate con sus dos
# lados separados, como a los demás intercambiadores.
ECONOMIZER_PORTS = {
    "shell_in":       ("bottom", 0.50),
    "shell_out":      ("top",    0.50),
    "tube_in":        ("right",  0.30),
    "tube_out":       ("left",   0.70),
}

# Boiler de vapor (caldera) — recibe agua + combustible, produce
# vapor a varios niveles + tiene blowdown y chimenea.
BOILER_PORTS = {
    "agua_in":      ("left",   0.5),    # boiler feed water tratada
    "combustible":  ("bottom", 0.30),   # fuel gas o petróleo
    "vapor_out":    ("right",  0.5),    # steam principal
    "blowdown":     ("bottom", 0.70),   # purga de sales
    "chimenea":     ("top",    0.5),    # gases de combustión
}

# Cooling tower — recibe agua caliente del proceso, devuelve fría;
# pierde agua por evaporación, requiere makeup y blowdown.
COOLING_TOWER_PORTS = {
    "agua_caliente": ("top",   0.30),   # warm return from process
    "agua_fria":     ("bottom",0.5),    # cold supply to process
    "makeup":        ("left",  0.5),    # agua de reposición
    "aire":          ("left",  0.80),   # air enters the direct-contact tower
    "blowdown":      ("bottom",0.80),   # purga concentración
    "vapor_loss":    ("top",   0.70),   # pérdida por evaporación
}

# Atmósfera / ambiente — source/sink de aire, chimenea, blowdown, etc.
# (corrientes auxiliares auto-instanciadas).  Tiene ambos puertos: salida
# (cuando actúa de fuente, p.ej. aire de entrada) y entrada (cuando actúa
# de sumidero, p.ej. chimenea/venteo).
AMBIENT_PORTS = {
    "entrada": ("top",    0.5),
    "salida":  ("bottom", 0.5),
}

# Header de utility (lazo cerrado): supply en top, return en bottom — ambos
# puertos del mismo lado para que las dos corrientes se vean como UN lazo.
UTIL_HEADER_PORTS = {
    "salida":  ("right", 0.30),   # supply OUT  → al equipo
    "entrada": ("right", 0.70),   # return IN   ← del equipo
}

# Fallback (equipos no catalogados)
DEFAULT_PORTS = {
    "in":  ("left",  0.5),
    "out": ("right", 0.5),
}


# ======================================================
# CLASIFICACIÓN POR TIPO — para colorear los puertos
# ======================================================
# Cada puerto se clasifica en uno de:
#   process_in   — entrada de proceso (feed, alimentación, succión, reflujo)
#   process_out  — salida de proceso (producto, descarga, vapor_tope,
#                   liquido_fondo, fase_*)
#   utility_in   — entrada de servicio (steam, CW, jacket, shell, util_in)
#   utility_out  — salida de servicio (cond, jacket out, shell out)
#   fuel         — combustible
#   vent         — venteo / atmósfera / chimenea / blowdown
#   drain        — drenaje
#   aux          — fallback (puerto raro o multi-uso)

PORT_KIND_BY_NAME = {
    # ── PROCESO IN ─────────────────────────────────────────
    "tube_in":         "process_in",
    "proceso_in":      "process_in",
    "proceso_in_2":    "process_in",
    "alimentacion":    "process_in",
    "alimentacion_1":  "process_in",
    "alimentacion_2":  "process_in",
    "alimentacion_3":  "process_in",
    "alimentacion_4":  "process_in",
    "alimentacion_alta":"process_in",
    "alimentacion_baja":"process_in",
    "entrada":         "process_in",
    "entrada1":        "process_in",
    "entrada2":        "process_in",
    "entrada_2":       "process_in",
    "entrada_3":       "process_in",
    "entrada_4":       "process_in",
    "succion":         "process_in",
    "reflujo":         "process_in",
    "reboiler":        "process_in",
    "liq_in":          "process_in",
    "agua_in":         "process_in",
    "agua_caliente":   "process_in",      # cooling tower warm return
    "aire":            "process_in",      # cooling tower air supply
    "stripping_steam": "process_in",
    "makeup":          "process_in",
    # A3.3 — desaireador
    "retorno":             "process_in",
    "vapor_calentamiento": "process_in",
    "in":              "process_in",
    # ── PROCESO OUT ────────────────────────────────────────
    "tube_out":        "process_out",
    "proceso_out":     "process_out",
    "proceso_out_2":   "process_out",
    "producto":        "process_out",
    "producto_1":      "process_out",
    "producto_2":      "process_out",
    "producto_3":      "process_out",
    "producto_4":      "process_out",
    "salida":          "process_out",
    "salida_1":        "process_out",
    "salida_2":        "process_out",
    "descarga":        "process_out",
    "vapor":           "process_out",
    "vapor_tope":      "process_out",
    "vapor_out":       "process_out",
    "vap_out":         "process_out",
    "liquido":         "process_out",
    "liquido_fondo":   "process_out",
    "fase_liviana":    "process_out",
    "fase_pesada":     "process_out",
    "solido":          "process_out",
    "agua_fria":       "process_out",     # cooling tower cold supply
    "extraccion_lateral":"process_out",
    "extraccion_alta": "process_out",
    "extraccion_media":"process_out",
    "extraccion_baja": "process_out",
    "interfase":       "process_out",
    "recirculacion":   "process_out",
    "out":             "process_out",
    # ── UTILITY IN ─────────────────────────────────────────
    "shell_in":        "utility_in",
    "util_in":         "utility_in",
    "steam_in":        "utility_in",
    "intercooler_in":  "utility_in",
    "agua_lavado":     "utility_in",
    # ── UTILITY OUT ────────────────────────────────────────
    "shell_out":       "utility_out",
    "util_out":        "utility_out",
    "cond_out":        "utility_out",
    "intercooler_out": "utility_out",
    # ── FUEL ───────────────────────────────────────────────
    "combustible":     "fuel",
    # ── VENT / ATMOSPHERE ──────────────────────────────────
    "chimenea":        "vent",
    "venteo":          "vent",
    "vent":            "vent",
    "shell_vent":      "vent",
    "vapor_loss":      "vent",
    "blowdown":        "vent",
    "aire_in":         "vent",            # intake atmosférico
    "aire_out":        "vent",
    # ── DRAIN ──────────────────────────────────────────────
    "drenaje":         "drain",
    "drain":           "drain",
    "shell_drain":     "drain",
}


def get_port_kind(eq_type: str, port_name: str) -> str:
    """Clasifica un puerto en una de 8 categorías para colorearlo.
    Returns 'process_in' | 'process_out' | 'utility_in' | 'utility_out'
            | 'fuel' | 'vent' | 'drain' | 'aux'."""
    return PORT_KIND_BY_NAME.get(port_name, "aux")


EQUIPMENT_PORTS = {
    "Heat exch. — U-tube":          HX_PORTS,
    "Heat exch. — floating head":   HX_PORTS,
    "Heat exch. — fixed tube":      HX_PORTS,
    "Heat exch. — flat plate":      HX_PORTS,
    "Heat exch. — multiple pipe":   HX_PORTS,
    "Heat exch. — double pipe":     HX_PORTS,
    "Heat exch. — spiral plate":    HX_PORTS,
    "Heat exch. — air cooler":      AIR_COOLER_PORTS,
    "Heat exch. — kettle reboiler": REBOILER_PORTS,
    # WHB (Sinnott): shell-tube clásico — tube=proceso caliente, shell=BFW/steam.
    "Heat exch. — WHB packaged":      HX_PORTS,
    "Heat exch. — WHB field erected": HX_PORTS,
    # Condensadores (mismos puertos que su HX padre):
    "Heat exch. — condenser shell-tube":  HX_PORTS,
    "Heat exch. — condenser air-cooled":  AIR_COOLER_PORTS,

    "Pump — centrifugal":           PUMP_PORTS,
    "Pump — positive displacement": PUMP_PORTS,
    "Pump — reciprocating":         PUMP_PORTS,

    "Compressor — axial":           COMPRESSOR_PORTS,
    "Compressor — centrifugal":     COMPRESSOR_PORTS,
    "Compressor — reciprocating":   COMPRESSOR_PORTS,
    "Compressor — rotary":          COMPRESSOR_PORTS,
    "Fan — axial":                  COMPRESSOR_PORTS,
    "Fan — centrifugal radial":     COMPRESSOR_PORTS,

    # Turbinas/expansores: mismos puertos que compresor (succión/descarga);
    # la dirección del trabajo la da P_out < P_in (duty < 0).
    "Turbine — steam":              COMPRESSOR_PORTS,
    "Turbine — gas (axial)":        COMPRESSOR_PORTS,
    "Turbine — radial expander":    COMPRESSOR_PORTS,

    "Reactor — autoclave":          REACTOR_PORTS,
    "Reactor — jacketed agitated":  REACTOR_PORTS,
    "Reactor — jacketed non-agit.": REACTOR_PORTS,
    "Reactor — PFR (tubular)":      REACTOR_PORTS,
    "Reactor — CSTR (agitado)":     REACTOR_PORTS,

    "Vessel — vertical":            VESSEL_VERT_PORTS,
    "Vessel — horizontal":          VESSEL_HORZ_PORTS,

    "Tower (column shell)":         TOWER_PORTS,

    "Storage tank — cone roof":     TANK_PORTS,
    "Storage tank — floating roof": TANK_PORTS,

    "Fired heater — non-reformer":  FURNACE_PORTS,
    "Fired heater — reformer":      FURNACE_PORTS,

    "Filter — belt":                SOLIDS_PORTS,
    "Dryer — drum":                 SOLIDS_PORTS,
    "Evaporator — vertical":        EVAPORATOR_PORTS,
    "Crystallizer":                 SOLIDS_PORTS,

    # Mixers / splitters
    "Mixer — impeller":              MIXER_PORTS,
    "Mixer — inline":                MIXER_PORTS,
    "Mixer — static":                MIXER_PORTS,
    "Splitter — flow divider":       SPLITTER_PORTS,

    # Separadores adicionales
    "Centrifuge — disc stack":       CENTRIFUGE_PORTS,
    "Centrifuge — decanter":         CENTRIFUGE_PORTS,
    "Cyclone — gas/solid":           CYCLONE_PORTS,
    "Decanter — gravity":            DECANTER_PORTS,

    # Válvulas
    "Valve — control globe":         VALVE_PORTS,
    # A3.4 — estación reductora
    "Valve — pressure reducing":     PRV_PORTS,
    "Attemperator — spray":         DESUPERHEATER_PORTS,
    # A3.3 — desaireador
    "Deaerator — tray":              DEAERATOR_PORTS,
    "Valve — relief":                PSV_PORTS,
    "Sight glass — flow":            SIGHT_GLASS_PORTS,
    # A3.1 — trampa de vapor
    "Steam trap":                    STEAM_TRAP_PORTS,
    # A3.2 — tanque flash de revaporizado
    "Flash tank — condensate":       FLASH_TANK_PORTS,
    # A3.6 — economizador de gases de chimenea
    "Heat exch. — economizer":       ECONOMIZER_PORTS,
    "Valve — 3-way":                 SPLITTER_PORTS,  # 1 in, 2 out

    # Utilities (planta de servicios)
    "Boiler — fire tube":           BOILER_PORTS,
    "Boiler — water tube":          BOILER_PORTS,
    "Cooling tower — induced draft":COOLING_TOWER_PORTS,
    "Cooling tower — natural draft":COOLING_TOWER_PORTS,
    "Ambient":                      AMBIENT_PORTS,
    "Utility header":               UTIL_HEADER_PORTS,
}


# ======================================================
# ISA-5.1 PREFIXES PARA NAMING AUTOMÁTICO
# ======================================================

ISA_PREFIX = {
    "Heat exch. — U-tube":          "E",
    "Heat exch. — floating head":   "E",
    "Heat exch. — fixed tube":      "E",
    "Heat exch. — flat plate":      "E",
    "Heat exch. — multiple pipe":   "E",
    "Heat exch. — double pipe":     "E",
    "Heat exch. — spiral plate":    "E",
    "Heat exch. — air cooler":      "E",
    "Heat exch. — kettle reboiler": "E",
    "Heat exch. — WHB packaged":      "E",
    "Heat exch. — WHB field erected": "E",
    # Condensadores: hueco preexistente detectado por el gate de cadena
    # (test_equipment_catalog_chain) — caían al prefijo default.
    "Heat exch. — condenser shell-tube": "E",
    "Heat exch. — condenser air-cooled": "E",

    "Pump — centrifugal":           "P",
    "Pump — positive displacement": "P",
    "Pump — reciprocating":         "P",

    "Compressor — axial":           "K",
    "Compressor — centrifugal":     "K",
    "Compressor — reciprocating":   "K",
    "Compressor — rotary":          "K",
    "Fan — axial":                  "FN",
    "Fan — centrifugal radial":     "FN",

    "Turbine — steam":              "TB",
    "Turbine — gas (axial)":        "TB",
    "Turbine — radial expander":    "TB",

    "Reactor — autoclave":          "R",
    "Reactor — jacketed agitated":  "R",
    "Reactor — jacketed non-agit.": "R",
    "Reactor — PFR (tubular)":      "R",
    "Reactor — CSTR (agitado)":     "R",

    "Vessel — vertical":            "V",
    "Vessel — horizontal":          "V",

    "Tower (column shell)":         "T",

    "Storage tank — cone roof":     "TK",
    "Storage tank — floating roof": "TK",

    "Fired heater — non-reformer":  "F",
    "Fired heater — reformer":      "F",

    "Filter — belt":                "FL",
    "Dryer — drum":                 "DR",
    "Evaporator — vertical":        "EV",
    "Crystallizer":                 "CR",

    "Tray — sieve":                 "TR",
    "Tray — valve":                 "TR",
    "Packing — random":             "PK",
    "Packing — structured":         "PK",

    # Mixers / splitters
    "Mixer — impeller":              "MX",
    "Mixer — inline":                "MX",
    "Mixer — static":                "MX",
    "Splitter — flow divider":       "SP",
    # Separadores adicionales
    "Centrifuge — disc stack":       "CF",
    "Centrifuge — decanter":         "CF",
    "Cyclone — gas/solid":           "CY",
    "Decanter — gravity":            "D",
    # Válvulas
    "Valve — control globe":         "FV",
    # A3.4 — ISA 5.1: regulador de presión autoactuado = PCV; el
    # desobrecalentador no tiene letra ISA: tag de equipo DSH.
    "Valve — pressure reducing":     "PCV",
    "Attemperator — spray":         "DSH",
    # A3.3 — desaireador: tag de equipo DA (ISA 5.1 no lo cubre).
    "Deaerator — tray":              "DA",
    "Valve — relief":                "PSV",
    # ISA 5.1, tabla 1: F (flujo) + G (vidrio, dispositivo de visión).
    "Sight glass — flow":            "FG",
    # A3.1 — trampa de vapor: ST (steam trap), tag usual en P&ID de vapor
    # (ISA 5.1 no le asigna letra propia; es un accesorio de línea).
    "Steam trap":                    "ST",
    # A3.2 — tanque flash: recipiente (V), como los demás recipientes.
    "Flash tank — condensate":       "V",
    # A3.6 — economizador: intercambiador (E), como los demás.
    "Heat exch. — economizer":       "E",
    "Valve — 3-way":                 "FV",

    # Utilities — caldera B-101, torre CT-101
    "Boiler — fire tube":           "B",
    "Boiler — water tube":          "B",
    "Cooling tower — induced draft":"CT",
    "Cooling tower — natural draft":"CT",
}


# ======================================================
# HELPERS
# ======================================================

def get_ports(eq_type):
    """Dict {port_name: (side, frac)} para el eq_type.
    Si no está catalogado, devuelve DEFAULT_PORTS."""
    return EQUIPMENT_PORTS.get(eq_type, DEFAULT_PORTS)


def _recovery_outlet_names(block):
    """Ordered outlet names declared by this block, not the type catalog."""
    if not (getattr(block, "component_recovery_active", False)
            or getattr(block, "lumped_yield_active", False)):
        return ()
    recoveries = getattr(block, "component_recoveries", {})
    names = list(recoveries) if isinstance(recoveries, dict) else []
    names.append(getattr(block, "component_recovery_default_port", ""))
    return tuple(dict.fromkeys(name for name in names
                               if isinstance(name, str) and name))


def get_block_ports(block):
    """Copy of catalog ports plus this block's specified recovery outlets.

    Recovery outlets are process outlets on the right. Redistribute the whole
    right side so custom names never coincide with each other or a catalog dot.
    Static callers of get_ports() and other blocks keep their original geometry.
    """
    ports = dict(get_ports(block.eq_type))
    names = _recovery_outlet_names(block)
    if names:
        for name in names:
            ports[name] = ("right", 0.5)
        right = [name for name, (side, _) in ports.items() if side == "right"]
        for index, name in enumerate(right, 1):
            ports[name] = ("right", index / (len(right) + 1))
    return ports


def get_block_port_kind(block, port_name):
    """Classify declared recovery outlets as process, including custom names."""
    if port_name in _recovery_outlet_names(block):
        return "process_out"
    return get_port_kind(block.eq_type, port_name)


def get_isa_prefix(eq_type):
    """Prefix ISA-5.1 para naming ('E', 'P', ...).
    'X' si el eq_type no está en el catálogo."""
    return ISA_PREFIX.get(eq_type, "X")


def next_block_name(eq_type, existing_names):
    """Siguiente nombre disponible para un bloque de este eq_type
    usando ISA prefix + autoincrement empezando en 101.

    existing_names: iterable con todos los nombres ya en el flowsheet.

    Ejemplo: si existen E-101 y E-102, devuelve 'E-103'.
    """
    prefix = get_isa_prefix(eq_type)
    used = set(existing_names)
    n = 101
    while f"{prefix}-{n}" in used:
        n += 1
    return f"{prefix}-{n}"


def autoselect_outlet(eq_type, used_ports=()):
    """Primer puerto de salida disponible para un eq_type.
    Prioriza lado right > top > bottom > left.
    used_ports: nombres ya conectados como salida en este bloque."""
    ports = get_ports(eq_type)
    used = set(used_ports)
    for preferred_side in ("right", "top", "bottom", "left"):
        for pname, (side, _frac) in ports.items():
            if side == preferred_side and pname not in used:
                return pname
    return next(iter(ports))


def autoselect_inlet(eq_type, used_ports=()):
    """Primer puerto de entrada disponible.
    Prioriza lado left > top > bottom > right."""
    ports = get_ports(eq_type)
    used = set(used_ports)
    for preferred_side in ("left", "top", "bottom", "right"):
        for pname, (side, _frac) in ports.items():
            if side == preferred_side and pname not in used:
                return pname
    return next(iter(ports))


# ======================================================
# AUTO-CONFIG DE reactor_mode AL CREAR EL BLOQUE
# ======================================================
# Algunos eq_types del catálogo implican un modelo de solver
# específico (Capa 5).  Cuando el usuario arrastra uno de estos
# desde la biblioteca, el bloque debe nacer con reactor_mode ya
# seteado para que el solver lo trate como PFR/CSTR sin que el
# user tenga que abrir el diálogo de edición.
#
# Los reactores físicos (autoclave, jacketed agitated/non-agit.)
# NO están acá: quedan en "equilibrium" (default backward-compat),
# y el user elige el modo manualmente si quiere cinética.
REACTOR_MODE_BY_TYPE = {
    "Reactor — PFR (tubular)":  "pfr",
    "Reactor — CSTR (agitado)": "cstr",
    "Reactor — autoclave":      "batch",   # autoclave = batch agitado
}


def default_reactor_mode(eq_type):
    """Devuelve el reactor_mode implícito por el tipo de equipo, o
    None si el tipo no fuerza un modo (caso normal: el bloque usa
    el default de la dataclass Block, 'equilibrium')."""
    return REACTOR_MODE_BY_TYPE.get(eq_type)


def apply_type_defaults(block):
    """Aplica defaults dependientes del eq_type a un Block recién
    creado.  Hoy solo configura reactor_mode para PFR/CSTR; es el
    punto único de extensión para futuros defaults por tipo.

    Idempotente: solo escribe reactor_mode si el tipo lo fuerza.
    No toca reactor_volume_L (lo declara el user) — pero el solver
    ya avisa con un mensaje claro si V<=0 en modo pfr/cstr."""
    mode = default_reactor_mode(block.eq_type)
    if mode is not None:
        block.reactor_mode = mode
    return block


# ======================================================
# CLASIFICACIÓN PARA LABOR (Turton §8.3)
# ======================================================
# Fórmula de Turton para operadores por turno:
#   Nol = (6.29 + 31.7·P² + 0.23·Nnp)^0.5
# donde:
#   P   = etapas que manejan sólidos particulados
#         (filter, dryer, evaporator, crystallizer, ...)
#   Nnp = equipos no-particulados que sí cuentan
#         (HX, reactor, tower, vessel, compresor, horno)
# Bombas, tanques de almacenamiento, fans/blowers
# tradicionalmente NO se cuentan (Turton/Towler).
# Operadores totales año = Nol × 4.5  (cobertura 24/7 +
# vacaciones + ausentismo, factor estándar Turton).

LABOR_CLASSIFICATION = {
    # particulate (manejo de sólidos) — entran en P
    "Filter — belt":                "particulate",
    "Dryer — drum":                 "particulate",
    "Evaporator — vertical":        "particulate",
    "Crystallizer":                 "particulate",

    # excluidos del conteo (Turton/Towler)
    "Pump — centrifugal":           "excluded",
    "Pump — positive displacement": "excluded",
    "Pump — reciprocating":         "excluded",
    "Storage tank — cone roof":     "excluded",
    "Storage tank — floating roof": "excluded",
    "Fan — axial":                  "excluded",
    "Fan — centrifugal radial":     "excluded",
    "Tray — sieve":                 "excluded",  # interno de columna
    "Tray — valve":                 "excluded",
    "Packing — random":             "excluded",  # interno de columna
    "Packing — structured":         "excluded",
    # A3.4 — accesorios de la línea de vapor, sin operador propio.
    "Valve — pressure reducing":    "excluded",
    "Attemperator — spray":        "excluded",
    # Accesorio de línea, no equipo con operador (A3.8).
    "Sight glass — flow":           "excluded",
    # A3.1 — accesorio de línea, no equipo con operador.
    "Steam trap":                   "excluded",
}

# default para los que no estén en el dict arriba: non-particulate
DEFAULT_LABOR_CLASS = "non-particulate"

# parámetros Turton — defaults vienen de econ_defaults.py (perfil activo).
# Acá quedan como aliases para back-compat con código que importaba estos
# nombres directo; las funciones de costing los releen del profile.
try:
    import econ_defaults as _econ
    TURTON_SHIFT_FACTOR  = _econ.get_labor()["shift_factor"]
    TURTON_SALARY_USD_YR = _econ.get_labor()["salary_per_operator_usd_yr"]
except Exception:
    TURTON_SHIFT_FACTOR  = 4.5
    TURTON_SALARY_USD_YR = 25_000


def labor_class_for(eq_type):
    """Devuelve 'particulate', 'non-particulate' o 'excluded'."""
    return LABOR_CLASSIFICATION.get(eq_type, DEFAULT_LABOR_CLASS)


def count_for_labor(blocks):
    """Cuenta (P, Nnp, excluded) para la fórmula Turton.

    blocks: iterable de objetos con atributo .eq_type y .n
    (cantidad de unidades en paralelo: cuentan como N unidades).
    """
    P = Nnp = excl = 0
    for b in blocks:
        cls = labor_class_for(b.eq_type)
        units = max(1, int(getattr(b, "n", 1)))
        if cls == "particulate":
            P   += units
        elif cls == "non-particulate":
            Nnp += units
        else:
            excl += units
    return P, Nnp, excl


def turton_operators(blocks, shift_factor=None):
    """Operadores por turno (Nol) y totales año.

    Args:
        blocks:        iterable de bloques con .eq_type y .n
        shift_factor:  default desde econ_defaults (4.5 PE)

    Returns:
        dict con keys:
          'P', 'Nnp', 'excluded'        — conteos
          'Nol'                         — operadores/turno (float, antes de redondeo)
          'n_total'                     — operadores totales año (int)
    """
    import math
    if shift_factor is None:
        try:
            shift_factor = _econ.get_labor()["shift_factor"]
        except Exception:
            shift_factor = TURTON_SHIFT_FACTOR
    P, Nnp, excluded = count_for_labor(blocks)
    Nol = math.sqrt(6.29 + 31.7 * P * P + 0.23 * Nnp)
    n_total = math.ceil(Nol * shift_factor)
    return {
        "P":         P,
        "Nnp":       Nnp,
        "excluded":  excluded,
        "Nol":       Nol,
        "n_total":   n_total,
    }


def turton_labor_cost(blocks, salary_per_op=None, shift_factor=None):
    """Costo anual de mano de obra según Turton.

    Args:
        blocks:        iterable de bloques
        salary_per_op: USD/yr por operador.  Default: econ_defaults
                       (perfil activo).
        shift_factor:  default: econ_defaults.

    Returns:
        dict con keys de turton_operators + 'salary_per_op' +
        'labor_usd_yr'.
    """
    if salary_per_op is None:
        try:
            salary_per_op = _econ.get_labor()["salary_per_operator_usd_yr"]
        except Exception:
            salary_per_op = TURTON_SALARY_USD_YR
    res = turton_operators(blocks, shift_factor=shift_factor)
    res["salary_per_op"] = salary_per_op
    res["labor_usd_yr"]  = res["n_total"] * salary_per_op
    return res


# ======================================================
# UTILIDADES (utilities) — coupling duty → opex_extras
# ======================================================
# Cada utility tiene:
#   name      → nombre legible para df_variable
#   units     → 'tm' o 'kWh'
#   price     → USD/unit (mercado Perú 2024, estimaciones)
#   delta_h   → kJ/kg de calor entregable o removible
#               (vapor de calefacción y generación: IF97, ver abajo)
#               (fuel: LHV; cooling: Cp × ΔT de circulación)
#   p_bar_g   → presión manométrica declarada del vapor de calefacción;
#               la generación declara T_sat (A2.6, steam_utilities.py)
#   type      → 'heating', 'cooling', 'electrical'
#   T_range   → (T_min, T_max) °C donde la utility es aplicable
#   efficiency→ eficiencia térmica del equipo que la usa
#               (heaters/coolers ~1.0, hornos ~0.85, bombas ~0.65)

UTILITIES = {
    "steam_LP": {
        "name":       "Steam LP (5 barg)",
        "units":      "tm",
        "price":      20.0,
        "p_bar_g":    5.0,
        "delta_h":    None,   # IF97 a 6,013 bar a (antes 2200 fijo)
        "type":       "heating",
        "T_range":    (50, 150),
        "efficiency": 0.95,
    },
    "steam_MP": {
        "name":       "Steam MP (11 barg)",
        "units":      "tm",
        "price":      25.0,
        "p_bar_g":    11.0,
        "delta_h":    None,   # IF97 a 12,013 bar a (antes 2000 fijo)
        "type":       "heating",
        "T_range":    (140, 220),
        "efficiency": 0.95,
    },
    "steam_HP": {
        "name":       "Steam HP (40 barg)",
        "units":      "tm",
        "price":      28.0,
        "p_bar_g":    40.0,
        "delta_h":    None,   # IF97 a 41,013 bar a (antes 1700 fijo)
        "type":       "heating",
        "T_range":    (200, 280),
        "efficiency": 0.95,
    },
    "fuel_gas": {
        "name":       "Fuel gas (natural)",
        "units":      "tm",
        "price":      300.0,
        "delta_h":    50_000,  # LHV gas natural típico
        "type":       "heating",
        "T_range":    (250, 1200),
        "efficiency": 0.85,    # horno típico ~85%
    },
    "cooling_water": {
        "name":       "Cooling water",
        "units":      "tm",
        "price":      0.30,
        "delta_h":    63.0,    # 4.18 kJ/kg·K × 15 °C ΔT típico (30→45)
        "type":       "cooling",
        "T_range":    (30, 200),  # supply 30 °C típico (Sinnott/Turton);
                                  # antes 35 (torre pobre) — TF §5, 2026-07
        "efficiency": 1.0,
    },
    "refrigeration": {
        "name":       "Refrigerant",
        "units":      "tm",
        "price":      8.0,
        "delta_h":    200,     # latente NH3 / freón
        "type":       "cooling",
        "T_range":    (-50, 35),
        "efficiency": 0.7,
    },
    # ── GENERACIÓN DE VAPOR (waste heat boiler) ──────────────────
    # HX que CEDE calor del proceso vaporizando BFW → exporta vapor.
    # price NEGATIVO = ingreso por exportación (≈ precio de compra del
    # steam equivalente).  T_sat = T de saturación del lado frío (para
    # el LMTD: el agua hierve a T constante, no es el rango de CW).
    "bfw_to_steam_HP": {
        "name":       "Steam HP (BFW→export)",
        "units":      "tm",
        "price":      -28.0,   # revenue por exportar HP steam
        "delta_h":    None,    # IF97 a p_sat(T_sat) (antes 1700 fijo)
        "type":       "generation",
        "T_range":    (220, 280),
        "T_sat":      250,
        "efficiency": 0.85,    # pérdidas: no todo el calor → vapor útil
    },
    "bfw_to_steam_MP": {
        "name":       "Steam MP (BFW→export)",
        "units":      "tm",
        "price":      -25.0,
        "delta_h":    None,    # IF97 a p_sat(T_sat) (antes 2000 fijo)
        "type":       "generation",
        "T_range":    (160, 220),
        "T_sat":      184,
        "efficiency": 0.85,
    },
    "bfw_to_steam_LP": {
        "name":       "Steam LP (BFW→export)",
        "units":      "tm",
        "price":      -20.0,
        "delta_h":    None,    # IF97 a p_sat(T_sat) (antes 2200 fijo)
        "type":       "generation",
        "T_range":    (110, 160),
        "T_sat":      152,
        "efficiency": 0.85,
    },
    "electricity": {
        "name":       "Electricity",
        "units":      "kWh",
        "price":      0.08,
        "type":       "electrical",
        "efficiency": 0.85,    # motor + driver; solo si el duty es potencia
                               # al eje (ver duty_ya_es_electrico)
    },
    # Electricidad GENERADA por un equipo rotativo con duty<0 (turbina de
    # vapor, expander/turbina de gas de cola): recupera trabajo de eje y lo
    # exporta como electricidad → revenue (precio negativo).  Antes estos
    # equipos se cobraban como si CONSUMIERAN (bug: el expander de HNO3 pagaba
    # $577k/yr en vez de generarlos).  η = mecánica→eléctrica del generador.
    "electricity_generated": {
        "name":       "Electricity (generada/exportada)",
        "units":      "kWh",
        "price":      -0.08,   # revenue por exportar electricidad
        "type":       "electrical_gen",
        "efficiency": 0.92,
    },
}


# Δh del vapor (calefacción y generación) por IAPWS-IF97 a la presión
# declarada de cada servicio, con la h del solver (A2.6): ver
# steam_utilities.py.  Sin respaldo numérico: si IF97 fallara, falla aquí.
def _fill_steam_delta_h():
    import steam_utilities as _su
    for _u in UTILITIES.values():
        _dh = _su.steam_utility_delta_h(_u)
        if _dh is not None:
            _u["delta_h"] = _dh


_fill_steam_delta_h()


# Re-inyectar PRECIOS desde econ_defaults.py (perfil activo) — así el
# user cambia de PE_2024 a USA_2024 y los precios se actualizan sin
# tocar este módulo.  Las propiedades termodinámicas (delta_h, T_range,
# efficiency) no dependen del perfil: quedan acá (el Δh del vapor, por
# IF97 a la presión declarada; ver _fill_steam_delta_h).
try:
    _prices_overrides = _econ.get_utility_prices()
    for _k, _pdict in _prices_overrides.items():
        if _k in UTILITIES:
            UTILITIES[_k]["price"] = float(_pdict.get("price",
                                                       UTILITIES[_k]["price"]))
            if "unit" in _pdict and UTILITIES[_k].get("units") != _pdict["unit"]:
                UTILITIES[_k]["units"] = _pdict["unit"]
except Exception:
    pass


def refresh_utility_prices():
    """Re-aplica precios desde econ_defaults (perfil activo).  Llamar
    si el usuario cambia el perfil en runtime."""
    try:
        prices = _econ.get_utility_prices()
        for k, pdict in prices.items():
            if k in UTILITIES:
                UTILITIES[k]["price"] = float(pdict.get("price",
                                                         UTILITIES[k]["price"]))
                if "unit" in pdict and UTILITIES[k].get("units") != pdict["unit"]:
                    UTILITIES[k]["units"] = pdict["unit"]
    except Exception:
        pass


# Equipos cuyo "duty" es POTENCIA ELÉCTRICA (kW eléctricos),
# no calor térmico.  En estos el duty se convierte directamente
# a kWh/año.
ELECTRICAL_EQUIPMENT = {
    "Pump — centrifugal", "Pump — positive displacement",
    "Pump — reciprocating",
    "Compressor — axial", "Compressor — centrifugal",
    "Compressor — reciprocating", "Compressor — rotary",
    "Fan — axial", "Fan — centrifugal radial",
    # Turbinas: duty NEGATIVO = potencia eléctrica GENERADA →
    # autoselect_heat_source ya lo mapea a electricity_generated (revenue).
    "Turbine — steam", "Turbine — gas (axial)", "Turbine — radial expander",
}


def is_electrical_equipment(eq_type):
    return eq_type in ELECTRICAL_EQUIPMENT


# Tipos de HX que estructuralmente pueden GENERAR vapor (waste-heat boiler):
# el kettle reboiler (proxy histórico) y las clases WHB dedicadas (Sinnott).
WHB_EQ_TYPES = (
    "Heat exch. — kettle reboiler",
    "Heat exch. — WHB packaged",
    "Heat exch. — WHB field erected",
)

# Calderas con combustión (categoría «Utilities» del catálogo): con duty>0
# generan vapor y su servicio es el combustible (autoselect → fuel_gas).
BOILER_EQ_TYPES = (
    "Boiler — fire tube",
    "Boiler — water tube",
)

# Equipos de fuego directo (calderas y hornos): con duty>0 su servicio es
# el combustible (autoselect → fuel_gas), generen vapor o calienten
# proceso.  Es también el servicio de su corriente auxiliar «combustible»
# (equipment_auxiliaries._furnace/_boiler).
FIRED_EQ_TYPES = BOILER_EQ_TYPES + (
    "Fired heater — reformer",
    "Fired heater — non-reformer",
)

# Torres de enfriamiento (categoría «Utilities»): SUMINISTRAN el agua de
# enfriamiento; su duty < 0 es el calor que rechazan al aire, no una
# demanda de agua de enfriamiento.
COOLING_TOWER_EQ_TYPES = (
    "Cooling tower — induced draft",
    "Cooling tower — natural draft",
)

def duty_ya_es_electrico(b):
    """¿El duty del bloque ya es electricidad en bornes (kW eléctricos)?

    Las dos convenciones del solver:
      · máquinas de gas (compresor, ventilador, turbina): duty = W_act de
        compressor_thermo, que ya lleva su rendimiento de 0.95 → True;
      · bomba de circulación auto_aux: flowsheet_solver.
        size_aux_circulation_pumps ya divide por 0.95 → True;
      · bomba de proceso: duty = m·ΔP/(ρ·η), potencia al eje → False.
    En las dos primeras, volver a aplicar el rendimiento del servicio
    descuenta la pérdida dos veces (docs/D16_ELECTRICIDAD_MAQUINAS.md).
    """
    if not is_electrical_equipment(b.eq_type):
        return False
    if "pump" in b.eq_type.lower():
        return bool(getattr(b, "auto_aux", False))
    return True


# Acercamiento mínimo entre el servicio y el proceso para elegir un nivel
# factible [K].  SUPUESTOS, sin fuente verificada en el repo:
#  · calentamiento con vapor: 10 K, la heurística habitual de approach
#    mínimo para fluidos (Turton, tabla de heurísticas de intercambiadores;
#    citada de memoria, sin página).  El comentario anterior prometía 20 °C
#    pero los umbrales 120/200/260 °C no lo cumplían.
#  · agua de enfriamiento: 5 K sobre su suministro de 30 °C en el extremo
#    frío (una salida de proceso a 35 °C sigue con CW; a 30 °C o menos, no).
MIN_APPROACH_K = 10.0
MIN_APPROACH_CW_K = 5.0

STEAM_HEATING_LEVELS = ("steam_LP", "steam_MP", "steam_HP")


def utility_service_temperature(util_key):
    """T del lado servicio que limita la factibilidad [°C]: T_sat IF97 a la
    presión declarada para el vapor de calefacción; T de suministro (borde
    bajo de T_range) para el agua de enfriamiento y el refrigerante; None
    si no aplica."""
    util = UTILITIES.get(util_key) or {}
    if util_key in STEAM_HEATING_LEVELS:
        import steam_utilities as su
        p = su.utility_pressure_bar_a(util)
        if p is not None:
            return su.saturation_temperature_C(p)
    if util.get("type") == "cooling":
        return float(util["T_range"][0])
    return None


def process_temperature_range(fs, block):
    """(T_min, T_max) de las SALIDAS de proceso del bloque [°C]: la T que
    el servicio tiene que alcanzar (la entrada fría de un mezclador o de un
    absorbedor no limita).  Sin auxiliares ni corrientes de servicio o
    ambiente; si el bloque no tiene salidas de proceso, sobre todas sus
    corrientes de proceso; (None, None) si no tiene ninguna."""
    def _proc(s):
        return (not getattr(s, "auto_aux", False)
                and (s.role or "") not in ("utility", "ambient")
                and s.temperature is not None)
    ts = [s.temperature for s in fs.streams.values()
          if s.src == block.id and _proc(s)]
    if not ts:
        ts = [s.temperature for s in fs.streams.values()
              if (s.src == block.id or s.dst == block.id) and _proc(s)]
    if not ts:
        return None, None
    return min(ts), max(ts)


def autoselect_heat_source(eq_type, duty_kw, T_avg, T_min=None, T_max=None):
    """Elige la utility apropiada para un bloque dado su tipo,
    duty (kW) y temperaturas del proceso (°C).

    Calentamiento: el nivel de vapor más bajo cuya T_sat IF97 supera la T
    MÁXIMA de salida del proceso en ``MIN_APPROACH_K``; si ninguno
    alcanza, fuel_gas.  Enfriamiento: agua de enfriamiento si la T MÍNIMA
    de salida del proceso queda ``MIN_APPROACH_CW_K`` sobre su suministro;
    si no, refrigeración.  Sin ``T_min``/``T_max`` se usa ``T_avg`` (bloque sin
    corrientes).  Antes se comparaba T_avg con 120/200/260 °C, sobre las
    T_sat de 159/188/252 °C, y CW con T_avg > 30 °C aunque la salida
    quedara bajo el suministro (docs/A2_IF97_SOLVER.md, «Servicio
    factible»).

    Returns:
        clave de UTILITIES o '' si duty=0 (adiabático).
    """
    if duty_kw == 0:
        return ""
    if is_electrical_equipment(eq_type):
        # duty<0 en un rotativo = expansión (turbina/expander) → GENERA
        # electricidad (revenue); duty>0 = consumo (bomba/compresor → costo).
        return "electricity_generated" if duty_kw < 0 else "electricity"
    if duty_kw > 0 and eq_type in FIRED_EQ_TYPES:
        # Un equipo de fuego directo (caldera u horno) calienta quemando
        # combustible: su servicio es el combustible, nunca vapor.  Antes
        # caía en la elección por T de abajo y se le cobraba vapor: a las
        # calderas el que producen (boiler_ft: steam_MP; rankine: steam_HP)
        # y a los hornos de proceso con T media < 260 °C (talara F-101:
        # steam_HP).  Ver docs/A2_IF97_SOLVER.md, «Cobro de vapor» y
        # «Hornos de proceso: combustible».
        return "fuel_gas"
    if duty_kw > 0:
        # heating: el nivel de vapor más bajo que calienta la salida del
        # proceso con el acercamiento mínimo; si no alcanza, combustible.
        T_need = (T_max if T_max is not None else T_avg) + MIN_APPROACH_K
        for key in STEAM_HEATING_LEVELS:
            T_sat = utility_service_temperature(key)
            if T_sat is not None and T_sat >= T_need:
                return key
        return "fuel_gas"

    # duty_kw < 0  → cooling
    if eq_type in COOLING_TOWER_EQ_TYPES:
        # La torre es la fuente del agua de enfriamiento: no se le cobra su
        # propio servicio (cooling CT-101 pagaba 1 013 887 t/año de CW por
        # su duty).  Ver docs/A2_IF97_SOLVER.md, «Torre de enfriamiento».
        return ""
    # Un WHB (kettle reboiler o las clases WHB dedicadas) que extrae calor
    # a alta T es estructuralmente un waste-heat boiler: vaporiza BFW y
    # EXPORTA vapor (revenue) en vez de tirar el calor a cooling water.
    # La utility de generación se elige por la T del proceso (Tsat).
    if eq_type in WHB_EQ_TYPES:
        if T_avg > 220:
            return "bfw_to_steam_HP"
        if T_avg > 160:
            return "bfw_to_steam_MP"
        if T_avg > 110:
            return "bfw_to_steam_LP"
    # Resto de coolers: agua o refrigerante (la advertencia de "alta T,
    # debería ser WHB" la emite size_heat_exchanger en sus diagnostics).
    # CW solo si la salida del proceso queda sobre su suministro (30 °C)
    # con el acercamiento mínimo; si no, refrigeración (no hay servicio de
    # agua helada en UTILITIES y no se agregan precios).
    T_low = T_min if T_min is not None else T_avg
    if T_low >= utility_service_temperature("cooling_water") + MIN_APPROACH_CW_K:
        return "cooling_water"
    return "refrigeration"


def resolve_heat_source(b, T_avg, fs=None):
    """Resuelve la utility de un bloque respetando heat_source_locked.

    · heat_source_locked=True → devuelve b.heat_source LITERAL (incluso
      vacío) — el user forzó la utility, no se auto-selecciona.
    · si no, usa b.heat_source si está seteado, o autoselect.  Con ``fs``
      la autoselección mira la T mínima y máxima del proceso (factibilidad);
      sin él, solo ``T_avg``.
    """
    if getattr(b, "heat_source_locked", False):
        return getattr(b, "heat_source", "") or ""
    if getattr(b, "heat_source", ""):
        return b.heat_source
    T_min = T_max = None
    if fs is not None:
        T_min, T_max = process_temperature_range(fs, b)
    return autoselect_heat_source(b.eq_type, b.duty, T_avg, T_min, T_max)


def utility_consumption(util_key, duty_kw_abs, duty_electrico=False):
    """Calcula el consumo anual de una utility dado el duty absoluto
    del bloque (kW) y la operación 8760 h/año (factor de servicio
    se aplica fuera).

    duty_electrico: el duty ya es electricidad en bornes (ver
    duty_ya_es_electrico) → en los servicios eléctricos no se aplica
    otra vez el rendimiento.

    Returns:
        consumo en las unidades de la utility (tm o kWh por año).
    """
    if util_key not in UTILITIES:
        return 0.0
    util = UTILITIES[util_key]
    eff = util.get("efficiency", 1.0)
    duty = abs(duty_kw_abs)

    if duty_electrico and util["type"] in ("electrical", "electrical_gen"):
        return duty * 8760.0

    if util["type"] == "electrical":
        # Q[kW] × 8760 h × (1/η) = kWh/año
        # Bombas de proceso: el duty es potencia al eje; el motor agrega su η.
        return duty * 8760.0 / eff

    if util["type"] == "electrical_gen":
        # Electricidad generada: potencia de eje × η_generador (las pérdidas
        # mecánica→eléctrica REDUCEN lo exportable) × 8760 h = kWh/año.
        return duty * 8760.0 * eff

    # heating o cooling: convertir kW térmicos a tm/año via ΔH_vap
    from flowsheet_model import SEC_PER_YEAR        # única fuente §6.3
    Q_kJ_per_year = duty * SEC_PER_YEAR              # kJ/año (kW · s = kJ)
    delta_h = util.get("delta_h", 1.0)
    mass_kg = Q_kJ_per_year / delta_h
    if util["type"] == "heating":
        mass_kg /= eff       # ineficiencia del horno/equipo
    elif util["type"] == "generation":
        mass_kg *= eff       # sólo η del calor cedido → vapor exportable
    return mass_kg / 1000.0  # tm/año

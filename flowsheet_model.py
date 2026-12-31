"""
FLOWSHEET MODEL — dataclasses puras del modelo de proceso.

Aislado de UI (no depende de PySide6).  El editor Qt (`flowsheet_qt.py`)
y el registry de ejemplos (`examples_registry.py`, vía from_dict) importan
de acá.

Contiene:
  - Constantes geométricas del modelo (BLOCK_W/H, GRID_STEP, etc.)
  - Constantes termodinámicas (T_REF_C, SEC_PER_YEAR, …)
  - Block, Stream, Flowsheet (dataclasses)
  - Colores STREAM_ROLE_COLORS (semánticos, reusables)

Los atributos `canvas_*` de Block/Stream son residuo del editor
anterior; en el editor Qt no se usan (cada item Qt mantiene sus
propias referencias en el QGraphicsScene).  Quedan en el dataclass
para backward compat de JSONs.
"""

from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict


# ======================================================
# CONSTANTES GEOMÉTRICAS (coordenadas del modelo)
# ======================================================

GRID_STEP   = 20      # paso de la grilla de snap (unidades modelo)
BLOCK_W     = 130     # ancho de un bloque (unidades modelo)
BLOCK_H     = 60      # alto de un bloque
ROUTING_GAP = 30      # distancia desde el bloque al primer codo del stream


# ======================================================
# CONSTANTES TERMODINÁMICAS
# ======================================================

T_REF_C       = 25.0          # referencia para entalpía sensible (°C)
SEC_PER_YEAR  = 8760 * 3600   # operación continua 100%
TM_TO_KG      = 1000.0        # 1 tm = 1000 kg


# ======================================================
# COLORES POR ROL DE CORRIENTE (semánticos)
# ======================================================

STREAM_ROLE_COLORS = {
    "internal": "#0d0d0d",   # process — negro grueso
    "feed":     "#0d0d0d",   # entra al proceso desde afuera, también negro
    "product":  "#c41e3a",   # producto que sale de planta — rojo
    "utility":  "#1e3a8a",   # agua de enfriamiento, vapor, etc. — azul
    "waste":    "#6d4c41",   # residuos, efluentes a tratamiento — marrón
}
STREAM_ROLE_COLORS_SEL = {
    "internal": "#1f6feb",
    "feed":     "#1f6feb",
    "product":  "#7a1428",
    "utility":  "#0f1f4a",
    "waste":    "#3e2723",
}


# ======================================================
# DATACLASSES
# ======================================================

@dataclass
class Block:
    id:        int
    name:      str               # ej "E-101"
    eq_type:   str               # nombre del catálogo equipment_costs.EQUIPMENT_DATA
    S:         float             # parámetro de tamaño
    n:         int = 1           # cantidad en paralelo
    x:         float = 0.0       # posición lógica del modelo
    y:         float = 0.0

    # duty térmico del equipo (kW):
    #   > 0  entrega calor (heater, reboiler, reactor endotérmico)
    #   < 0  extrae calor (cooler, condenser, reactor exotérmico)
    #   = 0  adiabático
    duty:        float = 0.0

    # utility que provee/recibe el duty (clave de equipment_ports.UTILITIES).
    # vacío → autoselect según signo de duty y T promedio.
    heat_source: str = ""
    # True → respetar heat_source literal (saltear autoselect_heat_source),
    # incluso si está vacío.  Útil para forzar "esto es un cooler normal,
    # no un WHB" desde la UI.  Default False = autoselect activo.
    heat_source_locked: bool = False

    # Calor de reacción para reactores (kJ/kg de input total).
    #   > 0  reacción endotérmica (consume calor del medio)
    #   < 0  reacción exotérmica (libera calor al medio)
    #   = 0  reactor adiabático o sin reacción declarada
    # Si != 0, el solver de energía suma m_in × heat_of_reaction al
    # balance del bloque (con signo opuesto al duty, porque consumimos
    # del medio = positivo en duty).
    heat_of_reaction: float = 0.0

    # ---- SUDOKU LOCK ----
    # True si el user fijó este duty (specification).  False si lo
    # debe inferir el solver desde el balance de energía.  Cargado
    # desde JSON / examples mediante heurística (duty != 0 → locked).
    duty_locked: bool = False
    # Procedencia del duty (aditivo, default ""):
    #   "auto-hidraulico" — recalculado politrópicamente por solve_pressure_
    #                       hydraulic al auto-dimensionar el ΔP de un rotativo.
    #   ""                — spec del user o inferido por balance de energía.
    duty_origin: str = ""

    # True si el user fijó el área/tamaño S a mano (specification).  False
    # si el solver lo puede auto-dimensionar desde duty + T (size_heat_
    # exchanger).  Análogo a duty_locked.  Cargado desde JSON / examples
    # mediante heurística (S > 0 → locked, ver from_dict).
    S_locked: bool = False

    # Referencia al catálogo data/equipos_comerciales.json — modo selección
    # de las Fichas Técnicas.  Formato "marca|modelo"; "" = sin equipo
    # declarado (default, reproduce el comportamiento previo exacto).
    # La clave completa del catálogo es (marca, modelo, eq_type) y eq_type
    # ya está en este mismo Block, así que no se duplica.
    #
    # NUNCA derivar Block.S de este campo.  El S del catálogo es la
    # ENVOLVENTE del modelo comercial; Block.S es el tamaño que exige el
    # proceso y sale del sizing.  Volcar el primero en el segundo hace que
    # el costeo Turton use el techo del bastidor y el CAPEX salga inflado
    # en toda la planta.
    equipo_comercial: str = ""

    # ---- HIDRÁULICA: ΔP a través del bloque ----
    # Positivo si el bloque SUMA presión (bomba, compresor).
    # Negativo si la PIERDE (HX, columna, válvula, filter).
    # 0 si pasa P inalterada (mixer, splitter, vessel sin pérdida).
    # Si el block es Pump/Compressor, el solver puede calcular este
    # delta_p desde efficiency + flow + ΔP target.
    delta_p_bar: float  = 0.0
    # Eficiencia para bombas/compresores (η_hidráulica · η_motor).
    # Default 0.75 (típico bomba centrífuga), 0.70 compresor.
    # Solver calcula W_elec = m·ΔP/(ρ·η) y la setea como duty.
    efficiency:  float  = 0.75

    # ---- REACTOR DE EQUILIBRIO (Capa 4) ----
    # Lista de IDs de reactions_db que ocurren en este bloque (e.g.
    # ['R003','R002'] para un reformador SMR+WGS).  Si está vacía,
    # el bloque NO es reactor de equilibrio (pero puede seguir siendo
    # reactor "manual" via heat_of_reaction declarado).
    # Si tiene reacciones, el solver:
    #   1. Lee composición del inlet
    #   2. Resuelve equilibrio multi-reacción a (T_op_K, P_op_bar)
    #   3. Setea composición del outlet
    #   4. Setea heat_of_reaction automáticamente desde Σ ξ·ΔH(T)
    reactions: List[str] = field(default_factory=list)
    T_op_K:    float = 0.0     # 0 = usar T promedio del input
    P_op_bar:  float = 1.0
    # Modo del solver (Capas 4 y 5):
    #   'equilibrium' — Newton-Raphson minimización Gibbs (Capa 4).
    #                    Ignora reactor_volume_L.  Default backward-compat.
    #   'pfr'         — integración RK4 con cinética Arrhenius (Capa 5).
    #                    Requiere reactor_volume_L > 0 y cinética
    #                    disponible para todas las reacciones del set.
    #   'cstr'        — algebraico Newton-Raphson con cinética (Capa 5).
    #                    Robusto incluso para cinéticas stiff.
    #   'batch'       — integración RK4 dN/dt, V constante, P emergente
    #   'batch'       — integración RK4 dN/dt, V constante, P emergente
    #                    (Capa 5).  Requiere reactor_volume_L > 0 y
    #                    batch_time_s > 0.  P NO constante.
    #   'stoich'      — conversión declarada explícitamente (reactor_conversion),
    #                    sin Keq ni cinética.  Para reacciones irreversibles /
    #                    biológicas / con termo estimada donde el equilibrio
    #                    no aplica (R007 fermentación, R021 transesterificación).
    reactor_mode: str = "equilibrium"
    # Volumen del reactor en LITROS (no m³, para valores amigables).
    # Solo aplica si reactor_mode ∈ {'pfr', 'cstr', 'batch'}.
    reactor_volume_L: float = 0.0
    # Tiempo de tanda [s].  Solo aplica si reactor_mode == 'batch'.
    # El batch integra dN/dt de 0 a este tiempo a V constante.
    batch_time_s: float = 3600.0
    # Conversión fraccional (0..1) del reactivo limitante de la PRIMERA
    # reacción.  Solo aplica si reactor_mode == 'stoich'.
    reactor_conversion: float = 0.95

    # Optional electrolysis work for a single stoichiometric reaction.
    # W = extent[mol/s] * electrons/extent * F * voltage / efficiency.
    electrolysis_voltage_V: float = 0.0
    electrolysis_current_efficiency: float = 1.0
    electrolysis_electrons_per_extent: float = 0.0

    # ---- COLUMNA DE DESTILACIÓN (FUG / McCabe-Thiele, Capa 6) ----
    # Si column_active es True y el bloque es tipo Tower/column, el
    # solver computa AUTOMÁTICAMENTE las composiciones de los outputs
    # (distillate y bottom) y los duties (Q_cond, Q_reb) desde el
    # feed via FUG + Fenske-Hengstebeck.  Sin esto, el user debe
    # declarar manualmente.
    column_active:    bool  = False
    column_LK:        str   = ""        # light key (más volátil)
    column_HK:        str   = ""        # heavy key
    column_x_D_LK:    float = 0.95      # pureza objetivo LK en destilado
    column_x_B_LK:    float = 0.05      # frac LK en fondo (= 1 - recovery)
    column_R_factor:  float = 1.3       # ratio R/R_min (1.2-1.5 típico)
    # Método de cálculo:
    #   'fug'        — Fenske-Underwood-Gilliland shortcut (default,
    #                  rápido, válido para binarios y aprox multicomp)
    #   'wanghenke'  — MESH riguroso multicomp por etapa (Capa 6+).
    #                  Necesita N (column_N_stages) y feed_stage.
    column_method:    str   = "fug"
    column_N_stages:  int   = 0         # solo para 'wanghenke', 0 = usa N de FUG

    # ---- FLASH DRUM (vessel con VLE, Capa 6) ----
    # Si flash_active es True y el bloque es tipo Vessel, el solver
    # calcula AUTOMÁTICAMENTE las composiciones de los outputs
    # (vapor y líquido) usando flash isotérmico NRTL (γ·P_sat).
    flash_active:  bool  = False
    flash_T_K:     float = 298.15
    flash_P_bar:   float = 1.013

    # ---- SPLITTER automático (mezcla pasa, mass distribuido) ----
    # Si splitter_active=True, el solver distribuye mass_flow del
    # input según splitter_fractions (deben sumar 1.0 entre los
    # outputs en el orden que aparezcan en fs.streams).
    # La composición se PROPAGA idéntica a todos los outputs (split
    # físico, no separación).
    # Aplica a bloques tipo Mixer, splitter genérico, manifold.
    splitter_active:    bool       = False
    splitter_fractions: List[float] = field(default_factory=list)

    # Fixed-performance component separator (not an equilibrium/VLE model).
    # {outlet src_port: {component: fraction of that inlet component}}.
    # The default port receives all unallocated component mass, including
    # species not listed in the specification. Fractions must sum <= 1.
    component_recovery_active: bool = False
    component_recoveries: Dict[str, Dict[str, float]] = field(default_factory=dict)
    component_recovery_default_port: str = ""

    # Specified-temperature moist-air tower, with evaporation from energy.
    # None: cold-water circulation is fixed and blowdown closes water balance.
    # Numeric: blowdown / total liquid inlet; circulation is calculated.
    cooling_tower_active: bool = False
    cooling_tower_blowdown_fraction: Optional[float] = None

    # Explicit mass-yield models for characterized industrial pseudocomponents.
    # Each input's yields sum to 1; this is not molecular reaction chemistry.
    lumped_yield_active: bool = False
    lumped_yields: Dict[str, Dict[str, float]] = field(default_factory=dict)
    lumped_yield_basis: str = ""

    # ---- SEPARADOR MECÁNICO sólido/líquido (filtro, centrífuga) ----
    # Si separator_active=True y eq_type es Filter — belt o Centrifuge,
    # el solver computa AUTOMÁTICAMENTE el split entre torta (cake)
    # y madre (filtrate/liquor) usando recovery + humedad declaradas.
    # Sin esto, el user debe declarar manualmente las composiciones.
    #   solids_recovery:  fracción del sólido (solid_components) que
    #                     va a la torta.  El resto va a la madre.
    #   cake_moisture:    fracción másica de líquido (resto de comps)
    #                     en la torta (humedad residual).
    #   solid_components: keys de los componentes considerados "sólido"
    #                     (el resto del catálogo se trata como líquido).
    separator_active:   bool       = False
    solids_recovery:    float      = 0.95
    cake_moisture:      float      = 0.30
    solid_components:   List[str]  = field(default_factory=list)
    # Lavado de torta (E4).  Solo actúa si hay una corriente conectada al
    # puerto de lavado (`util_in` en el filtro, `agua_lavado` en la
    # centrífuga); sin ella el separador se comporta como siempre.
    #   wash_efficiency: fracción del licor madre retenido en la torta que
    #                    el lavado desplaza.  Es un valor DECLARADO, como
    #                    solids_recovery y cake_moisture: no predice nada.
    # El lavado desplaza licor, no disuelve producto: la pérdida real de
    # sólido en el agua de lavado no está modelada (ver E4.1).
    wash_efficiency:    float      = 0.90

    # ---- SEPARADOR MECÁNICO UNIFICADO (η declarada) ----
    # Modelo phase-based que unifica filtro/centrífuga/ciclón/decanter.
    # Activado por mech_sep_active; lo resuelve solve_mechanical_separators,
    # que reparte el feed entre una salida "target" (la fase objetivo) y
    # una "reject" con eficiencia η.
    #   mech_sep_target_phase: "solid" | "liquid" | "vapor".  Para el
    #     decanter (líquido-líquido) se interpreta como la fase PESADA.
    #   mech_sep_efficiency:   fracción de la fase objetivo recuperada en
    #     la salida target (el resto se fuga a la reject).
    # Los flags legacy separator_active/cyclone_active siguen siendo
    # honrados por el mismo solver (se mapean a este modelo), por lo que
    # los flowsheets viejos cargan y corren igual que antes.
    #   mech_sep_cake_moisture: humedad de torta (filtro/centrífuga, fase
    #     objetivo sólida): fracción másica de líquido arrastrado en la
    #     salida target, líquido/(sólido+líquido).  0 = torta seca.  Al
    #     cargar un bloque legacy separator_active se siembra desde
    #     cake_moisture (misma semántica).
    mech_sep_active:        bool   = False
    mech_sep_efficiency:    float  = 0.95
    mech_sep_target_phase:  str    = "solid"
    mech_sep_cake_moisture: float  = 0.0

    # ---- CORRIENTES AUXILIARES AUTO-INSTANCIADAS ----
    # auto_aux=True  → el bloque es un source/sink de utility o ambiente
    #   creado por equipment_auxiliaries (no es equipo real: se excluye del
    #   capex y puede ocultarse con el toggle Ctrl+U).
    # aux_user_edited=True → el user editó/borró las aux de este bloque; no
    #   se regeneran al guardar/abrir (respeta su intención).
    auto_aux:        bool = False
    aux_user_edited: bool = False

    # ---- SECADOR (Dryer — drum) ----
    # Si dryer_active=True y eq_type es Dryer — drum, el solver computa
    # AUTOMÁTICAMENTE el producto seco a humedad final + venteo de
    # vapor del componente humectante.
    #   final_moisture:     frac másica del moisture_component en producto
    #   moisture_component: key del componente que se evapora (default
    #                       "water"; otro: "ethanol" en secado azeotrópico)
    dryer_active:        bool   = False
    final_moisture:      float  = 0.02
    moisture_component:  str    = "water"

    # ---- CRISTALIZADOR (Crystallizer) ----
    # Si crystallizer_active=True y eq_type es Crystallizer, el solver
    # extrae solute_component a producto (cristales) según crystal_yield
    # y manda el resto a la madre (venteo).
    #   solute_component: key del compuesto que cristaliza
    #   crystal_yield:    fracción de solute que pasa a cristales
    crystallizer_active: bool   = False
    solute_component:    str    = ""
    crystal_yield:       float  = 0.80
    # Optional solubility at T_op_K, in kg solute / kg solvent. When set,
    # crystal_yield applies to available supersaturation, not total solute.
    # None retains the explicitly declared-yield model (no SLE prediction).
    crystallizer_solubility_kg_per_kg_solvent: Optional[float] = None
    crystallizer_solvent_component: str = "water"
    # Humedad de la torta que descarga el cristalizador (E7): fracción másica
    # de licor madre que sale CON los cristales, por el puerto de producto.
    # Una planta real descarga el magma, no cristales secos: el cristalizador
    # entrega una torta húmeda y es el filtro aguas abajo el que la lava y la
    # escurre.  0,0 (el default) deja el comportamiento de siempre, cristales
    # puros y secos, para no mover ningún diagrama ya guardado.  Con un valor
    # > 0 la corriente de producto sale en fase líquida, que es como el motor
    # lleva una torta húmeda (misma convención que el filtro de banda).
    crystallizer_cake_moisture: float = 0.0

    # ---- EVAPORADOR (Evaporator — vertical) ----
    # Si evaporator_active=True y eq_type es Evaporator — vertical, el
    # solver computa AUTOMÁTICAMENTE el concentrado + vapor de salida
    # usando concentration_factor.
    #   concentration_factor: ratio de sólidos out/in (e.g. 2.0 → la
    #                         masa cae a la mitad por evaporación)
    #   volatile_component:   key del compuesto volátil que se evapora
    #                         (default "water")
    evaporator_active:    bool   = False
    concentration_factor: float  = 2.0
    volatile_component:   str    = "water"

    # ---- ESTACIÓN REDUCTORA (A3.4, modelo en steam_station.py) ----
    # Válvula reductora (Valve — pressure reducing):
    #   prv_set_pressure_bar: presión de ajuste aguas abajo [bar ABSOLUTOS];
    #                         0 (default) = sin ajuste → válvula de paso.
    # Desobrecalentador (Attemperator — spray):
    #   dsh_target_T_C:       T objetivo de salida [°C]; 0 = no declarada
    #   dsh_sat_margin_K:     si no hay T objetivo, T_sat(P) + margen [K]
    #   dsh_water_max_kg_h:   agua disponible [kg/h]; 0 = sin límite
    # Ningún default es un dato publicado: 0 significa «no declarado».
    prv_set_pressure_bar: float = 0.0
    dsh_target_T_C:       float = 0.0
    dsh_sat_margin_K:     float = 0.0
    dsh_water_max_kg_h:   float = 0.0

    # ---- DESAIREADOR (Deaerator — tray, A3.3, modelo en deaerator.py) ----
    #   da_pressure_bar:   presión del tanque [bar ABSOLUTOS]; 0 = inactivo
    #   da_vent_fraction:  venteo / vapor de calentamiento [-] (SUPUESTO)
    #   da_steam_max_kg_h: vapor disponible [kg/h]; 0 = sin límite
    da_pressure_bar:   float = 0.0
    da_vent_fraction:  float = 0.0
    da_steam_max_kg_h: float = 0.0

    # ---- VÁLVULA DE SEGURIDAD (Valve — relief, A3.7) ----
    # Modelo en safety_valve.py.  Con psv_set_pressure_bar > 0 la PSV
    # descarga por su puerto «venteo» cuando P_entrada ≥ P_ajuste, hasta
    # su capacidad declarada.  0 (default) = sin ajuste declarado → la
    # válvula de alivio se comporta como antes (paso directo).
    #   psv_set_pressure_bar:  presión de ajuste [bar ABSOLUTOS]
    #   psv_capacity_kg_h:     capacidad declarada (hoja del fabricante)
    #   psv_relief_load_kg_h:  caudal a aliviar del escenario gobernante
    #                          (API 521); 0 = todo el caudal entrante
    psv_set_pressure_bar: float = 0.0
    psv_capacity_kg_h:    float = 0.0
    psv_relief_load_kg_h: float = 0.0
    # A6.1 — dimensionamiento API 520-I (safety_valve.psv_sizing; no
    # cambia el balance):
    #   psv_overpressure_pct:  sobrepresión admisible, % del ajuste
    #                          manométrico (10 = API 520-I / ASME VIII)
    #   psv_backpressure_bar:  contrapresión en la descarga [bar a];
    #                          0 = atmosférica
    psv_overpressure_pct: float = 10.0
    psv_backpressure_bar: float = 0.0

    # ---- TRAMPA DE VAPOR (Steam trap, A3.1) ----
    # Modelo en steam_trap.py.  Descarga el condensado que le llega a la
    # contrapresión trap_back_pressure_bar y retiene el vapor (sale por el
    # puerto «vapor» si está conectado).  Fallada abierta: pierde además
    # vapor vivo por el orificio según Napier.
    #   trap_type:              "termodinamica" | "flotador" | "termostatica"
    #   trap_failed_open:       modo «trampa fallada abierta»
    #   trap_orifice_mm:        diámetro del orificio [mm] (supuesto del user)
    #   trap_discharge_coef:    coeficiente C de Napier (supuesto; 0,60 es el
    #                           implícito en la fórmula del DOE Tip Sheet #1)
    #   trap_back_pressure_bar: contrapresión de descarga [bar ABSOLUTOS]
    trap_type:              str   = "termodinamica"
    trap_failed_open:       bool  = False
    trap_orifice_mm:        float = 0.0
    trap_discharge_coef:    float = 0.60
    trap_back_pressure_bar: float = 1.013

    # ---- TANQUE FLASH DE REVAPORIZADO (Flash tank — condensate, A3.2) ----
    # Modelo en flash_tank.py: separa la entrada en vapor flash y
    # condensado saturados a flash_tank_pressure_bar [bar ABSOLUTOS];
    # fracción de flash por balance de entalpía.  Default 1,013 = tanque
    # venteado a la atmósfera.
    flash_tank_pressure_bar: float = 1.013

    # ---- A3.5 PURGA DE CALDERA (Boiler — fire/water tube) ----
    # Modelo en boiler_blowdown.py: con una corriente en el puerto
    # «blowdown», reparte el agua de alimentación entre vapor y purga
    # saturada a la P del domo.  Fracción declarada (de la alimentación,
    # 0 = sin purga) o, si están los dos TDS [ppm], f = TDS_feed/TDS_max.
    boiler_blowdown_fraction: float = 0.0
    boiler_tds_feed_ppm:      float = 0.0
    boiler_tds_max_ppm:       float = 0.0

    # ---- A3.6 ECONOMIZADOR (Heat exch. — economizer) ----
    # Modelo en economizer.py: con econ_gas_out_C > 0 (o la T de la salida
    # del gas fijada) el agua de salida sale del balance de entalpía.
    # econ_acid_dew_C: límite de rocío declarado [°C]; 0 = según el
    # combustible (econ_fuel: "" no declarado → 120 °C supuesto,
    # "gas_natural" → rocío del agua IF97, "fuel_oil"/"carbon" con
    # econ_fuel_sulfur_pct [% masa S] → Verhoff-Banchero con la conversión
    # SO₂→SO₃ econ_so3_conversion_pct, supuesto 2 %).  Ver economizer.py.
    econ_gas_out_C:  float = 0.0
    econ_acid_dew_C: float = 0.0
    econ_fuel:       str = ""
    econ_fuel_sulfur_pct:    float = 0.0
    econ_so3_conversion_pct: float = 2.0

    # ---- CICLÓN (Cyclone — gas/solid) ----
    # Si cyclone_active=True y eq_type es Cyclone — gas/solid, el solver
    # separa sólidos del gas portador según collection_efficiency.
    #   collection_efficiency: fracción del sólido recolectado en
    #                          producto (sólido).  El resto + gas → venteo.
    # Los sólidos se identifican igual que en separator (solid_components),
    # pero como ciclones suelen tratar UN polvo dominante, también acepta
    # main_component del feed como sólido si solid_components está vacío.
    cyclone_active:        bool      = False
    collection_efficiency: float     = 0.90

    # ---- OPERACIÓN POR LOTES (batch) — declarativo, Capa 1+3 ----
    # Clasificación del bloque respecto al modo batch:
    #   "continuous" (default) — opera en steady state aunque exista
    #                            una sección batch en el flowsheet.
    #                            Comportamiento idéntico al pre-batch.
    #   "native"               — equipo batch-nativo (reactor batch,
    #                            cristalizador, secador drum, vessel
    #                            usado como tanque de carga).  Se
    #                            dimensiona por volumen de lote.
    #   "auxiliary"            — continuo por naturaleza pero opera
    #                            en ventanas intermitentes del ciclo
    #                            (bomba de carga/descarga, HX del
    #                            chaqueta, mixer).  Se dimensiona por
    #                            su PICO durante la ventana, no por
    #                            el promedio anual.
    # task_ref: nombre de la Task de BatchRecipe a la que el bloque
    #           está vinculado (para native/auxiliary).  El cruce
    #           Block↔Task se usa en Capa 2 (sizing) y Capa 3
    #           (utility peaks por bloque), NO en Capa 1.
    # Regla aditiva: un proyecto sin batch tiene batch_role
    # "continuous" en todos los bloques → comportamiento legacy.
    batch_role: str = "continuous"
    task_ref:   str = ""

    # ---- REACCIONES CUSTOM (in-memory, NO en data/reactions_db.md) ----
    # Lista de dicts con esquema reaction_from_dict() (reactions_db.py).
    # Cada dict: {id, name, stoich, dh_rxn_298_kJ_mol, ds_rxn_298_J_mol_K
    # ó keq_298, T_min_K, T_max_K, irreversible}.
    # El solver las fusiona con b.reactions (IDs del catálogo) en
    # solve_equilibrium_reactors antes de invocar el equilibrio.
    # Persiste en JSON automáticamente (List[dict] de primitivos).
    # Default [] → compat con flowsheets viejos.
    custom_reactions: List[dict] = field(default_factory=list)

    # ---- AUDITORÍA DE BALANCE POR COMPONENTE (aditivo, Parte 1) ----
    # Declaraciones que informan a audit_examples_components.py cómo
    # interpretar el bloque al chequear el balance de masa por componente.
    # Ambas con default vacío → el chequeo es conservación estricta por
    # componente (comportamiento por defecto) y el solver las IGNORA por
    # completo (son puramente declarativas para el auditor).
    #
    # inline_reaction: IDs de reactions_db que ocurren in-line en el bloque
    #   (absorbedores con reacción química, oxidación in-line, etc.).  Cuando
    #   está poblado, el auditor verifica ESTEQUIOMETRÍA (Σ νᵢ·ξ) en lugar de
    #   conservación por componente.  NO dispara el solver de reactores de
    #   equilibrio/cinética (eso es el campo `reactions`); sólo describe qué
    #   transformación química explica el cambio de composición observado.
    inline_reaction: List[str] = field(default_factory=list)
    # pseudo_cut: mapa {componente_entrada: [componentes_salida]} para
    #   columnas de crudo / fraccionadoras atmosféricas, donde un
    #   pseudo-componente de entrada (p.ej. "crude") se reparte en cortes de
    #   salida (nafta, kerosene, diesel, residuo).  El auditor verifica que la
    #   masa TOTAL del grupo (entrada → suma de salidas) cierre, sin exigir
    #   identidad componente a componente dentro del grupo.
    pseudo_cut: Dict[str, List[str]] = field(default_factory=dict)

    # ---- OVERRIDES de transferencia de calor (HX sizing) ----
    # Solo aplican a bloques con categoria='Heat exchangers'.  Cuando
    # están seteados (>0), size_heat_exchanger los usa en lugar de las
    # tablas U_TYPICAL / DTLM_TYPICAL.  Default None = "no override"
    # (el solver usa el valor típico de tabla por eq_type).
    #
    # Casos donde el user quiere override:
    #   · Condensación de vapor de agua puro: U ≈ 1500 W/m²·K
    #   · Aceite térmico denso a baja vel.:   U ≈ 200 W/m²·K
    #   · Close-approach con plate-frame:     ΔT_lm ≈ 5 K
    U_override:     Optional[float] = None     # W/m²·K
    dtlm_override:  Optional[float] = None     # K

    # ---- OVERRIDES de columnas de destilación (size_tower) ----
    # Solo aplican a bloques eq_type='Tower (column shell)'.  None
    # (default) → el solver usa los defaults canónicos de
    # econ_defaults.COLUMN_DEFAULTS (K_SB=0.06, tray_spacing=0.6 m,
    # head=3.0 m, tray_eff=1.0, HETP=0.5 m).
    #
    # Casos de uso:
    #   · tray_spacing 0.46 m (18") para columnas chicas
    #   · tray_spacing 0.76 m (30") para columnas con high foaming
    #   · K_souders_brown 0.04 con foaming severo
    #   · tray_efficiency 0.65 para etanol/agua, 0.50 para amine
    #   · HETP 0.30 m para empaque estructurado de alta eficiencia
    #   · column_head_height_m=5 m si hay condensador externo grande
    # packing_type:
    #   ""        → columna de platos (default, usa N · tray_spacing)
    #   "random"  → empacada con anillos (usa N · HETP)
    #   "structured" → empacada Mellapak (usa N · HETP)
    tray_spacing_m:        Optional[float] = None
    K_souders_brown:       Optional[float] = None
    column_head_height_m:  Optional[float] = None
    tray_efficiency:       Optional[float] = None
    HETP_m:                Optional[float] = None
    packing_type:          str             = ""

    # ---- Capa 4b (predictor) — toggle reactividad por equipo ----
    # Determina si este bloque permite reacciones. Default depende del
    # eq_type (ver chemfx.defaults.ALLOW_REACTIONS_DEFAULTS):
    #   - Reactores y absorbedores: True
    #   - Mezcladores, HX, tanques, bombas, compresores: False
    # El asistente proactivo puede SUGERIR activar este toggle si
    # detecta reactantes complementarios + condiciones favorables.
    allow_reactions: bool = False
    # IDs de reacciones explicitamente activadas por el user para este
    # bloque. Subset de reactions (curated) + auto + predicted.
    # Ej: ['R002', 'P_T01_001', 'AUTO_C2H6O_combustion'].
    # Si vacio y allow_reactions=True: el solver ejecuta solo las
    # curated listadas en 'reactions' (backward-compat).
    active_reactions: List[str] = field(default_factory=list)
    # Warnings de reacciones peligrosas detectadas pero NO activadas
    # (informativo para la UI). Cada entrada es un DangerWarning
    # serializado como dict.
    reaction_warnings: List[dict] = field(default_factory=list)

    # ---- HX DIAGNOSTIC BUBBLE (parche HX riguroso) ----
    # Burbuja flotante en el lienzo, anclada al bloque, con el diagnóstico
    # térmico del HX (ΔT_lm, F, U_eff, approach, avisos).  Análoga a la
    # StreamBubble pero por bloque.  Default OFF — el user la activa con
    # click derecho sobre un HX → "Mostrar diagnóstico HX".
    bubble_visible:  bool = False
    # Offset [x, y] desde el centro del bloque (en px de viewport), para
    # que la burbuja siga al bloque en pan/zoom.  [] = offset default.
    bubble_position: List[float] = field(default_factory=list)
    # Densidad: "collapsed" | "standard" | "expanded".
    bubble_density:  str = "standard"

    # caches del canvas Tk (no se serializan, no se usan en Qt)
    canvas_rect: Optional[int] = field(default=None, repr=False)
    canvas_text: Optional[int] = field(default=None, repr=False)
    canvas_sub:  Optional[int] = field(default=None, repr=False)


@dataclass
class Stream:
    id:        int
    name:      str
    src:       int               # block id origen
    dst:       int               # block id destino
    mass_flow: float = 0.0       # tm/año
    role:      str = "internal"  # "internal" | "feed" | "product"
    src_port:  str = ""          # nombre del puerto en src; "" = autoselect
    dst_port:  str = ""          # nombre del puerto en dst; "" = autoselect
    price_usd_per_tm: float = 0.0

    # ---- SPLIT keyed (fracción de splitter anclada a ESTA salida) ----
    # Si este stream es salida de un bloque splitter_active y tiene
    # split_fraction != None, el solver usa ESTE valor como su fracción
    # del feed, mapeado por IDENTIDAD del stream (no por posición en la
    # lista splitter_fractions del bloque).  Esto hace el reparto estable
    # ante inserción/reordenamiento de streams alrededor del splitter.
    # Si es None, se usa el reparto posicional legacy (splitter_fractions).
    split_fraction: Optional[float] = None

    # termofísicas (balance de energía)
    temperature: float = 25.0    # °C
    cp:          float = 0.0     # kJ/kg·K — override manual; si 0 y hay
                                 # composition, se calcula de components.py

    # ---- PRESIÓN (Capa de hidráulica) ----
    # Presión absoluta de la corriente.  Se propaga por el solver como
    #   P_out = P_in + block.delta_p_bar  (delta_p_bar es un sumando CON SIGNO)
    #   · bombas/compresores: delta_p_bar POSITIVO (suben la presión)
    #   · columnas/HX/hornos: delta_p_bar NEGATIVO (pérdida por equipo)
    #     — hydraulic_defaults lo puebla negativo; NO usar valor positivo
    #       "a restar" (el solver suma el signo, no resta el módulo).
    #   · tuberías: RESTAN ΔP calculado por pressure_drop (Darcy-Weisbach)
    pressure_bar: float = 1.013      # default 1 atm
    pressure_locked: bool = False    # spec: True si el user la fijó
    # Procedencia del lock de presión (aditivo):
    #   "user"      — el user/builder fijó la P deliberadamente (spec del problema)
    #   "heuristic" — inferido por la heurística de carga (P≠1atm → locked)
    #   "solver"    — fijado por el solver (p.ej. _seed_reactor_pressures)
    #   ""          — sin lock
    # Default "" en código; en from_dict los JSONs viejos (sin la clave) con
    # pressure_locked=True se marcan "heuristic" → comportamiento intacto.
    pressure_lock_origin: str = ""

    # ---- Composición y fase (para Cp(T) riguroso y cambio de fase) ----
    # phase: "liquid" | "vapor" | "gas" | "two_phase" | ""
    #   "" (vacío) = no declarado, se usa Cp como Cp_liquid (default).
    phase: str = ""
    # vapor_fraction: solo aplica si phase == "two_phase".  0..1.
    vapor_fraction: float = 0.0
    # Explicit species phase allocation for heterogeneous screening streams.
    # {component: mass vapor fraction}; complete positive-composition coverage
    # is required. Overrides bulk quality, which is derived by mass weighting.
    # This is a declared allocation, not a VLE prediction.
    component_vapor_fractions: Dict[str, float] = field(default_factory=dict)
    # composition: Dict[component_name, mass_fraction].  Si vacío y
    # main_component != "", se asume 100% main_component.  Si ambos
    # vacíos, el solver usa el Cp manual (campo cp arriba).
    composition: Dict[str, float] = field(default_factory=dict)
    main_component: str = ""     # atajo para componente puro
    # ΔH_vap override (kJ/kg).  Si 0, se calcula de la composition.
    delta_h_vap_override: float = 0.0

    # ---- SUDOKU LOCKS ----
    # True si el user FIJÓ este valor (es una specification del problema).
    # False si el solver lo computa desde balance de masa/energía/composición.
    # En load de JSONs viejos, se infiere por heurística:
    #   mass_flow_locked   = (mass_flow > 0)
    #   temperature_locked = (temperature != T_REF_C)
    #   composition_locked = bool(composition)
    mass_flow_locked:   bool = False
    temperature_locked: bool = False
    composition_locked: bool = False
    # phase_locked: True si el user/builder declaró phase explícita.  Los
    # solvers de unit ops (column/flash/reactor) infieren phase desde la
    # termo, pero NO sobreescriben una phase declarada.
    phase_locked:       bool = False

    # ---- DISPLAY (UI) ----
    # Número que muestra la pill en el editor.  0 = auto (numeración
    # topológica desde feeds asignada por assign_stream_numbers).
    # Si el user lo setea manualmente, ese número se respeta.
    display_number: int = 0

    # ---- SETPOINTS (design targets) ----
    # Si target_temperature está seteado (≥ -273), el solver lo trata
    # como un OBJETIVO de diseño: ajusta el duty del bloque upstream
    # (vía goal_seek) para hacer que la T real iguale al setpoint.
    # Si no está seteado (= None internamente, se persiste como -999),
    # temperature es directo (declarado por user).
    target_temperature: float = -999.0   # -999 = no setpoint (sentinela)
    # Setpoint de pureza (mass fraction) de un componente específico
    # en la corriente.  Vacío = sin setpoint.
    target_purity_component: str = ""
    target_purity_fraction:  float = 0.0

    # Waypoints intermedios para routing manual del stream.  Cada
    # waypoint es [x, y] en coordenadas absolutas de la escena Qt.
    # Si está vacío, el router calcula la polilínea automáticamente
    # (Z-step o detour).  Si tiene puntos, la polilínea es:
    #   src_port → waypoints[0] → … → waypoints[N] → dst_port
    waypoints: List[List[float]] = field(default_factory=list)

    # ---- ENDPOINTS FLOTANTES (streams desconectados) ----
    # Convención:
    #   src == -1  ⇒  endpoint START desconectado, usa start_xy
    #   dst == -1  ⇒  endpoint END desconectado,   usa end_xy
    # Cuando un endpoint está flotante, el solver SKIPEA el stream del
    # balance de masa (no entra en Σ in ni Σ out de ningún bloque).
    # El stream se sigue mostrando en la UI con status 'unrun' (azul
    # punteado).  Útil para borradores o conexiones pendientes durante
    # la edición.
    # Si src != -1 (conectado), start_xy se ignora y la posición se
    # calcula del puerto del bloque.  Lo mismo end_xy.
    start_xy: List[float] = field(default_factory=list)  # [x,y] o []
    end_xy:   List[float] = field(default_factory=list)  # [x,y] o []

    # ---- Pérdida de carga (tubería del stream) ----
    # Para calcular ΔP via Darcy-Weisbach.  Si pipe_length_m=0 (default),
    # el cálculo asume 10 m, suficiente para un primer estimado.
    pipe_length_m:    float = 0.0     # longitud equivalente m (0 = default 10)
    pipe_diameter_m:  float = 0.0     # diámetro interno m (0 = default 0.05 = 2")
    pipe_roughness_m: float = 4.5e-5  # rugosidad — acero comercial default
    # Suma de K de accesorios (codos, válvulas, T, reducciones, etc).
    # ΔP_local = K_total · ρ · v² / 2  (suma al ΔP friccional).
    # Valores típicos (suma manual):
    #   Codo 90° estándar: 0.75
    #   Codo 45°: 0.35
    #   Tee (paso recto): 0.6
    #   Válvula globo abierta: 10
    #   Válvula gate abierta: 0.17
    #   Reducción gradual: 0.04
    #   Expansión brusca: 1
    #   Entrada brusca a tanque: 1
    pipe_K_local:     float = 0.0     # K total de accesorios

    # ---- Modo de la corriente (Hallazgo 4-C) ----
    # False (default) = corriente CONCEPTUAL: solo estado termo
    #                   (mass_flow, T, P, composition).  El solver NO
    #                   calcula ΔP de tubería para esta corriente.
    #                   Mantiene la UX exploratoria limpia (sin ΔP
    #                   fantasma en flowsheets escolares/conceptuales).
    # True  = TUBERÍA física: el solver calcula ΔP Darcy-Weisbach
    #         con pipe_length_m / pipe_diameter_m / pipe_roughness_m
    #         / pipe_K_local.  Para flowsheets de diseño detallado.
    # Compat JSON viejo: default False; loader puede inferir True si
    # hay geometría no-default + pressure_locked (heurística).
    is_pipe: bool = False

    # ---- STREAM BUBBLES (parche NUEVA_UI_P_SAD_3) ----
    # Burbuja flotante en el lienzo con propiedades del stream (T, P, ṁ,
    # opcionalmente h y composición), conectada al stream por un leader
    # punteado curvado.  Default OFF — un flowsheet con 50+ streams se
    # llenaría de burbujas; el usuario las activa una por una desde el
    # StreamEditDialog (sección "Visualización") o doble-click en stream.
    bubble_visible:           bool = False
    # Posición de la burbuja en coordenadas de la escena Qt.  [] = aún
    # sin posicionar (offset default 80x abajo, 60y a la derecha del
    # midpoint del stream).  Cuando el user arrastra la burbuja, esta
    # lista se actualiza a [x, y].
    bubble_position:          List[float] = field(default_factory=list)
    # Densidad de la burbuja: False = estándar (T/P/ṁ visible),
    # True = colapsada (solo T + ṁ inline, header muy chico).
    bubble_collapsed:         bool = False
    # Sub-toggles visuales accesibles desde el menú "⋯" del header de
    # la burbuja o desde la sección "Visualización" del dialog.
    bubble_show_composition:  bool = False
    bubble_show_enthalpy:     bool = False

    # ---- OPERACIÓN POR LOTES (declarativo, hook transitorio) ----
    # Ventana de actividad batch:
    #   None (default) → corriente CONTINUA, comportamiento idéntico
    #                    al pre-batch (solver y validación la tratan
    #                    como permanente).
    #   {"task_ref": <nombre_tarea>, "active": bool}
    #                  → la corriente existe físicamente solo durante
    #                    esa tarea del ciclo.  PURAMENTE DECLARATIVO
    #                    en esta fase: ni solver ni flowsheet_validation
    #                    lo leen.  Es el equivalente a ode_hook pero
    #                    para corrientes — deja la metadata para que
    #                    la dinámica transitoria futura (Capa 4+) la
    #                    use sin tener que rediseñar la estructura.
    # Regla aditiva: un Stream sin batch_window se comporta byte-
    # idéntico a hoy.  Lectura defensiva con .get() en consumers.
    batch_window: Optional[dict] = field(default=None)

    # ---- TIPO DE CORRIENTE (mass / energy) ----
    # "mass"  (default) → corriente material clásica.  El solver
    #                     calcula balance de masa y energía vía
    #                     entalpía sensible del fluido.
    # "energy" → corriente PURA DE CALOR (Q en kW).  No transporta
    #            materia.  energy_kW > 0 indica calor que sale del
    #            block src y entra al block dst.  El solver:
    #              · block.src.duty += energy_kW  (extrae calor)
    #              · block.dst.duty -= energy_kW  (recibe calor)
    #            Útil para representar cross-exchange explícito o
    #            integración térmica (Pinch).  Conservación
    #            automática por construcción.  Si la corriente está
    #            flotante (src<=0 o dst<=0), se IGNORA.
    stream_kind: str   = "mass"
    energy_kW:   float = 0.0

    # ---- CORRIENTE AUXILIAR AUTO-INSTANCIADA ----
    # True si la creó equipment_auxiliaries.instantiate_auxiliaries al
    # instanciar un equipo (cooling water/steam de un HX, aire de un air
    # cooler, combustible/chimenea de un horno, etc.).  Permite ocultarlas
    # (toggle Ctrl+U), distinguirlas en validación/export y rellenar su
    # mass_flow desde el duty sin doble-contar el costo.
    auto_aux: bool = False

    # ---- Capa 4b (predictor) — reactividad en tuberias ----
    # Permite reaccion en el stream (tipicamente OFF; el asistente
    # sugiere ON si T+P altas + τ suficiente).
    allow_reactions: bool = False
    # Tiempo de residencia [s]. Si None, se calcula en runtime desde
    # pipe_length_m, pipe_diameter_m, mass_flow + densidad de la mezcla.
    residence_time_s: Optional[float] = None
    # IDs de reacciones activas (igual semantica que Block.active_reactions).
    active_reactions: List[str] = field(default_factory=list)
    # Warnings serializados.
    reaction_warnings: List[dict] = field(default_factory=list)

    # caches del canvas Tk
    canvas_line:    Optional[int] = field(default=None, repr=False)
    canvas_label:   Optional[int] = field(default=None, repr=False)
    canvas_lbl_bg:  Optional[int] = field(default=None, repr=False)


@dataclass
class Flowsheet:
    blocks:   Dict[int, Block]   = field(default_factory=dict)
    streams:  Dict[int, Stream]  = field(default_factory=dict)
    _next_id: int = 1

    # OPEX extras (utilities, consumibles, raw materials adicionales)
    opex_extras: List[Dict] = field(default_factory=list)
    # Overrides de Fixed Operating Costs por 'Concept' del template Turton
    fixed_overrides: Dict[str, float] = field(default_factory=dict)
    # Overrides económicos a nivel de flowsheet (Turton 8.2).  Hoy soporta
    # 'com_gamma' — el multiplicador de overhead sobre costos variables
    # (γ; default econ_defaults=1.23 para química standalone).  Se baja a
    # 1.05-1.10 para refinería integrada / commodity con offtake.  Lo
    # consume simulate_engine._economics; econ_inputs del CLI tiene
    # precedencia sobre este valor embebido en el flowsheet.
    econ_overrides: Dict[str, float] = field(default_factory=dict)
    # Anotaciones de plano (ciclo 3, 3c): notas de texto sobre el lienzo.
    # {"id", "x", "y", "text", "style", "tint", "pill", "guide",
    #  "guide_anchor"} — guide_anchor (ciclo 4, 4d): la guía se ancla a
    # un bloque/corriente y lo sigue al moverse:
    #  {"kind": "block"|"stream", "id": int, "offset": [dx, dy]}
    annotations: List[Dict] = field(default_factory=list)
    # Cuadro de revisiones △N del plano (ciclo 4, 4d — deuda 3c del
    # bundle ciclo 3): rev. A/B/C manual con fecha, dibujado como
    # title-block en el Marco PFD (pantalla y export).
    # {"rev": "A", "desc": str, "date": "dd-mm", "by": str}
    revisions: List[Dict] = field(default_factory=list)

    def new_id(self):
        v = self._next_id
        self._next_id += 1
        return v

    # ---- serialización ----
    def to_dict(self):
        return {
            "blocks":   {bid: {k: v for k, v in asdict(b).items()
                                if not k.startswith("canvas_")}
                         for bid, b in self.blocks.items()},
            "streams":  {sid: {k: v for k, v in asdict(s).items()
                                 if not k.startswith("canvas_")}
                         for sid, s in self.streams.items()},
            "_next_id":        self._next_id,
            "opex_extras":     list(self.opex_extras),
            "fixed_overrides": dict(self.fixed_overrides),
            "econ_overrides":  dict(self.econ_overrides),
            "annotations":     [dict(a) for a in self.annotations],
            "revisions":       [dict(r) for r in self.revisions],
        }

    @staticmethod
    def from_dict(d):
        fs = Flowsheet()
        for bid, bdict in d.get("blocks", {}).items():
            b = Block(**{k: v for k, v in bdict.items()
                          if k in Block.__annotations__})
            # Sudoku lock migration: si el JSON no traía duty_locked,
            # inferir desde valor (duty != 0 → user lo declaró).
            if "duty_locked" not in bdict:
                b.duty_locked = (abs(b.duty) > 1e-9)
            # S_locked migration: JSONs viejos (sin la clave) traían su S
            # ya curada/fijada por el user → tratar como locked si S > 0.
            if "S_locked" not in bdict:
                b.S_locked = (b.S > 0)
            # Humedad de torta en el modelo unificado: un filtro/centrífuga
            # legacy (separator_active, sin mech_sep) la trae en
            # cake_moisture → se siembra para que «Modo especial» la
            # muestre y la conserve al convertirlo.  Los mech_sep ya
            # guardados sin la clave quedan en 0 (su comportamiento actual).
            if ("mech_sep_cake_moisture" not in bdict
                    and b.separator_active and not b.mech_sep_active):
                b.mech_sep_cake_moisture = float(b.cake_moisture or 0.0)
            fs.blocks[int(bid)] = b
        for sid, sdict in d.get("streams", {}).items():
            s = Stream(**{k: v for k, v in sdict.items()
                           if k in Stream.__annotations__})
            # Sudoku lock migration: heurística desde valores.
            if "mass_flow_locked" not in sdict:
                s.mass_flow_locked = (s.mass_flow > 0)
            if "temperature_locked" not in sdict:
                s.temperature_locked = abs(s.temperature - T_REF_C) > 0.01
            if "composition_locked" not in sdict:
                s.composition_locked = bool(s.composition) or bool(s.main_component)
            if "phase_locked" not in sdict:
                s.phase_locked = bool(s.phase)
            if "pressure_locked" not in sdict:
                s.pressure_locked = (abs(s.pressure_bar - 1.013) > 1e-6
                                     and s.pressure_bar > 0)
            # Procedencia del lock: JSONs viejos sin la clave → "heuristic"
            # para los locked (comportamiento intacto; el user puede marcar
            # "user" explícitamente para suprimir el aviso de pressure_source).
            if "pressure_lock_origin" not in sdict:
                s.pressure_lock_origin = "heuristic" if s.pressure_locked else ""
            fs.streams[int(sid)] = s
        fs._next_id        = d.get("_next_id", 1)
        fs.opex_extras     = list(d.get("opex_extras", []))
        fs.fixed_overrides = dict(d.get("fixed_overrides", {}))
        fs.econ_overrides  = dict(d.get("econ_overrides", {}))
        fs.annotations     = [dict(a) for a in d.get("annotations", [])]
        fs.revisions       = [dict(r) for r in d.get("revisions", [])]
        return fs

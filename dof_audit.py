"""
Análisis de grados de libertad (DOF) de un flowsheet.

Audita la estructura del flowsheet ANTES de correr el solver:
  · Determina qué streams quedan con mass_flow indeterminable
    (no lockeado ni propagable topológicamente).
  · Identifica bloques con energy balance no cerrable (reactor
    isotermal sin T_op_K, HX sin specs energéticos).
  · Identifica composiciones que no pueden inferirse.

NO reemplaza al solver — es un análisis estructural a priori.
Detecta los casos donde el solver va a fallar por subspecificación,
ignorando los casos donde el solver tiene defaults razonables
(ej. HX sin duty → Q=0; pump sin ΔP → ΔP=0).

Referencia: análogo al "Solver Status" / DOF report de Aspen Plus,
pero adaptado a las heurísticas de nuestro solver.
"""
from dataclasses import dataclass, field
from typing import List, Set, Dict
from flowsheet_model import Flowsheet


@dataclass
class StreamStatus:
    name: str
    mass_status: str = "unknown"   # locked | propagated | unknown
    comp_status: str = "unknown"
    T_status:    str = "default"
    P_status:    str = "default"


@dataclass
class BlockStatus:
    name: str
    eq_type: str
    mass_dof:   int = 0
    energy_dof: int = 0
    comp_dof:   int = 0
    overall:    str = "ok"   # ok | under | over | mixed
    notes:      List[str] = field(default_factory=list)

    @property
    def total_dof(self) -> int:
        # Legacy signed sum, not a validity verdict: independent constraints
        # can be missing and contradictory in the same block.
        return self.mass_dof + self.energy_dof + self.comp_dof


@dataclass
class DOFReport:
    n_blocks:     int = 0
    n_streams:    int = 0
    n_components: int = 0
    total_dof:    int = 0
    n_ok:         int = 0
    n_under:      int = 0
    n_over:       int = 0
    # Under/over counts both include mixed blocks; this is their intersection.
    n_mixed:      int = 0
    blocks:       List[BlockStatus]  = field(default_factory=list)
    streams:      List[StreamStatus] = field(default_factory=list)
    n_indeterminable_mass: int = 0
    summary:      str = ""
    suggestions:  List[str] = field(default_factory=list)


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

def _is_hx(eq_type: str) -> bool:
    s = (eq_type or "").lower()
    return any(k in s for k in (
        "exch", "heater", "cooler", "evap", "reboiler", "condenser"
    ))


def _is_column(eq_type: str) -> bool:
    s = (eq_type or "").lower()
    return "tower" in s or "column" in s


# ─────────────────────────────────────────────────────────────
# Propagación topológica de mass_flow
# ─────────────────────────────────────────────────────────────

def _recycle_stream_ids(fs: Flowsheet) -> Set[int]:
    """Streams cuyos DOS extremos viven en un mismo SCC del grafo de
    bloques: el solver NO los propaga forward — los determina por
    convergencia (tear + Wegstein/Broyden). Sin esto el audit marcaba
    como under-specificados los 7 ejemplos con reciclo que el gate
    resuelve (hda, haber_rec, industrial, feed_effluent,
    nested_recycle, hen, cw_loop)."""
    try:
        from flowsheet_solver import (_strongly_connected_components,
                                      _streams_in_scc)
    except ImportError:
        return set()
    out: Set[int] = set()
    try:
        for scc in _strongly_connected_components(fs):
            # Para SCC de 1 bloque sin auto-edge, _streams_in_scc no
            # devuelve nada — no hace falta filtrar por tamaño.
            out.update(s.id for s in _streams_in_scc(scc, fs))
    except Exception:
        return set()
    return out


def _is_flash_tank(b) -> bool:
    """Tanque flash de condensado (A3.2): flash_tank.py reparte vapor y
    líquido por entalpía a la presión del tanque."""
    try:
        import flash_tank as _ft
        return _ft.is_flash_tank(b)
    except Exception:
        return False


def _declared_service_pairs(fs: Flowsheet) -> Dict[int, Set[int]]:
    """{block.id: ids del par de servicio dimensionado por entalpía}."""
    out: Dict[int, Set[int]] = {}
    try:
        import flowsheet_solver as _fsv
        for bid in _fsv._four_port_hx_ids(fs):
            ins = [s for s in fs.streams.values() if s.dst == bid]
            outs = [s for s in fs.streams.values() if s.src == bid]
            for ui, uo in _fsv._pair_hx_streams(ins, outs):
                if _fsv._is_declared_hx_utility_pair(ui, uo):
                    out.setdefault(bid, set()).update((ui.id, uo.id))
    except Exception:
        return {}
    return out


def _determinable_masses(fs: Flowsheet,
                         torn: Set[int] = None) -> Set[int]:
    """Devuelve set de stream.id cuya mass_flow se puede determinar
    desde locks + balance topológico (recursivo).

    Reglas:
      · Stream lockeado → determinable.
      · Stream de reciclo (`torn`) → determinable por convergencia.
      · Bloque con todos los inputs determinables + N-1 outputs
        determinables (o N-1 fracciones de splitter) → último output
        determinable.
      · Bloque con N-1 streams determinables y 1 unknown → el unknown
        es determinable por balance.
      · Bloque con 1 input + 1 output: si uno está determinable, el
        otro también (pass-through).
    """
    det: Set[int] = {s.id for s in fs.streams.values()
                       if getattr(s, "mass_flow_locked", False)}
    det |= set(torn or ())
    pairs = _declared_service_pairs(fs)

    # Iterar hasta convergencia
    for _ in range(50):   # límite defensivo
        changed = False
        for b in fs.blocks.values():
            ins  = [s for s in fs.streams.values() if s.dst == b.id]
            outs = [s for s in fs.streams.values() if s.src == b.id]
            all_streams = ins + outs
            if not all_streams:
                continue

            # ── Servicio declarado (A2.6/A4/A8): el par de servicio de un
            # intercambiador o de un evaporador calentado por vapor
            # (role utility, T fijadas en los dos extremos, caudal libre)
            # lo fija el balance de entalpía (size_declared_hx_utilities)
            # en cuanto se conoce el lado de proceso.  El evaporador
            # calentado separa su lado de proceso por puerto: sus salidas
            # de proceso salen del factor de concentración.
            if b.id in pairs:
                par = pairs[b.id]
                proc_in = [s for s in ins if s.id not in par]
                proc_out = [s for s in outs if s.id not in par]
                if proc_in and all(s.id in det for s in proc_in):
                    if getattr(b, "evaporator_active", False):
                        for s in proc_out:
                            if s.id not in det:
                                det.add(s.id); changed = True
                    if all(s.id in det for s in proc_out):
                        for sid in par:
                            if sid not in det:
                                det.add(sid); changed = True

            # ── Caso splitter_active: con N fracciones e input determinable.
            # Las fracciones pueden venir keyed por salida (split_fraction,
            # el mapeo estable del solver) o como lista posicional legacy —
            # ambas determinan las salidas por igual.
            if getattr(b, "splitter_active", False):
                fracs = getattr(b, "splitter_fractions", []) or []
                keyed_ok = outs and all(
                    getattr(s, "split_fraction", None) is not None
                    for s in outs)
                if (keyed_ok or len(fracs) == len(outs)) and len(ins) >= 1:
                    main_in = next((s for s in ins if s.mass_flow > 0
                                      or s.id in det), None)
                    if main_in and main_in.id in det:
                        for s in outs:
                            if s.id not in det:
                                det.add(s.id); changed = True
                        continue

            # A moist-air tower needs either fixed cold-water circulation
            # or a blowdown fraction in addition to its inlet flows.
            tower_specified = (
                getattr(b, "cooling_tower_active", False)
                and (getattr(b, "cooling_tower_blowdown_fraction", None) is not None
                     or any(s.src_port == "agua_fria" and s.mass_flow_locked
                            for s in outs)))

            # ── Caso flash_active / column_active / separadores
            # mecánicos: solver dedicado propaga conservando masa.
            # Si los inputs son determinables, los outputs los pone
            # el solver salvo que estén lockeados.
            if (getattr(b, "flash_active", False)
                    or getattr(b, "column_active", False)
                    or getattr(b, "component_recovery_active", False)
                    or getattr(b, "lumped_yield_active", False)
                    or tower_specified
                    or getattr(b, "separator_active", False)
                    or getattr(b, "mech_sep_active", False)
                    or getattr(b, "dryer_active", False)
                    or getattr(b, "crystallizer_active", False)
                    or getattr(b, "evaporator_active", False)
                    or getattr(b, "cyclone_active", False)
                    or _is_flash_tank(b)):
                if ins and all(s.id in det for s in ins):
                    for s in outs:
                        if s.id not in det:
                            det.add(s.id); changed = True
                    continue

            # ── Desaireador activo (A3.3/A4): el venteo es una fracción
            # declarada del vapor, y con el makeup libre en un lazo cerrado
            # (BFW dentro de un SCC) el makeup sale del balance del
            # desaireador (control de nivel, deaerator.solve_auto_makeup).
            import deaerator as _da
            if _da.is_active_deaerator(b):
                _liq, _steam, _bfw, _vent = _da.identify_streams(fs, b)
                if (_vent is not None and _vent.id not in det
                        and _steam is not None and _steam.id in det):
                    det.add(_vent.id); changed = True
                _mk = _da.makeup_stream(fs, b)
                if (_mk is not None and _mk.id not in det
                        and _bfw is not None and _bfw.id in (torn or ())
                        and not _da._chain_user_locked(fs, _mk)):
                    det.add(_mk.id); changed = True

            # ── Caso general: balance estándar.
            # Source (0 ins) y sink (0 outs) NO tienen ec. de balance:
            # son tanques de almacenamiento que no aportan info de masa.
            if len(ins) == 0 or len(outs) == 0:
                continue
            unknown = [s for s in all_streams if s.id not in det]
            if len(unknown) == 1:
                det.add(unknown[0].id)
                changed = True

        if not changed:
            break

    return det


def _determinable_compositions(fs: Flowsheet) -> Set[int]:
    """Propaga composiciones topológicamente: un stream tiene
    composition determinable si está declarada, o si su src es un
    bloque con todos sus inputs comp-determinables, o si es output
    de un reactor / splitter / flash / column (esos bloques setean
    composiciones de sus outputs aunque los inputs estén vacíos)."""
    det: Set[int] = set()
    for s in fs.streams.values():
        if s.composition or s.main_component:
            det.add(s.id)

    for _ in range(50):
        changed = False
        for b in fs.blocks.values():
            ins  = [s for s in fs.streams.values() if s.dst == b.id]
            outs = [s for s in fs.streams.values() if s.src == b.id]
            if not outs:
                continue
            # Bloques chemistry-aware: outputs siempre se computan
            chem_aware = (bool(getattr(b, "reactions", None))
                          or bool(getattr(b, "custom_reactions", None))
                          or getattr(b, "splitter_active", False)
                          or getattr(b, "flash_active", False)
                          or getattr(b, "column_active", False)
                          or getattr(b, "component_recovery_active", False)
                          or getattr(b, "cooling_tower_active", False)
                          or getattr(b, "lumped_yield_active", False)
                          or getattr(b, "separator_active", False)
                          or getattr(b, "mech_sep_active", False)
                          or getattr(b, "dryer_active", False)
                          or getattr(b, "crystallizer_active", False)
                          or getattr(b, "evaporator_active", False)
                          or getattr(b, "cyclone_active", False))
            ins_have = any(s.id in det for s in ins)
            if chem_aware or ins_have:
                for s in outs:
                    if s.id not in det:
                        det.add(s.id); changed = True
        if not changed:
            break
    return det


# ─────────────────────────────────────────────────────────────
# Análisis principal
# ─────────────────────────────────────────────────────────────

def analyze_flowsheet(fs: Flowsheet) -> DOFReport:
    """Audita DOF estructural y reporta problemas."""
    report = DOFReport()
    report.n_blocks  = len(fs.blocks)
    report.n_streams = len(fs.streams)

    # Componentes únicos
    all_comps: Set[str] = set()
    for s in fs.streams.values():
        all_comps.update((s.composition or {}).keys())
        if s.main_component:
            all_comps.add(s.main_component)
    report.n_components = len(all_comps)

    # Propagación de masa y composición.  Los streams de reciclo se
    # determinan por convergencia del tearing, no por forward-pass.
    torn = _recycle_stream_ids(fs)
    det_mass = _determinable_masses(fs, torn=torn)
    det_comp = _determinable_compositions(fs)
    report.n_indeterminable_mass = len(fs.streams) - len(det_mass)

    # Stream-level status
    for s in fs.streams.values():
        ss = StreamStatus(name=s.name)
        if getattr(s, "mass_flow_locked", False):
            ss.mass_status = "locked"
        elif s.id in torn:
            ss.mass_status = "torn"
        elif s.id in det_mass:
            ss.mass_status = "propagated"
        elif s.mass_flow > 0:
            ss.mass_status = "known"
        if getattr(s, "composition_locked", False):
            ss.comp_status = "locked"
        elif s.composition:
            ss.comp_status = "known"
        if getattr(s, "temperature_locked", False):
            ss.T_status = "locked"
        elif abs(s.temperature - 25.0) > 0.01:
            ss.T_status = "known"
        if getattr(s, "pressure_locked", False):
            ss.P_status = "locked"
        elif getattr(s, "pressure_bar", 0) > 0:
            ss.P_status = "known"
        report.streams.append(ss)

    # Block-level análisis
    for b in fs.blocks.values():
        ins  = [s for s in fs.streams.values() if s.dst == b.id]
        outs = [s for s in fs.streams.values() if s.src == b.id]
        bs   = BlockStatus(name=b.name, eq_type=b.eq_type)

        # ── MASS DOF: streams ligados a este bloque sin masa determinable
        all_streams = ins + outs
        indet = [s for s in all_streams if s.id not in det_mass]
        if len(indet) > 1:
            # Más de 1 stream indeterminable y el balance solo aporta 1 ec
            bs.mass_dof = len(indet) - 1
            indet_names = ", ".join(s.name for s in indet[:4])
            bs.notes.append(
                f"Mass balance no cierra: {len(indet)} streams "
                f"indeterminables ({indet_names})")
        elif (ins and outs
                and all(getattr(s, "mass_flow_locked", False)
                        for s in all_streams)):
            # SOBRE-especificación: todos los streams lockeados → la
            # ecuación de balance del bloque no determina nada, solo
            # CONSTRIÑE los locks. Si además no cierran, hay conflicto
            # (el patrón sancionado de los ejemplos cierra por diseño,
            # así que no se flagea).
            sum_in = sum(s.mass_flow for s in ins)
            sum_out = sum(s.mass_flow for s in outs)
            ref = max(abs(sum_in), abs(sum_out), 1e-12)
            if abs(sum_in - sum_out) / ref > 0.01:
                bs.mass_dof = -1
                bs.notes.append(
                    f"Conflicto entre locks: Σin={sum_in:.1f} ≠ "
                    f"Σout={sum_out:.1f} (todos lockeados, el balance "
                    f"del bloque no puede corregir ninguno)")

        # ── ENERGY DOF: solo reactores isotermales sin T_op_K
        is_reactor   = bool(getattr(b, "reactions", None))
        is_adiabatic = is_reactor and (not b.T_op_K or b.T_op_K < 100)
        if is_reactor and not is_adiabatic:
            if not (b.T_op_K and b.T_op_K > 0):
                bs.energy_dof = 1
                bs.notes.append("Reactor isotermal sin T_op_K declarado")

        # HX/heater: si AMBOS T_in y T_out son default (=25°C),
        # el solver no sabe qué hacer (Q=0 default, igual no cambia
        # nada).  Solo flageamos si tampoco hay duty lockeado.
        if _is_hx(b.eq_type) and not is_reactor:
            t_in  = any(getattr(s, "temperature_locked", False) for s in ins)
            t_out = any(getattr(s, "temperature_locked", False) for s in outs)
            d_lk  = getattr(b, "duty_locked", False)
            if not (t_in or t_out or d_lk):
                bs.energy_dof = 1
                bs.notes.append(
                    "HX sin specs energéticos: T_in, T_out y duty todos "
                    "default → solver asume Q=0 (sin cambio)")

        # ── COMPOSITION DOF: outputs cuya comp no propagable
        if outs:
            outs_indet = [s for s in outs if s.id not in det_comp]
            if outs_indet:
                bs.comp_dof = len(outs_indet)
                names = ", ".join(s.name for s in outs_indet[:3])
                bs.notes.append(
                    f"{len(outs_indet)} output(s) sin composition "
                    f"determinable ({names})")

        # Independent mass, energy and composition constraints cannot cancel.
        dimensions = (bs.mass_dof, bs.energy_dof, bs.comp_dof)
        has_under = any(d > 0 for d in dimensions)
        has_over = any(d < 0 for d in dimensions)
        report.n_under += int(has_under)
        report.n_over += int(has_over)
        if has_under and has_over:
            bs.overall = "mixed"
            report.n_mixed += 1
        elif has_under:
            bs.overall = "under"
        elif has_over:
            bs.overall = "over"
        else:
            bs.overall = "ok";    report.n_ok += 1
        report.blocks.append(bs)

    report.total_dof = sum(b.total_dof for b in report.blocks)

    # El veredicto sale de los CONTADORES por bloque, no del total: un
    # under y un over simultáneos cancelaban el total a 0 y antes se
    # reportaba "BIEN ESPECIFICADO"; y con total 0 + masa indeterminable
    # caía en la rama OVER por descarte.
    if (report.n_under == 0 and report.n_over == 0
            and report.n_indeterminable_mass == 0):
        report.summary = (
            f"✓ Flowsheet BIEN ESPECIFICADO  "
            f"({report.n_ok}/{report.n_blocks} bloques ok)")
    elif report.n_over and report.n_under:
        report.summary = (
            f"✗ MIXTO — {report.n_under} bloque(s) UNDER y "
            f"{report.n_over} con conflicto entre locks (OVER)")
        if report.n_mixed:
            report.summary += f"; {report.n_mixed} con ambos problemas"
        report.suggestions.append(
            "Resolver primero los conflictos entre locks (✗); después "
            "agregar los locks que faltan (⚠).")
    elif report.n_over:
        report.summary = (
            f"✗ OVER-SPECIFICADO — DOF = {report.total_dof}  "
            f"({report.n_over} bloque(s) con conflicto entre locks)")
        report.suggestions.append(
            "Quitar o corregir locks en conflicto: el balance del bloque "
            "ya determina esos valores y el lock crea contradicción.")
    else:
        report.summary = (
            f"⚠ UNDER-SPECIFICADO — DOF = {report.total_dof}  "
            f"({report.n_under} bloque(s) con specs faltantes, "
            f"{report.n_indeterminable_mass} stream(s) sin masa "
            f"determinable)")
        report.suggestions.append(
            "Cada bloque con DOF>0 necesita locks adicionales para que "
            "el solver lo cierre sin warnings.")

    return report


def format_report(report: DOFReport, max_blocks: int = 50) -> str:
    """Formatea el report como texto plano para mostrar en dialog."""
    out = []
    out.append("=" * 76)
    out.append("ANÁLISIS DE GRADOS DE LIBERTAD")
    out.append("=" * 76)
    out.append("")
    out.append(report.summary)
    out.append("")
    out.append(f"  Bloques: {report.n_blocks}   "
                f"Streams: {report.n_streams}   "
                f"Componentes: {report.n_components}")
    out.append(f"  Status:  ✓ {report.n_ok}    "
                f"⚠ {report.n_under}    ✗ {report.n_over}")
    if report.n_mixed:
        out.append(f"  Incluidos en UNDER y OVER: {report.n_mixed} bloque(s)")
    if report.n_indeterminable_mass > 0:
        out.append(f"  Streams sin mass determinable: "
                    f"{report.n_indeterminable_mass}")
    n_torn = sum(1 for s in report.streams if s.mass_status == "torn")
    if n_torn:
        out.append(f"  Streams de reciclo (convergen por tearing): "
                    f"{n_torn}")
    out.append("")

    problems = [b for b in report.blocks if b.overall != "ok"]
    if problems:
        out.append("BLOQUES CON ESPECIFICACIONES FALTANTES O EN CONFLICTO:")
        out.append("-" * 76)
        for b in problems[:max_blocks]:
            icon = "⚠" if b.overall == "under" else "✗"
            out.append(f"  {icon} {b.name:14}  {b.eq_type:32}  "
                        f"DOF={b.total_dof:+d}")
            if b.overall == "mixed":
                out.append(f"        MIXTO: masa={b.mass_dof:+d}, "
                           f"energia={b.energy_dof:+d}, composicion={b.comp_dof:+d}")
            for note in b.notes:
                out.append(f"        · {note}")
        out.append("")
    if report.suggestions:
        out.append("SUGERENCIAS:")
        out.append("-" * 76)
        for s in report.suggestions:
            out.append(f"  · {s}")
        out.append("")
    return "\n".join(out)

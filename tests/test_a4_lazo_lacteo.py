"""A4 — lazo de vapor completo de la planta láctea piloto.

Cubre el ejemplo `lazo_vapor_lacteo` (data/examples/lazo_vapor_lacteo.json)
y los tres ajustes del solver que lo dejaron resolver:

  · la mirilla conserva el estado de la descarga de la trampa (T, fase y
    título), en vez de invertirla como líquido;
  · un splitter activo cuya entrada cambió en el lazo térmico final se
    re-reparte (solo si el desbalance ya sería error);
  · un SCC de agua pura cerrado por un desaireador activo se exime del
    tearing de Wegstein (su caudal lo fija la demanda de vapor).

No se fija el duty de la caldera: A2.6 (calderas con IF97) puede moverlo.
Solo se pide lo que exige el balance.  Ver docs/A4_LAZO_LACTEO.md.
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

KGH = 8760.0 / 1000.0

# Única advertencia admitida: la que el lazo hereda de `leche_gloria` con
# las masas molares reales de los sólidos lácteos (PR #195): S-concentrado
# intermedio (S-mid de leche_gloria), 55,0 °C y 0,157 bar, queda a +0,10 K
# de la saturación del agua y el auditor la marca bifásica.  Corregirla es
# decisión de Karma (docs/MASA_MOLAR_SOLIDOS.md §4 y §6); no la causa el
# lazo de vapor.
AVISO_HEREDADO = "[phase] S-concentrado intermedio:"


def _solo_aviso_heredado(res):
    """Estado `ok`, o `warning` solo por el aviso heredado de #195."""
    import solver_report
    otros = [w for w in res.consistency_warnings
             if not w.startswith(AVISO_HEREDADO)]
    assert not otros
    n = len(res.consistency_warnings)
    assert n <= 1
    assert res.overall_status == ("warning" if n else "ok")
    rep = solver_report.build_report(res)
    assert dict((m[0], m[1]) for m in rep["metrics"])["Advertencias"] == str(n)


@pytest.fixture(scope="module")
def lazo():
    import examples_registry as reg
    import flowsheet_solver as fsv
    fs = reg.load_example("lazo_vapor_lacteo")
    res = fsv.solve(fs)
    S = {s.name: s for s in fs.streams.values()}
    B = {b.name: b for b in fs.blocks.values()}
    return fs, res, S, B


def _kgh(s):
    return s.mass_flow / KGH


def test_ejemplo_resuelve_ok_sin_avisos(lazo):
    fs, res, S, B = lazo
    assert not res.mass_balance_errors
    assert not res.energy_balance_errors
    assert not res.unresolved_streams
    assert not res.consistency_errors
    assert not res.energy_warnings
    assert not res.hx_warnings
    # El informe del solver no muestra más advertencias que la heredada
    # (incluye las de balance por componente, p. ej. vapor de servicio por
    # el lado proceso).
    _solo_aviso_heredado(res)


def test_balance_de_agua_makeup_igual_a_perdidas(lazo):
    """makeup = purga + venteos + condensado no retornado (± 0,1 %).
    Los vahos de los evaporadores son agua de la leche, no del lazo."""
    fs, res, S, B = lazo
    perdidas = [s for s in fs.streams.values()
                if s.dst == 0 and s.src in fs.blocks
                and (s.composition or {}).get("water", 0) == 1.0
                and fs.blocks[s.src].eq_type != "Evaporator — vertical"]
    nombres = sorted(s.name for s in perdidas)
    for n in ("S-219 purga", "S-205 venteo V-202", "S-213 venteo DA",
              "S-210 condensado no retornado"):
        assert n in nombres
    makeup = _kgh(S["S-211 makeup"])
    total = sum(_kgh(s) for s in perdidas)
    assert makeup > 0
    assert abs(makeup - total) / makeup < 1e-3
    # Las PSV no descargan en operación normal.
    for n in ("PSV-101", "PSV-102", "PSV-103", "PSV-201"):
        assert S[f"S-{n} venteo"].mass_flow == 0.0


def test_balance_de_energia_por_bloque(lazo):
    """Cada bloque cierra H_out − H_in − duty dentro de 0,1 kW, y la
    caldera entrega lo que el agua necesita para pasar a vapor + purga."""
    from stream_enthalpy import stream_enthalpy_kW
    fs, res, S, B = lazo
    b = B["B-101"]
    h_in = stream_enthalpy_kW(S["S-218 BFW precalentada"])
    h_out = (stream_enthalpy_kW(S["S-101 vapor caldera"])
             + stream_enthalpy_kW(S["S-219 purga"]))
    assert b.duty > 0
    assert abs((h_out - h_in) - b.duty) < 1e-3 * b.duty
    for blk in fs.blocks.values():
        ins = [s for s in fs.streams.values() if s.dst == blk.id]
        outs = [s for s in fs.streams.values() if s.src == blk.id]
        if not ins or not outs:
            continue
        hi = [stream_enthalpy_kW(s) for s in ins]
        ho = [stream_enthalpy_kW(s) for s in outs]
        if any(h is None for h in hi + ho):
            continue
        if blk.eq_type.startswith("Pump"):
            # El trabajo de la bomba no sube la h del líquido (modelo de
            # Cp sin término de presión, A2.3): con los evaporadores P-101
            # pasa de 0,08 a 0,47 kW.  Se pide que la h no cambie y que el
            # trabajo sea chico frente a lo que mueve el lazo.
            assert abs(sum(ho) - sum(hi)) < 1e-6, blk.name
            assert 0.0 <= float(blk.duty or 0.0) < 1.0, blk.name
            continue
        assert abs(sum(ho) - sum(hi) - float(blk.duty or 0.0)) < 0.1, blk.name


def test_topologia_psv_y_mirillas(lazo):
    """PSV en la caldera, aguas abajo de cada PRV y en el tanque flash
    presurizado; una mirilla aguas abajo de cada trampa."""
    fs, res, S, B = lazo
    by_id = {b.id: b for b in fs.blocks.values()}

    def upstream_chain(block, depth=3):
        out, cur = [], block
        for _ in range(depth):
            ins = [s for s in fs.streams.values() if s.dst == cur.id]
            if not ins or ins[0].src not in by_id:
                break
            cur = by_id[ins[0].src]
            out.append(cur.name)
        return out

    assert "B-101" in upstream_chain(B["PSV-101"])
    assert "PRV-101" in upstream_chain(B["PSV-102"])
    assert "PRV-102" in upstream_chain(B["PSV-103"], depth=5)
    assert "V-201" in upstream_chain(B["PSV-201"])
    for n in ("PSV-101", "PSV-102", "PSV-103", "PSV-201"):
        ent = next(s for s in fs.streams.values()
                   if s.dst == B[n].id and s.dst_port == "entrada")
        assert B[n].psv_set_pressure_bar > ent.pressure_bar
    traps = [b for b in fs.blocks.values() if b.eq_type == "Steam trap"]
    assert len(traps) == 6
    for t in traps:
        desc = next(s for s in fs.streams.values()
                    if s.src == t.id and s.src_port == "descarga")
        assert by_id[desc.dst].eq_type == "Sight glass — flow"
        assert not t.trap_failed_open


def test_mirilla_conserva_descarga_bifasica(lazo):
    """La mirilla no cambia el estado: misma T, fase y título que la
    descarga de la trampa (A3.8, ΔP despreciable)."""
    fs, res, S, B = lazo
    for n in ("107", "102", "101", "104", "EV101", "EV102"):
        sin = S[f"S-descarga ST-{n}"]
        sout = S[f"S-mirilla FG-{n}"]
        assert sin.vapor_fraction > 0.0          # revaporizado en la trampa
        assert sout.temperature == pytest.approx(sin.temperature, abs=1e-9)
        assert sout.vapor_fraction == pytest.approx(sin.vapor_fraction)
        assert sout.phase == sin.phase
        assert sout.mass_flow == pytest.approx(sin.mass_flow)


def test_retorno_reparte_con_la_entrada_final(lazo):
    """SP-201 (activo 0,8 / 0,2) reparte el retorno YA corregido por el
    revaporizado de los tanques flash."""
    fs, res, S, B = lazo
    ent = S["S-208 retorno"].mass_flow
    assert S["S-209 retorno al DA"].mass_flow == pytest.approx(0.8 * ent)
    assert S["S-210 condensado no retornado"].mass_flow == pytest.approx(
        0.2 * ent)


def test_lazo_de_vapor_exento_de_tearing(lazo):
    fs, res, S, B = lazo
    assert res.recycle_solutions == []
    assert any("Lazo de vapor y condensado" in m for m in res.service_loops)


def test_scc_sin_desaireador_no_se_exime():
    """El criterio es estrecho: un reciclo de agua pura sin desaireador
    activo sigue pasando por Wegstein."""
    import flowsheet_solver as fsv
    from flowsheet_model import Block, Flowsheet, Stream
    fs = Flowsheet()
    m = Block(id=1, name="MX", eq_type="Mixer — static", S=0.05)
    p = Block(id=2, name="SP", eq_type="Splitter — flow divider", S=0.1,
              splitter_active=True, splitter_fractions=[0.5, 0.5])
    fs.blocks = {1: m, 2: p}
    w = {"water": 1.0}
    fs.streams = {
        3: Stream(id=3, name="feed", src=0, dst=1, dst_port="alimentacion_1",
                  mass_flow=100.0, mass_flow_locked=True, temperature=25.0,
                  temperature_locked=True, composition=dict(w), role="feed"),
        4: Stream(id=4, name="mx", src=1, dst=2, src_port="producto",
                  dst_port="alimentacion", composition=dict(w)),
        5: Stream(id=5, name="rec", src=2, dst=1, src_port="producto_1",
                  dst_port="alimentacion_2", composition=dict(w)),
        6: Stream(id=6, name="out", src=2, dst=0, src_port="producto_2",
                  composition=dict(w), role="product"),
    }
    fs._next_id = 7
    assert not fsv._is_steam_demand_scc([1, 2], fs)


def test_desaireador_en_scc_con_otro_componente_no_se_exime():
    """Si una corriente del ciclo lleva otra especie, no es un lazo de
    vapor: no se exime."""
    import flowsheet_solver as fsv
    import examples_registry as reg
    fs = reg.load_example("lazo_vapor_lacteo")
    ids = [b.id for b in fs.blocks.values()
           if b.name in ("SP-104", "P-101", "DA-101", "SP-103", "DSH-101",
                         "MX-101", "PRV-102", "SP-101", "B-101", "E-108")]
    assert fsv._is_steam_demand_scc(ids, fs)
    s = next(s for s in fs.streams.values() if s.name == "S-214 BFW")
    s.composition = {"water": 0.99, "sodium chloride": 0.01}
    assert not fsv._is_steam_demand_scc(ids, fs)


# ── Makeup y alimentación automáticos (A4, sin caudales declarados) ──────
def _resolver_lazo(mutar=None):
    import examples_registry as reg
    import flowsheet_solver as fsv
    fs = reg.load_example("lazo_vapor_lacteo")
    S = {s.name: s for s in fs.streams.values()}
    B = {b.name: b for b in fs.blocks.values()}
    if mutar is not None:
        mutar(fs, S, B)
    res = fsv.solve(fs)
    return fs, res, S, B


def _perdidas_kgh(fs):
    """Purga, venteos y condensado no retornado; los vahos de los
    evaporadores son agua de la leche, no del lazo."""
    return sum(_kgh(s) for s in fs.streams.values()
               if s.dst == 0 and s.src in fs.blocks
               and (s.composition or {}).get("water", 0) == 1.0
               and fs.blocks[s.src].eq_type != "Evaporator — vertical")


def _residuos(S):
    """Cabezal LP y divisor de BFW (los dos cierres que antes resolvía
    tools/a4_lazo_lacteo.py con Broyden), en kg/h."""
    r_lp = _kgh(S["S-109 cabezal LP"]) - (
        _kgh(S["S-vapor E-101"]) + _kgh(S["S-vapor E-104"])
        + _kgh(S["S-vapor EV-101"]) + _kgh(S["S-vapor EV-102"])
        + _kgh(S["S-212 vapor al DA"]))
    r_bfw = _kgh(S["S-214 BFW"]) - _kgh(S["S-216 agua al DSH"]) \
        - _kgh(S["S-217 alimentación caldera"])
    return r_lp, r_bfw


def test_alimentacion_y_makeup_no_declarados_salen_del_solver(lazo):
    """El ejemplo ya no declara la alimentación ni el makeup: el solver da
    los mismos caudales que el script calculaba con Broyden (con los
    evaporadores, PR #196: 855,079603 y 223,976915 kg/h)."""
    fs, res, S, B = lazo
    mk, feed = S["S-211 makeup"], S["S-217 alimentación caldera"]
    assert not mk.mass_flow_locked and not feed.mass_flow_locked
    assert _kgh(feed) == pytest.approx(855.079603, abs=1e-5)
    assert _kgh(mk) == pytest.approx(223.976915, abs=1e-5)
    # Alimentación = vapor / (1 − purga); purga = 5 % de la alimentación.
    assert _kgh(S["S-219 purga"]) == pytest.approx(0.05 * _kgh(feed))
    assert _kgh(S["S-101 vapor caldera"]) == pytest.approx(0.95 * _kgh(feed))
    assert _kgh(mk) == pytest.approx(_perdidas_kgh(fs), abs=1e-6)
    for r in _residuos(S):
        assert abs(r) < 1e-6
    auto = B["DA-101"]._da_makeup_auto
    assert auto["activo"] and auto["M_kgh"] == pytest.approx(_kgh(mk))
    assert any("makeup por balance" in m for m in
               __import__("deaerator").solve_deaerators(fs))


@pytest.mark.parametrize("usuario,factor", [("E-102", 1.5), ("E-101", 1.5),
                                            ("E-107", 0.5)])
def test_cambio_de_carga_sin_recorrer_el_script(usuario, factor):
    """Cambiar la carga de un usuario: el ejemplo sigue igual (`ok`, o
    `warning` solo por el aviso heredado de #195), con makeup y
    alimentación nuevos y el balance de agua cerrado, sin re-correr
    tools/a4_lazo_lacteo.py.  Antes salía en `error` por desbalance."""
    def mutar(fs, S, B):
        bomba = next(s.src for s in fs.streams.values()
                     if s.dst == B[usuario].id and s.dst_port == "tube_in")
        feed = next(s for s in fs.streams.values() if s.dst == bomba)
        feed.mass_flow *= factor

    _, _, S0, _ = _resolver_lazo()
    fs, res, S, B = _resolver_lazo(mutar)
    assert not res.mass_balance_errors and not res.energy_balance_errors
    assert not res.unresolved_streams
    _solo_aviso_heredado(res)
    signo = 1 if factor > 1 else -1
    for n in ("S-211 makeup", "S-217 alimentación caldera",
              "S-101 vapor caldera", f"S-vapor {usuario}"):
        assert signo * (_kgh(S[n]) - _kgh(S0[n])) > 1e-3, n
    assert _kgh(S["S-211 makeup"]) == pytest.approx(_perdidas_kgh(fs),
                                                    abs=1e-6)
    for r in _residuos(S):
        assert abs(r) < 1e-6
    for blk in fs.blocks.values():   # masa por bloque
        ins = sum(s.mass_flow for s in fs.streams.values() if s.dst == blk.id)
        outs = sum(s.mass_flow for s in fs.streams.values()
                   if s.src == blk.id)
        if ins and outs:
            assert abs(ins - outs) < 1e-6 * max(ins, 1.0), blk.name


def test_makeup_fijado_por_el_usuario_se_respeta():
    """Con el makeup fijado, el desaireador vuelve a su modelo de siempre y
    el solver no lo sobreescribe."""
    def mutar(fs, S, B):
        S["S-211 makeup"].mass_flow = 40.0 * KGH
        S["S-211 makeup"].mass_flow_locked = True

    fs, res, S, B = _resolver_lazo(mutar)
    assert _kgh(S["S-211 makeup"]) == pytest.approx(40.0)
    assert B["DA-101"]._da_makeup_auto is None


def test_alimentacion_fijada_por_el_usuario_se_respeta():
    """Con la alimentación fijada en el valor que antes declaraba el
    ejemplo (PR #196), el makeup sigue saliendo del balance y todo cierra
    igual."""
    def mutar(fs, S, B):
        S["S-217 alimentación caldera"].mass_flow = 855.079603 * KGH
        S["S-217 alimentación caldera"].mass_flow_locked = True

    fs, res, S, B = _resolver_lazo(mutar)
    assert _kgh(S["S-217 alimentación caldera"]) == pytest.approx(855.079603)
    _solo_aviso_heredado(res)
    assert _kgh(S["S-211 makeup"]) == pytest.approx(223.976915, abs=1e-5)


def test_demanda_desconocida_no_toca_nada():
    """Si el BFW va a un producto final, la demanda no se conoce
    (``steam_demand`` = None) y el desaireador no calcula el makeup."""
    import steam_station as ss
    from flowsheet_model import Block, Flowsheet, Stream
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="DA", eq_type="Deaerator — tray",
                          S=1.0, da_pressure_bar=1.213)}
    w = {"water": 1.0}
    fs.streams = {
        2: Stream(id=2, name="bfw", src=1, dst=0, src_port="salida",
                  composition=dict(w), role="product"),
    }
    assert ss.steam_demand(fs, fs.streams[2]) is None


def test_inspector_muestra_makeup_y_alimentacion_calculados(lazo):
    """El inspector dice de dónde salen: makeup por balance en el
    desaireador y vapor pedido aguas abajo en la caldera."""
    import deaerator as da
    import inspector_evidence as ev
    fs, res, S, B = lazo
    mm = da.makeup_mode(B["DA-101"], fs)
    assert mm["modo"] == "balance"
    assert B["B-101"].id in mm["bloques"]
    assert da.feed_by_demand(B["B-101"], fs)
    met = {m["key"]: m for m in
           ev.deaerator_metrics(B["DA-101"], fs)["metrics"]}
    assert met["M"]["value"] == f"{_kgh(S['S-211 makeup']):,.1f}"
    assert "balance" in met["M"]["sub"]
    assert "Makeup:" in ev.deaerator_text(B["DA-101"], fs)
    met_b = {m["key"]: m for m in
             ev.boiler_blowdown_metrics(B["B-101"], fs)["metrics"]}
    assert met_b["vap"]["sub"] == "pedido aguas abajo"
    assert "por demanda de vapor" in ev.boiler_blowdown_text(B["B-101"], fs)


def test_inspector_makeup_fijado():
    import deaerator as da

    def mutar(fs, S, B):
        S["S-211 makeup"].mass_flow = 40.0 * KGH
        S["S-211 makeup"].mass_flow_locked = True

    fs, res, S, B = _resolver_lazo(mutar)
    assert da.makeup_mode(B["DA-101"], fs)["modo"] == "fijado"
    assert not da.feed_by_demand(B["B-101"], fs)

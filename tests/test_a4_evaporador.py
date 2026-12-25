"""A4 — evaporador con vapor de calefacción (puertos steam_in / cond_out).

Cubre:
  · con vapor conectado, el caudal de vapor es Q / Δh con Δh de IF97 puro
    (h del vapor del cabezal − h del líquido saturado), y Q es el mismo
    calor que el evaporador pide sin vapor;
  · balance de masa por lado (proceso y calefacción) y de energía del
    bloque (duty ≈ 0: el calor lo trae el vapor);
  · sin esos puertos el evaporador queda como antes (duty = Q, fuera de
    los HX de cuatro puertos, mismas salidas);
  · un ramal de cabezal pasivo que solo alimenta demandas toma la suma;
  · el inspector muestra el vapor y elige bien concentrado y vahos.
Ver docs/A4_LAZO_LACTEO.md.
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

KGH = 8760.0 / 1000.0          # kg/h → t/año
P_LP = 2.013                   # bar a
LECHE = {'lactose': 0.0488, 'milk_ash': 0.0073, 'milk_fat': 0.0004,
         'milk_protein': 0.0343, 'water': 0.9092}


def _tsat_C(p_bar):
    import steam_tables as stt
    return stt.saturation_temperature_K(p_bar / 10.0) - 273.15


def _evaporador(con_vapor, dos=False):
    """Alimentación → EV-1 (CF 1,6, 0,157 bar a) con vahos y concentrado a
    55 °C, como EV-101 de leche_gloria.  Con ``con_vapor``, vapor LP a
    T_sat + 5 K por steam_in y condensado saturado por cond_out.  Con
    ``dos``, el vapor llega por un divisor pasivo que también alimenta a
    un segundo evaporador igual."""
    from flowsheet_model import Block, Flowsheet, Stream
    fs = Flowsheet()
    n = 1

    def nid():
        nonlocal n
        n += 1
        return n

    def evap(name):
        b = Block(id=nid(), name=name, eq_type="Evaporator — vertical",
                  S=50.0, x=0, y=0, evaporator_active=True,
                  concentration_factor=1.6, P_op_bar=0.157)
        fs.blocks[b.id] = b
        return b

    def st(**kw):
        s = Stream(id=nid(), **kw)
        fs.streams[s.id] = s
        return s

    t_v, t_c = _tsat_C(P_LP) + 5.0, _tsat_C(P_LP)
    sp = None
    if con_vapor and dos:
        sp = Block(id=nid(), name="SP", eq_type="Splitter — flow divider",
                   S=1.0, x=0, y=0)
        fs.blocks[sp.id] = sp
        st(name="vapor LP", src=0, dst=sp.id, dst_port="alimentacion",
           composition={"water": 1.0}, main_component="water",
           temperature=t_v, temperature_locked=True, phase="vapor",
           phase_locked=True, pressure_bar=P_LP, pressure_locked=True)
    for k, name in enumerate(("EV-1", "EV-2") if dos else ("EV-1",)):
        ev = evap(name)
        st(name=f"alim {name}", src=0, dst=ev.id, dst_port="alimentacion",
           composition=dict(LECHE), composition_locked=True,
           main_component="water", mass_flow=918.628 * KGH,
           mass_flow_locked=True, temperature=40.0, temperature_locked=True,
           phase="liquid", phase_locked=True, role="feed",
           pressure_bar=1.013, pressure_locked=True)
        st(name=f"vahos {name}", src=ev.id, src_port="venteo", dst=0,
           composition={"water": 1.0}, temperature=55.0,
           temperature_locked=True, phase="vapor", phase_locked=True,
           pressure_bar=0.157, pressure_locked=True, role="waste")
        st(name=f"conc {name}", src=ev.id, src_port="producto", dst=0,
           temperature=55.0, temperature_locked=True, phase="liquid",
           phase_locked=True, pressure_bar=0.157, pressure_locked=True,
           role="product")
        if not con_vapor:
            continue
        vap = dict(name=f"vapor {name}", dst=ev.id, dst_port="steam_in",
                   composition={"water": 1.0}, main_component="water",
                   temperature=t_v, temperature_locked=True, phase="vapor",
                   phase_locked=True, pressure_bar=P_LP,
                   pressure_locked=True, role="utility")
        if sp is not None:
            vap.update(src=sp.id, src_port=f"producto_{k + 1}")
        else:
            vap.update(src=0)
        st(**vap)
        st(name=f"cond {name}", src=ev.id, src_port="cond_out", dst=0,
           composition={"water": 1.0}, main_component="water",
           temperature=t_c, temperature_locked=True, phase="liquid",
           phase_locked=True, pressure_bar=P_LP, role="utility")
    fs._next_id = nid() + 1
    return fs


def _resolver(fs):
    import flowsheet_solver as fsv
    res = fsv.solve(fs)
    S = {s.name: s for s in fs.streams.values()}
    B = {b.name: b for b in fs.blocks.values()}
    return res, S, B


def _q_proceso(S, name="EV-1"):
    from stream_enthalpy import stream_enthalpy_kW
    return (stream_enthalpy_kW(S[f"vahos {name}"])
            + stream_enthalpy_kW(S[f"conc {name}"])
            - stream_enthalpy_kW(S[f"alim {name}"]))


def test_puertos_del_evaporador():
    """Los puertos de sólidos quedan como estaban; se suman steam_in y
    cond_out, clasificados como servicio."""
    import equipment_ports as ep
    ports = ep.get_ports("Evaporator — vertical")
    for k, v in ep.SOLIDS_PORTS.items():
        assert ports[k] == v
    assert ports["steam_in"][0] == "left"
    assert ports["cond_out"][0] == "right"
    assert ep.get_port_kind("Evaporator — vertical", "steam_in") == "utility_in"
    assert ep.get_port_kind("Evaporator — vertical", "cond_out") == "utility_out"
    # Los demás equipos de sólidos no cambian.
    for eq in ("Filter — belt", "Dryer — drum", "Crystallizer"):
        assert ep.get_ports(eq) == ep.SOLIDS_PORTS


def test_vapor_es_q_sobre_delta_h_if97():
    import steam_tables as stt
    res, S, B = _resolver(_evaporador(con_vapor=True))
    assert res.overall_status in ("ok", "warning")
    assert not res.mass_balance_errors and not res.energy_balance_errors
    q = _q_proceso(S)
    assert q == pytest.approx(241.87, abs=0.05)     # EV-101 de leche_gloria
    # Exacto con la Δh del solver (la misma función de entalpía que
    # size_declared_hx_utilities usa para E-101 y los demás usuarios).
    import evaporator_steam as evs
    st = evs.steam_state(B["EV-1"], _ultimo_fs[0])
    m_kgh = S["vapor EV-1"].mass_flow / KGH
    assert m_kgh == pytest.approx(q / st["dh_kJ_kg"] * 3600.0, rel=1e-9)
    # Contra IF97 puro: h del vapor a T_sat + 5 K menos hf.  La diferencia
    # (0,7 kJ/kg, 0,03 %) viene casi toda (0,5 kJ/kg) de la h del
    # condensado, que el solver toma del modelo de Cp del líquido (A2.3
    # pendiente), no de IF97.
    p_mpa = P_LP / 10.0
    h_v = stt.properties_pT(p_mpa, _tsat_C(P_LP) + 5.0 + 273.15)["h_kJ_kg"]
    h_l = stt.saturation_properties(p_mpa)["hf_kJ_kg"]
    assert st["dh_kJ_kg"] == pytest.approx(h_v - h_l, rel=5e-4)
    assert m_kgh == pytest.approx(q / (h_v - h_l) * 3600.0, rel=5e-4)


def test_balance_de_masa_y_energia_con_vapor():
    from stream_enthalpy import stream_enthalpy_kW
    res, S, B = _resolver(_evaporador(con_vapor=True))
    # Proceso: alimentación = vahos + concentrado; calefacción: vapor = cond.
    assert (S["vahos EV-1"].mass_flow + S["conc EV-1"].mass_flow
            == pytest.approx(S["alim EV-1"].mass_flow, rel=1e-12))
    assert S["cond EV-1"].mass_flow == pytest.approx(
        S["vapor EV-1"].mass_flow, rel=1e-12)
    # Energía: el vapor trae todo el calor; el bloque no tiene duty propio.
    h_in = stream_enthalpy_kW(S["alim EV-1"]) + stream_enthalpy_kW(S["vapor EV-1"])
    h_out = (stream_enthalpy_kW(S["vahos EV-1"]) + stream_enthalpy_kW(S["conc EV-1"])
             + stream_enthalpy_kW(S["cond EV-1"]))
    assert h_out - h_in == pytest.approx(0.0, abs=1e-6)
    assert abs(float(B["EV-1"].duty)) < 1e-6
    import evaporator_steam as evs
    st = evs.steam_state(B["EV-1"], _ultimo_fs[0])
    assert st["Q_kW"] == pytest.approx(_q_proceso(S), rel=1e-9)
    assert st["economia"] == pytest.approx(
        S["vahos EV-1"].mass_flow / S["vapor EV-1"].mass_flow, rel=1e-12)


_ultimo_fs = []


@pytest.fixture(autouse=True)
def _guarda_fs(monkeypatch):
    """Deja a mano el último flowsheet resuelto (para steam_state)."""
    import flowsheet_solver as fsv
    real = fsv.solve

    def solve(fs, *a, **kw):
        _ultimo_fs[:] = [fs]
        return real(fs, *a, **kw)
    monkeypatch.setattr(fsv, "solve", solve)
    yield


def test_sin_vapor_igual_que_antes():
    """Sin steam_in / cond_out el evaporador no entra a los HX de cuatro
    puertos y el calor queda como duty del bloque, igual al Q que con vapor
    trae el vapor; el lado de proceso sale idéntico."""
    import flowsheet_solver as fsv
    fs0 = _evaporador(con_vapor=False)
    res0, S0, B0 = _resolver(fs0)
    assert B0["EV-1"].id not in fsv._four_port_hx_ids(fs0)
    q0 = float(B0["EV-1"].duty)
    assert q0 == pytest.approx(_q_proceso(S0), abs=1e-6)
    fs1 = _evaporador(con_vapor=True)
    res1, S1, B1 = _resolver(fs1)
    assert B1["EV-1"].id in fsv._four_port_hx_ids(fs1)
    for n in ("vahos EV-1", "conc EV-1"):
        assert S1[n].mass_flow == S0[n].mass_flow
        assert S1[n].temperature == S0[n].temperature
        assert S1[n].composition == S0[n].composition
    assert _q_proceso(S1) == pytest.approx(q0, rel=1e-12)


def test_ramal_pasivo_toma_la_suma_de_las_demandas():
    res, S, B = _resolver(_evaporador(con_vapor=True, dos=True))
    assert not res.mass_balance_errors
    v1, v2 = S["vapor EV-1"].mass_flow, S["vapor EV-2"].mass_flow
    assert v1 > 0 and v1 == pytest.approx(v2, rel=1e-9)
    assert S["vapor LP"].mass_flow == pytest.approx(v1 + v2, rel=1e-12)


def test_inspector_muestra_el_vapor():
    import inspector_evidence as ie
    res, S, B = _resolver(_evaporador(con_vapor=True))
    fs = _ultimo_fs[0]
    m = ie.evaporator_metrics(B["EV-1"], fs)
    keys = {x["key"]: x for x in m["metrics"]}
    assert keys["conc"]["value"] == f"{S['conc EV-1'].mass_flow:,.0f}"
    assert keys["evap"]["value"] == f"{S['vahos EV-1'].mass_flow:,.0f}"
    assert keys["vapor"]["value"] == f"{S['vapor EV-1'].mass_flow / KGH:,.1f}"
    assert "economia" in keys and "Q" in keys
    txt = ie.evaporator_text(B["EV-1"], fs)
    assert "Vapor:" in txt and "IF97" in txt


def test_inspector_dos_efectos_sin_vapor():
    """leche_gloria: el concentrado de EV-101 va a EV-102; el inspector
    tomaba los vahos como concentrado (miraba el puerto del equipo
    siguiente).  Ahora elige por el puerto del evaporador."""
    import examples_registry as reg
    import inspector_evidence as ie
    import flowsheet_solver as fsv
    fs = reg.load_example("leche_gloria")
    fsv.solve(fs)
    b = next(x for x in fs.blocks.values() if x.name == "EV-101")
    S = {s.name: s for s in fs.streams.values()}
    m = {x["key"]: x for x in ie.evaporator_metrics(b, fs)["metrics"]}
    assert m["conc"]["value"] == f"{S['S-mid'].mass_flow:,.0f}"
    assert m["evap"]["value"] == f"{S['S-vap-1-a-condensacion'].mass_flow:,.0f}"
    assert "vapor" not in m                     # sin vapor conectado


def test_lazo_lacteo_evaporadores_con_vapor_lp():
    """En lazo_vapor_lacteo cada efecto recibe vapor LP = Q/Δh, con su
    trampa y su mirilla aguas abajo hacia el receptor V-202."""
    import examples_registry as reg
    import evaporator_steam as evs
    import flowsheet_solver as fsv
    fs = reg.load_example("lazo_vapor_lacteo")
    res = fsv.solve(fs)
    # `warning` solo por el aviso de fase que hereda de leche_gloria con las
    # M reales de los sólidos (PR #195); ver tests/test_a4_lazo_lacteo.py.
    assert not res.mass_balance_errors and not res.energy_balance_errors
    assert [w for w in res.consistency_warnings
            if not w.startswith("[phase] S-concentrado intermedio:")] == []
    by_id = {b.id: b for b in fs.blocks.values()}
    for n, q_ref in (("EV-101", 241.87), ("EV-102", 164.80)):
        b = next(x for x in fs.blocks.values() if x.name == n)
        st = evs.steam_state(b, fs)
        assert st["Q_kW"] == pytest.approx(q_ref, abs=0.1)
        assert st["m_steam_kg_h"] == pytest.approx(
            st["Q_kW"] / st["dh_kJ_kg"] * 3600.0, rel=1e-9)
        trampa = by_id[st["cond"].dst]
        assert trampa.eq_type == "Steam trap"
        desc = next(s for s in fs.streams.values() if s.src == trampa.id)
        fg = by_id[desc.dst]
        assert fg.eq_type == "Sight glass — flow"
        sal = next(s for s in fs.streams.values() if s.src == fg.id)
        assert by_id[sal.dst].name == "V-202"

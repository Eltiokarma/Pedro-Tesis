"""A6.2 — validador del lazo de vapor (steam_loop_audit).

Cada advertencia tiene un flowsheet sintético que la dispara y su versión
corregida que no.  Los flowsheets se resuelven con el solver y la
advertencia se lee del auditor unificado (categoría ``steam_safety``), que
es por donde llega a la interfaz.  Los criterios son topológicos: los
nombres de los bloques no importan (un test los cambia y exige lo mismo).

Clasificación (docs/VERIFICACION_SOLVER_TRANSITORIO.md): son casos de
prueba con números elegidos; los umbrales son reglas de diseño citadas en
docs/A6_PSV_AREA_API520.md § A6.2, no resultados publicados.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import examples_registry
import flowsheet_solver as fsv
import steam_loop_audit as sla
import steam_trap as tr
from flowsheet_model import Block, Flowsheet, Stream

KGH = tr.KGH_TO_TMA
W = {"water": 1.0}
SPLIT = "Splitter — flow divider"


def _src(sid, dst, port, P, phase="vapor", vf=0.0, T=None, m_kgh=1000.0):
    return Stream(id=sid, name=f"S{sid}", src=0, dst=dst, dst_port=port,
                  mass_flow=m_kgh * KGH, mass_flow_locked=True,
                  temperature=tr.saturation_T_C(P) if T is None else T,
                  temperature_locked=True, pressure_bar=P,
                  pressure_locked=True, pressure_lock_origin="user",
                  phase=phase, phase_locked=True,
                  vapor_fraction=vf, composition=dict(W),
                  composition_locked=True, main_component="water")


def _st(sid, src, dst, sport="", dport="", m_kgh=None):
    """Corriente interna; m_kgh fija el caudal de un ramal de divisor
    (0 para el ramal de una PSV cerrada, como en el lazo lácteo)."""
    s = Stream(id=sid, name=f"S{sid}", src=src, dst=dst, src_port=sport,
               dst_port=dport, composition=dict(W), main_component="water")
    if m_kgh is not None:
        s.mass_flow, s.mass_flow_locked = m_kgh * KGH, True
    return s


def _codes(fs):
    res = fsv.solve(fs)
    return {(f.data.get("code"), f.target_name)
            for f in res.audit_report.findings
            if f.category == "steam_safety"}, res


# ── 1. PRV sin PSV en su lado de baja ────────────────────────────────
def _prv(psv="divisor"):
    """Vapor 10 bar a → PRV (4 bar a) → divisor → usuario (extremo
    abierto).  psv: «divisor» (PSV en el cabezal de baja), «tras_valvula»
    (PSV detrás de una válvula de control: protege otro nivel) o None."""
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="PCV-1", eq_type=sla.PRV_EQ, S=1.0,
                          prv_set_pressure_bar=4.0),
                 2: Block(id=2, name="SP-1", eq_type=SPLIT, S=1.0)}
    fs.streams = {10: _src(10, 1, "entrada", 10.0),
                  11: _st(11, 1, 2, "salida", "alimentacion"),
                  12: _st(12, 2, 0, "producto_1")}
    if psv == "divisor":
        fs.blocks[3] = Block(id=3, name="PSV-1", eq_type=sla.PSV_EQ, S=1.0,
                             psv_set_pressure_bar=6.0)
        fs.streams[13] = _st(13, 2, 3, "producto_2", "entrada", m_kgh=0.0)
        fs.streams[14] = _st(14, 3, 0, "venteo")
    elif psv == "tras_valvula":
        fs.blocks[4] = Block(id=4, name="CV-1", eq_type="Valve — control globe",
                             S=1.0)
        fs.blocks[3] = Block(id=3, name="PSV-1", eq_type=sla.PSV_EQ, S=1.0,
                             psv_set_pressure_bar=3.0)
        fs.streams[13] = _st(13, 2, 4, "producto_2", "entrada", m_kgh=0.0)
        fs.streams[15] = _st(15, 4, 3, "salida", "entrada")
        fs.streams[14] = _st(14, 3, 0, "venteo")
    return fs


def test_prv_sin_psv_dispara_y_con_psv_en_el_cabezal_no():
    codes, res = _codes(_prv(psv=None))
    assert ("prv_sin_psv", "PCV-1") in codes
    assert res.overall_status == "warning"
    assert res.block_status[1] == "warning"
    msg = next(w for w in res.consistency_warnings if "PCV-1" in w)
    assert msg.startswith("[steam_safety]") and "10.00 bar a" in msg
    codes, res = _codes(_prv(psv="divisor"))
    assert not codes
    assert res.overall_status == "ok"


def test_psv_detras_de_otra_valvula_no_protege_el_lado_de_baja():
    """La regla de A3.4 aceptaba cualquier PSV aguas abajo; desde A6.2 la
    PSV tiene que estar en el mismo nivel de presión que la salida."""
    codes, _ = _codes(_prv(psv="tras_valvula"))
    assert ("prv_sin_psv", "PCV-1") in codes


def test_el_criterio_es_topologico_no_por_nombre():
    fs = _prv(psv=None)
    fs.blocks[1].name = "cualquier cosa"
    fs.blocks[2].name = "PSV-trampa"      # el nombre no la vuelve PSV
    codes, _ = _codes(fs)
    assert ("prv_sin_psv", "cualquier cosa") in codes


# ── 2a. Condensado en la línea de vapor sin trampa ───────────────────
def _humedo(trampa):
    """Vapor húmedo (x = 0,95) de 10 bar a → cabezal (divisor) → dos
    ramales.  Corregido: pierna de drenaje con trampa antes del cabezal
    (el puerto «vapor» de la trampa sigue al cabezal)."""
    fs = Flowsheet()
    fs.blocks = {2: Block(id=2, name="SP-1", eq_type=SPLIT, S=1.0)}
    fs.streams = {12: _st(12, 2, 0, "producto_1"),
                  13: _st(13, 2, 0, "producto_2", m_kgh=300.0)}
    feed = _src(10, 2, "alimentacion", 10.0, phase="two_phase", vf=0.95)
    if trampa:
        fs.blocks[1] = Block(id=1, name="ST-1", eq_type=tr.TRAP_EQ_TYPE,
                             S=1.0, trap_type="flotador",
                             trap_back_pressure_bar=1.013)
        feed.dst, feed.dst_port = 1, "entrada"
        fs.streams[11] = _st(11, 1, 2, "vapor", "alimentacion")
        fs.streams[14] = _st(14, 1, 0, "descarga")
    fs.streams[10] = feed
    return fs


def test_vapor_humedo_en_cabezal_dispara_y_con_pierna_de_drenaje_no():
    codes, res = _codes(_humedo(trampa=False))
    assert ("vapor_humedo", "SP-1") in codes
    assert res.overall_status == "warning"
    fs = _humedo(trampa=True)
    codes, res = _codes(fs)
    assert not codes and res.overall_status == "ok"
    assert fs.streams[11].phase == "vapor"          # el cabezal recibe seco


def test_descarga_bifasica_de_trampa_no_es_linea_de_vapor():
    """El retorno de condensado es bifásico por diseño (revaporizado): un
    divisor en esa línea no dispara."""
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="ST-1", eq_type=tr.TRAP_EQ_TYPE, S=1.0,
                          trap_type="flotador", trap_back_pressure_bar=1.013),
                 2: Block(id=2, name="SP-1", eq_type=SPLIT, S=1.0)}
    fs.streams = {10: _src(10, 1, "entrada", 10.0, phase="liquid"),
                  11: _st(11, 1, 2, "descarga", "alimentacion"),
                  12: _st(12, 2, 0, "producto_1"),
                  13: _st(13, 2, 0, "producto_2", m_kgh=300.0)}
    codes, _ = _codes(fs)
    assert fs.streams[11].phase == "two_phase"
    assert not codes


# ── 2b. Usuario de vapor sin trampa ──────────────────────────────────
def _usuario(trampa):
    """Usuario (estado ya resuelto: vapor saturado de 4 bar a que sale
    condensado saturado) cuyo condensado va a un tanque flash atmosférico
    venteado.  Se audita el estado, sin resolver el intercambiador."""
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="E-1", eq_type="Heat exch. — flat plate",
                          S=1.0),
                 3: Block(id=3, name="V-1", eq_type=sla.FLASH_EQ, S=1.0,
                          flash_tank_pressure_bar=1.013)}
    vap = _src(10, 1, "shell_in", 4.0)
    cond = _src(11, 3, "entrada", 4.0, phase="liquid")
    cond.src, cond.src_port = 1, "shell_out"
    fs.streams = {10: vap, 11: cond,
                  12: _st(12, 3, 0, "vapor"), 13: _st(13, 3, 0, "liquido")}
    if trampa:
        fs.blocks[2] = Block(id=2, name="ST-1", eq_type=tr.TRAP_EQ_TYPE,
                             S=1.0, trap_type="flotador",
                             trap_back_pressure_bar=1.013)
        cond.dst, cond.dst_port = 2, "entrada"
        fs.streams[14] = _st(14, 2, 3, "descarga", "entrada")
    return fs


def test_usuario_sin_trampa_dispara_y_con_trampa_no():
    w = sla.audit_steam_loop(_usuario(trampa=False))
    assert [x["code"] for x in w] == ["usuario_sin_trampa"]
    assert w[0]["block"] == "E-1" and "V-1" in w[0]["message"]
    assert sla.audit_steam_loop(_usuario(trampa=True)) == []


def test_condensado_a_bomba_no_es_usuario_sin_trampa():
    """Un condensador que entrega a la bomba de extracción (Rankine) no
    descarga al sistema de condensado: no dispara."""
    fs = _usuario(trampa=False)
    fs.blocks[3] = Block(id=3, name="P-1", eq_type="Pump — centrifugal", S=1.0)
    fs.streams[11].dst_port = "succion"
    del fs.streams[12]
    fs.streams[13].src_port = "descarga"
    assert sla.audit_steam_loop(fs) == []


# ── 3. Tanque flash sin venteo ni PSV ────────────────────────────────
def _flash(Pt=3.0, alivio=None):
    """Condensado saturado de 10 bar a → tanque flash a Pt.  alivio: None
    (el vapor sale a un extremo abierto), «psv» (divisor con PSV en el
    vapor) o «sin_vapor» (salida de vapor sin conectar)."""
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="V-1", eq_type=sla.FLASH_EQ, S=1.0,
                          flash_tank_pressure_bar=Pt)}
    fs.streams = {10: _src(10, 1, "entrada", 10.0, phase="liquid"),
                  12: _st(12, 1, 0, "liquido")}
    if alivio == "psv":
        fs.blocks[2] = Block(id=2, name="SP-1", eq_type=SPLIT, S=1.0)
        fs.blocks[3] = Block(id=3, name="PSV-1", eq_type=sla.PSV_EQ, S=1.0,
                             psv_set_pressure_bar=Pt + 2.0)
        fs.streams[11] = _st(11, 1, 2, "vapor", "alimentacion")
        fs.streams[13] = _st(13, 2, 0, "producto_1")
        fs.streams[14] = _st(14, 2, 3, "producto_2", "entrada", m_kgh=0.0)
        fs.streams[15] = _st(15, 3, 0, "venteo")
    elif alivio != "sin_vapor":
        fs.streams[11] = _st(11, 1, 0, "vapor")
    return fs


def test_flash_a_presion_sin_psv_dispara_y_con_psv_no():
    codes, res = _codes(_flash(Pt=3.0))
    assert ("flash_sin_alivio", "V-1") in codes
    assert res.overall_status == "warning"
    codes, _ = _codes(_flash(Pt=3.0, alivio="psv"))
    assert not codes


def test_receptor_atmosferico_venteado_no_dispara_y_sin_vapor_si():
    codes, res = _codes(_flash(Pt=1.013))
    assert not codes and res.overall_status == "ok"
    w = sla.check_flash_relief(_flash(Pt=1.013, alivio="sin_vapor"))
    assert [x["code"] for x in w] == ["flash_sin_alivio"]
    assert "sin salida de vapor" in w[0]["message"]


# ── 4. Contrapresión excesiva en la descarga de la trampa ────────────
def _trampa_a_tanque(P1, Pt, p_back, tipo):
    """Condensado saturado a P1 → trampa → mirilla → tanque flash a Pt,
    con PSV en el vapor del tanque."""
    fs = Flowsheet()
    fs.blocks = {1: Block(id=1, name="ST-1", eq_type=tr.TRAP_EQ_TYPE, S=1.0,
                          trap_type=tipo, trap_back_pressure_bar=p_back),
                 2: Block(id=2, name="FG-1", eq_type="Sight glass — flow",
                          S=1.0),
                 3: Block(id=3, name="V-1", eq_type=sla.FLASH_EQ, S=1.0,
                          flash_tank_pressure_bar=Pt),
                 4: Block(id=4, name="PSV-1", eq_type=sla.PSV_EQ, S=1.0,
                          psv_set_pressure_bar=Pt + 2.0),
                 5: Block(id=5, name="SP-1", eq_type=SPLIT, S=1.0)}
    fs.streams = {10: _src(10, 1, "entrada", P1, phase="liquid"),
                  11: _st(11, 1, 2, "descarga", "entrada"),
                  12: _st(12, 2, 3, "salida", "entrada"),
                  13: _st(13, 3, 5, "vapor", "alimentacion"),
                  16: _st(16, 5, 0, "producto_1"),
                  17: _st(17, 5, 4, "producto_2", "entrada", m_kgh=0.0),
                  14: _st(14, 4, 0, "venteo"),
                  15: _st(15, 3, 0, "liquido")}
    return fs


def test_termodinamica_sobre_80_por_ciento_dispara_y_corregida_no():
    # 2,0 → 1,8 bar a: 90 % de P1 > 80 %
    codes, res = _codes(_trampa_a_tanque(2.0, 1.8, 1.8, "termodinamica"))
    assert ("contrapresion", "ST-1") in codes
    f = next(f for f in res.audit_report.findings
             if f.data.get("code") == "contrapresion")
    assert f.data["limite"] == pytest.approx(1.6)
    codes, res = _codes(_trampa_a_tanque(2.0, 1.5, 1.5, "termodinamica"))
    assert not codes and res.overall_status == "ok"


def test_flotador_sin_presion_diferencial_dispara():
    codes, _ = _codes(_trampa_a_tanque(2.0, 1.95, 1.95, "flotador"))
    assert ("contrapresion", "ST-1") in codes
    codes, _ = _codes(_trampa_a_tanque(2.0, 1.8, 1.8, "flotador"))
    assert not codes


def test_contrapresion_declarada_menor_que_la_del_retorno_dispara():
    """La trampa se calculó a 1,013 bar a pero el tanque está a 3 bar a."""
    w = sla.check_back_pressure(_trampa_a_tanque(10.0, 3.0, 1.013,
                                                 "flotador"))
    assert [x["code"] for x in w] == ["contrapresion"]
    assert "trap_back_pressure_bar = 3.00" in w[0]["message"]
    assert sla.check_back_pressure(
        _trampa_a_tanque(10.0, 3.0, 3.0, "flotador")) == []


# ── Lazo lácteo ──────────────────────────────────────────────────────
def test_lazo_lacteo_sale_limpio_y_sin_psv_del_mp_dispara():
    fs = examples_registry.load_example("lazo_vapor_lacteo")
    codes, res = _codes(fs)
    assert not codes and res.overall_status == "ok"
    fs = examples_registry.load_example("lazo_vapor_lacteo")
    psv = next(b.id for b in fs.blocks.values() if b.name == "PSV-102")
    for sid in [s.id for s in fs.streams.values()
                if psv in (s.src, s.dst)]:
        del fs.streams[sid]
    del fs.blocks[psv]
    codes, res = _codes(fs)
    assert codes == {("prv_sin_psv", "PRV-101")}


# ── Informe del solver ───────────────────────────────────────────────
def test_informe_tarjeta_propia_y_contador():
    import solver_report as sr
    _codes_, res = _codes(_prv(psv=None))
    rep = sr.build_report(res, [])
    secs = {s["title"]: s for s in rep["sections"]}
    assert "Seguridad del lazo de vapor" in secs
    rows = secs["Seguridad del lazo de vapor"]["rows"]
    assert len(rows) == 1 and rows[0].startswith("PCV-1: PRV sin PSV")
    assert "Advertencias de consistencia" not in secs
    assert "Advertencias de energía" not in secs
    mt = {label: val for label, val, _ in rep["metrics"]}
    assert mt["Advertencias"] == "1"

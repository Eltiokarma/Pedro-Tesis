"""D17: una válvula es isentálpica y no consume ningún servicio (CAL-03)."""
import json
from pathlib import Path

import pytest

import examples_registry as er
import flowsheet_export as fx
import flowsheet_solver as fsv
import stream_enthalpy as se

CLAVES = sorted(
    p.stem for p in (Path(er.__file__).parent / "data" / "examples").glob("*.json")
    if "blocks" in json.loads(p.read_text(encoding="utf-8")))


def _resuelve(clave, cambio=None):
    fs = er.load_example(clave)
    corr = {s.name: s for s in fs.streams.values()}
    blk = {b.name: b for b in fs.blocks.values()}
    if cambio:
        cambio(corr, blk)
    return fs, fsv.solve(fs), corr, blk


def _cobrados(fs):
    return {fila[0] for fila in fx.compute_utilities_from_duties(fs)[1]}


def _delta_h(fs, b):
    def h(extremo):
        return sum(se.stream_enthalpy_kW(s) for s in fs.streams.values()
                   if getattr(s, extremo) == b.id and s.mass_flow > 0)
    return h("src") - h("dst"), h("dst")


def test_barrido_todas_las_valvulas_de_los_ejemplos():
    assert len(CLAVES) >= 66
    vistas, fallas = 0, []
    for clave in CLAVES:
        fs = er.load_example(clave)
        valvulas = [b for b in fs.blocks.values()
                    if b.eq_type.startswith("Valve")]
        if not valvulas:
            continue
        fsv.solve(fs)
        cobrados = _cobrados(fs)
        for b in valvulas:
            vistas += 1
            dh, h_in = _delta_h(fs, b)
            if (b.duty != 0 or b.name in cobrados
                    or abs(dh) > 1e-6 * max(1.0, abs(h_in))):
                fallas.append((clave, b.name, b.duty, dh, b.name in cobrados))
    assert vistas >= 38
    assert not fallas, fallas


@pytest.mark.parametrize("clave,entrada,salida,T", [
    ("hda_full", "S-liq", "S-liq-out", 42.040),
    ("industrial", "S-purge", "S-purge-FG", 34.523),
    ("chloralkali_hcl", "S-Cl2-rxn", "S-Cl2-rxn-lp", 84.286),
])
def test_la_corriente_se_enfria_al_expandirse(clave, entrada, salida, T):
    _, _, s, _ = _resuelve(clave)
    assert s[salida].temperature == pytest.approx(T, abs=0.01)
    assert s[salida].temperature < s[entrada].temperature


def test_vapor_de_hda_full_es_el_de_equilibrio_a_la_salida():
    """El título declarado sale del modelo de fases del repo a la T y P de
    SALIDA; el 0,051 anterior era el de la entrada, copiado."""
    _, _, s, _ = _resuelve("hda_full")
    o = s["S-liq-out"]
    fase, x = fsv._infer_phase_from_TP(
        o.composition, o.temperature + 273.15, o.pressure_bar)
    assert fase == "two_phase"
    assert o.vapor_fraction == pytest.approx(x, abs=5e-4)


def test_gas_sweet_pasa_la_carga_al_regenerador_y_avisa():
    _, r, s, b = _resuelve("gas_sweet")
    # 12 293,2 kW de antes + los 5 179,4 kW que ponía la válvula.
    assert b["T-102"].duty == pytest.approx(12293.16 + 5179.35, abs=0.1)
    # La T no se inventa: es la de entrada, y el aviso dice por qué.
    assert s["S-rich-hot-out"].temperature == pytest.approx(88.0, abs=1e-3)
    aviso = [w for w in r.awareness_warnings
             if w.startswith("[W-VALVULA] VLV-102")]
    assert len(aviso) == 1 and "amina" in aviso[0]


def test_una_T_fijada_en_la_salida_no_se_cierra_con_calor():
    """La causa en el solver: con la T fijada inventaba el duty."""
    def fija(s, _b):
        s["S-purge-FG"].temperature = 40.0
        s["S-purge-FG"].temperature_locked = True
    fs, r, s, b = _resuelve("industrial", fija)
    assert s["S-purge-FG"].temperature == 40.0      # se respeta el dato
    assert b["PCV-203"].duty == 0.0
    assert "PCV-203" not in _cobrados(fs)
    assert any("PCV-203" in w and "T declarada" in w for w in r.energy_warnings)
    assert any(w.startswith("[W-VALVULA] PCV-203") and "no conserva" in w
               for w in r.awareness_warnings)


def test_un_duty_fijado_en_una_valvula_no_se_cobra_y_se_avisa():
    def fija(_s, b):
        b["PCV-203"].duty, b["PCV-203"].duty_locked = 5.0, True
    fs, r, _, _ = _resuelve("industrial", fija)
    assert "PCV-203" not in _cobrados(fs)
    assert any(w.startswith("[W-VALVULA] PCV-203: duty fijado")
               for w in r.awareness_warnings)

"""D19.2: todo calor externo se cobra o se avisa ([W-CALOR])."""
import pytest

import equipment_ports as ep
import examples_registry as er
import flowsheet_export as fx
import flowsheet_solver as fsv
import heat_charging as hc
from stream_enthalpy import stream_enthalpy_kW
from valve_energy import is_valve

CLAVES = [e["clave"] for e in er.list_examples()]
_CACHE = {}


def _resuelto(clave):
    if clave not in _CACHE:
        fs = er.load_example(clave)
        r = fsv.solve(fs)
        filas = {f[0]: f for f in fx.compute_utilities_from_duties(fs)[1]}
        _CACHE[clave] = (fs, {b.name: b for b in fs.blocks.values()}, filas,
                         [w for w in r.awareness_warnings
                          if w.startswith("[W-CALOR]")])
    return _CACHE[clave]


@pytest.mark.parametrize("clave,bloque,q_kW,servicio", [
    ("cdu", "T-101", -1106.8, "cooling_water"),
    ("haber_rec", "V-101", -255.2, "cooling_water"),
    ("talara", "T-101", -5235.6, "cooling_water"),
    ("talara", "T-201", -193.2, "cooling_water"),
    ("hda_full", "T-101", 36.3, "steam_LP"),
    ("methanol", "V-101", 13.6, "steam_LP"),
    ("sidedraw", "T-101", 2600.0, "steam_LP"),
])
def test_el_calor_declarado_se_cobra_segun_el_duty(clave, bloque, q_kW, servicio):
    _, blk, filas, avisos = _resuelto(clave)
    assert blk[bloque].duty == pytest.approx(q_kW, abs=0.1)
    assert filas[bloque][1] == servicio
    assert filas[bloque][3] == pytest.approx(
        ep.utility_consumption(servicio, blk[bloque].duty))
    assert any(f"{bloque}:" in w and "falta su costo" in w for w in avisos)


@pytest.mark.parametrize("clave,col,q_kW,servicio", [
    ("distillation", "T-101", 118.66, "cooling_water"),
    ("hda", "T-101", 103.26, "cooling_water"),
    ("hda_full", "T-102", 1571.14, "cooling_water"),
    ("industrial", "T-201", 125.66, "cooling_water"),
    ("acetic", "T-101", 10.31, "cooling_water"),
    ("ethylene_crk", "T-101", 8.53, "refrigeration"),
])
def test_el_condensador_de_columna_se_cobra(clave, col, q_kW, servicio):
    fs, blk, filas, avisos = _resuelto(clave)
    fila = filas[f"{col} (condensador)"]
    assert fila[1] == servicio
    assert fila[3] == pytest.approx(
        ep.utility_consumption(servicio, q_kW), rel=1e-3)
    # Primera ley de la columna: rehervidor − condensador = ΔH.
    b = blk[col]
    h = {e: sum(stream_enthalpy_kW(s) for s in fs.streams.values()
                if getattr(s, e) == b.id) for e in ("src", "dst")}
    assert b.duty - q_kW == pytest.approx(h["src"] - h["dst"], abs=0.02)
    assert any(f"{col}: su condensador" in w for w in avisos)


def test_columna_sin_reflujo_no_cobra_condensador():
    _, blk, filas, _ = _resuelto("ethanol")
    assert blk["T-101"].column_active
    assert "T-101 (condensador)" not in filas


def test_barrido_ningun_calor_queda_sin_cobrar_ni_avisar():
    mudos = []
    for clave in CLAVES:
        fs, _, filas, avisos = _resuelto(clave)
        extras = " ".join(str(x.get("complementa_duties", ""))
                          for x in fs.opex_extras or [])
        for b in fs.blocks.values():
            if (abs(b.duty) < hc.TOL_KW or is_valve(b) or b.name in filas
                    or b.heat_source_locked      # «sin servicio», a propósito
                    or fsv.is_cross_exchange(fs, b) or b.name in extras):
                continue
            if not any(w.startswith(f"[W-CALOR] {b.name}:") for w in avisos):
                mudos.append((clave, b.name, b.duty))
    assert not mudos, mudos


@pytest.mark.parametrize("clave,bloque", [
    ("hda_full", "V-101"), ("industrial", "V-201"), ("hno3", "V-201"),
    ("rxn_flash_col", "V-101"), ("quimpac", "V-201")])
def test_un_separador_isotermo_avisa_y_no_cobra(clave, bloque):
    _, _, filas, avisos = _resuelto(clave)
    assert bloque not in filas
    assert any(f"{bloque}:" in w and "misma temperatura" in w for w in avisos)


def test_el_absorbedor_de_gas_sweet_dice_que_falta_el_calor_de_absorcion():
    _, blk, filas, avisos = _resuelto("gas_sweet")
    assert blk["T-101"].duty == pytest.approx(3584.0, abs=0.5)
    assert "T-101" not in filas
    assert any("T-101:" in w and "absorber" in w for w in avisos)


def test_dist_eth_az_no_cobra_dos_veces_su_rehervidor():
    _, _, filas, avisos = _resuelto("dist_eth_az")
    assert "T-101" not in filas          # lo paga su fila de opex_extras
    assert not any("T-101:" in w for w in avisos)


def test_un_duty_fijado_en_un_divisor_se_cobra():
    fs = er.load_example("sidedraw")
    b = next(b for b in fs.blocks.values() if b.name == "T-101")
    b.heat_source = ""
    assert b.splitter_active and b.duty_locked
    fsv.solve(fs)
    assert "T-101" in {f[0] for f in fx.compute_utilities_from_duties(fs)[1]}

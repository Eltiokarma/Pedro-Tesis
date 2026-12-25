"""D3.6 (opción D-b) — el detector `phase_saturation` no contradice a un
flash del solver.

La cota ideal del detector (y_i·P ≤ Psat_i) supone vapor ideal.  A alta
presión, con H₂, Peng-Robinson da en equilibrio y_i·P/Psat_i > 1 (factor de
realce).  Para la salida vapor de un flash del solver, y para las
corrientes aguas abajo con la misma composición, la referencia pasa a ser
el cociente del propio flash.  Una corriente realmente sobresaturada sigue
avisando.  Ver docs/DISENO_D3_6.md y docs/D3_EJEMPLOS_WARNING.md.
"""
import copy
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import examples_registry
import flowsheet_solver as F
from flowsheet_consistency_audit import (_flash_vapor_references,
                                         saturation_phase_check)

from tests.test_multitear_s2c import build_s2c_degenerate_fs


def _by_name(fs, name):
    return next(s for s in fs.streams.values() if s.name == name)


def _solved_s2c():
    fs = build_s2c_degenerate_fs()
    res = F.solve(fs)
    return fs, res


def test_salida_de_flash_eos_no_dispara():
    """S2-C: flash PR de H₂/benceno a 25 °C y 10 bar.  Su vapor supera la
    cota ideal (benceno ~10 % sobre Psat) pero está en equilibrio PR."""
    fs, res = _solved_s2c()
    assert res.audit_report.by_category("phase_saturation") == []
    refs = _flash_vapor_references(fs)
    for name in ("S-vap", "Purge", "Rvap"):
        s = _by_name(fs, name)
        assert s.id in refs, name
        assert refs[s.id]["method"] == "eos"
        assert refs[s.id]["block"] == "SEP"
        finding, why = saturation_phase_check(s, refs[s.id])
        assert finding is None and why == "equilibrio_flash:eos", (name, why)
        # Sin la referencia del flash, la cota ideal sí lo marcaría: la
        # exención viene del flash, no de que la corriente esté bajo Psat.
        finding, why = saturation_phase_check(s)
        assert finding is not None and why == "contradice", name
    # El líquido y lo que no sale del vapor del flash no reciben referencia.
    for name in ("S-liq", "Prod", "Rliq", "Feed", "S-m"):
        assert _by_name(fs, name).id not in refs, name


def test_vapor_del_flash_enfriado_aguas_abajo_si_dispara():
    """La misma composición, más fría que el flash, queda más cerca de
    condensar que en el equilibrio PR: el detector avisa."""
    fs, _ = _solved_s2c()
    refs = _flash_vapor_references(fs)
    s = copy.deepcopy(_by_name(fs, "Purge"))
    s.temperature = 0.0     # flash a 25 °C; Psat del benceno cae ~4 veces
    finding, why = saturation_phase_check(s, refs[_by_name(fs, "Purge").id])
    assert finding is not None and why == "contradice"
    assert finding.severity == "warning"
    assert finding.data["limiting_component"] == "benzene"


def test_corriente_con_otra_composicion_no_hereda_la_referencia():
    """Si una corriente aguas abajo ya no tiene la composición del flash
    (p. ej. fijada por el usuario con más benceno), no hereda la exención y
    la cota ideal la marca."""
    fs, _ = _solved_s2c()
    purge = _by_name(fs, "Purge")
    purge.composition = {"hydrogen": 0.2, "benzene": 0.8}
    refs = _flash_vapor_references(fs)
    assert purge.id not in refs
    finding, why = saturation_phase_check(purge, refs.get(purge.id))
    assert finding is not None and why == "contradice"


def test_industrial_v201_deja_de_avisar_y_el_agua_sigue():
    """industrial: V-201 es un flash PR a 40 °C y 79 bar.  Su gas y los
    destinos con la misma composición (purga, reciclo frío y reciclo
    comprimido a 41,5 °C y 80 bar) dejan de avisar.  S-2 y S-3 (agua del
    gas fresco, sin separador de condensado) siguen: esa sobresaturación es
    real (PR también condensa el 81 % del agua)."""
    fs = examples_registry.load_example("industrial")
    res = F.solve(fs)
    found = {f.target_name for f in res.audit_report.by_category("phase_saturation")}
    assert found == {"S-2", "S-3"}
    assert res.overall_status == "warning"
    refs = _flash_vapor_references(fs)
    for name in ("S-V201-vapor", "S-purge", "S-rec-cold", "S-recycle"):
        s = _by_name(fs, name)
        assert refs.get(s.id, {}).get("block") == "V-201", name
        assert saturation_phase_check(s, refs[s.id])[1] == "equilibrio_flash:eos"

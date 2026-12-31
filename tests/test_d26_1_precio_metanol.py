"""D26.1: los dos ejemplos que venden metanol usan el precio de 2024."""
import pytest

import examples_registry as er
import simulate_engine as se


@pytest.mark.parametrize("clave,npv", [
    ("methanol", -21.244e6), ("industrial", -54.797e6)])
def test_metanol_a_355_es_inviable(clave, npv):
    fs = er.load_example(clave)
    s = next(s for s in fs.streams.values() if s.name == "S-MeOH")
    assert s.role == "product" and s.price_usd_per_tm == 355.0
    e = se.simulate(fs.to_dict(), run_economics=True)["economics"]
    assert e["veredicto"] == "INVIABLE"
    assert e["NPV_usd"] == pytest.approx(npv, rel=0.02)

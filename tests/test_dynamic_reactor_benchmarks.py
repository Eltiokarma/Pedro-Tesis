import json

import pytest

from gate_dynamic_reactor import main, run_checks

PASSING = ["seborg_published_nominal", "seborg_multiplicity_and_stability", "isothermal_first_order_limit",
           "adiabatic_batch_invariant"]
# Criterios del encargo que, medidos tal como se especificaron, no se cumplen. Se registran como
# fallos esperados estrictos: si un cambio los hace pasar, la prueba avisa para revisar la evidencia.
DOCUMENTED_FAILURES = {
    "linear_response_vs_expm": "δ=1e-4 da error relativo ~8,9e-3 > 1e-3 por la no linealidad de Arrhenius en la silla",
    "bdf_radau_and_refinement": "con rtol=1e-8 BDF y Radau difieren 4,4e-4 K > 2e-4 K al salir de la silla",
    "coolant_steps_vs_algebraic_roots": "con T_c=305 K no existe estacionario estable: hay ciclo límite",
}


@pytest.fixture(scope="module")
def report(): return run_checks()


def _check(report, name):
    return next(c for c in report["checks"] if c["name"] == name)


def test_report_labels(report):
    assert report["data_kind"] == "synthetic_theoretical_verification"
    assert report["comparison_with_external_simulator_executed"] is False
    assert {c["name"] for c in report["checks"]} == set(PASSING) | set(DOCUMENTED_FAILURES)
    assert report["success"] is False
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize("name", PASSING)
def test_acceptance(report, name):
    check = _check(report, name)
    assert check["passed"], check


@pytest.mark.parametrize("name", sorted(DOCUMENTED_FAILURES))
def test_documented_failures_are_strict(report, name):
    check = _check(report, name)
    if not check["passed"]:
        pytest.xfail(DOCUMENTED_FAILURES[name])
    pytest.fail(f"{name} ahora pasa: actualizar la evidencia y la documentación.")


def test_linear_response_error_is_second_order(report):
    check = _check(report, "linear_response_vs_expm")
    assert check["criteria_met"]["error_decreases_O_delta2"]
    assert 1.8 < check["error_ratio_half_perturbation"] < 2.2
    assert check["failure_cause"]


def test_solver_refinement_and_regular_step_agreement(report):
    check = _check(report, "bdf_radau_and_refinement")
    assert all(r["passed"] for r in check["refinement"])
    step = next(c for c in check["comparisons"] if c["scenario"] == "coolant_step_290")
    assert step["max_difference_T_K"] < 2e-4 and step["max_difference_C_relative"] < 1e-6
    sweep = check["diagnostic_tolerance_sweep_perturbation_plus"]
    assert sweep[-1]["max_difference_T_K"] < 2e-4 < sweep[0]["max_difference_T_K"]


def test_coolant_steps(report):
    check = _check(report, "coolant_steps_vs_algebraic_roots")
    low, high = check["steps"]
    assert low["passed"] and low["error_T_K"] < 2e-4
    assert not any(r["stable"] for r in high["algebraic_steady_states"])
    assert high["limit_cycle_consistent"]
    assert check["published_curve_reproduced"] is False


def test_gate_cli_does_not_overwrite(tmp_path):
    path = tmp_path / "gate.json"
    path.write_text("keep", encoding="utf-8")
    assert main(["--out", str(path)]) == 2
    assert path.read_text(encoding="utf-8") == "keep"

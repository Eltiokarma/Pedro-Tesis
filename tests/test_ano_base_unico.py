"""El año base de costos sale de un solo sitio, y nadie lo escribe a mano.

El PR #281 unificó el año base en `econ_defaults.AÑO_BASE_DEFAULT` porque había
dos constantes muertas (`CEPCI_YEAR_TARGET = 2026` y `ANO_BASE_DEFAULT = 2024`)
que nadie leía y un 2024 a mano en tres sitios.  Pero quedaron cinco sitios más
con el año a mano en el camino de costeo, y dos de ellos se alcanzan de verdad:
`simulate_engine` llama a `collect_equipment_rows(fs)` sin año, y el libro de
Excel llamaba a las dos funciones con `year_target=2024` escrito.

Eso no movía ningún número mientras `AÑO_BASE_DEFAULT` valiera 2024, que es lo
que vale.  Lo que hacía era dejar armada la trampa: el día que alguien suba el
año base, el panel económico y el VPN se irían al año nuevo y la pestaña
«Equipment» del libro se quedaría en 2024 — y encima rotulada «2024», porque el
año va dentro del nombre de sus columnas (`Cp USD (2024)`, `CBM USD (2024)`) y
en la fila «Año CEPCI» del resumen.  Dos números distintos, los dos rotulados,
en el mismo archivo.

Estas pruebas vigilan las dos mitades: que las firmas no traigan un año puesto
a mano, y que el año que resuelven sea el de `econ_defaults`.
"""
import ast
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import econ_defaults as ed

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Módulos del camino de costeo.  No se importan: `flowsheet_export` arrastra
# `steam_tables`, que pide scipy, y esta prueba tiene que correr igual sin él.
MODULOS = ["capex.py", "flowsheet_export.py", "equipment_costs.py",
           "simulate_engine.py", "cepci.py", "econ_defaults.py"]


def _funciones_con_ano_literal(ruta):
    """(función, valor) por cada parámetro de año con un entero por defecto."""
    arbol = ast.parse(open(ruta, encoding="utf-8").read())
    fuera = []
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        args = nodo.args.args + nodo.args.kwonlyargs
        defs = list(nodo.args.defaults) + list(nodo.args.kw_defaults)
        # alinear: los defaults cubren la cola de args, y kw_defaults va 1:1
        pos = nodo.args.args
        dpos = nodo.args.defaults
        pares = list(zip(pos[len(pos) - len(dpos):], dpos))
        pares += list(zip(nodo.args.kwonlyargs, nodo.args.kw_defaults))
        for a, d in pares:
            if a.arg not in ("year_target", "ano_base", "año_base"):
                continue
            if isinstance(d, ast.Constant) and isinstance(d.value, int):
                fuera.append((nodo.name, a.arg, d.value))
    return fuera


@pytest.mark.parametrize("modulo", MODULOS)
def test_ninguna_firma_trae_el_ano_base_puesto_a_mano(modulo):
    """Un año por defecto en una firma es un año base paralelo.

    La excepción es `equipment_costs`, que usa 2001 como año base de Turton
    cuando `year_target` es None: ése no es el año base del repo, es el año de
    las correlaciones, y va dentro del cuerpo, no en una firma.
    """
    encontrados = _funciones_con_ano_literal(os.path.join(RAIZ, modulo))
    assert encontrados == [], (
        f"{modulo}: año base a mano en "
        + ", ".join(f"{f}({a}={v})" for f, a, v in encontrados)
        + f". Poner None y resolver a econ_defaults.AÑO_BASE_DEFAULT "
          f"(hoy {ed.AÑO_BASE_DEFAULT})."
    )


def test_el_ano_base_lo_resuelve_econ_defaults():
    """Las tres funciones del camino de costeo resuelven al mismo año."""
    import capex
    import inspect

    assert inspect.signature(capex.intercooler_cost) \
        .parameters["year_target"].default is None

    fuente = open(os.path.join(RAIZ, "capex.py"), encoding="utf-8").read()
    assert "AÑO_BASE_DEFAULT" in fuente, \
        "intercooler_cost tiene que resolver el año con econ_defaults"

    fuente = open(os.path.join(RAIZ, "flowsheet_export.py"),
                  encoding="utf-8").read()
    assert fuente.count("AÑO_BASE_DEFAULT") >= 2, (
        "collect_equipment_rows y compute_turton_costing tienen que resolver "
        "el año con econ_defaults")


def test_el_libro_de_excel_no_pide_un_ano_propio():
    """`export_xlsx` llamaba a las dos funciones con el año escrito."""
    fuente = open(os.path.join(RAIZ, "flowsheet_export.py"),
                  encoding="utf-8").read()
    assert "year_target=2024" not in fuente
    assert "year_target = 2024" not in fuente


def test_las_dos_constantes_muertas_siguen_enterradas():
    """#281 las quitó; que no vuelvan, porque hacían creer otro año."""
    assert not hasattr(ed, "CEPCI_YEAR_TARGET"), \
        "CEPCI_YEAR_TARGET volvió: era la que decía 2026 sin escalar nada"
    import cepci
    assert not hasattr(cepci, "ANO_BASE_DEFAULT"), \
        "cepci.ANO_BASE_DEFAULT volvió: era la segunda constante muerta"


def test_el_ano_base_sigue_siendo_el_que_el_cepci_puede_servir():
    """Aviso, no regla: si el año base se mueve por delante de la tabla del
    CEPCI, el costeo corre con el valor de otro año y un warning.  Hoy
    `_valor_cepci(2024)` devuelve el oficial de 2023, que es lo que está
    anotado en `docs/TRABAJOS_SIN_ACCESO.md`."""
    import cepci
    assert ed.AÑO_BASE_DEFAULT >= max(cepci.CEPCI), (
        "el año base quedó por detrás de la tabla del CEPCI: revisar si "
        "todavía tiene sentido")

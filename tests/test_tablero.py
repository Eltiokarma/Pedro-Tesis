"""El tablero (docs/tablero.html) se rellena leyendo docs/ROADMAP.md.

Estas pruebas corren su parser (docs/tablero_parser.js) con node sobre el
roadmap real: si alguien rompe el formato de la regla 5, falla aquí y no en
silencio en la página.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node no está instalado")


def _parse(roadmap: str, bitacora: str = "") -> dict:
    js = (
        "const p=require(process.argv[1]);let s='';"
        "process.stdin.on('data',d=>s+=d).on('end',()=>{const i=JSON.parse(s);"
        "const r=p.parseRoadmap(i.r);r.bitacora=p.parseBitacora(i.b);"
        "console.log(JSON.stringify(r));});"
    )
    out = subprocess.run(
        [NODE, "-e", js, str(RAIZ / "docs" / "tablero_parser.js")],
        input=json.dumps({"r": roadmap, "b": bitacora}),
        capture_output=True, text=True, check=True, timeout=30,
    )
    return json.loads(out.stdout)


@pytest.fixture(scope="module")
def real():
    return _parse(
        (RAIZ / "docs" / "ROADMAP.md").read_text(encoding="utf-8"),
        (RAIZ / "docs" / "BITACORA.md").read_text(encoding="utf-8"),
    )


def test_roadmap_real_tiene_todos_los_frentes(real):
    assert [f["clave"] for f in real["frentes"]] == ["0", "A", "B", "C", "D"]
    for f in real["frentes"]:
        assert f["total"] > 0, f["nombre"]
        assert 0 <= f["porcentaje"] <= 100


def test_codigos_unicos_y_dependencias_existen(real):
    codigos = [t["codigo"] for t in real["tareas"]]
    assert len(codigos) == len(set(codigos))
    for t in real["tareas"]:
        for r in t["requiere"]:
            assert r in codigos, f"{t['codigo']} requiere {r}, que no existe"
            assert r != t["codigo"]


def test_hay_siguiente_tarea_y_bitacora(real):
    assert real["siguiente"]
    assert real["bitacora"], "la bitácora debe tener al menos una entrada"


def test_estados_subtareas_y_porcentaje():
    md = """## 3. Frente A — Prueba (PRIORIDAD 1)

**Objetivo:** algo.

- [x] ✅ 2026-12-01 **A1 Primera.** Hecha en #7.
- [ ] **A2 Padre**, con hijas:
  - [~] A2.1 Hija en curso. *Requiere: A1.*
  - [ ] A2.2 Hija pendiente. *Requiere: A2.1.*
- [ ] A3 Espera. *Requiere: A2.*
"""
    r = _parse(md)
    (f,) = r["frentes"]
    t = {x["codigo"]: x for x in r["tareas"]}
    assert f["nota"] == "PRIORIDAD 1" and f["descripcion"].startswith("Objetivo")
    assert t["A1"]["estado"] == "hecha" and t["A1"]["pr"] == "7"
    assert t["A2"]["hijas"] == ["A2.1", "A2.2"] and t["A2"]["estado"] == "en curso"
    assert t["A2.2"]["faltan"] == ["A2.1"] and not t["A2.2"]["lista"]
    assert t["A3"]["faltan"] == ["A2"]
    # Se cuentan las hojas (A1, A2.1, A2.2, A3), no el padre.
    assert (f["total"], f["hechas"], f["enCurso"], f["porcentaje"]) == (4, 1, 1, 25)
    assert f["siguiente"] == "A2.1"

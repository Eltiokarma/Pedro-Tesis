"""A5 — informe de indicadores y medidas de ahorro de un lazo de vapor.

Uso:
    python tools/a5_ahorro_vapor.py [clave_de_ejemplo] [--salida archivo.md]

Por defecto analiza ``lazo_vapor_lacteo``.  Carga el ejemplo, lo resuelve
cerrando el lazo (``steam_savings.resolver_lazo``) y corre el comparador
«sin medida / con medida» de las seis medidas.  El informe sale en
Markdown por la salida estándar (o al archivo indicado).  Ver
docs/A5_AHORRO_VAPOR.md.
"""
import argparse
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


def main(argv=None):
    import examples_registry as reg
    import steam_savings as ss
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("clave", nargs="?", default="lazo_vapor_lacteo")
    ap.add_argument("--salida", default="")
    a = ap.parse_args(argv)
    fs = reg.load_example(a.clave)
    t0 = time.time()
    comp = ss.comparar(fs)
    txt = ss.informe_texto(comp, titulo=f"A5 — ahorro de vapor en "
                                        f"`{a.clave}`")
    txt += f"\n_Calculado en {time.time() - t0:.0f} s._\n"
    if a.salida:
        with open(a.salida, "w", encoding="utf-8", newline="\n") as f:
            f.write(txt)
    else:
        sys.stdout.write(txt)
    return 0 if comp.get("base") else 1


if __name__ == "__main__":
    sys.exit(main())

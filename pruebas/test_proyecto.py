"""Coherencia de los archivos del proyecto: versiones, enlaces internos y opciones que cita el README."""
import ast
import os
import re
import subprocess
import sys
import tomllib
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
PROYECTO = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["project"]
DOCS = sorted([*RAIZ.glob("*.md"), *(RAIZ / "docs").glob("*.md")])


def versiones():
    codigo = Path(L.SRC).read_text(encoding="utf-8")
    bloque = re.search(r"^VERSIONES = \{(.*?)\}", codigo, re.S | re.M).group(1)
    return {k.lower(): v for k, v in re.findall(r'"([^"]+)": "([^"]+)"', bloque)}


def test_versiones_iguales_en_programa_y_pyproject():
    fijadas, vistas = versiones(), set()
    for extra, deps in PROYECTO["optional-dependencies"].items():
        for d in deps:
            nombre, _, minimo = d.partition(">=")
            if nombre.lower() in fijadas:
                vistas.add(nombre.lower())
                assert minimo == fijadas[nombre.lower()], (extra, d)
    # rapidocr-onnxruntime es la alternativa antigua a rapidocr y no se ofrece como extra
    assert set(fijadas) - vistas == {"rapidocr-onnxruntime"}


def test_version_en_el_registro_de_cambios():
    assert f"## [{PROYECTO['version']}]" in (RAIZ / "CHANGELOG.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("doc", DOCS, ids=lambda p: p.name)
def test_enlaces_internos(doc):
    for destino in re.findall(r"\]\((?!https?:|#)([^)#]+)", doc.read_text(encoding="utf-8")):
        assert (doc.parent / destino).exists(), destino


def test_opciones_del_readme_existen():
    ayuda = subprocess.run([sys.executable, L.SRC, "--help"], capture_output=True, text=True, encoding="utf-8",
                           env=dict(os.environ, PYTHONUTF8="1")).stdout
    citadas = set(re.findall(r"(?<![\w-])--[a-z][a-z-]+", (RAIZ / "README.md").read_text(encoding="utf-8")))
    assert citadas and not {o for o in citadas if not re.search(re.escape(o) + r"(?![\w-])", ayuda)}


def test_ningun_nombre_definido_dos_veces():
    """Una funcion nueva con el nombre de otra la sustituye sin avisar, y en un archivo tan largo no se ve."""
    arbol = ast.parse(Path(L.SRC).read_text(encoding="utf-8"))
    for ambito in [arbol, *(n for n in arbol.body if isinstance(n, ast.ClassDef))]:
        nombres = Counter(n.name for n in ambito.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)))
        assert [n for n, c in nombres.items() if c > 1] == []

"""La evaluacion de modelos: el corpus es coherente y el programa funciona (con Ollama simulado, no mide calidad)."""
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fake_ollama as fo  # noqa: E402


@pytest.fixture(scope="module")
def ev():
    spec = importlib.util.spec_from_file_location("evaluar", RAIZ / "evaluacion/evaluar_modelos.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def omn(ev):
    return ev.cargar()


@pytest.mark.parametrize("idioma", ["en", "ja"])
def test_corpus(ev, omn, idioma):
    """Las referencias pasan las mismas comprobaciones que se exigen al modelo."""
    pares = ev.corpus(idioma, 0)
    assert len(pares) == 100 and len({o for o, _ in pares}) == 100
    fmt = omn.HANDLERS["renpy"].fmt
    malas = []
    for o, r in pares:
        masc, toks, _, _ = omn.mask(o, fmt)
        rm = omn.mask(r, fmt)[0]
        if fmt.tags(o) != fmt.tags(r) or omn.problemas_graves(o, r) or omn.motivo_invalido(masc, toks, rm, fmt) \
                or not omn.necesita_traduccion(o, fmt):
            malas.append((o, r, omn.problemas_graves(o, r), omn.motivo_invalido(masc, toks, rm, fmt)))
    assert not malas, malas


def test_chrf(ev):
    assert ev.chrf([("Hola, amigo", "Hola, amigo")]) == pytest.approx(100)
    assert ev.chrf([("xyz", "Hola")]) == 0
    assert 20 < ev.chrf([("Hola, amiga mía", "Hola, amigo mío")]) < 95


def test_evaluar_con_ollama_simulado(tmp_path):
    fo.reset()
    fo.Estado.modo = "inventar"
    srv, url = fo.arrancar()
    try:
        env = dict(os.environ, HOME=str(tmp_path), USERPROFILE=str(tmp_path), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        r = subprocess.run([sys.executable, str(RAIZ / "evaluacion/evaluar_modelos.py"), "dolphin-llama3:8b", "no-existe:1b", "--url", url,
                            "--idioma", "en", "--lineas", "30", "--salida", str(tmp_path / "res")],
                           capture_output=True, encoding="utf-8", timeout=120, env=env)
    finally:
        srv.shutdown()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "No se ha podido evaluar no-existe:1b" in r.stdout
    assert re.search(r"\| dolphin-llama3:8b \| en \| 30 \| \d+ \|", (tmp_path / "res/tabla.md").read_text(encoding="utf-8"))
    d = json.loads((tmp_path / "res/dolphin_llama3_8b_en.json").read_text(encoding="utf-8"))
    assert len(d) == 30 and all(x["traduccion"] or x["motivo"] for x in d)

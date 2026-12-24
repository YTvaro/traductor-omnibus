"""Ren'Py: .rpa sintetico, diagnostico de un error del juego y, si se indica OMNIBUS_RENPY_DEMO, un juego libre real."""
import os
import pickle
import re
import shutil
import sys
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402


@pytest.fixture(scope="module")
def servidor():
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


@pytest.fixture(autouse=True)
def _reset():
    fo.reset()


def crear_rpa(p, archivos):
    """Archivo RPA-3.0 minimo."""
    datos, indice, pos = b"", {}, 40
    for n, b in archivos.items():
        indice[n] = [(pos, len(b), b"")]
        datos, pos = datos + b, pos + len(b)
    p.write_bytes((b"RPA-3.0 %016x %08x\n" % (pos, 0)).ljust(40, b" ") + datos + zlib.compress(pickle.dumps(indice, 2)))


def test_rpa(servidor, tmp_path):
    pytest.importorskip("unrpa")
    g = tmp_path / "juego"
    (g / "game").mkdir(parents=True)
    crear_rpa(g / "game/scripts.rpa", {"script.rpy": L.RPY.encode("utf-8")})
    antes = (g / "game/scripts.rpa").read_bytes()
    rc, out, _ = L.ejecutar(g, servidor)
    s = (g / "game/script.rpy").read_text(encoding="utf-8")
    assert rc == 0 and "¡Hola, bienvenido al juego!" in s and "jump park" in s
    copias = [x for x in (g / "game").iterdir() if x.name.startswith("scripts.rpa")]
    assert any(x.read_bytes() == antes for x in copias)


@pytest.mark.parametrize("nombre", ["game/malo.rpa", "game/malo.rpyc", "malo.zip"])
def test_paquete_ilegible_no_acaba_con_codigo_0(servidor, tmp_path, nombre):
    """Danado, o sin la herramienta que lo abre: el resto del juego se traduce y el codigo de salida lo cuenta."""
    g = L.crear_renpy(tmp_path)
    (g / nombre).write_bytes(b"RPA-3.0 basura" + bytes(60))
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 3 and "Traceback" not in out, out[-1500:]
    assert "¡Hola, bienvenido al juego!" in (g / "game/script.rpy").read_text(encoding="utf-8")


def test_diagnosticar_estilo_traducido(servidor, tmp_path):
    """El juego falla porque se tradujo un nombre interno: se devuelve esa linea y no se vuelve a traducir."""
    g = L.crear_renpy(tmp_path)
    L.ejecutar(g, servidor)
    p = g / "game/script.rpy"
    s = p.read_text(encoding="utf-8")
    assert 'style_prefix "main_menu"' in s
    p.write_text(s.replace('style_prefix "main_menu"', 'style_prefix "menu_principal"'), encoding="utf-8")
    (g / "traceback.txt").write_text("I'm sorry, but an uncaught exception occurred.\n\n"
                                     "Exception: Style 'menu_principal' does not exist.\n", encoding="utf-8")
    rc, out, _ = L.ejecutar(g, servidor, "--diagnosticar")
    assert "Traceback" not in out
    assert 'style_prefix "main_menu"' in p.read_text(encoding="utf-8"), out[-2000:]


CADENA = re.compile(r'"(?:[^"\\]|\\.)*"')


@pytest.mark.skipif(not os.environ.get("OMNIBUS_RENPY_DEMO"), reason="OMNIBUS_RENPY_DEMO no indica ningun juego")
def test_juego_real(servidor, tmp_path):
    """Con un juego libre de verdad: solo cambia lo que va entre comillas, y repetir o restaurar funciona."""
    g = tmp_path / "juego"
    shutil.copytree(os.environ["OMNIBUS_RENPY_DEMO"], g / "game")
    if not list((g / "game").rglob("*.rpy")):
        pytest.importorskip("rpycdec")   # ya instalado: el programa lo usa si existe su carpeta de herramientas
        (tmp_path / "home/.traductor_omnibus/herramientas/rpycdec").mkdir(parents=True)
    rc, out, _ = L.ejecutar(g, servidor, "--solo-descompilar", timeout=170)
    antes = {p: p.read_text(encoding="utf-8") for p in (g / "game").rglob("*.rpy")}
    assert rc == 0 and antes, out[-2000:]
    rc, out, _ = L.ejecutar(g, servidor, modo="inventar", timeout=170)
    assert rc in (0, 3) and "Traceback" not in out, out[-2000:]
    cambiadas = 0
    for p, a in antes.items():
        d = p.read_text(encoding="utf-8")
        assert [CADENA.sub('""', x) for x in a.splitlines()] == [CADENA.sub('""', x) for x in d.splitlines()], p.name
        cambiadas += sum(x != y for x, y in zip(a.splitlines(), d.splitlines()))
        for x, y in zip(a.splitlines(), d.splitlines()):
            x, y = (re.sub(r"\{\{[^{}]*\}|\[\[[^\[\]]*\]", "", z) for z in (x, y))    # {{w} y [[x] son texto, no etiquetas
            for patron in (r"\[[a-z_.]+\]", r"\{[^{}]*\}"):
                assert sorted(re.findall(patron, x)) == sorted(re.findall(patron, y)), (p.name, x, y)
    assert cambiadas > 50
    print(f"{cambiadas} lineas cambiadas en {len(antes)} archivos; codigo {rc}")
    print("\n".join(out.splitlines()[-8:]))
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", "texto")
    assert rc == 0 and all(p.read_text(encoding="utf-8") == a for p, a in antes.items())

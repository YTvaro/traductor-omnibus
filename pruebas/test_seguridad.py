"""Pruebas de la fase 2: nada ajeno se ejecuta, se instala ni se descarga sin permiso, y hay limites de tamano. Sin red."""
import importlib.util
import io
import json
import os
import re
import sys
import types
import urllib.request
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402

SRC = os.environ["OMNIBUS_SRC"]


@pytest.fixture
def omn(tmp_path, monkeypatch):
    """Modulo recien cargado en cada prueba (permisos y limites son estado global) con la carpeta de usuario en tmp_path."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    monkeypatch.delenv("GDRE_TOOLS", raising=False)
    monkeypatch.setenv("PIP_NO_INDEX", "1")          # si algo llegara a llamar a pip, sin red
    spec = importlib.util.spec_from_file_location("omn_seg", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def llamadas(omn, monkeypatch):
    """Anota subprocesos y descargas en vez de hacerlos."""
    reg = []

    def run(cmd, **k):
        reg.append([str(x) for x in cmd])
        return types.SimpleNamespace(returncode=1, stdout="", stderr="")

    def urlopen(url, **k):
        reg.append(["DESCARGA", url])
        raise OSError("sin red")
    monkeypatch.setattr(omn.subprocess, "run", run)
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return reg


def teclado(monkeypatch, *respuestas):
    preguntas, cola = [], list(respuestas)
    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda p="": (preguntas.append(p), cola.pop(0))[1])
    return preguntas


# ---------------------------------------------------------------- 2.1 GDRE
def _exe(p: Path) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("x")
    p.chmod(0o755)
    return p


NOMBRE_GDRE = "gdre_tools.exe" if os.name == "nt" else "gdre_tools"


def test_gdre_solo_por_opcion_variable_o_path(omn, tmp_path, monkeypatch):
    juego = tmp_path / "juego"
    malo = _exe(juego / NOMBRE_GDRE)
    _exe(juego / "sub" / NOMBRE_GDRE)
    monkeypatch.chdir(juego)
    nada = types.SimpleNamespace(gdre="")
    monkeypatch.setenv("PATH", os.pathsep.join(["", ".", str(juego), str(juego / "sub")]))
    assert omn._localizar_gdre(juego, nada) is None
    bueno = _exe(tmp_path / "herramientas" / NOMBRE_GDRE)
    monkeypatch.setenv("PATH", os.pathsep.join([str(juego), str(bueno.parent)]))
    assert omn._localizar_gdre(juego, nada) == str(bueno)
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("GDRE_TOOLS", str(bueno))
    assert omn._localizar_gdre(juego, nada) == str(bueno)
    monkeypatch.delenv("GDRE_TOOLS")
    assert omn._localizar_gdre(juego, types.SimpleNamespace(gdre=str(malo))) == str(malo)   # el usuario lo elige a proposito


# ---------------------------------------------------------------- 2.2 modulos de la carpeta actual
@pytest.mark.parametrize("pythonpath", [None, "", os.pathsep])
def test_no_se_importa_nada_de_la_carpeta_actual(omn, tmp_path, monkeypatch, pythonpath):
    g = tmp_path / "juego"
    g.mkdir()
    marca = tmp_path / "MARCA"
    for m in ("unrpa", "rpycdec", "pip"):
        (g / f"{m}.py").write_text(f"open({str(marca)!r}, 'a').write('{m} ')\n")
    (g / "a.rpa").write_bytes(b"RPA-3.0 ")
    (g / "b.rpyc").write_bytes(b"x")
    monkeypatch.setitem(sys.modules, "unrpa", types.ModuleType("unrpa"))
    monkeypatch.chdir(g)
    if pythonpath is None:
        monkeypatch.delenv("PYTHONPATH", raising=False)
    else:
        monkeypatch.setenv("PYTHONPATH", pythonpath)
    omn.PERMISOS["*"] = True
    monkeypatch.setattr(omn, "_asegurar_unrpyc", lambda: None)
    omn.RPYCDEC_DIR.mkdir(parents=True)
    omn.extraer_rpas(g, False)
    omn.asegurar_paquete("psutil", "modulo_que_no_existe")
    assert not marca.exists(), marca.read_text()


# ---------------------------------------------------------------- 2.3 unrpyc
def _zip(archivos: dict, raiz="unrpyc-abc/", compresion=zipfile.ZIP_DEFLATED) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", compresion) as z:
        for n, d in archivos.items():
            z.writestr(raiz + n, d)
    return b.getvalue()


UNRPYC = {"unrpyc.py": "print('ok')\n", "decompiler/__init__.py": "x = 1\n"}


def _servir(monkeypatch, datos: bytes):
    urls = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda url, **k: (urls.append(url), io.BytesIO(datos))[1])
    return urls


def _huella(omn, datos: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        return omn._huella_zip(z)


def test_unrpyc_alterado_se_rechaza(omn, monkeypatch, capsys):
    monkeypatch.setattr(omn, "UNRPYC_SHA256", _huella(omn, _zip(UNRPYC)))
    omn.PERMISOS["unrpyc"] = True
    for malo in ({**UNRPYC, "unrpyc.py": "print('malo')\n"}, {**UNRPYC, "extra.py": ""}, {"unrpyc.py": UNRPYC["unrpyc.py"]}):
        _servir(monkeypatch, _zip(malo))
        assert omn._asegurar_unrpyc() is None
        assert not omn.UNRPYC_DIR.exists()
    assert "NO se usa" in capsys.readouterr().out


def test_unrpyc_correcto_se_acepta_aunque_cambie_la_compresion(omn, monkeypatch):
    monkeypatch.setattr(omn, "UNRPYC_SHA256", _huella(omn, _zip(UNRPYC)))
    omn.PERMISOS["unrpyc"] = True
    urls = _servir(monkeypatch, _zip(dict(reversed(UNRPYC.items())), compresion=zipfile.ZIP_STORED))
    q = omn._asegurar_unrpyc()
    assert q is not None and q.name == "unrpyc.py" and q.is_relative_to(omn.UNRPYC_DIR)
    assert urls == [omn.UNRPYC_URL]
    omn._asegurar_unrpyc()
    assert len(urls) == 1                       # la segunda vez no se descarga


def test_unrpyc_descarga_enorme_se_corta(omn, monkeypatch):
    monkeypatch.setattr(omn, "UNRPYC_MAX", 100)
    omn.PERMISOS["unrpyc"] = True
    _servir(monkeypatch, b"x" * 101)
    assert omn._asegurar_unrpyc() is None and not omn.UNRPYC_DIR.exists()


def test_unrpyc_apunta_a_un_commit(omn):
    assert re.fullmatch(r"[0-9a-f]{40}", omn.UNRPYC_COMMIT) and omn.UNRPYC_COMMIT in omn.UNRPYC_URL
    assert re.fullmatch(r"[0-9a-f]{64}", omn.UNRPYC_SHA256)
    assert "refs/heads" not in Path(SRC).read_text(encoding="utf-8")


# ---------------------------------------------------------------- 2.4 instalaciones
def _pedir_todo(omn):
    omn.asegurar_paquete("psutil", "modulo_que_no_existe")
    omn._asegurar_rpycdec()
    omn._asegurar_unrpyc()


def test_no_instalar_se_respeta_siempre(omn, llamadas, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda p="": pytest.fail("con --no-instalar no se pregunta"))
    omn.CONF["auto_instalar"] = False
    _pedir_todo(omn)
    assert llamadas == []


def test_no_instalar_tampoco_cambia_unitypy(omn, llamadas, monkeypatch, tmp_path):
    (tmp_path / "Managed").mkdir()
    (tmp_path / "Managed" / "Assembly-CSharp.dll").write_bytes(b"x")
    for n in [n for n in sys.modules if n.startswith("UnityPy")]:                # otra prueba puede haber cargado el de verdad
        monkeypatch.delitem(sys.modules, n)
    monkeypatch.setitem(sys.modules, "UnityPy", types.ModuleType("UnityPy"))     # UnityPy viejo, sin el generador
    omn.CONF["auto_instalar"] = False
    assert omn._generador_typetree(None, tmp_path, types.SimpleNamespace(sin_typetree=False)) is None
    assert llamadas == []
    omn.CONF["auto_instalar"] = True
    omn.PERMISOS["*"] = True
    omn._generador_typetree(None, tmp_path, types.SimpleNamespace(sin_typetree=False))
    assert any(c[-1] == omn._fijado("UnityPy") for c in llamadas) and not any("-U" in c for c in llamadas)


def test_sin_nadie_delante_no_se_instala(omn, llamadas, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("s\ns\ns\n"))
    _pedir_todo(omn)
    assert llamadas == []
    out = capsys.readouterr().out
    assert "no hay nadie para confirmarlo" in out and omn._fijado("rpycdec") in out


@pytest.mark.parametrize("resp", ["", "n", "no", "x"])
def test_responder_no(omn, llamadas, monkeypatch, resp):
    preguntas = teclado(monkeypatch, resp, resp, resp)
    _pedir_todo(omn)
    _pedir_todo(omn)                            # no se repite la pregunta
    assert llamadas == [] and len(preguntas) == 3


def test_responder_si_instala_la_version_fijada(omn, llamadas, monkeypatch):
    preguntas = teclado(monkeypatch, "s", "s", "s")
    _pedir_todo(omn)
    assert len(preguntas) == 3 and omn._fijado("psutil") in preguntas[0]
    pip = [c for c in llamadas if "install" in c]
    assert [c[-1] for c in pip] == [omn._fijado("psutil"), omn._fijado("rpycdec")]
    assert ["DESCARGA", omn.UNRPYC_URL] in llamadas


def test_si_a_todo_pregunta_una_vez(omn, llamadas, monkeypatch):
    preguntas = teclado(monkeypatch, "t")
    _pedir_todo(omn)
    assert len(preguntas) == 1 and len([c for c in llamadas if "install" in c]) == 2


def test_imagenes_pregunta_al_principio(omn, llamadas, monkeypatch):
    """Una sola pregunta que nombra todos los paquetes con su version; preguntar no instala nada."""
    monkeypatch.setattr(omn.importlib.util, "find_spec", lambda n: None)
    paquetes = ["pillow", "numpy", "opencv-python", "onnxruntime", "rapidocr"]
    preguntas = teclado(monkeypatch, "s")
    args = types.SimpleNamespace(ocr_motor="rapid", imagenes=False)
    assert omn.permisos_imagenes(args) is True and omn.permisos_imagenes(args) is True
    assert len(preguntas) == 1 and llamadas == [] and all(f"{p}=={omn.VERSIONES[p]}" in preguntas[0] for p in paquetes)
    assert all(omn.PERMISOS[p] is True for p in [*paquetes, "rapidocr-onnxruntime"])


def test_imagenes_si_se_dice_que_no(omn, llamadas, monkeypatch):
    monkeypatch.setattr(omn.importlib.util, "find_spec", lambda n: None)
    preguntas = teclado(monkeypatch, "n")
    args = types.SimpleNamespace(ocr_motor="rapid", imagenes=False)
    assert omn.permisos_imagenes(args) is False and omn.permisos_imagenes(args) is False
    assert len(preguntas) == 1 and llamadas == []


def test_todo_paquete_tiene_version_fijada(omn):
    src = Path(SRC).read_text(encoding="utf-8")
    usados = set(re.findall(r'asegurar_paquete\("([^"]+)"', src)) | {"pillow", "numpy", "opencv-python", "rpycdec"}
    assert usados <= set(omn.VERSIONES)
    assert all(re.fullmatch(r"\d+(\.\d+)+", v) for v in omn.VERSIONES.values())


# ---------------------------------------------------------------- 2.5 limites
@pytest.fixture(scope="module")
def servidor():
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


def test_json_enorme_se_omite_y_el_resto_se_traduce(servidor, tmp_path):
    fo.reset()
    g = L.crear_rpgm(tmp_path)
    p = g / "www/data/Map001.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    d["relleno"] = "x" * (2 << 20)
    p.write_text(json.dumps(d), encoding="utf-8")
    antes = p.read_bytes()
    rc, out, _ = L.ejecutar(g, servidor, "--max-texto-mb", "1")
    assert rc == 3 and p.read_bytes() == antes   # omitido: la ejecucion no esta completa
    assert out.count("Omitido Map001.json") == 1 and "--max-texto-mb" in out
    assert "Poción" in (g / "www/data/Items.json").read_text(encoding="utf-8")
    rc, out, _ = L.ejecutar(g, servidor, "--max-texto-mb", "0")              # 0 = sin limite
    assert rc == 0 and json.loads(p.read_text(encoding="utf-8"))["displayName"] == "Aldea Vieja"


def test_zip_bomba_se_rechaza(servidor, tmp_path):
    fo.reset()
    g = tmp_path / "juego"
    g.mkdir()
    with zipfile.ZipFile(g / "bomba.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        with z.open(zipfile.ZipInfo("cero.bin"), "w", force_zip64=True) as f:
            for _ in range(1100):
                f.write(bytes(1 << 20))
    with zipfile.ZipFile(g / "bueno.zip", "w") as z:
        z.writestr("ok.txt", "hola")
    rc, out, _ = L.ejecutar(g, servidor, "--max-zip-gb", "1")
    assert rc == 3 and out.count("no se extrae") == 1 and "--max-zip-gb" in out
    assert not (g / "bomba").exists() and not (g / "bomba.zip.extraido").exists()
    assert (g / "bueno" / "ok.txt").read_text() == "hola"


def test_limites_de_zip_se_acumulan(omn, tmp_path):
    for n in "abc":
        with zipfile.ZipFile(tmp_path / f"{n}.zip", "w") as z:
            z.writestr("x.bin", bytes(400))
    omn.CONF["max_zip"] = 1000
    assert omn.extraer_zips(tmp_path, False) == 2 and not (tmp_path / "c").exists()
    omn.CONF["max_zip"] = 0
    assert omn.extraer_zips(tmp_path, False) == 1 and (tmp_path / "c" / "x.bin").exists()


@pytest.mark.parametrize("que", ["entradas", "disco"])
def test_zip_por_numero_de_archivos_o_disco(omn, tmp_path, monkeypatch, capsys, que):
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as z:
        for i in range(5):
            z.writestr(f"{i}.txt", "hola")
    if que == "entradas":
        monkeypatch.setattr(omn, "MAX_ZIP_ENTRADAS", 4)
    else:
        monkeypatch.setattr(omn.shutil, "disk_usage", lambda p: types.SimpleNamespace(free=10))
    assert omn.extraer_zips(tmp_path, False) == 0 and not (tmp_path / "a").exists()
    assert "no se extrae" in capsys.readouterr().out


def test_zip_que_miente_sobre_su_tamano(omn, tmp_path):
    """El tamano declarado se falsea a 10 bytes: zipfile nunca escribe mas de lo declarado, asi que el tope vale."""
    import struct
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("x.bin", bytes(1 << 20))
    d = bytearray(b.getvalue())
    struct.pack_into("<I", d, d.index(b"PK\x01\x02") + 24, 10)
    struct.pack_into("<I", d, 22, 10)
    (tmp_path / "m.zip").write_bytes(d)
    omn.extraer_zips(tmp_path, False)
    x = tmp_path / "m" / "x.bin"
    assert not x.exists() or x.stat().st_size <= 10

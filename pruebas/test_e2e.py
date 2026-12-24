"""Pruebas de extremo a extremo con juegos SINTETICOS y Ollama simulado (ver fake_ollama.py)."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402

OBS = {}
SALIDA = Path(os.environ.get("OMNIBUS_OUT", "/tmp")) / "e2e_obs.json"


@pytest.fixture(scope="module")
def servidor():
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


@pytest.fixture(autouse=True)
def _reset():
    fo.reset()
    yield


@pytest.fixture(scope="module", autouse=True)
def _volcar():
    yield
    SALIDA.write_text(json.dumps(OBS, ensure_ascii=False, indent=1), encoding="utf-8")


def textos_map(g: Path):
    d = json.loads((g / "www/data/Map001.json").read_text(encoding="utf-8"))
    ev = d["events"][1]["pages"][0]["list"]
    return [e["parameters"][0] for e in ev if e["code"] == 401], d


def mapa_original(tmp_path):
    return None


def test_01_rpgmaker_camino_feliz(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    antes = L.arbol_hash(g)
    rc, out, dt = L.ejecutar(g, servidor)
    assert rc == 0, out[-800:]
    textos, d = textos_map(g)
    assert textos[0] == "\\C[2]¡Hola\\C[0], \\N[1]! ¿Cómo estás hoy?"
    assert d["displayName"] == "Aldea Vieja"
    assert d["events"][1]["pages"][0]["list"][-2]["parameters"] == ["$gameVariables.setValue(1, 5)"]   # script intacto
    # el .bak es identico al original byte a byte
    assert L.arbol_hash(g)["www/data/Map001.json.bak"] == antes["www/data/Map001.json"]
    # que ha dejado el programa en la carpeta del juego
    nuevos = sorted(set(L.arbol_hash(g)) - set(antes))
    OBS["archivos_nuevos_en_carpeta_del_juego"] = nuevos
    OBS["llamadas_ollama_camino_feliz"] = fo.Estado.llamadas
    OBS["desconocidos_dic"] = fo.Estado.unknown


def test_02_segunda_ejecucion_usa_cache(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    L.ejecutar(g, servidor)
    n1 = fo.Estado.llamadas
    h1 = L.arbol_hash(g)
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0
    assert fo.Estado.llamadas == n1, "la segunda ejecucion no debe volver a pedir nada al modelo"
    assert not {k for k, v in L.arbol_hash(g).items() if h1.get(k) != v and k.startswith("www/")}
    OBS["segunda_ejecucion_llamadas_nuevas"] = fo.Estado.llamadas - n1
    OBS["segunda_ejecucion_cambia_ficheros_del_juego"] = {k: 1 for k, v in L.arbol_hash(g).items()
                                                          if h1.get(k) != v and not k.startswith(".")}
    OBS["segunda_ejecucion_resumen"] = out.strip().splitlines()[-3:]


def test_03_modelo_malo_modo_bad(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    rc, out, dt = L.ejecutar(g, servidor, modo="bad")
    textos, d = textos_map(g)
    OBS["bad_rc"] = rc
    OBS["bad_textos_finales"] = textos
    OBS["bad_resumen"] = [l for l in out.splitlines() if "Listo" in l or "sin traducir" in l or "revis" in l.lower()][:8]
    OBS["bad_numero_alterado_escrito"] = "Has encontrado 10 monedas de oro." in textos
    OBS["bad_honorifico_perdido_escrito"] = "Gracias, Tanaka, por ayudarme." in textos
    OBS["bad_censura_escrita"] = "¡Por favor, cállate!" in textos
    OBS["bad_latam_o_nombre_escrito"] = any("celular" in t or "Nadina" in t for t in textos)
    assert rc == 3
    for i in (2, 3, 4):   # cifra, honorifico y censura: se queda el original
        assert textos[i] == L.FRASES_RPGM[i]
    assert textos[1].startswith("Estoy bien")   # latinismos: solo aviso, se guarda
    assert "3 textos conservan el original" in out
    log = (g / "fallos.log").read_text(encoding="utf-8")
    assert "[no guardada] Has encontrado 10 monedas de oro." in log
    OBS["bad_che_escrito"] = any("che." in t for t in textos)


MODOS = ["droptags", "duptags", "refuse", "english", "inventtag", "cjkleak", "think", "fence", "garbage", "nonstr", "skipkeys"]


@pytest.mark.parametrize("modo", MODOS)
def test_04_modos_de_fallo_del_modelo(servidor, tmp_path, modo):
    g = L.crear_rpgm(tmp_path)
    antes = L.arbol_hash(g)
    rc, out, dt = L.ejecutar(g, servidor, "--timeout", "20", "--timeout-una", "20", modo=modo, timeout=170)
    d = {}
    try:
        textos, d = textos_map(g)
        json.loads((g / "www/data/Map001.json").read_text(encoding="utf-8"))
        valido = True
    except Exception:
        textos, valido = [], False
    sucios = [t for t in textos if re.search(r"\[T\d|<b>|你好|I'm sorry|<think>|```", t)]
    OBS[f"modo_{modo}"] = {"rc": rc, "seg": round(dt, 1), "json_valido": valido, "textos_sucios": sucios,
                           "n_traducidos_ok": sum(1 for t in textos if t.startswith(("¡Hola", "Estoy", "Has ", "Gracias", "¿Dónde", "Nestor,"))),
                           "llamadas": fo.Estado.llamadas, "cola": out.strip().splitlines()[-2:]}
    assert valido
    assert not sucios, sucios
    if modo in ("think", "fence", "nonstr"):   # se limpia, o se pide linea por linea: se traduce todo
        assert rc == 0 and textos[2].startswith("Has ")
    if modo in ("english", "refuse", "garbage", "cjkleak"):   # nada aprovechable: todo intacto y pendiente
        assert rc == 3 and textos == L.FRASES_RPGM and L.arbol_hash(g)["www/data/Map001.json"] == antes["www/data/Map001.json"]


def test_05_ollama_caido_no_toca_nada(tmp_path):
    g = L.crear_rpgm(tmp_path)
    antes = L.arbol_hash(g)
    rc, out, dt = L.ejecutar(g, "http://127.0.0.1:9")
    OBS["ollama_caido"] = {"rc": rc, "mensaje": out.strip()[-300:], "ficheros_cambiados": L.arbol_hash(g) != antes}
    assert rc != 0 and L.arbol_hash(g) == antes


def test_06_ollama_muere_a_mitad(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    fo.Estado.caer_tras = 1
    rc, out, dt = L.ejecutar(g, servidor, "--timeout", "10", "--timeout-una", "10", timeout=170)
    ok = True
    for p in (g / "www/data").glob("*.json"):
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            ok = False
    OBS["ollama_muere_a_mitad"] = {"rc": rc, "seg": round(dt, 1), "todos_json_validos": ok, "cola": out.strip().splitlines()[-4:]}
    assert ok and rc == 2
    m = re.search(r"(\d+) aun sin traducir", out)
    assert m and int(m.group(1)) >= 5, "los textos a los que no se llego cuentan como pendientes"
    fo.Estado.caer_tras = None
    # al reanudar con Ollama sano se completa
    rc2, out2, _ = L.ejecutar(g, servidor)
    textos, _ = textos_map(g)
    OBS["ollama_muere_reanuda"] = {"rc": rc2, "primer_texto": textos[0]}
    assert rc2 == 0


def test_07_kill9_a_mitad(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    fo.Estado.retraso = 2.0
    home = tmp_path / "home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    p = subprocess.Popen([sys.executable, "-I", L.SRC, "--dir", str(g), "--url", servidor, "--model", L.MODELO,
                          "--no-instalar", "--memoria", str(tmp_path / "mem")], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, env=env)
    t0 = time.time()
    while time.time() - t0 < 30 and fo.Estado.llamadas < 2:
        time.sleep(0.2)
    p.kill()
    p.wait()
    fo.Estado.retraso = 0
    restos = [str(x.relative_to(g)) for x in g.rglob("*") if x.name.endswith((".tmp", ".part")) or ".tmp" in x.name]
    validos = True
    for x in (g / "www/data").glob("*.json"):
        try:
            json.loads(x.read_text(encoding="utf-8"))
        except Exception:
            validos = False
    OBS["kill9"] = {"llamadas_al_matar": fo.Estado.llamadas, "json_validos": validos, "restos_tmp": restos}
    assert validos
    rc, out, _ = L.ejecutar(g, servidor)
    textos, _ = textos_map(g)
    OBS["kill9_reanuda"] = {"rc": rc, "primer_texto": textos[0], "cola": out.strip().splitlines()[-2:]}
    assert rc == 0 and textos[0].startswith("\\C[2]¡Hola")


def test_08_json_corrupto(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    p = g / "www/data/Map001.json"
    corrupto = p.read_bytes()[:200]
    p.write_bytes(corrupto)
    rc, out, _ = L.ejecutar(g, servidor)
    OBS["json_corrupto"] = {"rc": rc, "map_intacto": p.read_bytes() == corrupto,
                            "items_traducido": "Poción" in (g / "www/data/Items.json").read_text(encoding="utf-8"),
                            "mensajes": [l for l in out.splitlines() if "Map001" in l][:4]}
    assert p.read_bytes() == corrupto
    assert rc == 3 and "Poción" in (g / "www/data/Items.json").read_text(encoding="utf-8")


def test_09_restaurar_todo(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    orig = (g / "www/data/Map001.json").read_bytes()
    L.ejecutar(g, servidor)
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", "todo", sin_defaults=False)
    OBS["restaurar_todo"] = {"rc": rc, "map_restaurado": (g / "www/data/Map001.json").read_bytes() == orig,
                             "salida": out.strip().splitlines()[-4:]}
    assert rc == 0 and (g / "www/data/Map001.json").read_bytes() == orig


def test_10_juego_actualizado_con_bak_viejo(servidor, tmp_path):
    """El desarrollador publica una version nueva: se copian sus archivos encima de los traducidos; el .bak sigue siendo el v1."""
    g = L.crear_rpgm(tmp_path)
    v1 = (g / "www/data/Map001.json").read_bytes()
    L.ejecutar(g, servidor)
    d = json.loads(v1)
    d["events"][1]["pages"][0]["list"].insert(1, {"code": 401, "indent": 0, "parameters": ["Hello there, "]})
    d["displayName"] = "Old Village"
    v2 = json.dumps(d, separators=(",", ":")).encode()
    (g / "www/data/Map001.json").write_bytes(v2)          # archivo nuevo del juego (en ingles)
    rc, out, _ = L.ejecutar(g, servidor)
    actual = (g / "www/data/Map001.json").read_bytes()
    bak = (g / "www/data/Map001.json.bak").read_bytes()
    assert rc == 0 and bak == v1 and (g / "www/data/Map001.json.bak2").read_bytes() == v2
    assert "Hola, " in textos_map(g)[0]
    OBS["juego_actualizado"] = {"rc": rc, "bak_sigue_siendo_v1": bak == v1, "bak_es_v2": bak == v2,
                                "actual_tiene_linea_nueva_traducida": b"Hola, " in actual,
                                "actual_es_v1_traducido_o_revertido": actual == v1,
                                "salida": [l for l in out.splitlines() if "bak" in l.lower() or "revert" in l.lower() or "Listo" in l][:6]}


def test_11_renpy(servidor, tmp_path):
    g = L.crear_renpy(tmp_path)
    antes = L.arbol_hash(g)
    rc, out, dt = L.ejecutar(g, servidor)
    nuevos = sorted(set(L.arbol_hash(g)) - set(antes))
    cambiados = sorted(k for k in antes if L.arbol_hash(g).get(k) != antes[k])
    OBS["renpy"] = {"rc": rc, "nuevos": nuevos, "cambiados": cambiados, "cola": out.strip().splitlines()[-6:],
                    "desconocidos": fo.Estado.unknown}
    tl = list((g / "game").rglob("tl/**/*.rpy"))
    OBS["renpy_tl_contenido"] = {str(p.relative_to(g)): p.read_text(encoding="utf-8")[:1500] for p in tl}
    assert rc == 0
    s = (g / "game/script.rpy").read_text(encoding="utf-8")
    for x in ("¡Hola, bienvenido al juego!", "{i}No te{/i} vayas todavía.", '"Ir al parque":', "jump park", "scene bg room",
              'play music "audio/theme.ogg"', "[player_name]", 'style_prefix "main_menu"', '_("Empezar partida")'):
        assert x in s, x
    assert (g / "game/script.rpy.bak").read_text(encoding="utf-8") == L.RPY


def test_12_zip_slip(servidor, tmp_path):
    g = tmp_path / "juego"
    g.mkdir()
    z = g / "dlc.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("data/ok.txt", "hola")
        zf.writestr("../../evil_relativo.txt", "x")
        zf.writestr("/tmp/evil_absoluto_omnibus.txt", "x")
        zf.writestr("..\\..\\evil_backslash.txt", "x")
    rc, out, _ = L.ejecutar(g, servidor, "--dry-run")
    rc, out, _ = L.ejecutar(g, servidor, "--solo", "zzz")
    fuera = [str(p) for p in tmp_path.parent.rglob("evil_*") if p.is_file()] + \
            ([ "/tmp/evil_absoluto_omnibus.txt"] if Path("/tmp/evil_absoluto_omnibus.txt").exists() else [])
    OBS["zip_slip"] = {"rc": rc, "escapes": fuera, "salida": [l for l in out.splitlines() if "zip" in l.lower() or "peligrosa" in l][:6],
                       "extraido": sorted(str(p.relative_to(g)) for p in g.rglob("*") if p.is_file())}
    assert not fuera


def _modulo(tmp_path, monkeypatch):
    import importlib.util
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    spec = importlib.util.spec_from_file_location("omn2", L.SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.parametrize("extra", [[], ["--dir", ""], ["--dir", ' "" ']])
def test_13_sin_dir_no_toca_nada(servidor, tmp_path, monkeypatch, extra):
    """Sin --dir el programa se para. SEGURIDAD: antes de lanzarlo se exige que no haya carpeta por defecto; si la hubiera
    (version antigua), lanzarlo podria traducir un juego real del equipo."""
    if _modulo(tmp_path, monkeypatch).DEFAULT_DIR:
        pytest.fail("hay una carpeta por defecto: no se lanza el programa")
    g = L.crear_rpgm(tmp_path / "a")
    antes = L.arbol_hash(tmp_path)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, "-I", L.SRC, "--no-instalar", "--url", servidor, "--model", L.MODELO, *extra],
                       capture_output=True, text=True, encoding="utf-8", env=env, timeout=30, cwd=str(g))
    salida = r.stdout + r.stderr
    assert r.returncode == 1 and "--dir" in salida and "Traceback" not in salida
    assert not re.search(r"(?i)users[\\/]|/home/", salida)
    assert L.arbol_hash(tmp_path) == antes and fo.Estado.llamadas == 0


def test_13b_help(tmp_path):
    env = dict(os.environ, HOME=str(tmp_path), USERPROFILE=str(tmp_path), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, "-I", L.SRC, "--help"], capture_output=True, text=True, encoding="utf-8", env=env,
                       timeout=30)
    assert r.returncode == 0 and "--proteger" in r.stdout
    assert not re.search(r"(?i)users[\\/]|/home/", r.stdout)


def test_14_privacidad_prompts(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    L.ejecutar(g, servidor)
    todo = json.dumps(fo.Estado.peticiones, ensure_ascii=False)
    assert fo.Estado.peticiones
    assert tmp_path.name not in todo and str(Path.home()) not in todo
    assert not re.search(r"(?i)users[\\/]|/home/", todo)
    assert not any("PROTECTED NAMES" in p.get("system", "") for p in fo.Estado.peticiones)   # nada de serie


@pytest.mark.parametrize("donde", ["memoria", "juego", "argumento", "ninguno"])
def test_14b_proteger_configurable(servidor, tmp_path, donde):
    """proteger.txt (en la memoria comun o en el juego) y --proteger siguen protegiendo los nombres que elija el usuario."""
    g = L.crear_rpgm(tmp_path)
    mem = tmp_path / "mem"
    mem.mkdir()
    extra = []
    if donde == "argumento":
        extra = ["--proteger", "Nestor"]
    elif donde != "ninguno":
        ((mem if donde == "memoria" else g) / "proteger.txt").write_text("# mis nombres\nNestor\n", encoding="utf-8")
    rc, out, _ = L.ejecutar(g, servidor, *extra, modo="acento", memoria=mem)
    assert rc == 0, out[-800:]
    protegido = any("PROTECTED NAMES" in p.get("system", "") and "Nestor" in p["system"] for p in fo.Estado.peticiones)
    assert protegido == (donde != "ninguno")
    linea = textos_map(g)[0][6]
    assert linea.startswith("Nestor," if donde != "ninguno" else "Néstor,")


def test_15_gdre_de_la_carpeta_del_juego_no_se_ejecuta(servidor, tmp_path):
    """Un .pck con scripts compilados hace que el programa busque GDRE: el que venga con el juego no se ejecuta."""
    from test_godot import construir
    g = L.crear_rpgm(tmp_path)
    (g / "juego.pck").write_bytes(construir(3, {"res://project.godot": b"config_version=5\n", "res://a.gdc": b"GDSC" + bytes(60)}))
    marca = tmp_path / "EJECUTADO.txt"
    for n in ("gdre_tools", "gdre_tools.x86_64", "gdre_tools.exe"):
        (g / n).write_text(f"#!/bin/sh\necho x > '{marca}'\nexit 1\n")
        (g / n).chmod(0o755)
    rc, out, _ = L.ejecutar(g, servidor, env_extra={"PATH": os.pathsep.join(["", ".", str(g), os.environ["PATH"]])})
    assert rc == 0, out[-800:]
    assert "hace falta GDRE Tools" in out and "por seguridad" in out.lower()
    assert not marca.exists()


def test_16_pck_truncado_no_aborta(servidor, tmp_path):
    import struct
    g = L.crear_rpgm(tmp_path)
    (g / "trunc.pck").write_bytes(b"GDPC" + struct.pack("<I", 3) + b"\0" * 8)
    rc, out, _ = L.ejecutar(g, servidor)
    OBS["pck_truncado"] = {"rc": rc, "traceback": "Traceback" in out}
    assert "Traceback" not in out and rc == 3
    assert textos_map(g)[0][2].startswith("Has ")   # el resto del juego se traduce


def test_17_ollama_colgado_y_http500(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path / "a")
    rc, out, dt = L.ejecutar(g, servidor, "--timeout", "3", "--timeout-una", "3", modo="hang", timeout=300)
    g2 = L.crear_rpgm(tmp_path / "b")
    rc2, out2, dt2 = L.ejecutar(g2, servidor, "--timeout", "5", modo="http500", timeout=300)
    OBS["colgado"] = {"rc": rc, "seg": round(dt)}
    OBS["http500"] = {"rc": rc2, "seg": round(dt2)}
    assert rc == 2 and rc2 == 2

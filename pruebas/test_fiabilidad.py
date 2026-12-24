"""Pruebas de la fase 3: validacion por trozos, traducciones dudosas, cache, copias por version, restaurar texto, Godot y
codigos de salida. Juegos sinteticos y Ollama simulado; no hace falta red."""
import importlib.util
import json
import os
import signal
import struct
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402

MAPA = "www/data/Map001.json"
ORO = "You found 100 gold coins."
ORO_MAL = "Has encontrado 10 monedas de oro."


@pytest.fixture(scope="module")
def servidor():
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


@pytest.fixture(autouse=True)
def _reset():
    fo.reset()


@pytest.fixture
def omn(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    spec = importlib.util.spec_from_file_location("omn_fia", L.SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def lista(g):
    return json.loads((g / MAPA).read_text(encoding="utf-8"))["events"][1]["pages"][0]["list"]


def textos(g):
    return [e["parameters"][0] for e in lista(g) if e["code"] == 401]


def editar(g, cambiar):
    """Cambia el mapa como lo haria el desarrollador o el usuario. cambiar(lista de comandos)."""
    p = g / MAPA
    d = json.loads(p.read_text(encoding="utf-8"))
    cambiar(d["events"][1]["pages"][0]["list"])
    p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return p.read_bytes()


# ------------------------------------------------------------------ 3.1 segmentos
@pytest.mark.parametrize("core,out,malo", [
    ("Hello", "Hola 你好", True), ("Hello", "Hello", True), ("Do not", "do not", True), ("Hello", "Hola", False),
    ("Eileen", "Eileen", False), ("OK", "OK", False), ("leave yet.", "leave yet.", True),
    ("Elena Smith", "Elena Smith", False), ("hotel", "hotel", False), ("你好朋友", "Hola, amigo", False), ("你好朋友", "你好朋友", True),
    ("I do not know what you mean.", "I do not know what you are saying.", True)])
def test_segmento_sin_traducir(omn, core, out, malo):
    assert omn.segmento_sin_traducir(core, out) is malo


@pytest.mark.parametrize("respuesta,esperado", [("Hola 你好", None), ("Hello", None), ("Hola", "{i}Hola{/i}")])
def test_por_segmentos(omn, respuesta, esperado):
    ctx = types.SimpleNamespace(tr=types.SimpleNamespace(una=lambda *a, **k: respuesta))
    assert omn.por_segmentos(ctx, "{i}Hello{/i}", omn.HANDLERS["renpy"].fmt, [], []) == esperado


def test_renpy_no_mezcla_idiomas(servidor, tmp_path):
    """Un trozo que el modelo no traduce deja la linea ENTERA en el original, no mitad y mitad."""
    g = L.crear_renpy(tmp_path)
    quitado = fo.SEG.pop("leave yet.")
    try:
        rc, out, _ = L.ejecutar(g, servidor, modo="droptags")   # pierde las etiquetas: obliga a ir trozo a trozo
    finally:
        fo.SEG["leave yet."] = quitado
    s = (g / "game/script.rpy").read_text(encoding="utf-8")
    assert "leave yet." in s and "Espera," not in s
    assert "Wait, [player_name]! {i}Do not{/i} leave yet." in s and rc == 3


# ------------------------------------------------------------------ 4.1 lineas a medio traducir
@pytest.mark.parametrize("src,out,malo", [
    ("Wait, [T0]! [T1]Do not[T2] leave yet.", "¡Espera, [T0]! [T1]No te[T2] leave yet.", True),
    ("Wait, [T0]! [T1]Do not[T2] leave yet.", "¡Espera, [T0]! [T1]No te[T2] vayas todavía.", False),
    ("I remember that quite well", "Recuerdo that bastante bien", True),
    ("My poor boy", "My pobre chico", True),
    ("Open the door. [T0] Come back soon", "Abre la puerta. [T0] Come back soon", True),
    ("[T0]Elena Smith[T1] is coming home", "[T0]Elena Smith[T1] viene a casa", False),
    ("Welcome to The Last Kingdom!", "¡Bienvenido a The Last Kingdom!", False),
    ("Where is the Lord of the Rings book?", "¿Dónde está el libro de Lord of the Rings?", False),
    ("Click the 'Dissolve' button now", "Pulsa ahora el botón 'Disolver'", False),
    ("Talk to me", "THáblame ahora", True),
    ("The hotel is near the bar", "El hotel está cerca del bar", False)])
def test_linea_a_medias(omn, src, out, malo):
    toks = ["x"] * src.count("[T")
    assert (omn.motivo_invalido(src, toks, out, omn.FMT_MARK) == "linea a medio traducir") is malo
    assert omn.cache_sospechosa(src, out) is malo      # el mismo criterio al aceptar y al releer la cache


def test_linea_a_medias_no_llega_al_juego(servidor, tmp_path):
    g = L.crear_renpy(tmp_path)
    quitado = fo.SEG.pop("leave yet.")
    try:
        rc, out, _ = L.ejecutar(g, servidor)
    finally:
        fo.SEG["leave yet."] = quitado
    s = (g / "game/script.rpy").read_text(encoding="utf-8")
    assert rc == 3 and "Wait, [player_name]! {i}Do not{/i} leave yet." in s
    assert "linea a medio traducir" in (g / "fallos.log").read_text(encoding="utf-8")


# ------------------------------------------------------------------ 3.2 y 3.3 dudosas y cache
def test_problemas_graves(omn):
    pg = omn.problemas_graves
    assert "cifras" in pg(ORO, ORO_MAL)
    assert "honorifico" in pg("Thank you, Tanaka-san.", "Gracias, Tanaka.")
    assert "censura" in pg("Shut the fuck up!", "¡Cállate, por favor!")
    assert pg(ORO, "Has encontrado cien monedas de oro.") == ""
    assert pg("Where is my phone?", "¿Dónde está mi celular?") == ""     # latinismo: solo aviso
    assert pg("Damn", "Damn") == ""                                     # sin cambios: no es una traduccion dudosa


def test_no_estricto_guarda_como_antes(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    rc, out, _ = L.ejecutar(g, servidor, "--no-estricto", modo="bad")
    assert rc == 0 and ORO_MAL in textos(g) and "conservan el original" not in out
    n = fo.Estado.llamadas
    rc, out, _ = L.ejecutar(g, servidor, "--no-estricto", modo="bad")
    assert rc == 0 and fo.Estado.llamadas == n       # con la opcion, la cache tampoco las descarta


def test_lo_dudoso_ya_escrito_se_rehace(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    L.ejecutar(g, servidor, "--no-estricto", modo="bad")
    assert ORO_MAL in textos(g)
    rc, out, _ = L.ejecutar(g, servidor)
    t = textos(g)
    assert t[2] == "Has encontrado 100 monedas de oro." and "Tanaka-san" in t[3] and "puta" in t[4]
    assert rc == 0
    n = fo.Estado.llamadas
    L.ejecutar(g, servidor)
    assert fo.Estado.llamadas == n      # se rehace una sola vez


def test_lo_dudoso_ya_escrito_vuelve_al_original(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    L.ejecutar(g, servidor, "--no-estricto", modo="bad")
    rc, out, _ = L.ejecutar(g, servidor, modo="bad")
    assert rc == 3 and textos(g)[2:5] == L.FRASES_RPGM[2:5] and "devueltas al original" in out
    assert not list(g.rglob("*.bak2"))
    # tras MAX_INTENTOS ya no se piden, pero la ejecucion sigue sin ser completa
    L.ejecutar(g, servidor, modo="bad")
    n = fo.Estado.llamadas
    rc, out, _ = L.ejecutar(g, servidor, modo="bad")
    assert rc == 3 and fo.Estado.llamadas == n


def test_correccion_a_mano_manda(servidor, tmp_path):
    """Una correccion del usuario no se descarta aunque no pase el control estricto."""
    g = L.crear_rpgm(tmp_path)
    L.ejecutar(g, servidor)
    mia = "Has encontrado un montón de monedas."

    def cambiar(ls):
        for e in ls:
            if e["code"] == 401 and e["parameters"][0].startswith("Has encontrado"):
                e["parameters"][0] = mia
    editar(g, cambiar)
    for _ in range(2):
        rc, out, _ = L.ejecutar(g, servidor)
        assert rc == 0 and mia in textos(g)
    assert not list(g.rglob("*.bak2"))      # tampoco se confunde con una version nueva del juego


def test_cache_ambigua_no_cruza_lineas(omn, tmp_path):
    """'10 monedas' es correcta para 10 y mala para 100: la mala se descarta sin arrastrar a la buena."""
    j = tmp_path / "juego"
    j.mkdir()
    (j / omn.CACHE_NAME).write_text(json.dumps({"You found 10 gold coins.": ORO_MAL, ORO: ORO_MAL}), encoding="utf-8")
    mem = omn.Memoria(None, j, True, True)
    ctx = omn.Ctx(None, j, types.SimpleNamespace(batch=0, model="m", reintentar_todo=False), mem)
    assert ctx.cache == {"You found 10 gold coins.": ORO_MAL} and ORO_MAL not in ctx.purgadas


# ------------------------------------------------------------------ 3.4 restaurar texto
@pytest.mark.parametrize("que", ["texto", "todo"])
def test_restaurar_rpgmaker(servidor, tmp_path, que):
    g = L.crear_rpgm(tmp_path)
    antes = {k: v for k, v in L.arbol_hash(g).items() if k.startswith("www/")}
    L.ejecutar(g, servidor)
    traducido = (g / MAPA).read_bytes()
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", que, "--dry-run")
    assert rc == 0 and (g / MAPA).read_bytes() == traducido
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", que)
    ahora = L.arbol_hash(g)
    assert rc == 0 and all(ahora[k] == v for k, v in antes.items())
    assert (g / (MAPA + ".antes_de_restaurar")).read_bytes() == traducido
    rc, out, _ = L.ejecutar(g, servidor)      # y se puede volver a traducir
    assert rc == 0 and (g / MAPA).read_bytes() == traducido


def test_restaurar_renpy(servidor, tmp_path):
    g = L.crear_renpy(tmp_path)
    (g / "game/script.rpyc").write_bytes(b"compilado")
    L.ejecutar(g, servidor)
    assert not (g / "game/script.rpyc").exists()
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", "texto")
    assert rc == 0 and (g / "game/script.rpy").read_text(encoding="utf-8") == L.RPY
    assert (g / "game/script.rpyc").read_bytes() == b"compilado"


def test_restaurar_unity_no_toca_el_texto(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    L.ejecutar(g, servidor)
    antes = (g / MAPA).read_bytes()
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar")
    assert rc == 0 and (g / MAPA).read_bytes() == antes and "--restaurar texto" in out


def test_restaurar_sin_copias(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", "texto")
    assert rc == 0 and "no hay nada que restaurar" in out and "NUNCA" not in out


def test_restaurar_con_fallo(servidor, tmp_path):
    """Un archivo que no se puede devolver: codigo 3, los demas se restauran y al repetir se completa."""
    g = L.crear_rpgm(tmp_path)
    antes = {k: v for k, v in L.arbol_hash(g).items() if k.startswith("www/")}
    L.ejecutar(g, servidor)
    traducido, estorbo = (g / MAPA).read_bytes(), g / (MAPA + ".tmp")
    estorbo.mkdir()                          # impide preparar el cambio, en Linux y en Windows
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", "texto", "--dry-run")
    assert rc == 0, out
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", "texto")
    assert rc == 3 and "1 archivos NO se han podido restaurar: " + Path(MAPA).name in out, out
    ahora = L.arbol_hash(g)
    assert (g / MAPA).read_bytes() == traducido and all(ahora[k] == v for k, v in antes.items() if k != MAPA)
    estorbo.rmdir()
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", "texto")
    assert rc == 0 and L.arbol_hash(g)[MAPA] == antes[MAPA] and "NO se han podido" not in out


def test_restaurar_sin_la_copia_de_un_paquete(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    p = g / "datos.unity3d"
    p.write_bytes(b"traducido")
    (g / ".omnibus_cambios.json").write_text(json.dumps({"cambios": [{"asset": str(p), "bak": str(p) + ".bak"}]}), encoding="utf-8")
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar")
    assert rc == 3 and "ya no existe" in out and p.read_bytes() == b"traducido", out


# ------------------------------------------------------------------ 3.5 version nueva del juego
def test_version_nueva(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    v1 = (g / MAPA).read_bytes()
    L.ejecutar(g, servidor)
    (g / MAPA).write_bytes(v1)
    v2 = editar(g, lambda ls: ls.insert(1, {"code": 401, "indent": 0, "parameters": ["Hello there, "]}))
    rc, out, _ = L.ejecutar(g, servidor, "--dry-run")
    assert "se guardaria otra copia" in out and not list(g.rglob("*.bak2"))
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0 and "version nueva del juego" in out
    assert (g / (MAPA + ".bak")).read_bytes() == v1 and (g / (MAPA + ".bak2")).read_bytes() == v2
    rc, out, _ = L.ejecutar(g, servidor)       # no se acumulan copias ni avisos
    assert "version nueva" not in out and "no coincide con su .bak" not in out and not list(g.rglob("*.bak3"))
    L.ejecutar(g, servidor, "--restaurar", "texto")
    assert (g / MAPA).read_bytes() == v2       # se vuelve a la version actual, no a la vieja


def test_version_nueva_con_etiquetas_distintas(servidor, tmp_path):
    """Mismo numero de textos pero otras etiquetas: antes se 'reparaba' con la linea de la version vieja."""
    g = L.crear_rpgm(tmp_path)
    v1 = (g / MAPA).read_bytes()
    L.ejecutar(g, servidor)
    (g / MAPA).write_bytes(v1)

    def cambiar(ls):
        ls[2]["parameters"][0] = "\\C[3]I do not know what you mean.\\C[0]"
    editar(g, cambiar)
    rc, out, _ = L.ejecutar(g, servidor)
    assert textos(g)[1] == "\\C[3]No sé a qué te refieres.\\C[0]" and rc == 0


def test_traduccion_a_medias_no_es_version_nueva(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    L.ejecutar(g, servidor, modo="skipkeys")
    for f in list((tmp_path / "mem").rglob("*")) + list(g.glob(".omnibus*/**/*")) + list(g.glob(".traducciones.cache")):
        if f.is_file():
            f.unlink()      # sin memoria ni cache: solo queda el contenido
    rc, out, _ = L.ejecutar(g, servidor)
    assert not list(g.rglob("*.bak2")) and "version nueva" not in out


def test_no_backup_no_guarda_copias(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    v1 = (g / MAPA).read_bytes()
    L.ejecutar(g, servidor)
    (g / MAPA).write_bytes(v1)
    editar(g, lambda ls: ls.insert(1, {"code": 401, "indent": 0, "parameters": ["Hello there, "]}))
    L.ejecutar(g, servidor, "--no-backup")
    assert not list(g.rglob("*.bak2"))


# ------------------------------------------------------------------ 3.6 Godot
@pytest.mark.parametrize("datos", [
    b"GDPC", b"GDPC" + struct.pack("<I", 3), b"GDPC" + struct.pack("<I", 1) + b"\0" * 8,
    b"GDPC" + struct.pack("<4I", 3, 4, 4, 0) + struct.pack("<IQ", 2, 128) + struct.pack("<Q", 2**64 - 1) + bytes(64)])
def test_pck_danado_es_pckerror(omn, tmp_path, datos):
    p = tmp_path / "x.pck"
    p.write_bytes(datos)
    with pytest.raises(omn.PckError):
        omn.Pck(p)


def test_pck_que_no_es_de_godot_no_cuenta_como_omitido(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    (g / "audio.pck").write_bytes(b"AKPK" + bytes(200))
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0


# ------------------------------------------------------------------ 3.7 codigos de salida
def test_dry_run_no_escribe_ni_llama(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    antes = L.arbol_hash(g)
    rc, out, _ = L.ejecutar(g, servidor, "--dry-run")
    assert rc == 0 and L.arbol_hash(g) == antes and fo.Estado.llamadas == 0 and "Pendientes: 1" in out


def test_argumento_desconocido_sigue_siendo_2(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    assert L.ejecutar(g, servidor, "--no-existe")[0] == 2


@pytest.mark.parametrize("ctrl_c", [False, pytest.param(True, marks=pytest.mark.skipif(
    os.name == "nt", reason="en Windows no se puede mandar Ctrl+C solo al programa"))])
def test_corte_mientras_escribe(servidor, tmp_path, ctrl_c):
    """Se corta cuando ya esta escribiendo archivos (no solo esperando al modelo): ninguno queda a medias."""
    g = L.crear_rpgm(tmp_path)
    base = (g / MAPA).read_text(encoding="utf-8")
    for i in range(2, 200):
        (g / f"www/data/Map{i:03d}.json").write_text(base, encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    p = subprocess.Popen([sys.executable, "-I", L.SRC, "--dir", str(g), "--url", servidor, "--model", L.MODELO, "--no-instalar",
                          "--memoria", str(tmp_path / "mem")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    fin = time.time() + 60
    while time.time() < fin and p.poll() is None and len(list(g.rglob("*.bak"))) < 20:
        time.sleep(0.002)
    p.send_signal(signal.SIGINT) if ctrl_c else p.kill()
    p.communicate(timeout=60)
    assert len(list(g.rglob("*.bak"))) < 199, "termino antes de cortarlo: la prueba no demuestra nada"
    assert p.returncode == 3 if ctrl_c else p.returncode != 0
    for x in (g / "www/data").glob("*.json"):
        json.loads(x.read_text(encoding="utf-8"))
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0 and not list(g.rglob("*.tmp"))
    assert all("Aldea Vieja" in x.read_text(encoding="utf-8") for x in (g / "www/data").glob("Map*.json"))

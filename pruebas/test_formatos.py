"""Cada formato de texto de principio a fin, y las opciones que cambian de modelo o aprenden. Ollama simulado."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402

FINE, FINE_ES = "I am fine, thank you very much.", "Estoy bien, muchas gracias."
ORO, ORO_ES = "You found 100 gold coins.", "Has encontrado 100 monedas de oro."
SONRIE, SONRIE_ES = "She smiled at me and said nothing more.", "Me sonrió y no dijo nada más."


@pytest.fixture(scope="module")
def servidor():
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


@pytest.fixture(autouse=True)
def _reset():
    fo.reset()


def juego(tmp_path, nombre, contenido):
    p = tmp_path / "juego" / nombre
    p.parent.mkdir(parents=True)
    p.write_text(contenido, encoding="utf-8", newline="")
    return tmp_path / "juego", p


CASOS = {
    "naninovel": ("Text/DefaultUI.txt", f"; comentario\nMenu.New: New Game\nMenu.Start: Start Game\nMsg.Gold: {ORO}\nMsg.Fine: {FINE}\n",
                  f"; comentario\nMenu.New: Nueva partida\nMenu.Start: Empezar partida\nMsg.Gold: {ORO_ES}\nMsg.Fine: {FINE_ES}\n"),
    "xunity": ("Translation/es/Text/_Auto.txt", f'// nota\r\n{ORO}={ORO}\r\n{FINE}=\r\nNew Game=New Game\r\nr:"^x(.*)$"=y$1\r\n',
               f'// nota\r\n{ORO}={ORO_ES}\r\n{FINE}={FINE_ES}\r\nNew Game=Nueva partida\r\nr:"^x(.*)$"=y$1\r\n'),
    "po": ("lang/game.po", f'msgid ""\nmsgstr ""\n"Language: es\\n"\n\n#: a.gd:1\nmsgid "{ORO}"\nmsgstr ""\n\nmsgid "{FINE}"\nmsgstr "Ya hecho."\n',
           f'msgid ""\nmsgstr ""\n"Language: es\\n"\n\n#: a.gd:1\nmsgid "{ORO}"\nmsgstr "{ORO_ES}"\n\nmsgid "{FINE}"\nmsgstr "Ya hecho."\n'),
    "vntxt": ("script/ch1.txt", f'script main\nindex 1\n{{\n  Rose {FINE}\n  bg room\n}}\nindex 2\n{{\n  Nar {SONRIE}\n}}\n',
              f'script main\nindex 1\n{{\n  Rose {FINE_ES}\n  bg room\n}}\nindex 2\n{{\n  Nar {SONRIE_ES}\n}}\n'),
    "tsvidiomas": ("ui/lang.txt", f"Key\tJapanese\tEnglish\nk1\t始める\tStart Game\nk2\t金貨\t{ORO}\n",
                   f"Key\tJapanese\tEnglish\nk1\t始める\tEmpezar partida\nk2\t金貨\t{ORO_ES}\n"),
}


@pytest.mark.parametrize("nombre", list(CASOS))
def test_formato_de_texto(servidor, tmp_path, nombre):
    archivo, antes, despues = CASOS[nombre]
    g, p = juego(tmp_path, archivo, antes)
    rc, out, _ = L.ejecutar(g, servidor)
    assert f"[{nombre}]" in out, out[-1500:]
    assert p.read_bytes().decode("utf-8") == despues
    assert rc == 0 and p.with_name(p.name + ".bak").read_bytes().decode("utf-8") == antes
    n = fo.Estado.llamadas
    assert L.ejecutar(g, servidor)[0] == 0 and fo.Estado.llamadas == n
    assert L.ejecutar(g, servidor, "--restaurar", "texto")[0] == 0 and p.read_bytes().decode("utf-8") == antes


def test_utage(servidor, tmp_path):
    datos = {"rows": [{"id": "a1", "english": ORO, "message": "x"}, {"id": "a2", "english": "New Game"}]}
    g, p = juego(tmp_path, "tl/data.json", json.dumps(datos))
    rc, out, _ = L.ejecutar(g, servidor)
    d = json.loads(p.read_text(encoding="utf-8"))
    assert rc == 0 and [r["english"] for r in d["rows"]] == [ORO_ES, "Nueva partida"]
    assert d["rows"][0]["id"] == "a1" and d["rows"][0]["message"] == "x"


def test_json_desconocido(servidor, tmp_path):
    frases = [ORO, FINE, SONRIE, "Where did you put my phone, Nadine?", "The door opens slowly and the old man looks at you.",
              "I do not know what you mean."]
    g, p = juego(tmp_path, "data/story.json", json.dumps([{"id": f"line_{i}", "line": f, "sprite": "rose_happy"}
                                                          for i, f in enumerate(frases)]))
    rc, out, _ = L.ejecutar(g, servidor)
    d = json.loads(p.read_text(encoding="utf-8"))
    assert rc == 0 and d[0]["line"] == ORO_ES and d[2]["line"] == SONRIE_ES
    assert all(x["id"] == f"line_{i}" and x["sprite"] == "rose_happy" for i, x in enumerate(d))


# ------------------------------------------------------------------ varios modelos
def mapa(g):
    return (g / "www/data/Map001.json").read_text(encoding="utf-8")


def test_modelo_de_respaldo(servidor, tmp_path):
    """El principal se niega siempre: lo termina el de respaldo, y todos sus textos van seguidos."""
    g = L.crear_rpgm(tmp_path)
    fo.Estado.modo_por_modelo = {L.MODELO: "refuse"}
    rc, out, _ = L.ejecutar(g, servidor, "--modelo-respaldo", "respaldo:1b")
    assert rc == 0, out[-1500:]
    assert ORO_ES in mapa(g) and "I'm sorry" not in mapa(g)
    assert "pasan ahora al modelo de respaldo" in out
    usados = [p["model"] for p in fo.Estado.peticiones if p.get("prompt")]
    assert {L.MODELO, "respaldo:1b"} == set(usados)


def test_revisor(servidor, tmp_path):
    """El revisor mejora una linea; si estropea otra (pierde la cifra), se conserva la primera traduccion."""
    g = L.crear_rpgm(tmp_path)
    fo.Estado.revision = {FINE_ES: "Estoy muy bien, muchas gracias.", ORO_ES: "Has encontrado 10 monedas de oro."}
    rc, out, _ = L.ejecutar(g, servidor, "--revisar", "--modelo-revisor", "respaldo:1b")
    assert rc == 0 and "Estoy muy bien, muchas gracias." in mapa(g) and ORO_ES in mapa(g)


def test_modelo_por_idioma(servidor, tmp_path, monkeypatch):
    monkeypatch.setitem(fo.SEG, "こんにちは、元気ですか。", "Hola, ¿qué tal estás?")
    g = L.crear_rpgm(tmp_path, ["こんにちは、元気ですか。"])
    rc, out, _ = L.ejecutar(g, servidor, "--modelo-ja", "respaldo:1b")
    assert rc == 0 and "Hola, ¿qué tal estás?" in mapa(g)
    con = {p["model"] for p in fo.Estado.peticiones if "こんにちは" in p.get("prompt", "").rsplit("\n\n", 1)[-1]}
    assert "respaldo:1b" in con


# ------------------------------------------------------------------ memoria
def test_aprender_reutilizar_y_olvidar(servidor, tmp_path):
    """Una correccion a mano se aprende, se aplica en otro archivo y sobrevive a --olvidar-fallos."""
    g = L.crear_rpgm(tmp_path)
    L.ejecutar(g, servidor)
    p = g / "www/data/Map001.json"
    p.write_text(mapa(g).replace(ORO_ES, "¡Has hallado 100 monedas de oro!"), encoding="utf-8")
    nuevo = g / "www/data/Map002.json"
    nuevo.write_bytes((g / "www/data/Map001.json.bak").read_bytes())
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0
    assert "¡Has hallado 100 monedas de oro!" in mapa(g) and "¡Has hallado 100 monedas de oro!" in nuevo.read_text(encoding="utf-8")
    L.ejecutar(g, servidor, "--olvidar-fallos")
    (g / "www/data/Map003.json").write_bytes((g / "www/data/Map001.json.bak").read_bytes())
    L.ejecutar(g, servidor)
    assert "¡Has hallado 100 monedas de oro!" in (g / "www/data/Map003.json").read_text(encoding="utf-8")


def test_glosario(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    (g / "glosario.txt").write_text("gold coins = piezas de oro\n", encoding="utf-8")
    rc, out, _ = L.ejecutar(g, servidor)
    assert any("piezas de oro" in p.get("prompt", "") for p in fo.Estado.peticiones)      # llega al modelo
    assert "glosario no respetado" in (g / "fallos.log").read_text(encoding="utf-8")       # y se avisa si lo ignora


def test_cache_corrupta(servidor, tmp_path):
    g = L.crear_rpgm(tmp_path)
    (g / ".traducciones.cache").write_text("{esto no es json", encoding="utf-8")
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0 and "Cache ilegible" in out and ORO_ES in mapa(g)

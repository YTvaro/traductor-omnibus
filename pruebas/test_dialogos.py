"""Fallos vistos al traducir dialogos reales (N-08 a N-12 y N-17), reproducidos con frases y juegos sinteticos."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402

FINE, FINE_ES = "I am fine, thank you very much.", "Estoy bien, muchas gracias."
NUEVAS = {"Look out!": "¡Cuidado!", "yeah...": "sí...", "Indecision.": "Indecisión.",
          "We are back!~": "Ya hemos vuelto!~", "Why are they so": "Por qué son tan", "...?": "...?"}


@pytest.fixture(scope="module")
def omn():
    spec = importlib.util.spec_from_file_location("omn_dialogos", L.SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def servidor():
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


@pytest.fixture(autouse=True)
def _reset():
    fo.reset()


# ---------- N-08: una frase inglesa con ¡ o ¿ sigue sin traducir
@pytest.mark.parametrize("frase", ["Look out!", "You found the red key!", "Is this it?", "Look [T0]out!"])
def test_ingles_con_signo_de_apertura(omn, frase):
    con_signo = omn.arreglar_puntuacion(frase)
    assert con_signo != frase
    tokens = ["{w}"] * frase.count("[T0]")
    assert omn.motivo_invalido(frase, tokens, con_signo, omn.FMT_RENPY) == "igual al original"
    assert omn.cache_sospechosa(frase.replace("[T0]", "{w}"), con_signo.replace("[T0]", "{w}"))


def test_trozo_ingles_con_signo(omn):
    assert omn.linea_a_medias("Wait here. {w} Come back soon!", "Espera aquí. {w} ¡Come back soon!")


@pytest.mark.parametrize("frase", ["No!", "Elena!", "Elena Smith!", "Taxi!", "Mr. Smith?"])
def test_lo_que_se_escribe_igual_se_acepta(omn, frase):
    con_signo = omn.arreglar_puntuacion(frase)
    assert omn.motivo_invalido(frase, [], con_signo, omn.FMT_RENPY) is None and not omn.cache_sospechosa(frase, con_signo)


def test_yeah_en_la_cache_se_sigue_rehaciendo(omn):
    assert omn.cache_sospechosa("Oh yeah!", "¡Oh yeah!") and omn.cache_sospechosa("Okay then", "Okay, entonces")


# ---------- N-09 y N-10: que se considera ingles
@pytest.mark.parametrize("frase", ["Y-yeah...", "Y-y-yeah...", "Y-yes!", "Y-you...", "Indecision", "Indecision.", "Mission", "Television",
                                   "Explosion"])
def test_es_ingles(omn, frase):
    assert omn.necesita_traduccion(frase, omn.FMT_VN)


@pytest.mark.parametrize("frase", ["Y-ya voy...", "S-sí, claro", "P-pero eso es mentira", "T-te quiero", "Q-qué dices", "Indecisión",
                                   "La misión ha terminado", "La mision ha terminado con exito", "Canción", "Decisiones importantes para ti"])
def test_es_castellano(omn, frase):
    assert not omn.necesita_traduccion(frase, omn.FMT_VN)


# ---------- N-11: adornos detras del signo
@pytest.mark.parametrize("t, esperado", [
    ("Ya hemos vuelto!~", "¡Ya hemos vuelto!~"), ("De verdad?~", "¿De verdad?~"), ("Hola!\u2665", "¡Hola!\u2665"),
    ("Hola!~ Qué tal?", "¡Hola!~ ¿Qué tal?"), ("Hola!\u266a\u2665 Vamos!", "¡Hola!\u266a\u2665 ¡Vamos!"),
    ("¡Hola!~", "¡Hola!~"), ("Te quiero~", "Te quiero~"), ("y ya está!~", "y ya está!~")])
def test_signos_con_adornos(omn, t, esperado):
    assert omn.arreglar_puntuacion(t) == esperado == omn.arreglar_puntuacion(esperado)


# ---------- N-12: marcas de las novelas visuales .txt
def test_marca_entera(omn):
    assert omn.mask("so \\pink...?", omn.FMT_VN)[1] == ["\\pink"]
    for t in ("\\iI know\\i that you want \\bthis\\b.", "\\iyou\\i", "One\\nand two", "so \\pink...?"):
        assert omn.unmask(*omn.mask(t, omn.FMT_VN)) == t
    assert omn.FMT_VN.tags("\\iyou\\i and \\bme\\b\\nthen") == ["\\i", "\\i", "\\b", "\\b", "\\n"]


# ---------- juegos completos
def crear_mapa(tmp_path, *frases):
    g = tmp_path / "juego"
    p = g / "www/data/Map001.json"
    p.parent.mkdir(parents=True)
    lista = [{"code": 401, "indent": 0, "parameters": [t]} for t in frases] + [{"code": 0, "indent": 0, "parameters": []}]
    p.write_text(json.dumps({"displayName": "", "events": [None, {"id": 1, "name": "e", "pages": [{"list": lista}]}]}), encoding="utf-8")

    def leer():
        return [c["parameters"][0] for c in json.loads(p.read_text(encoding="utf-8"))["events"][1]["pages"][0]["list"][:-1]]
    return g, p, leer


def test_juego_ingles_devuelto_queda_pendiente(servidor, tmp_path):
    g, _, leer = crear_mapa(tmp_path, "Look out!", FINE)
    rc, out, _ = L.ejecutar(g, servidor)      # el simulador no conoce "Look out!" y lo devuelve igual
    assert rc == 3 and leer() == ["Look out!", FINE_ES], out[-1500:]


def test_juego_con_lineas_malas_de_antes_se_arregla(servidor, tmp_path, monkeypatch):
    """Traducido con la version anterior: el archivo y la cache guardan '¡Look out!' como si fuera castellano."""
    g, p, leer = crear_mapa(tmp_path, "Look out!", FINE)
    original = p.read_bytes()
    L.ejecutar(g, servidor)
    p.write_text(p.read_text(encoding="utf-8").replace("Look out!", "¡Look out!"), encoding="utf-8")
    cache = next(g.rglob(".traducciones.cache"))
    d = json.loads(cache.read_text(encoding="utf-8"))
    d["Look out!"] = "¡Look out!"
    cache.write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setitem(fo.SEG, "Look out!", NUEVAS["Look out!"])
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0 and leer() == ["¡Cuidado!", FINE_ES], out[-1500:]
    assert p.with_name(p.name + ".bak").read_bytes() == original


def test_juego_palabras_que_se_saltaban(servidor, tmp_path, monkeypatch):
    for k, v in NUEVAS.items():
        monkeypatch.setitem(fo.SEG, k, v)
    g, _, leer = crear_mapa(tmp_path, "Y-yeah...", "Indecision.", "We are back!~", FINE)
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0 and leer() == ["S-sí...", "Indecisión.", "¡Ya hemos vuelto!~", FINE_ES], out[-1500:]


@pytest.mark.parametrize("antes", [False, True])
def test_novela_visual_con_marca(servidor, tmp_path, monkeypatch, antes):
    """antes=True: la version anterior habia traducido 'ink', el trozo que dejaba suelto."""
    for k, v in NUEVAS.items():
        monkeypatch.setitem(fo.SEG, k, v)
    p = tmp_path / "juego/script/ch1.txt"
    p.parent.mkdir(parents=True)
    texto = f"script main\nindex 1\n{{\n  Rose Why are they so \\pink...?\n  bg room\n}}\nindex 2\n{{\n  Nar {FINE}\n}}\n"
    p.write_text(texto, encoding="utf-8", newline="\n")
    g = tmp_path / "juego"
    if antes:
        L.ejecutar(g, servidor)
        t = p.read_text(encoding="utf-8")
        mala = "¿Por qué son tan \\ptinta...?"
        p.write_text(t.replace("¿Por qué son tan \\pink...?", mala), encoding="utf-8", newline="\n")
        cache = next(g.rglob(".traducciones.cache"))
        d = json.loads(cache.read_text(encoding="utf-8"))
        d["Why are they so \\pink...?"] = mala
        cache.write_text(json.dumps(d), encoding="utf-8")
        rc, out, _ = L.ejecutar(g, servidor)      # primero vuelve al original y lo dice...
        assert rc == 3 and p.read_text(encoding="utf-8") == texto.replace(FINE, FINE_ES), out[-1500:]
    rc, out, _ = L.ejecutar(g, servidor)      # ...y despues se traduce
    t = p.read_text(encoding="utf-8")
    assert "Rose ¿Por qué son tan \\pink...?" in t and FINE_ES in t and "bg room" in t and rc == 0, (t, out[-2500:])


# ---------- N-17: palabras de los menus tomadas por nombres propios
ROPA = [a + " " + b for a in ("Red", "Blue", "Leather", "Buy", "Silk") for b in ("Skirt", "Pants", "Gloves")]
ROPA_ES = {"Red Skirt": "Falda roja", "Blue Pants": "Pantalones azules", "Leather Gloves": "Guantes de cuero"}


@pytest.mark.parametrize("texto, si", [("Red Skirt", True), ("Skirt", True), ("Potion of Health", True), ("Gloves (Black)", True),
                                       ("I love Nadine", False), ("Nadine smiled.", False), ("Wait, Nadine", False), ("100", False)])
def test_es_rotulo(omn, texto, si):
    assert omn.es_rotulo(texto) is si


def rellenar(monkeypatch):
    for k in ROPA:
        monkeypatch.setitem(fo.SEG, k, ROPA_ES.get(k, "Prenda de vestir"))


def test_menu_se_traduce_entero(servidor, tmp_path, monkeypatch):
    rellenar(monkeypatch)
    g, _, leer = crear_mapa(tmp_path, *ROPA, FINE)
    rc, out, _ = L.ejecutar(g, servidor)
    d = dict(zip(ROPA, leer()))
    assert rc == 0 and {k: d[k] for k in ROPA_ES} == ROPA_ES, out[-1500:]
    assert not any("NAMES in these lines" in p.get("prompt", "") for p in fo.Estado.peticiones)


def test_nombre_de_verdad_se_sigue_conservando(servidor, tmp_path, monkeypatch):
    """Sale dos veces en medio de una frase y ademas en rotulos: es un nombre."""
    frases = ["I really love you, Nadine.", "Where are you going, Nadine?"]
    for f in frases:
        monkeypatch.setitem(fo.SEG, f, fo.inventar(f))
    g, _, _ = crear_mapa(tmp_path, *frases, "Nadine", "Nadine Room", "Call Nadine", FINE)
    _, out, _ = L.ejecutar(g, servidor)
    assert "Nombres propios detectados" in out and "Nadine" in out.split("Nombres propios detectados")[1].splitlines()[0], out[-1500:]


def test_menu_ya_traducido_a_medias_se_rehace(servidor, tmp_path, monkeypatch):
    """La version anterior habia guardado 'Pants azules', en el archivo y en la cache. Se rehace una sola vez."""
    rellenar(monkeypatch)
    g, p, leer = crear_mapa(tmp_path, *ROPA, FINE)
    L.ejecutar(g, servidor)
    p.write_text(p.read_text(encoding="utf-8").replace("Pantalones azules", "Pants azules"), encoding="utf-8")
    cache = next(g.rglob(".traducciones.cache"))
    d = json.loads(cache.read_text(encoding="utf-8"))
    d["Blue Pants"] = "Pants azules"
    cache.write_text(json.dumps(d), encoding="utf-8")
    for f in [*g.rglob("exnombres.json"), *g.rglob("escrito.json")]:
        f.unlink()
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0 and leer()[ROPA.index("Blue Pants")] == "Pantalones azules", out[-1500:]
    _, out, _ = L.ejecutar(g, servidor)
    assert "se rehacen" not in out

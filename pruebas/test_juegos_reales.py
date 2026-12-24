"""Fallos vistos al pasar el traductor por juegos libres (N-20 a N-25), reproducidos con frases y juegos sinteticos."""
import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402


@pytest.fixture(scope="module")
def omn():
    spec = importlib.util.spec_from_file_location("omn_reales", L.SRC)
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


# ---------- N-20: escenas sueltas de Unity (la ida y vuelta completa esta en test_unity.py)
@pytest.mark.parametrize("ruta, si", [
    ("Juego_Data/level0", True), ("Juego_Data/level12", True), ("Juego_Data/mainData", True),
    ("Juego_Data/globalgamemanagers", True), ("otra/datos.unity3d", True),
    ("otra/level0", False), ("Juego_Data/level0.resS", False), ("Juego_Data/levels", False), ("Juego_Data/LICENSE", False)])
def test_que_es_un_paquete_de_unity(omn, ruta, si):
    assert omn.es_paquete_unity(Path(ruta)) is si


# ---------- N-21: controles del Input Manager
@pytest.mark.parametrize("campo, texto, interno", [
    ("scrollAxisName", "Mouse ScrollWheel", True), ("horizontalAxisName", "Mouse X", True), ("m_VerticalAxis", "Vertical", True),
    ("mText", "Mouse ScrollWheel", False), ("scrollAxisName", "Use the mouse wheel to zoom", False)])
def test_controles(omn, campo, texto, interno):
    assert omn._es_dato_interno(campo, texto) is interno


# ---------- N-22: vocabulario de serie de RPG Maker
DESCR = [f"[General Equipment] Increases Defense and Agility number {n}." for n in ("one", "two", "three", "four", "five", "six")]
MENU = {"Defense": "Defensa", "Agility": "Agilidad", "M.Attack": "Ataque mágico", "SE Volume": "Volumen de efectos",
        "Equipment": "Equipo"}


def crear_rpgm(tmp_path, monkeypatch):
    for d in DESCR:
        monkeypatch.setitem(fo.SEG, d, fo.inventar(d))
    for en, es in MENU.items():
        monkeypatch.setitem(fo.SEG, en, es)
    g = L.crear_rpgm(tmp_path)
    d = g / "www" / "data"
    (d / "Armors.json").write_text(json.dumps([None, *({"id": i, "name": "", "description": t, "note": ""}
                                                        for i, t in enumerate(DESCR, 1))]), encoding="utf-8")
    (d / "System.json").write_text(json.dumps({"gameTitle": "", "currencyUnit": "G", "equipTypes": ["", "Equipment"], "terms": {
        "params": ["Defense", "Agility", "M.Attack"], "messages": {"seVolume": "SE Volume"}}}), encoding="utf-8")
    return g, d / "System.json"


def menu(f):
    s = json.loads(f.read_text(encoding="utf-8"))
    return [*s["terms"]["params"], s["terms"]["messages"]["seVolume"], s["equipTypes"][1]]


def test_vocabulario_de_rpg_maker(servidor, tmp_path, monkeypatch):
    g, f = crear_rpgm(tmp_path, monkeypatch)
    _, out, _ = L.ejecutar(g, servidor)
    assert menu(f) == ["Defensa", "Agilidad", "Ataque mágico", "Volumen de efectos", "Equipo"], out[-2000:]
    antes, fo.Estado.llamadas = f.read_bytes(), 0
    _, out, _ = L.ejecutar(g, servidor)
    assert f.read_bytes() == antes and fo.Estado.llamadas == 0, out[-2000:]


def test_nombre_protegido_gana_al_vocabulario(servidor, tmp_path, monkeypatch):
    g, f = crear_rpgm(tmp_path, monkeypatch)
    L.ejecutar(g, servidor, "--proteger", "Agility")
    assert menu(f)[1] == "Agility"


def test_exnombres_una_vez_por_palabra(omn, tmp_path):
    """Un juego que ya paso por la version anterior tambien rehace las palabras que se han anadido ahora."""
    marca = tmp_path / "exnombres.json"
    marca.write_text('["Pants"]', encoding="utf-8")

    class Mem:
        j, escribe, propias = tmp_path, True, {}

        def _leer(self, f, defecto):
            return json.loads(f.read_text(encoding="utf-8")) if f.exists() else defecto

        def _escribir(self, f, d):
            f.write_text(json.dumps(d), encoding="utf-8")

    class C:
        mem, purgadas, values = Mem(), {}, set()
        cache = {"Blue Pants": "Pants azules", "More Defense": "Más Defense"}

        def guardar_cache(self):
            pass

    c = C()
    assert omn.rehacer_exnombres(c, {"Pants", "Defense"}) == 1 and list(c.cache) == ["Blue Pants"]
    assert json.loads(marca.read_text(encoding="utf-8")) == ["Defense", "Pants"]
    assert omn.rehacer_exnombres(c, {"Pants", "Defense"}) == 0


# ---------- N-23: juegos en portugues
PT = {"Você não pode entrar aqui agora.": "Ahora no puedes entrar aquí.",
      "Eu não sei onde ele está.": "No sé dónde está.",
      "Uma flor foi deixada na mesa.": "Han dejado una flor en la mesa.",
      "Ela também quer falar com você.": "Ella también quiere hablar contigo.",
      "Nós ainda não temos a chave.": "Todavía no tenemos la llave.",
      "Já possui a resposta?": "¿Ya tienes la respuesta?",
      "de passar por esse caminho.": "de pasar por ese camino.",
      "está cego!": "¡está ciego!"}


def crear_mapa(tmp_path, frases):
    d = tmp_path / "juego" / "www" / "data"
    d.mkdir(parents=True)
    f = d / "Map001.json"
    f.write_text(json.dumps({"displayName": "", "events": [None, {"id": 1, "pages": [{"list": [
        {"code": 401, "indent": 0, "parameters": [t]} for t in frases]}]}]}), encoding="utf-8")
    return tmp_path / "juego", f


def lineas(f):
    return [x["parameters"][0] for x in json.loads(f.read_text(encoding="utf-8"))["events"][1]["pages"][0]["list"]]


def test_juego_en_portugues(servidor, tmp_path, monkeypatch):
    for pt, es in PT.items():
        monkeypatch.setitem(fo.SEG, pt, es)
    g, f = crear_mapa(tmp_path, PT)
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0 and lineas(f) == list(PT.values()), out[-2000:]
    antes, fo.Estado.llamadas = f.read_bytes(), 0
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0 and f.read_bytes() == antes and fo.Estado.llamadas == 0, out[-2000:]


@pytest.mark.parametrize("frase", list(PT.values()) + [
    "Quiero saber cuándo llega.", "Vamos a casa esta noche.", "Mira por la ventana.", "Eran las tres de la mañana.",
    "Se quedaron sin comida hace tres dias.", "No tengo nada para ti."])
def test_el_castellano_no_se_toma_por_portugues(omn, frase):
    assert not omn.necesita_traduccion(frase, omn.FMT_RPGM)


def test_castellano_en_un_juego_que_no_es_portugues(servidor, tmp_path):
    frases = ["Vamos a casa esta noche.", "Mira por la ventana, por favor.", "para pasar por ese camino."]
    g, f = crear_mapa(tmp_path, frases)
    rc, _, _ = L.ejecutar(g, servidor)
    assert rc == 0 and lineas(f) == frases and fo.Estado.llamadas == 0


# ---------- N-24: nombres compuestos y siglas
@pytest.mark.parametrize("original, traduccion, a_medias", [
    ("Added it to my To-Do list!", "¡Lo he añadido a mi lista To-Do!", False),
    ("Back to IT fundamentals!", "¡De vuelta a los fundamentos de IT!", False),
    ("But you ARE a junior, and NOT a boss.", "Pero ARE un junior, y NOT un jefe.", True),
    ("Added it to my To-Do list and left.", "Lo he añadido a mi lista To-Do and me fui.", True),
    ("I remember that well.", "Recuerdo that bastante bien.", True)])
def test_nombres_copiados(omn, original, traduccion, a_medias):
    assert omn.linea_a_medias(original, traduccion) is a_medias
    assert omn.cache_sospechosa(original, traduccion) is a_medias


def test_nombre_protegido_que_es_palabra_inglesa(omn, monkeypatch):
    assert omn.linea_a_medias("Will is waiting for you.", "Will te está esperando.")
    monkeypatch.setattr(omn, "PROTEGIDOS", {"Will"})
    assert not omn.linea_a_medias("Will is waiting for you.", "Will te está esperando.")


# ---------- N-25: trazados de una fuente de iconos
@pytest.mark.parametrize("texto, trazado", [
    ("M938.667 469.333h-170.667c-18.731 0-34.645 12.075-40.491 29.184z", True), ("M213.333 682.667h-42.667v-426.667", True),
    ("Meet me at 10, 12 or 14.", False), ("M16 and M4 rifles", False), ("Max HP 100, 200, 300", False)])
def test_trazado(omn, texto, trazado):
    assert (omn.TRAZADO_RE.fullmatch(texto) is not None) is trazado
    assert omn.necesita_traduccion(texto, omn.FMT_GEN) is not trazado


def test_trazado_muy_largo_no_se_atasca(omn):
    t = time.perf_counter()
    omn.TRAZADO_RE.fullmatch("M" + "1 2 3 4" * 20000 + "x")
    assert time.perf_counter() - t < 2

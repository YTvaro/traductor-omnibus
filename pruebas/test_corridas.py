"""Frases de Unity con una barra (N-26) y lineas que reciben la traduccion de la de al lado (N-27)."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402


@pytest.fixture
def omn():
    spec = importlib.util.spec_from_file_location("omn_corridas", L.SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def servidor():
    fo.reset()
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


# ---------- N-26: frase o ruta
@pytest.mark.parametrize("campo, texto, sale", [
    ("lines", "Heads up though, some of the girls here work 24/7, so they\u2019ll be expecting you.", True),
    ("lines", "The shop is open 24/7.", True), ("lines", "Open 24/7!", True),
    ("description", "Buy Gwen <b>From The Call App On Your Phone</b> ", True),
    ("description", "Buy Power For The Loyalty/Call App On Your Phone", True),
    ("lines", "Every Day You Will Get Paid Depending On\\r\\nHow Many Hours Your House Is Open", True),
    ("lines", "I've got the perfect plan for this. /n\nThank you", True), ("lines", "I have a plan.\\nThank you.", True),
    ("lines", "この店は年中無休/24時間営業です。", True),
    ("m_text", "On/Off", True), ("title", "Day / Night", True),
    ("ruta", "Assets/Scenes/View Still Images/Scenes Of The Day And Night.unity", False),
    ("m_text", "Assets/Scenes/Hall 1/(Redone) Kitchen.unity", False), ("s", "Hidden/Nature/Tree Creator Leaves Fast", False),
    ("text", "https://example.com/a b the you", False), ("s", "C:\\temp\\a la casa", False), ("s", "\\\\pc\\the files of you and me", False),
    ("path", "Characters/Black Cat", False), ("text", "Characters/Cat", False), ("s", "Images/Black Cat.png", False),
    ("s", "sprites\\new hats/Red Hat", False), ("s", "Sounds of the house in the night.wav", False)])
def test_frase_o_ruta(omn, campo, texto, sale):
    assert bool(omn.candidatos_mono({campo: texto})) is sale


# ---------- N-27: traducciones corridas
PARES = {
    "Do you want to buy 3 tickets for the show tonight?": "¿Quieres comprar 3 entradas para el espectáculo de esta noche?",
    "Gloria is waiting for you in the kitchen!": "¡Gloria te está esperando en la cocina!",
    "I lost my keys again...": "He vuelto a perder las llaves...",
    "The doctor said you must rest for at least two weeks before you go back to your work":
        "El doctor dijo que debes descansar al menos dos semanas antes de volver a tu trabajo",
    "Is this your first time here?": "¿Es tu primera vez aquí?",
    "Run away from that place right now!": "¡Huye de ese sitio ahora mismo!",
    "I took over this place after I won it at an auction. Nobody else had the idea to run it.":
        "Me quedé con este sitio tras ganarlo en una subasta. A nadie más se le ocurrió llevarlo.",
    "Great, take a look at the list of guests on the desk.": "Genial, echa un vistazo a la lista de huéspedes del escritorio.",
    "Won't someone help me with this table right now": "Que alguien me ayude con esta mesa ahora mismo",
    "Why did you do that to your sister?": "¿Por qué le has hecho eso a tu hermana?",
}
EN, ES = list(PARES), list(PARES.values())
CORRIDAS = ES[1:] + ES[-1:]


def crear(tmp_path):
    g = tmp_path / "juego"
    g.mkdir()
    f = g / "dialogo.json"
    f.write_text(json.dumps([{"english": t} for t in EN]), encoding="utf-8")
    return g, lambda: [x["english"] for x in json.loads(f.read_text(encoding="utf-8"))]


def ensenar(monkeypatch, traducciones):
    monkeypatch.setattr(fo, "SEG", {**fo.SEG, **dict(zip(EN, traducciones))})


def juego_corrido(tmp_path, url, monkeypatch):
    """Juego ya traducido en el que cada linea lleva la traduccion de la siguiente. Despues el modelo pasa a traducir bien."""
    g, leer = crear(tmp_path)
    ensenar(monkeypatch, CORRIDAS)
    L.ejecutar(g, url)
    assert leer() == CORRIDAS
    ensenar(monkeypatch, ES)
    return g, leer


def lanzar(omn, monkeypatch, tmp_path, g, url):
    """main() en este mismo proceso, para poder cambiarle una funcion."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["x", "--dir", str(g), "--url", url, "--model", L.MODELO, "--no-instalar"])
    try:
        return omn.main() or 0
    except SystemExit as e:
        return e.code or 0


def test_detecta_solo_lo_corrido(omn):
    assert omn.desplazadas(EN, ES) == [] and omn.desplazadas(EN, ES, omn.CAMBIO_LOTE) == []
    assert len(omn.desplazadas(EN[:-1], ES[1:])) >= 7
    assert len(omn.desplazadas(EN[1:], ES[:-1])) >= 7
    assert omn.desplazadas([], []) == [] and omn.desplazadas(["Hi"], ["Hola"]) == []
    assert omn.desplazadas(["Skirt", "Pants", "Red Dress"], ["Falda", "Pantalones", "Vestido rojo"], omn.CAMBIO_LOTE) == []


@pytest.mark.parametrize("salto", [0, 1])
def test_un_lote_corrido_se_repite_linea_a_linea(omn, servidor, tmp_path, monkeypatch, salto):
    ensenar(monkeypatch, ES)
    lotes = []

    def corrido(self, items, *a, **k):   # el modelo se salta una linea y la ultima clave no llega
        v = [PARES[t] for t in items.values()]
        lotes.append(len(v))
        return dict(zip(items, v[:salto] + v[salto + 1:]))
    monkeypatch.setattr(omn.Traductor, "lote", corrido)
    g, leer = crear(tmp_path)
    assert lanzar(omn, monkeypatch, tmp_path, g, servidor) == 0
    assert lotes and leer() == ES
    assert "quiza corridas" in (g / "fallos.log").read_text(encoding="utf-8")


def test_arregla_un_juego_ya_traducido_una_sola_vez(servidor, tmp_path, monkeypatch):
    g, leer = juego_corrido(tmp_path, servidor, monkeypatch)
    L.ejecutar(g, servidor, "--dry-run")
    assert leer() == CORRIDAS and not list(g.rglob("corridas.json"))
    rc, out, _ = L.ejecutar(g, servidor)
    assert "frase de al lado" in out and leer() == ES and rc == 0, out
    rc, out, _ = L.ejecutar(g, servidor)
    assert "frase de al lado" not in out and leer() == ES, out


def test_una_falsa_alarma_no_se_repite(servidor, tmp_path, monkeypatch):
    """Si el modelo insiste en las mismas traducciones, se rehacen una vez y se dejan en paz."""
    g, leer = juego_corrido(tmp_path, servidor, monkeypatch)
    ensenar(monkeypatch, CORRIDAS)
    assert "frase de al lado" in L.ejecutar(g, servidor)[1]
    assert "frase de al lado" not in L.ejecutar(g, servidor)[1]


def test_si_se_corta_se_termina_en_la_siguiente(omn, servidor, tmp_path, monkeypatch):
    """Corte despues de guardar la cache buena y antes de escribir el archivo del juego."""
    g, leer = juego_corrido(tmp_path, servidor, monkeypatch)
    escribir = omn.escritura_atomica

    def cortar(path, *a, **k):
        if Path(path).name == "dialogo.json":
            raise KeyboardInterrupt
        return escribir(path, *a, **k)
    monkeypatch.setattr(omn, "escritura_atomica", cortar)
    lanzar(omn, monkeypatch, tmp_path, g, servidor)
    assert leer() == CORRIDAS
    out = L.ejecutar(g, servidor)[1]
    assert leer() == ES, out


def test_no_toca_las_correcciones_a_mano(servidor, tmp_path, monkeypatch):
    g, leer = juego_corrido(tmp_path, servidor, monkeypatch)
    f = g / "dialogo.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    d[4]["english"] = "¿Vienes por primera vez?"
    f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    out = L.ejecutar(g, servidor)[1]
    assert leer() == ES[:4] + ["¿Vienes por primera vez?"] + ES[5:], out


def test_lo_que_no_se_puede_rehacer_vuelve_al_original(servidor, tmp_path, monkeypatch):
    g, leer = juego_corrido(tmp_path, servidor, monkeypatch)
    monkeypatch.setitem(fo.SEG, EN[3], EN[3])   # el modelo devuelve esta en ingles
    rc, out, _ = L.ejecutar(g, servidor)
    assert leer() == ES[:3] + [EN[3]] + ES[4:] and rc == 3, out

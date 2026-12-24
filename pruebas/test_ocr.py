"""Texto dentro de imagenes con una imagen sintetica y RapidOCR (se salta si faltan las dependencias; no usa red ni GPU)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("onnxruntime")
RapidOCR = pytest.importorskip("rapidocr").RapidOCR
Image = pytest.importorskip("PIL.Image")
from PIL import ImageDraw, ImageFont  # noqa: E402

FUENTES = ("arial.ttf", "DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/System/Library/Fonts/Helvetica.ttc")


def fuente(tam):
    for f in FUENTES:
        try:
            return ImageFont.truetype(f, tam)
        except OSError:
            continue
    pytest.skip("no hay ninguna fuente TrueType")


def leer(p):
    r = RapidOCR()(np.array(Image.open(p).convert("RGB")))
    return " ".join(r.txts or ())


@pytest.fixture(scope="module")
def servidor():
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


@pytest.fixture
def bloques(tmp_path, monkeypatch):
    import importlib.util
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    spec = importlib.util.spec_from_file_location("omn_ocr", L.SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return lambda *cajas: [b["t"] for b in m.bloques_ocr(
        [([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], t, 0.99) for x0, y0, x1, y1, t in cajas], 0.75)]


def test_parrafo_de_dos_lineas(bloques):
    assert bloques((50, 40, 390, 100, "The door opens"), (50, 105, 390, 165, "slowly today")) == ["The door opens slowly today"]


def test_linea_partida_en_dos_cajas(bloques):
    assert bloques((55, 42, 176, 94, "Start"), (180, 41, 330, 97, "Game")) == ["Start Game"]


def test_botones_cercanos(bloques):
    assert bloques((50, 40, 340, 98, "Start Game"), (50, 136, 390, 203, "Stay at home")) == ["Start Game", "Stay at home"]


@pytest.mark.parametrize("cajas, esperado", [
    # parrafo con mucho interlineado: la segunda linea sigue la frase
    ([(50, 40, 390, 100, "The door opens"), (50, 136, 390, 196, "slowly today")], ["The door opens slowly today"]),
    ([(50, 40, 390, 100, "Dear Maria,"), (50, 136, 390, 196, "Come home soon")], ["Dear Maria, Come home soon"]),
    # dos botones uno al lado del otro
    ([(50, 40, 250, 100, "Load Game"), (330, 40, 530, 100, "Save Game")], ["Load Game", "Save Game"]),
    # la caja de la derecha empieza un poco mas arriba, y hay una segunda linea debajo
    ([(180, 40, 330, 97, "opens"), (50, 42, 170, 98, "The door"), (50, 104, 330, 160, "slowly today")],
     ["The door opens slowly today"]),
    # un titulo grande no se une con el texto pequeno de al lado
    ([(50, 40, 250, 140, "Chapter"), (260, 80, 400, 110, "The beginning")], ["Chapter", "The beginning"]),
    ([(50, 40, 250, 100, "\u306f\u3058\u3081\u308b"), (50, 136, 250, 196, "\u3064\u3065\u304d\u304b\u3089")],
     ["\u306f\u3058\u3081\u308b", "\u3064\u3065\u304d\u304b\u3089"]),
    ([(50, 40, 170, 100, "\u306f\u3058"), (172, 40, 290, 100, "\u3081\u308b")], ["\u306f\u3058\u3081\u308b"]),
])
def test_agrupacion(bloques, cajas, esperado):
    assert bloques(*cajas) == esperado


@pytest.mark.parametrize("modo", ["RGB", "RGBA"])
def test_imagen_ida_y_vuelta(servidor, tmp_path, modo):
    fo.reset()
    g = L.crear_rpgm(tmp_path)
    p = g / "www/img/menu.png"
    p.parent.mkdir()
    im = Image.new(modo, (640, 400), (30, 40, 90) if modo == "RGB" else (30, 40, 90, 255))
    d = ImageDraw.Draw(im)
    d.text((60, 40), "Start Game", font=fuente(48), fill="white")
    d.text((60, 130), "Stay at home", font=fuente(48), fill="white")
    im.save(p)
    vacia = g / "www/img/fondo.png"
    Image.new("RGB", (200, 200), (10, 90, 10)).save(vacia)
    original, fondo = p.read_bytes(), vacia.read_bytes()
    assert "Start" in leer(p)
    rc, out, _ = L.ejecutar(g, servidor, "--imagenes", "--ocr-motor", "rapid", timeout=170)
    assert rc == 0 and "1 traducidas" in out, out[-2500:]
    texto = leer(p)
    assert "partida" in texto and "casa" in texto and "Start" not in texto and "home" not in texto, texto
    with Image.open(p) as nueva:
        assert nueva.size == (640, 400) and nueva.mode == modo
        assert nueva.getpixel((5, 5))[:3] == (30, 40, 90)       # fuera del texto no cambia nada
    assert p.with_name("menu.png.bak").read_bytes() == original and vacia.read_bytes() == fondo
    n, traducida = fo.Estado.llamadas, p.read_bytes()
    rc, out, _ = L.ejecutar(g, servidor, "--imagenes", "--ocr-motor", "rapid", timeout=170)
    assert rc == 0 and fo.Estado.llamadas == n and p.read_bytes() == traducida
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", "todo")
    assert rc == 0 and p.read_bytes() == original

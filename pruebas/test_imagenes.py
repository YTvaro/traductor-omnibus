"""Menus y botones que son imagenes: se buscan solos, se traducen y vuelven al juego. Imagenes SINTETICAS, OCR de verdad (RapidOCR)
y Ollama simulado."""
import importlib.util
import io
import json
import struct
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("onnxruntime")
pytest.importorskip("rapidocr")
from PIL import Image, ImageDraw  # noqa: E402
from test_ocr import fuente  # noqa: E402

CLAVE = bytes(range(1, 17))
CAB = bytes.fromhex("5250474d560000000003010000000000")


@pytest.fixture(scope="module")
def omn():
    spec = importlib.util.spec_from_file_location("omn_img", L.SRC)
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


def boton(t, tam=(420, 110), formato="PNG"):
    im = Image.new("RGBA", tam, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((4, 4, tam[0] - 5, tam[1] - 5), 24, fill=(200, 60, 120, 255))
    if t:
        d.text((tam[0] / 2, tam[1] / 2), t, font=fuente(44), fill="white", anchor="mm", stroke_width=3, stroke_fill=(70, 10, 40))
    b = io.BytesIO()
    im.save(b, formato, **({"lossless": True} if formato == "WEBP" else {}))
    return b.getvalue()


def cifrar(d):
    return CAB + bytes(a ^ b for a, b in zip(d[:16], CLAVE)) + d[16:]


def stex(d):
    return b"GDST" + struct.pack("<4HII", 420, 0, 110, 0, 4, 0x7200000) + struct.pack("<II", 1, len(d) + 4) + b"WEBP" + d


def ctex(d):
    return (b"GST2" + struct.pack("<IIIII", 1, 420, 110, 0, 0) + bytes(12) + struct.pack("<IHHII", 2, 420, 110, 0, 5)
            + struct.pack("<I", len(d)) + d)


def pixeles(datos):
    return np.array(Image.open(io.BytesIO(datos)).convert("RGBA"))


def lee(m, datos):
    return " ".join(t for _, t, _ in m.LectorRapid().readtext(pixeles(datos)[..., :3])).lower()


def con_imagenes(tmp_path, **imagenes):
    g = L.crear_rpgm(tmp_path)
    d = g / "www/img/pictures"
    d.mkdir(parents=True)
    for n, t in imagenes.items():
        (d / f"{n}.png").write_bytes(boton(t))
    return g, d


@pytest.mark.parametrize("ext, envolver", [(".png_", cifrar), (".rpgmvp", cifrar), (".stex", stex), (".ctex", ctex), (".png", bytes)])
def test_envoltorios(omn, ext, envolver):
    d = boton("New Game", formato="WEBP" if "tex" in ext else "PNG")
    dentro, volver = omn.desenvolver_imagen(envolver(d), ext, CLAVE)
    assert dentro == d and volver(d) == envolver(d)
    assert omn.desenvolver_imagen(volver(d + bytes(8)), ext, CLAVE)[0] == d + bytes(8)
    assert ext == ".png" or omn.desenvolver_imagen(b"basura" * 20, ext, CLAVE) is None


def test_que_imagenes_se_miran(omn):
    no = omn.BuscadorImagenes.descartada
    assert all(map(no, ("ui_autoplay_jp", "menu_ru", "logo", "Atlas_1", "rock_n", "IconSet", "MadeWithMv"))) and no("Help01", "loc/zh-tw/help01.png")
    assert not any(map(no, ("newgame_idle", "button_tr"))) and not no("Help01", "naninovel/localization/en/help01.png")


def test_palabras_pegadas(omn):
    v = Counter({w: 9 for w in omn._PALABRAS_UI})
    casos = {"Notprepared": "Not prepared", "Bathroom": "Bathroom", "Mother'sRoom": "Mother's Room", "Xqzwvk": "Xqzwvk"}
    assert {t: omn.separar_pegadas(t, v) for t in casos} == casos


def test_linea_partida_por_el_ocr(omn):
    """Las cajas se pisan: es una sola linea aunque una sea mas alta que la otra."""
    r = [([(145, 18), (337, 26), (334, 86), (142, 77)], "Loading...", 0.96), ([(70, 28), (162, 28), (162, 73), (70, 73)], "Now", 1.0)]
    assert [b["t"] for b in omn.bloques_ocr(r, 0.5)] == ["Now Loading..."]


def test_rpgmaker_cifrado(servidor, omn, tmp_path):
    g = L.crear_rpgm(tmp_path)
    w = g / "www"
    s = w / "data/System.json"
    s.write_text(json.dumps({**json.loads(s.read_text()), "encryptionKey": CLAVE.hex(), "hasEncryptedImages": True}))
    for n, t in (("pictures/newgame_idle", "New Game"), ("pictures/bg", ""), ("characters/hero", "Load Game"),
                 ("pictures/menu_jp", "Load Game"), ("pictures/game_logo", "Load Game")):
        f = w / f"img/{n}.png_"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(cifrar(boton(t)))
    antes = L.arbol_hash(g)
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0 and "Imagenes: 1 traducidas" in out, out[-2500:]
    f = w / "img/pictures/newgame_idle.png_"
    nuevo = omn.desenvolver_imagen(f.read_bytes(), ".png_", CLAVE)[0]
    texto = lee(omn, nuevo)
    assert "nueva" in texto and "partida" in texto and "game" not in texto
    a, b = pixeles(boton("New Game")), pixeles(nuevo)
    assert (a[:, :30] == b[:, :30]).all() and (a[..., 3] == b[..., 3]).all()   # el boton no cambia, solo la letra
    d = L.arbol_hash(g)
    assert [k for k in antes if "img" in k and d[k] != antes[k]] == ["www/img/pictures/newgame_idle.png_"]
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0 and "Buscando texto" not in out and L.arbol_hash(g)["www/img/pictures/newgame_idle.png_"] == d[
        "www/img/pictures/newgame_idle.png_"], out
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", "todo")
    fin = L.arbol_hash(g)
    assert rc == 0 and all(fin[k] == antes[k] for k in antes)


def test_sin_imagenes_y_dry_run(servidor, tmp_path):
    g, d = con_imagenes(tmp_path, start="New Game")
    original = (d / "start.png").read_bytes()
    rc, out, _ = L.ejecutar(g, servidor, "--dry-run")
    assert rc == 0 and (d / "start.png").read_bytes() == original
    rc, out, _ = L.ejecutar(g, servidor, "--sin-imagenes")
    assert rc == 0 and "FASE 3" not in out and (d / "start.png").read_bytes() == original
    rc, out, _ = L.ejecutar(g, servidor)
    assert rc == 0 and (d / "start.png").read_bytes() != original, out


def test_si_se_acaba_el_tiempo_sigue_la_proxima_vez(servidor, omn, tmp_path, monkeypatch, capsys):
    g, d = con_imagenes(tmp_path, start="New Game", load="Load Game")

    class Reloj(omn.BuscadorImagenes):
        def mirar(self, rgba):
            self.fin = 0   # el tiempo se acaba con la primera
            return super().mirar(rgba)
    monkeypatch.setattr(omn, "BuscadorImagenes", Reloj)
    monkeypatch.setattr(omn, "MEM_GLOBAL", tmp_path / "mem")
    monkeypatch.setattr(sys, "argv", ["t", "--dir", str(g), "--url", servidor, "--model", L.MODELO, "--no-instalar", "--memoria",
                                      str(tmp_path / "mem")])
    originales = {p: p.read_bytes() for p in d.glob("*.png")}

    def cambiadas():
        return sum(p.read_bytes() != b for p, b in originales.items())
    with pytest.raises(SystemExit) as e:
        omn.main()
    assert e.value.code == 3 and cambiadas() == 1 and "limite de 40 minutos" in capsys.readouterr().out
    monkeypatch.undo()
    rc, out, _ = L.ejecutar(g, servidor, memoria=tmp_path / "mem")
    assert rc == 0 and cambiadas() == 2, out


def test_letra_que_no_se_separa(omn):
    """Sobre un dibujo del mismo color no se puede borrar el texto: la imagen se deja como estaba."""
    cv2 = pytest.importorskip("cv2")
    ruido = np.random.default_rng(1).integers(0, 255, (120, 400, 4), np.uint8)
    ruido[..., 3] = 255
    antes = ruido.copy()
    caja = [[40, 30], [360, 30], [360, 80], [40, 80]]
    b = omn.bloques_ocr([(caja, "Start Game", 0.99)], 0.9)[0]
    assert omn.borrar_bloque(cv2, np, ruido, b) is None and (ruido == antes).all()


def test_correccion_propia_manda(servidor, omn, tmp_path):
    g, d = con_imagenes(tmp_path, start="New Game")
    (g / "glosario.txt").write_text("New Game = Otra partida\n", encoding="utf-8")
    L.ejecutar(g, servidor)
    assert "New Game" in "".join(p.get("prompt", "") for p in fo.Estado.peticiones)   # no se usa el rotulo fijo


def test_godot(servidor, omn, tmp_path):
    from test_godot import construir
    nombre = "res://.import/{}.png-" + "a" * 32 + ".stex"
    g = tmp_path / "juego"
    g.mkdir()
    p = g / "juego.pck"
    p.write_bytes(construir(1, {"res://dialog.gd": b'extends Node\nvar l = ["Rose||Hello there, who is it?"]\n',
                                nombre.format("NEW GAME BUTTON"): stex(boton("New Game", formato="WEBP")),
                                nombre.format("hair_01"): stex(boton("", formato="WEBP"))}))
    original = p.read_bytes()
    _, out, _ = L.ejecutar(g, servidor)
    assert "Imagenes: 1 traducidas" in out, out[-2500:]
    q = omn.Pck(p)
    assert "nueva" in lee(omn, omn.desenvolver_imagen(q.leer(nombre.format("NEW GAME BUTTON")), ".stex")[0])
    assert q.leer(nombre.format("hair_01")) == stex(boton("", formato="WEBP"))
    traducido = p.read_bytes()
    L.ejecutar(g, servidor)
    assert p.read_bytes() == traducido
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar")
    assert rc == 0 and p.read_bytes() == original


def textura(nombre, datos, formato):
    """Objeto Texture2D (clase, estructura, datos) con la estructura que publica Unity para esa version."""
    from UnityPy.export.Texture2DConverter import image_to_texture2d
    from UnityPy.helpers import TypeTreeHelper
    from UnityPy.helpers.Tpk import get_typetree_node
    from UnityPy.helpers.UnityVersion import UnityVersion
    from UnityPy.streams import EndianBinaryWriter
    raiz = get_typetree_node(28, UnityVersion.from_str("2019.4.40f1"))

    def aplanar(n, nivel=0):
        return [(nivel, n.m_Type, n.m_Name, n.m_ByteSize, n.m_MetaFlag or 0)] + [x for h in n.m_Children for x in aplanar(h, nivel + 1)]

    def vacio(n):
        if n.m_Type in ("string", "TypelessData"):
            return "" if n.m_Type == "string" else b""
        if n.m_Children and n.m_Children[0].m_Type == "Array":
            return []
        return {h.m_Name: vacio(h) for h in n.m_Children} if n.m_Children else 0
    d, f = image_to_texture2d(Image.open(io.BytesIO(datos)), formato)
    w = EndianBinaryWriter(endian="<")
    TypeTreeHelper.write_typetree({**vacio(raiz), "m_Name": nombre, "m_Width": 420, "m_Height": 112, "m_CompleteImageSize": len(d),
                                   "m_TextureFormat": int(f), "m_MipCount": 1, "m_ImageCount": 1, "m_TextureDimension": 2,
                                   "image data": bytes(d)}, raiz, w)
    return 28, aplanar(raiz), w.bytes


@pytest.mark.parametrize("formato", [4, 12])   # RGBA32 y DXT5
def test_unity(servidor, omn, tmp_path, formato):
    unity = pytest.importorskip("test_unity")
    g, p = unity.crear(tmp_path, ".assets")
    p.write_bytes(unity.serializado([textura("Btn_A", boton("New Game", (420, 112)), formato),
                                     textura("Btn_B", boton("", (420, 112)), formato)]))
    original = p.read_bytes()
    _, out, _ = L.ejecutar(g, servidor, "--unity", "si")
    assert "Traceback" not in out and "Imagenes: 1 traducidas" in out, out[-2500:]

    def texturas():
        res = {}
        for o in unity.abrir(p).objects:
            if o.type.name == "Texture2D":
                b = io.BytesIO()
                t = o.read()
                t.image.save(b, "PNG")
                res[t.m_Name] = b.getvalue()
        return res
    r = texturas()
    assert "nueva" in lee(omn, r["Btn_A"]) and lee(omn, r["Btn_B"]) == ""
    traducido = p.read_bytes()
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si")
    assert p.read_bytes() == traducido and "buscando texto" not in out, out
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar")
    assert rc == 0 and p.read_bytes() == original


def test_sin_permiso_no_se_tocan(omn, monkeypatch, capsys):
    """Si falta el lector y no se puede instalar, avisa una vez, no instala nada y el resto sigue."""
    monkeypatch.setattr(omn, "PERMISOS", {})
    monkeypatch.setattr(omn, "_permiso", lambda clave, que: False)
    monkeypatch.setattr(omn.importlib.util, "find_spec", lambda n: None)
    monkeypatch.setattr(omn.subprocess, "run", lambda *a, **k: pytest.fail("no debe instalar nada"))
    args = omn.argparse.Namespace(ocr_motor="rapid", imagenes=False)
    assert omn.permisos_imagenes(args) is False
    assert "onnxruntime==" in capsys.readouterr().out
    assert omn.permisos_imagenes(args) is False and capsys.readouterr().out == ""

"""Juegos copiados o movidos (N-31), animaciones (N-32), paquetes .ab (N-33), guiones antiguos de Naninovel (N-34) y JSON con
varios idiomas (N-35). Todos los datos son SINTETICOS."""
import argparse
import importlib.util
import json
import shutil
import struct
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402

ARGS = argparse.Namespace(tipo="auto", no_backup=False, sin_typetree=False, reaplicar=False, compresion="auto")


@pytest.fixture
def omn(monkeypatch):
    spec = importlib.util.spec_from_file_location("omn_carpetas", L.SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "_generador_typetree", lambda *a: None)
    monkeypatch.setattr(m, "_paquete_ilegible", lambda env: False)
    return m


@pytest.fixture(scope="module")
def servidor():
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


# ---------- N-31: nunca se escribe fuera de la carpeta indicada
@pytest.fixture
def traducido(servidor, tmp_path):
    unity = pytest.importorskip("test_unity")
    fo.reset()
    g, p = unity.crear(tmp_path, ".assets")
    original = p.read_bytes()
    L.ejecutar(g, servidor, "--unity", "si")
    assert p.read_bytes() != original
    return g, p, original


def test_restaurar_una_copia_no_toca_el_otro_juego(servidor, traducido):
    g, p, original = traducido
    copia = g.with_name("copia")
    shutil.copytree(g, copia)
    antes = L.arbol_hash(g)
    rc, out, _ = L.ejecutar(copia, servidor, "--restaurar")
    assert rc == 0 and (copia / p.relative_to(g)).read_bytes() == original and L.arbol_hash(g) == antes, out


def test_reinyectar_en_una_copia_no_toca_el_otro_juego(servidor, traducido):
    g, p, original = traducido
    copia = g.with_name("copia")
    shutil.copytree(g, copia)
    q = copia / p.relative_to(g)
    bueno = q.read_bytes()
    for x in (p, q):
        x.write_bytes(original)
    antes = L.arbol_hash(g)
    rc, out, _ = L.ejecutar(copia, servidor, "--solo-reinyectar", "--reaplicar")
    assert rc == 0 and q.read_bytes() == bueno and L.arbol_hash(g) == antes, out


def test_restaurar_tras_mover_la_carpeta(servidor, traducido):
    g, p, original = traducido
    nueva = g.rename(g.with_name("otro nombre"))
    rc, out, _ = L.ejecutar(nueva, servidor, "--restaurar")
    assert rc == 0 and (nueva / p.relative_to(g)).read_bytes() == original and "NO se han podido" not in out, out


def test_cambios_de_otra_carpeta(omn, tmp_path):
    otra, base = tmp_path / "otra", tmp_path / "base"
    for d in (otra, base):
        (d / "A_Data").mkdir(parents=True)
        (d / "A_Data/x.assets").write_bytes(b"x")
    (otra / "solo.assets").write_bytes(b"x")
    cambios = [{"asset": str(otra / "A_Data/x.assets"), "bak": str(otra / "A_Data/x.assets.bak")}, {"asset": str(otra / "solo.assets"), "bak": ""}]
    (base / omn.CAMBIOS_JSON).write_text(json.dumps({"cambios": cambios}), encoding="utf-8")
    assert omn._leer_cambios(base)["cambios"] == [{"asset": str(base / "A_Data/x.assets"), "bak": str(base / "A_Data/x.assets.bak")}]


def test_rutas_relativas(omn, tmp_path, monkeypatch):
    """Con --dir relativo la ruta apuntada tambien lo es (../juego/x), y desde la copia seguia llevando al otro juego."""
    for d in ("juego/A_Data", "copia/A_Data"):
        (tmp_path / d).mkdir(parents=True)
        (tmp_path / d / "x.assets").write_bytes(b"x")
    monkeypatch.chdir(tmp_path / "copia")
    x = Path("A_Data/x.assets")
    for apuntada in ("../juego/A_Data/x.assets", "../../otro/juego/A_Data/x.assets", "juego/A_Data/x.assets", "A_Data/x.assets",
                     str(tmp_path / "juego/A_Data/x.assets")):
        assert omn._ruta_en(Path("."), apuntada) == x, apuntada
        assert omn._ruta_en(Path("../copia"), apuntada) == Path("../copia") / x, apuntada
    assert omn._ruta_en(Path("."), "../juego/falta.assets") is None and omn._ruta_en(Path(".."), "../../z/falta.assets") is None
    assert omn._ruta_en(Path("."), "falta.assets") == Path("falta.assets")   # aqui si: se avisa de que falta


def test_copia_de_un_juego_de_godot(servidor, tmp_path):
    import test_godot as godot
    g = tmp_path / "juego"
    g.mkdir()
    original = godot.construir(1)
    (g / "j.pck").write_bytes(original)
    fo.reset()
    L.ejecutar(g, servidor, modo="inventar")
    assert (g / "j.pck").read_bytes() != original
    copia = tmp_path / "copia"
    shutil.copytree(g, copia)
    antes = L.arbol_hash(g)
    rc, out, _ = L.ejecutar(copia, servidor, "--solo-reinyectar", "--reaplicar")
    assert rc == 0 and L.arbol_hash(g) == antes, out
    rc, out, _ = L.ejecutar(copia, servidor, "--restaurar")
    assert rc == 0 and (copia / "j.pck").read_bytes() == original and L.arbol_hash(g) == antes, out


def test_godot_no_sale_de_la_carpeta(omn, tmp_path):
    """Una copia a la que le falta el .pck no debe escribir en el del otro juego."""
    import test_godot as godot
    original = godot.construir(1)
    pck = tmp_path / "otro" / "j.pck"
    pck.parent.mkdir()
    pck.write_bytes(original)
    d = tmp_path / "copia/j.pck_godot"
    d.mkdir(parents=True)
    (d / "manifiesto.json").write_text(json.dumps({"asset": str(pck), "tam_origen": 1, "via": "propio", "inyectado": {}}), encoding="utf-8")
    gd = godot.ARCHIVOS["res://dialog.gd"]
    (d / "dialog.gd").write_bytes(gd.replace(b"Hello there", b"Hola"))
    (d / "dialog.gd.bak").write_bytes(gd)
    omn.reinyectar_godot(tmp_path / "copia", ARGS)
    assert pck.read_bytes() == original and [x.name for x in pck.parent.iterdir()] == ["j.pck"]


# ---------- N-32: animaciones
NOMBRES = ["Attack A", "Walk Left", "Idle Two", "Hit Back", "Jump Up", "Run Right"]
ESQUELETOS = {
    "Mimic_ske.json": {"frameRate": 24, "name": "Big Mimic", "armature": [{"defaultActions": [{"gotoAndPlay": n}]} for n in NOMBRES]},
    "Mimic_tex.json": {"imagePath": "Mimic tex.png", "SubTexture": [{"name": n} for n in NOMBRES]},
    "boss.json": {"skeleton": {"spine": "4.1"}, "bones": [], "events": [{"name": n} for n in NOMBRES]}}


def test_las_animaciones_no_se_tocan(servidor, tmp_path):
    g = tmp_path / "juego"
    g.mkdir()
    for n, d in ESQUELETOS.items():
        (g / n).write_text(json.dumps(d), encoding="utf-8")
    (g / "texto.json").write_text(json.dumps([{"name": f"The old house number {i} by the river"} for i in range(20)]), encoding="utf-8")
    fo.reset()
    rc, out, _ = L.ejecutar(g, servidor, modo="inventar")
    assert all(json.loads((g / n).read_text(encoding="utf-8")) == d for n, d in ESQUELETOS.items())
    assert "old house" not in (g / "texto.json").read_text(encoding="utf-8"), out


# ---------- N-33: paquetes .ab
def test_paquete_ab(servidor, tmp_path):
    unity = pytest.importorskip("test_unity")
    fo.reset()
    g, p = unity.crear(tmp_path, ".assets")
    ab = g / "windows.ab"
    ab.write_bytes(unity.bundle(p.read_bytes()))
    p.unlink()
    original = ab.read_bytes()
    otro = g / "otro.ab"
    otro.write_bytes(b"de otro programa")
    (g / "otro.ab.bak").write_bytes(b"copia de otro programa")
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si")
    assert rc == 0 and unity.leer(ab)["Npc"] == unity.FINE_ES, out[-2500:]
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar")
    assert rc == 0 and ab.read_bytes() == original and otro.read_bytes() == b"de otro programa", out


# ---------- N-34: guiones antiguos de Naninovel
def cad(s):
    b = s.encode("utf-8")
    return struct.pack("<i", len(b)) + b + b"\0" * (-len(b) % 4)


SITIO = cad("Guion") + struct.pack("<2i", 3, 0)


def dinamico(valor="", expresiones=()):
    return SITIO + cad(valor) + struct.pack("<i", len(expresiones)) + b"".join(map(cad, expresiones))


def orden(clase, texto="", variable="", expresiones=()):
    return (cad(clase) + cad("Naninovel.Commands") + cad("Elringus.Naninovel.Runtime") + struct.pack("<2i", 1, 0) + dinamico()
            + cad("") + struct.pack("<i", 0) + dinamico() + SITIO + cad(texto) + struct.pack("<i", 1) + dinamico(variable, expresiones)
            + b"\7\0\0\0" * 5)


def guion(nombre, textos, variable):
    return (b"\0" * 28 + cad(nombre) + cad("GenericTextScriptLine") + cad("Naninovel") + cad("Elringus.Naninovel.Runtime")
            + b"".join(orden("AddChoice" if i % 3 == 2 else "PrintText", t) for i, t in enumerate(textos))
            + orden("PrintText", "", variable, ("Me",)) + cad("fin"))


EN = ["Hey, are you ready for the trip?", "I am.", "Go to the beach with her", "{Me}, wait for me!"]
ZH = ["你準備好去旅行了嗎？", "準備好了。", "和她一起去海邊", "{Me}、等我!"]
FR = ["Salut, tu es prête pour le voyage ?", "Je suis prête.", "Aller à la plage avec elle", "{Me}, attends-moi !"]
G = {k: guion("Dia1", t[:3], t[3]) for k, t in (("en", EN), ("zh", ZH), ("fr", FR))}


class Obj:
    type = NS(name="MonoBehaviour")
    serialized_type = NS(script_id=b"g" * 16)

    def __init__(self, archivo, pid, datos):
        self.assets_file, self.path_id, self.datos = archivo, pid, datos

    def get_raw_data(self):
        return self.datos

    def set_raw_data(self, datos):
        self.datos = datos


@pytest.fixture
def con_guiones(omn, monkeypatch):
    """Paquetes simulados: un JSON con los datos de cada objeto."""
    class Env:
        def __init__(self, ruta):
            f = NS(name="cab", ref_types=[1])
            self.objects = [Obj(f, i + 1, bytes.fromhex(x)) for i, x in enumerate(json.loads(Path(ruta).read_bytes()))]
            self.file = NS(save=lambda *_, **k: json.dumps([o.datos.hex() for o in self.objects]).encode())
    monkeypatch.setattr(omn, "_unitypy", lambda: NS(load=Env))
    return omn


def poner(ruta, *guiones):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(json.dumps([G[x].hex() for x in guiones]).encode())


def en_paquete(m, ruta):
    return [[t for _, t in m.textos_guion_compilado(bytes.fromhex(x))] for x in json.loads(ruta.read_bytes())]


def exportado(m, ruta):
    u = m._TextosUnicos.cargar(ruta.with_name(ruta.name + "_omnibus"))
    return u.actual if u else []


def test_leer_y_cambiar_un_guion(omn):
    b = G["en"]
    t = omn.textos_guion_compilado(b)
    assert [x for _, x in t] == EN
    n = omn.poner_en_guion(b, {t[0][0]: "¿Lista para el viaje?", t[3][0]: "¡{Me}, espérame!"})
    assert [x for _, x in omn.textos_guion_compilado(n)] == ["¿Lista para el viaje?", *EN[1:3], "¡{Me}, espérame!"] and n.endswith(cad("fin"))
    assert omn.poner_en_guion(n, {p: x for (p, _), x in zip(omn.textos_guion_compilado(n), EN)}) == b
    with pytest.raises((ValueError, struct.error)):
        omn.textos_guion_compilado(b[:len(b) // 2])


def test_lengua_del_guion(omn):
    assert [omn.lengua_guion(x) for x in (EN, ZH, FR)] == ["en", "otro", "otro"]
    assert omn.lengua_guion(["Oye, ¿estás lista para el viaje?", "Sí, ya voy.", "Ir a la playa con ella"]) == "es"


def test_variable_con_nombre_protegida(omn):
    assert omn.FMT_UTAGE.re.findall("{Me}! Wait, {0}") == ["{Me}", "{0}"]


def test_guion_ciclo_completo(con_guiones, tmp_path, capsys):
    m, a = con_guiones, tmp_path / "J_Data/resources.assets"
    poner(a, "zh", "en", "fr")
    original = a.read_bytes()
    m.extraer_unity(tmp_path, ARGS, True, False, False)
    assert exportado(m, a) == EN and "Pon el juego en ingles" in capsys.readouterr().out
    f = a.with_name("resources.assets_omnibus") / "mono/_textos_0001.json"
    js = json.loads(f.read_text(encoding="utf-8"))
    js[0]["english"], js[3]["english"] = "¿Estás lista para el viaje?", "¡{Me}, espérame!"
    f.write_text(json.dumps(js), encoding="utf-8")
    assert m.reinyectar_unity(tmp_path, ARGS) == 1
    es = ["¿Estás lista para el viaje?", *EN[1:3], "¡{Me}, espérame!"]
    assert en_paquete(m, a) == [ZH, es, FR]
    # leerlo otra vez conserva la traduccion y el ingles de origen, y no hay nada nuevo que meter
    man = f.parent.parent / "manifiesto.json"
    d = json.loads(man.read_text(encoding="utf-8"))
    man.write_text(json.dumps({**d, "filtro": 1}), encoding="utf-8")
    m.extraer_unity(tmp_path, ARGS, True, False, False)
    assert exportado(m, a) == es and m._TextosUnicos.cargar(f.parent.parent).orig == EN and m.reinyectar_unity(tmp_path, ARGS) == 0
    m.restaurar_originales(tmp_path)
    assert a.read_bytes() == original


@pytest.mark.parametrize("ingles, original", [("a.assets", "z.assets"), ("z.assets", "a.assets"), ("a.assets", "a.bundle")])
def test_el_ingles_va_en_otro_paquete(con_guiones, tmp_path, ingles, original):
    m = con_guiones
    poner(tmp_path / ingles, "en")
    poner(tmp_path / original, "zh")
    m.extraer_unity(tmp_path, ARGS, True, False, False)
    assert exportado(m, tmp_path / ingles) == EN and exportado(m, tmp_path / original) == []


def test_sin_ingles_se_traduce_el_original(con_guiones, tmp_path):
    poner(tmp_path / "a.assets", "zh")
    con_guiones.extraer_unity(tmp_path, ARGS, True, False, False)
    assert exportado(con_guiones, tmp_path / "a.assets") == ZH


def test_guion_que_no_encaja_no_se_toca(con_guiones, tmp_path, capsys):
    a = tmp_path / "a.assets"
    a.write_bytes(json.dumps([G["en"][:len(G["en"]) // 2].hex()]).encode())
    con_guiones.extraer_unity(tmp_path, ARGS, True, False, False)
    assert exportado(con_guiones, a) == [] and "no se pueden leer" in capsys.readouterr().out


CAB = "; Chinese (T) <zh-TW> to {} localization document for `Menu` managed text document\r\n\r\n"


def test_menus_en_ingles_sin_castellano(omn, tmp_path):
    d = tmp_path / "resources.assets_omnibus/textassets"
    d.mkdir(parents=True)
    en, ja, zh = d / "1_Menu.txt", d / "2_Menu.txt", d / "3_Menu.txt"
    en.write_bytes((CAB.format("English <en>") + "Cook_1: Fried Rice\r\nCook_2: Steak\r\n").encode())
    ja.write_bytes((CAB.format("Japanese (Japan) <ja-JP>") + "Cook_1: 玉子チャーハン\r\nCook_2: ステーキ\r\n").encode())
    zh.write_bytes("Cook_1: 蛋炒飯\r\nCook_2: 肉排定食\r\nCook_3: 焗烤龍蝦\r\n".encode())

    def formatos():
        omn._DOCUMENTOS.clear()
        return [h.nombre if h else None for h in (p.exists() and omn.detectar(p, tmp_path, ARGS) for p in (en, ja, zh))]
    assert formatos() == ["naninovel", None, None]
    assert omn.HANDLERS["naninovel"].parse(en.read_bytes(), en).textos == ["Fried Rice", "Steak"]
    es = d / "4_Menu.txt"
    es.write_bytes((CAB.format("Spanish <es>") + "; 蛋炒飯\r\nCook_1: \r\n").encode())
    assert formatos() == [None, None, None] and omn.detectar(es, tmp_path, ARGS).nombre == "naniloc"   # hay castellano: se completa ese
    en.unlink()
    es.unlink()
    assert formatos()[2] == "naninovel"   # sin ingles se traduce el original


# ---------- N-35: JSON con cada frase en varios idiomas
def frase(en, clave="text"):
    return {"type": "text", "text": "你好嗎", "t": [{"lang": "es-ES", "key": clave, "value": ""}, {"lang": "en-US", "key": clave, "value": en},
                                                 {"lang": "ja-JP", "key": clave, "value": "元気ですか"}]}


def test_json_por_idiomas(servidor, tmp_path):
    g = tmp_path / "juego"
    g.mkdir()
    d = {"app": {"languages": ["en-US"]}, "scenes": [frase(f"Please pay ${{db.tabla.campo_{i}.1}} coins to the old man") for i in range(8)]
         + [frase("a.png", "/ui/a.png")]}
    (g / "game.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    fo.reset()
    rc, out, _ = L.ejecutar(g, servidor, modo="inventar")
    n = json.loads((g / "game.json").read_text(encoding="utf-8"))
    assert rc == 0 and "元気" not in json.dumps(fo.Estado.peticiones, ensure_ascii=False), out[-2000:]
    for i, (a, b) in enumerate(zip(d["scenes"], n["scenes"])):
        nuevo = b["t"][1].pop("value")
        viejo = a["t"][1].pop("value")
        assert a == b and (nuevo == viejo == "a.png" if i == 8 else nuevo != viejo and f"${{db.tabla.campo_{i}.1}}" in nuevo)


def test_json_con_idioma_suelto_no_cambia(omn, tmp_path):
    """Un ajuste de idioma no convierte el archivo en multilingue."""
    p = tmp_path / "ajustes.json"
    p.write_text(json.dumps({"lang": "en", "value": "1", "name": "x"}), encoding="utf-8")
    assert omn.detectar(p, tmp_path, ARGS) is None

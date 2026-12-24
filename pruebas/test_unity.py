"""Unity de extremo a extremo con un paquete SINTETICO, construido aqui byte a byte (ningun contenido de Unity ni de un juego).
Necesita UnityPy; si no esta instalado, se salta."""
import hashlib
import io
import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402

UnityPy = pytest.importorskip("UnityPy")
pytest.importorskip("PIL")

VERSION = b"2019.4.40f1\0"
CADENA = [("string", "{}", -1, 0x4000), ("Array", "Array", -1, 0x4001), ("int", "size", 4, 1), ("char", "data", 1, 1)]


def arbol(raiz, campos):
    """[(nivel, tipo, nombre, tamano, marcas)] del typetree de un objeto."""
    n = [(0, raiz, "Base", -1, 0)]
    for tipo, nombre in campos:
        if tipo == "string":
            n += [(1 + min(i, 2), t, nom.format(nombre), tam, m) for i, (t, nom, tam, m) in enumerate(CADENA)]
        elif tipo == "PPtr":
            n += [(1, "PPtr<Object>", nombre, 12, 0), (2, "int", "m_FileID", 4, 0), (2, "SInt64", "m_PathID", 8, 0)]
        elif tipo == "UInt8":
            n.append((1, "UInt8", nombre, 1, 0x4000))
    return n


def blob_arbol(nodos):
    textos, pos = bytearray(), {}

    def ofs(s):
        if s not in pos:
            pos[s] = len(textos)
            textos.extend(s.encode() + b"\0")
        return pos[s]
    b = b"".join(struct.pack("<HBBIIiii", 1, niv, 1 if t == "Array" else 0, ofs(t), ofs(nom), tam, i, m)
                 for i, (niv, t, nom, tam, m) in enumerate(nodos))
    return struct.pack("<ii", len(nodos), len(textos)) + b + bytes(textos)


def cad(s):
    b = s.encode("utf-8")
    return struct.pack("<i", len(b)) + b + bytes(-len(b) % 4)


def serializado(objetos):
    """objetos: [(class_id, arbol, datos)] -> SerializedFile de formato 17."""
    meta = bytearray(VERSION + struct.pack("<i?", 19, True) + struct.pack("<i", len(objetos)))
    for cid, nodos, _ in objetos:
        meta += struct.pack("<i?h", cid, False, 0 if cid == 114 else -1)
        if cid == 114:
            meta += hashlib.md5(b"script").digest()
        meta += hashlib.md5(repr(nodos).encode()).digest() + blob_arbol(nodos)
    meta += struct.pack("<i", len(objetos))
    datos = bytearray()
    for i, (_, _, d) in enumerate(objetos):
        meta += bytes(-(20 + len(meta)) % 4)
        datos += bytes(-len(datos) % 8)
        meta += struct.pack("<qIIi", i + 1, len(datos), len(d), i)
        datos += d
    meta += struct.pack("<ii", 0, 0) + b"\0"
    ini = -(-(20 + len(meta)) // 16) * 16
    cab = struct.pack(">IIII?3x", len(meta), ini + len(datos), 17, ini, False)
    return cab + bytes(meta) + bytes(ini - 20 - len(meta)) + bytes(datos)


def bundle(datos, partes=None):
    """partes: [(nombre, datos)] para un paquete con varios archivos internos."""
    partes = partes or [("CAB-sintetico", datos)]
    datos, indice = b"".join(d for _, d in partes), b""
    for i, (nombre, d) in enumerate(partes):
        indice += struct.pack(">qqI", sum(len(x) for _, x in partes[:i]), len(d), 4) + nombre.encode() + b"\0"
    info = bytes(16) + struct.pack(">i", 1) + struct.pack(">IIH", len(datos), len(datos), 0) + struct.pack(">i", len(partes)) + indice
    cab = b"UnityFS\0" + struct.pack(">I", 7) + b"5.x.x\0" + VERSION
    relleno = bytes(-(len(cab) + 20) % 16)      # desde el formato 7 el indice empieza alineado
    total = len(cab) + 20 + len(relleno) + len(info) + len(datos)
    return cab + struct.pack(">qIII", total, len(info), len(info), 0x40) + relleno + info + datos


ORO, ORO_ES = "You found 100 gold coins.", "Has encontrado 100 monedas de oro."
FINE, FINE_ES = "I am fine, thank you very much.", "Estoy bien, muchas gracias."


def crear(tmp_path, ext=".unity3d"):
    ta = arbol("TextAsset", [("string", "m_Name"), ("string", "m_Script")])
    mb = arbol("MonoBehaviour", [("PPtr", "m_GameObject"), ("UInt8", "m_Enabled"), ("PPtr", "m_Script"), ("string", "m_Name"),
                                 ("string", "dialogueText")])
    script = json.dumps({"rows": [{"id": "r1", "english": ORO}]})
    sf = serializado([(49, ta, cad("dialogos") + cad(script)), (49, ta, cad("config") + cad("speed 10\nmode fast")),
                      (114, mb, bytes(12) + b"\1\0\0\0" + bytes(12) + cad("Npc") + cad(FINE))])
    g = tmp_path / "juego"
    g.mkdir()
    p = g / f"datos{ext}" if ext.startswith(".") else g / "Juego_Data" / ext     # level0: escena suelta, sin extension
    p.parent.mkdir(exist_ok=True)
    p.write_bytes(bundle(sf) if ext == ".unity3d" else sf)
    return g, p


def pedidas():
    """Peticiones con texto (sin contar el aviso a Ollama para que libere la memoria)."""
    return sum(1 for p in fo.Estado.peticiones if p.get("prompt"))


def abrir(p):
    """Desde una copia en memoria: UnityPy no cierra el archivo que abre, y en Windows el traductor no podria sustituirlo."""
    return UnityPy.load(io.BytesIO(p.read_bytes()))


def leer(p):
    res = {}
    for o in abrir(p).objects:
        t = o.read_typetree()
        res[t["m_Name"]] = t.get("m_Script") if o.type.name == "TextAsset" else t.get("dialogueText")
    return res


@pytest.fixture(scope="module")
def servidor():
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


@pytest.fixture(autouse=True)
def _reset():
    fo.reset()


@pytest.mark.parametrize("ext", [".unity3d", ".assets", "level0", "mainData"])
def test_ida_y_vuelta(servidor, tmp_path, ext):
    g, p = crear(tmp_path, ext)
    original = p.read_bytes()
    assert leer(p)["Npc"] == FINE      # el paquete sintetico es valido
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si", timeout=170)
    assert rc == 0, out[-3000:]
    d = leer(p)
    assert json.loads(d["dialogos"])["rows"][0] == {"id": "r1", "english": ORO_ES}
    assert d["config"] == "speed 10\nmode fast" and d["Npc"] == FINE_ES
    assert p.with_name(p.name + ".bak").read_bytes() == original and not list(g.rglob("*.omnibus_nuevo"))
    traducido = p.read_bytes()
    n = pedidas()
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si", timeout=170)     # repetir no vuelve a tocar el paquete
    assert rc == 0 and p.read_bytes() == traducido and pedidas() == n
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar")
    assert rc == 0 and p.read_bytes() == original
    rc, out, _ = L.ejecutar(g, servidor, "--solo-reinyectar", "--reaplicar", timeout=170)
    assert rc == 0 and leer(p)["Npc"] == FINE_ES


def test_paquete_danado_no_se_toca(servidor, tmp_path):
    g, p = crear(tmp_path)
    p.write_bytes(p.read_bytes()[:300])
    antes = p.read_bytes()
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si")
    assert rc == 3 and p.read_bytes() == antes and "Traceback" not in out


def test_paquete_sin_objetos_no_es_un_error(servidor, tmp_path):
    """Un paquete que solo trae datos de texturas o sonido no tiene nada que leer, pero no esta danado."""
    g, p = crear(tmp_path)
    p.write_bytes(bundle(bytes(4096)).replace(b"CAB-sintetico", b"CAB-sint.resS"))
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si")
    assert rc == 0 and "Traceback" not in out, out[-1500:]


# ---------- N-14 y N-15: botones y textos con el mismo numero interno
TIPO, TIPO_MAL = "UnityEngine.GameObject, UnityEngine", "UnityEngine.Objeto, UnityEngine"


def mono(texto, tipo=""):
    campos = [("PPtr", "m_GameObject"), ("UInt8", "m_Enabled"), ("PPtr", "m_Script"), ("string", "m_Name"), ("string", "dialogueText"),
              ("string", "m_TargetAssemblyTypeName")]
    return 114, arbol("MonoBehaviour", campos), bytes(12) + b"\1\0\0\0" + bytes(12) + cad("") + cad(texto) + cad(tipo)


def texto_json(texto):
    return 49, arbol("TextAsset", [("string", "m_Name"), ("string", "m_Script")]), cad("dialogo") + cad(json.dumps({"rows": [{"english": texto}]}))


def crear_doble(tmp_path, a, b):
    g = tmp_path / "juego"
    g.mkdir()
    p = g / "datos.unity3d"
    p.write_bytes(bundle(b"", [("CAB-uno", serializado([a])), ("CAB-dos", serializado([b]))]))
    return g, p


def por_parte(p):
    res = {}
    for o in abrir(p).objects:
        t = o.read_typetree()
        res[o.assets_file.name] = json.loads(t["m_Script"])["rows"][0]["english"] if o.type.name == "TextAsset" else (
            t["dialogueText"], t["m_TargetAssemblyTypeName"])
    return res


def test_mismo_numero_interno(servidor, tmp_path):
    g, p = crear_doble(tmp_path, texto_json(FINE), texto_json(ORO))
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si", timeout=170)
    assert rc == 0 and por_parte(p) == {"CAB-uno": FINE_ES, "CAB-dos": ORO_ES}, out[-2000:]


def test_botones_y_mismo_numero_interno(servidor, tmp_path, monkeypatch):
    monkeypatch.setitem(fo.SEG, TIPO, TIPO_MAL)
    g, p = crear_doble(tmp_path, mono(FINE, TIPO), mono(ORO, TIPO))
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si", timeout=170)
    assert rc == 0 and por_parte(p) == {"CAB-uno": (FINE_ES, TIPO), "CAB-dos": (ORO_ES, TIPO)}, out[-2000:]
    assert not any("GameObject" in q.get("prompt", "") for q in fo.Estado.peticiones)


def test_juego_ya_estropeado_se_rehace(servidor, tmp_path):
    """Como lo dejaba la version anterior: los dos textos en el mismo archivo, el tipo traducido y todo ya metido en el paquete."""
    g, p = crear_doble(tmp_path, mono(FINE, TIPO), mono(ORO, TIPO))
    original = p.read_bytes()
    p.with_name(p.name + ".bak").write_bytes(original)
    p.write_bytes(bundle(b"", [("CAB-uno", serializado([mono(FINE_ES, TIPO_MAL)])), ("CAB-dos", serializado([mono(FINE_ES, TIPO_MAL)]))]))
    d = g / (p.name + "_omnibus")
    (d / "mono").mkdir(parents=True)
    f = d / "mono/1_mono.json"
    f.write_text(json.dumps([{"p": ["dialogueText"], "english": FINE_ES}, {"p": ["m_TargetAssemblyTypeName"], "english": TIPO_MAL}]), encoding="utf-8")
    h = hashlib.sha1(f.read_bytes()).hexdigest()
    (d / "manifiesto.json").write_text(json.dumps({
        "asset": str(p), "hecho": ["texto"], "filtro": 3, "typetree": True, "tam_origen": len(original),
        "entradas": [{"tipo": "MonoBehaviour", "id": 1, "cab": c, "file": "mono/1_mono.json", "sha1": h, "inyectado": h} for c in ("CAB-uno", "CAB-dos")],
    }), encoding="utf-8")
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si", timeout=170)
    assert "--restaurar y despues con --actualizar" in out, out[-2500:]
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar", timeout=170)
    assert rc == 0 and p.read_bytes() == original
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si", "--actualizar", timeout=170)
    assert rc == 0 and por_parte(p) == {"CAB-uno": (FINE_ES, TIPO), "CAB-dos": (ORO_ES, TIPO)}, out[-2500:]
    assert p.with_name(p.name + ".bak").read_bytes() == original


# ---------- N-16: el mismo texto en varios objetos
def test_texto_repetido_se_traduce_en_todos(servidor, tmp_path):
    g, p = crear_doble(tmp_path, mono(FINE), mono(FINE))
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si", timeout=170)
    assert rc == 0 and por_parte(p) == {"CAB-uno": (FINE_ES, ""), "CAB-dos": (FINE_ES, "")}, out[-2000:]
    assert [f.name for f in (g / "datos.unity3d_omnibus/mono").glob("*.json")] == ["_textos_0001.json"]


@pytest.mark.parametrize("metido", [False, True])
def test_carpeta_de_la_version_anterior(servidor, tmp_path, metido):
    """Un archivo por objeto, con una correccion a mano: se conserva, llega al paquete y --reaplicar sigue funcionando."""
    mia = "Estoy genial, muchas gracias."
    g, p = crear_doble(tmp_path, mono(FINE), mono(FINE))
    original = p.read_bytes()
    if metido:
        p.with_name(p.name + ".bak").write_bytes(original)
        p.write_bytes(bundle(b"", [(c, serializado([mono(FINE_ES)])) for c in ("CAB-uno", "CAB-dos")]))
    d = g / (p.name + "_omnibus/mono")
    d.mkdir(parents=True)
    ents, escrito = [], {}
    for n, (c, t) in enumerate((("CAB-uno", FINE_ES), ("CAB-dos", mia)), 1):      # corregido solo en el segundo archivo
        f = d / f"1_mono{'-2' if n == 2 else ''}.json"
        f.write_text(json.dumps([{"p": ["dialogueText"], "english": t}]), encoding="utf-8")
        f.with_name(f.name + ".bak").write_text(json.dumps([{"p": ["dialogueText"], "english": FINE}]), encoding="utf-8")
        ents.append({"tipo": "MonoBehaviour", "id": 1, "cab": c, "file": f"mono/{f.name}", "sha1": "", "inyectado": "otro"})
        escrito[f"{p.name}_omnibus/mono/{f.name}"] = {"h": "utage", "n": 1, "e": {"0": [FINE, FINE_ES]}, "s": ""}
    (g / ".omnibus_memoria").mkdir()
    (g / ".omnibus_memoria/escrito.json").write_text(json.dumps(escrito), encoding="utf-8")
    (d.parent / "manifiesto.json").write_text(json.dumps({"asset": str(p), "hecho": ["texto"], "filtro": 4, "typetree": True, "entradas": ents,
                                                          "typetree_intentos": 2, "tam_origen": len(original)}), encoding="utf-8")
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si", timeout=170)
    assert rc == 0 and por_parte(p) == {"CAB-uno": (mia, ""), "CAB-dos": (mia, "")}, out[-2500:]
    assert not list(d.glob("1_mono*"))
    traducido = p.read_bytes()
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si", timeout=170)
    assert rc == 0 and p.read_bytes() == traducido and "reinyectando" not in out
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar")
    assert p.read_bytes() == original
    rc, out, _ = L.ejecutar(g, servidor, "--solo-reinyectar", "--reaplicar", timeout=170)
    assert rc == 0 and por_parte(p) == {"CAB-uno": (mia, ""), "CAB-dos": (mia, "")}, out[-2500:]

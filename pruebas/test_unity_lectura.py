"""Lectura de paquetes de Unity con objetos simulados (sin UnityPy): velocidad, datos internos y archivos de cada texto (N-13 a N-16)."""
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402

TIPO = "UnityEngine.GameObject, UnityEngine"
BOTON = {"m_PersistentCalls": {"m_Calls": [{"m_TargetAssemblyTypeName": TIPO, "m_MethodName": "Set Active", "m_Arguments": {
    "m_ObjectArgumentAssemblyTypeName": "UnityEngine.Object, UnityEngine", "m_StringArgument": ""}}]}}


@pytest.fixture
def omn(monkeypatch):
    spec = importlib.util.spec_from_file_location("omn_lectura", L.SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "_generador_typetree", lambda *a: object())
    monkeypatch.setattr(m, "_paquete_ilegible", lambda env: False)
    return m


def mono(pid, arbol, cab="level0"):
    return NS(type=NS(name="MonoBehaviour"), path_id=pid, assets_file=NS(name=cab), read_typetree=lambda: arbol)


def extraer(m, tmp, objetos):
    (tmp / "d.unity3d").write_bytes(b"x")
    m._unitypy = lambda: NS(load=lambda ruta: NS(objects=objetos))
    m.extraer_unity(tmp, NS(), True, False, False)
    out = tmp / "d.unity3d_omnibus"
    return out, json.loads((out / "manifiesto.json").read_text(encoding="utf-8"))


def por_objeto(m, out):
    """{(parte, numero): textos como estan ahora traducidos}"""
    u = m._TextosUnicos.cargar(out)
    return {(cab, pid): [u.actual[i] for _, i in refs] for cab, pid, refs in u.refs}


def archivos(out):
    return sorted(f.name for f in (out / "mono").iterdir())


def test_cada_entrada_se_busca_una_vez(omn):
    """Con 30.000 textos la version anterior comparaba 450 millones de entradas; ahora cada busqueda mira solo las suyas."""
    ents = omn._Entradas([])
    for i in range(30000):
        assert ents.buscar("TextAsset", i, "level0") is None
        ents.poner({"tipo": "TextAsset", "id": i, "cab": "level0", "file": ents.libre(f"textassets/{i}.txt")})
    assert max(map(len, ents.indice.values())) == 1 and ents.buscar("TextAsset", 29999, "level0")["id"] == 29999
    assert ents.libre("textassets/7.TXT") == "textassets/7-2.TXT"


def test_muestra_el_avance(omn, tmp_path, monkeypatch, capsys):
    reloj = iter(range(0, 10**6, 6))
    monkeypatch.setattr(omn.time, "monotonic", lambda: next(reloj))
    extraer(omn, tmp_path, [mono(i, {"m_text": "Open the door"}) for i in range(5)])
    assert "de 5 objetos revisados" in capsys.readouterr().out


@pytest.mark.parametrize("texto", [TIPO, "Panel, Assembly-CSharp", "MyGame.Ui.Panel, Assembly-CSharp-firstpass", "TMPro.TMP_Text, Unity.TextMeshPro",
                                   "System.String, mscorlib, Version=4.0.0.0, Culture=neutral", "Game.Data, MyPlugin, Version=1.0.0.0"])
def test_tipo_no_es_texto(omn, texto):
    assert omn.candidatos_mono({"x": texto}) == []


@pytest.mark.parametrize("texto", ["Hey, wait for me", "Mr.Smith, come here", "Welcome, System", "Well... Unity, come here", "Open the door.",
                                   "Yes, Unity is great"])
def test_dialogo_si_es_texto(omn, texto):
    assert omn.candidatos_mono({"x": texto, "className": texto}) == [(["x"], texto), (["className"], texto)]


def test_boton(omn):
    assert omn.candidatos_mono({"m_text": "Start the game", "m_OnClick": BOTON}) == [(["m_text"], "Start the game")]


def test_mismo_numero_en_dos_escenas(omn, tmp_path):
    out, man = extraer(omn, tmp_path, [mono(5, {"m_text": "Start the game"}, "level0"), mono(5, {"m_text": "Leave the house"}, "level1")])
    assert por_objeto(omn, out) == {("level0", 5): ["Start the game"], ("level1", 5): ["Leave the house"]}


def test_extraccion_anterior(omn, tmp_path):
    """Se conserva la traduccion, se quita lo interno y no queda nada pendiente de meter en el paquete."""
    out = tmp_path / "d.unity3d_omnibus"
    (out / "mono").mkdir(parents=True)
    interno = {"p": ["m_OnClick", "m_TargetAssemblyTypeName"], "english": "UnityEngine.Objeto, UnityEngine"}
    (out / "mono/1_mono.json").write_text(json.dumps([{"p": ["m_text"], "english": "Empezar la partida"}, interno]), encoding="utf-8")
    for n in ("2_mono.json", "99_mono.json", "2_mono.json.bak"):      # solo interno; resto de una extraccion cortada; su copia
        (out / "mono" / n).write_text(json.dumps([interno]), encoding="utf-8")
    ents = []
    for i in (1, 2):
        h = hashlib.sha1((out / f"mono/{i}_mono.json").read_bytes()).hexdigest()
        ents.append({"tipo": "MonoBehaviour", "id": i, "cab": "level0", "file": f"mono/{i}_mono.json", "sha1": h, "inyectado": h})
    (out / "manifiesto.json").write_text(json.dumps({"asset": str(tmp_path / "d.unity3d"), "hecho": ["texto"], "filtro": 3, "typetree": True,
                                                     "entradas": ents}), encoding="utf-8")
    out, man = extraer(omn, tmp_path, [mono(1, {"m_text": "Empezar la partida", "m_OnClick": BOTON}), mono(2, {"m_OnClick": BOTON})])
    u = omn._TextosUnicos.cargar(out)
    assert por_objeto(omn, out) == {("level0", 1): ["Empezar la partida"]} and u.puesto == u.actual and man["entradas"] == []
    assert archivos(out) == ["_textos_0001.json"]


def exportado(tmp, items, copia=None, pid=1):
    """Carpeta de una version anterior: un archivo por objeto."""
    out = tmp / "d.unity3d_omnibus"
    (out / "mono").mkdir(parents=True, exist_ok=True)
    f = out / f"mono/{pid}_mono.json"
    f.write_text(json.dumps([{"p": [k], "english": t} for k, t in items.items()]), encoding="utf-8")
    if copia:
        f.with_name(f.name + ".bak").write_text(json.dumps([{"p": [k], "english": t} for k, t in copia.items()]), encoding="utf-8")
    mp = out / "manifiesto.json"
    man = json.loads(mp.read_text(encoding="utf-8")) if mp.is_file() else {
        "asset": str(tmp / "d.unity3d"), "hecho": ["texto"], "filtro": 4, "typetree": True, "entradas": []}
    man["entradas"].append({"tipo": "MonoBehaviour", "id": pid, "cab": "level0", "file": f"mono/{f.name}", "sha1": "", "inyectado": ""})
    mp.write_text(json.dumps(man), encoding="utf-8")


def estado(m, out):
    u = m._TextosUnicos.cargar(out)
    return list(zip(u.orig, u.actual, u.puesto))


EN, ES = "Start the game", "Empezar la partida"


@pytest.mark.parametrize("en_el_paquete, esperado", [
    (EN, (EN, ES, EN)),                                                              # traducido, aun sin meter en el juego
    (ES, (EN, ES, ES)),                                                              # ya metido: no hay que repetirlo
    ("Iniciar el juego", (EN, ES, "Iniciar el juego")),                              # corregido a mano despues de meterlo
    ("Continue the adventure", ("Continue the adventure",) * 3)])                    # el juego se ha actualizado
def test_lo_ya_traducido_se_conserva(omn, tmp_path, en_el_paquete, esperado):
    exportado(tmp_path, {"m_text": ES}, {"m_text": EN})
    objetos = [mono(1, {"m_text": en_el_paquete})]
    for _ in range(2):      # la segunda vez parte ya del formato nuevo
        out, man = extraer(omn, tmp_path, objetos)
        assert estado(omn, out) == [esperado]
        man["filtro"] = 4
        (out / "manifiesto.json").write_text(json.dumps(man), encoding="utf-8")


def test_texto_repetido_se_guarda_una_vez(omn, tmp_path):
    out, _ = extraer(omn, tmp_path, [mono(i, {"m_text": EN, "title": f"Open the door {i % 2}"}) for i in range(3000)])
    assert archivos(out) == ["_textos_0001.json"]
    assert len(json.loads((out / "mono/_textos_0001.json").read_text(encoding="utf-8"))) == 3
    assert por_objeto(omn, out)[("level0", 2999)] == [EN, "Open the door 1"]


def test_puesto_solo_en_algunos_objetos_queda_pendiente(omn, tmp_path):
    for pid in (1, 2):
        exportado(tmp_path, {"m_text": ES}, {"m_text": EN}, pid)
    out, _ = extraer(omn, tmp_path, [mono(1, {"m_text": ES}), mono(2, {"m_text": EN})])
    assert estado(omn, out) == [(EN, ES, EN)]


def test_objeto_que_ahora_no_se_puede_leer_conserva_su_archivo(omn, tmp_path):
    exportado(tmp_path, {"m_text": ES}, {"m_text": EN})
    ilegible = mono(1, {})
    ilegible.read_typetree = lambda: 1 / 0
    out, man = extraer(omn, tmp_path, [ilegible])
    assert [e["id"] for e in man["entradas"]] == [1] and "1_mono.json" in archivos(out)


def test_si_faltan_las_referencias_se_vuelve_a_leer(omn, tmp_path):
    out, _ = extraer(omn, tmp_path, [mono(1, {"m_text": EN})])
    (out / omn.TEXTOS_REFS).unlink()
    out, _ = extraer(omn, tmp_path, [mono(1, {"m_text": EN})])
    assert por_objeto(omn, out) == {("level0", 1): [EN]}


def test_archivo_cambiado_no_se_mezcla(omn, tmp_path, capsys):
    """Un archivo que no corresponde a las referencias no puede poner textos en sitios equivocados."""
    out, _ = extraer(omn, tmp_path, [mono(1, {"m_text": EN, "title": "Leave the house"})])
    f = out / "mono/_textos_0001.json"
    f.write_text(json.dumps(json.loads(f.read_text(encoding="utf-8"))[::-1]), encoding="utf-8")
    assert estado(omn, out) == [(EN, EN, EN), ("Leave the house",) * 3]
    assert "no se puede leer" in capsys.readouterr().out and omn.OMITIDOS


# ---------- que objetos se abren
def nodo(tipo, nombre, *hijos):
    return NS(m_Type=tipo, m_Name=nombre, m_Children=list(hijos))


def con_clase(guion, huella, estructura, arbol, abiertos):
    def leer(n=None):
        abiertos.append(guion)
        return arbol
    return NS(type=NS(name="MonoBehaviour"), path_id=len(abiertos), assets_file=NS(name="level0"), read_typetree=leer,
              serialized_type=NS(script_id=guion, old_type_hash=huella), _get_typetree_node=lambda: estructura)


def test_solo_se_abren_los_que_pueden_tener_texto(omn):
    lector, abiertos = omn._LectorMono(), []
    imagen = nodo("MonoBehaviour", "Base", nodo("string", "m_Name"), nodo("Color", "m_Color", nodo("float", "r")))
    boton = nodo("MonoBehaviour", "Base", nodo("vector", "calls", nodo("Array", "Array", nodo("Call", "data", nodo(
        "string", "m_TargetAssemblyTypeName")))))
    rotulo = nodo("MonoBehaviour", "Base", nodo("vector", "lines", nodo("Array", "Array", nodo("string", "data"))))
    for _ in range(100):
        lector.leer(con_clase(b"imagen", b"1", imagen, {}, abiertos))
        lector.leer(con_clase(b"boton", b"1", boton, {}, abiertos))
        assert lector.leer(con_clase(b"rotulo", b"1", rotulo, {"lines": [EN]}, abiertos))[0] == {"lines": [EN]}
    assert (abiertos.count(b"imagen"), abiertos.count(b"boton"), abiertos.count(b"rotulo")) == (1, 1, 100)


def test_otra_version_de_la_misma_clase_se_mira_aparte(omn):
    lector, abiertos = omn._LectorMono(), []
    sin = nodo("MonoBehaviour", "Base", nodo("int", "x"))
    con = nodo("MonoBehaviour", "Base", nodo("string", "m_text"))
    lector.leer(con_clase(b"guion", b"1", sin, {}, abiertos))
    assert lector.leer(con_clase(b"guion", b"1", sin, {}, abiertos)) == (None, None)
    assert lector.leer(con_clase(b"guion", b"2", con, {"m_text": EN}, abiertos))[0] == {"m_text": EN}


def test_referencias_administradas_siempre_se_abren(omn):
    assert omn._LectorMono.con_texto(nodo("MonoBehaviour", "Base", nodo("ManagedReferencesRegistry", "references")))


def test_archivo_compartido_por_una_version_anterior(omn, tmp_path):
    out = tmp_path / "d.unity3d_omnibus"
    (out / "mono").mkdir(parents=True)
    (out / "mono/5_mono.json").write_text(json.dumps([{"p": ["m_text"], "english": "Empezar la partida"}]), encoding="utf-8")
    ents = [{"tipo": "MonoBehaviour", "id": 5, "cab": c, "file": "mono/5_mono.json", "sha1": "", "inyectado": ""} for c in ("level0", "level1")]
    (out / "manifiesto.json").write_text(json.dumps({"asset": str(tmp_path / "d.unity3d"), "hecho": ["texto"], "filtro": 3, "typetree": True,
                                                     "entradas": ents}), encoding="utf-8")
    out, man = extraer(omn, tmp_path, [mono(5, {"m_text": "Start the game"}, "level0"), mono(5, {"m_text": "Leave the house"}, "level1")])
    assert por_objeto(omn, out) == {("level0", 5): ["Start the game"], ("level1", 5): ["Leave the house"]}


# ---------- N-18: textos guardados en listas

LINEAS = ["You found the red key!", "The door opens slowly.", "..."]


def estructura(nodo):
    """class Charla { string nombre; string[] lines; int fin; } tal como la describe TypeTreeGeneratorAPI."""
    texto = [(1, "Array", "Array"), (2, "int", "size"), (2, "char", "data")]
    lista = [(1, "Array", "Array"), (2, "int", "size"), (2, "string", "data")] + [(n + 2, t, c) for n, t, c in texto]
    campos = [("string", "nombre", texto), ("string", "lines", lista), ("int", "fin", [])]
    nodos = [nodo(0, "Charla", "Base", 0, 0, m_MetaFlag=0)]
    for tipo, nombre, hijos in campos:
        nodos.append(nodo(1, tipo, nombre, 0, 0, m_MetaFlag=0x4000))
        nodos += [nodo(n + 1, t, c, 0, 0, m_MetaFlag=0x4000 if t == "Array" else 0) for n, t, c in hijos]
    return nodo.from_list(nodos)


def test_listas_de_textos(omn):
    """Con la estructura sin corregir falla la lectura; corregida se lee y se vuelve a escribir igual."""
    pytest.importorskip("UnityPy")
    from UnityPy.helpers import TypeTreeHelper as T
    from UnityPy.helpers.TypeTreeNode import TypeTreeNode
    from UnityPy.streams import EndianBinaryReader, EndianBinaryWriter

    def st(t):
        b = t.encode()
        return len(b).to_bytes(4, "little") + b + bytes(-len(b) % 4)
    datos = st("Charlie") + len(LINEAS).to_bytes(4, "little") + b"".join(map(st, LINEAS)) + (7).to_bytes(4, "little")
    mala, pedidas = estructura(TypeTreeNode), []

    def leer(nodo):
        return T.read_typetree(nodo, EndianBinaryReader(datos, "<"), as_dict=True, byte_size=len(datos), check_read=True)
    with pytest.raises(Exception):
        leer(mala)
    gen = NS(get_nodes_up=lambda ens, clase: pedidas.append(clase) or mala)
    omn._con_listas_corregidas(gen)
    buena = gen.get_nodes_up("Assembly-CSharp.dll", "Charla")
    arbol = leer(buena)
    assert arbol == {"nombre": "Charlie", "lines": LINEAS, "fin": 7}
    assert gen.get_nodes_up("Assembly-CSharp.dll", "Charla") is buena and pedidas == ["Charla"]
    w = EndianBinaryWriter(endian="<")
    T.write_typetree(arbol, buena, w)
    assert w.bytes == datos
    assert omn._LectorMono.con_texto(buena)
    assert [t for _, t in omn.candidatos_mono(arbol)] == LINEAS[:2]


def test_estructura_sin_listas_no_cambia(omn):
    hoja = NS(m_Type="char", m_Children=[])
    texto = NS(m_Type="string", m_Children=[NS(m_Type="Array", m_Children=[NS(m_Type="int", m_Children=[]), hoja])])
    nodo = NS(traverse=lambda: [texto, hoja])
    assert omn._corregir_listas(nodo) is nodo


@pytest.mark.parametrize("campo", ["sceneAddress", "itemAddresses", "roomAddressable", "Unlocks", "m_StoryUnlocks"])
def test_identificadores_en_listas(omn, campo):
    assert omn.candidatos_mono({campo: ["Main Hall Scene"], "lines": ["Main Hall Scene"]}) == [(["lines", 0], "Main Hall Scene")]


def test_identificador_ya_extraido(omn, tmp_path, capsys):
    """Extraido por la version anterior: deja de traducirse, y si ya se cambio en el paquete se avisa."""
    (tmp_path / "d.unity3d.bak").write_bytes(b"x")
    for en_paquete, avisa in (("Main Hall Scene", False), ("Escena principal", True)):
        out = tmp_path / "d.unity3d_omnibus"
        u = omn._TextosUnicos(out)
        u.anadir("level0", 1, [(["sceneAddresses", 0], "Main Hall Scene", "Escena principal", en_paquete), (["m_text"], EN, ES, ES)])
        u.guardar()
        (out / "manifiesto.json").write_text(json.dumps({"asset": str(tmp_path / "d.unity3d"), "hecho": ["texto"], "filtro": 5,
                                                         "typetree": True, "textos": 2, "entradas": []}), encoding="utf-8")
        capsys.readouterr()
        extraer(omn, tmp_path, [mono(1, {"m_text": ES, "sceneAddresses": [en_paquete]})])
        assert estado(omn, out) == [(EN, ES, ES)]
        assert ("--restaurar" in capsys.readouterr().out) == avisa

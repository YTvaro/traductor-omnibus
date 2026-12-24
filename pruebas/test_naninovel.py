"""Juegos de Unity hechos con Naninovel: guiones compilados, nombres internos (N-28) y documentos de traduccion (N-30).
Los guiones y documentos son SINTETICOS."""
import argparse
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402

AUTO = argparse.Namespace(tipo="auto")
TIPOS = ["CursorVisible, Assembly-CSharp, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null",
         "Naninovel.Commands.AddChoice, Elringus.Naninovel.Runtime, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null",
         "Naninovel.Commands.AddChoice, Elringus.Naninovel.Runtime", "Demo.Ui.Panel, Demo.Runtime"]
GUION = ("; English <en> to Spanish <es> localization document for 'Demo/Ana_1' Naninovel scenario script\n\n"
         "# ~aa1\n; > ana: |#~aa1|\n; Oh hey Alex!\n¡Hola, Alex!\n\n"
         "# ~bb2|~cc3\n; > ana: |#~bb2|{Player}|#~cc3|\n; Hey |! What are you doing here?\n\n\n"
         "# ~dd4\n; Come a little closer.\n\n")
MENU = ("; English <en> to Spanish <es> localization document for 'DefaultUI' managed text document\n\n; NO\nConfirmation.No: \n\n"
        "; Are you sure you want to quit?\nTitle.Message: \n\n; SAVE\nPanel.Save: GUARDAR\n")


@pytest.fixture
def omn(monkeypatch):
    spec = importlib.util.spec_from_file_location("omn_naninovel", L.SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "_generador_typetree", lambda *a: object())
    monkeypatch.setattr(m, "_paquete_ilegible", lambda env: False)
    return m


@pytest.fixture(scope="module")
def servidor():
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


def guion(textos, ruta="Demo/Ana_1"):
    return {"path": ruta, "textMap": {"idToText": {"keys": list(textos), "values": list(textos.values())}}, "playlist": {"n": 1},
            "references": [{"text": "Reputation toast", "commentText": "This is a note for the author"}]}


def mono(pid, arbol):
    return NS(type=NS(name="MonoBehaviour"), path_id=pid, assets_file=NS(name="level0"), read_typetree=lambda: arbol)


def documento(texto, nombre="Ana_1"):
    d = NS(m_Name=nombre, m_Script=texto)
    return NS(type=NS(name="TextAsset"), path_id=900, assets_file=NS(name="level0"), read=lambda: d)


def extraer(m, tmp, paquetes):
    for nombre in paquetes:
        (tmp / nombre).write_bytes(b"x")
    m._unitypy = lambda: NS(load=lambda ruta: NS(objects=paquetes[Path(ruta).name]))
    m.extraer_unity(tmp, NS(), True, False, False)


def sacados(m, out):
    u = m._TextosUnicos.cargar(out)
    return sorted(u.actual[i] for _, _, refs in u.refs for _, i in refs) if u else []


# ---------- N-28: nombres internos
@pytest.mark.parametrize("texto", TIPOS)
def test_nombre_de_tipo_no_se_traduce(omn, texto):
    assert omn.parece_identificador(texto) and not omn.frase_like(texto) and omn.candidatos_mono({"x": texto}) == []


@pytest.mark.parametrize("texto", ["Well, if you want to talk, come here", "Mr.Smith, come here", "Wait...what, now?", "St. John, please."])
def test_frase_con_coma_si_se_traduce(omn, texto):
    assert omn.frase_like(texto) and omn.candidatos_mono({"x": texto})


def test_json_con_tipos_no_llega_al_modelo(servidor, tmp_path):
    g = tmp_path / "juego"
    g.mkdir()
    (g / "datos.json").write_text(json.dumps([{"text": t} for t in TIPOS] + [
        {"text": f"Welcome to the village number {i}, traveler."} for i in range(40)]), encoding="utf-8")
    fo.reset()
    L.ejecutar(g, servidor, modo="inventar")
    enviado = json.dumps(fo.Estado.peticiones)
    assert "Welcome to the village" in enviado and "Version=0.0.0.0" not in enviado and "Elringus" not in enviado
    assert [x["text"] for x in json.loads((g / "datos.json").read_text(encoding="utf-8"))][:4] == TIPOS


def test_del_guion_solo_sale_el_dialogo(omn, tmp_path):
    extraer(omn, tmp_path, {"d.unity3d": [mono(1, guion({"~aa1": "Oh hey Alex!", "~zz9": "This line is new."}))]})
    assert sacados(omn, tmp_path / "d.unity3d_omnibus") == ["Oh hey Alex!", "This line is new."]


@pytest.mark.parametrize("en_paquete, avisa", [("Reputation toast", False), ("Aviso de reputacion", True)])
def test_guion_extraido_por_una_version_anterior(omn, tmp_path, capsys, en_paquete, avisa):
    """Se olvida lo que no era dialogo, se conserva lo traducido y se avisa si ya se habia cambiado en el juego."""
    (tmp_path / "d.unity3d.bak").write_bytes(b"x")
    out, arbol = tmp_path / "d.unity3d_omnibus", guion({"~aa1": "¡Hola, Alex!"})
    arbol["references"][0]["text"] = en_paquete
    u = omn._TextosUnicos(out)
    u.anadir("level0", 1, [(["references", 0, "text"], "Reputation toast", "Aviso de reputacion", en_paquete),
                           (["textMap", "idToText", "values", 0], "Oh hey Alex!", "¡Hola, Alex!", "¡Hola, Alex!")])
    u.guardar()
    (out / "manifiesto.json").write_text(json.dumps({"asset": str(tmp_path / "d.unity3d"), "hecho": ["texto"], "filtro": 8,
                                                     "typetree": True, "textos": 2, "entradas": []}), encoding="utf-8")
    extraer(omn, tmp_path, {"d.unity3d": [mono(1, arbol)]})
    assert sacados(omn, out) == ["¡Hola, Alex!"] and ("--restaurar" in capsys.readouterr().out) == avisa


def test_ajustes_del_motor_no_se_abren(omn):
    """Las clases de configuracion de Naninovel se saltan; las del juego, no."""
    gen = NS(ultima_clase="")
    lector = omn._LectorMono(gen)

    def objeto(sid, clase, abiertos):
        def nodo():
            gen.ultima_clase = clase
            return NS(m_Type="MonoBehaviour", m_Name="Base", m_Children=[NS(m_Type="string", m_Name="value", m_Children=[])])
        return NS(serialized_type=NS(script_id=sid, old_type_hash=b"1"), _get_typetree_node=nodo,
                  read_typetree=lambda n=None: abiertos.append(clase) or {"value": "Open the door"})
    abiertos: list = []
    for _ in range(2):
        assert lector.leer(objeto(b"a", "Naninovel.AudioConfiguration", abiertos)) == (None, None)
        assert lector.leer(objeto(b"b", "Demo.Dialogo", abiertos))[0] == {"value": "Open the door"}
    assert abiertos == ["Demo.Dialogo"] * 2


# ---------- N-30: el juego ya trae castellano
def test_documento_de_guion(omn, tmp_path):
    p = tmp_path / "1_Ana.txt"
    p.write_bytes(GUION.encode("utf-8"))
    h = omn.detectar(p, tmp_path, AUTO)
    d = h.parse(p.read_bytes(), p)
    assert h.nombre == "naniloc" and d.hechos == {0}
    assert d.textos == ["¡Hola, Alex!", "Hey |! What are you doing here?", "Come a little closer."]
    assert d.render(d.textos) == GUION.encode("utf-8")
    nuevo = d.render(["¡Hola, Alex!", "¡Eh, |! ¿Qué haces aquí?", "Acércate un poco."])
    assert nuevo.decode() == GUION.replace("here?\n\n", "here?\n¡Eh, |! ¿Qué haces aquí?\n", 1).replace("closer.\n\n", "closer.\nAcércate un poco.\n")
    assert h.parse(nuevo, p).hechos == {0, 1, 2}


def test_documento_de_menus_y_de_otro_idioma(omn, tmp_path):
    p = tmp_path / "2_DefaultUI.txt"
    p.write_bytes(MENU.encode())
    d = omn.detectar(p, tmp_path, AUTO).parse(p.read_bytes(), p)
    assert d.textos == ["NO", "Are you sure you want to quit?", "GUARDAR"] and d.hechos == {2}
    assert b"Title.Message: \xc2\xbfSalir?\n" in d.render(["NO", "¿Salir?", "GUARDAR"])
    p.write_bytes(MENU.replace("Spanish <es>", "French <fr>").encode())
    assert omn.detectar(p, tmp_path, AUTO) is None


def test_completa_los_huecos_y_respeta_lo_hecho(servidor, tmp_path):
    g = tmp_path / "juego"
    g.mkdir()
    frances = GUION.replace("Spanish <es>", "French <fr>").encode()
    (g / "Ana_es.txt").write_bytes(GUION.encode("utf-8"))
    (g / "Ana_fr.txt").write_bytes(frances)
    fo.reset()
    rc, out, _ = L.ejecutar(g, servidor, modo="inventar")
    lineas = (g / "Ana_es.txt").read_text(encoding="utf-8").split("\n")
    assert rc == 0 and "¡Hola, Alex!" in lineas and (g / "Ana_fr.txt").read_bytes() == frances, out[-2000:]
    hey, ven = (lineas[lineas.index(x) + 1] for x in ("; Hey |! What are you doing here?", "; Come a little closer."))
    assert hey.count("|") == 1 and ven and "closer" not in ven
    antes = L.arbol_hash(g)["Ana_es.txt"]
    L.ejecutar(g, servidor, modo="inventar")
    assert L.arbol_hash(g)["Ana_es.txt"] == antes


@pytest.mark.parametrize("paquete_doc", ["a.unity3d", "d.unity3d", "z.unity3d"])
def test_no_repite_lo_que_ya_tiene_documento(omn, tmp_path, capsys, paquete_doc):
    """El documento puede ir en el mismo paquete que el guion o en otro, leido antes o despues."""
    paquetes = {"d.unity3d": [mono(1, guion({"~aa1": "Oh hey Alex!", "~zz9": "This line is new."}))]}
    paquetes.setdefault(paquete_doc, []).append(documento(GUION))
    extraer(omn, tmp_path, paquetes)
    assert sacados(omn, tmp_path / "d.unity3d_omnibus") == ["This line is new."]
    assert "Elige Spanish" in capsys.readouterr().out


def test_documento_de_otro_idioma_no_cuenta(omn, tmp_path):
    extraer(omn, tmp_path, {"d.unity3d": [mono(1, guion({"~aa1": "Oh hey Alex!"})), documento(GUION.replace("Spanish <es>", "French <fr>"))]})
    assert sacados(omn, tmp_path / "d.unity3d_omnibus") == ["Oh hey Alex!"]

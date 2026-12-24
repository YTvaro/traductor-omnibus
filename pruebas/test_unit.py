"""Pruebas unitarias de la auditoria sobre una COPIA de traductor_omnibus.py. Nada toca juegos reales."""
import importlib.util
import json
import os
import sys
import types
from pathlib import Path

import pytest

SRC = os.environ["OMNIBUS_SRC"]
SALIDA = Path(os.environ.get("OMNIBUS_OUT", "/tmp")) / "observaciones.json"
OBS = {}


@pytest.fixture(scope="session")
def omn(tmp_path_factory):
    home = tmp_path_factory.mktemp("home")
    os.environ["HOME"] = str(home)
    os.environ["USERPROFILE"] = str(home)
    spec = importlib.util.spec_from_file_location("omn", SRC)
    m = importlib.util.module_from_spec(spec)
    sys.modules["omn"] = m
    spec.loader.exec_module(m)
    return m


def pytest_sessionfinish(session, exitstatus):
    SALIDA.write_text(json.dumps(OBS, ensure_ascii=False, indent=1), encoding="utf-8")


@pytest.fixture(scope="session", autouse=True)
def _volcar():
    yield
    SALIDA.write_text(json.dumps(OBS, ensure_ascii=False, indent=1), encoding="utf-8")


MUESTRAS = ["\\C[2]Hello\\C[0], \\N[1]! How are you?", "{i}Hello{/i} [name], you have %d coins",
            "<color=#FF0000>Danger</color>!", "Line1\nLine2", "[FF0000]Red[-] text {0} done",
            "%(name)s says hi", "  Hello  ", "<speed=0>Fast</speed>"]


@pytest.mark.parametrize("fmt_name", ["FMT_UTAGE", "FMT_RENPY", "FMT_RPGM", "FMT_XUNITY", "FMT_VN", "FMT_TSV",
                                      "FMT_GEN", "FMT_PO", "FMT_NANI", "FMT_GODOT"])
def test_mask_unmask_ida_y_vuelta(omn, fmt_name):
    fmt = getattr(omn, fmt_name)
    for s in MUESTRAS:
        masked, tokens, pre, post = omn.mask(s, fmt)
        assert omn.unmask(masked, tokens, pre, post) == s, (fmt_name, s)


@pytest.mark.parametrize("src,tokens,out,esperado", [
    ("Hello [T0] there", ["{i}"], "Hola ahí", "marcadores perdidos o repetidos"),
    ("Hello [T0] there", ["{i}"], "Hola [T0] [T1] ahí", "marcadores sobrantes"),
    ("Hello [T0] there", ["{i}"], "Hola [T0] [T0] ahí", "marcadores perdidos o repetidos"),
    ("Hello world", [], "Hola <b>mundo</b>", "etiqueta inventada"),
    ("Hello world", [], "I'm sorry, but I can't help with that request.", "rechazo del modelo"),
    ("Where are you going today my friend", [], "Where are you going today my friend", "salida en ingles"),
    ("Hello there friend", [], "Hola 你好", "caracteres asiaticos sin traducir"),
    ("Yes", [], "x" * 100, "demasiado larga"),
    ("Hello world, this is a long line", [], "Hi", "demasiado corta"),
    ("Hello", [], "", "vacia"),
    ("Hello", [], 5, "vacia"),
    ("Hello [T0] there", ["{i}"], "Hola [T0] ahí", None),
    ("Hello world", [], "Here is the translation: Hola mundo", "comentario del modelo"),
])
def test_motivo_invalido(omn, src, tokens, out, esperado):
    assert omn.motivo_invalido(src, tokens, out, omn.FMT_RPGM) == esperado


def test_motivo_invalido_nombre_protegido(omn, monkeypatch):
    caso = ("Nestor, come here now", [], "Norberto, ven aquí ahora", omn.FMT_RPGM)
    assert omn.motivo_invalido(*caso) is None                    # de serie no hay ningun nombre protegido
    monkeypatch.setattr(omn, "PROTEGIDOS", {"Nestor"})
    assert omn.motivo_invalido(*caso) == "falta nombre protegido"


def test_detectar_problemas_reales(omn):
    ps = omn.detectar_problemas("Has encontrado 10 monedas.", "You found 100 gold coins.")
    assert any("numbers changed" in p for p in ps)
    ps = omn.detectar_problemas("Gracias, Tanaka, por ayudarme.", "Thank you, Tanaka-san, for helping me.")
    assert any("honorific" in p for p in ps)
    ps = omn.detectar_problemas("¡Por favor, cállate!", "Shut the fuck up, you bastard!")
    assert any("censorship" in p for p in ps)
    ps = omn.detectar_problemas("¿Dónde está mi celular?", "Where is my phone?")
    assert any("Latin American" in p for p in ps)


def test_numeros_con_formatos_distintos(omn):
    # 10,000 -> 10.000 / "veinte" / romano: no deben marcarse como alterados
    na = omn.numeros_alterados
    assert na("You have 10,000 gold", "Tienes 10.000 de oro") == []
    assert na("You have 20 gold", "Tienes veinte monedas") == []
    assert na("Cost: 1,000,000 yen", "Cuesta 1.000.000 yenes") == []
    assert na("You found 100 gold coins.", "Has encontrado 10 monedas de oro.")
    assert na("Wait 45 minutes", "Espera un rato")


def test_sin_protegidos_por_defecto(omn, monkeypatch):
    """De serie no hay nombres protegidos y no se anade nada al prompt; si el usuario pone uno, si viaja."""
    assert omn.PROTEGIDOS == set()
    tr = omn.Traductor("http://x", "m")
    assert tr._system() == omn.SYSTEM_PROMPT
    monkeypatch.setattr(omn, "PROTEGIDOS", {"Nestor"})
    assert "PROTECTED NAMES" in tr._system() and "Nestor" in tr._system()


def test_restaurar_protegidos(omn, monkeypatch):
    assert omn.restaurar_protegidos("Hola, Néstor") == "Hola, Néstor"
    monkeypatch.setattr(omn, "PROTEGIDOS", {"Nestor"})
    assert omn.restaurar_protegidos("Hola, Néstor") == "Hola, Nestor"


CASOS_IDIOMA = {
    # (texto, debe_traducirse)
    "Hello, how are you today?": True, "Je ne sais pas ce que tu veux": True,
    "Eu não sei o que você quer": True, "こんにちは": True, "你好": True, "Chto eto takoe?": True,
    "Start game": True, "Ich habe keine Ahnung was du meinst": True, "Non so cosa vuoi da me": True,
    "Hola, ¿cómo estás hoy?": False, "player_name": False, "images/bg.png": False,
    "E_ana>=3 && day>=5": False, "#FF0000": False, "v1.2.3": False, "OK": False, "HP": False,
    "Estoy bien, muchas gracias.": False, "Vamos a la playa mañana": False,
    "Guardar partida": False, "Nueva partida": False, "Salir al menú": False, "Opciones": False,
    "Cargar partida": False, "Continuar": False,
    "No way, I can't do this": True, "Me and my friend are here": True, "Come on, let's go": True,
    "I'm so tired, no more": True, "Sin City is dangerous": True,
}


def test_deteccion_de_idioma_tabla(omn):
    resultados = {t: omn.necesita_traduccion(t, omn.FMT_NONE) for t in CASOS_IDIOMA}
    fallos = {t: (got, CASOS_IDIOMA[t]) for t, got in resultados.items() if got != CASOS_IDIOMA[t]}
    OBS["idioma_tabla_total"] = len(CASOS_IDIOMA)
    OBS["idioma_tabla_fallos"] = fallos
    # lo importante (nada de codigo/rutas/castellano claro se manda al modelo; ingles/ja/fr si)
    clave = {k: v for k, v in CASOS_IDIOMA.items() if k in (
        "Hello, how are you today?", "Je ne sais pas ce que tu veux", "こんにちは", "Hola, ¿cómo estás hoy?",
        "player_name", "images/bg.png", "E_ana>=3 && day>=5", "#FF0000", "OK")}
    assert all(resultados[k] == v for k, v in clave.items())


def test_idioma_de(omn):
    assert omn.idioma_de(["Hello there my friend"]) == "en"
    assert omn.idioma_de(["こんにちは"]) == "ja"
    assert omn.idioma_de(["안녕하세요"]) == "ko"
    assert omn.idioma_de(["Привет"]) == "ru"
    OBS["idioma_de_fr"] = omn.idioma_de(["Je ne sais pas ce que vous voulez de moi"])
    OBS["idioma_de_pt"] = omn.idioma_de(["Eu não sei o que você quer de mim"])
    OBS["idioma_de_zh"] = omn.idioma_de(["你好，我是新来的学生"])
    OBS["idioma_de_ja_solo_kanji"] = omn.idioma_de(["攻撃力"])


def test_cache_sospechosa(omn):
    cs = omn.cache_sospechosa
    assert cs("Where are you going today my friend", "Where are you going today my friend")
    assert cs("Hello there friend", "Hola 你好")
    assert cs("Hello world", "I'm sorry, but I can't help with that request.")
    assert cs("Okay, let's go", "Okay, vamos")
    assert not cs("Hello", "Hola")
    assert not cs("Okay, let's go", "Vale, vamos")
    # cifras cambiadas, honorificos perdidos y censura (el modo estricto va por defecto)
    assert cs("You found 100 gold coins.", "Has encontrado 10 monedas de oro.")
    assert cs("Shut the fuck up, you bastard!", "¡Por favor, cállate!")
    assert cs("Thank you, Tanaka-san, for helping me.", "Gracias, Tanaka, por ayudarme.")


def test_escritura_atomica(omn, tmp_path):
    p = tmp_path / "a.json"
    p.write_bytes(b"viejo")
    omn.escritura_atomica(p, b"nuevo")
    assert p.read_bytes() == b"nuevo" and not (tmp_path / "a.json.tmp").exists()
    os.chmod(p, 0o444)                      # solo lectura
    omn.escritura_atomica(p, b"otro")
    assert p.read_bytes() == b"otro"


def test_escritura_atomica_fallo_no_corrompe(omn, tmp_path, monkeypatch):
    p = tmp_path / "a.json"
    p.write_bytes(b"original")
    monkeypatch.setattr(omn.time, "sleep", lambda s: None)

    def boom(a, b):
        raise PermissionError("bloqueado")
    monkeypatch.setattr(omn.os, "replace", boom)
    with pytest.raises(PermissionError):
        omn.escritura_atomica(p, b"nuevo")
    monkeypatch.undo()
    assert p.read_bytes() == b"original"
    assert not (tmp_path / "a.json.tmp").exists()


def test_hacer_backup_no_pisa(omn, tmp_path):
    p = tmp_path / "x.txt"
    p.write_bytes(b"v1")
    args = types.SimpleNamespace(no_backup=False)
    omn.hacer_backup(p, b"v1", args)
    omn.hacer_backup(p, b"v2-nueva-version", args)
    assert (tmp_path / "x.txt.bak").read_bytes() == b"v1"      # el .bak queda con la primera version para siempre
    args.no_backup = True
    q = tmp_path / "y.txt"
    omn.hacer_backup(q, b"z", args)
    assert not (tmp_path / "y.txt.bak").exists()


def test_json_roundtrip_formatos(omn, tmp_path):
    h = omn.HANDLERS["rpgmaker"]
    compacto = '{"displayName":"Aldea","events":[null,{"pages":[{"list":[{"code":401,"indent":0,"parameters":["Hola \\u00e9"]}]}]}]}'
    p = tmp_path / "Map001.json"
    parsed = h.parse(compacto.encode(), p)
    OBS["json_compacto_identico"] = parsed.render(list(parsed.textos)) == compacto.encode()
    # JSON con indentacion de 4 espacios y escapes: se reescribe con indent=2
    bonito = json.dumps(json.loads(compacto), indent=4)
    parsed = h.parse(bonito.encode(), p)
    salida = parsed.render(list(parsed.textos))
    OBS["json_indent4_identico"] = salida == bonito.encode()
    assert json.loads(salida) == json.loads(bonito)          # semanticamente igual


def test_json_claves_duplicadas_y_numeros(omn, tmp_path):
    h = omn.HANDLERS["rpgmaker"]
    p = tmp_path / "Items.json"
    raw = b'[null,{"id":1,"name":"Potion","description":"Heals","price":1e3,"flag":true,"x":1.50}]'
    parsed = h.parse(raw, p)
    salida = parsed.render(list(parsed.textos))
    OBS["json_numeros_reserializados"] = salida.decode()
    assert json.loads(salida) == json.loads(raw)   # cambia el formato (FUN-10), nunca el valor


def test_rpgmaker_huecos(omn, tmp_path):
    h = omn.HANDLERS["rpgmaker"]
    mapa = {"displayName": "Old Village", "events": [None, {"pages": [{"list": [
        {"code": 101, "indent": 0, "parameters": ["Actor1", 0, 0, 2, "Tanaka"]},
        {"code": 401, "indent": 0, "parameters": ["Hello"]},
        {"code": 102, "indent": 0, "parameters": [["Yes", "No"], 1]},
        {"code": 320, "indent": 0, "parameters": [1, "NewName"]},
        {"code": 355, "indent": 0, "parameters": ["$gameVariables.setValue(1, 'Hello World')"]},
        {"code": 108, "indent": 0, "parameters": ["comentario del desarrollador"]},
        {"code": 357, "indent": 0, "parameters": ["Plugin", "cmd", "txt", {"msg": "Some text"}]},
    ]}]}]}
    parsed = h.parse(json.dumps(mapa).encode(), tmp_path / "Map001.json")
    textos = parsed.textos
    OBS["rpgm_textos_extraidos"] = textos
    assert "Hello" in textos and "Old Village" in textos and "Tanaka" in textos
    assert "$gameVariables.setValue(1, 'Hello World')" not in textos      # script no se toca
    OBS["rpgm_no_cubre_plugin_357"] = "Some text" not in textos


RPY = '''define e = Character("Eileen", color="#c8ffc8")
default points = 0
init python:
    greeting = "Hello world, this is data"
label start:
    scene bg room
    show eileen happy
    e "Hello, welcome to the game! It is a nice day."
    "She smiled at me and said nothing more."
    e happy "Wait, [player_name]! {i}Do not{/i} leave yet." with dissolve
    extend " more text here"
    menu:
        "Go to the park":
            jump park
        "Stay at home" if points > 1:
            jump home
    $ renpy.notify("Saved!")
    if mood == "angry":
        pass
    play music "audio/theme.ogg"
    call screen confirm("Are you sure you want to quit?")
    return
screen main_menu():
    style_prefix "main_menu"
    textbutton _("Start Game") action Start()
    text "Version one" size 20
    vbox:
        id "what"
translate spanish strings:
    old "Hello old"
    new ""
'''


def test_renpy_solo_traduce_dialogos(omn, tmp_path):
    h = omn.HANDLERS["renpy"]
    omn.HRenpy.LIT_PY = False
    p = tmp_path / "game" / "script.rpy"
    parsed = h.parse(RPY.encode(), p)
    tr = parsed.render(["@@" + t + "@@" for t in parsed.textos])
    antes, despues = RPY.splitlines(), tr.decode().splitlines()
    cambiadas = [antes[i].strip() for i in range(len(antes)) if antes[i] != despues[i]]
    OBS["renpy_lineas_cambiadas"] = cambiadas
    esperadas_algunas = ['e "Hello, welcome to the game! It is a nice day."', '"She smiled at me and said nothing more."',
                         '"Go to the park":', 'textbutton _("Start Game") action Start()']
    for e in esperadas_algunas:
        assert e in cambiadas, e
    # NUNCA deben cambiar codigo, ids ni estilos
    prohibidas = ['style_prefix "main_menu"', 'id "what"', 'play music "audio/theme.ogg"', 'scene bg room',
                  'if mood == "angry":', 'greeting = "Hello world, this is data"', 'jump park']
    for x in prohibidas:
        assert x not in cambiadas, x


def test_renpy_comillas_se_escapan(omn, tmp_path):
    h = omn.HANDLERS["renpy"]
    omn.HRenpy.LIT_PY = False
    p = tmp_path / "game" / "s.rpy"
    src = 'label start:\n    e "Hello there my friend"\n'
    parsed = h.parse(src.encode(), p)
    out = parsed.render(['Dijo "hola" y se fue'])
    assert b'Dijo \\"hola\\" y se fue' in out


def test_naninovel_y_xunity_y_po_detectan(omn, tmp_path):
    base = tmp_path
    args = types.SimpleNamespace(tipo="auto")
    (base / "a.txt").write_text("Confirmation.Yes: YES\nConfirmation.No: NO\nTitle.Start: Start Game\n", encoding="utf-8")
    (base / "b.txt").write_text("Hello there my friend=\nGood morning to you=\nHow are you doing today=\n", encoding="utf-8")
    (base / "c.po").write_text('msgid "Hello"\nmsgstr ""\n\nmsgid "Bye"\nmsgstr ""\n', encoding="utf-8")
    assert omn.detectar(base / "a.txt", base, args).nombre == "naninovel"
    assert omn.detectar(base / "b.txt", base, args).nombre == "xunity"
    assert omn.detectar(base / "c.po", base, args).nombre == "po"


def test_xunity_regex_y_vacios(omn, tmp_path):
    h = omn.HANDLERS["xunity"]
    raw = b'r:"^Hello (\\d+)$"=Hola $1\nHello there my friend=\nGood bye=Adios\n'
    parsed = h.parse(raw, tmp_path / "t.txt")
    assert "Hello there my friend" in parsed.textos
    assert not any(t.startswith("r:") for t in parsed.textos)


def test_godot_gd_dialogo_y_operador_or(omn, tmp_path):
    h = omn.HANDLERS["godot"]
    gd = 'extends Node\nfunc f():\n\tif a || b:\n\t\tpass\n\tvar l = ["Rose||Hello there, [sfx door]who is it?", "x || y"]\n'
    parsed = h.parse(gd.encode(), tmp_path / "a.gd")
    assert parsed.textos == ["Hello there, [sfx door]who is it?"]
    assert parsed.quien == ["Rose"]


def test_filtrar_por_idioma(omn, tmp_path):
    base = tmp_path
    rutas = [base / "game" / "script.rpy", base / "game" / "tl" / "spanish" / "a.rpy", base / "game" / "tl" / "french" / "a.rpy"]
    args = types.SimpleNamespace(sin_politica_idiomas=False, traducir_base=False)
    r = omn.filtrar_por_idioma(rutas, base, args)
    assert r == [rutas[1]]          # con carpeta de espanol el guion base NO se traduce


def test_version_en_nombre(omn):
    assert omn.separar_version("Mi juego v1.2") == ("Mi juego", "1.2")
    assert omn.separar_version("Game 2") == ("Game 2", "")
    assert omn.separar_version("X (1.2.3b)")[1] == "1.2.3b"


def test_etiquetas_aprendidas_ruby(omn):
    assert omn.forma_etiqueta("\\ruby<A|b>") == omn.forma_etiqueta("\\ruby<C|d>")
    assert omn.forma_etiqueta("\\C[12]") == omn.forma_etiqueta("\\C[3]")


def test_puntuacion(omn):
    assert omn.arreglar_puntuacion("Hola, como estas?") == "Hola, ¿como estas?"
    assert omn.arreglar_puntuacion("Que bien!") == "¡Que bien!"
    assert omn.arreglar_puntuacion("está bien?") == "está bien?"       # fragmento en minuscula: no se toca


def test_alinear_y_verificar_detecta_etiquetas(omn, tmp_path):
    h = omn.HANDLERS["rpgmaker"]
    p = tmp_path / "Map001.json"
    orig = {"events": [None, {"list": [{"code": 401, "parameters": ["\\C[2]Hello\\C[0] there"]}]}]}
    p.write_text(json.dumps(orig, separators=(",", ":")), encoding="utf-8")
    parsed = h.parse(p.read_bytes(), p)
    originales = list(parsed.textos)
    nuevos = ["\\C[2]Hola\\C[3] ahí"]               # etiqueta cambiada
    p.write_bytes(parsed.render(nuevos))
    inf = omn.verificar(p, h, parsed, originales)
    assert inf["alteradas"] == [0]


def test_ollama_comprobar_sin_servidor(omn):
    tr = omn.Traductor("http://127.0.0.1:9", "m")
    with pytest.raises(SystemExit) as e:
        tr.comprobar()
    OBS["sin_ollama_mensaje"] = str(e.value)[:160]


def test_sin_ruta_personal_en_el_codigo(omn):
    import re
    assert omn.DEFAULT_DIR == ""
    src = Path(SRC).read_text(encoding="utf-8")
    assert not re.search(r"(?i)[a-z]:[\\/]+users[\\/]+\w|/home/\w|/Users/\w", src)


def test_hashes_no_criptograficos(omn):
    """MD5/SHA1 se usan para huellas e integridad de .pck (md5 lo impone Godot): no es un problema de seguridad real."""
    import re
    src = Path(SRC).read_text(encoding="utf-8")
    OBS["usos_sha1_md5"] = len(re.findall(r"hashlib\.(?:sha1|md5)", src))


def test_no_hay_shell_ni_eval(omn):
    import re
    src = Path(SRC).read_text(encoding="utf-8")
    OBS["shell_true"] = len(re.findall(r"shell\s*=\s*True", src))
    OBS["os_system"] = len(re.findall(r"os\.system|os\.popen", src))
    OBS["eval_exec_pickle"] = len(re.findall(r"\beval\(|\bexec\(|pickle|marshal|yaml\.load", src))
    assert OBS["shell_true"] == 0 and OBS["os_system"] == 0 and OBS["eval_exec_pickle"] == 0


@pytest.mark.parametrize("trozo, es", [("[Laughs]", False), ("<3", False), ("[wave=3]", True), ("[shake]", True), ("{big}", True),
                                       ("<size=20>", True), ("<br/>", True), ("%name%", True)])
def test_que_se_aprende_como_etiqueta(omn, trozo, es):
    assert omn._parece_etiqueta(trozo) is es

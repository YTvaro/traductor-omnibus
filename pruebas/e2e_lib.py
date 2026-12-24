"""Ayudas para las pruebas de extremo a extremo: juegos sinteticos + Ollama simulado + ejecucion del programa como subproceso.
Todo ocurre en carpetas temporales; el programa se ejecuta con HOME/USERPROFILE redirigidos para que no toque nada real."""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fake_ollama as fo  # noqa: E402

SRC = os.environ["OMNIBUS_SRC"]
MODELO = "dolphin-llama3:8b"


def arbol_hash(base: Path) -> dict:
    out = {}
    for p in sorted(base.rglob("*")):
        if p.is_file():
            out[p.relative_to(base).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()[:12]
    return out


def ejecutar(base: Path, url: str, *extra, modo="good", home: Path | None = None, timeout=120, env_extra=None,
             memoria: Path | None = None, sin_defaults=False):
    fo.Estado.modo = modo
    home = home or (base.parent / "home")
    home.mkdir(exist_ok=True)
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    env.pop("GDRE_TOOLS", None)
    env.update(env_extra or {})
    cmd = [sys.executable, "-I", SRC, "--dir", str(base)]
    if not sin_defaults:
        cmd += ["--url", url, "--model", MODELO, "--no-instalar", "--memoria", str(memoria or (base.parent / "mem"))]
    cmd += list(extra)
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout, env=env, cwd=str(base.parent))
        return r.returncode, r.stdout + r.stderr, time.time() - t0
    except subprocess.TimeoutExpired as e:
        return "timeout", ((e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")), time.time() - t0


# ------------------------------------------------------------------ juegos sinteticos
FRASES_RPGM = [
    "\\C[2]Hello\\C[0], \\N[1]! How are you today?",
    "I am fine, thank you very much.",
    "You found 100 gold coins.",
    "Thank you, Tanaka-san, for helping me.",
    "Shut the fuck up, you bastard!",
    "Where did you put my phone, Nadine?",
    "Nestor, come here right now.",
]


def crear_rpgm(raiz: Path, extra_frases=()) -> Path:
    raiz.mkdir(parents=True, exist_ok=True)
    d = raiz / "juego" / "www" / "data"
    d.mkdir(parents=True)
    lista = [{"code": 101, "indent": 0, "parameters": ["Actor1", 0, 0, 2]}]
    for f in list(FRASES_RPGM) + list(extra_frases):
        lista.append({"code": 401, "indent": 0, "parameters": [f]})
    lista.append({"code": 102, "indent": 0, "parameters": [["Yes, please", "No, thanks"], 1]})
    lista.append({"code": 355, "indent": 0, "parameters": ["$gameVariables.setValue(1, 5)"]})
    lista.append({"code": 0, "indent": 0, "parameters": []})
    mapa = {"displayName": "Old Village", "events": [None, {"id": 1, "name": "EV001", "x": 3, "y": 4,
                                                              "pages": [{"list": lista, "conditions": {}}]}]}
    (d / "Map001.json").write_text(json.dumps(mapa, separators=(",", ":")), encoding="utf-8")
    items = [None, {"id": 1, "name": "Healing Potion", "description": "Restores a little health.", "price": 50,
                    "note": "<tag:abc>"}]
    (d / "Items.json").write_text(json.dumps(items, separators=(",", ":")), encoding="utf-8")
    sistema = {"gameTitle": "Continue the adventure", "currencyUnit": "G", "terms": {"messages": {}}}
    (d / "System.json").write_text(json.dumps(sistema, separators=(",", ":")), encoding="utf-8")
    (raiz / "juego" / "www" / "js").mkdir()
    (raiz / "juego" / "www" / "js" / "plugins.js").write_text("var $plugins = [];\n", encoding="utf-8")
    (raiz / "juego" / "package.json").write_text('{"name":"demo","main":"www/index.html"}', encoding="utf-8")
    (raiz / "juego" / "www" / "index.html").write_text("<html></html>", encoding="utf-8")
    return raiz / "juego"


RPY = '''define e = Character("Eileen", color="#c8ffc8")
default points = 0
label start:
    scene bg room
    show eileen happy
    e "Hello, welcome to the game! It is a nice day."
    "She smiled at me and said nothing more."
    e happy "Wait, [player_name]! {i}Do not{/i} leave yet." with dissolve
    menu:
        "Go to the park":
            jump park
        "Stay at home" if points > 1:
            jump home
    $ renpy.notify("Saved!")
    play music "audio/theme.ogg"
    return
screen main_menu():
    style_prefix "main_menu"
    textbutton _("Start Game") action Start()
'''


def crear_renpy(raiz: Path) -> Path:
    g = raiz / "juego" / "game"
    g.mkdir(parents=True)
    (g / "script.rpy").write_text(RPY, encoding="utf-8")
    (g / "options.rpy").write_text('define config.name = _("Continue the adventure")\n', encoding="utf-8")
    return raiz / "juego"

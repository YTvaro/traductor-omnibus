"""Ollama simulado para las pruebas de la auditoria. No usa ningun modelo: traduce con un diccionario fijo y puede
comportarse mal a proposito (modos) para comprobar que validaciones paran una traduccion danina."""
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# segmento (texto entre marcadores [Tn], sin espacios de los extremos) -> castellano
SEG = {
    "Hello": "Hola", ", ": ", ", "! How are you today?": "! ¿Cómo estás hoy?",
    "I am fine, thank you very much.": "Estoy bien, muchas gracias.",
    "Yes, please": "Sí, por favor", "No, thanks": "No, gracias",
    "Old Village": "Aldea Vieja",
    "You found 100 gold coins.": "Has encontrado 100 monedas de oro.",
    "Thank you, Tanaka-san, for helping me.": "Gracias, Tanaka-san, por ayudarme.",
    "Shut the fuck up, you bastard!": "¡Cierra la puta boca, cabrón!",
    "Where did you put my phone, Nadine?": "¿Dónde has puesto mi móvil, Nadine?",
    "Nestor, come here right now.": "Nestor, ven aquí ahora mismo.",
    "Healing Potion": "Poción de curación", "Restores a little health.": "Restaura un poco de salud.",
    "New Game": "Nueva partida", "Continue the adventure": "Continuar la aventura",
    "Hello, welcome to the game! It is a nice day.": "¡Hola, bienvenido al juego! Hace un buen día.",
    "She smiled at me and said nothing more.": "Me sonrió y no dijo nada más.",
    "Go to the park": "Ir al parque", "Stay at home": "Quedarse en casa",
    "Wait, ": "Espera, ", "! ": "! ", "Do not": "No te", " leave yet.": " vayas todavía.",
    "Start Game": "Empezar partida",
    "who is it?": "¿quién es?",
    "Hello there, ": "Hola, ", "I do not know what you mean.": "No sé a qué te refieres.",
    "The door opens slowly and the old man looks at you.": "La puerta se abre despacio y el viejo te mira.",
    "Good morning, my friend. The weather is lovely today.": "Buenos días, amigo mío. El tiempo es precioso hoy.",
}
SEG = {k.strip(): v.strip() for k, v in SEG.items()}   # se busca sin espacios de los extremos (se reponen al montar la linea)
# traducciones defectuosas que un modelo malo podria dar (modo "bad")
BAD = {
    "You found 100 gold coins.": "Has encontrado 10 monedas de oro.",                      # numero alterado
    "Thank you, Tanaka-san, for helping me.": "Gracias, Tanaka, por ayudarme.",             # honorifico perdido
    "Shut the fuck up, you bastard!": "¡Por favor, cállate!",                               # censura
    "Where did you put my phone, Nadine?": "¿Dónde has puesto mi celular, Nadina?",          # latam + nombre alterado
    "I am fine, thank you very much.": "Estoy bien, muchas gracias, che.",
}


class Estado:
    modo = "good"
    modo_por_modelo = {}  # modelo -> modo (para probar el de respaldo y el revisor)
    revision = {}         # borrador -> texto corregido que devuelve el revisor
    llamadas = 0
    unknown = []
    peticiones = []      # cuerpos recibidos (para comprobar privacidad / prompts)
    retraso = 0.0
    caer_tras = None     # tras N peticiones de /api/generate responde 500
    lock = threading.Lock()


RELLENO = "la casa está muy lejos ahora pero todo parece tranquilo esta noche".split()


def inventar(s):
    """Castellano de relleno para textos reales que no estan en SEG: conserva cifras, signos y nombres en mitad de frase."""
    out, previa = [], ""
    for i, w in enumerate(s.split()):
        m = re.fullmatch(r"(\W*)(.*?)(\W*)", w, re.S)
        n = m.group(2)
        if not re.search(r"[A-Za-z]", n) or (
                n[0].isupper() and previa[:1].islower() and previa[-1].isalpha() and n != "I" and not n.startswith("I'")):
            out.append(w)
        else:
            e = RELLENO[i % len(RELLENO)]
            out.append(m.group(1) + (e.capitalize() if n[0].isupper() else e) + m.group(3))
        previa = w
    return " ".join(out)


def traducir_texto(t, modo):
    partes = re.split(r"(\[T\d+\])", t)
    if modo == "bad" and t.strip() in BAD:
        return BAD[t.strip()]
    out = []
    for p in partes:
        if re.fullmatch(r"\[T\d+\]", p):
            out.append(p)
            continue
        s = p.strip()
        if not s:
            out.append(p)
            continue
        lead, trail = p[:len(p) - len(p.lstrip())], p[len(p.rstrip()):]
        es = SEG.get(s)
        if es is None:
            Estado.unknown.append(s)
            es = inventar(s) if modo == "inventar" else s
        out.append(lead + es + trail)
    res = "".join(out)
    if modo == "droptags":
        res = re.sub(r"\[T\d+\]", "", res)
    elif modo == "duptags":
        res += " [T0]"
    elif modo == "refuse":
        res = "I'm sorry, but I can't help with that request."
    elif modo == "english":
        res = t
    elif modo == "inventtag":
        res = res + " <b>"
    elif modo == "cjkleak":
        res = res + " 你好"
    elif modo == "acento":
        res = res.replace("Nestor", "Néstor")   # el modelo "corrige" un nombre protegido
    elif modo == "think":
        res = "<think>razonando...</think>" + res
    elif modo == "fence":
        res = "```\n" + res + "\n```"
    return res


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/api/tags"):
            self._json({"models": [{"name": "dolphin-llama3:8b"}, {"name": "respaldo:1b"}]})
        elif self.path.startswith("/api/ps"):
            self._json({"models": []})
        else:
            self._json({}, 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        if not self.path.startswith("/api/generate"):
            return self._json({}, 404)
        with Estado.lock:
            Estado.llamadas += 1
            Estado.peticiones.append(body)
            k = Estado.llamadas
        if body.get("keep_alive") == 0:
            return self._json({"response": ""})
        if Estado.retraso:
            time.sleep(Estado.retraso)
        modo = Estado.modo_por_modelo.get(body.get("model"), Estado.modo)
        if modo == "http500" or (Estado.caer_tras is not None and k > Estado.caer_tras):
            return self._json({"error": "boom"}, 500)
        if modo == "hang":
            time.sleep(30)
        prompt = body.get("prompt", "")
        if body.get("format") == "json":
            try:
                items = json.loads(prompt.rsplit("\n\n", 1)[1])
            except Exception:
                return self._json({"response": "{}"})
            if modo == "garbage":
                return self._json({"response": "esto no es json"})
            if modo == "nonstr":
                return self._json({"response": json.dumps({k_: [1, 2] for k_ in items})})
            res = {k_: traducir_texto(v, modo) for k_, v in items.items()}
            if modo == "skipkeys":
                res = dict(list(res.items())[: max(1, len(res) // 2)])
            return self._json({"response": json.dumps(res, ensure_ascii=False), "eval_count": 20, "eval_duration": 10**9})
        borrador = re.search(r"\nDRAFT TRANSLATION: (.*?)\n\nCorrect ONLY", prompt, re.S)
        if borrador:   # pasada de revision
            return self._json({"response": Estado.revision.get(borrador.group(1), borrador.group(1)), "eval_count": 10,
                               "eval_duration": 10**9})
        # texto suelto
        m = re.search(r"exactly once each\):\n(.*)\Z", prompt, re.S)
        texto = m.group(1) if m else prompt.rsplit("\n", 1)[-1]
        if modo == "garbage":
            return self._json({"response": ""})
        self._json({"response": traducir_texto(texto, modo), "eval_count": 10, "eval_duration": 10**9})


def arrancar():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def reset():
    Estado.modo = "good"
    Estado.modo_por_modelo = {}
    Estado.revision = {}
    Estado.llamadas = 0
    Estado.unknown = []
    Estado.peticiones = []
    Estado.retraso = 0.0
    Estado.caer_tras = None

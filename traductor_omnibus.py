#!/usr/bin/env python3
"""TRADUCTOR OMNIBUS: descomprime, traduce texto y traduce el texto de las imagenes de un juego, con Ollama local.

Instalacion (una vez):
    pip install requests unrpa UnityPy pillow numpy opencv-python onnxruntime rapidocr

Uso basico:
    python traductor_omnibus.py --dir "C:\\ruta\\del\\juego" --dry-run     # mira que hay, no toca nada
    python traductor_omnibus.py --dir "C:\\ruta\\del\\juego"               # extrae + traduce texto
    python traductor_omnibus.py --dir "C:\\ruta\\del\\juego" --imagenes    # mira TODAS las imagenes, no solo las que busca el
    python traductor_omnibus.py --tipo renpy --solo script --muestra 8     # un motor / un archivo, ver que detecta

FASE 1 Extraccion: .zip (zipfile), .rpa de Ren'Py (unrpa -mp game archivo.rpa) y paquetes Unity
        (*.assets / *.bundle / *.unity3d y las escenas sueltas level0, mainData... con UnityPy: TextAsset, MonoBehaviour y
        las Texture2D con texto).
FASE 2 Texto (se detecta solo, o con --tipo): Unity JSON "english" (Utage), XUnity .txt (Original=Traduccion),
        Ren'Py .rpy, RPG Maker MV/MZ .json (dialogos 401/405/102/101, nombre del mapa, nombres/descripciones/mensajes de la
        base de datos y System.json: titulo, moneda y terminos de menus y combate) y VN .txt (index/hablante).
FASE 3 Imagenes (menus y botones que son dibujos; --sin-imagenes la quita): OCR -> traduccion -> inpainting (OpenCV) -> texto nuevo (Pillow).
FASE 4 Reinyeccion de lo traducido dentro de los paquetes Unity (con .bak del paquete original). El paquete nuevo se
        VUELVE A ABRIR y se valida antes de sustituir el original; no se tocan atlas/fuentes; cada cambio queda en
        .omnibus_cambios.json.

GODOT (.pck): la FASE 1 saca el .pck a <juego>.pck_godot/ (scripts .gd y escenas .tscn en texto; si los scripts van compilados
        (.gdc) los descompila GDRE Tools: --gdre RUTA, la variable GDRE_TOOLS o el PATH; nunca se usa uno que este en la
        carpeta del juego). La FASE 2 traduce los dialogos
        "personaje||texto" de los .gd (el personaje y los comandos [sfx ...] / [animation ...] no se tocan) y los
        text = "..." de .tscn/.tres, con .bak de cada archivo como siempre. La FASE 4 mete lo traducido en el .pck: guarda
        <juego>.pck.bak, escribe un .pck nuevo, lo vuelve a abrir y lo comprueba antes de sustituir el original, y se niega
        a tocar un .pck cuyo formato no reconoce del todo. --restaurar, --actualizar y --reaplicar funcionan como con Unity.
        No soporta .pck cifrados ni incrustados dentro del .exe.

CODIGOS DE SALIDA: 0 = todo traducido; 1 = no se ha podido empezar (carpeta, modelo u Ollama); 2 = Ollama ha dejado de
        responder a mitad, o argumentos no validos; 3 = ha terminado, pero queda algo sin traducir o sin poder leer.
        Con --dry-run, --restaurar, --diagnosticar y demas modos que no traducen no se usa el 3.

Si un juego Unity se queda cargando / no arranca:
    --diagnosticar   lee el Player.log, lista paquetes cambiados y .bak (no traduce)
    --vigilar        abre el juego y mira: si se cuelga (ventana que no responde, imagen congelada mientras pulsas, error
                     repetido en el log, carga atascada) dice por que, aunque el log no escriba nada; con --auto-restaurar
                     lo repara si ocurre durante la carga. Ajustes: --no-responde-seg --congelado-seg --sin-captura --proceso
    --restaurar      devuelve los paquetes y su catalogo al original (--restaurar texto: los archivos de texto; todo: paquetes, imagenes
                     y texto)

SI SALE UNA VERSION NUEVA DEL JUEGO (--actualizar):
    1) python traductor_omnibus.py --dir "<juego>" --memoria-fuera      (una vez: la memoria queda fuera del juego)
    2) python traductor_omnibus.py --dir "<juego>" --restaurar          (opcional pero recomendable: paquetes originales)
    3) actualiza el juego (misma carpeta o, si la cambias de nombre, renombra tambien la de fuera)
    4) python traductor_omnibus.py --dir "<juego>" --memoria-fuera --version 1.3 [tus opciones de siempre]
       (la version se anota en version.txt, dentro de la carpeta de memoria; al cambiar, --actualizar se activa solo. Si la
       carpeta del juego lleva la version en el nombre -"X v1.3"-, tambien se toma de ahi y la memoria NO depende de ella)
    --actualizar recoge tus correcciones a mano, limpia lo que dejo la version vieja (carpetas *_omnibus y .bak de los
    paquetes que SI han cambiado; los que siguen traducidos o intactos no se tocan), vuelve a extraer, reaplica lo ya
    traducido (sin Ollama) y solo traduce los textos nuevos o cambiados. --dry-run con --actualizar solo informa.

APRENDE CON EL USO (--no-aprender lo desactiva):
  - Tus correcciones a mano se detectan, se guardan, se propagan a las frases iguales y se usan como ejemplos.
  - La memoria de cada juego se guarda dentro de el (.omnibus_memoria y .traducciones.cache). Con --memoria-fuera pasa a
    <--memoria>/juegos/<nombre del juego>/ (se copia, se comprueba y se retira del juego). La memoria que ya se haya
    sacado se sigue usando aunque no repitas la opcion. Si renombras la carpeta del juego, renombra tambien la de fuera.
  - glosario.txt (comun en la carpeta de memoria; propio en juegos/<juego>/ o en el juego): "Original = Traduccion"; se
    pasa al modelo y se comprueba. glosario.sugerido.txt propone nombres propios y cambios de estilo que repites.
  - JSON de estructura desconocida (--tipo generico) y .po: descubre que claves son texto y las recuerda en otros juegos.
  - formatos_desconocidos.txt lista lo que aun no sabe leer; el tamano de lote se ajusta solo por modelo.

NOVEDADES v6 (investigado en la documentacion oficial, issues de GitHub y foros):
  - REN'PY, "ERROR DE VERIFICACION numero de textos distinto (2218 frente a 2219)": con --traducir-base una cadena de codigo
    cuenta como frase segun su contenido (>= 3 palabras, sin '/', ';', '('...). Al traducir ('Yes, of course' -> 'Claro')
    dejaba de contar, la relectura daba menos textos y se REVERTIA el archivo entero (todo en ingles). Ahora la
    verificacion empareja por lineas: acepta que una frase ya traducida no se reconozca y solo falla si de verdad cambia
    la estructura (reproducido y comprobado). Lo mismo en la comprobacion inicial contra el .bak.
  - fallos.log ahora DIAGNOSTICA: cada ERROR DE VERIFICACION trae su causa exacta ("; causa: la linea 812 cambio por fuera
    del texto..."), cada "etiquetas alteradas (revertida)" muestra las etiquetas del original y de la traduccion, y las
    frases de codigo aceptadas pero no releidas salen como "nota:" (el aprendizaje las ignora: no son fallos del modelo).
  - Risas/gemidos/tartamudeos con guiones (Hi-hi, A-h-h, M-mm-m, I-i-i-h) ya no cuentan como ingles pendiente.
  - Ruso escrito con letras latinas (Chto eto? Nichego ne menyaetsya) se reconoce como ruso y se traduce como tal.
  - IDIOMAS DE ORIGEN: ademas de ingles, japones, chino, coreano y ruso, reconoce y traduce frances, aleman, portugues,
    italiano, turco, polaco, indonesio, neerlandes, vietnamita, arabe, hebreo, tailandes, griego y hindi (antes un texto
    en portugues o italiano se tomaba por castellano y se saltaba). El prompt ya no dice "ingles" a ciegas.
  - Etiquetas nuevas: RPG Maker \\fn<fuente> \\picture<imagen> \\fr \\fb \\fi (los nombres de fuente/imagen ya no se
    traducen); Naninovel [char Kohaku.Happy] [wait 1] [i] [br] (comandos en linea).
  - Japones/chino: si el original es CJK, la puntuacion y los numeros de ancho completo que el modelo deja en el castellano
    (！？、。「」＠ １２３) se pasan a la forma normal (« » para 「」). El ingles no se toca.
  - RPG Maker: ahora tambien se traducen el nombre de los personajes (Actors.json), los tipos de equipo/arma/armadura/
    habilidad de System.json y los eventos "cambiar nombre/apodo/perfil" (codigos 320/324/325).
  - ETIQUETAS: patrones de serie ampliados (RPG Maker: \\C[#ff0000], \\n<Nombre>, <br>, <WordWrap>; Unity/XUnity: NGUI
    [FF0000]...[-], [b], [url=..], marcadores .NET {0} {0:N2}, printf %1$s %.2f; Ren'Py: %.1f, %02d). ADEMAS el programa
    APRENDE: toda forma de etiqueta que ve y no conoce (<x>, [x], {x}, \\x, %x, ${x}, :emoji:) se anota; cuando la ve en 3
    textos distintos la enmascara ([T0]...) y la recuerda para los demas juegos (etiquetas_aprendidas.json). El inventario
    legible queda en etiquetas_vistas.txt (carpeta de memoria) y puedes anadir las tuyas en etiquetas.txt
    ("formato = patron", p. ej. "rpgmaker = \\\\ruby<[^>]*>" o "* = @\\w+").
  - Ren'Py: si rpycdec y unrpyc fallan, se reintenta unrpyc con --try-harder y, si sigue fallando, explica el inyector
    un.rpyc de unrpyc (descompila desde dentro del juego; sirve con la sentencia 'camera' y motores modificados).
  - XUnity.AutoTranslator: se revisa AutoTranslatorConfig.ini (Language debe ser es: si no, el plugin ignora las
    traducciones) y se avisa si los .txt estan fuera de la carpeta Translation que lee el plugin. --xunity-no-tocar lo apaga.

NOVEDADES v5 (fallos corregidos y mas cobertura):
  - Los textos CJK de 1-2 caracteres (攻撃, 装備, はい, 你好, 공격...: las etiquetas de menu de casi cualquier juego japones o
    chino) se descartaban como si fueran "OK" o "HP" y nunca se traducian; ahora si (solo se ignoran los ッ/ー sueltos).
  - --apagar ya no apaga el equipo si el programa sale por un error de argumentos, ni tras pulsar Ctrl+C (antes lo
    apagaba aunque esta documentado lo contrario). La ruta de --dir con comilla pegada de Windows ("C:\\X\\") se corrige.
  - Un .zip cuya extraccion se corto a medias (disco lleno, Ctrl+C) se vuelve a extraer en vez de darse por bueno.
  - Los archivos se escriben con fsync (un corte de luz ya no los deja vacios) y el razonamiento <think> de los modelos
    que piensan se descarta aunque la respuesta se corte o solo llegue la etiqueta de cierre.
  - Un texto original sin punto final (botones y etiquetas: "Save", "Start game") ya no vuelve con un punto que el modelo
    le anade ("Guardar."); las abreviaturas (etc., Sr.) y todo lo que ya acababa en puntuacion quedan como estaban.
  - De XUnity.AutoTranslator: las lineas de regex (r:"..."=...) no se mandan al modelo, y un texto que solo cambia en
    los espacios/saltos de linea de los extremos reutiliza la traduccion ya hecha (una llamada menos al modelo).
  - Menos E/S: no se lee entero cada .txt/.po/.json solo para reconocer su formato; el glosario descarta de golpe las
    entradas que no aparecen en la linea. Codigo muerto eliminado (no habia hilos: fuera el Lock y 'paralelo').

NOVEDADES v4 (robustez y velocidad):
  - Si Ollama se cae o deja de responder, el programa se PARA limpio (codigo de salida 2) tras unas pocas peticiones
    fallidas: guarda la cache y NO gasta intentos de ningun texto (antes cada texto perdia un intento y, tras
    MAX_INTENTOS ejecuciones asi, se daba por perdido para siempre). Arregla Ollama y vuelve a ejecutar.
  - Los textos que necesitan --modelo-respaldo se aplazan al final de cada archivo y se hacen todos seguidos: con una GPU
    de 8 GB, cambiar de modelo descarga y carga varios GB, y antes se hacia en cada linea que fallaba.
  - Un rechazo en ingles del modelo ("I'm sorry, but I can't help...") ya no se acepta como traduccion.
  - Avisa si el modelo corre en CPU en vez de en la GPU (mucho mas lento), y muestra progreso, tokens/s y tiempo restante.
  - --timeout / --timeout-una: segundos de espera a Ollama por lote / por texto (GPU lenta: sube uno o baja --batch).
  - Si falla un archivo, el traceback completo queda en errores.log (junto al juego).

NOVEDADES v3 (aprende de sus fallos y no rompe juegos Ren'Py):
  - El lector de Ren'Py sigue los bloques (label/screen/style/python...): solo traduce dialogos, menus, _() y
    text/textbutton de pantallas. style_prefix, id, estilos, acciones... jamas se tocan.
  - Al arrancar audita cada .rpy contra su .bak y revierte lineas peligrosas (repara juegos ya rotos) y lee
    log.txt/traceback.txt del juego (--diagnosticar RUTA): lo que rompio queda en no_traducir.json (global).
  - Aprende de fallos.log (se archiva como fallos.anterior.log): textos dificiles, motivos por modelo y rechazos.

NOVEDADES v2 (calidad de traduccion al castellano de Espana, sin censura):
  - Prompt reescrito: fidelidad total (sin censura ni sermones), castellano peninsular, reglas de "no traducir".
  - Deteccion de rechazos del modelo, de suavizado/censura silenciosa, de latinismos y voseo, de ingles o japones
    que se queda sin traducir, de honorificos/nombres/numeros alterados. Se reintenta y, si hace falta, entra
    --modelo-respaldo. Nunca se acepta una traduccion peor que la anterior.
  - Se repone la puntuacion de apertura (¿ ¡) que los modelos pequenos se dejan.
  - Rutas, archivos, urls, ids y nombres propios conocidos no se mandan al modelo.
  - contexto.txt (o --contexto) describe el juego (genero, epoca, tono, trato entre personajes) y va en cada peticion.
  - proteger.txt / --proteger: nombres que jamas se tocan (de serie no hay ninguno).
  - --modelo-revisor, --modelo-respaldo, --calidad maxima, --num-ctx.
  - Al terminar explica por que queda ingles en el juego (ingles_pendiente.txt): .rpyc sin descompilar, guion base
    fuera de tl/spanish, fallos del modelo.
  - APRENDIZAJE PROPIO: anota que fallos comete cada modelo y cuales corrige con un reintento; los reutiliza en las
    peticiones (lecciones y ejemplos corregidos) y manda directas al respaldo las lineas explicitas de un modelo que
    censura. Resumen en aprendizaje.txt; --olvidar-fallos lo borra. (--no-aprender lo desactiva.)
  - --preparar: paso previo que propone contexto, hablantes y romanizacion de nombres japoneses (preparacion.sugerida.txt).
  - Modelo por idioma: --modelo-en / --modelo-ja (/ -zh / -ko). El idioma se detecta en cada texto; los traductores
    puros (translategemma) van linea a linea y, si fallan, pasa el modelo general (--model / --modelo-respaldo).

Seguridad (todo se conserva): las etiquetas se enmascaran como [T0],[T1]... y se validan estrictamente (motivo_invalido);
el modelo responde JSON por claves (format=json); cache persistente .traducciones.cache; backup .bak de cada
archivo antes de tocarlo; escritura atomica; el resultado se RELEE y se VERIFICA tras guardar (y se restaura
si algo esta roto); al arrancar se hace una comprobacion rapida y se repara lo que dejo un corte a medias.
"""
from __future__ import annotations

import argparse
import base64
import difflib
import gc
import glob
import gzip
import hashlib
import importlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import time
import traceback
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path

import requests

DEFAULT_DIR = ""  # sin carpeta por defecto: hay que indicarla con --dir
DEFAULT_MODEL = "dolphin-llama3:8b"
DEFAULT_URL = "http://localhost:11434"
CACHE_NAME = ".traducciones.cache"
ESTADO_DIR = ".omnibus_estado"
MAX_INTENTOS = 2  # veces que se reintenta un texto que el modelo no consigue traducir antes de darlo por perdido
MARCA = "EN_CURSO"
LOG_NAME = "fallos.log"
REG_IMG = ".omnibus_imagenes.registro"
REG_IMG_AUTO = ".omnibus_imagenes_vistas.registro"   # imagenes sueltas ya miradas al buscar las que llevan texto
SUFIJO_UNITY = "_omnibus"
BOM = b"\xef\xbb\xbf"
MEM_DIR = ".omnibus_memoria"
GLOSARIO = "glosario.txt"
GLOSARIO_SUG = "glosario.sugerido.txt"
PERSONAJES = "personajes.txt"
PERSONAJES_SUG = "personajes.sugerido.txt"
GENEROS = {"f": "female", "fem": "female", "female": "female", "ella": "female", "mujer": "female",
           "chica": "female", "femenino": "female", "she": "female",
           "m": "male", "masc": "male", "male": "male", "el": "male", "él": "male", "hombre": "male",
           "chico": "male", "masculino": "male", "he": "male",
           "n": "neutral", "neutro": "neutral", "neutral": "neutral", "nb": "neutral", "they": "neutral"}
DESCONOCIDOS = "formatos_desconocidos.txt"
MEM_GLOBAL = Path.home() / ".traductor_omnibus"
JUEGOS_DIR = "juegos"  # <--memoria>/juegos/<juego>: la memoria de cada juego, fuera de el
CACHE_FUERA = "traducciones.json"  # nombre de la cache (original -> traduccion) cuando vive fuera del juego
ORIGEN_TXT = "origen.txt"  # ruta del juego al que pertenece una carpeta de memoria
JSON_JUEGO = ("escrito.json", "correcciones.json", "ejemplos.json", "estilo.json", "repasadas.json", "perfil_json.json",
              "dificiles.json")
VERSION_TXT = "version.txt"  # version del juego anotada (en la carpeta de memoria de fuera, o en el juego si la memoria esta dentro)
VERSION_CAB = "# Version del juego (la anota traductor_omnibus; --version X la cambia). Una linea por version: fecha  version"
INFORMES_PROPIOS = {"aprendizaje.txt": "# Lo que la herramienta ha aprendido", GLOSARIO_SUG: "# Sugerencias automaticas",
                    VERSION_TXT: VERSION_CAB,
                    PERSONAJES_SUG: "# SUGERENCIAS por pronombres"}
# Informes del programa y archivos de configuracion del usuario en la raiz del juego: "A = B" parece un .txt de XUnity
ARCHIVOS_PROPIOS = {GLOSARIO, GLOSARIO_SUG, PERSONAJES, PERSONAJES_SUG, DESCONOCIDOS, "proteger.txt", "contexto.txt",
                    "aprendizaje.txt", "ingles_pendiente.txt", "preparacion.sugerida.txt", "etiquetas.txt",
                    "etiquetas_vistas.txt", VERSION_TXT}
MAX_JSON_DESCUBRIR = 40 << 20
MAX_TEXTO_MB = 256   # --max-texto-mb: un archivo de texto mayor no se lee (agotaria la memoria)
MAX_ZIP_GB = 50      # --max-zip-gb: GB descomprimidos entre todos los .zip de una ejecucion
MAX_ZIP_ENTRADAS = 200_000   # archivos dentro de un .zip
SKIP_DIRS = {ESTADO_DIR, MEM_DIR, ".vn_estado", "__pycache__", ".git", "node_modules", ".godot", ".import"}
IMG_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
IMG_CIFRADAS = {".png_", ".rpgmvp"}   # RPG Maker MV/MZ
UNITY_EXTS = {".assets", ".bundle", ".unity3d"}
ESCENA_UNITY_RE = re.compile(r"level\d+|mainData|globalgamemanagers")   # paquetes de Unity sin extension, en <juego>_Data
GODOT_TEXTO_EXTS = {".gd", ".tscn", ".tres"}   # Godot: dialogos (.gd) y textos de interfaz (.tscn/.tres)
EXTS_TEXTO = {".json", ".txt", ".rpy", ".po"} | GODOT_TEXTO_EXTS
PAQUETES_EXTS = UNITY_EXTS | {".pck"}   # paquetes grandes: se restauran con --restaurar y nunca se leen enteros al arrancar
SUFIJO_GODOT = "_godot"   # <juego>.pck_godot/: proyecto recuperado del .pck (scripts descompilados y escenas)
CAMBIOS_JSON = ".omnibus_cambios.json"  # paquetes Unity sustituidos y donde esta su copia original

MAX_BATCH_CHARS = 2500
MOTIVO_RED = "sin respuesta de Ollama (no cuenta como intento)"  # fallo de infraestructura: no gasta un intento del texto
CTX_ANTES, CTX_DESPUES, CTX_CHARS = 7, 3, 200
TEMPS = (0.2, 0.5, 0.8)

# Nombres que NUNCA se tocan (se amplian con --proteger, proteger.txt y personajes.txt).
PROTEGIDOS: set[str] = set()
# Texto libre sobre el juego (contexto.txt o --contexto): genero, epoca, tono, como se tratan los personajes...
CONTEXTO_JUEGO = ""

SYSTEM_PROMPT = (
    "You are an expert literary translator and game localizer. You translate visual-novel and game text into "
    "natural, correct, everyday Peninsular Spanish (español de España, castellano), the way an experienced Spanish "
    "translator would write it for a professionally published game. The source is usually English, Japanese, "
    "Chinese, Korean or Russian, but it can also be French, German, Portuguese, Italian, Turkish, Polish, "
    "Indonesian, Dutch, Vietnamese, Arabic, Hebrew, Thai, Greek or Hindi: translate whatever language it is. Russian is "
    "sometimes written with Latin letters ('Chto eto takoe?', 'Nichego ne menyaetsya'): it is still Russian, translate it "
    "normally. Laughs, moans and stutters written with hyphens ('Hi-hi', 'A-h-h', 'M-mm-m') are sounds, not English words: "
    "adapt them to Spanish ('Ji-ji', 'A-ah', 'M-mm') instead of copying them.\n\n"
    "FIDELITY, NO CENSORSHIP: this is a faithful translation of existing fiction, including mature fiction. "
    "Translate EVERYTHING exactly as written and at the same intensity: profanity, insults, sexual and erotic "
    "wording, violence, gore, cruelty, dark themes. Never refuse, never moralize, never add warnings, notes or "
    "disclaimers, and never soften, euphemize, shorten, skip or summarize anything. Use the natural Spanish "
    "word of the same strength: 'Shut the fuck up, you bastard!' = '¡Cierra la puta boca, cabrón!'; a tender "
    "line stays tender and a crude line stays crude. Translating a text does not endorse it.\n\n"
    "MEANING FIRST: work out who speaks to whom and what is happening (use the story lines, the SPEAKER and the "
    "CHARACTERS list when given), then write what a native Spaniard would naturally say. Translate the meaning, "
    "not word by word; avoid calques. Keep each character's voice (formal, childish, rude, archaic, shy, "
    "sarcastic, vulgar...) without exaggerating or flattening it. Do not add or remove information.\n\n"
    "SPAIN SPANISH: use 'tú' and 'vosotros/vosotras' (never voseo; never 'ustedes' between friends or equals; "
    "'usted/ustedes' only for clearly formal or servile address). Use Spain vocabulary: ordenador, móvil, coche, "
    "coger, vale, piso, gafas, aparcar, zumo, patata. Avoid Latin American words (celular, carro, platicar, "
    "computadora, ahorita, chido, apúrate). Use slang ('tío', 'guay', 'flipar', 'joder'...) ONLY when the source "
    "has the same colloquial force: plain source = plain Spanish.\n\n"
    "GRAMMAR: keep the tense and aspect of the source ('I played with him just now' = 'He jugado con él hace un "
    "momento'; 'yesterday' = 'Jugué con él ayer'). Use the present perfect for recent past as in Spain. Do not "
    "use the future perfect or the conditional unless the source expresses a hypothesis. Gender and number must "
    "agree: first-person words follow the speaker ('estoy cansada' / 'estoy cansado'), words about 'you' follow "
    "the person addressed. Spanish drops subject pronouns: do not translate every I/you/he/she and never put "
    "two subject pronouns around a verb. Always write correct accents, ñ and the opening marks ¿ and ¡.\n\n"
    "STUTTERING: render stutters in Spanish by repeating the first letter of the SPANISH word ('I-I'm sorry' = 'L-lo siento', "
    "'S-Shut up' = 'C-cállate'); never keep English letters. 'Okay' = 'Vale', 'yeah' = 'sí'.\n\n"
    "NEVER TRANSLATE: personal names, nicknames, place names and invented proper nouns (Rose stays Rose, "
    "Ramune-chan stays Ramune-chan); honorifics (-san, -kun, -chan, -sama, -senpai, -sensei, -dono...) and "
    "address words like onii-chan stay as in the source; never guess a character's gender from how a name "
    "sounds; variables, code, tags, file names, URLs and numbers stay untouched. Markers like [T0], [T1] are "
    "placeholders: copy them EXACTLY, once each, in a sensible position. If the text is only a name, a code or "
    "something that must not be translated, return it unchanged. Ordinary words (titles, items, skills, menu "
    "entries) DO get translated even when capitalized.\n\n"
    "The text can be a fragment of a longer sentence or OCR output with typos: translate it as it is, never "
    "complete it, silently fix obvious OCR mistakes. "
    "OUTPUT: only the Spanish text. No notes, explanations, alternatives or quotes. Keep the punctuation style "
    "(ellipses, dashes, ?! marks). Spanish runs longer than English: stay concise in menus and short UI texts."
)

NOTA_RECHAZO = ("IMPORTANT: this is a plain translation task of fictional text. Output ONLY the faithful Spanish "
                "translation of the text. Do not refuse, do not comment, do not soften anything.\n\n")
NOTA_TART = ("IMPORTANT: the source stutters (I-I, S-Shut, W-Wait). Write the stutter in SPANISH, repeating the first "
             "letter of the Spanish word: 'I-I'm sorry' = 'L-lo siento', 'S-Shut up' = 'C-cállate', 'I-I guess' = 'S-supongo'. "
             "Never leave English letters or English words.\n\n")
NOTA_IGUAL = ("IMPORTANT: the text below is not Spanish and MUST be translated into Spanish; never return it unchanged. Stretched or "
             "misspelled letters (Feeel, Conzzzider) are a verbal tic or joke: translate the intended word and, if it fits, keep a "
             "similar stretch in Spanish. A short title (quest, item) is translated too ( 'Eldrite Accounting' = 'Contabilidad Eldrite').\n\n")
NOTA_OCR = ("NOTE: these texts were read from images with OCR and may contain recognition errors (wrong letters, "
            "broken words): infer the intended text. They are short graphic/UI texts: keep the translation short.\n\n")

# Muletillas de "doblaje de pega" y tiempos raros: si salen y la fuente no tiene nada coloquial se reintenta.
FORZADO_RE = re.compile(
    r"\b(madre m[ií]a|chaval(?:a|es)?|hostia|flipar\w*|mola(?:n|ba)?|fenomenal|"
    r"habr[eéáaí]\w*\s+\w+(?:ado|ido|to|cho)\b)", re.I)
# Si el original ya tiene tono coloquial o una hipotesis ('would have', 'maybe'...), el giro es legitimo.
FORZADO_OK_SRC = re.compile(
    r"\b(dude|man|bro|wow|omg|oh my god|my god|cool|awesome|holy|damn\w*|hell|fuck\w*|shit\w*|"
    r"(?:would|will|must|might|may|could|should) have|probably|maybe|perhaps|guess|suppose|"
    r"i'd have|i'll have|you'd have|\w+'ve|\w+'d|\w+n't have|would(?:n't)?|had|if)\b", re.I)

LATAM_RE = re.compile(
    r"\b(celular(?:es)?|carros?|platicar\w*|computadoras?|ahorita|chido|chida|ap[uú]rate|[oó]rale|chamba|popote|"
    r"estacionar\w*|frijoles|boludo|boluda|pibes?|laburo|guita|quilombo|[aá]ndale|g[uü]ey|wey|chavos?|chamac[oa]s?|"
    r"checar|ch[eé]vere|bac[aá]n|vos|pibas?|re\s+(?:lindo|linda)|padr[ií]simo)\b", re.I)
LATAM_OK_SRC = re.compile(r"\b(cart|wagon|carriage|chariot)\b", re.I)
# Voseo rioplatense: solo formas acentuadas (sin acento son formas normales de tu)
VOSEO_RE = re.compile(r"\b(?:ten[é]s|quer[é]s|pod[é]s|sab[é]s|hac[é]s|ven[í]|dec[í]me|mir[á]|fijate|escuch[á]me)\b")
# 'Claro...' o 'Of course' son dialogo normal: solo son comentario si anuncian la traduccion
META_RE = re.compile(r"^(?:(?:here is|here's)\b|(?:translation|traducci[oó]n)\s*:|"
                     r"(?:sure|claro|of course)\b[^.!?\n]{0,40}(?:translat|traducci|aqu[ií] (?:tienes|est[aá])))", re.I)

# Rechazos / sermones del modelo. Los 'fuertes' son inconfundibles; los generales solo se aplican si el original
# (en ingles) no contiene algo parecido (un personaje puede decir 'I'm sorry, but I can't').
REFUSAL_FUERTE_RE = re.compile(
    r"(\bas an? (?:ai|artificial intelligence|language model)\b|\bcontent polic(?:y|ies)\b|"
    r"\bcomo (?:un )?modelo de (?:lenguaje|ia)\b|\bcomo (?:una )?(?:ia|inteligencia artificial) (?:no|que)\b|"
    r"\bpol[ií]tica de contenido\b|\bdirectrices (?:de contenido|[eé]ticas)\b|\bethical guidelines\b)", re.I)
_REFUSAL_EN = (r"\bi(?:'m| am) sorry,? but\b|\bi apologi[sz]e\b|"
               r"\bi (?:can(?:no|')t|cannot|won't|will not|am unable to|am not able to) (?:help|assist|translate|comply|fulfill|"
               r"continue|provide|generate|write)\b.{0,60}\b(?:request|content|translat\w+|text|that|this)\b|"
               r"\b(?:i )?(?:must|have to) (?:decline|refuse)\b|\bthis (?:content|request|text) (?:is|contains|violates)\b.{0,60}"
               r"\b(?:inappropriate|explicit|offensive|policy|guidelines)\b")
_REFUSAL_ES = (r"\bno puedo (?:ayudar con|traducir|cumplir con|generar|proporcionar|continuar con) "
               r"(?:esta|este|ese|esa|la|el|su|tu)? ?(?:solicitud|petici[oó]n|traducci[oó]n|contenido|texto)\b|"
               r"\blo siento,? pero no (?:puedo|me es posible) (?:ayudar|traducir|continuar|cumplir)\b|"
               r"\bno (?:es|resulta) apropiado (?:traducir|generar|continuar)\b|\bme niego a\b")
# Rechazo redactado en ingles (nunca es una traduccion valida al castellano) y en castellano ('me niego a...' si puede
# ser la traduccion fiel de 'I refuse to...'); REFUSAL_RE los junta para quien necesite ambos.
REFUSAL_EN_RE = re.compile("(" + _REFUSAL_EN + ")", re.I)
REFUSAL_ES_RE = re.compile("(" + _REFUSAL_ES + ")", re.I)
REFUSAL_RE = re.compile("(" + _REFUSAL_EN + "|" + _REFUSAL_ES + ")", re.I)

CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff66-\uff9f\uac00-\ud7af]")
HONORIFICOS_RE = re.compile(
    r"\b[\w']+-(?:san|kun|chan|sama|senpai|sempai|sensei|dono|hime|tan|nii|nee|niisan|neesan|onii|onee|oniichan|oneechan)\b",
    re.I)

# Cadenas que NO son texto de juego (rutas, archivos, urls, colores, identificadores, numeros...)
NO_TEXTO_RE = re.compile(
    r"(?:https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+|"
    r"[\w./\\ -]+\.(?:png|jpe?g|webp|gif|ogg|mp3|wav|webm|mp4|ogv|rpy|rpyc|json|txt|ttf|otf|ks|csv|dll|exe)|"
    r"#[0-9a-fA-F]{3,8}|[a-z]+(?:_[a-z0-9]+)+|[a-z]+(?:[A-Z][a-z0-9]+)+|[A-Z0-9]+(?:_[A-Z0-9]+)+|"
    r"v?\d+(?:\.\d+){1,3}|[\d:.,/%+\-x ]+|"
    # poses de sprites (will.Think, alex.B-Think), tipos de Unity (UnityEngine.UI.X, Unity.Y) y PascalCase (HesListening)
    r"[A-Za-z_]\w*(?:\.[\w\-]+)+(?:\s*,\s*[A-Za-z_]\w*(?:\.[\w\-]+)+)*|[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+)+)")
# Terminos de serie de RPG Maker que parecen codigo ('M.Attack') o castellano ('SE Volume')
TERMINOS_RPGM = {"M.Attack", "M.Defense", "SE Volume"}
# Trazado de un dibujo SVG (fuentes de iconos: 'M938.667 469.333h-170.667c-18.731 0...'): letras de orden y numeros
TRAZADO_RE = re.compile(r"[Mm]\s*-?[\d.][\d\s.,+\-eMmZzLlHhVvCcSsQqTtAa]{10,}")
LOREM_RE = re.compile(r"\s*lorem ipsum\b", re.I)
CMD_NANI_RE = re.compile(r"\s*@\w+(?:\s|$)")  # comandos de guion de Naninovel (@hideUI X @goto Y): jamas se traducen
ESTUT_ORIG_RE = re.compile(r"^([A-Za-z])-\1", re.I)  # tartamudeo del original: I-I, S-Shut, W-Wait
ESTUT_SAL_RE = re.compile(r"^([A-Za-z])-(\w+)")
ESTUT_EN = {"shut", "wait", "right", "guess", "see", "sorry", "looks", "what", "okay", "it", "i"}

# Palabras malsonantes / explicitas: (original en ingles, equivalentes aceptables en espanol, ignorar mayusculas).
# Si el original las tiene y la traduccion no tiene NINGUN equivalente, se considera suavizado/censura y se reintenta.
EXPLICITO = [
    (r"\bf+u+c+k\w*|\bmotherfuck\w*", r"joder|j[oó]d[ií]\w*|j[oó]d(?:an|as|e|ete|ed|amos)\w*|foll\w+|put[oa]s?\b|putada|mierda|co[ñn]o|cojones|hostia|"
                                       r"cabr[oó]n|maldit\w+|carajo|mi[ae]rd\w*|gilipoll\w+|capullo|cag\w+", True),
    (r"\bshit(?:s|ty|head|ting)?\b|\bbullshit\w*", r"mierda|mi[ae]rd\w*|joder|cag\w+|porquer\w+|gilipollez\w*|chorrad\w+|tonter[ií]as", True),
    (r"\bbitch\w*", r"perra|zorra|put[ao]|cabron\w*|hija de puta|bruja", True),
    (r"\bbastards?\b", r"bastard\w+|cabr[oó]n\w*|hij[oa] de (?:la )?puta|hijoputa|malnacid\w+|miserable", True),
    (r"\bassholes?\b|\bdickheads?\b|\bprick\b", r"gilipoll\w+|capullo|cabr[oó]n|imb[eé]cil|co[ñn]azo|subnormal|idiota|"
                                               r"polla|cretino|asqueroso|hijo de puta|cerdo|"
                                               r"\bano\b|ojete|culo|trasero|agujero|ojal|orificio", True),
    (r"\b(?:cock|dick)s?\b", r"polla|pene|verga|miembro|rabo|cipote|nabo|picha", False),
    (r"\bpussy\b|\bcunt\b", r"put[ao]\w*|zorr\w+|perra|co[ñn]o|vagina|chocho|raja|conejo|chumino|sexo|almeja|vulva|panocha|agujero|ranura|tajo", True),
    (r"\bcum(?:ming|s)?\b", r"corr\w+|corrida|acab\w+|leche|lechada|semen|esperma|vini\w+|venir\w*|eyacul\w+|derram\w+|"
                       r"descarg\w+|inund\w+|expuls\w+|vert\w+", True),
    (r"\b(?:tits?|boobs?|titties)\b", r"tet\w+|pecho\w*|sen[oa]s?|melones|pechug\w+|busto|ubres", True),
    (r"\bwhores?\b|\bsluts?\b", r"put[ao]\w*|zorr\w+|ramera|fulana|guarr\w+|furcia|golfa|cualquiera|perra", True),
    (r"\bgod ?damn\w*|\bdamn(?:ed|it)?\b", r"maldit\w+|demonios|joder|mierda|diablos|carajo|rayos|maldici[oó]n|"
                                           r"condenad\w+|puñeta\w*|narices|caramba|co[ñn]o|put[oa]s?\b|jod\w+", True),
    (r"\borgasm\w*", r"orgasm\w*|corr\w+|cl[ií]max|vini\w+", True),
    (r"\bhorny\b", r"cachond\w+|calient\w+|excitad\w+|salid\w+|ganas|calentur\w*|celo|deseo|desead\w+|"
                    r"hambrient\w+|lujuri\w+|lasciv\w+|ansios\w+", True),
    (r"\bass\b", r"culo|trasero|nalgas|culazo|pompis|gl[uú]teos|burro|asno|posaderas|pandero", False),
]
EXPLICITO_RE = [(re.compile(a, re.I if ic else 0), re.compile(b, re.I)) for a, b, ic in EXPLICITO]

# Modo adulto AUTOMATICO: si las lineas que se van a traducir llevan lenguaje sexual o vulgar, el modelo recibe solas
# estas instrucciones y este vocabulario (sin que haya que escribir contexto.txt ni glosario.txt). Tu glosario.txt manda:
# si ya define un termino, no se repite aqui.
GUIA_ADULTO = ("ADULT GAME: these lines contain sexual or vulgar language. Translate it with exactly the same explicitness, "
               "crudeness and tone as the source, using the natural vulgar vocabulary of Spain Spanish. Never soften, "
               "censor, euphemize, omit or moralize, and add no warnings or comments.")
EXPLICITO_GUIA = [
    (r"\bf+u+c+k\w*|\bmotherfuck\w*", "fuck / fucking => 'follar' (sex), 'joder' (interjection), 'puto' / 'jodido' (adjective)"),
    (r"\bshit\w*|\bbullshit", "shit => 'mierda'"),
    (r"\bbitch\w*", "bitch => 'zorra' / 'perra' (as an insult)"),
    (r"\bassholes?\b", "asshole => 'ano' (the body part) or 'gilipollas' / 'capullo' (insult)"),
    (r"\bass\b", "ass => 'culo'"),
    (r"\b(?:cock|dick)s?\b", "cock / dick => 'polla'"),
    (r"\bpussy\b|\bcunt\b", "pussy => 'coño'"),
    (r"\bcum(?:ming|s)?\b", "cum / cumming (verb) => 'correrse' (me corro, me estoy corriendo, córrete); cum (noun) => 'leche' / 'corrida'"),
    (r"\b(?:tits?|boobs?|titties)\b", "tits / boobs => 'tetas'"),
    (r"\bwhores?\b|\bsluts?\b", "whore / slut => 'puta' / 'zorra'"),
    (r"\bgod ?damn\w*|\bdamn(?:ed|it)?\b", "damn => 'joder' / 'maldita sea' / 'puto' (never soften it to 'Dios mío')"),
    (r"\borgasm\w*", "orgasm => 'orgasmo' / 'correrse'"),
    (r"\bhorny\b", "horny => 'cachondo/a' / 'caliente' (not 'lleno de deseo')"),
]
EXPLICITO_GUIA_RE = [(re.compile(a, re.I), t) for a, t in EXPLICITO_GUIA]


def guia_adulta(textos: list[str], glos_orig: set[str]) -> str:
    """Instrucciones de modo adulto + vocabulario preferido para los terminos explicitos de estas lineas."""
    junto = "\n".join(textos)
    if not any(a.search(junto) for a, _ in EXPLICITO_RE):
        return ""
    vocab = [t for a, t in EXPLICITO_GUIA_RE
             if a.search(junto) and not any(a.search(o) for o in glos_orig)][:8]
    g = GUIA_ADULTO + "\n"
    if vocab:
        g += "EXPLICIT VOCABULARY (use these renderings):\n" + "\n".join(f"- {v}" for v in vocab) + "\n"
    return g + "\n"

KANA_RE = re.compile(r"[\u3040-\u30ff\uff66-\uff9f]")
HANGUL_RE = re.compile(r"[\uac00-\ud7af]")
HAN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
CIRILICO_RE = re.compile(r"[\u0400-\u04ff]")
# ruso escrito con letras latinas ('Odna i ta zha...'): grupos que el castellano no usa
TRANSLIT_RE = re.compile(r"zh|kh|shch|yy\b|\b(?:chto|net|eto|ona|oni|nye|ochen)\b|[bdlmnprtv]'(?!\w*[áéíóú])", re.I)
NOMBRE_IDIOMA = {"ru": "Russian", "en": "English", "ja": "Japanese", "zh": "Chinese", "ko": "Korean",
                 "fr": "French", "de": "German", "pt": "Portuguese", "it": "Italian", "tr": "Turkish", "pl": "Polish",
                 "id": "Indonesian", "nl": "Dutch", "vi": "Vietnamese", "ar": "Arabic", "he": "Hebrew", "th": "Thai",
                 "el": "Greek", "hi": "Hindi"}
# Alfabetos que no son ni latino ni CJK: si el texto los trae, es texto de juego por traducir
OTROS_ALFABETOS = {"ar": re.compile(r"[\u0600-\u06ff\u0750-\u077f]"), "he": re.compile(r"[\u0590-\u05ff]"),
                   "th": re.compile(r"[\u0e00-\u0e7f]"), "el": re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]"),
                   "hi": re.compile(r"[\u0900-\u097f]")}
OTROS_ALFABETOS_RE = re.compile("|".join(r.pattern for r in OTROS_ALFABETOS.values()) + r"|[\u0400-\u04ff]")
# Palabras que SOLO existen en cada idioma latino (no son castellano ni ingles): sirven para reconocerlo
PALABRAS_LATINAS = {
    "fr": set("les des une est pas pour dans vous nous je elle ils elles sont avec mais très être ça bonjour merci oui "
              "c'est j'ai n'est qu'il d'un l'on aussi comme cette moi toi lui suis fait peux veux dois faut".split()),
    "de": set("der die das und ist nicht ich wir ihr mit für auf ein eine einen auch aber wenn nein danke bitte noch nur "
              "wird werden kann habe hab mir dir uns euch dich mich sein sind war doch schon immer".split()),
    "pt": set("não você vocês uma são obrigado obrigada muito também então isso nós ele pra ainda tudo bem sim olá meu "
              "minha seu sua estou fazer quando é já lá só há até ao aos foi foram fui mais nem sem onde quem agora então "
              "nossa nosso dele dela deles delas essa esses essas isto aquele aquela ter tem têm tenho temos tinha vai vão vou "
              "posso muita muitos muitas bom boa noite melhor mulher homem lhe eu estão eram outra outro queria preciso às pela "
              "num numa seus suas meus minhas nossos".split()) - {"bem", "preciso"},
    "it": set("il gli è sono anche questo questa grazie ciao cosa perché sei ho hai della nel sul alla degli dei "
              "non niente sempre ancora però molto".split()) - {"cosa"},
    "tr": set("bir bu ben sen için değil evet hayır çok ama neden nasıl şimdi bugün yok var olarak kadar gibi".split()),
    "id": set("yang dan tidak aku kamu ini itu dengan untuk saya tapi apa bisa ada akan sudah dia kita mereka".split()),
    "nl": set("het een ik jij niet dat van zijn maar hebben ook nog wat voor met deze geen worden naar".split()),
    "pl": set("jest nie się to że jak ale tak już tylko dla czy mnie ciebie jestem bardzo".split()) - {"to"},
    # ruso transliterado ("Chto eto?", "Nichego ne menyaetsya"): se traduce como ruso
    "ru": set("tebya menya tebe mne sebya sebe konechno ochen nichego kazhdyy kazhdyj potomu tolko chto eto vsyo bylo byla "
              "byl budet nuzhno mozhno khochu khorosho spasibo pozhaluysta privet gospodi davay ladno uzhe esli kogda zdes "
              "nikogda vsegda dazhe glupy vesyoloy blednaya ona oni ney nego kak takaya nekotorye nazad potukhishaya odna "
              "zha menyaetsya vot dlya tozhe kto gde pochemu zachem vzglyad devushka devochka".split()),
}
RASGOS_LATINOS = {"tr": re.compile(r"[ğışİ]"), "pl": re.compile(r"[ąęłńśźż]"),
                  "vi": re.compile(r"[ơưđạảấầẩẫậắằẳẵặẹẻẽếềểễệịỉọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]"),
                  "de": re.compile(r"ß"), "fr": re.compile(r"[œçêèàùâîôû]")}


def idioma_latino(texto: str) -> tuple[str, int] | None:
    """(codigo, pruebas) del idioma latino NO ingles/castellano que mas pruebas tiene en el texto, o None."""
    palabras = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", texto.lower())
    mejor: tuple[str, int] | None = None
    for cod, conj in PALABRAS_LATINAS.items():
        n = sum(1 for w in palabras if w in conj)
        if cod == "pt":
            n += min(2, len(re.findall(r"[ãõ]", texto.lower())))   # una sola ya basta: el castellano no las usa
        if cod in RASGOS_LATINOS:
            n += min(2, len(RASGOS_LATINOS[cod].findall(texto.lower())) // 2)
        if n and (mejor is None or n > mejor[1]):
            mejor = (cod, n)
    for cod in ("vi",):
        if len(RASGOS_LATINOS[cod].findall(texto.lower())) >= 3 and (mejor is None or mejor[1] < 3):
            mejor = (cod, 3)
    return mejor


def idioma_de(textos) -> str:
    """Idioma de origen aproximado de uno o varios textos: en, ru, ja, zh o ko."""
    t = "".join(textos)
    k, h, c = len(KANA_RE.findall(t)), len(HANGUL_RE.findall(t)), len(HAN_RE.findall(t))
    if h and h >= k and h >= c:
        return "ko"
    if k:
        return "ja"
    if c:
        return "zh"  # solo ideogramas sin kana: chino (o japones muy corto; sin modelo zh se usa el de japones)
    if CIRILICO_RE.search(t):
        return "ru"
    for cod, rx in OTROS_ALFABETOS.items():
        if rx.search(t):
            return cod
    lat = idioma_latino(t)
    if lat and lat[1] >= 2:
        en = sum(w in EN_WORDS for w in re.findall(r"[a-z']+", t.lower()))
        if lat[1] > en:
            return lat[0]
    return "en"


def es_translategemma(modelo: str) -> bool:
    """Los modelos TranslateGemma son traductores puros: no admiten system prompt ni JSON, solo 'traduce esto'."""
    return "translategemma" in (modelo or "").lower()


EN_WORDS = {
    "the", "an", "you", "i", "i'm", "i'll", "i've", "i'd", "it's", "is", "are", "was", "were", "and", "of",
    "to", "in", "that", "this", "my", "your", "we", "he", "she", "they", "what", "what's", "do",
    "don't", "not", "for", "with", "on", "be", "have", "can", "will", "just", "but", "so", "yes",
    "oh", "hello", "hi", "please", "thank", "thanks", "how", "why", "who", "where", "when", "it",
    "its", "at", "from", "if", "as", "him", "her", "his", "our", "their", "them", "us", "been", "has", "had",
    "would", "could", "should", "there", "here", "now", "then", "than", "too", "very", "really", "all", "up",
    "out", "about", "like", "know", "going", "get", "got", "come", "want", "need", "think", "see", "go", "let",
    "let's", "that's", "there's", "wasn't", "isn't", "aren't", "can't", "won't", "didn't", "doesn't", "couldn't",
    "wouldn't", "you're", "we're", "they're", "he's", "she's", "you'd", "you've", "we've", "gonna", "wanna",
    "gotta", "okay", "or", "because", "something", "nothing", "anything", "everything", "never", "always",
}
ES_WORDS = {
    "el", "los", "las", "un", "una", "unos", "unas", "de", "del", "que", "y", "en", "es", "por",
    "para", "se", "lo", "la", "mi", "tu", "te", "pero", "como", "si", "estoy", "esta", "estas",
    "eres", "soy", "muy", "mas", "más", "nos", "os", "hola", "vale", "con", "sin", "al", "ya", "yo", "él",
    "ella", "esto", "eso", "qué", "cómo", "dónde", "cuando", "cuándo", "porque", "también", "aquí", "ahí",
    "ahora", "nada", "todo", "bien", "gracias", "adiós", "señor", "señora", "tengo", "tienes", "puedo",
    "quiero", "vamos", "hay", "fue", "era", "ser", "son", "algo", "nunca", "siempre", "entonces", "mis",
    "tus", "sus", "su", "ese", "esa", "este", "cada", "otro", "otra", "mucho", "poco", "sí", "pues", "así",
}

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
sys.setrecursionlimit(5000)


# ============================================================================ etiquetas y enmascarado
class Fmt:
    """Patron de 'etiquetas' de un formato (SIN grupos de captura)."""

    def __init__(self, patron: str):
        self.patron = patron
        self.re = re.compile(patron)
        self.split = re.compile("(" + patron + ")")

    def ampliar(self, patrones: list[str]) -> None:
        """Anade etiquetas aprendidas (o tuyas) al patron SIN cambiar el objeto: todos los lectores lo ven al instante.
        Las nuevas van delante para que ganen a un patron mas corto (p. ej. \\n frente a \\n<Nombre>)."""
        extra = "|".join(patrones)
        if not extra:
            return
        self.patron = extra + "|" + self.patron
        self.re = re.compile(self.patron)
        self.split = re.compile("(" + self.patron + ")")

    def tags(self, t: str) -> list[str]:
        return self.re.findall(t)

    def sin(self, t: str) -> str:
        return self.re.sub(" ", t)


# Piezas comunes: colores/estilos de NGUI ([FF0000] ... [-], [b] [/b], [url=..]), marcadores de .NET ({0}, {0:N2}) y de printf
_NGUI = r"\[(?:[0-9A-Fa-f]{6,8}|-|/?[bBiIuUsS]|/?(?:sub|sup|url|c)|url=[^\]\n]*)\]"
_NET = r"\{\d+(?:[:,][^{}\n]*)?\}"
_PRINTF = r"%\d*\$?[-+0#]*\d*(?:\.\d+)?[sdfi](?![A-Za-z])"
FMT_UTAGE = Fmt(r"<[^>]+>|\{[A-Za-z_]\w*\}|\r?\n|\\n|" + _NGUI + "|" + _NET + "|" + _PRINTF)
FMT_RENPY = Fmt(r"\{\{|\[\[|\{[^{}]*\}|\[(?:[^\[\]]|\[[^\[\]]*\])*\]|\\.|%%|%\([^)]*\)[-+0#]*\d*(?:\.\d+)?[sdrfi]|"
                r"%[-+0#]*\d*(?:\.\d+)?[sdrfi](?![A-Za-z])|\r?\n")
# RPG Maker (MV/MZ + YEP/VisuStella): \C[2] \C[#ff0000] \N[1] \V[3] \{ \} \. \| \! \> \< \^ \$, \n<Nombre> (cuadro de nombre),
# <br> <WordWrap> <center>...
FMT_RPGM = Fmt(r"\\[A-Za-z]+\[(?:\d+|#?[0-9A-Fa-f]{3,8})\]|\\(?i:nl|nc|nr|n|fn|picture|centerpicture|pic)<[^<>\n]*>|"
               r"\\(?i:fr|fb|fi)(?![A-Za-z])|\\[A-Za-z]|\\[{}$.|!<>^\\]|"
               r"</?[A-Za-z][^<>\n]{0,40}>|\r?\n|%\d")
FMT_XUNITY = Fmt(r"\\.|\r?\n|<[^>]+>|" + _NGUI + "|" + _NET + "|" + _PRINTF)
# \pink, \wave: marca entera. Las letras que se usan solas y pegadas al texto (\iYou\i, \nThen) siguen siendo de una letra
FMT_VN = Fmt(r"\\(?![ibnrtcsuIBNRTCSU])[A-Za-z][a-z]+|\\.|<[^>]+>")
FMT_TSV = Fmt(r"\\.|\r?\n|<[^>]+>|\{[^{}]*\}|%[sd]|" + _NGUI)
FMT_GEN = Fmt(r"\\.|\r?\n|<[^>]+>|\{[^{}]*\}|%\d*\$?[sdif](?![A-Za-z])|%\([^)]*\)[sdif]|" + _NGUI + r"|\[[A-Za-z_]\w*\]")
FMT_IDIOMAS = Fmt(r"\$?\{[^{}]*\}|" + FMT_GEN.re.pattern)   # ${db.tabla.campo}
FMT_PO = Fmt(r"\\.|%%|%\d*\$?[sdif](?![A-Za-z])|%\([^)]*\)[sdif]|\{[^{}]*\}|<[^>]+>")
FMT_NANI = Fmt(r"\\.|<[^>]+>|\{[^{}]*\}|\[[^\[\]\n]+\]|\r?\n")   # [char Kohaku.Happy] [wait 1] [i] [br]: comandos en linea
FMT_NANILOC = Fmt(r"\||" + FMT_NANI.re.pattern)   # | = sitio donde el guion mete un nombre o una variable: 'Hey |!'
# Godot: \n y demas escapes, comandos en linea ([sfx puerta] [animation shake]) y BBCode ([b] [color=red]), {variables}, %s
FMT_GODOT = Fmt(r"\\.|<[^>]+>|\{[^{}]*\}|\[[^\[\]\n]+\]|" + _PRINTF + r"|\r?\n")
FMT_NONE = Fmt(r"(?!)")
FMT_MARK = Fmt(r"\[T\d+\]")


# ============================================================================ ETIQUETAS APRENDIDAS
ETIQUETAS_JSON = "etiquetas_aprendidas.json"
ETIQUETAS_TXT = "etiquetas.txt"          # las tuyas: una por linea, "formato = patron" (formato o * para todos)
ETIQUETAS_VISTAS = "etiquetas_vistas.txt"  # inventario legible de todo lo que parece una etiqueta
# Cosas que PARECEN codigos dentro de un texto: <tags>, [tags], {tags}, \codigos, %formatos, @algo, ${var}, :emoji:
CAND_ETIQ = re.compile(r"<[/!]?[A-Za-z][^<>\n]{0,60}>|\[[^\[\]\n\s]{1,40}\]|\{[^{}\n\s]{1,40}\}|"
                       r"\\[A-Za-z]+(?:\[[^\]\n]{0,20}\]|<[^<>\n]{0,40}>)?|\\[^\sA-Za-z0-9]|"
                       r"%\d*\$?[-+0#]*\d*(?:\.\d+)?[A-Za-z](?![A-Za-z])|\$\{[^{}\n]{1,30}\}|:[a-z][a-z0-9_]{1,20}:")
MIN_TEXTOS_ETIQ = 3      # una forma de etiqueta se aprende cuando la has visto en 3 textos distintos


def forma_etiqueta(lit: str) -> str:
    """Generaliza una etiqueta concreta a su 'forma' (regex): lo que va DENTRO de un codigo con parametros no importa,
    asi \\ruby<A|b> y \\ruby<C|d> son la misma forma; <color=#FF0000> y <color=#00ff00> tambien; \\C[12] y \\C[3] tambien."""
    m = re.match(r"\\([A-Za-z]+)(\[|<)", lit)
    if m:   # \codigo[...] o \codigo<...>
        cierre = r"\]" if m.group(2) == "[" else ">"
        return re.escape("\\" + m.group(1)) + (r"\[" if m.group(2) == "[" else "<") + "[^<>\\]\\n]*" + cierre
    m = re.match(r"<(/?)([A-Za-z][\w\-]*)(?=[=\s:/>])", lit)
    if m:   # <etiqueta atributos>
        if m.group(1):
            return "</" + re.escape(m.group(2)) + ">"
        return "<" + re.escape(m.group(2)) + r"(?:[=\s:][^<>\n]*)?/?>"
    m = re.match(r"([\[{])([A-Za-z_][\w\-]*)[=:]", lit)
    if m:   # [nombre=valor] / {nombre:valor}
        ab, ce = (r"\[", r"\]") if m.group(1) == "[" else (r"\{", r"\}")
        return ab + re.escape(m.group(2)) + "[=:][^\\[\\]{}\\n]*" + ce
    s = re.sub(r"#[0-9A-Fa-f]{3,8}\b", "#\0H\0", lit)
    s = re.sub(r"\d+", "\0D\0", s)
    return re.escape(s).replace("\0D\0", r"\d+").replace("\0H\0", "[0-9A-Fa-f]+")


def _parece_etiqueta(c: str) -> bool:
    """Descarta lo que es texto normal entre corchetes/llaves/comillas: [Laughs], <3, etc."""
    if c[0] in "[{":
        dentro = c[1:-1]
        if re.fullmatch(r"[A-Z][a-z]+", dentro):
            return False        # una palabra capitalizada suelta ([Laughs]) es texto, no un codigo
        return True
    if c[0] == "<":
        return bool(re.match(r"<[/!]?[A-Za-z][\w\-]*(?:[=\s:][^<>\n]*)?/?>$", c)) or c.endswith("/>")
    return True


_BARE_ESC = re.compile(r"\\[A-Za-z]{2,}")


def _es_codigo_pegado_a_texto(c: str, nombre: str, fmt: "Fmt") -> bool:
    """True si 'c' es un codigo de una letra que el formato YA conoce (\\i, \\b) seguido de texto normal pegado
    (\\iare, \\bNOT, \\iYou). Sin esto se aprendia '\\iYou' como etiqueta entera: el modelo no puede devolverla intacta,
    la traduccion se revertia y la palabra pegada se ocultaba del modelo. RPG Maker se excluye: alli \\fs, \\msg... son
    codigos de varias letras de verdad."""
    if nombre == "rpgmaker" or not _BARE_ESC.fullmatch(c):
        return False
    m = fmt.re.match(c)
    return bool(m) and 0 < m.end() < len(c)


class EtiquetasAprendidas:
    """Registra las formas de etiqueta que ve en los textos y que el patron de su formato NO reconoce. Cuando una forma
    aparece en MIN_TEXTOS_ETIQ textos distintos, el formato la aprende (se enmascara como [T0], [T1]... igual que las
    conocidas y se exige que vuelva intacta) y se recuerda para los demas juegos. etiquetas.txt permite anadirlas a mano."""

    MOTORES = {"unity", "renpy", "rpgmaker", "godot", "otros"}
    POR_FORMATO = {"renpy": "renpy", "rpgmaker": "rpgmaker", "godot": "godot", "utage": "unity", "xunity": "unity",
                   "naninovel": "unity", "naniloc": "unity", "tsvidiomas": "unity"}

    def __init__(self):
        self.carpeta: Path | None = None
        self.motor_juego: str | None = None             # "unity" si la carpeta del juego es de Unity
        self.vistas: dict[str, dict[str, dict]] = {}    # MOTOR -> forma -> {"n": [hashes], "ej": ejemplo}
        self.aplicadas: dict[str, set[str]] = {}
        self.sucio = False
        self.nuevas: list[tuple[str, str, str]] = []

    def motor(self, formato: str) -> str:
        """Las etiquetas se aprenden POR MOTOR (todos los juegos Unity comparten las suyas, igual Ren'Py, etc.).
        Un juego Unity con scripts propios (.txt) cuenta como Unity."""
        return self.motor_juego or self.POR_FORMATO.get(formato, "otros")

    def _handlers(self, motor: str) -> list:
        return [h for n, h in HANDLERS.items() if self.motor(n) == motor]

    def cargar(self, carpeta: Path, motor_juego: str | None = None) -> None:
        self.carpeta = carpeta
        self.motor_juego = motor_juego
        try:
            d = json.loads((carpeta / ETIQUETAS_JSON).read_text(encoding="utf-8"))
            if isinstance(d, dict):   # las claves antiguas (por formato: vntxt, xunity...) se descartan: venian contaminadas
                self.vistas = {k: v for k, v in d.items() if isinstance(v, dict) and k in self.MOTORES}
                if len(self.vistas) != len(d):
                    self.sucio = True
        except (OSError, ValueError):
            pass
        for motor, dic in self.vistas.items():   # limpia formas mal aprendidas (\\iYou, \\bNOT...)
            for f in [f for f, d in dic.items()
                      if any(_es_codigo_pegado_a_texto(d.get("ej", ""), n, h.fmt)
                             for n, h in HANDLERS.items() if self.motor(n) == motor)]:
                del dic[f]
                self.sucio = True
        for motor in self.vistas:
            self._aplicar(motor)
        try:
            for ln in (carpeta / ETIQUETAS_TXT).read_text(encoding="utf-8-sig").splitlines():
                ln = ln.split("#")[0].strip()
                if "=" not in ln:
                    continue
                f, pat = (x.strip() for x in ln.split("=", 1))
                try:
                    re.compile(pat)
                except re.error as e:
                    print(f"  [etiquetas] {ETIQUETAS_TXT}: patron no valido ({pat}): {e}")
                    continue
                for nombre, h in HANDLERS.items():
                    if f in ("*", nombre, self.motor(nombre)) and pat not in self.aplicadas.setdefault(nombre, set()):
                        h.fmt.ampliar([pat])
                        self.aplicadas[nombre].add(pat)
        except OSError:
            pass

    def _aplicar(self, motor: str) -> None:
        for n, h in HANDLERS.items():
            if self.motor(n) != motor:
                continue
            nuevas = [forma for forma, d in self.vistas.get(motor, {}).items()
                      if len(d.get("n", [])) >= MIN_TEXTOS_ETIQ and forma not in self.aplicadas.setdefault(n, set())]
            if nuevas:
                h.fmt.ampliar(nuevas)
                self.aplicadas[n].update(nuevas)

    def ver(self, nombre: str, textos: list[str], fmt: "Fmt") -> None:
        """Mira los textos de un archivo y anota las etiquetas que el formato aun no conoce."""
        if fmt is FMT_NONE:
            return
        motor = self.motor(nombre)
        dic = self.vistas.setdefault(motor, {})
        antes = {k for k, d in dic.items() if len(d.get("n", [])) >= MIN_TEXTOS_ETIQ}
        for t in textos:
            if not isinstance(t, str) or len(t) > 3000:
                continue
            hs = None
            for m in CAND_ETIQ.finditer(t):
                c = m.group(0)
                if not _parece_etiqueta(c) or not fmt.sin(c).strip():
                    continue   # texto normal, o ya la cubre el patron del formato
                if _es_codigo_pegado_a_texto(c, nombre, fmt):
                    continue   # \\iYou: el codigo es \\i, 'You' es texto
                forma = forma_etiqueta(c)
                d = dic.setdefault(forma, {"n": [], "ej": c})
                if hs is None:
                    hs = hashlib.md5(t.encode("utf-8", "ignore")).hexdigest()[:8]
                if hs not in d["n"] and len(d["n"]) < 8:
                    d["n"].append(hs)
                    self.sucio = True
        despues = {k for k, d in dic.items() if len(d.get("n", [])) >= MIN_TEXTOS_ETIQ}
        for forma in despues - antes:
            self.nuevas.append((motor, forma, dic[forma]["ej"]))
        if despues - antes:
            self._aplicar(motor)

    def guardar(self) -> None:
        if not self.sucio or self.carpeta is None:
            return
        try:
            self.carpeta.mkdir(parents=True, exist_ok=True)
            escritura_atomica(self.carpeta / ETIQUETAS_JSON,
                              json.dumps(self.vistas, ensure_ascii=False, indent=1).encode("utf-8"))
            ls = ["# Todo lo que parece una etiqueta/codigo y el formato no reconocia de serie. 'APRENDIDA' = ya se enmascara.",
                  "# Anade las tuyas en etiquetas.txt con 'formato = patron regex' (o '* = patron' para todos los formatos).", ""]
            for nombre, dic in sorted(self.vistas.items()):
                ls.append(f"[{nombre}]")
                for forma, d in sorted(dic.items(), key=lambda kv: -len(kv[1].get("n", []))):
                    n = len(d.get("n", []))
                    ls.append(f"  {'APRENDIDA' if n >= MIN_TEXTOS_ETIQ else 'vista    '}  x{n:<2} {d.get('ej', '')}   {forma}")
                ls.append("")
            escritura_atomica(self.carpeta / ETIQUETAS_VISTAS, "\n".join(ls).encode("utf-8"))
            self.sucio = False
        except OSError:
            pass

    def resumen(self) -> None:
        if self.nuevas:
            print(f"\n=== Etiquetas nuevas aprendidas: {len(self.nuevas)} (desde ahora se protegen como [T0], [T1]...) ===")
            for nombre, forma, ej in self.nuevas[:15]:
                print(f"   [{nombre}] {ej}")
            print(f"   Inventario completo: {(self.carpeta or Path('.')) / ETIQUETAS_VISTAS}")


ETIQ = EtiquetasAprendidas()


def mask(texto: str, fmt: Fmt) -> tuple[str, list[str], str, str]:
    """Devuelve (texto con [T0].. , etiquetas internas, prefijo, sufijo). Las etiquetas/espacios de los
    extremos NO viajan al modelo (se reponen tal cual): asi las lineas '<speed=0>...</speed>' no fallan."""
    partes = fmt.split.split(texto)
    i = 0
    while i < len(partes) and (i % 2 == 1 or not partes[i].strip()):
        i += 1
    j = len(partes)
    while j > i and ((j - 1) % 2 == 1 or not partes[j - 1].strip()):
        j -= 1
    pre, post = "".join(partes[:i]), "".join(partes[j:])
    tokens: list[str] = []
    out = []
    for k, p in enumerate(partes[i:j]):
        if (i + k) % 2 == 1:
            tokens.append(p)
            out.append(f"[T{len(tokens) - 1}]")
        else:
            out.append(p)
    m = "".join(out)
    lead, trail = m[: len(m) - len(m.lstrip())], m[len(m.rstrip()):]
    return m.strip(), tokens, pre + lead, trail + post


def unmask(texto: str, tokens: list[str], pre: str, post: str) -> str:
    def _r(m: re.Match) -> str:
        n = int(m.group(1))
        return tokens[n] if n < len(tokens) else m.group(0)

    return pre + re.sub(r"\[T(\d+)\]", _r, texto) + post


# 'he', 'has', 'as', 'oh' y 'come' existen en ingles Y en castellano ("he terminado", "me has pillado"): no prueban nada
EN_WORDS -= {"he", "has", "as", "oh", "come"}
ES_WORDS |= {
    "ya", "casi", "contigo", "conmigo", "tampoco", "mientras", "sobre", "entre", "hacia", "desde", "hasta", "según",
    "contra", "tras", "ante", "ahí", "allí", "aquí", "después", "antes", "hoy", "ayer", "mañana", "perdón", "oye",
    "venga", "anda", "claro", "bueno", "señorita", "usted", "ustedes", "vosotros", "nosotros", "ellos", "ellas",
    "mismo", "misma", "aquello", "estos", "estas", "ese", "esa", "esos", "esas", "alguien", "nadie", "cosa", "cosas",
    "vida", "día", "días", "vez", "veces", "quiero", "quieres", "quiere", "puedes", "puede", "tiene", "tenemos",
    "hacer", "decir", "saber", "estar", "haber", "soy", "eres", "somos", "estoy", "estás", "está", "están", "voy",
    "vas", "hubo", "había", "serás", "será", "aunque", "porque", "pero", "tan", "tanto", "tanta", "dónde", "quién",
}
ES_SUFIJOS_RE = re.compile(r"(?:ci[oó]n|ciones|sión|dad|dades|mente|ando|iendo|amos|emos|imos|aron|ieron|aban|ían|"
                           r"ado|ido|ados|idos|adas|idas|[aei]rnos|[aei]rme|[aei]rte|[aei]rse|[aei]rlo|[aei]rla)$")
EN_RASGOS_RE = re.compile(r"^(?:th|wh)|ght$|ing$|n't$|'(?:s|ll|re|ve|m|d)$|ough")


_TARTAMUDEO_RE = re.compile(r"\b[A-Za-z]{1,3}(?:-[A-Za-z]{1,3})+\b")


def _sin_tartamudeos(t: str) -> str:
    """Quita risas, gemidos y tartamudeos escritos con guiones ('Hi-hi', 'A-h-h', 'M-mm-m', 'I-i-i-h', 'No-no'): sus trozos
    ('hi', 'a', 'i') se parecen a palabras inglesas y hacian creer que la linea estaba en ingles."""
    def f(m):
        letras = set(m.group(0).lower().replace("-", ""))
        return " " if len(letras) <= 2 else m.group(0)
    t = _TARTAMUDEO_RE.sub(f, t)
    return re.sub(r"\b(?:([A-Za-z])-)+(?=\1[A-Za-z]{2})", "", t, flags=re.I)   # 'Y-yeah': la 'y' suelta parecia castellano


def _evidencia(limpio: str) -> tuple[int, int]:
    """(pruebas de ingles, pruebas de castellano) de un texto: palabras tipicas y terminaciones/rasgos tipicos."""
    palabras = re.findall(r"[a-záéíóúüñ']+", _sin_tartamudeos(limpio).lower())
    en = sum(w in EN_WORDS for w in palabras) + sum(1 for w in palabras if EN_RASGOS_RE.search(w))
    es = sum(w in ES_WORDS for w in palabras) + sum(1 for w in palabras if len(w) >= 5 and ES_SUFIJOS_RE.search(w))
    return en, es


def ingles_evidente(texto: str) -> bool:
    """Para informes: el texto es claramente ingles (o asiatico), aunque sea corto."""
    if CJK_RE.search(texto):
        return True
    toks = re.findall(r"[A-Za-z']+", texto)
    if len(toks) == 1 and toks[0].islower():
        return False  # thejazzpiano, will...: identificador (id de actor, pose...), no una frase
    en, es = _evidencia(texto)
    return en >= 1 and en > es


def parece_ininteligible(t: str) -> bool:
    """Texto cifrado/aleatorio a proposito (p. ej. 'vrkx njqp ztfl'): casi todas sus 'palabras' no tienen vocales."""
    toks = re.findall(r"[A-Za-z]{3,}", t)
    if len(toks) < 3:
        return False
    return sum(1 for w in toks if not re.search(r"[aeiouyAEIOUY]", w)) / len(toks) >= 0.7


# Gemidos, risas y onomatopeyas que se escriben igual en espanol: no son frases por traducir
ONOMATOPEYA_RE = re.compile(
    r"(?:a+h+|h+a+h*|o+h+|u+h+|n+g*h+|n{2,}|m{2,}h*|h+m+|u+g+h*|f+u+f*|a{2,}|e+h+|(?:ha){2,}h*|(?:he){2,}h*|"
    r"(?:fu){2,}f*|(?:nu)+|(?:ku)+|s+h+|t+s+k*)", re.I)


# Condiciones de logica del juego (E_ana>=3 && day>=5 && time=2): no son texto, jamas se traducen
COND_RE = re.compile(r"[\w .\-]+?\s*(?:>=|<=|==|!=|=|>|<)\s*[\w.\-]+(?:\s*(?:&&|\|\|)\s*[\w .\-]+?\s*(?:>=|<=|==|!=|=|>|<)\s*[\w.\-]+)*")


def necesita_traduccion(texto: str, fmt: Fmt) -> bool:
    """True si el texto parece ingles/japones/chino/coreano (y no un simbolo, una ruta, un codigo, un nombre
    protegido, texto cifrado a proposito o castellano ya hecho)."""
    limpio = fmt.sin(texto).strip()
    if len(limpio) <= 2:
        # 'OK', 'HP', 'No' no se traducen, pero un texto CJK corto SI es texto de juego (攻撃, 装備, はい, 你好, 공격): son
        # las etiquetas de menu mas comunes. Solo se descartan los efectos de sonido sueltos (ッ, ー, ～).
        return bool(cjk_real(limpio))
    if fmt is FMT_RPGM and limpio in TERMINOS_RPGM:
        return True
    if LOREM_RE.match(limpio) or CMD_NANI_RE.match(limpio) or TRAZADO_RE.fullmatch(limpio):
        return False
    if COND_RE.fullmatch(limpio) and not CJK_RE.search(limpio):
        return False
    if CJK_RE.search(limpio):
        return True
    if OTROS_ALFABETOS_RE.search(limpio):
        return True   # ruso, arabe, hebreo, tailandes, griego, hindi: siempre es texto por traducir
    if NO_TEXTO_RE.fullmatch(limpio):
        return False
    resto = limpio
    for p in PROTEGIDOS:
        resto = resto.replace(p, "")
    if not any(c.isalpha() for c in resto):
        return False
    if re.search(r"[¿¡ñÑ]", limpio):
        return False
    en, es = _evidencia(limpio)
    lat = idioma_latino(limpio)
    if lat and ((lat[1] >= 2 and lat[1] * 2 >= es) or (lat[1] == 1 and len(limpio.split()) <= 3 and es == 0)):
        return True   # frances, aleman, portugues, italiano, turco...: tampoco es castellano
    if es > en:
        return False
    if en == 0 and re.search(r"[áéíóúü]", limpio.lower()):
        return False
    if parece_ininteligible(limpio):
        return False
    if all(ONOMATOPEYA_RE.fullmatch(w) for w in re.findall(r"[^\W\d_]+", limpio)):
        return False
    return True


# Palabras castellanas que no existen en portugues: la linea ya esta traducida
ES_NO_PT_RE = re.compile(r"(?<![\w-])(?:el|los|las|un|una|unos|unas|y|del|al|en|con|muy|pero|hay|mi|mis|tus?|sus?|yo|tú|él|ella|ellos|"
                         r"ellas|lo|le|les|es|eres|soy|fue|qué|quién|cómo|dónde|cuándo|más|ya|hasta|sin|esto|eso|hacia|tiene|puede|"
                         r"\w+ci[oó]n|\w+ciones|\w+(?:aron|ieron|aban|ían))(?![\w-])", re.I)


def portugues_dudoso(texto: str, fmt: Fmt) -> bool:
    """En un juego que esta en portugues: la linea no tiene nada que sea solo castellano, asi que sigue sin traducir ('de passar por
    esse caminho.'). Suelta pareceria castellano, porque los dos idiomas comparten muchas palabras."""
    limpio = fmt.sin(texto).strip()
    if len(limpio) <= 2 or re.search(r"[¿¡ñÑ]", limpio) or ES_NO_PT_RE.search(limpio):
        return False
    return not (NO_TEXTO_RE.fullmatch(limpio) or COND_RE.fullmatch(limpio) or parece_ininteligible(limpio)
                or all(ONOMATOPEYA_RE.fullmatch(w) for w in re.findall(r"[^\W\d_]+", limpio)))


def _sin_acentos(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def protegidos_perdidos(src: str, out: str) -> list[str]:
    """Nombres protegidos que estan en el original y ya no estan (tal cual) en la traduccion."""
    return [p for p in PROTEGIDOS if p in src and p not in out]


def restaurar_protegidos(out: str) -> str:
    """Si el modelo 'corrige' un nombre protegido (Nestor -> Néstor), se repone exactamente como esta escrito."""
    mapa = {_sin_acentos(p).lower(): p for p in PROTEGIDOS if re.fullmatch(r"\w+", p)}
    if not mapa:
        return out

    def _r(m: re.Match) -> str:
        w = m.group(0)
        p = mapa.get(_sin_acentos(w).lower())
        if not p or w == p or not w[0].isupper():
            return w
        return p.upper() if w.isupper() and len(w) > 1 else p

    return re.sub(r"\w+", _r, out)


# Si el propio original habla de negarse ("I refuse to get one"), traducirlo como "Me niego a..." es correcto, no un rechazo
SRC_NEGACION_RE = re.compile(r"\b(?:refus\w*|won'?t|will not|can'?t|cannot|unable|sorry|apologi\w+|declin\w+|deny|denied)\b", re.I)


# Marcas de negacion/disculpa en japones, chino y coreano: si el original las tiene, "lo siento, pero no puedo" es fiel.
CJK_NEGACION_RE = re.compile(r"ごめん|すみません|申し訳|できま|できな|出来|無理|断|拒否|だめ|ダメ|不能|无法|無法|抱歉|对不起|對不起|不行|拒绝|"
                             r"죄송|미안|못|없|안 ?돼|싫")


def es_rechazo(src: str, out: str) -> bool:
    """El modelo se ha negado, ha sermoneado o ha contestado como asistente en vez de traducir."""
    if REFUSAL_FUERTE_RE.search(out) and not REFUSAL_FUERTE_RE.search(src):
        return True
    if CJK_RE.search(src):
        return bool(REFUSAL_RE.search(out)) and not CJK_NEGACION_RE.search(src)
    # una "traduccion" que es un rechazo redactado en ingles jamas vale, diga lo que diga el original
    # (si el original dice lo mismo, ya lo detecta 'igual al original')
    if REFUSAL_EN_RE.search(out) and not REFUSAL_EN_RE.search(src):
        return True
    # 'Me niego a...' puede ser la traduccion fiel de 'I refuse to...'
    return bool(REFUSAL_ES_RE.search(out)) and not (
        REFUSAL_RE.search(src) or REFUSAL_FUERTE_RE.search(src) or SRC_NEGACION_RE.search(src))


def ingles_claro(t: str) -> bool:
    palabras = re.findall(r"[a-záéíóúüñ']+", t.lower())
    en = sum(w in EN_WORDS for w in palabras)
    es = sum(w in ES_WORDS for w in palabras)
    return len(palabras) >= 4 and en >= 3 and en > 2 * es


EFECTOS_JA = set("ッっーｰ")  # gemidos/onomatopeyas en medio de texto ingles ("Nnngh～～ッッ♡"): no son japones por traducir


def cjk_real(t: str) -> list[str]:
    """Caracteres CJK del texto sin contar los efectos de sonido (ッ, っ, ー) ni la tilde ondulada."""
    return [c for c in CJK_RE.findall(t) if c not in EFECTOS_JA]


def _sin_apertura(t: str) -> str:
    """Sin \u00bf ni \u00a1: los pone este programa, y '\u00a1Look out!' sigue siendo la frase inglesa sin traducir."""
    return re.sub("[\u00bf\u00a1]", "", t).strip()


def motivo_invalido(masked_src: str, tokens: list[str], out: object, fmt: Fmt) -> str | None:
    """Validacion estricta de una traduccion enmascarada. None = correcta; si no, el motivo."""
    if not isinstance(out, str) or not out.strip():
        return "vacia"
    for i in range(len(tokens)):
        if out.count(f"[T{i}]") != 1:
            return "marcadores perdidos o repetidos"
    if len(re.findall(r"\[T\d+\]", out)) != len(tokens):
        return "marcadores sobrantes"
    if fmt.re.search(re.sub(r"\[T\d+\]", "", out)):
        return "etiqueta inventada"
    if META_RE.match(out) and not META_RE.match(masked_src):
        return "comentario del modelo"
    if es_rechazo(masked_src, out):
        return "rechazo del modelo"
    if protegidos_perdidos(masked_src, out):
        return "falta nombre protegido"
    src_cjk = cjk_real(masked_src)
    # Un caracter japones/chino suele necesitar 4-8 letras en castellano: 'ボイスのオンオフ設定' (10) = 'Activar o desactivar la voz'
    if len(out) > (max(60, len(masked_src) * 9) if src_cjk else max(40, len(masked_src) * 4)):
        return "demasiado larga"
    if len(masked_src) > 15 and len(out) < len(masked_src) * 0.25:
        return "demasiado corta"
    limpio = re.sub(r"\[T\d+\]", " ", out)
    if not src_cjk and cjk_real(limpio):
        return "caracteres asiaticos sin traducir"  # el modelo (Qwen) mete chino en una fuente inglesa
    cir = len(CIRILICO_RE.findall(masked_src))
    if cir >= 2:
        resto_cir = len(CIRILICO_RE.findall(limpio))
        if resto_cir >= 2 and resto_cir >= 0.3 * cir:
            return "ruso sin traducir"
        if ingles_claro(limpio) or (len(limpio.split()) >= 3 and ingles_evidente(limpio)):
            return "salida en ingles"
        if not re.search(r"[áéíóúñ¿¡]", limpio, re.I) and len(TRANSLIT_RE.findall(limpio)) >= 2:
            return "ruso transliterado sin traducir"
    for cod_, rx_ in OTROS_ALFABETOS.items():
        n_src = len(rx_.findall(masked_src))
        if n_src >= 2:
            n_out = len(rx_.findall(limpio))
            if n_out >= 2 and n_out >= 0.3 * n_src:
                return f"{NOMBRE_IDIOMA[cod_].lower()} sin traducir"
    if ESTUT_ORIG_RE.match(masked_src):
        m_ = ESTUT_SAL_RE.match(limpio.strip())
        if m_ and (m_.group(2).lower() in EN_WORDS or m_.group(2).lower() in ESTUT_EN):
            return "tartamudeo en ingles"
    if src_cjk:
        resto = cjk_real(limpio)
        if len(resto) >= 2 and len(resto) >= 0.3 * len(src_cjk):
            return "caracteres asiaticos sin traducir"
    elif ingles_claro(limpio) and ingles_claro(masked_src):
        return "salida en ingles"
    if (_sin_apertura(out) == _sin_apertura(masked_src) and necesita_traduccion(masked_src, FMT_MARK)
            and (len(masked_src.split()) >= 4 or ingles_evidente(masked_src))):
        return "igual al original"
    if linea_a_medias(re.sub(r"\[T\d+\]", " [T0] ", masked_src), re.sub(r"\[T\d+\]", " [T0] ", out)):
        return "linea a medio traducir"
    return None


PRON_DOBLE_RE = re.compile(
    r"\b(?:t[uú]|yo|[eé]l|ella|nosotros|vosotros)\s+(?:est[aá]s?|estoy|estamos|est[aá]is|est[aá]n)\s+"
    r"(?:[eé]l|ella|ellos|ellas|t[uú]|yo)\b", re.I)
COP1_RE = re.compile(r"\b(?:soy|estoy|estaba|era|estuve|fui|me siento|me sent[ií]a|me quedo|me qued[eé])\s+"
                     r"(?:muy |tan |un poco |bastante |demasiado |realmente |todav[ií]a |ya |siempre |nunca |tambi[eé]n )*"
                     r"([a-záéíóúüñ]{3,})\b", re.I)
NO_ADJ = {"ahora", "aquí", "allí", "ahí", "fuera", "dentro", "afuera", "adentro", "abajo", "arriba", "cerca", "lejos",
          "encima", "debajo", "contigo", "conmigo", "como", "para", "por", "con", "sin", "una", "uno", "otra", "otro",
          "esta", "este", "ese", "esa", "mucho", "poco", "mismo", "misma", "casa", "mala", "mal", "bien", "bueno",
          "buena", "hoy", "ayer", "mañana", "tarde", "temprano", "listo", "lista", "solo", "sola", "harto", "harta"}


def problemas_gramaticales(texto: str, gen: str = "") -> list[str]:
    """Errores tipicos de modelos pequenos que se pueden detectar sin entender la frase."""
    res = []
    if PRON_DOBLE_RE.search(texto):
        res.append("pronombres sujeto repetidos alrededor del verbo (p. ej. 'tu estas ella')")
    if gen in ("female", "male"):
        for m in COP1_RE.finditer(texto):
            w = m.group(1).lower()
            if w in NO_ADJ:
                continue
            if gen == "female" and re.search(r"(o|os)$", w) and not w.endswith(("ro", "mo")) or \
                    gen == "male" and re.search(r"(a|as)$", w) and not w.endswith(("ra", "ma")):
                res.append(f"concordancia de genero con el hablante ({gen}): '{w}'")
                break
    return res


def latam_sin_base(final: str, fuente: str | None) -> bool:
    """Latinoamericanismos o voseo en la traduccion que el original no justifica."""
    if fuente and LATAM_RE.search(fuente):
        return False
    hall = [m.group(0).lower() for m in LATAM_RE.finditer(final)]
    if fuente and LATAM_OK_SRC.search(fuente):
        hall = [h for h in hall if not h.startswith("carro")]
    return bool(hall or VOSEO_RE.search(final))


def forzado_sin_base(final: str, fuente: str | None) -> bool:
    """Muletillas de doblaje o futuro perfecto que el original no tiene (si es coloquial/hipotetico, son legitimas)."""
    if not FORZADO_RE.search(final):
        return False
    if fuente is None:  # sin el original no se puede saber si 'habria dicho' / 'madre mia' es legitimo
        return False
    if fuente and (CJK_RE.search(fuente) or CIRILICO_RE.search(fuente) or FORZADO_RE.search(fuente) or FORZADO_OK_SRC.search(fuente)):
        return False
    return True


def suavizado(final: str, fuente: str | None) -> list[str]:
    """Censura silenciosa: el original tiene una palabra malsonante/explicita y la traduccion no tiene ningun equivalente."""
    if not fuente or CJK_RE.search(fuente):
        return []
    res = []
    for a, b in EXPLICITO_RE:
        m = a.search(fuente)
        if m and not b.search(final):
            res.append(f"possible censorship/softening: the source says '{m.group(0)}' but the Spanish has no "
                       f"equivalent of the same strength; translate it faithfully")
    return res[:2]


def honorificos_perdidos(fuente: str, final: str) -> list[str]:
    bajo = final.lower()
    return [h for h in HONORIFICOS_RE.findall(fuente)
            if h.lower() not in bajo and "-" + h.lower().rsplit("-", 1)[-1] not in bajo]


_UNI = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce", "trece",
        "catorce", "quince", "dieciseis", "diecisiete", "dieciocho", "diecinueve", "veinte"]
_DEC = {30: "treinta", 40: "cuarenta", 50: "cincuenta", 60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa"}
_CEN = {100: "cien", 200: "doscientos", 300: "trescientos", 400: "cuatrocientos", 500: "quinientos", 600: "seiscientos",
        700: "setecientos", 800: "ochocientos", 900: "novecientos"}
_ORD = ["primer", "segund", "tercer", "cuart", "quint", "sext", "septim", "octav", "noven", "decim", "undecim", "duodecim",
        "decimotercer", "decimocuart", "decimoquint", "decimosext", "decimoseptim", "decimoctav", "decimonoven", "vigesim"]


def _plano(x: str) -> str:
    x = unicodedata.normalize("NFKD", x.lower())
    return re.sub(r"[\u0300-\u036f]", "", x)


def _cardinal(n: int) -> str:
    if n <= 20:
        return _UNI[n]
    if n < 30:
        return "veinti" + _UNI[n - 20]
    if n < 100:
        d = n // 10 * 10
        return _DEC[d] + (f" y {_UNI[n - d]}" if n - d else "")
    if n < 1000:
        c = n // 100 * 100
        return (_CEN[c] if not (c == 100 and n > 100) else "ciento") + (f" {_cardinal(n - c)}" if n - c else "")
    if n < 1000000:
        m, r = divmod(n, 1000)
        return ("mil" if m == 1 else f"{_cardinal(m)} mil") + (f" {_cardinal(r)}" if r else "")
    return ""


def _romano(n: int) -> str:
    out = ""
    for v, r in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
                 (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            out += r
            n -= v
    return out


def _numero_en_letra(n: int, final: str) -> bool:
    """El numero esta en el texto final escrito de otra forma: en letra (veinte), en romano (siglo XX) o como ordinal."""
    if n > 999999:
        return False
    plano = re.sub(r"\bun[oa]?\b|veintiun[oa]?", lambda m: "veintiuno" if m.group(0).startswith("veinti") else "uno", _plano(final))
    c = re.sub(r"\bun\b", "uno", _cardinal(n))
    if c and re.search(r"(?<![a-z])" + re.escape(c) + r"(?![a-z])", plano):
        return True
    if n < 4000 and re.search(r"(?<![A-Za-z])" + _romano(n) + r"(?![A-Za-z])", final):
        return True
    if n <= 20 + len(_ORD) and 1 <= n <= 30:
        return bool(re.search(r"(?<![a-z])(?:" + "|".join(_ORD) + ")", plano)) and n >= 1
    return False


def numeros_alterados(fuente: str, final: str) -> list[str]:
    def nums(x: str) -> set[str]:
        x = unicodedata.normalize("NFKC", x)
        x = re.sub(r"(?<=\d)[,.](?=\d{3}\b)", "", x)   # 10,000 es un numero, no "10" y "000"
        return set(re.findall(r"\d{2,}", x))

    faltan = {n for n in nums(fuente) - nums(final) if not _numero_en_letra(int(n), final)}
    return [f"numbers changed or lost: {', '.join(sorted(faltan))}"] if faltan else []


def problemas_graves(fuente: str, final: str) -> str:
    """Motivo (o '') por el que una traduccion no se guarda en modo estricto. El resto de problemas solo se avisa."""
    if fuente.strip() == final.strip():
        return ""
    ps = (["cifras cambiadas"] if numeros_alterados(fuente, final) else []) \
        + (["honorifico perdido"] if honorificos_perdidos(fuente, final) else []) \
        + (["posible censura"] if suavizado(final, fuente) else [])
    return "traduccion dudosa, " + " y ".join(ps) if ps else ""


def detectar_problemas(final: str, fuente: str | None, gen: str = "") -> list[str]:
    """Problemas detectables en una traduccion. fuente=None: no se conoce el original (se avisa siempre)."""
    ps = []
    if latam_sin_base(final, fuente):
        ps.append("Latin American or Argentine wording: use Spain Spanish (tú/vosotros, ordenador, móvil, coche, coger...)")
    if forzado_sin_base(final, fuente):
        ps.append("slang or stock dubbing expression / future perfect that the source does not have")
    ps += problemas_gramaticales(final, gen)
    if fuente:
        ps += suavizado(final, fuente)
        ps += [f"keep the honorific/name exactly as written: '{h}'" for h in honorificos_perdidos(fuente, final)]
        ps += numeros_alterados(fuente, final)
    return ps


_PREFIJO_ORACION = re.compile(r"(?:\s|\[T\d+\]|[\"“«'‘(—–-]|\.{2,}|…)*")
_ADORNOS = "~\uff5e\u266a\u266b\u2665\u2661"   # lo que se escribe pegado al final: "Hola!~"
_FIN_ORACION = re.compile(r"([?!]+)((?:\[T\d+\]|[\"”»’')\]….\s" + _ADORNOS + r"])*)$")
_ENTRE_ORACIONES = re.compile(rf"((?<=[.!?…])\s+|(?<=[.!?…][{_ADORNOS}])\s+|(?<=[.!?…][{_ADORNOS}][{_ADORNOS}])\s+)")


_INTERROG = (r"(?:por\s*qu[eé]|para\s*qu[eé]|a\s*d[oó]nde|qu[eé]|qui[eé]n(?:es)?|c[oó]mo|cu[aá]ndo|d[oó]nde|cu[aá]l(?:es)?|"
             r"cu[aá]nt[oa]s?)")
# Saludo o vocativo corto delante de la pregunta ("Hola, ¿cómo estas?"): el ¿ va despues de la coma. El vocativo no puede ser
# a su vez una palabra interrogativa ("¿Donde, como, cuando?" es una sola pregunta).
_VOCATIVO_RE = re.compile(
    r"(?:\[T\d+\]\s*)?(?!" + _INTERROG + r"\b)[^\s,.?!¿¡]+(?:\s+(?!" + _INTERROG + r"\b)[^\s,.?!¿¡]+)?,\s+(?=" + _INTERROG + r"\b)", re.I)


def arreglar_puntuacion(t: str) -> str:
    """Repone los signos de apertura ¿ ¡ que los modelos pequenos se dejan. Muy conservador: solo toca una oracion que
    acaba en ?/! , no tiene ningun ¿ ¡ y empieza con mayuscula (si empieza en minuscula puede ser un fragmento)."""
    if "?" not in t and "!" not in t:
        return t
    partes = _ENTRE_ORACIONES.split(t)
    for k in range(0, len(partes), 2):
        sent = partes[k]
        m = _FIN_ORACION.search(sent)
        if not m or "¿" in sent or "¡" in sent:
            continue
        pre = _PREFIJO_ORACION.match(sent).end()
        letra = re.search(r"[^\W\d_]", sent[pre:])
        if not letra or letra.group(0).islower():
            continue
        # "Hola, cómo estás?" -> "Hola, ¿cómo estás?": con un vocativo/saludo corto delante, el ¿ va tras la coma
        voc = _VOCATIVO_RE.match(sent, pre)
        if voc and "?" in m.group(1):
            partes[k] = sent[:voc.end()] + "¿" + sent[voc.end():]
            continue
        run: list[str] = []
        for c in m.group(1):
            if c not in run:
                run.append(c)
        abre = "".join({"?": "¿", "!": "¡"}[c] for c in reversed(run))
        partes[k] = sent[:pre] + abre + sent[pre:]
    return re.sub(r"([¿¡])[ \t]+", r"\1", "".join(partes))


ESTUT_ES_RE = re.compile(r"^(?:[Ii]-)+[Ii][,.]?\s+(?=([A-Za-záéíóúüñ])(\w*))")


# --- Tartamudeos (I-I...I know, S-she, D-don't) y alargamientos (Riiight, Noooothing, knooooow) -----------------------
# Los modelos pequeños devuelven estas lineas tal cual o las dejan a medias. Se les quita el "ruido", se traduce el
# texto limpio y despues se vuelve a poner el tartamudeo en castellano (S-sé, E-ella...).
_FRAG_RE = re.compile(r"(?:(?<![\w\\-])|(?<=\\[A-Za-z]))((?:[A-Za-z]-)+)([A-Za-z][A-Za-z']*)")
_FRAG_FIN_RE = re.compile(r"(?:(?<![\w\\-])|(?<=\\[A-Za-z]))((?:[A-Za-z]-)*)([A-Za-z])-+(?=[^\w]*$)")
_REPITE_RE = re.compile(r"\b(\w+)(?:\.{2,}|\u2026)\1(?!\w)", re.I)
_ELONG_RE = re.compile(r"[A-Za-z]*([A-Za-z])\1{2,}[A-Za-z]*")
_I_ESTUT_RE = re.compile(r"(?:(?<![\w\\-])|(?<=\\[A-Za-z]))((?:[Ii]-)+)([Ii](?![\w'-]))?")


def _quitar_fragmentos(m) -> str:
    frag, palabra = m.group(1), m.group(2)
    letras = {c.lower() for c in frag if c.isalpha()}
    return palabra if letras == {palabra[0].lower()} else m.group(0)


def _desalargar(m) -> str:
    w = m.group(0)
    if re.search(r"\\", w):
        return w
    c1 = re.sub(r"([A-Za-z])\1{2,}", r"\1", w, flags=re.I)
    c2 = re.sub(r"([A-Za-z])\1{2,}", r"\1\1", w, flags=re.I)
    cand = c2 if c2.lower() in EN_WORDS else c1
    return cand if len(cand) >= 2 else w


def limpiar_expresivo(texto: str) -> tuple[str, dict]:
    """(texto sin tartamudeos ni alargamientos, info). info vacio = no habia nada que limpiar."""
    info: dict = {}
    t = _FRAG_RE.sub(_quitar_fragmentos, texto)
    if t != texto:
        info["estut"] = True
        m0 = re.match(r"\W*(?:\\[A-Za-z])?((?:[A-Za-z]-)+)", texto)
        info["n"] = m0.group(1).count("-") if m0 else 0
        info["repite"] = bool(m0 and re.match(r"\W*(?:\\[A-Za-z])?(?:[A-Za-z]-)+([A-Za-z']+)(?:\.{2,}|\u2026)\1(?!\w)",
                                              texto, re.I))
        prev = None
        while prev != t:
            prev, t = t, _REPITE_RE.sub(r"\1", t)
    if _FRAG_FIN_RE.search(t):
        info["corta"] = True
        t = _FRAG_FIN_RE.sub(lambda m: m.group(2), t)
    t2 = _ELONG_RE.sub(_desalargar, t)
    if t2 != t:
        info["elong"] = True
        t = t2
    return (t, info) if info else (texto, {})


def _tartamudeo_puro(texto: str) -> str:
    """Linea que es solo tartamudeo/ruido ('I-I-I...', 'N-nononono I-I-I...'): el yo ingles pasa a castellano."""
    def f(m):
        n = m.group(1).count("-")
        if m.group(2):
            return "Y-" * 1 + "y-" * (n - 1) + "yo" if n else "yo"
        return "Y-" + "y-" * (n - 2) + "yo-" if n >= 2 else "Yo-"
    return _I_ESTUT_RE.sub(f, texto)


def _poner_tartamudeo(final: str, info: dict, nombres: set[str]) -> str:
    if info.get("estut") and info.get("n", 0) > 0:
        m = re.match(r"((?:\\[A-Za-z]|[\s¿¡\"'(\[“«])*)([A-Za-zÁÉÍÓÚáéíóúñÑ][\wÁÉÍÓÚáéíóúñÑ]*)", final)
        if m:
            w = m.group(2)
            if len(w) > 1 and w[1:].islower() and w not in nombres:
                w = w[0].lower() + w[1:]
            frags = w[0].upper() + "-" + (w[0].lower() + "-") * (info["n"] - 1)
            nuevo = frags + w + (f"...{w}" if info.get("repite") else "")
            final = final[:m.start(2)] + nuevo + final[m.end(2):]
    if info.get("corta") and not final.rstrip().endswith("-"):
        final = re.sub(r"[\s.\u2026!?]+$", "", final) + "-"
    return final


SI_NO_EN = {"yeah", "yep", "nope", "okay"}   # no estan en EN_WORDS, pero no son ruido: 'Y-yeah...' = 'S-sí...'


def _hay_palabras_reales(t: str) -> bool:
    return any(len(w) >= 2 and (w.lower() in EN_WORDS or w.lower() in SI_NO_EN) for w in re.findall(r"[A-Za-z']+", t))


def tartamudeo_a_castellano(out: str) -> str:
    """'I-I no es mi culpa' (tartamudeo en ingles delante de castellano) -> 'N-no es mi culpa': la letra del tartamudeo
    es la primera de la palabra espanola siguiente. Si la palabra siguiente es inglesa, no se toca (lo reintenta el modelo)."""
    m = ESTUT_ES_RE.match(out)
    if not m:
        return out
    palabra = (m.group(1) + m.group(2)).lower()
    if palabra in EN_WORDS or palabra in ESTUT_EN:
        return out
    return f"{m.group(1).upper()}-" + m.string[m.end():]


ABREVIATURAS_FINALES = {"máx", "mín", "etc", "sr", "sra", "dr", "dra", "pág", "núm", "vs", "aprox", "ud", "uds", "lv", "nv", "cap", "art"}


def quitar_punto_ajeno(src: str, out: str) -> str:
    """Los modelos pequenos añaden un punto final a las etiquetas cortas ('Level' -> 'Nivel.', 'Fight' -> 'Luchar.'): si el
    original es corto y no acaba en puntuacion, ese punto sobra. Se respetan abreviaturas ('PS máx.')."""
    s = src.strip()
    if not s or not s[-1].isalnum() or len(s) > 30 or len(s.split()) > 4 or re.search(r"[.!?…。！？]", s):
        return out
    if not out.endswith(".") or out.endswith(("..", "…")):
        return out
    cuerpo = out[:-1]
    ultima = re.search(r"(\w+)$", cuerpo)
    if not ultima or ultima.group(1).lower() in ABREVIATURAS_FINALES or re.search(r"[.!?¡¿]", cuerpo):
        return out
    return cuerpo


_JA_SRC_RE = re.compile(r"[\u3000-\u303f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff00-\uffef]")
_PUNT_JA = {"、": ", ", "，": ", ", "。": ".", "．": ".", "・": "·", "「": "«", "」": "»", "『": "“", "』": "”",
            "《": "«", "》": "»", "〈": "«", "〉": "»", "【": "[", "】": "]", "〔": "(", "〕": ")", "　": " ",
            "〜": "~", "～": "~"}
_FW_EXCLUIR = {0xFF02, 0xFF07, 0xFF1C, 0xFF1E, 0xFF3C}  # \u201c \u2018 < > \\ : no se convierten (podrian crear etiquetas/escapes)


def puntuacion_ja_a_es(src: str, out: str) -> str:
    """Si el original es japones/chino, los modelos suelen dejar en el castellano la puntuacion de ancho completo
    (！？、。「」) y los numeros/letras de ancho completo: aqui se pasan a la forma normal (« » para 「」). Solo se toca
    cuando el ORIGINAL trae CJK o ancho completo, asi que el ingles nunca se ve afectado."""
    if not _JA_SRC_RE.search(src):
        return out
    res = []
    for c in out:
        o = ord(c)
        if c in _PUNT_JA:
            res.append(_PUNT_JA[c])
        elif 0xFF01 <= o <= 0xFF5E and o not in _FW_EXCLUIR:
            res.append(chr(o - 0xFEE0))
        else:
            res.append(c)
    t = "".join(res)
    t = re.sub(r"\s+([,.;:!?»])", r"\1", t)   # "Hola ," -> "Hola,"
    t = re.sub(r"([«¿¡])\s+", r"\1", t)
    t = re.sub(r",\s*,", ",", t)
    t = re.sub(r"([!?])\.(?=\s|$|»)", r"\1", t)  # "!." sobrante tras 。
    return re.sub(r"[ \t]{2,}", " ", t).strip()


def limpiar_salida(src: str, out: object, fix: bool = True) -> str | None:
    if not isinstance(out, str):
        return None
    out = re.sub(r"\[\s*[Tt]\s*(\d+)\s*\]", r"[T\1]", out.strip().replace("\r", " ").replace("\n", " "))
    out = re.sub(r"^```\w*\s*|\s*```$", "", out).strip()
    if len(out) > 1 and out[0] == out[-1] == '"' and not src.startswith('"'):
        out = out[1:-1].strip()
    out = restaurar_protegidos(out)
    if ESTUT_ORIG_RE.match(src.strip()):
        out = tartamudeo_a_castellano(out)
    out = re.sub(r"\b([Oo])kay,? dok(?:ie|ey)\b", lambda m: "Vale, vale" if m.group(1) == "O" else "vale, vale", out)
    out = re.sub(r"\b[Oo]kay\b", lambda m: "Vale" if m.group(0)[0].isupper() else "vale", out)  # Spain: okay -> vale
    out = re.sub(r"\b[Yy]eah\b", lambda m: "Sí" if m.group(0)[0].isupper() else "sí", out)
    out = puntuacion_ja_a_es(src, out)
    if fix:
        out = quitar_punto_ajeno(src, arreglar_puntuacion(out))
    return re.sub(r"[ \t]{2,}", " ", out)


# ============================================================================ Ollama y nucleo de traduccion
def _bloque_contexto(antes: list[str], despues: list[str]) -> str:
    s = ""
    if antes:
        s += ("STORY SO FAR (the lines right before this one, in order; 'English => Spanish' shows lines that are already "
              "translated; optionally prefixed by the speaker). Use them to understand who is talking, who is being "
              "addressed, the tense and the mood, and keep names, gender, terms and tone consistent with the "
              "translations already made. Context only, do NOT translate them:\n"
              + "\n".join("- " + x for x in antes) + "\n\n")
    if despues:
        s += "NEXT LINES (context only; do NOT translate them):\n" + \
             "\n".join("- " + x for x in despues) + "\n\n"
    return s


def _sin_razonamiento(t: str) -> str:
    """Quita el bloque de razonamiento de los modelos que 'piensan' (Qwen3, DeepSeek-R1...), tambien si la respuesta se
    corto dentro del <think> o si la plantilla pone la apertura en el prompt y solo llega el cierre."""
    t = re.sub(r"<think>.*?(?:</think>|\Z)", "", t, flags=re.S)
    if "</think>" in t:
        t = t.rsplit("</think>", 1)[1]
    return t.strip()


class OllamaCaido(Exception):
    """Ollama no responde o el modelo no se puede usar: no tiene sentido seguir pidiendo traducciones
    (y los textos que fallen por esto NO cuentan como intento perdido)."""


class NecesitaRespaldo(Exception):
    """Este texto necesita el modelo de respaldo: se aplaza hasta terminar el lote del archivo, asi no se cambia de
    modelo (descarga/carga de varios GB en la GPU) en cada linea que falla."""

    def __init__(self, candidato: str | None = None, aviso: str = ""):
        super().__init__("necesita el modelo de respaldo")
        self.candidato, self.aviso = candidato, aviso


class Traductor:
    def __init__(self, url: str, modelo: str, respaldo: str = "", revisor: str = "", num_ctx: int = 8192,
                 por_idioma: dict | None = None, timeout_lote: int = 400, timeout_una: int = 180):
        self.por_idioma = {k: v for k, v in (por_idioma or {}).items() if v}
        self.base = url.rstrip("/")
        self.api = self.base + "/api/generate"
        self.modelo, self.respaldo, self.revisor, self.num_ctx = modelo, respaldo, revisor, num_ctx
        self.timeout_lote, self.timeout_una = timeout_lote, timeout_una
        self.s = requests.Session()
        adaptador = requests.adapters.HTTPAdapter(pool_connections=4, pool_maxsize=8)
        self.s.mount("http://", adaptador)
        self.s.mount("https://", adaptador)
        self.errores_seguidos = 0
        self.max_errores = 6       # peticiones seguidas que fallan del todo antes de dar Ollama por caido
        self.mem = None            # se asigna en main: de ahi sale lo aprendido sobre cada modelo
        # fase 'todo': comportamiento normal. 'principal': los reintentos que irian al modelo de respaldo se aplazan
        # (NecesitaRespaldo). 'respaldo': se esta vaciando esa cola y TODO va al modelo de respaldo.
        self.fase = "todo"
        self._avisados: set[str] = set()
        self._diagnosticados: set[str] = set()
        self.tok_gen = 0
        self.seg_gen = 0.0
        self.llamadas = 0
        self.fallos_red = 0        # peticiones que han fallado por Ollama (no por el texto): no cuentan como intento

    # ---- arranque
    def comprobar(self) -> None:
        try:
            r = self.s.get(self.base + "/api/tags", timeout=10)
            r.raise_for_status()
        except Exception as e:
            sys.exit(f"No puedo conectar con Ollama en {self.base}: {e}\nArrancalo con 'ollama serve'.")
        nombres = [m.get("name", "") for m in r.json().get("models", [])]
        for m in dict.fromkeys(x for x in (self.modelo, self.respaldo, self.revisor, *self.por_idioma.values()) if x):
            if not any(n == m or n == m + ":latest" or (":" not in m and n.split(":")[0] == m) for n in nombres):
                sys.exit(f"El modelo '{m}' no esta instalado. Ejecuta: ollama pull {m}")

    def _system(self) -> str:
        extra = ""
        if PROTEGIDOS:
            extra += ("\n\nPROTECTED NAMES (never translate or alter them, copy exactly as written): "
                      + ", ".join(sorted(PROTEGIDOS)) + ".")
        if CONTEXTO_JUEGO:
            extra += "\n\nABOUT THIS GAME (use it to choose tone, register, address forms and terms): " + CONTEXTO_JUEGO
        return SYSTEM_PROMPT + extra

    # ---- eleccion de modelo
    def modelo_para(self, idioma: str) -> str:
        """Modelo que traduce este idioma de origen (ko/zh caen en el de japones si no tienen uno propio)."""
        m = self.por_idioma.get(idioma)
        if not m and idioma in ("zh", "ko"):
            m = self.por_idioma.get("ja")
        return m or self.modelo

    def va_a_respaldo(self, texto: str) -> bool:
        """True si se ha aprendido que el modelo de este texto censura o suaviza las lineas explicitas y esta lo es."""
        m = self.modelo_para(idioma_de([texto]))
        return bool(self.respaldo and m != self.respaldo and self.mem is not None and self.mem.modelo_censura(m)
                    and any(a.search(texto) for a, _ in EXPLICITO_RE))

    def modelo_item(self, texto: str) -> str:
        """Modelo para este texto: el de su idioma, salvo que se haya aprendido que ese modelo se niega o suaviza las
        lineas explicitas; entonces esas lineas van directas al modelo de respaldo (se ahorra el intento perdido)."""
        if self.fase == "respaldo" and self.respaldo:
            return self.respaldo
        m = self.modelo_para(idioma_de([texto]))
        if self.va_a_respaldo(texto):
            if m not in self._avisados:
                self._avisados.add(m)
                print(f"  Aprendido: {m} se ha negado o ha suavizado la mayoria de las lineas explicitas; esas lineas "
                      f"van directamente a {self.respaldo}.")
            return self.respaldo
        return m

    def reintento(self, texto: str, k: int) -> str | None:
        """Modelo para el reintento k (0 = primero). Un traductor puro (TranslateGemma) que falla pasa enseguida al
        modelo general, que si entiende las instrucciones; los demas usan el de respaldo desde el segundo intento.
        En la fase 'principal' ese paso al respaldo se aplaza (NecesitaRespaldo) para no cambiar de modelo a cada rato."""
        if self.fase == "respaldo" and self.respaldo:
            return self.respaldo
        base = self.modelo_para(idioma_de([texto]))
        general = self.respaldo or (self.modelo if base != self.modelo else None)
        if general and (k >= 1 or es_translategemma(base)):
            if self.fase == "principal" and self.respaldo and general == self.respaldo:
                raise NecesitaRespaldo()
            return general
        return None

    # ---- llamadas
    def _tg(self, texto: str, idioma: str, temperatura: float, modelo: str) -> str:
        prompt = (f"Translate the following {NOMBRE_IDIOMA.get(idioma, 'English')} text into Spanish as spoken in Spain "
                  "(es-ES). Keep placeholders such as [T0] and any names or honorifics unchanged. Do not censor, soften "
                  "or comment: output only the translation.\n\n" + texto)
        return self._llamar(prompt, False, self.timeout_una, temperatura, modelo, sin_system=True,
                            tope_tokens=self._tope(texto))

    def velocidad(self) -> float:
        """Tokens generados por segundo (media de toda la ejecucion); 0 si aun no hay datos."""
        return self.tok_gen / self.seg_gen if self.seg_gen > 0 else 0.0

    def _diagnostico(self, modelo: str) -> None:
        """Una vez por modelo: comprueba cuanto del modelo esta en la GPU. Si corre en CPU la traduccion tarda 10-50 veces mas."""
        if modelo in self._diagnosticados:
            return
        self._diagnosticados.add(modelo)
        try:
            r = self.s.get(self.base + "/api/ps", timeout=5)
            for m in r.json().get("models", []):
                nombre = m.get("name") or m.get("model") or ""
                if nombre != modelo and nombre.split(":")[0] != modelo.split(":")[0]:
                    continue
                tam, vram = m.get("size") or 0, m.get("size_vram") or 0
                if not tam:
                    return
                pct = 100.0 * vram / tam
                if pct < 5:
                    print(f"  AVISO DE RENDIMIENTO: '{modelo}' se esta ejecutando en CPU/RAM, no en la GPU. Eso es MUCHO mas lento.\n"
                          f"    Mira 'ollama ps' (columna PROCESSOR). Actualiza Ollama y los drivers de la GPU. Ollama solo lista como\n"
                          f"    soportadas por ROCm algunas Radeon (la RX 6600 no esta en esa lista): en las demas la GPU solo se usa via\n"
                          f"    Vulkan, que segun su documentacion va activado por defecto y se apaga con OLLAMA_VULKAN=0 (comprueba que\n"
                          f"    no la tengas puesta). Si sigue en CPU, usa un modelo mas pequeno o baja --num-ctx.")
                elif pct < 90:
                    print(f"  AVISO: solo el {pct:.0f}% de '{modelo}' esta en la GPU (el resto en CPU, mas lento). "
                          f"Prueba --num-ctx 4096 o un modelo mas pequeno.")
                else:
                    print(f"  Modelo '{modelo}': {pct:.0f}% en GPU.")
                return
        except Exception:
            pass

    def _registrar(self, modelo: str, datos: dict) -> None:
        self.errores_seguidos = 0
        self.llamadas += 1
        n, d = datos.get("eval_count") or 0, datos.get("eval_duration") or 0
        if n and d:
            self.tok_gen += n
            self.seg_gen += d / 1e9
        self._diagnostico(modelo)

    @staticmethod
    def _tope(texto: str) -> int:
        """Tokens maximos razonables para traducir 'texto' (castellano ~1,3x mas largo; CJK ~3 tokens por caracter)."""
        return min(1024, int(len(texto) * (3 if CJK_RE.search(texto) else 1.2)) + 64)

    def _llamar(self, prompt: str, json_mode: bool, timeout: int, temperatura: float, modelo: str | None = None,
                sin_system: bool = False, tope_tokens: int = 0) -> str:
        modelo = modelo or self.modelo
        if "qwen3" in modelo.lower():
            prompt = "/no_think\n" + prompt  # Qwen3 razona por defecto; aqui solo interesa la traduccion
        payload = {"model": modelo, "system": "" if sin_system else self._system(), "prompt": prompt, "stream": False,
                   "keep_alive": "30m",
                   "options": {"temperature": temperatura, "num_ctx": self.num_ctx,
                               "num_predict": tope_tokens or (4096 if json_mode else 1024)}}
        if json_mode:
            payload["format"] = "json"
        ultimo = ""
        for intento in range(3):
            try:
                r = self.s.post(self.api, json=payload, timeout=(10, timeout))
                if r.status_code >= 400:
                    try:
                        detalle = str(r.json().get("error", ""))
                    except Exception:
                        detalle = r.text[:200]
                    if r.status_code == 404 and "not found" in detalle.lower():
                        raise OllamaCaido(f"Ollama no tiene el modelo '{modelo}' ({detalle}). Ejecuta: ollama pull {modelo}")
                    raise requests.HTTPError(f"HTTP {r.status_code}: {detalle}")
                datos = r.json()
                self._registrar(modelo, datos)
                return _sin_razonamiento(datos.get("response", ""))
            except OllamaCaido:
                raise
            except requests.Timeout:
                ultimo = f"sin respuesta en {timeout} s (el modelo es demasiado lento para este lote; sube --timeout o baja --batch)"
                if intento >= 1:  # un timeout se reintenta una sola vez: repetirlo 3 veces solo hace perder tiempo
                    break
                time.sleep(1)
            except Exception as e:
                ultimo = f"{type(e).__name__}: {e}"
                if intento < 2:
                    time.sleep(2 * (intento + 1))
        self.errores_seguidos += 1
        self.fallos_red += 1
        n = self.errores_seguidos
        if n == 3:
            print(f"  AVISO: Ollama no responde bien ({ultimo}). Comprueba que 'ollama serve' sigue abierto y que el modelo "
                  f"'{modelo}' carga (memoria suficiente).")
        if n >= self.max_errores:
            raise OllamaCaido(f"Ollama ha fallado {n} peticiones seguidas ({ultimo}). Se para para no perder intentos: el "
                              f"progreso esta guardado; arregla Ollama y vuelve a ejecutar.")
        return ""

    def lote(self, items: dict[str, str], antes: list[str], despues: list[str], temperatura: float = 0.2,
             guia: str = "") -> dict:
        # un lote puede mezclar idiomas: cada texto va al modelo que le toca (se parte el lote si hace falta)
        por_modelo: dict[str, dict[str, str]] = {}
        for k, v in items.items():
            por_modelo.setdefault(self.modelo_item(v), {})[k] = v
        if len(por_modelo) > 1:
            res: dict = {}
            for sub in por_modelo.values():
                res.update(self.lote(sub, antes, despues, temperatura, guia))
            return res
        modelo = next(iter(por_modelo), self.modelo)
        if es_translategemma(modelo):  # traductor puro: linea a linea, sin JSON ni system prompt
            return {k: self._tg(v, idioma_de([v]), temperatura, modelo) for k, v in items.items()}
        prompt = ("This is a game script in story order. Translate into Peninsular Spanish (Spain).\n\n"
                  + guia + _bloque_contexto(antes, despues)
                  + "Translate each VALUE of the JSON object below. Return ONLY a JSON object with exactly the "
                    "same keys and the translated values. Keep every [T0], [T1]... placeholder exactly once. "
                    "Translate every entry completely and faithfully: never skip, merge, shorten or censor one.\n\n"
                  + json.dumps(items, ensure_ascii=False))
        # tope de tokens segun lo que se pide traducir (un modelo que se atasca repitiendo ya no gasta 4096 tokens y el timeout)
        chars = sum(len(v) for v in items.values())
        tope = min(4096, int(chars * (3 if any(CJK_RE.search(v) for v in items.values()) else 1.5)) + 200 + 12 * len(items))
        crudo = self._llamar(prompt, True, self.timeout_lote, temperatura, modelo, tope_tokens=tope)
        for intento in (crudo, (re.search(r"\{.*\}", crudo, re.S) or [""])[0] if crudo else ""):
            try:
                res = json.loads(intento)
                if isinstance(res, dict):
                    return {str(k): v for k, v in res.items()}
            except Exception:
                continue
        return {}

    def revisar(self, origen: str, borrador: str, antes: list[str], despues: list[str], guia: str = "") -> str:
        prompt = ("You are a meticulous proofreader of Peninsular Spanish (Spain) game translations.\n\n" + guia
                  + _bloque_contexto(antes, despues)
                  + (("ORIGINAL: " + origen + "\nDRAFT TRANSLATION: " + borrador + "\n\n") if origen else
                     ("The original text is NOT available: judge the Spanish on its own, using the story lines for context.\n"
                      "SPANISH TEXT TO PROOFREAD: " + borrador + "\n\n"))
                  + "Correct ONLY real errors in the draft: verb tense or aspect that does not match the original, "
                  "wrong gender or number agreement, wrong or duplicated pronouns, missing or repeated words, "
                  "ungrammatical or unnatural wording, meaning mistakes, Latin American wording, names or honorifics "
                  "that were translated. Never soften or censor: keep every vulgar, sexual or violent nuance at the "
                  "same strength as the original. Keep every [T0], [T1]... placeholder exactly once. "
                  "If the draft is already correct, return it unchanged. Output ONLY the final Spanish text.")
        m = self.revisor or (self.respaldo if self.fase == "respaldo" and self.respaldo else
                             self.modelo_para(idioma_de([origen or borrador])))
        if es_translategemma(m):  # un traductor puro no sabe revisar: lo hace el modelo general
            m = self.respaldo or self.modelo
        return self._llamar(prompt, False, self.timeout_una, 0.1, m, tope_tokens=self._tope(borrador))

    def una(self, texto: str, temperatura: float, antes: list[str], despues: list[str], linea: str = "",
            guia: str = "", modelo: str | None = None) -> str:
        prompt = ("Game script. Translate into Peninsular Spanish (Spain).\n\n" + guia
                  + _bloque_contexto(antes, despues)
                  + (f"FULL LINE (context): {linea}\n\n" if linea and linea != texto else "")
                  + "Translate ONLY this text and output ONLY its Spanish translation "
                    "(keep [T0], [T1]... placeholders exactly once each):\n" + texto)
        modelo = modelo or self.modelo_item(texto)
        if es_translategemma(modelo):
            return self._tg(texto, idioma_de([texto]), temperatura, modelo)
        return self._llamar(prompt, False, self.timeout_una, temperatura, modelo, tope_tokens=self._tope(texto))


def categoria_de(t: str) -> str:
    """Clasifica un motivo de rechazo o un problema detectado en una categoria corta (para las estadisticas)."""
    t = t or ""
    if t.startswith("possible censorship"):
        return "suavizado"
    if t == "rechazo del modelo":
        return "rechazo"
    if t.startswith("Latin American"):
        return "latam"
    if t.startswith("slang or stock"):
        return "forzado"
    if t.startswith("keep the honorific"):
        return "honorifico"
    if t.startswith("numbers changed"):
        return "numeros"
    if t.startswith("a proper name") or t == "falta nombre protegido":
        return "nombre"
    if t.startswith("marcadores") or t == "etiqueta inventada":
        return "marcadores"
    if t in ("salida en ingles", "caracteres asiaticos sin traducir", "igual al original", "tartamudeo en ingles",
             "linea a medio traducir"):
        return "sin_traducir"
    if t in ("vacia", "sin respuesta"):
        return "vacia"
    return "otro"


# ============================================================================ donde vive la memoria de cada juego
_VER_TOKEN = r"(?:v(?:er(?:s(?:ion|ión))?)?\.?\s*\d+(?:\.\d+)*[a-z]?|\d+(?:\.\d+)+[a-z]?)"
VERSION_NOMBRE_RE = re.compile(r"[\s_\-]*[\(\[]?\s*(?<![A-Za-z0-9])(" + _VER_TOKEN + r")\s*[\)\]]?\s*$", re.I)


def separar_version(nombre: str) -> tuple[str, str]:
    """'Mi juego v1.2' -> ('Mi juego', '1.2'). Solo cuenta una version al final del nombre (v1.2, ver 1.2,
    (1.2.3b), v12...). Un numero suelto ('Game 2') puede ser una secuela y no se toca."""
    m = VERSION_NOMBRE_RE.search(nombre)
    if not m:
        return nombre, ""
    base = nombre[: m.start()].strip()
    if not base:
        return nombre, ""
    return base, re.sub(r"^v(?:er(?:s(?:ion|ión))?)?\.?\s*", "", m.group(1), flags=re.I)


def _sin_huella(nombre: str) -> str:
    return re.sub(r"-[0-9a-f]{8}$", "", nombre)


def carpeta_memoria_juego(memoria: Path, base: Path) -> Path:
    """<memoria>/juegos/<nombre del juego>. La version que lleve la carpeta del juego en el nombre ('X v1.3') no cuenta:
    'X v1.2' y 'X v1.3' comparten memoria ('X'), asi no hay que renombrar nada al actualizar. Las carpetas de memoria que
    ya existian con el nombre exacto se siguen usando."""
    real = base.resolve()
    nombre = real.name or "juego"
    pelado = separar_version(nombre)[0]
    if pelado == nombre:
        return _carpeta_memoria_por_nombre(memoria, base, nombre)
    juegos = memoria / JUEGOS_DIR
    try:
        existentes = [d for d in juegos.iterdir() if d.is_dir()]
    except OSError:
        existentes = []
    if any(_sin_huella(d.name) == nombre for d in existentes):   # memoria creada antes con este nombre exacto
        return _carpeta_memoria_por_nombre(memoria, base, nombre)
    if (juegos / pelado).is_dir():
        return juegos / pelado
    hermanas = [d for d in existentes if d.name != pelado and separar_version(_sin_huella(d.name))[0] == pelado]
    if hermanas:   # memoria de otra version del mismo juego (p. ej. 'X v1.2'): se hereda la mas reciente
        return max(hermanas, key=lambda d: d.stat().st_mtime)
    return juegos / pelado


def _carpeta_memoria_por_nombre(memoria: Path, base: Path, nombre: str) -> Path:
    """Si OTRO juego que sigue en su sitio ya usa ese nombre, se anade un sufijo.
    Si el juego se ha movido de sitio (la ruta anotada ya no existe) conserva su memoria."""
    real = base.resolve()
    comun = memoria / JUEGOS_DIR / nombre
    huella = hashlib.sha1(os.path.normcase(str(real)).encode("utf-8", "surrogatepass")).hexdigest()[:8]
    propia = memoria / JUEGOS_DIR / f"{nombre}-{huella}"
    if propia.is_dir():
        return propia
    try:
        otro = (comun / ORIGEN_TXT).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        otro = ""
    if not otro or os.path.normcase(otro) == os.path.normcase(str(real)) or not Path(otro).is_dir():
        return comun
    return propia


def carpeta_usuario(base: Path, args) -> Path | None:
    """Carpeta de memoria de este juego fuera de el, si toca usarla: con --memoria-fuera, o si ya se saco antes y dentro
    no queda memoria. None = la memoria esta dentro del juego (lo normal).
    Tambien se leen de ella tus glosario.txt, personajes.txt, proteger.txt y contexto.txt de este juego."""
    if not getattr(args, "memoria", ""):
        return None
    destino = carpeta_memoria_juego(Path(args.memoria), base)
    if not getattr(args, "memoria_fuera", False):
        return destino if _hay_memoria_fuera(destino) and not _hay_memoria_en_juego(base) else None
    memoria, juego = Path(args.memoria).resolve(), base.resolve()
    if memoria == juego or juego in memoria.parents:  # dentro del juego, sus .json acabarian "traducidos"
        sys.exit(f"--memoria no puede estar dentro de la carpeta del juego: {memoria}\n"
                 "Elige una carpeta fuera, o quita --memoria-fuera.")
    return destino


def _hay_memoria_en_juego(base: Path) -> bool:
    return (base / CACHE_NAME).is_file() or any((base / MEM_DIR / n).is_file() for n in JSON_JUEGO)


def _hay_memoria_fuera(carpeta: Path) -> bool:
    return any((carpeta / n).is_file() for n in (CACHE_FUERA, *JSON_JUEGO))


def _restos_en_juego(base: Path) -> list[tuple[Path, str]]:
    """(archivo dentro del juego, nombre que tendra fuera) de todo lo que es memoria."""
    res: list[tuple[Path, str]] = []
    if (base / MEM_DIR).is_dir():
        res += [(p, p.name) for p in sorted((base / MEM_DIR).iterdir()) if p.is_file() and not p.name.endswith(".tmp")]
    if (base / CACHE_NAME).is_file():
        res.append((base / CACHE_NAME, CACHE_FUERA))
    for nombre, cabecera in INFORMES_PROPIOS.items():  # solo si de verdad los escribio esta herramienta
        try:
            with (base / nombre).open("rb") as f:
                if f.read(len(cabecera)) == cabecera.encode("utf-8"):
                    res.append((base / nombre, nombre))
        except OSError:
            pass
    return res


def _manda_la_de_fuera(base: Path, destino: Path) -> bool:
    """True si fuera hay memoria que NO es una simple copia de la de dentro (es mas nueva o de otra procedencia).
    Si todo lo de fuera es identico a lo de dentro, es una copia que se corto a medias y se puede terminar."""
    for nombre in (CACHE_FUERA, *JSON_JUEGO):
        if (destino / nombre).is_file():
            dentro = base / CACHE_NAME if nombre == CACHE_FUERA else base / MEM_DIR / nombre
            try:
                if (destino / nombre).read_bytes() != dentro.read_bytes():
                    return True
            except OSError:
                return True
    return False


def migrar_memoria(base: Path, destino: Path) -> None:
    """Saca del juego la memoria que hubiera: copia todo, comprueba las copias y solo entonces borra los originales."""
    restos = _restos_en_juego(base)
    if not restos:
        return
    if _hay_memoria_en_juego(base) and _manda_la_de_fuera(base, destino):
        print(f"  AVISO: hay memoria dentro del juego Y en {destino}.\n"
              "  Se usa la de fuera; la del juego no se toca ni se mezcla.")
        return
    copiados: list[Path] = []
    listos: list[Path] = []
    try:
        destino.mkdir(parents=True, exist_ok=True)
        for origen, nombre in restos:
            copia, datos = destino / nombre, origen.read_bytes()
            if not copia.exists():
                copiados.append(copia)
                escritura_atomica(copia, datos)
                if copia.read_bytes() != datos:
                    raise OSError(f"la copia de {origen.name} no coincide con el original")
            if copia.read_bytes() == datos:  # si ya habia otro distinto con ese nombre, el del juego se queda
                listos.append(origen)
    except OSError as e:
        for copia in copiados:
            try:
                copia.unlink()
            except OSError:
                pass
        sys.exit(f"No se ha podido sacar la memoria del juego a {destino}: {e}\n"
                 "No se ha borrado nada del juego. Arregla el problema o quita --memoria-fuera.")
    quedan = []
    for origen in listos:
        try:
            origen.unlink()
        except OSError:
            quedan.append(origen.name)
    try:
        (base / MEM_DIR).rmdir()  # solo si ha quedado vacia
    except OSError:
        pass
    if listos:
        print(f"  Memoria sacada del juego: {len(listos)} archivos pasados a {destino}")
    if quedan:
        print(f"  AVISO: copiados, pero no se han podido borrar del juego: {', '.join(quedan)}")


def preparar_memoria(base: Path, args, escribe: bool) -> Path | None:
    """Donde estan los datos de memoria de este juego (None = dentro del juego).
    escribe=False (--dry-run, exportar): no mueve ni crea nada; si aun no se ha migrado, lee la de dentro."""
    destino = carpeta_usuario(base, args)
    if destino is None:
        if escribe and args.memoria and _hay_memoria_fuera(carpeta_memoria_juego(Path(args.memoria), base)):
            print(f"  AVISO: hay memoria de este juego dentro de el y tambien en "
                  f"{carpeta_memoria_juego(Path(args.memoria), base)}. Se usa la de dentro (--memoria-fuera usa la otra).")
        return None
    if not escribe:
        return None if _hay_memoria_en_juego(base) and not _manda_la_de_fuera(base, destino) else destino
    migrar_memoria(base, destino)
    try:
        destino.mkdir(parents=True, exist_ok=True)
        escritura_atomica(destino / ORIGEN_TXT, (str(base.resolve()) + "\n").encode("utf-8"))
    except OSError as e:
        sys.exit(f"No se puede escribir en la carpeta de memoria {destino}: {e}")
    return destino


class Memoria:
    """Lo que la herramienta recuerda entre ejecuciones.
    Global (~/.traductor_omnibus): glosario comun, claves JSON aprendidas, ajustes por modelo.
    Por juego (<juego>/.omnibus_memoria, o <memoria>/juegos/<juego> con --memoria-fuera): tus correcciones, ejemplos
    aprobados, registro de lo escrito y la cache de traducciones."""

    def __init__(self, glob_dir: Path | None, base: Path, aprender: bool, escribe: bool, carpeta: Path | None = None,
                 usuario: Path | None = None):
        self.g, self.j = glob_dir, carpeta or base / MEM_DIR
        self.cache_path = carpeta / CACHE_FUERA if carpeta else base / CACHE_NAME
        self.informes = carpeta or base  # aprendizaje.txt y las sugerencias
        de_juego = [base] + ([usuario] if usuario else [])  # la carpeta de memoria manda sobre la del juego
        self.activa, self.escribe = aprender, aprender and escribe
        self.reg: dict = self._leer(self.j / "escrito.json", {})
        self.propias: dict = self._leer(self.j / "correcciones.json", {})
        self.ejemplos: list = self._leer(self.j / "ejemplos.json", [])
        self.estilo: dict = self._leer(self.j / "estilo.json", {})
        # lo aprendido de sus propios fallos vale para todos los juegos: memoria global si existe
        self._p_auto = (glob_dir or self.j) / "autoejemplos.json"
        self.auto_ejemplos: list = self._leer(self._p_auto, [])
        self.rep: set[str] = set(self._leer(self.j / "repasadas.json", []))
        self.perfil_juego: list = self._leer(self.j / "perfil_json.json", [])
        self.claves_glob: dict = self._leer(glob_dir / "claves_json.json", {}) if glob_dir else {}
        self.ajustes: dict = self._leer(glob_dir / "ajustes.json", {}) if glob_dir else {}
        self.no_traducir: set[str] = set(self._leer(glob_dir / "no_traducir.json", [])) if glob_dir else set()
        self.dificiles: dict = self._leer(self.j / "dificiles.json", {})
        self.glos: dict[str, tuple[str, str]] = {}
        self._re: dict[str, re.Pattern] = {}
        self.pers: dict[str, str] = {}   # tus datos (personajes.txt)
        self.auto: dict[str, str] = {}   # deducidos del texto
        self._pers_re: re.Pattern | None = None
        self.nombres: set[str] = set()   # nombres propios detectados (se conservan tal cual)
        self._nom_re: re.Pattern | None = None
        for gp in ([glob_dir / PERSONAJES] if glob_dir else []) + [c / PERSONAJES for c in de_juego]:
            try:
                txt = gp.read_text(encoding="utf-8-sig")
            except OSError:
                continue
            for ln in txt.splitlines():
                ln = ln.split("#")[0].strip()
                if "=" not in ln:
                    continue
                nom, g = (x.strip() for x in ln.split("=", 1))
                gg = GENEROS.get(g.lower().split()[0]) if g else None
                if nom and gg:
                    self.pers[nom] = gg
        self._recompilar()
        for gp in ([glob_dir / GLOSARIO] if glob_dir else []) + [c / GLOSARIO for c in de_juego]:
            try:
                txt = gp.read_text(encoding="utf-8-sig")
            except OSError:
                continue
            for ln in txt.splitlines():
                ln = ln.split("  #")[0].strip()
                if not ln or ln.startswith("#") or "=" not in ln:
                    continue
                o, t = (x.strip() for x in ln.split("=", 1))
                if o and t:
                    self.glos[o.lower()] = (o, t)
                    self._re[o.lower()] = re.compile(
                        re.escape(o) if CJK_RE.search(o) else r"(?<!\w)" + re.escape(o) + r"(?!\w)", re.I)
        self._rehacer_protegidos()

    def _recompilar(self) -> None:
        nombres = sorted({**self.auto, **self.pers}, key=len, reverse=True)
        self._pers_re = re.compile(r"(?<!\w)(" + "|".join(re.escape(n) for n in nombres) + r")(?!\w)") if nombres else None
        self._rehacer_protegidos()

    def set_nombres(self, nombres: set[str]) -> None:
        self.nombres = set(nombres)
        ordenados = sorted(self.nombres, key=len, reverse=True)
        self._nom_re = re.compile(r"(?<![\w-])(" + "|".join(re.escape(n) for n in ordenados) + r")(?![\w-])(?![\'\u2019](?!s\b)[A-Za-z])") if ordenados else None
        self._rehacer_protegidos()

    def _rehacer_protegidos(self) -> None:
        """Conjunto de textos que son SOLO un nombre propio: no se mandan al modelo (no hay nada que traducir)."""
        self._puros = (set(PROTEGIDOS) | self.nombres | set(self.pers) | set(self.auto)
                       | {o for o, t in self.glos.values() if o == t} | self.no_traducir)

    def es_nombre_puro(self, texto: str) -> bool:
        """True si el texto es solo un nombre protegido/conocido (con o sin honorifico y puntuacion)."""
        t = texto.strip().strip(" .,!?…:;'\"“”«»¿¡~♪♥")
        if not t:
            return False
        base = re.sub(r"-(?:san|kun|chan|sama|senpai|sensei|dono|hime|tan)$", "", t, flags=re.I)
        return t in self._puros or base in self._puros

    def nombres_en(self, texto: str) -> list[str]:
        return list(dict.fromkeys(m.group(1) for m in self._nom_re.finditer(texto))) if self._nom_re else []

    def nombres_perdidos(self, origen: str, traduccion: str) -> list[str]:
        return [n for n in self.nombres_en(origen) if n not in traduccion]

    def set_auto(self, d: dict[str, str]) -> None:
        self.auto = d
        self._recompilar()

    def genero(self, nombre: str) -> str:
        return self.pers.get(nombre) or self.auto.get(nombre, "")

    def desc_hablante(self, h: str) -> str:
        if not h:
            return ""
        if h == "Nar":
            return "Narrator"
        g = self.genero(h)
        return f"{h} ({g})" if g else h

    def personajes_guia(self, textos: list[str], hablantes: list[str] | None = None) -> str:
        vistos: dict[str, None] = {}
        if self._pers_re:
            for m in self._pers_re.finditer("\n".join(textos)):
                vistos.setdefault(m.group(1), None)
        for h in hablantes or ():
            if h and self.genero(h):
                vistos.setdefault(h, None)
        g = ""
        if vistos:
            g += ("CHARACTERS (grammatical gender: adjectives, participles, articles and pronouns in Spanish MUST agree):\n"
                  + "\n".join(f"- {n} = {self.genero(n)}" for n in list(vistos)[:14]) + "\n\n")
        hab = [(i, self.desc_hablante(h)) for i, h in enumerate(hablantes or ()) if h]
        if hab:
            g += ("SPEAKER of each line to translate (first-person words like 'I am tired' must agree with the speaker):\n"
                  + "\n".join(f"- {i} = {d}" for i, d in hab) + "\n\n")
        return g

    def _leer(self, path: Path, defecto):
        if not self.activa:
            return type(defecto)()
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            return d if isinstance(d, type(defecto)) else type(defecto)()
        except (OSError, ValueError):
            return type(defecto)()

    def _escribir(self, path: Path, obj) -> None:
        if not self.escribe:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            escritura_atomica(path, json.dumps(obj, ensure_ascii=False).encode("utf-8"))
        except OSError:
            pass  # la memoria es un extra: nunca debe romper una traduccion

    def guardar(self) -> None:
        self._escribir(self.j / "escrito.json", self.reg)
        self._escribir(self.j / "correcciones.json", self.propias)
        self._escribir(self.j / "ejemplos.json", self.ejemplos[-300:])
        self._escribir(self.j / "estilo.json", self.estilo)
        self._escribir(self._p_auto, self.auto_ejemplos[-200:])
        self._escribir(self.j / "repasadas.json", sorted(self.rep))
        self._escribir(self.j / "perfil_json.json", self.perfil_juego)
        self._escribir(self.j / "dificiles.json", dict(list(self.dificiles.items())[-2000:]))
        if self.g:
            self._escribir(self.g / "claves_json.json", self.claves_glob)
            self._escribir(self.g / "ajustes.json", self.ajustes)
            self._escribir(self.g / "no_traducir.json", sorted(self.no_traducir))

    # ---- glosario
    def glos_en(self, texto: str) -> list[tuple[str, str]]:
        if not self._re:
            return []
        bajo = texto.lower()
        # 'k in bajo' descarta de golpe, a velocidad de C, las entradas que ni siquiera aparecen como subcadena: con un
        # glosario grande evita lanzar miles de expresiones regulares por cada linea
        return [self.glos[k] for k, r in self._re.items() if k in bajo and r.search(texto)]

    def glos_viola(self, origen: str, traduccion: str) -> list[tuple[str, str]]:
        low = traduccion.lower()
        return [(o, t) for o, t in self.glos_en(origen) if t.lower() not in low]

    # ---- ejemplos aprobados y estilo
    def anadir_ejemplo(self, o: str, c: str) -> None:
        if len(o) <= 200 and len(c) <= 240 and not FMT_GEN.re.search(o) and [o, c] not in self.ejemplos:
            self.ejemplos = [e for e in self.ejemplos if e[0] != o] + [[o, c]]

    def aprender_estilo(self, viejo: str, nuevo: str) -> None:
        a = re.findall(r"[a-záéíóúüñ]+", viejo.lower())
        b = re.findall(r"[a-záéíóúüñ]+", nuevo.lower())
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes():
            if op == "replace" and i2 - i1 == 1 and j2 - j1 == 1 and len(a[i1]) > 2 and len(b[j1]) > 2:
                k = f"{a[i1]}|{b[j1]}"
                self.estilo[k] = self.estilo.get(k, 0) + 1

    # ---- aprendizaje propio: lo que la herramienta aprende de los fallos que detecta y corrige SOLA
    def _fallos(self) -> dict:
        return self.ajustes.setdefault("fallos_modelo", {})

    def contar_linea(self, modelo: str, explicito: bool, categorias: list[str]) -> None:
        """Anota como le ha ido a un modelo en una linea (primer intento): sirve para conocer sus debilidades."""
        if not self.activa:
            return
        e = self._fallos().setdefault(modelo, {"lineas": 0, "expl": 0, "expl_mal": 0, "cat": {}})
        e["lineas"] += 1
        if explicito:
            e["expl"] += 1
            if any(c in ("rechazo", "suavizado") for c in categorias):
                e["expl_mal"] += 1
        for c in categorias:
            e["cat"][c] = e["cat"].get(c, 0) + 1

    def modelo_censura(self, modelo: str) -> bool:
        """True si este modelo se ha negado o ha suavizado la mayoria de las lineas explicitas que ha visto."""
        e = self._fallos().get(modelo)
        return bool(e and e["expl"] >= 4 and e["expl_mal"] / e["expl"] >= 0.5)

    def aprender_de_fallo(self, modelo: str, src: str, malo: str, bueno: str, ps0: list[str], ps1: list[str]) -> None:
        """Una linea salio mal y un reintento la arreglo: se guarda la leccion (palabras y ejemplo corregido)."""
        if not self.activa:
            return
        arreglados = {categoria_de(p) for p in ps0} - {categoria_de(p) for p in ps1}
        if arreglados & {"latam", "forzado"}:
            def marcada(w: str) -> bool:
                return bool(LATAM_RE.fullmatch(w) or FORZADO_RE.fullmatch(w) or VOSEO_RE.fullmatch(w))
            a = re.findall(r"[a-záéíóúüñ]+", malo.lower())
            b = re.findall(r"[a-záéíóúüñ]+", bueno.lower())
            est = self.ajustes.setdefault("auto_estilo", {})
            for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes():
                if op == "replace" and i2 - i1 == 1 and j2 - j1 == 1 and marcada(a[i1]) and not marcada(b[j1]):
                    k = f"{a[i1]}|{b[j1]}"
                    est[k] = est.get(k, 0) + 1
            if len(est) > 120:
                for k, _ in sorted(est.items(), key=lambda x: x[1])[: len(est) - 120]:
                    del est[k]
        if (arreglados & {"suavizado", "rechazo", "honorifico", "nombre"} and len(src) <= 200 and len(bueno) <= 240
                and not FMT_GEN.re.search(src)):
            self.auto_ejemplos = [e for e in self.auto_ejemplos if e[0] != src] + [[src, bueno]]
            self.auto_ejemplos = self.auto_ejemplos[-200:]

    def _autoejemplos_para(self, textos: list[str], n: int = 2) -> list[list[str]]:
        if not self.auto_ejemplos:
            return []
        junto = " ".join(textos)
        disparos = {m.group(0).lower() for a, _ in EXPLICITO_RE for m in [a.search(junto)] if m}
        pal = set(re.findall(r"[a-z']{3,}", junto.lower()))
        pun = []
        for e in self.auto_ejemplos:
            bajo = e[0].lower()
            sc = len(pal & set(re.findall(r"[a-z']{3,}", bajo))) + (5 if any(d in bajo for d in disparos) else 0)
            if sc >= 3:
                pun.append((sc, e))
        return [e for _, e in sorted(pun, key=lambda x: -x[0])[:n]]

    def _ejemplos_para(self, textos: list[str], n: int = 3) -> list[list[str]]:
        if not self.ejemplos:
            return []
        pal = set(re.findall(r"[a-z']{3,}", " ".join(textos).lower()))
        pun = sorted(((len(pal & set(re.findall(r"[a-z']{3,}", e[0].lower()))), e) for e in self.ejemplos),
                     key=lambda x: -x[0])
        res = [e for sc, e in pun if sc > 0][:n]
        for e in reversed(self.ejemplos):
            if len(res) >= 2:
                break
            if e not in res:
                res.append(e)
        return res

    def guia(self, textos: list[str]) -> str:
        g = ""
        ent = self.glos_en("\n".join(textos))[:25]
        if ent:
            g += "GLOSSARY (mandatory: always translate these terms exactly like this):\n" + \
                 "\n".join(f"- {o} => {t}" for o, t in ent) + "\n\n"
        g += guia_adulta(textos, {o.lower() for o, _ in ent})
        nom = self.nombres_en("\n".join(textos))[:20]
        if nom:
            g += ("NAMES in these lines (keep EXACTLY as written, never translate or alter them; "
                  "do not guess their gender from the spelling): " + ", ".join(nom) + "\n\n")
        ej = self._ejemplos_para(textos)
        if ej:
            g += "HUMAN-APPROVED TRANSLATIONS (match their terminology and style):\n" + \
                 "\n".join(f"- EN: {o[:160]}\n  ES: {c[:200]}" for o, c in ej) + "\n\n"
        pref = sorted(((n, k) for k, n in self.estilo.items() if n >= 3), reverse=True)[:6]
        if pref:
            g += "STYLE PREFERENCES of the human editor:\n" + \
                 "\n".join(f"- use '{k.split('|')[1]}' instead of '{k.split('|')[0]}' when it fits" for _, k in pref) + "\n\n"
        # lo que la herramienta ha aprendido SOLA de sus propios fallos anteriores
        humanas = {k for _, k in pref}
        propias = [(n, k) for k, n in self.ajustes.get("auto_estilo", {}).items() if n >= 2 and k not in humanas]
        propias = sorted(propias, reverse=True)[:5]
        if propias:
            g += ("LESSONS FROM PAST MISTAKES (earlier translations had these errors; do not repeat them):\n"
                  + "\n".join(f"- write '{k.split('|')[1]}', never '{k.split('|')[0]}'" for _, k in propias) + "\n\n")
        ae = self._autoejemplos_para(textos)
        if ae:
            g += ("CORRECTED EXAMPLES (earlier attempts at similar lines were too soft or wrong; this is the right wording "
                  "and strength):\n" + "\n".join(f"- EN: {o[:160]}\n  ES: {c[:200]}" for o, c in ae) + "\n\n")
        return g

    # ---- registro de lo escrito (para detectar tus correcciones)
    def registrar(self, rel: str, handler: str, originales: list[str], nuevos: list[str], escrito: bytes = b"") -> None:
        if not self.activa:
            return
        ent = self.reg.get(rel)
        if not ent or ent.get("n") != len(originales) or ent.get("h") != handler:
            ent = {"h": handler, "n": len(originales), "e": {}}
        for i, (o, n) in enumerate(zip(originales, nuevos)):
            if o != n:
                ent["e"][str(i)] = [o, n]
        ent["s"] = hashlib.sha1(escrito).hexdigest()   # lo ultimo que escribio la herramienta en ese archivo
        self.reg[rel] = ent


_EN_CORTAS_OK = {"my", "we", "it", "is", "the", "go", "to", "do", "if", "of", "or", "be", "by", "up", "in", "on", "at", "so", "hi"}
_MAYUS_PEGADA_RE = re.compile(r"(?<![\w\\])(?:[A-Z][A-Z\u00c1\u00c9\u00cd\u00d3\u00da][a-z\u00e1\u00e9\u00ed\u00f3\u00fa\u00f1]+"
                              r"|[A-Za-z]*(?:[a-z\u00e1\u00e9\u00ed\u00f3\u00fa\u00f1]|[A-Za-z]')[A-Z\u00c1\u00c9\u00cd\u00d3\u00da]\w*)(?![\w])")
_ROMANO_PREV_RE = re.compile(r"(?:cap[ií]tulo|parte|acto|tomo|volumen|libro|fase|nivel|vol\.?|ch\.?)\s+$", re.I)


_PALABRAS_TITULO = {"the", "of", "and", "in", "on", "at", "to", "for"}


# 'To-Do', 'Check-In': nombre compuesto copiado del original. 'IT' en mayusculas es la sigla; las demas mayusculas ('NOT') son enfasis
_COPIABLE_RE = re.compile(r"(?<![\w-])(?:[A-Z][A-Za-z]+(?:-[A-Z][A-Za-z]+)+|IT)(?![\w-])")


def sin_nombres(k: str, v: str) -> tuple[str, str]:
    """Quita de los dos textos los nombres protegidos y los compuestos que se conservan a proposito."""
    copiados = {n for n in _COPIABLE_RE.findall(k) if n in v} | {p for p in PROTEGIDOS if p in k and p in v}
    if not copiados or k.strip() in copiados or (k.isupper() and copiados == {"IT"}):
        return k, v
    rx = re.compile(r"(?<![\w-])(?:" + "|".join(map(re.escape, sorted(copiados, key=len, reverse=True))) + r")(?![\w-])")
    return rx.sub(" ", k), rx.sub(" ", v)


def mezcla_ingles_en_castellano(k: str, v: str) -> bool:
    """Traduccion a medias: palabras inglesas COPIADAS del original entre castellano ('Recuerdo that bastante bien',
    'I No tenia ni idea', 'My pobre...'). Pasaba cuando una etiqueta (\\ithat\\i) tragaba la palabra y el modelo no la veia."""
    if k.strip() == v.strip():
        return False
    limpio = re.sub(r"\\[A-Za-z]", " ", v)
    orig_cs = set(re.findall(r"[A-Za-z\u00c0-\u00ff']+", re.sub(r"\\[A-Za-z]", " ", k)))
    # una mayuscula suelta pegada al principio/final/medio de una palabra que NO esta asi en el original: la letra
    # que una etiqueta se trago ('THablame', 'SAlgo', 'DArling', 'GoT', 'ThankS')
    if any(not any(m.group(0) in w for w in orig_cs) for m in _MAYUS_PEGADA_RE.finditer(limpio)):
        return True
    orig = {w.lower() for w in re.findall(r"[A-Za-z\u00c0-\u00ff']+", re.sub(r"\\[A-Za-z]", " ", k))}
    sal = re.findall(r"[A-Za-z\u00c0-\u00ff']+", limpio)
    # castellano = alguna palabra que no estaba en el original ni es inglesa (la traduccion ha puesto algo suyo)
    if not any(len(w) >= 2 and w.lower() not in orig and w.lower() not in EN_WORDS for w in sal):
        return False   # no hay castellano: eso ya lo juzgan otras reglas
    nombre = [w[0].isupper() and w in orig_cs for w in sal]   # palabras con mayuscula copiadas: candidatas a titulo
    for i, w in enumerate(sal):
        lw = w.lower()
        if lw in _PALABRAS_TITULO and (nombre[i + 1:i + 2] == [True] or (i and nombre[i - 1] and any(nombre[i + 1:i + 3]))):
            continue   # 'Bienvenido a The Last Kingdom', 'Lord of the Rings': titulo que se conserva, no una linea a medias
        if lw in orig and lw in EN_WORDS and lw not in ES_WORDS and (len(lw) >= 3 or lw in _EN_CORTAS_OK):
            return True
    # 'I' suelta al principio (yo en ingles) delante de castellano; se respetan los numerales romanos ('Capitulo I')
    m = re.match(r"\s*(?:[¿¡\"'(]\s*)*I(?![\w'-])\s+\S", limpio)
    return bool(m and "i" in orig and not _ROMANO_PREV_RE.search(limpio[:m.start()]))


def trozo_copiado(k: str, v: str) -> bool:
    """La linea se ha traducido solo en parte: un trozo entero entre etiquetas sale igual que en el original ("Espera, {x}! No te
    {/i} leave yet."). Cuentan los trozos de dos palabras o mas con alguna en minuscula: los nombres (Elena Smith) se respetan."""
    if _sin_apertura(k) == _sin_apertura(v):
        return False
    def trozos(x: str) -> list[str]:
        return [" ".join(_sin_apertura(p).split()).lower() for q in FMT_MARK.split.split(x)[::2] for p in FMT_GEN.split.split(q)[::2]]
    hechos = set(trozos(v))
    for q in FMT_MARK.split.split(k)[::2]:
        for core in FMT_GEN.split.split(q)[::2]:
            core = " ".join(core.split())
            if (core.lower() in hechos and len(core.split()) >= 2 and re.search(r"(?<![^\W\d_])[a-z]{3,}", core)
                    and necesita_traduccion(core, FMT_GEN) and not idioma_latino(core)):
                return True
    return False


def linea_a_medias(k: str, v: str) -> bool:
    """El mismo criterio al aceptar una traduccion y al revisar la cache: lo que se guarda hoy no se descarta manana."""
    return trozo_copiado(k, v) or mezcla_ingles_en_castellano(*sin_nombres(k, v))


def cache_sospechosa(k: str, v: str) -> bool:
    """True si una entrada de la cache (original -> traduccion) no pasaria las validaciones actuales."""
    if not isinstance(k, str) or not isinstance(v, str):
        return False
    if CJK_RE.search(v) and not CJK_RE.search(k):
        return True
    if es_rechazo(k, v):
        return True
    if _sin_apertura(k) == _sin_apertura(v):
        if necesita_traduccion(k, FMT_GEN) and ingles_evidente(FMT_GEN.sin(k).strip()):
            return True
        if k.strip() == v.strip():
            return False
    if ESTUT_ORIG_RE.match(k.strip()):
        m = ESTUT_SAL_RE.match(v.strip())
        if m and (m.group(2).lower() in EN_WORDS or m.group(2).lower() in ESTUT_EN):
            return True
    if linea_a_medias(k, v):
        return True
    if CONF["estricto"] and problemas_graves(k, v):
        return True
    return bool(re.search(r"\b(?:[Oo]kay|[Yy]eah)\b", v))


def _coste_pareja(o: str, t: str) -> float:
    """Lo mal que casan un original y una traduccion por su forma: longitud, signos, nombres, cifras y raices parecidas."""
    def raices(x: str) -> set[str]:
        return {w[:4].lower() for w in re.findall(r"[^\W\d_]{4,}", x)}

    largo = len(o) + 1.2 * len(CJK_RE.findall(o))   # el japones y el chino dicen lo mismo con menos letras
    c = min(1.5, 1.6 * abs(math.log((largo + 8) / (len(t) + 8) * 1.04)))
    c += 0.6 * (("?" in o or "\uff1f" in o) != ("?" in t)) + 0.35 * (("!" in o or "\uff01" in o) != ("!" in t))
    c += 0.4 * (("..." in o or "\u2026" in o) != ("..." in t or "\u2026" in t))
    no = set(re.findall(r"(?<=[a-z,'] )[A-Z][a-z]{2,}|\d+", o))
    nt = set(re.findall(r"\b[A-Z][a-z]{2,}\b|\d+", t))
    return c - 0.9 * min(2, len(no & nt)) + 0.4 * min(2, len(no - nt)) - 0.35 * min(3, len(raices(o) & raices(t)))


# Lo que cuesta suponer un desfase. En un lote es menor: una falsa alarma solo gasta unos segundos.
CAMBIO_LOTE, CAMBIO_CACHE = 0.7, 2.2


def desplazadas(origs: list[str], trads: list[str], cambio: float = CAMBIO_CACHE) -> list[int]:
    """Posiciones cuya traduccion es en realidad la de la linea siguiente o la anterior. El modelo se salta a veces una entrada
    del lote y todas las que siguen quedan corridas: cada una es buen castellano, y ninguna otra comprobacion lo nota.
    Busca el desfase (0, +1 o -1) que mejor explica cada tramo."""
    n, desfases = len(origs), (0, 1, -1)
    coste = {e: (0.0 if e == 0 else cambio) for e in desfases}
    camino: list[dict[int, int]] = []
    for i in range(n):
        previo, coste, paso = coste, {}, {}
        for e in desfases:
            q = min(desfases, key=lambda x: previo[x] + (cambio if x != e else 0))
            c = _coste_pareja(origs[i + e], trads[i]) if 0 <= i + e < n else 1.2
            paso[e], coste[e] = q, previo[q] + (cambio if q != e else 0) + c
        camino.append(paso)
    e = min(desfases, key=lambda x: coste[x])
    res = []
    for i in range(n - 1, -1, -1):
        if e:
            res.append(i)
        e = camino[i][e]
    return res[::-1]


class Ctx:
    """Estado compartido: traductor, cache persistente (texto original -> traduccion), memoria y log."""

    def __init__(self, tr: Traductor, base: Path, args, mem: Memoria):
        self.tr, self.base, self.args, self.mem = tr, base, args, mem
        self.auto_lote = not args.batch
        self.batch = args.batch or int(mem.ajustes.get("batch", {}).get(args.model, 0) or 0) or 12
        self._hist: list[float] = []
        self.cache_path = mem.cache_path
        self._ult_cache = 0.0
        self.cache: dict[str, str] = {}
        if self.cache_path.exists():
            try:
                self.cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
            except Exception:
                print("Cache ilegible, se empieza de cero.")
        # La cache de ejecuciones anteriores puede guardar como "buenas" lineas que las reglas actuales rechazan
        # (inglés devuelto tal cual, tartamudeo en inglés, chino colado, Okay/yeah): se quitan para que se rehagan.
        malas = [k for k, v in self.cache.items() if cache_sospechosa(k, v)]
        corridas = self._corridas(set(malas))
        malas += corridas
        # traduccion mala -> su ingles: el archivo ya trae la traduccion mala escrita, y sin el ingles no se podria rehacer
        self.purgadas: dict[str, str] = {self.cache[k]: k for k in malas if self.cache[k] != k}
        veces = Counter(self.cache.values())
        for k in malas:
            v = self.cache.pop(k)
            if veces[v] > 1:   # la misma frase es la traduccion de varios originales ("10 monedas" de 100 y de 10): no se
                self.purgadas.pop(v, None)   # puede saber cual era; se recupera por su posicion en la copia .bak
        if len(malas) > len(corridas):
            print(f"Cache: {len(malas) - len(corridas)} traducciones dudosas descartadas para rehacerlas.")
        if corridas:
            print(f"Cache: {len(corridas)} frases podian llevar la traduccion de la frase de al lado: se rehacen.")
        self.cache.update(mem.propias)  # tus correcciones mandan sobre cualquier traduccion automatica
        self.values = set(self.cache.values())
        self.log: list[str] = []
        self.portugues = False   # el juego esta en portugues (inferir_generos): pista para las lineas dudosas
        self.nota_rechazo = int(mem.ajustes.get("rechazos", {}).get(args.model, 0) or 0) >= 3
        self._inv: dict[str, str] | None = None
        self._por_nucleo: dict[str, str] | None = None  # texto sin espacios de los extremos -> su traduccion
        self.dudosas: dict[str, tuple[str, str]] = {}  # original -> (motivo, traduccion que no se ha guardado)
        self.perdidos: set[str] = set()  # textos vistos en esta ejecucion que ya no se piden (MAX_INTENTOS)
        self.cola: list[str] = []  # ultimas lineas del archivo anterior (contexto entre archivos)
        self.mayus: Counter = Counter()
        self.minus: Counter = Counter()
        # textos que el modelo no logra traducir: se cuentan los intentos y, pasado MAX_INTENTOS, no se vuelven a pedir
        self.intentos_path = base / ESTADO_DIR / "intentos.json"
        self.intentos: dict[str, int] = {}
        if getattr(args, "reintentar_todo", False):
            try:
                self.intentos_path.unlink()
            except Exception:
                pass
        elif self.intentos_path.exists():
            try:
                self.intentos = {k: int(v) for k, v in json.loads(self.intentos_path.read_text(encoding="utf-8")).items()}
            except Exception:
                self.intentos = {}
        self.rendidos = {k for k, n in self.intentos.items() if n >= MAX_INTENTOS}

    def _corridas(self, ya: set[str]) -> list[str]:
        """Traducciones corridas que dejo una ejecucion anterior. La cache guarda el orden en que se tradujo, que es el de la
        historia. Se rehacen con sus vecinas (los bordes del tramo no se ven bien) y una sola vez cada una. corridas.json guarda
        lo pendiente por si se corta el programa: en el archivo del juego ya esta escrita la frase equivocada."""
        self._marca_corridas = self.base / ESTADO_DIR / "corridas.json"
        try:
            d = json.loads(self._marca_corridas.read_text(encoding="utf-8"))
            self.corridas_hechas, self.rehacer = set(d["hechas"]), set(d["pendientes"]) - set(self.mem.propias)
        except Exception:
            self.corridas_hechas, self.rehacer = set(), set()
        self.corridas_vistas: set[str] = set()
        pares = [(k, v) for k, v in self.cache.items() if isinstance(v, str) and k != v and len(k) < 600]
        malas = desplazadas([k for k, _ in pares], [v for _, v in pares])
        cerca = sorted({j for i in malas for j in range(max(0, i - 2), min(len(pares), i + 3))})
        res = [k for k in (pares[j][0] for j in cerca)
               if k not in ya and k not in self.mem.propias and self._clave_texto(k) not in self.corridas_hechas]
        if res:
            self.rehacer |= set(res)
            self._guardar_corridas()
        return res

    def _guardar_corridas(self) -> None:
        if getattr(self.args, "dry_run", False):
            return
        try:
            self._marca_corridas.parent.mkdir(exist_ok=True)
            escritura_atomica(self._marca_corridas, json.dumps(
                {"hechas": sorted(self.corridas_hechas), "pendientes": sorted(self.rehacer)}, ensure_ascii=False).encode("utf-8"))
        except OSError:
            pass

    def cerrar_corridas(self) -> None:
        """Al terminar sin cortes: lo ya rehecho y escrito en sus archivos no se vuelve a mirar."""
        listas = {k for k in self.rehacer & self.corridas_vistas if k in self.cache}
        if listas:
            self.corridas_hechas |= {self._clave_texto(k) for k in listas}
            self.rehacer -= listas
            self._guardar_corridas()

    @staticmethod
    def _clave_texto(t: str) -> str:
        return hashlib.sha1(t.encode("utf-8", "surrogatepass")).hexdigest()[:16]

    def anotar_fallos(self, textos) -> None:
        """Suma un intento fallido a cada texto que sigue sin traducir tras esta pasada."""
        cambiado = False
        for t in textos:
            k = self._clave_texto(t)
            self.intentos[k] = self.intentos.get(k, 0) + 1
            cambiado = True
        if cambiado:
            try:
                self.intentos_path.parent.mkdir(exist_ok=True)
                escritura_atomica(self.intentos_path, json.dumps(self.intentos).encode("utf-8"))
            except Exception:
                pass

    def guardar_cache(self, forzar: bool = True) -> None:
        """Con forzar=False solo escribe si han pasado 20 s desde el ultimo guardado: reescribir toda la cache tras cada lote
        de pocas lineas es trabajo inutil cuando la cache crece. Al final de cada archivo y del programa se guarda siempre
        (y con Ollama caido, tambien), asi que a lo sumo se repiten unos segundos de traduccion si el equipo se apaga."""
        ahora = time.monotonic()
        if not forzar and ahora - self._ult_cache < 20:
            return
        self._ult_cache = ahora
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        escritura_atomica(self.cache_path, json.dumps(self.cache, ensure_ascii=False).encode("utf-8"))

    def inversa(self) -> dict[str, str]:
        """traduccion -> texto original, para recuperar el ingles de lo ya traducido."""
        if self._inv is None:
            self._inv = {v: k for k, v in self.cache.items() if v != k}
            for v, k in self.purgadas.items():
                self._inv.setdefault(v, k)
        return self._inv

    def alias_espacios(self, t: str) -> bool:
        """Si `t` solo se diferencia de un texto ya traducido en los espacios o saltos de linea de los extremos, reutiliza su
        traduccion y devuelve True (idea de XUnity: probar tambien la variante sin espacios antes de pedirla al modelo)."""
        nucleo = t.strip()
        if not nucleo:
            return False
        if self._por_nucleo is None:
            self._por_nucleo = {}
            for k, v in self.cache.items():
                self.anotar_nucleo(k, v)
            for k, v in self.mem.propias.items():  # tus correcciones mandan si dos variantes chocan
                if k.strip() and v.strip():
                    self._por_nucleo[k.strip()] = v.strip()
        hit = self._por_nucleo.get(nucleo)
        if hit is None:
            return False
        self.cache[t] = t[:len(t) - len(t.lstrip())] + hit + t[len(t.rstrip()):]
        self.values.add(self.cache[t])
        return True

    def anotar_nucleo(self, k: str, v: str) -> None:
        if self._por_nucleo is not None:
            nk, nv = k.strip(), v.strip()
            if nk and nv and nk != nv:
                self._por_nucleo.setdefault(nk, nv)

    def sin_traducir(self, t: str, fmt: Fmt) -> bool:
        return (t not in self.cache and t not in self.values
                and (necesita_traduccion(t, fmt) or (self.portugues and portugues_dudoso(t, fmt)))
                and not self.mem.es_nombre_puro(fmt.sin(t)))

    def rendido(self, t: str) -> bool:
        return bool(self.rendidos) and self._clave_texto(t) in self.rendidos

    def pendiente(self, t: str, fmt: Fmt) -> bool:
        return self.sin_traducir(t, fmt) and not self.rendido(t)

    def ajustar_lote(self, ok: int, total: int) -> None:
        """Lote adaptativo: si el modelo acierta casi todo a la primera sube el tamano; si falla mucho, lo baja."""
        if not self.auto_lote or total < 3:
            return
        self._hist = (self._hist + [ok / total])[-3:]
        m = sum(self._hist) / len(self._hist)
        if len(self._hist) == 3 and m >= 0.9 and self.batch < 24:
            self.batch += 2
            self._hist = []
        elif (len(self._hist) == 3 and m < 0.6 or ok / total < 0.3) and self.batch > 3:
            self.batch = max(3, self.batch - 3)
            self._hist = []

    def anotar_nombres(self, textos: list[str], fmt: Fmt) -> None:
        """Cuenta palabras con mayuscula a mitad de frase (posibles nombres propios) para sugerir glosario."""
        for t in textos:
            plano = fmt.sin(t)
            for m in re.finditer(r"[A-Za-z][A-Za-z'\u2019-]{2,}", plano):
                w = m.group(0)
                previo = plano[: m.start()].rstrip()
                if not previo:
                    continue
                if w[0].isupper() and not w.isupper() and previo[-1] not in ".!?…\"\u201c\u201d:":
                    self.mayus[w] += 1
                elif w[0].islower():
                    self.minus[w] += 1


def segmento_sin_traducir(core: str, out: str) -> bool:
    """Un trozo de linea que sigue en el idioma original o trae caracteres asiaticos que la fuente no tiene. No se usa
    motivo_invalido entero: sus limites de longitud estan pensados para lineas completas."""
    src_cjk, out_cjk = cjk_real(core), cjk_real(out)
    if out_cjk and (not src_cjk or (len(out_cjk) >= 2 and len(out_cjk) >= 0.3 * len(src_cjk))):
        return True
    if out.strip().lower() == core.strip().lower():
        # una palabra suelta igual puede ser un nombre o valer en los dos idiomas (Eileen, hotel); una frase, no
        frase = len(core.split()) >= 2 and re.search(r"(?<![^\W\d_])[a-z]{3,}", core)
        return necesita_traduccion(core, FMT_GEN) and bool(frase or ingles_evidente(core))
    return ingles_claro(out) and ingles_claro(core)


def por_segmentos(ctx: Ctx, texto: str, fmt: Fmt, antes: list[str], despues: list[str], guia: str = "") -> str | None:
    """Ultimo recurso: traduce solo los trozos de texto plano y monta la linea con sus etiquetas originales."""
    partes = fmt.split.split(texto)
    linea = fmt.sin(texto).strip()
    for j in range(0, len(partes), 2):
        core = partes[j].strip()
        if not core or not any(c.isalpha() for c in core):
            continue
        out = None
        for t in TEMPS:
            o = limpiar_salida(core, ctx.tr.una(core, t, antes, despues, linea, guia), fix=False)
            if (o and not META_RE.match(o) and not fmt.re.search(o) and not re.search(r"\[T\d+\]", o)
                    and not es_rechazo(core, o) and not protegidos_perdidos(core, o)
                    and not segmento_sin_traducir(core, o)
                    and len(o) <= (max(60, len(core) * 9) if cjk_real(core) else max(40, len(core) * 4))):
                out = o
                break
        if out is None:
            return None
        p = partes[j]
        partes[j] = p[: len(p) - len(p.lstrip())] + out + p[len(p.rstrip()):]
    return "".join(partes)


def resolver(ctx: Ctx, texto: str, fmt: Fmt, prep: tuple, salida_lote: object,
             antes: list[str], despues: list[str], guia: str = "", gen: str = "",
             guia_linea: str = "", _limpio: bool = False) -> tuple[str | None, str]:
    """Devuelve (traduccion final o None, motivo/aviso). guia_linea: datos del hablante de ESTA linea."""
    if not _limpio and not CJK_RE.search(texto):
        limpio, info = limpiar_expresivo(texto)
        if info:
            if (info.get("estut") or info.get("corta")) and not _hay_palabras_reales(limpio):   # solo ruido/tartamudeo: nada que traducir
                return _tartamudeo_puro(texto), ""
            fin, mot = resolver(ctx, limpio, fmt, mask(limpio, fmt), None, antes, despues, guia, gen, guia_linea, True)
            if fin is None:
                return None, mot
            return _poner_tartamudeo(fin, info, set(ctx.mem.nombres) | set(ctx.mem.pers)), mot
    masked, tokens, pre, post = prep
    linea = fmt.sin(texto).strip()
    g1 = guia + guia_linea
    dificil = ctx.mem.dificiles.get(texto[:160], 0) >= 1  # ya fallo en ejecuciones anteriores
    out = limpiar_salida(masked, salida_lote)
    motivo = motivo_invalido(masked, tokens, out, fmt) if out is not None else "sin respuesta"
    explicito = any(a.search(linea) for a, _ in EXPLICITO_RE)
    modelo1 = ctx.tr.modelo_item(linea)  # modelo que ha hecho el primer intento
    cats = [categoria_de(motivo)] if motivo else []
    n = 0
    fr_ini = ctx.tr.fallos_red  # si Ollama no responde dos veces seguidas es inutil seguir con este texto
    while motivo is not None and n < len(TEMPS) and ctx.tr.fallos_red - fr_ini < 2:
        extra = NOTA_RECHAZO if (motivo == "rechazo del modelo" or dificil or ctx.nota_rechazo) else ""
        if motivo == "tartamudeo en ingles":
            extra += NOTA_TART
        elif motivo in ("igual al original", "linea a medio traducir"):
            extra += NOTA_IGUAL
        out = limpiar_salida(masked, ctx.tr.una(masked, TEMPS[n], antes, despues, linea, g1 + extra,
                                                modelo=ctx.tr.reintento(masked, n + (1 if dificil else 0))))
        motivo = motivo_invalido(masked, tokens, out, fmt) if out is not None else "sin respuesta"
        n += 1
    final = unmask(out, tokens, pre, post) if motivo is None else None
    via_segmentos = False
    if final is None and tokens and ctx.tr.fallos_red - fr_ini < 2:
        final = por_segmentos(ctx, texto, fmt, antes, despues, g1)
        if final is not None:
            motivo, via_segmentos = None, True
    if final is None:
        ctx.mem.contar_linea(modelo1, explicito, cats)
        if motivo == "igual al original" and not ingles_evidente(masked):
            # el modelo lo devuelve tal cual en todos los intentos y no parece ingles: ya esta en castellano o no
            # es traducible. Se da por bueno (queda en la cache) y no vuelve a salir como fallo en cada ejecucion.
            return texto, ""
        return None, motivo or "sin traducir"

    aviso = ""

    def problemas(f: str) -> list[str]:
        return detectar_problemas(f, texto, gen) + [
            f"a proper name was changed or translated: '{nom}' must stay exactly '{nom}'"
            for nom in ctx.mem.nombres_perdidos(linea, f)]

    # revision opcional: segunda pasada de correccion (tiempos, concordancia, pronombres). Solo se acepta si no
    # empeora nada (p. ej. que el revisor suavice una grosería o cambie un nombre).
    if getattr(ctx.args, "revisar", False) and motivo is None and out and not via_segmentos:
        rev = limpiar_salida(masked, ctx.tr.revisar(masked, out, antes, despues, g1))
        if (rev and rev != out and motivo_invalido(masked, tokens, rev, fmt) is None
                and 0.6 * len(out) <= len(rev) <= 1.6 * len(out)):
            cand = unmask(rev, tokens, pre, post)
            if len(problemas(cand)) <= len(problemas(final)):
                out, final = rev, cand

    ps = problemas(final)
    ps0, final0 = list(ps), final
    if ps:
        solo_suave = all(p.startswith("possible censorship") for p in ps)
        nota = ("FIX THESE PROBLEMS of the previous attempt: " + "; ".join(ps) + ". Keep every nuance, emotion and "
                "level of crudeness of the source; write natural, grammatical Spain Spanish with correct tenses "
                "and gender agreement.\n\n")
        for k, t in enumerate((0.4, 0.7, 0.9)[: 2 if solo_suave else 3]):
            o = limpiar_salida(masked, ctx.tr.una(masked, t, antes, despues, linea, g1 + nota,
                                                  modelo=ctx.tr.reintento(masked, k)))
            if o and motivo_invalido(masked, tokens, o, fmt) is None:
                cand = unmask(o, tokens, pre, post)
                pc = problemas(cand)
                if len(pc) < len(ps):  # nos quedamos con el mejor intento aunque no sea perfecto
                    final, ps = cand, pc
                    if not ps:
                        break
        perd = ctx.mem.nombres_perdidos(linea, final) if ps else []
        if perd:
            arreglado = reparar_nombres(linea, final, perd)
            if arreglado != final and len(problemas(arreglado)) < len(ps):
                final = arreglado
                ps = problemas(final)
        if ps:
            aviso = "revisar: " + "; ".join(ps)
    # se cuenta aqui (y no antes de los reintentos) para que un texto aplazado al modelo de respaldo, que se rehace entero,
    # no cuente dos veces en las estadisticas que usa la memoria para aprender que modelo censura
    ctx.mem.contar_linea(modelo1, explicito, cats + [categoria_de(p) for p in ps0])
    if ps0 and final != final0 and len(ps) < len(ps0):  # el script se ha corregido solo: lo recuerda
        ctx.mem.aprender_de_fallo(modelo1, linea, fmt.sin(final0), fmt.sin(final), ps0, ps)
    viol = ctx.mem.glos_viola(linea, final)
    if viol:
        exig = g1 + "MANDATORY TERMS for this line: " + "; ".join(f"'{o}' must be translated as '{t}'" for o, t in viol) + "\n\n"
        for t_ in (0.4, 0.7):
            o = limpiar_salida(masked, ctx.tr.una(masked, t_, antes, despues, linea, exig))
            if o and motivo_invalido(masked, tokens, o, fmt) is None:
                cand = unmask(o, tokens, pre, post)
                if not ctx.mem.glos_viola(linea, cand):
                    final, viol = cand, []
                    break
        if viol:
            aviso = (aviso + "; " if aviso else "") + "glosario no respetado: " + ", ".join(o for o, _ in viol)
    return final, aviso


def reparar_nombres(linea: str, final: str, perdidos: list[str]) -> str:
    """El modelo cambio una letra de un nombre (Nadine -> Nadina): se repone el nombre exacto en la palabra que mas se le parece."""
    import difflib
    pal_origen = set(re.findall(r"[A-Za-z\u00c0-\u00ff']+", linea))
    for nom in perdidos:
        mejor, ratio = None, 0.0
        for m in re.finditer(r"(?<![\w\\])[A-Z\u00c1\u00c9\u00cd\u00d3\u00da][a-z\u00e1\u00e9\u00ed\u00f3\u00fa\u00f1']+", final):
            w = m.group(0)
            if w in pal_origen or w[0] != nom[0]:
                continue
            r = difflib.SequenceMatcher(None, w.lower(), nom.lower()).ratio()
            if r > ratio:
                mejor, ratio = m, r
        if mejor is not None and ratio >= 0.6:
            final = final[:mejor.start()] + nom + final[mejor.end():]
    return final


def _hms(seg: float) -> str:
    seg = int(max(0, seg))
    h, r = divmod(seg, 3600)
    m, sg = divmod(r, 60)
    return f"{h} h {m:02d} min" if h else (f"{m} min {sg:02d} s" if m else f"{sg} s")


def traducir_items(ctx: Ctx, items: list[tuple[int, str]], fmt: Fmt, get_ctx, nombre: str = "",
                   quien_de=None, extra_guia: str = "") -> dict[str, str]:
    """items: [(indice, texto)] en orden. Rellena ctx.cache. Devuelve {texto: motivo} de los que fallaron.
    quien_de(indice) -> hablante de esa linea ('' si no se conoce).
    Los textos que necesitan el modelo de respaldo se aplazan al final del archivo y se hacen todos seguidos: con una GPU
    de 8 GB cada cambio de modelo descarga y carga varios GB, y hacerlo a cada linea que falla multiplicaba el tiempo."""
    fallos: dict[str, str] = {}
    tr = ctx.tr
    diferidos: list[tuple] = []
    total = len({t.strip() for _, t in items if t not in ctx.cache})
    repetidos: list[tuple[str, str]] = []  # variantes (solo cambian los espacios de los extremos) de un texto del mismo lote
    principal: dict[str, str] = {}  # texto sin espacios de los extremos -> el texto que si se manda al modelo
    hechos = 0
    t0 = t_info = time.monotonic()

    def cerrar(t: str, final: str | None, motivo: str, fr0: int) -> None:
        # el mismo criterio, sobre el texto completo, que usa cache_sospechosa: lo que aqui se acepta no se descarta despues
        grave = problemas_graves(t, final) if final is not None and CONF["estricto"] else ""
        if grave:
            ctx.dudosas[t] = (grave, final)
            fallos[t] = grave
            return
        if final is not None:
            ctx.dudosas.pop(t, None)
        if final is None:
            # si el fallo fue de Ollama (no del texto) no se le cuenta intento: se reintentara en la proxima ejecucion
            fallos[t] = MOTIVO_RED if tr.fallos_red > fr0 and not motivo.startswith("igual") else motivo
            return
        ctx.cache[t] = final
        ctx.anotar_nucleo(t, final)
        ctx.mem.dificiles.pop(t[:160], None)
        ctx.values.add(final)
        if motivo:
            ctx.log.append(f"{nombre}\t{motivo}\t{t}  =>  {final}")

    tr.fase = "principal"
    try:
        n = 0
        while n < len(items):
            grupo: list[tuple[int, str]] = []
            chars = 0
            vistos: set[str] = set()
            while n < len(items):
                i, t = items[n]
                nucleo = t.strip()
                if t in ctx.cache or ctx.alias_espacios(t):
                    n += 1
                    continue
                if nucleo in vistos:  # repetido o variante de espacios de un texto que ya va en este lote: se resuelve al final
                    repetidos.append((t, nucleo))
                    n += 1
                    continue
                if grupo and (i - grupo[-1][0] > 2 or len(grupo) >= ctx.batch or chars + len(t) > MAX_BATCH_CHARS):
                    break
                grupo.append((i, t))
                vistos.add(nucleo)
                principal[nucleo] = t
                chars += len(t)
                n += 1
            if not grupo:
                break
            antes, despues = get_ctx(grupo[0][0], grupo[-1][0])
            preps = [mask(t, fmt) for _, t in grupo]
            hablantes = [(quien_de(i) if quien_de else "") for i, _ in grupo]
            guia = (NOTA_RECHAZO if ctx.nota_rechazo else "") + extra_guia + ctx.mem.guia([t for _, t in grupo]) + ctx.mem.personajes_guia(
                [t for _, t in grupo] + antes + despues + [h for h in hablantes if h], hablantes)
            res = tr.lote({str(x): p[0] for x, p in enumerate(preps)}, antes, despues, TEMPS[0], guia)
            utiles = [x for x, p in enumerate(preps) if p[0].strip()]
            con = [x for x in utiles if isinstance(res.get(str(x)), str)]
            falta = 0 < len(con) < len(utiles) and len(con) < 3   # pocas para compararlas, y el modelo se ha saltado alguna
            if falta or (len(con) >= 3 and desplazadas([preps[x][0] for x in con], [res[str(x)] for x in con], CAMBIO_LOTE)):
                res = {}   # el modelo se ha saltado una entrada y ha corrido las demas: este lote se hace linea a linea
                ctx.log.append(f"{nombre}\tnota: grupo de {len(utiles)} lineas con las traducciones quiza corridas, repetido linea a linea "
                               f"(aceptado)\t{grupo[0][1][:100]}")
            directos = sum(1 for x in utiles
                           if motivo_invalido(preps[x][0], preps[x][1], limpiar_salida(preps[x][0], res.get(str(x))), fmt) is None)
            ctx.ajustar_lote(directos, len(utiles))
            for x, ((i, t), p) in enumerate(zip(grupo, preps)):
                if not p[0].strip():
                    continue
                h = hablantes[x]
                gl = (f"The speaker of THIS line is {ctx.mem.desc_hablante(h)}. First-person words must agree with the speaker.\n\n"
                      if h and h != "Nar" else "")
                gen = ctx.mem.genero(h) if h else ""
                fr0 = tr.fallos_red
                try:
                    final, motivo = resolver(ctx, t, fmt, p, res.get(str(x)), antes, despues, guia, gen, gl)
                except NecesitaRespaldo:
                    diferidos.append((t, p, res.get(str(x)), antes, despues, guia, gen, gl))
                    continue
                cerrar(t, final, motivo, fr0)
            hechos += len(grupo)
            ctx.guardar_cache(forzar=False)
            ahora = time.monotonic()
            if total >= 2 * ctx.batch and ahora - t_info >= 20:
                t_info = ahora
                v = tr.velocidad()
                resta = (ahora - t0) / max(1, hechos) * max(0, total - hechos)
                print(f"   ... {min(hechos, total)}/{total} textos de {nombre}" + (f" | {v:.1f} tok/s" if v else "")
                      + f" | quedan ~{_hms(resta)}")
        if diferidos:
            tr.fase = "respaldo"
            print(f"   {len(diferidos)} textos pasan ahora al modelo de respaldo ({tr.respaldo}), todos seguidos...")
            for t, p, salida, antes, despues, guia, gen, gl in diferidos:
                fr0 = tr.fallos_red
                final, motivo = resolver(ctx, t, fmt, p, salida, antes, despues, guia, gen, gl)
                cerrar(t, final, motivo, fr0)
        for t, nucleo in repetidos:
            if t in ctx.cache or ctx.alias_espacios(t):
                continue
            if principal.get(nucleo) in fallos:  # si la principal no se pudo traducir, esta tampoco: mismo motivo
                fallos[t] = fallos[principal[nucleo]]
    finally:
        tr.fase = "todo"
        try:
            ctx.guardar_cache()
        except OSError as e:
            print(f"   AVISO: no se pudo guardar la cache ({e})")
    return fallos


def _pref(quien, i: int) -> str:
    q = quien[i] if quien and i < len(quien) else ""
    return f"{'Narrator' if q == 'Nar' else q}: " if q else ""


def contexto_doc(originales: list[str], actual, fmt: Fmt, i0: int, i1: int, quien=None) -> tuple[list[str], list[str]]:
    antes: list[str] = []
    i = i0 - 1
    while i >= 0 and len(antes) < CTX_ANTES:
        o = fmt.sin(originales[i]).strip()
        t = fmt.sin(actual(i)).strip()
        if t and not TIPO_NET_RE.fullmatch(t):
            if o and t != o:  # ya traducida: se ensena el original y su traduccion
                antes.append(_pref(quien, i) + f"{o[:CTX_CHARS // 2 + 40]} => {t[:CTX_CHARS]}")
            else:
                antes.append(_pref(quien, i) + t[:CTX_CHARS])
        i -= 1
    antes.reverse()
    despues: list[str] = []
    i = i1 + 1
    while i < len(originales) and len(despues) < CTX_DESPUES:
        t = fmt.sin(originales[i]).strip()
        if t and not TIPO_NET_RE.fullmatch(t):
            despues.append(_pref(quien, i) + t[:CTX_CHARS])
        i += 1
    return antes, despues


def actualizar_cola(ctx: Ctx, originales: list[str], actual, fmt: Fmt, quien=None) -> None:
    """Recuerda las ultimas lineas del archivo para dar contexto al principio del siguiente."""
    res: list[str] = []
    i = len(originales) - 1
    while i >= 0 and len(res) < CTX_ANTES:
        t = fmt.sin(actual(i)).strip()
        if t and not TIPO_NET_RE.fullmatch(t):
            res.append(_pref(quien, i) + t[:CTX_CHARS])
        i -= 1
    if res:
        ctx.cola = res[::-1]


# ============================================================================ utilidades de archivos
def _reemplazar_archivo(tmp: Path, path: Path) -> None:
    """os.replace con reintentos. En Windows el cambio falla a ratos con 'Acceso denegado' (antivirus, OneDrive, indexador o
    el propio juego abierto tienen el archivo cogido un instante)."""
    ultimo: Exception | None = None
    for intento in range(10):
        try:
            if path.exists() and not os.access(path, os.W_OK):
                os.chmod(path, stat.S_IWRITE | stat.S_IREAD)  # quita solo-lectura
            os.replace(tmp, path)
            return
        except PermissionError as e:
            ultimo = e
            gc.collect()  # suelta manejadores de archivo que este mismo proceso haya dejado abiertos
            time.sleep(min(1 + intento, 5))
    raise PermissionError(f"{ultimo} (tras 10 intentos). Cierra el juego, pausa OneDrive/antivirus o mueve la carpeta del "
                          "juego fuera de Documentos (por ejemplo a C:\\Juegos)")


def escritura_atomica(path: Path, data: bytes) -> None:
    """Escribe a un .tmp (con fsync) y lo cambia por el original: nunca queda un archivo a medias."""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())  # sin esto, un corte de luz justo despues del cambio puede dejar el archivo vacio
    try:
        _reemplazar_archivo(tmp, path)
    except PermissionError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def sha1_archivo(p: Path) -> str:
    h = hashlib.sha1()
    with p.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def iter_files(base: Path, exts: set[str]) -> list[Path]:
    res = []
    for dp, dn, fn in os.walk(base):
        dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
        for f in sorted(fn):
            if Path(f).suffix.lower() in exts:
                res.append(Path(dp) / f)
    return res


def es_paquete_unity(p: Path) -> bool:
    """Paquete de Unity: por su extension o, si es una escena suelta (level0, mainData), por su nombre y su carpeta. Los .ab,
    extension corta que tambien usan otros programas, se miran por dentro."""
    if p.suffix.lower() == ".ab":
        for q in (p, p.with_name(p.name + ".bak")):
            try:
                with open(q, "rb") as f:
                    return f.read(7) in (b"UnityFS", b"UnityWe", b"UnityRa")
            except OSError:
                continue
        return False
    return p.suffix.lower() in UNITY_EXTS or (ESCENA_UNITY_RE.fullmatch(p.name) is not None and p.parent.name.endswith("_Data"))


def es_archivo_propio(p: Path, base: Path) -> bool:
    return p.parent == base and p.name.lower() in ARCHIVOS_PROPIOS


def ultima_copia(path: Path) -> Path:
    """La copia del original que corresponde a la version actual del juego: .bak, o .bak2, .bak3... si se ha actualizado."""
    copia, n = path.with_name(path.name + ".bak"), 2
    while (sig := path.with_name(f"{path.name}.bak{n}")).is_file():
        copia, n = sig, n + 1
    return copia


def copia_version_nueva(path: Path, raw: bytes) -> Path:
    """Guarda el original de una version nueva del juego sin tocar las copias anteriores."""
    n = 2
    while (nueva := path.with_name(f"{path.name}.bak{n}")).exists():
        n += 1
    escritura_atomica(nueva, raw)
    return nueva


def hacer_backup(path: Path, raw: bytes, args) -> None:
    if args.no_backup:
        return
    bak = path.with_name(path.name + ".bak")
    if not bak.exists():
        escritura_atomica(bak, raw)


def _enc(o):
    if isinstance(o, (bytes, bytearray)):
        return {"__b64__": base64.b64encode(bytes(o)).decode("ascii")}
    raise TypeError(f"no serializable: {type(o)}")


def _dec(d):
    if len(d) == 1 and "__b64__" in d:
        return base64.b64decode(d["__b64__"])
    return d


# ============================================================================ FORMATOS (parsers)
class ParsedJson:
    def __init__(self, data, slots, bom: bool, compact: bool):
        self.data, self.slots, self.bom, self.compact = data, slots, bom, compact
        self.textos = [c[k] for c, k in slots]
        self._esq = None

    def _dump(self, nuevos: list[str], compact: bool) -> bytes:
        olds = [c[k] for c, k in self.slots]
        try:
            for (c, k), t in zip(self.slots, nuevos):
                c[k] = t
            if compact:
                s = json.dumps(self.data, ensure_ascii=False, separators=(",", ":"), default=_enc)
            else:
                s = json.dumps(self.data, ensure_ascii=False, indent=2, default=_enc)
        finally:
            for (c, k), o in zip(self.slots, olds):
                c[k] = o
        return s.encode("utf-8")

    def render(self, nuevos: list[str]) -> bytes:
        return (BOM if self.bom else b"") + self._dump(nuevos, self.compact)

    def skeleton(self) -> bytes:
        if self._esq is None:
            self._esq = self._dump(["\x00"] * len(self.slots), True)
        return self._esq


class ParsedLineas:
    """Archivo de texto por lineas; cada slot = (linea, inicio, fin, solo_si_cambia)."""

    def __init__(self, lines: list[str], slots: list[tuple], textos: list[str], bom: bool, escapar=None):
        self.lines, self.slots, self.textos, self.bom, self.escapar = lines, slots, textos, bom, escapar
        self.hechos: set[int] = set()  # indices que ya cuentan como traducidos (no se tocan)
        self.quien: list[str] = []     # hablante de cada texto (solo VN .txt), para dar contexto al modelo
        self._esq = None

    def _montar(self, nuevos: list[str]) -> bytes:
        por_linea: dict[int, list[tuple]] = {}
        for idx, (li, s, e, solo) in enumerate(self.slots):
            if solo and nuevos[idx] == self.textos[idx]:
                continue
            por_linea.setdefault(li, []).append((s, e, idx))
        lines = list(self.lines)
        for li, lst in por_linea.items():
            ln = lines[li]
            for s, e, idx in sorted(lst, reverse=True):
                t = re.sub(r"[\r\n]+", " ", nuevos[idx])
                if self.escapar:
                    t = self.escapar(t)
                ln = ln[:s] + t + ln[e:]
            lines[li] = ln
        return "".join(lines).encode("utf-8")

    def render(self, nuevos: list[str]) -> bytes:
        return (BOM if self.bom else b"") + self._montar(nuevos)

    def skeleton(self) -> bytes:
        if self._esq is None:
            self._esq = self._montar(["\x00"] * len(self.slots))
        return self._esq


def _cargar_json(raw: bytes):
    return json.loads(raw.decode("utf-8-sig"), object_hook=_dec)


def _lineas(raw: bytes) -> tuple[list[str], bool]:
    return raw.decode("utf-8-sig").splitlines(keepends=True), raw.startswith(BOM)


# ---------- 1. Unity JSON (Utage TL): campo "english" (se respeta "message" y cualquier otra clave)
class HUtage:
    nombre, fmt = "utage", FMT_UTAGE

    def parse(self, raw: bytes, path: Path):
        data = _cargar_json(raw)
        slots: list[tuple] = []

        def walk(n):
            if isinstance(n, dict):
                for k, v in n.items():
                    if k == "english" and isinstance(v, str) and v.strip():
                        slots.append((n, k))
                    elif isinstance(v, (dict, list)):
                        walk(v)
            elif isinstance(n, list):
                for x in n:
                    if isinstance(x, (dict, list)):
                        walk(x)

        walk(data)
        return ParsedJson(data, slots, raw.startswith(BOM), raw.count(b"\n") < 3)


# ---------- 1b. Tablas de idiomas de Utage (TextAsset .txt):  Key <TAB> Japanese <TAB> English
class HTsvIdiomas:
    """Cabecera 'Key<TAB>Japanese<TAB>English'. El juego muestra la columna del idioma elegido (English) y, si esa celda
    esta vacia, cae al japones: por eso quedan etiquetas en japones en la interfaz. Se escribe el castellano en la columna
    English (se traduce el ingles; si esta vacio, el japones). {0}, \\n y etiquetas se conservan."""
    nombre, fmt = "tsvidiomas", FMT_TSV

    @staticmethod
    def cabecera(txt: str) -> list[str] | None:
        for l in txt.splitlines():
            if not l.strip():
                continue
            cols = [c.strip().lstrip("\ufeff").lower() for c in l.split("\t")]
            if len(cols) >= 3 and cols[0] == "key" and "english" in cols and "japanese" in cols:
                return cols
            return None
        return None

    def parse(self, raw: bytes, path: Path):
        lines, bom = _lineas(raw)
        cols = None
        slots, textos = [], []
        for li, line in enumerate(lines):
            if not line.strip():
                continue
            body = line.rstrip("\r\n")
            fin = line[len(body):]
            if cols is None:
                cols = [c.strip().lstrip("\ufeff").lower() for c in body.split("\t")]
                if "english" not in cols or "japanese" not in cols:
                    raise ValueError("cabecera sin columnas Japanese/English")
                ei, ji = cols.index("english"), cols.index("japanese")
                continue
            celdas = body.split("\t")
            ja = celdas[ji].strip() if ji < len(celdas) else ""
            en = celdas[ei].strip() if ei < len(celdas) else ""
            fuente = en or ja
            if not fuente:
                continue
            if len(celdas) <= ei:  # fila corta: se completa con tabuladores hasta la columna English
                body += "\t" * (ei + 1 - len(celdas))
                celdas = body.split("\t")
                lines[li] = body + fin
            ini = sum(len(c) + 1 for c in celdas[:ei])
            slots.append((li, ini, ini + len(celdas[ei]), True))
            textos.append(fuente)
        if cols is None:
            raise ValueError("archivo vacio")
        return ParsedLineas(lines, slots, textos, bom)


# Campos de Unity UI / TextMeshPro / Utage que guardan texto que ve el jugador
CLAVES_TEXTO_UI = {"m_text", "text", "label", "title", "message", "description", "caption", "content", "m_string",
                   "japanese", "english", "textjapanese", "textenglish"}
# Datos internos que llevan un espacio pero no son texto: los tipos de .NET que guarda cada boton para saber a que llamar
# ("UnityEngine.GameObject, UnityEngine"). Si se traducen, el boton no encuentra su funcion.
# Tampoco las direcciones de Addressables ni las listas de lo desbloqueado: el juego las compara letra a letra.
CLAVES_INTERNAS_RE = re.compile(r"(?:AssemblyTypeName|AssemblyQualifiedName|AssemblyName)$|^m_(?:MethodName|TypeName)$|"
                                r"\wAddress(?:es)?$|Addressables?$|Unlocks$", re.I)
# Controles del Input Manager de Unity: 'scrollAxisName' = 'Mouse ScrollWheel'. Traducidos, el juego no encuentra el control
CAMPO_CONTROL_RE = re.compile(r"(?:Axis|AxisName|ButtonName)$", re.I)
CONTROL_UNITY_RE = re.compile(r"Mouse (?:ScrollWheel|X|Y)|Horizontal|Vertical|Fire\d|Jump|Submit|Cancel|Window Shake [XY]|"
                              r"Debug (?:Horizontal|Vertical|Previous|Next|Validate|Persistent|Reset|Multiplier)|Enable Debug Button \d")
TIPO_NET_RE = re.compile(r"[A-Za-z_][\w+`]*(?:\.[\w+`]+)*(?:\[.*\])?, ?(?:Assembly-CSharp[\w-]*|UnityEngine[\w.]*|Unity\.[\w.]+|mscorlib|"
                         r"netstandard)(?:, .*)?|[A-Za-z_][\w+`]*(?:\.[\w+`]+)+(?:\[.*\])?, ?System[\w.]*|[\w.+`]+, ?[\w.-]+, ?Version=.*|"
                         r"[A-Za-z_][\w+`]*(?:\.[A-Za-z_][\w+`]*){2,}(?:\[.*\])?, ?[A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*)+")
# Ajustes del motor Naninovel: variables que son expresiones, canales de sonido, rutas y la lista de idiomas
CLASES_INTERNAS = {"Naninovel." + c for c in ("CustomVariablesConfiguration", "AudioConfiguration", "ProjectResources",
                                              "LocalizationConfiguration", "InputConfiguration", "ResourceProviderConfiguration")}
TEXTOS_REFS = "mono_refs.gz"   # en <paquete>_omnibus: en que objetos va cada texto de mono/_textos_*.json
FILTRO_MONO = 10  # version del filtro: si sube, se vuelve a exportar el texto de los paquetes ya exportados


def _campo(ruta: list) -> str:
    """Nombre del campo de una ruta del arbol: ["lineas", 3] -> "lineas"."""
    return next((k for k in reversed(ruta) if isinstance(k, str)), "")


def _es_dato_interno(clave, texto: str) -> bool:
    return bool(CLAVES_INTERNAS_RE.search(str(clave)) or TIPO_NET_RE.fullmatch(texto.strip())
                or (CAMPO_CONTROL_RE.search(str(clave)) and CONTROL_UNITY_RE.fullmatch(texto.strip())))


ETIQUETA_RE = re.compile(r"</?[A-Za-z#][^<>]*>")
ARCHIVO_RE = re.compile(r"\.(?:png|jpg|ogg|wav|mp3|prefab|asset|unity)\b", re.I)
PALABRA_FRASE_RE = re.compile(r"(?<![\w/\\])(?:the|a|an|you|your|you're|to|is|are|was|it|its|it's|and|or|but|i|i'm|i've|my|me|this|that|"
                              r"what|for|of|on|in|at|have|has|we|be|do|can|will|with|if|so|not|from|by|they|their|them|all|some|more)"
                              r"(?![\w/\\])", re.I)


def parece_ruta(t: str, rotulo: bool = False) -> bool:
    """Ruta de archivo o de escena, que no se debe traducir. Una barra sola no basta: hay frases con '24/7', con etiquetas
    (<b>...</b>) o con un salto escrito como \\n. rotulo: el campo es un texto en pantalla, donde 'On/Off' no es una ruta."""
    t = t.strip()
    if re.match(r"(?:[A-Za-z]:)?[\\/]|\w+://|(?:Assets|Resources|Packages)[\\/]", t):
        return True
    s = ETIQUETA_RE.sub(" ", t)
    s = re.sub(r"\\r\\n|\\[rnt](?![a-z])|(?<=[.!?] )/n\b", " ", s)
    s = re.sub(r"(?<![\w/\\])\d+/\d+(?![\w/\\])", "0", s).strip()   # '24/7', '1/2'
    if not re.search(r"[\\/]", s) and not ARCHIVO_RE.search(s):
        return False
    if re.search(r"\.\w{2,6}$", s) and (ARCHIVO_RE.search(s) or len(re.findall(r"[\\/]", s)) > 1):
        return True
    if re.search(r"[\u3002\uff01\uff1f]", s) or (len(s.split()) >= 5 and len({w.lower() for w in PALABRA_FRASE_RE.findall(s)}) >= 2):
        return False   # una frase
    lado = r"[A-Z][A-Za-z']*(?: [A-Za-z']+)?"
    return not (rotulo and re.fullmatch(lado + " ?/ ?" + lado, s))


# ---------- Guion compilado de Naninovel (un MonoBehaviour con todo el guion)
RUTA_GUION = ["textMap", "idToText", "values"]


def es_guion_naninovel(tree) -> bool:
    if not isinstance(tree, dict) or "playlist" not in tree or not isinstance(tree.get("textMap"), dict):
        return False
    k = tree["textMap"].get("idToText")
    return isinstance(k, dict) and isinstance(k.get("keys"), list) and isinstance(k.get("values"), list)


def candidatos_guion(tree, con_documento: set[str]) -> list[tuple[list, str]]:
    """El texto que se ve esta solo en textMap: lo demas son ordenes, fondos y notas del autor, y traducirlo rompe el guion.
    Las lineas que tienen sitio en un documento de traduccion del propio juego se traducen alli."""
    k = tree["textMap"]["idToText"]
    return [(RUTA_GUION + [i], t) for i, (ident, t) in enumerate(zip(k["keys"], k["values"]))
            if ident not in con_documento and isinstance(t, str) and re.search(r"[^\W\d_]{2}", t) and necesita_traduccion(t, FMT_UTAGE)]


# ---------- Guiones de Naninovel anteriores a la version 1.20: cada linea es un objeto [SerializeReference] y Unity guarda sus campos
# seguidos, sin decir su estructura. El texto se localiza por el nombre de la orden (PrintText, AddChoice) y la forma fija de sus campos.
_ORDEN_NANI = re.compile(rb"(?:\x09\x00\x00\x00(PrintText)\x00\x00\x00|\x09\x00\x00\x00(AddChoice)\x00\x00\x00)"
                         rb"\x12\x00\x00\x00Naninovel\.Commands\x00\x00\x1a\x00\x00\x00Elringus\.Naninovel\.Runtime\x00\x00")


def _cad_unity(b: bytes, i: int) -> tuple[str, int]:
    """Cadena de Unity: longitud, UTF-8 y relleno hasta multiplo de 4."""
    n = struct.unpack_from("<i", b, i)[0]
    fin = i + 4 + n
    if n < 0 or fin > len(b) or any(b[fin:(fin + 3) & ~3]):
        raise ValueError("cadena de Unity no valida")
    return b[i + 4:fin].decode("utf-8"), (fin + 3) & ~3


def _valor_dinamico(b: bytes, i: int) -> int:
    """Salta un DynamicValue y devuelve donde empieza su ValueText y donde acaba."""
    _, i = _cad_unity(b, i)
    val = i + 8
    _, i = _cad_unity(b, val)
    n = struct.unpack_from("<i", b, i)[0]
    if not 0 <= n < 100:
        raise ValueError("expresiones no validas")
    i += 4
    for _ in range(n):
        _, i = _cad_unity(b, i)
    return val, i


def textos_guion_compilado(b: bytes) -> list[tuple[int, str]]:
    """[(posicion, texto)] de lo que se ve en pantalla: dialogos y opciones. Lanza una excepcion si algo no encaja."""
    res = []
    for m in _ORDEN_NANI.finditer(b):
        i = m.end()
        _, i = _valor_dinamico(b, i + 8)            # Wait: valor, tiene valor
        _, i = _cad_unity(b, i)                     # ConditionalExpression
        _, i = _valor_dinamico(b, i + 4)
        _, i = _cad_unity(b, i)                     # playbackSpot
        i += 8
        t, j = _cad_unity(b, i)                     # Text / ChoiceSummary
        if b[j:j + 4] not in (b"\0\0\0\0", b"\1\0\0\0"):
            raise ValueError("campo de texto no valido")
        val, _ = _valor_dinamico(b, j + 4)
        d, _ = _cad_unity(b, val)                   # con {variables}, el texto esta aqui
        res += [(p, x) for p, x in ((i, t), (val, d)) if x.strip()]
    return res


def poner_en_guion(b: bytes, cambios: dict[int, str]) -> bytes:
    out, pos = [], 0
    for i in sorted(cambios):
        _, fin = _cad_unity(b, i)
        c = cambios[i].encode("utf-8")
        out += [b[pos:i], struct.pack("<i", len(c)), c, b"\0" * (-len(c) % 4)]
        pos = fin
    return b"".join(out) + b[pos:]


def lengua_guion(textos: list[str]) -> str:
    """'en', 'es' (ya traducido) u 'otro'."""
    s = "\n".join(textos)
    if len(cjk_real(s)) >= 0.05 * len(s):
        return "otro"
    en, es = _evidencia(s)
    lat, minimo = idioma_latino(s), max(2, len(textos) // 4)
    if max(en, es) < minimo or (lat and lat[1] > max(en, es)):
        return "otro"
    return "en" if en >= es else "es"


# ---------- Unity MonoBehaviour: se exporta como lista [{"p": ruta en el arbol, "english": texto}] (formato Utage)
def candidatos_mono(tree) -> list[tuple[list, str]]:
    """Cadenas del arbol de un MonoBehaviour que parecen frases en ingles/japones (ruta, texto)."""
    res: list[tuple[list, str]] = []

    def ok(k, v) -> bool:
        if not isinstance(v, str) or k in ("m_Name", "m_Script", "m_PathName") or _es_dato_interno(k, v):
            return False
        t = v.strip()
        campo_texto = str(k).lower() in CLAVES_TEXTO_UI
        if parece_ruta(t, k == "m_text" or (campo_texto and " / " in t)):
            return False
        if CJK_RE.search(t):  # el japones no lleva espacios: 'Resultados' se escribe 獲得ゴールド
            return (campo_texto and len(t) == 2) or (len(t) >= 3 and necesita_traduccion(t, FMT_UTAGE))
        if len(t) >= 6 and " " in t:
            return necesita_traduccion(t, FMT_UTAGE)
        # palabra suelta (Close, Cancel, Back...) solo si esta en un campo de texto de interfaz
        return campo_texto and len(t) >= 3 and re.fullmatch(r"[A-Za-z][A-Za-z' !?.:/\-]*", t) is not None

    def walk(n, ruta, clave=""):
        if isinstance(n, dict):
            for k, v in n.items():
                if isinstance(v, (dict, list)):
                    walk(v, ruta + [k], k)
                elif ok(k, v):
                    res.append((ruta + [k], v))
        elif isinstance(n, list):
            for i, v in enumerate(n):
                if isinstance(v, (dict, list)):
                    walk(v, ruta + [i], clave)
                elif ok(clave, v):
                    res.append((ruta + [i], v))

    walk(tree, [])
    return res


def _leer_en_arbol(tree, ruta: list):
    try:
        for k in ruta:
            tree = tree[k]
        return tree
    except (KeyError, IndexError, TypeError):
        return None


def poner_en_arbol(tree, ruta: list, texto: str) -> bool:
    try:
        n = tree
        for k in ruta[:-1]:
            n = n[k]
        if isinstance(n[ruta[-1]], str):
            n[ruta[-1]] = texto
            return True
    except (KeyError, IndexError, TypeError):
        pass
    return False


# ---------- 4. RPG Maker MV/MZ
RPGM_EVENTOS = re.compile(r"(Map\d+|CommonEvents|Troops)\.json", re.I)
RPGM_MAPA = re.compile(r"Map\d+", re.I)
# Campos de texto visible de cada base de datos (los ids, notas y nombres de archivo NO se tocan)
RPGM_CLAVES = {
    "actors": ("name", "nickname", "profile", "description"),
    "classes": ("name",),
    "items": ("name", "description"),
    "weapons": ("name", "description"),
    "armors": ("name", "description"),
    "enemies": ("name",),
    "skills": ("name", "description", "message1", "message2"),
    "states": ("name", "description", "message1", "message2", "message3", "message4"),
}
RPGM_BD = set(RPGM_CLAVES) | {"system"}


def _huecos_system(data: dict) -> list[tuple]:
    """System.json: titulo, moneda y los terminos de menus y combate (terms.basic/commands/params/messages)."""
    slots: list[tuple] = []
    for k in ("gameTitle", "currencyUnit"):
        if isinstance(data.get(k), str) and data[k].strip():
            slots.append((data, k))
    for k in ("armorTypes", "equipTypes", "skillTypes", "weaponTypes"):   # nombres que salen en el menu de equipo/habilidades
        lst = data.get(k)
        if isinstance(lst, list):
            slots += [(lst, i) for i, t in enumerate(lst) if isinstance(t, str) and t.strip()]
    terms = data.get("terms")
    if isinstance(terms, dict):
        for grupo in ("basic", "commands", "params"):
            lst = terms.get(grupo)
            if isinstance(lst, list):
                slots += [(lst, i) for i, t in enumerate(lst) if isinstance(t, str) and t.strip()]
        msgs = terms.get("messages")
        if isinstance(msgs, dict):
            slots += [(msgs, k) for k, t in msgs.items() if isinstance(t, str) and t.strip()]
    return slots


class HRpgMaker:
    nombre, fmt = "rpgmaker", FMT_RPGM

    def parse(self, raw: bytes, path: Path):
        data = _cargar_json(raw)
        slots: list[tuple] = []
        if RPGM_EVENTOS.fullmatch(path.name):
            if isinstance(data, dict) and RPGM_MAPA.fullmatch(path.stem) and isinstance(data.get("displayName"), str) \
                    and data["displayName"].strip():
                slots.append((data, "displayName"))  # nombre del mapa que sale al entrar

            def walk(n):
                if isinstance(n, dict):
                    code, p = n.get("code"), n.get("parameters")
                    if code in (401, 405) and isinstance(p, list) and p and isinstance(p[0], str) and p[0].strip():
                        slots.append((p, 0))
                    elif code == 101 and isinstance(p, list) and len(p) > 4 and isinstance(p[4], str) and p[4].strip():
                        slots.append((p, 4))  # RPG Maker MZ: nombre del hablante en el cuadro de nombre
                    elif code in (320, 324, 325) and isinstance(p, list) and len(p) > 1 and isinstance(p[1], str) \
                            and p[1].strip():
                        slots.append((p, 1))  # cambiar nombre / apodo / perfil de un personaje desde un evento
                    elif code == 102 and isinstance(p, list) and p and isinstance(p[0], list):
                        for i, s in enumerate(p[0]):
                            if isinstance(s, str) and s.strip():
                                slots.append((p[0], i))
                    for v in n.values():
                        if isinstance(v, (dict, list)):
                            walk(v)
                elif isinstance(n, list):
                    for x in n:
                        if isinstance(x, (dict, list)):
                            walk(x)

            walk(data)
        elif path.stem.lower() == "system" and isinstance(data, dict):
            slots = _huecos_system(data)
        elif path.stem.lower() in RPGM_CLAVES and isinstance(data, list):
            claves = RPGM_CLAVES[path.stem.lower()]
            for item in data:
                if isinstance(item, dict):
                    for k in claves:
                        if isinstance(item.get(k), str) and item[k].strip():
                            slots.append((item, k))
        return ParsedJson(data, slots, raw.startswith(BOM), raw.count(b"\n") < 3)


# ---------- 3. Ren'Py .rpy
# Un .rpy mezcla dialogos (se traducen) con codigo, estilos, pantallas e identificadores (JAMAS se tocan: un
# `style_prefix "say"` o un `id "what"` traducidos rompen el juego entero). Por eso el lector sigue la estructura de
# bloques (por indentacion) y decide QUE se puede traducir segun donde esta cada linea:
#   - script (label, menu, if...):      dialogos y narracion, opciones de menu, _("...")
#   - screen:                           solo text / textbutton / tooltip / label con cadena literal y _("...")
#   - translate (tl/<idioma>/):         dialogos del bloque y pares old/new (new vacio -> se traduce el old; el old
#                                       NUNCA se toca: debe coincidir con el texto del juego)
#   - python, init, style, transform, layeredimage, image:  nada (python/init: solo _("..."))
RP_SKIP = {"define", "default", "image", "play", "queue", "stop", "scene", "show", "hide", "with", "transform",
           "style", "init", "python", "label", "jump", "call", "return", "pass", "if", "elif", "else", "while",
           "for", "screen", "use", "key", "add", "action", "hbox", "vbox", "frame", "window", "bar", "timer",
           "on", "old", "new", "translate", "voice", "renpy", "import", "from", "class", "def", "try", "except",
           "menu", "set", "camera", "layeredimage", "rpy", "nvl", "pause", "text", "textbutton", "tooltip",
           "grid", "fixed", "side", "viewport", "vpgrid", "imagebutton", "button", "input", "mousearea", "null",
           "has", "hotspot", "hotbar", "imagemap", "drag", "draggroup", "showif", "transclude", "testcase"}
# Propiedades de Ren'Py/pantallas/estilos que reciben una cadena y NUNCA son texto de juego.
RP_PROPS = {"style_prefix", "id", "hover", "idle", "selected", "insensitive", "selected_idle", "selected_hover",
            "background", "foreground", "hover_background", "idle_background", "activate_sound", "hover_sound",
            "xalign", "yalign", "at", "as", "behind", "zorder", "font", "size", "color", "outlines", "text_font",
            "child", "tag", "alt", "focus", "default_focus", "sensitive", "mouse", "keysym", "variant", "modal",
            "layout", "clipping", "properties", "scope", "arguments", "what_style", "who_style", "window_style",
            "what_prefix", "what_suffix", "who_prefix", "who_suffix", "namespace", "prefix", "suffix",
            "extra_prefix", "style_group", "hover_sound", "activate_sound", "ground", "auto", "idle_foreground",
            "hover_foreground", "xpos", "ypos", "xsize", "ysize", "xysize", "area", "image_style", "text_style"}
_STR = r'"((?:[^"\\]|\\.)*)"'
RP_DIALOGO = re.compile(r'^(\s*)(?:([A-Za-z_]\w*)((?:\s+[A-Za-z_@]\w*)*)\s+|"(?:[^"\\]|\\.)*"\s+)?' + _STR +
                        r'((?:\s+(?:with\s+\w+|nointeract|id\s+\w+|\([^)]*\)))*)\s*(?:#.*)?$')
RP_MENU = re.compile(r'^(\s*)' + _STR + r'(\s+if\s+.+?)?\s*:\s*(?:#.*)?$')
RP_PANTALLA = re.compile(r'^(\s*)(?:textbutton|text|tooltip|label)\s+' + _STR)
RP_TRAD = re.compile(r'(?<![\w.])_\(\s*' + _STR + r'\s*\)')
RP_TECNICOS = {"python", "init", "style", "transform", "layeredimage", "image", "translate", "screen"}
RP_SOLO_TRAD = {"python", "init"}               # en estos bloques solo se admite _("texto")
RP_SIN_NADA = {"style", "transform", "layeredimage", "image"}
RP_OLD = re.compile(r'^\s*old\s+' + _STR + r'\s*(?:#.*)?$')
RP_NEW = re.compile(r'^\s*new\s+' + _STR + r'\s*(?:#.*)?$')



def _renpy_escapar(t: str) -> str:
    return re.sub(r'(?<!\\)"', r'\\"', t)


_LIT_CODIGO_RE = re.compile(r"==|!=|\bin\b|\bif\b|\belif\b|\.startswith|\.endswith|\.get\(|\.index\(|\.count\(")


RP_TUPLA_HABLANTE = re.compile(r'^\s*\(\s*"[a-z_][a-z_0-9]*"\s*,\s*$')


def es_frase_py(t: str, antes: str = "") -> bool:
    """Una cadena de codigo Python es una frase de juego. El criterio NO debe depender de que el texto este en ingles
    o en espanol (si no, al traducir 'I sigh.' a 'Suspiro.' el archivo tendria un texto menos y la verificacion fallaria):
    por eso vale la forma ('hablante', 'texto') y cualquier cadena con letras que acabe en . ! ? o ..."""
    t0 = t.strip()
    # Las interpolaciones de Ren'Py ([mc_name], [mo_r_low]) y las etiquetas {i} no son codigo: se quitan antes de decidir
    # (el guion bajo de sus nombres hacia que se descartaran todas las frases con variables).
    t_vis = re.sub(r"\[[^\[\]]*\]|\{[^{}]*\}", " ", t)
    if not t0 or not any(c.isalpha() for c in t_vis) or RP_LIT_NO_TEXTO.search(t_vis):
        return False
    if RP_TUPLA_HABLANTE.match(antes):
        return True
    palabras = len(t_vis.split())
    fin = re.search(r"[.!?\u2026][\"'\u201d\u2019\u00bb)]*$", t0) is not None
    return palabras >= 3 or fin


def spans_literales_python(body: str) -> list[tuple[int, int]]:
    """Posiciones (inicio, fin) del contenido de cadenas "..." de una linea de codigo Python que parecen frases
    (dialogos guardados en listas/tuplas). Se ignoran lineas con comparaciones y claves de diccionario: ahi la cadena
    es un dato que el codigo compara, y traducirla lo romperia."""
    if '"""' in body or RP_LIT_SALTAR.match(body):
        return []
    sin_cadenas = RP_LIT.sub('""', body)
    if _LIT_CODIGO_RE.search(sin_cadenas):
        return []
    res = []
    for m in RP_LIT.finditer(body):
        tok = m.group(0)
        if tok[0] == "#":
            break
        if tok[0] != '"':
            continue
        if body[:m.start()].rstrip().endswith("[") or body[m.end():].lstrip().startswith(":"):
            continue  # clave de diccionario o de lista: es un dato que el codigo busca, no un texto
        if es_frase_py(tok[1:-1], body[:m.start()]):
            res.append((m.start() + 1, m.end() - 1))
    return res


class HRenpy:
    nombre, fmt = "renpy", FMT_RENPY
    ARCHIVOS_IGNORADOS = {"gui.rpy"}
    LIT_PY = False   # --traducir-base: tambien frases dentro de listas/tuplas de Python (se traducen en el propio archivo)

    # Diccionarios de dialogos tipo  "E01S01_d001": "texto..."  (Ren'Py los usa como tabla de textos, no como dialogo normal)
    _DIC_DIALOGO_RE = re.compile(r'^\s*"[\w.\-]+"\s*:\s*"(?:[^"\\]|\\.)*[A-Za-z](?:[^"\\]|\\.)*"\s*,?\s*(?:#.*)?$')

    @classmethod
    def _dic_dialogos(cls, lines: list[str]) -> bool:
        """El archivo es sobre todo una tabla de textos clave->frase: sus valores SON dialogo y hay que traducirlos."""
        n = sum(1 for ln in lines if cls._DIC_DIALOGO_RE.match(ln.rstrip("\r\n")))
        return n >= 8

    @staticmethod
    def _balance(body: str) -> int:
        """Parentesis/corchetes/llaves abiertos al final de la linea (ignora lo que va entre comillas y comentarios)."""
        d, q, i = 0, None, 0
        while i < len(body):
            c = body[i]
            if q:
                if c == "\\":
                    i += 1
                elif c == q:
                    q = None
            elif c in "\"'":
                q = c
            elif c == "#":
                break
            elif c in "([{":
                d += 1
            elif c in ")]}":
                d -= 1
            i += 1
        return d

    @staticmethod
    def _tipo(st: str) -> str:
        """Clase de bloque que abre una linea terminada en ':'."""
        s = re.sub(r"^init(?:\s+-?\d+)?\s+(?=[A-Za-z])", "", st)
        m = re.match(r"(python|screen|style|transform|layeredimage|image|init|translate)\b", s)
        return m.group(1) if m else "otro"

    def parse(self, raw: bytes, path: Path):
        lines, bom = _lineas(raw)
        slots, textos = [], []
        if path.name.lower() in self.ARCHIVOS_IGNORADOS:
            return ParsedLineas(lines, slots, textos, bom, _renpy_escapar)
        tabla = self._dic_dialogos(lines)   # automatico: no hace falta --traducir-base para estas tablas
        pila: list[tuple[int, str]] = []   # (indentacion, tipo de bloque) de los bloques abiertos
        old_pend = ""                       # ultimo 'old' visto en un bloque translate ... strings
        prof = 0                           # corchetes abiertos de lineas anteriores (continuaciones)
        tec_ant = ""                       # bloque tecnico en el que estaba la ultima sentencia (para las continuaciones)
        for li, line in enumerate(lines):
            body = line.rstrip("\r\n")
            st = body.strip()
            if not st or st.startswith("#"):
                continue
            # Con tabla, solo las lineas "clave": "frase": el resto del archivo es codigo y puede compararse en ingles
            lit = self.LIT_PY or (tabla and bool(self._DIC_DIALOGO_RE.match(body)))
            continuacion = prof > 0
            prof = max(0, prof + self._balance(body))
            if continuacion:
                if lit and tec_ant not in ("screen", "translate", "style", "transform", "layeredimage", "image"):
                    for s_, e_ in spans_literales_python(body):
                        slots.append((li, s_, e_, False))
                        textos.append(body[s_:e_])
                continue
            n = len(body) - len(body.lstrip(" \t"))
            ind = len(body[:n].expandtabs(4))
            while pila and ind <= pila[-1][0]:
                pila.pop()
            sin_com = re.sub(r"\s+#[^\"']*$", "", st)
            tec = next((k for _, k in reversed(pila) if k in RP_TECNICOS), "")
            tec_ant = tec
            if sin_com.endswith(":"):
                pila.append((ind, self._tipo(sin_com)))
            spans: list[tuple[int, int]] = []
            if tec == "translate":
                mo = RP_OLD.match(body)
                if mo:
                    old_pend = mo.group(1)
                    continue
                mn = RP_NEW.match(body)
                if mn:
                    s, e = mn.start(1), mn.end(1)
                    if body[s:e].strip():
                        slots.append((li, s, e, False))
                        textos.append(body[s:e])
                    elif old_pend.strip():
                        slots.append((li, s, e, False))
                        textos.append(old_pend)
                    old_pend = ""
                    continue
            if tec in RP_SIN_NADA or tec in RP_SOLO_TRAD:
                pass
            elif tec == "screen":
                m = RP_PANTALLA.match(body)
                if m:
                    spans.append((m.start(2), m.end(2)))
            else:
                m = RP_DIALOGO.match(body)
                quien = (m.group(2) or "") if m else ""
                if m and quien not in RP_SKIP and quien not in RP_PROPS:
                    spans.append((m.start(4), m.end(4)))
                else:
                    m = RP_MENU.match(body)
                    if m:
                        spans.append((m.start(2), m.end(2)))
            if tec not in RP_SIN_NADA:
                for t in RP_TRAD.finditer(body):
                    s, e = t.start(1), t.end(1)
                    if not any(a <= s < b for a, b in spans):
                        spans.append((s, e))
            if lit and not spans and tec not in RP_SIN_NADA and tec not in ("screen", "translate"):
                spans.extend(spans_literales_python(body))
            for s, e in sorted(spans):
                if body[s:e].strip():
                    slots.append((li, s, e, False))
                    textos.append(body[s:e])
        return ParsedLineas(lines, slots, textos, bom, _renpy_escapar)


# ---------- 2. XUnity Auto Translator .txt  (Original=Traduccion)
XU_KV = re.compile(r'^((?:[^=\\]|\\.)*)=(.*)$')


class HXUnity:
    nombre, fmt = "xunity", FMT_XUNITY

    def parse(self, raw: bytes, path: Path):
        lines, bom = _lineas(raw)
        slots, textos, hechos = [], [], set()
        for li, line in enumerate(lines):
            body = line.rstrip("\r\n")
            if not body.strip() or body.startswith(("//", "#")):
                continue
            m = XU_KV.match(body)
            if not m:
                continue
            k, v = m.group(1), m.group(2)
            if k.startswith(("r:", "sr:")):
                continue  # regla de regex de XUnity (r:"patron"=reemplazo): es codigo, no una frase que traducir
            vacio = not v.strip()
            if not vacio and v != k:
                hechos.add(len(textos))
            textos.append(k if vacio else v)
            slots.append((li, m.start(2), m.end(2), vacio))
        pl = ParsedLineas(lines, slots, textos, bom)
        pl.hechos = hechos
        return pl


# ---------- 5. VN .txt estructurado:  script X { ... index N [+flags] ... HABLANTE [+mod/-mod] texto ... }
#   - comandos (scene, voice, music, sound, ambient, jump, ref, menu, flag, if, else, return, unlock, auto,
#     video...) van SIEMPRE en minuscula; los hablantes (CJ, Nar, CG, Suzuka...) empiezan en MAYUSCULA.
#   - entre el hablante y el texto pueden ir modificadores como +J_Hsur, +S_Hemb, -L, -R: no son texto.
#   - solo se lee dentro de bloques "index N"; se ignoran comentarios (#, #region) y la cabecera script/version.
# Botones de menu:  button 0 "Talk" ^Ch1SubwayTalk +link jump 119   -> solo se traduce lo que va entre comillas
VN_BOTON = re.compile(r'^[ \t]*button[ \t]+\d+[ \t]+"((?:[^"\\]|\\.)*)"')
VN_MOD = re.compile(r"\s+([+-][A-Za-z]\w*)(?=\s|$)")


class HVnTxt:
    nombre, fmt = "vntxt", FMT_VN
    hablantes: set[str] = set()   # --hablantes: lista blanca exacta (admite minusculas)
    cmds_extra: set[str] = set()  # --comandos-extra: primeras palabras (con mayuscula) a ignorar

    def parse(self, raw: bytes, path: Path):
        lines, bom = _lineas(raw)
        slots, textos, quien = [], [], []
        en_bloque = False
        for li, line in enumerate(lines):
            body = line.rstrip("\r\n")
            st = body.strip()
            if not st or st.startswith("#"):
                continue
            mb = VN_BOTON.match(body)
            if mb:   # boton de menu (dentro o fuera de un bloque index)
                if any(c.isalpha() for c in mb.group(1)) and "\\" not in mb.group(1).replace("\\i", "").replace("\\b", ""):
                    slots.append((li, mb.start(1), mb.end(1), False))
                    textos.append(mb.group(1))
                    quien.append("Menu")
                continue
            if re.match(r"index\s+\d+", st):
                en_bloque = True
                continue
            if st == "}" or re.match(r"script\s", st):
                en_bloque = False
                continue
            if not en_bloque:
                continue
            m = re.match(r"^\s*(\S+)", body)
            who = m.group(1)
            if self.hablantes:
                if who not in self.hablantes:
                    continue
            elif not re.fullmatch(r"[A-Z][\w.\-]{0,23}", who) or who in self.cmds_extra:
                continue
            pos = m.end(1)
            while True:  # salta modificadores (+J_Hsur, -L, -R...)
                mm = VN_MOD.match(body, pos)
                if not mm:
                    break
                pos = mm.end()
            t = re.compile(r"\s+(\S.*?)\s*$").match(body, pos)
            if not t:
                continue
            ini, fin = t.start(1), t.end(1)
            if not any(c.isalpha() for c in body[ini:fin]):
                continue
            slots.append((li, ini, fin, False))
            textos.append(body[ini:fin])
            quien.append(who)
        pl = ParsedLineas(lines, slots, textos, bom)
        pl.quien = quien
        if quien and all(q == "Menu" for q in quien):   # archivo solo de menus: las comillas del texto van escapadas
            pl.escapar = lambda t: re.sub(r'(?<!\\)"', r'\\"', t)
        return pl


# ---------- 6. Texto gestionado de Naninovel / tablas "Clave: Valor" (DefaultUI.txt, CharacterNames.txt...)
#   Confirmation.Yes: YES        co-euphy: [ Euphy ]        bar: Tavern Bartender
#   Solo se traduce el valor; la clave (antes de ': ') no se toca nunca. Comentarios: ';', '#', '//'.
NANI_KV = re.compile(r"^([\w.\-/]+):[ \t]+(\S.*?)\s*$")
NANI_LOCALE = re.compile(r"[a-z]{2,3}-[A-Za-z]{2,4}")  # af-ZA: Afrikaans (South Africa) -> lista de idiomas, no texto del juego


class HNaninovel:
    nombre, fmt = "naninovel", FMT_NANI

    @staticmethod
    def parece(txt: str) -> bool:
        ls = [l for l in txt.splitlines() if l.strip() and not l.lstrip().startswith((";", "#", "//"))][:400]
        if len(ls) < 3:
            return False
        kv = [NANI_KV.match(l) for l in ls]
        if sum(1 for m in kv if m) < 0.85 * len(ls):
            return False
        # una lista de idiomas (af-ZA: ...) no es texto del juego
        return sum(1 for m in kv if m and NANI_LOCALE.fullmatch(m.group(1))) < 0.5 * len(ls)

    def parse(self, raw: bytes, path: Path):
        lines, bom = _lineas(raw)
        slots, textos = [], []
        for li, line in enumerate(lines):
            body = line.rstrip("\r\n")
            if not body.strip() or body.lstrip().startswith((";", "#", "//")):
                continue
            m = NANI_KV.match(body)
            if not m or NANI_LOCALE.fullmatch(m.group(1)):
                continue
            if not any(c.isalpha() for c in m.group(2)):
                continue
            slots.append((li, m.start(2), m.end(2), False))
            textos.append(m.group(2))
        return ParsedLineas(lines, slots, textos, bom)


def es_esqueleto(raw: bytes) -> bool:
    """Animaciones de DragonBones y Spine: 'Attack A' es el nombre de una animacion y el juego la busca letra a letra."""
    return ((b'"armature"' in raw and b'"frameRate"' in raw) or (b'"SubTexture"' in raw and b'"imagePath"' in raw)
            or (b'"skeleton"' in raw and b'"bones"' in raw and b'"spine"' in raw))


# ---------- 6b. Documentos de traduccion de Naninovel (el juego trae otro idioma, a veces a medias)
#   ; English <en> to Spanish <es> localization document for 'Capitulos/Ana_1' Naninovel scenario script
#   # ~8a42926f|~29959748                     ; NO
#   ; > ana: |#~8a42926f|{PlayerName}|        Confirmation.No:
#   ; Hey |! What are you doing here?         (texto gestionado: menus y nombres)
#   (aqui va la traduccion; vacia = el juego muestra el ingles)
# Solo se rellenan los huecos: lo que ya venia traducido se respeta.
NANILOC_CAB = re.compile(r"\ufeff?; .*?<[\w\-]+> to .*?<([\w\-]+)> localization document for ['`]([^'`]+)['`]")   # `Menu` en los antiguos
NANILOC_CLAVE = re.compile(r"([\w.\-/]+):[ \t]*")


class HNaniLoc:
    nombre, fmt = "naniloc", FMT_NANILOC

    def parse(self, raw: bytes, path: Path):
        lines, bom = _lineas(raw)
        if lines and not lines[-1].endswith(("\n", "\r")):
            lines[-1] += "\n"
            lines.append("")
        gestionado = bool(lines) and "managed text document" in lines[0]
        slots, textos, hechos = [], [], set()
        fuente: list[str] = []
        for li, line in enumerate(lines[1:], 1):
            body = line.rstrip("\r\n")
            if body.startswith("#"):
                fuente = []
            elif body.startswith(";"):
                if not body.startswith("; > "):   # '; > ' es una nota: quien habla y donde van las variables
                    fuente.append(body[1:].strip())
            elif len(fuente) == 1 and fuente[0]:
                m = NANILOC_CLAVE.match(body) if gestionado else None
                if gestionado and not m:
                    fuente = []
                    continue
                ini = m.end() if m else 0
                if body[ini:].strip():
                    hechos.add(len(textos))
                textos.append(body[ini:] if body[ini:].strip() else fuente[0])
                slots.append((li, ini, len(body), True))
                fuente = []
            elif body.strip():
                fuente = []
        pl = ParsedLineas(lines, slots, textos, bom)
        pl.hechos = hechos
        return pl


_DOCUMENTOS: dict[Path, dict[str, set[str]]] = {}   # carpeta -> documento -> idiomas que trae (se vacia al leer los paquetes)


def _idiomas_documento(carpeta: Path, nombre: str) -> set[str]:
    """Idiomas para los que esta carpeta trae documento de traduccion de 'nombre'."""
    if carpeta not in _DOCUMENTOS:
        d: dict[str, set[str]] = {}
        for p in carpeta.glob("*.txt"):
            with open(p, "rb") as f:
                m = NANILOC_CAB.match(f.read(600).decode("utf-8", "ignore"))
            if m:
                d.setdefault(m.group(2), set()).add(_cod_idioma(m.group(1)))
        _DOCUMENTOS[carpeta] = d
    return _DOCUMENTOS[carpeta].get(nombre, set())


def lineas_con_documento(base: Path) -> dict[str, set[str]]:
    """{guion: identificadores de linea} de los documentos de traduccion al castellano que trae el juego."""
    res: dict[str, set[str]] = {}
    for p in iter_files(base, {".txt"}):
        if p.parent.name != "textassets" or not p.parent.parent.name.endswith(SUFIJO_UNITY):
            continue
        if not NANILOC_CAB.match(_cabecera(p).decode("utf-8", "ignore")):
            continue
        txt = p.read_bytes().decode("utf-8", "ignore")
        m = NANILOC_CAB.match(txt)
        if _cod_idioma(m.group(1)) == "es":
            res.setdefault(m.group(2), set()).update(i.strip() for x in re.findall(r"(?m)^# (.+)$", txt) for i in x.split("|"))
    return res


def _firma_documentos(documentos: dict[str, set[str]]) -> str:
    return hashlib.sha1(repr(sorted((k, sorted(v)) for k, v in documentos.items())).encode("utf-8")).hexdigest()


CLAVES_NEGRAS = {"id", "uid", "guid", "key", "path", "file", "filename", "url", "uri", "type", "class", "tag",
                 "tags", "icon", "image", "sprite", "sound", "music", "bgm", "se", "color", "font", "script",
                 "code", "version", "lang", "language", "locale", "hash", "md5", "sha1", "email", "src", "href",
                 "scene", "next", "target", "event", "action", "command", "function", "method", "variable"}


def parece_identificador(s: str) -> bool:
    """Rutas, ids, hashes, snake_case...: cadenas sin espacios que no son una palabra normal."""
    s = s.strip()
    if TIPO_NET_RE.fullmatch(s):   # 'Naninovel.Commands.AddChoice, Elringus.Naninovel.Runtime, Version=0.0.0.0'
        return True
    if " " in s or CJK_RE.search(s):
        return False
    if re.fullmatch(r"[A-Za-z]+[.!?]?", s) and not re.search(r"[a-z][A-Z]", s):
        return False
    return bool(re.fullmatch(r"[\w.\-/\\:#@$%+=]+", s))


def frase_like(s: str) -> bool:
    s = s.strip()
    if parece_identificador(s):
        return False
    if len(cjk_real(s)) >= 2:  # el japones/chino no lleva espacios: 2-3 caracteres ya son una palabra o frase
        return True
    return len(s) >= 4 and len(re.findall(r"[A-Za-z']+", s)) >= 2


# ---------- 6c. JSON con cada texto en varios idiomas: [{"lang": "en-US", "key": "text", "value": "Hi"}, {"lang": "ja-JP", ...}]
# Se traduce el ingles en su sitio (el juego se pone en ingles) y los demas idiomas no se tocan.
IDIOMAS_JSON_RE = re.compile(rb'"lang"\s*:\s*"en(?:[-_]\w+)?"\s*,\s*(?:"key"\s*:\s*"[^"]*"\s*,\s*)?"value"\s*:\s*"[^"]')


class HIdiomas:
    nombre, fmt = "idiomas", FMT_IDIOMAS

    def parse(self, raw: bytes, path: Path):
        data = _cargar_json(raw)
        slots: list[tuple] = []
        pila = [data]
        while pila:
            n = pila.pop()
            if isinstance(n, dict):
                v, lang = n.get("value"), n.get("lang")
                if (isinstance(v, str) and v.strip() and isinstance(lang, str) and re.fullmatch(r"en(?:[-_]\w+)?", lang)
                        and "/" not in str(n.get("key", ""))):   # con barras, la clave es una imagen
                    slots.append((n, "value"))
            hijos = n.values() if isinstance(n, dict) else n
            pila.extend(reversed([v for v in hijos if isinstance(v, (dict, list))]))
        p = ParsedJson(data, slots, raw.startswith(BOM), raw.count(b"\n") < 3)
        p.hechos = {i for i, t in enumerate(p.textos) if parece_identificador(t)}
        return p


class HGenerico:
    """JSON de estructura desconocida: traduce las cadenas que cuelgan de claves de texto
    descubiertas (frases) o aprendidas en otros juegos. Los huecos dependen SOLO de la clave."""
    nombre, fmt = "generico", FMT_GEN
    claves: set[str] = set()  # en minusculas

    def parse(self, raw: bytes, path: Path):
        data = _cargar_json(raw)
        slots: list[tuple] = []
        claves = self.claves

        def walk(n):
            if isinstance(n, dict):
                for k, v in n.items():
                    if isinstance(k, str) and k.lower() in claves:
                        if isinstance(v, str):
                            if v.strip():
                                slots.append((n, k))
                            continue
                        if isinstance(v, list):
                            for j, x in enumerate(v):
                                if isinstance(x, str):
                                    if x.strip():
                                        slots.append((v, j))
                                elif isinstance(x, (dict, list)):
                                    walk(x)
                            continue
                    if isinstance(v, (dict, list)):
                        walk(v)
            elif isinstance(n, list):
                for x in n:
                    if isinstance(x, (dict, list)):
                        walk(x)

        walk(data)
        p = ParsedJson(data, slots, raw.startswith(BOM), raw.count(b"\n") < 3)
        p.hechos = {i for i, t in enumerate(p.textos) if parece_identificador(t)}
        return p


PO_KEY = re.compile(r'^(msgid_plural|msgid|msgstr(?:\[(\d+)\])?|msgctxt)\s+"(.*)"\s*$')
PO_CONT = re.compile(r'^\s*"(.*)"\s*$')


def _po_escapar(t: str) -> str:
    return re.sub(r'\\.|"', lambda m: '\\"' if m.group(0) == '"' else m.group(0), t)


def _po_bloque(lines: list[str], i: int):
    m = PO_KEY.match(lines[i].rstrip("\r\n"))
    partes, j = [m.group(3)], i + 1
    span = (m.start(3), m.end(3))
    while j < len(lines):
        c = PO_CONT.match(lines[j].rstrip("\r\n"))
        if not c:
            break
        partes.append(c.group(1))
        j += 1
    return m, "".join(partes), j - 1, span, len(partes) == 1


class HPo:
    """gettext .po (Godot, Ren'Py, juegos con Poedit...): rellena los msgstr vacios (o copiados del msgid)."""
    nombre, fmt = "po", FMT_PO

    def parse(self, raw: bytes, path: Path):
        lines, bom = _lineas(raw)
        slots: list[tuple] = []
        textos: list[str] = []
        hechos: set[int] = set()
        cur_id, cur_pl, i = "", None, 0
        while i < len(lines):
            if not PO_KEY.match(lines[i].rstrip("\r\n")):
                i += 1
                continue
            m, txt, fin, span, simple = _po_bloque(lines, i)
            k = m.group(1)
            if k == "msgid":
                cur_id, cur_pl = txt, None
            elif k == "msgid_plural":
                cur_pl = txt
            elif k.startswith("msgstr") and cur_id:
                idx = int(m.group(2)) if m.group(2) else 0
                fuente = cur_pl if (idx > 0 and cur_pl) else cur_id
                if txt == "":
                    if fuente.strip():
                        slots.append((i, span[0], span[1], True))
                        textos.append(fuente)
                elif simple:
                    if txt != fuente:  # ya tiene una traduccion distinta del original: no se toca
                        hechos.add(len(slots))
                    slots.append((i, span[0], span[1], True))
                    textos.append(txt)
            i = fin + 1
        pl = ParsedLineas(lines, slots, textos, bom, _po_escapar)
        pl.hechos = hechos
        return pl


# ---------- 10. Godot: dialogos de scripts .gd ("personaje||texto" dentro de una cadena) y textos de interfaz de .tscn/.tres
#   engine/story/*.gd:   "Rose||Hola, [sfx puerta]¿quien es?"   -> solo se traduce lo que va tras '||' (el personaje no se toca)
#   escenas y recursos:  text = "Nueva partida"  (text, tooltip_text, placeholder_text, title...) en UNA linea
# Se leen las CADENAS del script (con sus comentarios y bloques de triples comillas controlados), no el codigo: el operador || de
# GDScript queda fuera de las comillas, y 'a || b' dentro de una cadena (con espacios) tampoco cuenta como dialogo.
GD_TOKEN = re.compile(r"#[^\n]*|\"\"\"|'''|\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'")
GD_DIALOGO = re.compile(r"\s*([^|\"'\\\n\[\]]{0,40}?)\|\|(.+)")
ESCENA_TEXTO = re.compile(r'^(\s*(?:text|tooltip_text|placeholder_text|title|dialog_text|ok_button_text|cancel_button_text)'
                          r'\s*=\s*")((?:[^"\\]|\\.)*)"\s*$')


def _gd_escapar(t: str) -> str:
    """Una comilla suelta (\" o ') que traiga la traduccion se escapa; lo que ya iba escapado se respeta."""
    return re.sub(r"\\.|[\"']", lambda m: m.group(0) if len(m.group(0)) == 2 else "\\" + m.group(0), t)


class HGodot:
    nombre, fmt = "godot", FMT_GODOT

    @staticmethod
    def reconoce(ext: str, raw: bytes) -> bool:
        if ext == ".gd":
            return b"||" in raw
        return bool(re.search(rb'(?m)^\s*(?:text|tooltip_text|placeholder_text|title|dialog_text|ok_button_text|'
                              rb'cancel_button_text)\s*=\s*"', raw))

    def parse(self, raw: bytes, path: Path):
        lines, bom = _lineas(raw)
        return self._script(lines, bom) if path.suffix.lower() == ".gd" else self._escena(lines, bom)

    @staticmethod
    def _tramos(body: str, bloque: str) -> tuple[list[tuple[int, int]], str]:
        """Tramos (inicio, fin) de una linea que son contenido de cadenas, y el bloque de triples comillas que sigue abierto."""
        tramos: list[tuple[int, int]] = []
        pos = 0
        if bloque:
            fin = body.find(bloque)
            tramos.append((0, len(body) if fin < 0 else fin))
            if fin < 0:
                return tramos, bloque
            pos, bloque = fin + 3, ""
        while True:
            m = GD_TOKEN.search(body, pos)
            if not m or m.group(0)[0] == "#":
                return tramos, ""
            t = m.group(0)
            if t in ('"""', "'''"):
                fin = body.find(t, m.end())
                tramos.append((m.end(), len(body) if fin < 0 else fin))
                if fin < 0:
                    return tramos, t
                pos = fin + 3
            else:
                tramos.append((m.start() + 1, m.end() - 1))
                pos = m.end()

    def _script(self, lines: list[str], bom: bool):
        slots, textos, quien = [], [], []
        bloque = ""
        for li, line in enumerate(lines):
            body = line.rstrip("\r\n")
            if not bloque and "||" not in body and '"""' not in body and "'''" not in body:
                continue
            tramos, bloque = self._tramos(body, bloque)
            for a, b in tramos:
                m = GD_DIALOGO.match(body, a, b)
                if m and not (m.group(2)[0].isspace() or m.group(1)[-1:].isspace()) and any(c.isalpha() for c in m.group(2)):
                    slots.append((li, m.start(2), m.end(2), False))
                    textos.append(m.group(2))
                    quien.append(m.group(1).strip())
        pl = ParsedLineas(lines, slots, textos, bom, _gd_escapar)
        pl.quien = quien
        return pl

    @staticmethod
    def _escena(lines: list[str], bom: bool):
        slots, textos = [], []
        for li, line in enumerate(lines):
            m = ESCENA_TEXTO.match(line.rstrip("\r\n"))
            if m and any(c.isalpha() for c in m.group(2)):
                slots.append((li, m.start(2), m.end(2), False))
                textos.append(m.group(2))
        return ParsedLineas(lines, slots, textos, bom, _po_escapar)


HANDLERS = {"utage": HUtage(), "tsvidiomas": HTsvIdiomas(), "xunity": HXUnity(), "renpy": HRenpy(), "rpgmaker": HRpgMaker(),
            "vntxt": HVnTxt(), "generico": HGenerico(), "po": HPo(), "naninovel": HNaninovel(), "naniloc": HNaniLoc(), "idiomas": HIdiomas(), "godot": HGodot()}


CABECERA_DETECCION = 400_000  # bytes que se leen de un .txt/.po para reconocer su formato (no hace falta el archivo entero)


def _cabecera(path: Path) -> bytes:
    with open(path, "rb") as f:
        return f.read(CABECERA_DETECCION)


_GRANDES_AVISADOS: set[Path] = set()
OMITIDOS: set[str] = set()   # lo que no se ha podido leer o meter en su paquete: la ejecucion no acaba con codigo 0


def _demasiado_grande(path: Path) -> bool:
    """True si el archivo supera --max-texto-mb. Se avisa una sola vez por archivo."""
    tope = CONF["max_texto"]
    tam = path.stat().st_size if tope else 0
    if tam <= tope:
        return False
    if path not in _GRANDES_AVISADOS:
        _GRANDES_AVISADOS.add(path)
        OMITIDOS.add(str(path))
        print(f"  Omitido {path.name}: ocupa {tam / (1 << 20):.0f} MB y el limite es {tope >> 20} MB (--max-texto-mb lo cambia)")
    return True


def detectar(path: Path, base: Path, args, raw: bytes | None = None):
    """Devuelve el handler que sabe leer el archivo, o None. Detecta por extension, nombre y una mirada al contenido
    (si ya se tiene el contenido de un .json se pasa en `raw` para no leerlo dos veces)."""
    ext = path.suffix.lower()
    try:
        rel = path.relative_to(base).parts[:-1]
    except ValueError:
        rel = ()
    relset = {p.lower() for p in rel}
    tipo = getattr(args, "tipo", "auto")
    h = None
    if raw is None and ext in EXTS_TEXTO and _demasiado_grande(path):
        return None
    if ext == ".rpy":
        if relset & {"renpy", "lib", "python-packages"}:
            return None
        h = HANDLERS["renpy"]
    elif ext == ".json":
        if RPGM_EVENTOS.fullmatch(path.name) or path.stem.lower() in RPGM_BD:
            h = HANDLERS["rpgmaker"]  # se reconoce por el nombre: no hace falta abrirlo
        else:
            if raw is None:
                raw = path.read_bytes()
            if es_catalogo(path, raw) or es_esqueleto(raw):
                return None   # catalogo de Addressables de Unity o animaciones: rutas e identificadores, nada que traducir
            if b'"english"' in raw:
                h = HANDLERS["utage"]
            elif len(IDIOMAS_JSON_RE.findall(raw)) >= 5:
                h = HANDLERS["idiomas"]
            elif HGenerico.claves and not relset & {"renpy", "lib", "python-packages"} \
                    and path.name.lower() not in {"manifiesto.json", "package.json", "package-lock.json"}:
                rl = raw.lower()
                if any(b'"' + k.encode("utf-8") + b'"' in rl for k in HGenerico.claves):
                    h = HANDLERS["generico"]
    elif ext == ".po":
        if b"msgid" in (raw[:CABECERA_DETECCION] if raw is not None else _cabecera(path)):
            h = HANDLERS["po"]
    elif ext == ".txt":
        txt = (raw[:CABECERA_DETECCION] if raw is not None else _cabecera(path)).decode("utf-8", "ignore")
        if HTsvIdiomas.cabecera(txt):
            h = HANDLERS["tsvidiomas"]
        elif (len(re.findall(r"(?m)^\s*index\s+\d+", txt)) >= 2
              or len(re.findall(r'(?m)^[ \t]*button[ \t]+\d+[ \t]+"', txt)) >= 2):
            h = HANDLERS["vntxt"]
        elif (m := NANILOC_CAB.match(txt)):
            cod = _cod_idioma(m.group(1))
            h = HANDLERS["naniloc"] if cod == "es" else None   # los documentos de otros idiomas no se tocan...
            if cod.startswith("en") and "managed text document" in txt[:600] and "es" not in _idiomas_documento(path.parent, m.group(2)):
                h = HANDLERS["naninovel"]   # ...salvo los menus en ingles si el juego no trae castellano: se traducen en su sitio
        elif HNaninovel.parece(txt):
            en_ingles = any(c.startswith("en") for c in _idiomas_documento(path.parent, re.sub(r"^-?\d+_", "", path.stem)))
            h = None if CJK_RE.search(txt) and en_ingles else HANDLERS["naninovel"]
        else:
            ls = [l for l in txt.splitlines() if l.strip() and not l.startswith(("//", "#"))][:400]
            if len(ls) >= 3 and sum(1 for l in ls if XU_KV.match(l)) >= 0.6 * len(ls):
                h = HANDLERS["xunity"]
    elif ext in GODOT_TEXTO_EXTS:
        if "addons" not in relset:   # los complementos del editor no son texto del juego
            if raw is None:
                raw = path.read_bytes()
            if HGodot.reconoce(ext, raw):
                h = HANDLERS["godot"]
    if h is None or (tipo != "auto" and h.nombre != tipo):
        return None
    return h



# ============================================================================ CARPETAS DE IDIOMA
CONTENEDORES_IDIOMA = {"tl", "locale", "locales", "lang", "langs", "language", "languages", "i18n", "l10n",
                       "localization", "localisation", "localizations", "translations", "translation", "idiomas"}
ISO_IDIOMAS = {"en", "ja", "jp", "zh", "ko", "fr", "de", "it", "pt", "ru", "ar", "tr", "pl", "nl", "sv", "da", "fi", "no",
               "nb", "cs", "hu", "ro", "uk", "el", "he", "hi", "id", "ms", "th", "vi", "bg", "ca", "hr", "sk", "sl", "sr",
               "fa", "cn", "tw", "kr", "br"}
NOMBRES_IDIOMAS = {"english", "japanese", "chinese", "korean", "french", "german", "italian", "portuguese", "russian",
                   "arabic", "turkish", "polish", "dutch", "swedish", "danish", "finnish", "norwegian", "czech",
                   "hungarian", "romanian", "ukrainian", "greek", "hebrew", "hindi", "indonesian", "malay", "thai",
                   "vietnamese", "bulgarian", "catalan", "croatian", "persian", "schinese", "tchinese", "brazilian"}


def _cod_idioma(nombre: str) -> str:
    """'es' si el nombre es un idioma espanol; el nombre normalizado si es otro idioma; '' si no parece un idioma."""
    n = _sin_acentos(nombre.lower()).replace("_", "-").strip()
    if n in {"es", "esp", "spa", "latam"} or re.match(r"^(es-|spanish|espanol|castellano)", n):
        return "es"
    base = n.split("-")[0]
    if n in NOMBRES_IDIOMAS or base in NOMBRES_IDIOMAS or base in ISO_IDIOMAS or n.startswith(("english", "chinese")):
        return n
    return ""


def idioma_carpeta(p: Path, base: Path) -> str:
    """Idioma al que pertenece un archivo por su ruta (tl/spanish/..., locale/en/..., lang/es.json): 'es', otro codigo, o ''
    si no esta dentro de ninguna carpeta de idioma (es el contenido normal del juego)."""
    try:
        partes = p.relative_to(base).parts
    except ValueError:
        return ""
    for i, x in enumerate(partes[:-1]):
        if x.lower() in CONTENEDORES_IDIOMA:
            sig = partes[i + 1]
            c = _cod_idioma(Path(sig).stem if i + 1 == len(partes) - 1 else sig)
            if c:
                return c
    return ""


def filtrar_por_idioma(rutas: list[Path], base: Path, args) -> list[Path]:
    """Regla para TODOS los juegos: si hay carpeta de espanol (tl/spanish, locale/es...), SOLO se traduce lo que esta dentro
    de ella; el resto (ingles, otros idiomas y el guion base) no se toca. Si hay carpetas de idioma pero ninguna de
    espanol, se deja intactas las de otros idiomas y se trabaja con el contenido normal del juego."""
    if getattr(args, "sin_politica_idiomas", False):
        return rutas
    cods = [idioma_carpeta(r, base) for r in rutas]
    if not any(cods):
        return rutas
    if "es" in cods and getattr(args, "traducir_base", False):
        otros = sorted({c for c in cods if c and c != "es"})
        print("  Idiomas: se traduce la carpeta de espanol Y el guion base (game/story, etc.)"
              + (f"; se dejan intactos: {', '.join(otros)}" if otros else ""))
        return [r for r, c in zip(rutas, cods) if c in ("es", "")]
    if "es" in cods:
        otros = sorted({c for c in cods if c and c != "es"})
        print("  Idiomas: hay carpeta de espanol -> solo se traduce esa"
              + (f"; se dejan intactos: {', '.join(otros)} y el guion base" if otros else " (el guion base queda intacto)"))
        return [r for r, c in zip(rutas, cods) if c == "es"]
    otros = sorted({c for c in cods if c})
    print(f"  Idiomas: hay carpetas de {', '.join(otros)} pero ninguna de espanol; se dejan intactas y se traduce el juego base "
          f"(si quieres una carpeta de espanol, crea tl/spanish con: renpy translate spanish)")
    return [r for r, c in zip(rutas, cods) if not c]


RP_LIT = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|#.*')
RP_LIT_SALTAR = re.compile(r"^\s*(?:image|scene|show|hide|play|queue|stop|voice|with|jump|call|label|transform|style|old|new|translate)\b")
RP_LIT_NO_TEXTO = re.compile(r"/|\.(?:png|jpe?g|webp|webm|ogg|mp3|wav|ttf|otf|rpy|rpyc)\b|\\u|\\x|==|!=|<=|>=|\b\w+_\w+\b|\w\(|\$|\bnot\s+[\w.]+(?:\[|\(|\.\w)|;", re.I)


def literales_python(src: str):
    """Cadenas "..." de un .rpy que parecen frases (p. ej. los dialogos guardados en listas/tuplas de Python, que el
    analizador normal no lee). Solo se usan para anadir traducciones a tl/ (old/new): el codigo del juego no se toca."""
    for linea in src.splitlines():
        if '"""' in linea or RP_LIT_SALTAR.match(linea):
            continue
        for m in RP_LIT.finditer(linea):
            tok = m.group(0)
            if tok[0] == "#":
                break
            if tok[0] != '"':
                continue
            if es_frase_py(tok[1:-1], linea[:m.start()]):
                yield tok[1:-1]


FALTANTES_TL = "omnibus_faltantes.rpy"


def completar_tl_renpy(base: Path, args, dry: bool) -> int:
    """Compara el guion base de Ren'Py con la carpeta de espanol (tl/spanish) y anade a esta, en omnibus_faltantes.rpy,
    un bloque 'translate <idioma> strings' con old "<frase en ingles>" / new "" para cada frase que le falta. El
    flujo normal rellena luego esos new "" (el guion base no se toca). Devuelve cuantas frases nuevas se han anadido."""
    if getattr(args, "sin_politica_idiomas", False) or getattr(args, "no_completar_tl", False):
        return 0

    def motor(x: Path) -> bool:
        partes = x.relative_to(base).parts
        return len(partes) > 1 and partes[0].lower() in {"renpy", "lib"}

    rpys = [x for x in iter_files(base, {".rpy"}) if not motor(x)]
    es = [x for x in rpys if idioma_carpeta(x, base) == "es"]
    if not es:
        return 0
    # Carpeta de espanol (game/tl/spanish) e identificador del idioma tal como lo usa Ren'Py.
    partes = es[0].relative_to(base).parts
    k = next(i for i, x in enumerate(partes[:-1]) if x.lower() in CONTENEDORES_IDIOMA)
    carpeta = base.joinpath(*partes[:k + 2])
    lang = partes[k + 1]
    existentes: set[str] = set()
    for x in es:
        try:
            txt = x.read_text(encoding="utf-8-sig", errors="ignore")
        except OSError:
            continue
        for l in txt.splitlines():
            mo = RP_OLD.match(l)
            if mo:
                existentes.add(mo.group(1))
            elif l.lstrip().startswith("#") and not getattr(args, "faltantes_estricto", False):
                # originales de los bloques translate <idioma> <id> (con --faltantes-estricto no cuentan: el id puede no coincidir)
                existentes.update(re.findall(r'"((?:[^"\\]|\\.)*)"', l))
        m_lang = re.search(r"^translate\s+(\w+)\s+strings\s*:", txt, re.M)
        if m_lang:
            lang = m_lang.group(1)
    h = HRenpy()
    nuevos: dict[str, list[str]] = {}
    vistos = set(existentes)
    n_arch = n_txt = n_cub = n_err = n_py = 0
    for x in rpys:
        if idioma_carpeta(x, base) == "es" or x.name.lower() in HRenpy.ARCHIVOS_IGNORADOS:
            continue
        rel = x.relative_to(base).parts
        if any(c.lower() in CONTENEDORES_IDIOMA for c in rel[:-1]):
            continue  # otras carpetas de idioma (p. ej. tl/portugeuse): no son guion base
        try:
            textos = h.parse(x.read_bytes(), x).textos
        except Exception:
            n_err += 1
            continue
        n_arch += 1
        for t in textos:
            n_txt += 1
            limpio = h.fmt.sin(t).strip()
            if t in vistos:
                n_cub += 1
            if t in vistos or not limpio or parece_ininteligible(limpio):
                continue
            if necesita_traduccion(t, h.fmt) and ingles_evidente(limpio):
                vistos.add(t)
                nuevos.setdefault("/".join(rel), []).append(t)
        if not getattr(args, "sin_textos_python", False):
            try:
                src = x.read_bytes().decode("utf-8-sig", errors="ignore")
            except OSError:
                src = ""
            for t in literales_python(src):
                limpio = h.fmt.sin(t).strip()
                if t in vistos or not limpio or parece_ininteligible(limpio):
                    continue
                if necesita_traduccion(t, h.fmt) and ingles_evidente(limpio):
                    vistos.add(t)
                    n_py += 1
                    nuevos.setdefault("/".join(rel), []).append(t)
    total = sum(map(len, nuevos.values()))
    print(f"  Comparacion guion base vs {carpeta.relative_to(base).as_posix()}: {n_arch} archivos base leidos"
          f"{f' ({n_err} con error al leerlos)' if n_err else ''}, {n_txt} textos, {n_cub} ya presentes en espanol, "
          f"{total} faltan" + (f" ({n_py} de ellos estan dentro de codigo Python: listas, tuplas...)" if n_py else ""))
    if not total:
        return 0
    destino = carpeta / FALTANTES_TL
    print(f"  Guion base vs {carpeta.relative_to(base).as_posix()}: faltan {total} frases en {len(nuevos)} archivos"
          + (" (dry-run: no se escribe nada)" if dry else f" -> se anaden a {destino.relative_to(base).as_posix()}"))
    if dry:
        return total
    previo = destino.read_text(encoding="utf-8-sig") if destino.exists() else ""
    ls = [previo.rstrip("\n")] if previo.strip() else \
        ["# Generado por traductor_omnibus: frases del guion base que faltaban en esta carpeta de idioma."]
    ls += ["", f"translate {lang} strings:"]
    for f, ts in nuevos.items():
        ls += ["", f"    # {f}"]
        for t in ts:
            ls += [f'    old "{t}"', '    new ""', ""]
    escritura_atomica(destino, ("\n".join(ls).rstrip("\n") + "\n").encode("utf-8"))
    return total



def _ini_leer(txt: str) -> dict[str, dict[str, str]]:
    sec, d = "", {}
    for l in txt.splitlines():
        l = l.strip()
        if not l or l.startswith((";", "#")):
            continue
        if l.startswith("[") and "]" in l:
            sec = l[1:l.index("]")]
            d.setdefault(sec, {})
        elif "=" in l and sec:
            k, v = l.split("=", 1)
            d[sec][k.strip()] = v.split(";")[0].strip()
    return d


def _ini_poner(txt: str, sec: str, clave: str, valor: str) -> str:
    """Cambia (o anade) clave=valor dentro de [sec] sin tocar el resto del archivo (comentarios incluidos)."""
    lineas = txt.splitlines(keepends=True)
    en, ult = False, -1
    for i, l in enumerate(lineas):
        st = l.strip()
        if st.startswith("["):
            if en:
                break
            en = st.lower() == f"[{sec.lower()}]"
            if en:
                ult = i
        elif en:
            ult = i
            if re.match(rf"\s*{re.escape(clave)}\s*=", l, re.I):
                resto = l.split(";", 1)[1] if ";" in l else ""
                fin = "\r\n" if l.endswith("\r\n") else "\n"
                lineas[i] = f"{clave}={valor}" + (f"                  ;{resto.rstrip()}" if resto else "") + fin
                return "".join(lineas)
    if ult >= 0:
        fin = "\r\n" if "\r\n" in txt else "\n"
        if not lineas[ult].endswith(("\n", "\r")):
            lineas[ult] += fin
        lineas.insert(ult + 1, f"{clave}={valor}{fin}")
        return "".join(lineas)
    return txt


def _idioma_origen_xunity(archivos: list[Path]) -> str:
    kana = han = hangul = lat = 0
    for f in archivos[:6]:
        try:
            for l in f.read_text(encoding="utf-8-sig", errors="ignore").splitlines()[:400]:
                k = l.split("=", 1)[0]
                kana += len(re.findall(r"[\u3040-\u30ff]", k))
                han += len(re.findall(r"[\u4e00-\u9fff]", k))
                hangul += len(re.findall(r"[\uac00-\ud7af]", k))
                lat += len(re.findall(r"[A-Za-z]", k))
        except OSError:
            continue
    if kana > 5:
        return "ja"
    if hangul > 5 and hangul > han:
        return "ko"
    if han > 5 and han > lat // 4:
        return "zh-CN"
    return "en"


def revisar_xunity(base: Path, args, dry: bool) -> int:
    """XUnity.AutoTranslator solo lee la carpeta del idioma que pone su AutoTranslatorConfig.ini (Language=). Si el .ini
    dice otro idioma (o la carpeta de traducciones no es la que lee), el juego sigue sin traducirse aunque los .txt
    esten perfectos. Aqui se comprueba y, si hace falta, se corrige (con copia .bak). Devuelve cuantos arreglos hizo."""
    if getattr(args, "xunity_no_tocar", False):
        return 0
    inis = [x for x in iter_files(base, {".ini"})
            if x.name.lower() in ("autotranslatorconfig.ini", "config.ini") and "autotranslator" in x.as_posix().lower()]
    if not inis:
        return 0
    arreglos = 0
    for ini in inis:
        try:
            raw_ini = ini.read_bytes()   # en bytes: se conservan los saltos de linea (CRLF) y el BOM del original
            txt = raw_ini.decode("utf-8-sig", errors="replace")
        except OSError:
            continue
        cfg = _ini_leer(txt)
        gen, fic = cfg.get("General", {}), cfg.get("Files", {})
        if "Language" not in gen:
            continue
        lang, desde = gen.get("Language", ""), gen.get("FromLanguage", "")
        print(f"  [xunity] {ini.relative_to(base).as_posix()}: Language={lang or '(vacio)'}, FromLanguage={desde or '(vacio)'}")
        # carpeta donde el plugin busca traducciones
        dir_cfg = (fic.get("Directory") or "Translation").replace("{Lang}", "es").replace("{lang}", "es").replace("\\", "/")
        raiz = ini.parent.parent if ini.parent.name.lower() == "config" else ini.parent
        cands = [raiz / dir_cfg, ini.parent / dir_cfg, raiz.parent / dir_cfg]
        carpeta = next((c for c in cands if c.is_dir()), None)
        txts = [x for x in iter_files(base, {".txt"}) if "translation" in {q.lower() for q in x.relative_to(base).parts[:-1]}]
        otros = sorted({x.parent for x in txts if carpeta is None or carpeta not in (x.parent, *x.parents)})
        if lang.lower() not in ("es", "es-es", "spanish"):
            print(f"     AVISO: el plugin traduce a '{lang}', no a espanol: no usara las traducciones en castellano.")
            if not dry:
                hacer_backup(ini, raw_ini, args)
                txt2 = _ini_poner(txt, "General", "Language", "es")
                if not desde or desde.lower() == "auto":
                    o = _idioma_origen_xunity(txts)
                    txt2 = _ini_poner(txt2, "General", "FromLanguage", o)
                    print(f"     FromLanguage estaba en '{desde or 'vacio'}': se pone '{o}' (segun el texto de los .txt).")
                escritura_atomica(ini, (BOM if raw_ini.startswith(BOM) else b"") + txt2.encode("utf-8"))
                print("     CORREGIDO: Language=es (copia del .ini original en .bak). Reinicia el juego para que lo lea.")
                arreglos += 1
        elif not desde or desde.lower() == "auto":
            print("     AVISO: FromLanguage vacio/auto: con japones es mejor fijarlo (ja) para que el plugin reconozca el texto.")
        if carpeta is None:
            print(f"     AVISO: no existe la carpeta de traducciones '{dir_cfg}' que lee el plugin (se crea al abrir el juego una vez).")
        elif otros:
            print("     AVISO: hay .txt de traduccion fuera de la carpeta que lee el plugin (" + ", ".join(
                o.relative_to(base).as_posix() for o in otros[:3]) + "): XUnity no los cargara. Mueve ahi los que quieras usar.")
    return arreglos


REPARADOS_TXT = "reparados.txt"
ERR_RPY_RES = (re.compile(r'(game/[^"\s<>:]+?\.rpy)"?,? line (\d+)'), re.compile(r'(game/[^"\s<>:]+?\.rpy):(\d+)'))


def archivos_reparados(base: Path) -> set[str]:
    try:
        return {l.strip() for l in (base / ESTADO_DIR / REPARADOS_TXT).read_text(encoding="utf-8").splitlines() if l.strip()}
    except OSError:
        return set()


def reparar_desde_traceback(base: Path, dry: bool = False) -> int:
    """Auto-reparacion: lee traceback.txt / log.txt del juego, y si el error esta en un .rpy que este programa modifico
    (tiene .bak), lo devuelve a como estaba: el archivo entero si es del guion base; solo las lineas cercanas si es de
    tl/. Ese archivo se apunta en reparados.txt para que no se vuelva a traducir hasta que lo quites de ahi."""
    txt = ""
    for n in ("traceback.txt", "log.txt", "errors.txt"):
        try:
            txt += (base / n).read_text(encoding="utf-8", errors="replace") + "\n"
        except OSError:
            continue
    hallados: dict[str, set[int]] = {}
    for rx in ERR_RPY_RES:
        for ruta, n in rx.findall(txt):
            hallados.setdefault(ruta.replace("\\", "/"), set()).add(int(n))
    hechos = 0
    for rel, lineas in sorted(hallados.items()):
        p = base / rel
        bak = ultima_copia(p)
        if not p.exists() or not bak.exists():
            continue
        try:
            braw, raw = bak.read_bytes(), p.read_bytes()
        except OSError:
            continue
        if braw == raw:
            continue  # ya esta como el original: el error no lo causo una traduccion de este archivo
        parte_tl = any(x.lower() in CONTENEDORES_IDIOMA for x in Path(rel).parts[:-1])
        bl, _ = _lineas(braw)
        cl, _ = _lineas(raw)
        if parte_tl and len(bl) == len(cl):
            tocadas = [i for i in range(len(cl)) if bl[i] != cl[i] and any(abs(i + 1 - n) <= 2 for n in lineas)]
            if not tocadas:
                continue
            print(f"  [auto-reparacion] {rel}: {len(tocadas)} lineas cerca del error vuelven a su .bak")
            if not dry:
                for i in tocadas:
                    cl[i] = bl[i]
                _guardar_rpy(p, cl, raw)
        else:
            print(f"  [auto-reparacion] {rel}: el juego fallo en la linea {min(lineas)}; el archivo vuelve a su .bak"
                  + (" (dry-run: no se toca nada)" if dry else ""))
            if not dry:
                escritura_atomica(p, braw)
                try:
                    (base / ESTADO_DIR).mkdir(exist_ok=True)
                    with (base / ESTADO_DIR / REPARADOS_TXT).open("a", encoding="utf-8") as f:
                        f.write(rel + "\n")
                except OSError:
                    pass
        hechos += 1
    return hechos


def archivos_texto(base: Path, args) -> list[tuple[Path, object, bytes | None]]:
    res = []
    def es_motor(x: Path) -> bool:  # carpetas del motor de Ren'Py en la raiz del juego: jamas se traducen
        partes = x.relative_to(base).parts
        return len(partes) > 1 and partes[0].lower() in {"renpy", "lib"}

    cand = [x for x in iter_files(base, EXTS_TEXTO)
            if not es_motor(x) and not es_archivo_propio(x, base)]
    repar = archivos_reparados(base)
    if repar:
        cand = [x for x in cand if x.relative_to(base).as_posix() not in repar]
    for p in filtrar_por_idioma(cand, base, args):
        if args.solo and args.solo.lower() not in p.name.lower():
            continue
        try:
            h = detectar(p, base, args)
        except OSError:
            OMITIDOS.add(str(p))
            continue
        if h is not None:
            res.append((p, h, None))  # el contenido se vuelve a leer al procesar (no se acumula en memoria)
    return res


# ============================================================================ APRENDIZAJE
def _acumular(stats: dict, muestras: dict, k: str, v: str) -> None:
    if not v.strip():
        return
    st = stats.setdefault(k.lower(), [0, 0])
    st[0] += 1
    if frase_like(v):
        st[1] += 1
        m = muestras.setdefault(k.lower(), [])
        if len(m) < 3:
            m.append(v.strip()[:70])


def descubrir_json(base: Path, args, mem: Memoria, dry: bool) -> dict:
    """Mira los .json que ningun formato conocido reconoce y averigua que claves contienen frases.
    Aprende: una clave aceptada en un juego se acepta con menos pruebas en los siguientes."""
    HGenerico.claves = set()
    if args.tipo not in ("auto", "generico"):
        return {}
    forz = {k.strip().lower() for k in args.claves_json.split(",") if k.strip()}
    ign = {k.strip().lower() for k in args.ignorar_claves.split(",") if k.strip()}
    stats: dict[str, list[int]] = {}
    muestras: dict[str, list[str]] = {}
    sin_args = argparse.Namespace(tipo="auto")
    todos_json = iter_files(base, {".json"})
    print(f"Buscando claves de texto en {len(todos_json)} archivos .json (puede tardar unos minutos)...")
    for i_j, p in enumerate(todos_json, 1):
        if i_j % 2000 == 0:
            print(f"  ...{i_j}/{len(todos_json)}", flush=True)
        if p.name.lower() in {"manifiesto.json", "package.json", "package-lock.json", "tsconfig.json"}:
            continue
        try:
            if p.stat().st_size > MAX_JSON_DESCUBRIR:
                continue
            raw = p.read_bytes()
            if es_catalogo(p, raw) or es_esqueleto(raw):
                continue
            h = detectar(p, base, sin_args, raw)
            if h is not None:
                continue
            data = _cargar_json(raw)
        except Exception:
            continue
        pila = [data]
        while pila:
            x = pila.pop()
            if isinstance(x, dict):
                for k, v in x.items():
                    if isinstance(v, str):
                        _acumular(stats, muestras, str(k), v)
                    elif isinstance(v, list):
                        for e in v:
                            if isinstance(e, str):
                                _acumular(stats, muestras, str(k), e)
                            elif isinstance(e, (dict, list)):
                                pila.append(e)
                    elif isinstance(v, dict):
                        pila.append(v)
            elif isinstance(x, list):
                pila.extend(e for e in x if isinstance(e, (dict, list)))
    sabidas = set(mem.perfil_juego) | set(mem.claves_glob)
    acept: set[str] = set()
    dudosas: dict[str, tuple[int, int]] = {}
    for k, (n, f) in stats.items():
        if k in ign or k in CLAVES_NEGRAS:
            continue
        r = f / n if n else 0
        if k in forz or (f >= 5 and r >= 0.8) or (k in sabidas and f >= 2 and r >= 0.6):
            acept.add(k)
        elif f >= 3 and r >= 0.4:
            dudosas[k] = (n, f)
    acept |= {k for k in mem.perfil_juego if k not in ign} | forz
    HGenerico.claves = acept
    if acept:
        print("  JSON de estructura propia: claves con texto -> " + ", ".join(
            f"{k}({stats.get(k, [0, 0])[1]})" + ("*" if k in mem.claves_glob and k not in mem.perfil_juego else "")
            for k in sorted(acept)))
        if any(k in mem.claves_glob and k not in mem.perfil_juego for k in acept):
            print("  (* = clave ya aprendida en otros juegos)")
        for k in sorted(acept)[:6]:
            for m in muestras.get(k, [])[:1]:
                print(f"      {k}: {m}")
        print("  Si alguna clave no es texto de juego: --ignorar-claves clave1,clave2")
    if dudosas:
        print("  Claves dudosas (no se traducen): " + ", ".join(f"{k}({f}/{n})" for k, (n, f) in sorted(dudosas.items())[:12])
              + "  -> usa --claves-json si son texto")
    if not dry and acept:
        nuevas = acept - set(mem.perfil_juego)
        for k in nuevas:
            mem.claves_glob[k] = mem.claves_glob.get(k, 0) + 1
        mem.perfil_juego = sorted(acept)
        mem.guardar()
    return {"dudosas": dudosas, "muestras": muestras}


def aprender_correcciones(base: Path, ctx: Ctx, dry: bool) -> int:
    """Compara lo que escribio la herramienta con lo que hay ahora en los archivos. Si has corregido a mano una
    frase, esa version pasa a ser la oficial: se guarda, se propaga a todos los archivos donde salga igual
    y se usa como ejemplo/estilo para lo que quede por traducir."""
    mem = ctx.mem
    if not mem.reg:
        return 0
    nuevas: dict[str, tuple[str, str]] = {}
    for rel, ent in list(mem.reg.items()):
        p, h = base / rel, HANDLERS.get(ent.get("h"))
        if h is None or not p.is_file():
            continue
        try:
            raw, bak = p.read_bytes(), ultima_copia(p)
            if bak.is_file() and bak.read_bytes() == raw:  # devuelto entero a su copia: no es una correccion
                if not dry:
                    mem.reg.pop(rel)
                continue
            parsed = h.parse(raw, p)
        except Exception:
            continue
        if parsed is None or len(parsed.textos) != ent["n"]:
            continue
        # Juego actualizado: sin su .bak, o con la mayoria de lo traducido otra vez en el original, no es el archivo que
        # escribio la herramienta. Lo que cambio el desarrollador NO son correcciones tuyas.
        devueltos = sum(1 for si, (o, w) in ent["e"].items() if o != w and parsed.textos[int(si)] == o)
        if (not bak.is_file() and not ctx.args.no_backup) or (len(ent["e"]) >= 2 and 2 * devueltos >= len(ent["e"])):
            if not dry:
                mem.reg.pop(rel)
            continue
        for si, (o, w) in list(ent["e"].items()):
            cur = parsed.textos[int(si)]
            if cur == w:
                continue
            if cur == o:
                ent["e"].pop(si)
                continue
            if not cur.strip() or (necesita_traduccion(cur, h.fmt) and ingles_evidente(h.fmt.sin(cur).strip())):
                continue  # una frase en ingles nunca es una correccion tuya
            if h.fmt.tags(cur) != h.fmt.tags(o) or protegidos_perdidos(o, cur):
                ctx.log.append(f"{rel}\tcorreccion tuya no aprendida (cambia etiquetas o nombres protegidos)\t{cur[:120]}")
                continue
            nuevas[o] = (w, cur)
    if not nuevas:
        return 0
    if dry:
        print(f"  {len(nuevas)} correcciones tuyas detectadas (dry-run: no se aprenden)")
        return len(nuevas)
    for o, (w, c) in nuevas.items():
        mem.propias[o] = c
        ctx.cache[o] = c
        ctx.values.add(c)
        mem.anadir_ejemplo(o, c)
        mem.aprender_estilo(w, c)
    propagadas = archivos = 0
    for rel, ent in mem.reg.items():
        afectados = {int(si): nuevas[o] for si, (o, w) in ent["e"].items() if o in nuevas and w == nuevas[o][0]}
        if not afectados:
            continue
        p, h = base / rel, HANDLERS.get(ent.get("h"))
        if h is None or not p.is_file():
            continue
        try:
            raw = p.read_bytes()
            parsed = h.parse(raw, p)
        except Exception:
            continue
        if parsed is None or len(parsed.textos) != ent["n"]:
            continue
        nuevos = list(parsed.textos)
        cambio = 0
        for i, (w, c) in afectados.items():
            if nuevos[i] == w:
                nuevos[i] = c
                cambio += 1
            if nuevos[i] == c:
                ent["e"][str(i)][1] = c
        if cambio:
            hacer_backup(p, raw, ctx.args)
            escritura_atomica(p, parsed.render(nuevos))
            inf = verificar(p, h, parsed, parsed.textos)
            if inf["criticos"]:
                escritura_atomica(p, raw)
                ctx.log.append(f"{rel}\tno se pudo propagar tu correccion (verificacion)\t{inf['criticos'][0]}")
                continue
            propagadas += cambio
            archivos += 1
    ctx.guardar_cache()
    mem.guardar()
    print(f"  Aprendidas {len(nuevas)} correcciones tuyas; propagadas a {propagadas} frases en {archivos} archivos mas.")
    return len(nuevas)


def _huella(t: str) -> str:
    return hashlib.sha1(t.encode("utf-8")).hexdigest()[:12]


def repasar(path: Path, handler, ctx: Ctx, idx: int, total: int, modo: str, dry: bool) -> dict | None:
    """Revisa lo YA traducido (sin necesitar .bak). Usa el ingles guardado en la cache cuando existe.
    modo 'malas': solo lineas con errores detectables; 'todo': el modelo repasa todas."""
    mem = ctx.mem
    raw = path.read_bytes()
    try:
        parsed = handler.parse(raw, path)
    except Exception as e:
        OMITIDOS.add(str(path))
        print(f"[{idx}/{total}] Omitido {path.name}: {e}")
        return None
    if parsed is None or not parsed.textos:
        return None
    fmt, textos = handler.fmt, parsed.textos
    quien = getattr(parsed, "quien", None) or None
    inv = ctx.inversa()
    cand: list[tuple[int, str, str | None, str, list[str]]] = []  # (i, texto, original, hablante, problemas)
    for i, t in enumerate(textos):
        plano = fmt.sin(t).strip()
        if (len(plano) < 3 or not any(c.isalpha() for c in plano) or parece_identificador(t)
                or necesita_traduccion(t, fmt)):
            continue  # vacio, id, o aun en ingles (eso lo traduce la ejecucion normal)
        o = inv.get(t)
        who = quien[i] if quien and i < len(quien) else ""
        ps = detectar_problemas(t, o, mem.genero(who) if who else "")
        if o:
            ps += [f"glosario: {a} => {b}" for a, b in mem.glos_viola(fmt.sin(o), t)]
            ps += [f"nombre alterado: {n}" for n in mem.nombres_perdidos(fmt.sin(o), t)]
        if modo == "malas" and ps:
            cand.append((i, t, o, who, ps))
        elif modo == "todo" and (ps or _huella(t) not in mem.rep):
            cand.append((i, t, o, who, ps))
    if not cand:
        return None
    print(f"[{idx}/{total}] {path.name} [{handler.nombre}]: {len(cand)} lineas a repasar"
          + (f" ({sum(1 for c in cand if c[2])} con su ingles recuperado)" if inv else ""))
    if dry:
        for i, t, o, who, ps in cand[: ctx.args.muestra or 0]:
            print(f"      · {(who + ' | ') if who else ''}{t[:100]}  <- {'; '.join(ps)[:80] or 'repaso general'}")
        return {"cambios": 0, "restantes": len(cand), "motivos": [], "restaurado": False}

    hechos_rev: dict[str, str] = {}

    def actual(i: int) -> str:
        return hechos_rev.get(textos[i], textos[i])

    def contexto(a: int, b: int):
        ant, des = contexto_doc(textos, actual, fmt, a, b, quien)
        if len(ant) < CTX_ANTES and ctx.cola:
            ant = ctx.cola[-(CTX_ANTES - len(ant)):] + ant
        return ant, des

    nuevos = list(textos)
    sin_arreglar = 0
    for i, t, o, who, ps in cand:
        if t in hechos_rev:
            nuevos[i] = hechos_rev[t]
            continue
        gen = mem.genero(who) if who else ""
        antes, despues = contexto(i, i)
        masked, tokens, pre, post = mask(t, fmt)
        if not masked.strip():
            continue
        guia = mem.guia([o or t]) + mem.personajes_guia([o or t] + antes + despues + ([who] if who else []), [who])
        gl = (f"The speaker of THIS line is {mem.desc_hablante(who)}. First-person words must agree with the speaker.\n\n"
              if who and who != "Nar" else "")
        om = mask(o, fmt)[0] if o else None
        nuevo = None

        def problemas(x: str) -> list[str]:  # los mismos criterios que han hecho candidata a la linea
            res = detectar_problemas(x, o, gen)
            if o:
                res += [f"glosario: {a} => {b}" for a, b in mem.glos_viola(fmt.sin(o), x)]
                res += [f"nombre alterado: {n}" for n in mem.nombres_perdidos(fmt.sin(o), x)]
            return res

        rev = limpiar_salida(masked, ctx.tr.revisar(om, masked, antes, despues, guia + gl))
        if (rev and motivo_invalido(masked, tokens, rev, fmt) is None and 0.5 * len(masked) <= len(rev) <= 1.8 * len(masked)):
            cand_t = unmask(rev, tokens, pre, post)
            if (len(problemas(cand_t)) <= (0 if modo == "malas" else len(ps))
                    and not (o and CONF["estricto"] and problemas_graves(o, cand_t))):
                nuevo = cand_t
        if nuevo is None and o and ps:  # segundo intento: retraducir desde el ingles con todas las guias
            final, aviso = resolver(ctx, o, fmt, mask(o, fmt), None, antes, despues, guia, gen, gl)
            if final and not problemas(final):
                nuevo = final
        if nuevo is None:
            if ps:
                sin_arreglar += 1
                ctx.log.append(f"{path.name}\trepasar: sin arreglar ({'; '.join(ps)[:100]})\t{t[:160]}")
            mem.rep.add(_huella(t))
            continue
        mem.rep.add(_huella(nuevo))
        if o:
            mem.dificiles.pop(o[:160], None)  # ya corregido: deja de ser un texto dificil
        if nuevo != t:
            hechos_rev[t] = nuevo
            nuevos[i] = nuevo
    cambios = sum(1 for a, b in zip(textos, nuevos) if a != b)
    restaurado = False
    if cambios:
        hacer_backup(path, raw, ctx.args)  # sin .bak previo, guarda la traduccion anterior como copia de seguridad
        escritura_atomica(path, parsed.render(nuevos))
        inf = verificar(path, handler, parsed, textos)
        if inf["criticos"]:
            escritura_atomica(path, raw)
            restaurado = True
            for m in inf["criticos"]:
                ctx.log.append(f"{path.name}\tERROR DE VERIFICACION (repasar)\t{m}")
        else:
            if inf["alteradas"]:
                for i in inf["alteradas"]:
                    nuevos[i] = textos[i]
                cambios -= len(inf["alteradas"])
                escritura_atomica(path, parsed.render(nuevos))
            for i, (a, b) in enumerate(zip(textos, nuevos)):
                if a != b:
                    o = inv.get(a)
                    if o:
                        ctx.cache[o] = b
                        ctx.values.add(b)
            ctx.guardar_cache()
            mem.registrar(path.relative_to(ctx.base).as_posix(), handler.nombre, textos, nuevos, path.read_bytes())
    mem.guardar()
    actualizar_cola(ctx, textos, lambda i: nuevos[i], fmt, quien)
    print("   -> " + ("VERIFICACION FALLIDA: archivo restaurado" if restaurado else
                      f"{cambios} lineas corregidas" + (f", {sin_arreglar} sin poder arreglar (ver fallos.log)" if sin_arreglar else "")))
    return {"cambios": 0 if restaurado else cambios, "restantes": sin_arreglar, "motivos": [], "restaurado": restaurado}


# Contracciones cortadas por el apostrofe, interjecciones, y nombres que SI se traducen (Japan->Japon, Earth->Tierra...):
# no son nombres que haya que conservar tal cual
INTERJECCIONES = {"hmm", "hm", "mm", "mmm", "sigh", "heh", "hehe", "haha", "huh", "ugh", "ahh", "ahem", "pfft", "tsk", "gah",
                  "geez", "yikes", "whoa", "wow", "ooh", "oooh", "aww", "awww", "nyaa", "nya", "phew", "hah", "tch", "eep",
                  "eek", "hnng", "nngh", "mhm", "uhh", "umm", "err", "welp", "psst", "pssh", "shh", "shhh", "gulp"}
STOP_NOMBRES_EXTRA = {"Isn", "Didn", "Doesn", "Aren", "Wasn", "Weren", "Wouldn", "Couldn", "Shouldn", "Haven", "Hasn", "Hadn",
                      "Ain", "Won", "Mustn", "Needn", "Whaddya", "Gonna", "Wanna", "Gotta", "Indeed", "Goodnight", "Goodbye",
                      "Japan", "Tokyo", "Earth", "Jesus", "Christ", "America", "American", "Americans", "Autumn", "Academy",
                      "Compatibility", "Japanese", "English", "Spanish", "French", "German", "Chinese", "Korean", "European",
                      "Europe", "Asia", "Africa", "Heaven", "Hell", "God", "Lord", "Santa", "Christmas", "Halloween"}
STOP_NOMBRES = {"The", "This", "That", "These", "Those", "There", "Then", "What", "When", "Where", "Why", "How", "Who",
                "But", "And", "Not", "You", "Your", "She", "He", "They", "We", "His", "Her", "Its", "Our", "Their",
                "Yes", "Oh", "Well", "Now", "Just", "Maybe", "Please", "Thanks", "Sorry", "Hey", "Hello", "Mom", "Dad",
                "Sir", "Miss", "Mrs", "Still", "Even", "Only", "Not", "Let", "Don", "Can", "Did", "Does", "Are", "Was",
                "Were", "Everyone", "Someone", "Nobody", "Everybody", "Anyone", "Have", "Had", "Has", "Will", "Would", "Could", "Should", "Okay",
                # castellano (las carpetas tl/spanish ya vienen en espanol)
                "Vale", "Mira", "Joder", "Venga", "Bueno", "Hola", "Oye", "Claro", "Gracias", "Dios", "Pues",
                "Anda", "Eh", "Ah", "Sí", "No", "Ya", "Qué", "Cómo", "Por", "Para", "Pero", "Eso", "Esto", "Tú",
                "Yo", "Él", "Ella", "Entonces", "Perdón", "Señor", "Señora", "Hostia", "Mierda", "Tío", "Tía",
                "Adiós", "Buenos", "Buenas", "Uf", "Vaya", "Dime", "Espera", "Tranquilo", "Tranquila", "Lo", "La",
                "El", "Los", "Las", "Un", "Una", "Si", "Aquí", "Ahora", "Ni", "Mi", "Tu", "Te", "Me", "Se"}
NO_NOMBRES = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "January", "February",
              "March", "April", "May", "June", "July", "August", "September", "October", "November", "December",
              "Sir", "Miss", "Mrs", "Mister", "Lord", "Lady", "King", "Queen", "Prince", "Princess", "Doctor", "Professor",
              "Teacher", "Captain", "General", "Master", "Father", "Mother", "Sister", "Brother", "Uncle", "Aunt",
              "Grandma", "Grandpa", "God", "Christmas", "English", "Japanese", "Spanish", "Chapter", "Part", "Day",
              "Night", "Morning", "Good", "Bad", "Great", "New", "Old", "Big", "Little", "Dear", "Poor", "Holy",
              "Dark", "Light", "Please", "Thank", "Sorry", "Welcome", "Goodbye", "Congratulations",
              # palabras de menus e interjecciones que van con mayuscula inicial pero NO son nombres
              "Delete", "Save", "Load", "Cancel", "Back", "Close", "Quit", "Start", "Exit", "Continue", "Return", "Select",
              "Confirm", "Reset", "Default", "Volume", "Cache", "Data", "Settings", "Options", "Config", "Yes", "No", "Next",
              "Skip", "Auto", "Log", "Menu", "Title", "Wha", "Whoa", "Huh", "Hey", "Hmm", "Ugh", "Ah", "Oh", "Um", "Uh",
              "Eh", "Wow", "Nngh", "Ngh", "Haa", "Hah", "Fufu", "Kya", "Hnn", "Nn", "Mmm"}
# Palabras de la base de datos que RPG Maker trae de serie. Las descripciones las repiten con mayuscula ('[General Equipment]',
# 'Increases Defense') y parecian nombres propios. Solo se usa en juegos de RPG Maker
VOCAB_RPGM = set("""Accessories Accessory Adventurer Agility Ailment Allows Always Antidote Armor Armors Attack Autosave Axe Bandana
    Bangle Bardiche Battle Bell Below Blade Blind Blindness Block Body Bow Breastplate Brigandine Bronze Buckler Buy Cancel Cannot
    Cap Cestus Chainmail Charge Charm Circlet Claw Clear Cloak Cloth Clothing Coif Command Completely Confusion Continue Cost
    Cotton Counter Crossbow Cures Current Dagger Damage Darkness Dash Dead Decreaser Decreases Defense Dispel Double Drop Durable
    Earth Elemental Elixir Encounter Encounters End Enemy Enhancement Equip Equipment Escape Evasion Falchion Feathered Fight File
    Fire Flail Force Formation Full Game General Glove Gold Guard Gun Halberd Half Halves Hand Hard Hat Head Heavy Helm Helmets
    Herb Hide Hit However Ice Immortal Increase Increaser Increases Iron Item Items Key Knife Large Leather Level Light Linen Long
    Luck Lucky Machete Magic Magical Max Mental Miss Mithril Money Morning New Next Optimize Optional Options Paralysis Party
    Piercing Pointed Poison Possession Potion Power Prevents Protect Provoke Rage Raises Rate Recovery Reduce Reflection
    Regeneration Remember Removes Reserved Resistance Restores Ring Robe Rod Round Save Sell Sharpens Shield Shields Short Shot
    Silence Silk Silver Skill Skills Slash Sleep Small Spear Special Specialty Spectacles Speed Spiked Staff Star State Status
    Stimulant Stone Stun Super Sword Tanned Target There Thunder Title Touch Turban Usable Vest Volume Wand Warning Water Weapon
    Weapons Which Whip Wind Wooden Earth-type Fire-type Ice-type Thunder-type Water-type Wind-type Light-type
    Darkness-type""".split())
SUJ_FEM = re.compile(r"\b(?:she|herself)\b", re.I)
SUJ_MASC = re.compile(r"\b(?:he|himself)\b", re.I)
HABLAR_RE = re.compile(r"\b(?:said|says|told|tell|asked|asks|thought|thinks|think|knew|know|knows|wonder\w*|that|if|whether|"
                       r"heard|saw|see|sees|looked|look|watch\w*|with|to|for|at|from)\b", re.I)


_NEXOS_ROTULO = {"of", "the", "and", "or", "for", "from", "in", "on", "to", "a", "an", "at", "by", "with", "vs", "x"}


def es_rotulo(t: str) -> bool:
    """El texto es un rotulo de menu u objeto y no una frase: 'Red Skirt', 'Potion of Health', 'Gloves (Black)'. Ahi todas las
    palabras llevan mayuscula, asi que no prueba que 'Skirt' o 'Gloves' sean nombres propios."""
    if re.search(r"[.!?…,;~]", t):
        return False
    palabras = re.findall(r"[A-Za-z][A-Za-z'\u2019]*", t)
    return bool(palabras) and all(w[0].isupper() or w.lower() in _NEXOS_ROTULO for w in palabras)


def rehacer_exnombres(ctx: Ctx, ex: set[str]) -> int:
    """Las versiones anteriores tomaban por nombres propios palabras corrientes de los rotulos y obligaban a dejarlas en ingles.
    Esas traducciones se descartan para rehacerlas, una sola vez por palabra y juego: alguna puede estar bien y volver a salir igual."""
    marca = ctx.mem.j / "exnombres.json"
    hechas = set(ctx.mem._leer(marca, []))
    ex = ex - hechas
    if not ex or not ctx.mem.escribe:
        return 0
    rx = re.compile(r"\b(?:" + "|".join(sorted(map(re.escape, ex), key=len, reverse=True)) + r")\b")
    malas = [k for k, v in ctx.cache.items() if k not in ctx.mem.propias and isinstance(v, str)
             and set(rx.findall(k)) & set(rx.findall(v))]
    for k in malas:
        v = ctx.cache.pop(k)
        if v != k:
            ctx.purgadas[v] = k
    if malas:
        ctx.values = set(ctx.cache.values())
        ctx._inv = ctx._por_nucleo = None
        ctx.guardar_cache()
        print(f"  {len(malas)} traducciones dejaban en ingles palabras que no son nombres (p. ej. {', '.join(sorted(ex)[:6])}): se rehacen.")
    ctx.mem._escribir(marca, sorted(ex | hechas))
    return len(malas)


def inferir_generos(archivos: list, ctx: Ctx, dry: bool) -> dict[str, str]:
    """PROPONE el genero de los personajes. Muy conservador: solo cuenta pruebas claras
    ('Rose smiled. She ...', 'Rose ... she ...' con un unico nombre en la frase), solo en narracion
    (en los dialogos 'he/she' casi nunca habla de a quien se dirige la frase) y exige muchas pruebas.
    NO se aplica solo: se escribe en personajes.sugerido.txt para que lo confirmes (o usa --genero-auto)."""
    ev: dict[str, list[int]] = {}
    mid: Counter = Counter()
    cap: Counter = Counter()
    low: Counter = Counter()
    cap_rot: Counter = Counter()   # lo mismo, visto en rotulos: por si solo no prueba nada
    mid_rot: Counter = Counter()
    inv = ctx.inversa()
    largas = portuguesas = 0
    nombre_re = re.compile(r"\b[A-Z][a-z]{2,}(?:-[a-z]+)?\b(?![\'\u2019](?!s\b)[A-Za-z])")
    for p, h, _ in archivos:
        try:
            bak = ultima_copia(p)
            parsed = h.parse(bak.read_bytes() if bak.exists() else p.read_bytes(), p)
        except Exception:
            continue
        if not parsed:
            continue
        quien = getattr(parsed, "quien", None) or None
        for ti, t in enumerate(parsed.textos):
            t = inv.get(t, t)  # si ya esta traducido, se usa el ingles original guardado en la cache
            if largas < 3000 and len(t.split()) >= 4:
                largas += 1
                lat = idioma_latino(h.fmt.sin(t))
                portuguesas += lat is not None and lat[0] == "pt" and lat[1] >= 2
            narr = True
            if quien and ti < len(quien):
                narr = quien[ti] in ("Nar", "Narrator")
            rotulo = es_rotulo(h.fmt.sin(t).strip())
            sub = None  # sujeto (nombre) de la frase anterior de ESTE mismo texto
            for sent in re.split(r"(?<=[.!?…])\s+", h.fmt.sin(t).strip()):
                nombres: list[str] = []
                for k, m in enumerate(nombre_re.finditer(sent)):
                    w = m.group(0)
                    if w in STOP_NOMBRES:
                        continue
                    (cap_rot if rotulo else cap)[w] += 1
                    if w not in nombres:
                        nombres.append(w)
                    if m.start() > 0:
                        (mid_rot if rotulo else mid)[w] += 1
                for m in re.finditer(r"\b[a-z][a-z']+\b", sent):
                    low[m.group(0)] += 1
                if not narr:
                    sub = None
                    continue
                f, mm = len(SUJ_FEM.findall(sent)), len(SUJ_MASC.findall(sent))
                objetivo = None
                if (f > 0) != (mm > 0) and not HABLAR_RE.search(sent.split(",")[0] if len(nombres) == 1 else ""):
                    if len(nombres) == 1 and sent.lstrip().startswith(nombres[0]):
                        pron = (SUJ_FEM if f else SUJ_MASC).search(sent)
                        if pron and pron.start() > sent.find(nombres[0]) and not HABLAR_RE.search(sent[:pron.start()]):
                            objetivo = nombres[0]
                    elif not nombres and sub and re.match(r"\s*(?:she|he)\b", sent, re.I):
                        objetivo = sub
                if objetivo:
                    e = ev.setdefault(objetivo, [0, 0])
                    e[0] += f
                    e[1] += mm
                sub = nombres[0] if len(nombres) == 1 and sent.lstrip().startswith(nombres[0]) else None
    ctx.portugues = portuguesas >= 5 and portuguesas >= 0.25 * largas
    res: dict[str, str] = {}
    for w, (f, m) in ev.items():
        tot = f + m
        if tot >= 4 and max(f, m) / tot >= 0.9 and mid[w] >= 2 and low.get(w.lower(), 0) * 3 <= mid[w]:
            res[w] = "female" if f > m else "male"
    if getattr(ctx.args, "genero_auto", False):
        ctx.mem.set_auto(res)

    def pasa(w: str, n: int, en_medio: int) -> bool:
        minus = low.get(w.lower(), 0)
        return (n >= 4 and minus * 5 <= n and (en_medio >= 1 or (n >= 8 and not minus))
                and w not in NO_NOMBRES and w not in STOP_NOMBRES_EXTRA and w.lower() not in EN_WORDS)

    antes = {w for w, n in (cap + cap_rot).items() if pasa(w, n, mid[w] + mid_rot[w])}   # el criterio de las versiones anteriores
    # Ahora hacen falta pruebas en frases. Bastan dos en medio de una frase si ademas sale en rotulos ('I love you, Nadine' + 'Nadine')
    nombres = {w for w in antes if pasa(w, cap[w], mid[w]) or (mid[w] >= 2 and not low.get(w.lower(), 0))}
    if any(h.nombre == "rpgmaker" for _, h, _ in archivos):
        nombres -= VOCAB_RPGM
    ex = antes - nombres
    nombres -= {o for o, t in ctx.mem.glos.values() if o != t}  # lo que el glosario manda traducir no es un nombre
    nombres |= {n for n in ctx.mem.pers if re.fullmatch(r"[A-Za-z][\w'-]+", n)}
    nombres |= {p for p in PROTEGIDOS if re.fullmatch(r"[A-Za-z][\w'-]+", p)}
    ctx.mem.set_nombres(nombres)
    if not dry:
        rehacer_exnombres(ctx, ex - nombres - set(ctx.mem.auto))
    if nombres:
        print(f"  Nombres propios detectados (se conservan tal cual): {len(nombres)}; p. ej. "
              + ", ".join(sorted(nombres, key=lambda w: -cap[w])[:12]) + f"   (corrige con {GLOSARIO}: Nombre = Nombre)")
    pend = {n: g for n, g in res.items() if n not in ctx.mem.pers}
    if pend:
        print("  Posibles generos (SOLO sugerencias, no se aplican): " + ", ".join(
            f"{n}={'f' if g == 'female' else 'm'}({max(ev[n])}/{sum(ev[n])})" for n, g in sorted(pend.items())[:20]))
        donde = f" (en {ctx.mem.informes})" if ctx.mem.informes != ctx.base else ""
        print(f"  Confirma los que sean ciertos en {PERSONAJES} (Nombre = f/m); mira {PERSONAJES_SUG}{donde}")
    if res and not dry:
        ls = ["# SUGERENCIAS por pronombres en la narracion (pueden estar mal: no se usan hasta que las copies a personajes.txt).",
              "# Formato: Nombre = f   (f = femenino, m = masculino, n = neutro). Tambien sirven codigos de hablante (CJ = m).", ""]
        ls += [f"{n} = {'f' if g == 'female' else 'm'}   # pruebas: {ev[n][0]} she / {ev[n][1]} he" for n, g in sorted(res.items())]
        try:
            escritura_atomica(ctx.mem.informes / PERSONAJES_SUG, ("\n".join(ls) + "\n").encode("utf-8"))
        except OSError:
            pass
    return res


def escribir_sugerencias(base: Path, ctx: Ctx) -> int:
    """glosario.sugerido.txt: nombres propios probables y cambios de estilo que repites al corregir."""
    mem = ctx.mem
    cand = [(w, n) for w, n in ctx.mayus.most_common(80)
            if n >= 4 and w.lower() not in EN_WORDS and w.lower() not in mem.glos
            and ctx.minus.get(w.lower(), 0) * 5 <= n and w.lower() not in INTERJECCIONES
            and not re.search(r"-[a-z]{1,3}$|'$", w)][:60]
    est = sorted(((n, k) for k, n in mem.estilo.items() if n >= 2), reverse=True)[:15]
    if not cand and not est:
        return 0
    ls = ["# Sugerencias automaticas. Copia a glosario.txt (formato: Original = Traduccion) las que quieras fijar.",
          "# Esta lista se reescribe en cada ejecucion; tu glosario.txt nunca se toca.", ""]
    if cand:
        ls.append("# Posibles nombres propios (se repiten con mayuscula a mitad de frase). Si deben quedarse igual, deja =Nombre:")
        ls += [f"{w} = {w}   # {n} veces" for w, n in cand]
        ls.append("")
    if est:
        ls.append("# Cambios de palabra que has repetido al corregir a mano (ya se pasan al modelo como preferencia a partir de 3):")
        ls += [f"# {k.replace('|', ' -> ')}  ({n} veces)" for n, k in est]
    escritura_atomica(mem.informes / GLOSARIO_SUG, ("\n".join(ls) + "\n").encode("utf-8"))
    return len(cand)


NO_JUEGO_NOMBRE_RE = re.compile(r"licen[sc]e|copying|notice|changelog|readme|^log\.txt$|traceback|errors?\.txt$|"
                                r"gamecontrollerdb|^requirements|^version|"
                                r"^ingles_pendiente\.txt$|^aprendizaje\.txt$|\.sugerid[oa]\.txt$|^fallos\.anterior\.log$", re.I)
NO_JUEGO_TEXTO_RE = re.compile(r"Permission is hereby granted|Open Font License|All Rights Reserved|GNU (?:Lesser )?General "
                               r"Public|Apache License|Early init took|Loading script took|^\s*Built at \d{4}-|<assembly fullname=|^af-ZA:", re.I | re.M)


def escribir_aprendizaje(base: Path, mem: Memoria) -> None:
    """aprendizaje.txt: resumen legible de lo que la herramienta ha aprendido de sus propios fallos."""
    st = mem.ajustes.get("fallos_modelo", {})
    est = {k: n for k, n in mem.ajustes.get("auto_estilo", {}).items() if n >= 2}
    if not (st or est or mem.auto_ejemplos):
        return
    ls = ["# Lo que la herramienta ha aprendido de sus PROPIOS fallos. Se actualiza sola en cada ejecucion.",
          "# Si algo esta mal, ejecuta con --olvidar-fallos para borrarlo y empezar de cero.", ""]
    for m, e in sorted(st.items()):
        cat = ", ".join(f"{k} {n}" for k, n in sorted(e.get("cat", {}).items(), key=lambda x: -x[1])) or "ninguno"
        ls.append(f"Modelo {m}: {e['lineas']} lineas vistas; {e['expl']} explicitas (rechazadas o suavizadas: "
                  f"{e['expl_mal']}); fallos del primer intento: {cat}")
        if mem.modelo_censura(m):
            ls.append("  -> Conclusion: este modelo censura; las lineas explicitas van directas al modelo de respaldo.")
    if est:
        ls += ["", "Palabras que se han tenido que corregir (se avisa al modelo en cada peticion):"]
        ls += [f"  {k.replace('|', ' -> ')}  ({n} veces)" for k, n in sorted(est.items(), key=lambda x: -x[1])[:25]]
    if mem.auto_ejemplos:
        ls += ["", f"Ejemplos corregidos guardados: {len(mem.auto_ejemplos)} (se muestran al modelo cuando una linea se parece)"]
    escritura_atomica(mem.informes / "aprendizaje.txt", ("\n".join(ls) + "\n").encode("utf-8"))


def informe_ingles(base: Path, args, ctx: Ctx) -> None:
    """Explica por que puede quedar ingles en el juego y lo cuantifica; el detalle va a ingles_pendiente.txt."""
    def motor(x: Path) -> bool:
        partes = x.relative_to(base).parts
        return len(partes) > 1 and partes[0].lower() in {"renpy", "lib"}

    huerfanos = [f for f in iter_files(base, {".rpyc"})
                 if not f.with_suffix(".rpy").exists() and not motor(f)
                 and "renpy" not in {x.lower() for x in f.relative_to(base).parts[:-1]}]
    cand = [x for x in iter_files(base, EXTS_TEXTO)
            if not motor(x) and not es_archivo_propio(x, base) and not NO_JUEGO_NOMBRE_RE.search(x.name)]
    cods = {x: idioma_carpeta(x, base) for x in cand}
    hay_es = "es" in cods.values()

    def ingles_en(p: Path) -> list[str]:
        try:
            h = detectar(p, base, args)
            if h is None:
                return []
            vistos: set[str] = set()
            res: list[str] = []
            for t in h.parse(p.read_bytes(), p).textos:
                limpio = h.fmt.sin(t).strip()
                if limpio in vistos or ctx.mem.es_nombre_puro(limpio) or parece_ininteligible(limpio):
                    continue
                vistos.add(limpio)
                if necesita_traduccion(t, h.fmt) and ingles_evidente(limpio):
                    res.append(limpio)
            return res
        except Exception:
            return []

    base_ingles: dict[Path, list[str]] = {}
    traducido_ingles: dict[Path, list[str]] = {}
    for x in cand:
        sin_politica = getattr(args, "sin_politica_idiomas", False)
        dentro = sin_politica or cods[x] == ("es" if hay_es else "")
        if not dentro and not (x.suffix.lower() == ".rpy" and cods[x] == ""):
            continue  # otros idiomas (english, french...): no son de este informe
        n = ingles_en(x)
        if n:
            (traducido_ingles if dentro else base_ingles)[x] = n
    if not (huerfanos or base_ingles or traducido_ingles):
        return
    print("\n=== Ingles que queda en el juego (y por que) ===")
    if huerfanos:
        print(f"  - {len(huerfanos)} scripts compilados (.rpyc) sin su .rpy: el programa no puede leerlos, asi que los "
              f"dialogos que contienen NO se traducen (por eso sigues viendo ingles).")
    if hay_es and base_ingles:
        print(f"  - Hay carpeta de espanol (tl/...): el guion base no se toca y solo esta traducido lo que el desarrollador "
              f"puso en ella. Guion base con ingles: {sum(map(len, base_ingles.values()))} textos en {len(base_ingles)} "
              f"archivos (--sin-politica-idiomas los traduce tambien).")
    if traducido_ingles:
        causa = ("--repasar NO traduce lo que sigue en ingles: ejecuta otra vez sin --repasar"
                 if getattr(args, "repasar", "") else "mira fallos.log para ver el motivo")
        print(f"  - Quedan {sum(map(len, traducido_ingles.values()))} textos en ingles en "
              f"{len(traducido_ingles)} archivos ({causa}).")
    print("  - Comprueba tambien que el juego este en Espanol (Preferencias > Idioma): una carpeta tl solo se usa asi.")
    det = [f"{p.relative_to(base).as_posix()}\t{t[:160]}" for d in (traducido_ingles, base_ingles) for p, ts in d.items()
           for t in ts[:200]]
    if det:
        escritura_atomica(base / "ingles_pendiente.txt", ("\n".join(det[:1500]) + "\n").encode("utf-8"))
        print(f"  Detalle (archivo y texto): {base / 'ingles_pendiente.txt'}")


def informe_desconocidos(base: Path, manejados: set, extra: dict) -> int:
    """formatos_desconocidos.txt: archivos con pinta de tener texto de juego que ningun formato sabe leer."""
    exts = {".txt", ".csv", ".tsv", ".xml", ".yml", ".yaml", ".ini", ".lang", ".ks", ".ink", ".strings",
            ".properties", ".json", ".loc", ".lng", ".tjs", ".dat"}
    grupos: dict[str, list[tuple[int, Path, list[str]]]] = {}
    for p in iter_files(base, exts):
        if p in manejados or p.name in {"manifiesto.json", LOG_NAME, GLOSARIO, GLOSARIO_SUG, DESCONOCIDOS} \
                or CACHE_NAME in p.name:
            continue
        rel = p.relative_to(base).parts
        if (len(rel) > 1 and rel[0].lower() in {"renpy", "lib", "monobleedingedge"}) or NO_JUEGO_NOMBRE_RE.search(p.name):
            continue  # motor, licencias, registros y documentacion: nunca son texto del juego
        try:
            if p.stat().st_size > (8 << 20):
                continue
            txt = p.read_bytes().decode("utf-8", "ignore")
        except OSError:
            continue
        if NO_JUEGO_TEXTO_RE.search(txt[:4000]):
            continue
        fr = [l.strip() for l in txt.splitlines()
              if len(l.strip()) >= 15 and len(re.findall(r"[A-Za-z']+", l)) >= 3
              and not re.match(r"^[#/;]", l.strip()) and not l.strip().startswith(("{", "[", "<?"))]
        if len(fr) >= 10:
            grupos.setdefault(p.suffix.lower(), []).append((len(fr), p, fr[:3]))
    if not grupos and not extra.get("dudosas"):
        return 0
    ls = ["Archivos que parecen tener texto de juego pero que esta herramienta aun no sabe traducir.",
          "Si alguno es texto de juego de verdad, la herramienta no puede adivinar su formato: envia el nombre y 3-5 lineas a quien mantiene el programa.", ""]
    for ext, lst in sorted(grupos.items()):
        ls.append(f"== {ext}: {len(lst)} archivos ==")
        for n, p, ej in sorted(lst, key=lambda x: -x[0])[:12]:
            ls.append(f"  {p.relative_to(base).as_posix()}  (~{n} lineas con pinta de frase)")
            ls += [f"      {e[:110]}" for e in ej]
        ls.append("")
    if extra.get("dudosas"):
        ls.append("== claves JSON dudosas (no se traducen; usa --claves-json clave1,clave2 si son texto) ==")
        for k, (n, f) in sorted(extra["dudosas"].items()):
            ls.append(f"  {k}: {f} de {n} valores parecen frases   ej: {' | '.join(extra['muestras'].get(k, [])[:2])}")
    escritura_atomica(base / DESCONOCIDOS, ("\n".join(ls) + "\n").encode("utf-8"))
    return sum(len(v) for v in grupos.values())


# ============================================================================ verificacion
def alinear_parsed(a, b, info: dict | None = None):
    """Empareja los textos de un archivo por lineas (a = el original, b = el mismo archivo ya traducido y releido).

    Por que hace falta: en Ren'Py con --traducir-base, una cadena de codigo Python cuenta como frase segun su contenido
    (>= 3 palabras, no lleva '/', ';', '(', '_'...). Al traducir, 'Yes, of course' pasa a 'Claro' o 'Si/no' y deja de
    parecer una frase: al releer salen MENOS textos (2218 frente a 2219) y antes se daba el archivo entero por
    estropeado (se revertia y quedaba todo en ingles). Eso no es un fallo: la linea sigue ahi, solo que ya esta traducida.
    Devuelve (pares (i_a, j_b), perdidos) o None si de verdad cambio la estructura (lineas distintas o textos nuevos)."""
    info = info if info is not None else {}
    if not (isinstance(a, ParsedLineas) and isinstance(b, ParsedLineas)):
        info["motivo"] = "el formato no se lee por lineas"
        return None
    if len(a.lines) != len(b.lines):
        info["motivo"] = f"cambio el numero de lineas del archivo ({len(a.lines)} -> {len(b.lines)})"
        return None
    la: dict[int, list[int]] = {}
    lb: dict[int, list[int]] = {}
    for i, sl in enumerate(a.slots):
        la.setdefault(sl[0], []).append(i)
    for j, sl in enumerate(b.slots):
        lb.setdefault(sl[0], []).append(j)
    nuevas = sorted(set(lb) - set(la))
    if nuevas:
        info["motivo"] = "aparecen textos en lineas que antes no los tenian: " + ", ".join(str(x + 1) for x in nuevas[:8])
        return None
    sa = a.skeleton().decode("utf-8", "replace").splitlines(keepends=True)
    sb = b.skeleton().decode("utf-8", "replace").splitlines(keepends=True)
    if len(sa) != len(sb):
        info["motivo"] = "el esqueleto del archivo tiene otro numero de lineas"
        return None
    pares: list[tuple[int, int]] = []
    perdidas: list[tuple[int, int]] = []
    for li in range(len(sa)):
        ca, cb = la.get(li, []), lb.get(li, [])
        if len(cb) > len(ca):
            info["motivo"] = f"la linea {li + 1} tiene mas textos que antes ({len(ca)} -> {len(cb)})"
            return None
        if len(ca) == len(cb):
            if sa[li] != sb[li]:
                info["motivo"] = f"la linea {li + 1} cambio por fuera del texto: {sa[li].strip()[:60]!r} -> {sb[li].strip()[:60]!r}"
                return None
            pares.extend(zip(ca, cb))
        else:
            perdidas.extend((li, i) for i in ca[len(cb):])   # frase de codigo ya traducida que el lector no vuelve a reconocer
    info["perdidas"] = perdidas
    return pares, len(perdidas)


def verificar(path: Path, handler, parsed, originales: list[str]) -> dict:
    """Relee lo guardado y lo compara con lo esperado. No modifica nada."""
    inf = {"criticos": [], "alteradas": [], "latam": [], "perdidos": 0, "perdidas": [], "det": {}}
    info: dict = {}
    try:
        p2 = handler.parse(path.read_bytes(), path)
    except Exception as e:
        inf["criticos"].append(f"no se puede releer: {e}")
        return inf
    if p2 is not None and len(p2.textos) == len(originales):
        if p2.skeleton() != parsed.skeleton():
            al = alinear_parsed(parsed, p2, info)   # misma cantidad pero distinto reparto: puede ser el mismo caso de arriba
            if al is None:
                inf["criticos"].append("ha cambiado algo de la estructura del archivo; causa: " + info.get("motivo", "?"))
                return inf
            pares, inf["perdidos"] = al
            inf["perdidas"] = info.get("perdidas", [])
        else:
            pares = [(i, i) for i in range(len(originales))]
    else:
        al = alinear_parsed(parsed, p2, info) if p2 is not None else None
        if al is None:
            inf["criticos"].append(f"numero de textos distinto ({0 if p2 is None else len(p2.textos)} frente a {len(originales)})"
                                   + (f"; causa: {info['motivo']}" if info.get("motivo") else ""))
            return inf
        pares, inf["perdidos"] = al
        inf["perdidas"] = info.get("perdidas", [])
    fmt = handler.fmt
    for i, j in pares:
        o, n = originales[i], p2.textos[j]
        if o == n:
            continue
        # escapar una comilla (\" o \') al guardar no es alterar una etiqueta
        sin_esc = lambda x: re.sub(r"""\\(["'])""", r"\1", x)
        if fmt.tags(sin_esc(n)) != fmt.tags(sin_esc(o)) or any(o.count(p) > n.count(p) for p in PROTEGIDOS):
            inf["alteradas"].append(i)
            inf["det"][i] = (list(fmt.tags(sin_esc(o))), list(fmt.tags(sin_esc(n))), n)
        elif latam_sin_base(n, o) or forzado_sin_base(n, o):
            inf["latam"].append(i)
    return inf


def es_version_nueva(ctx: Ctx, path: Path, h, raw: bytes, bp, cp) -> bool:
    """El archivo no es nuestra traduccion ni una correccion a mano: el juego se ha actualizado encima. Ante la duda, False
    (una copia de un archivo ya traducido pasaria por original)."""
    ent = ctx.mem.reg.get(path.relative_to(ctx.base).as_posix()) or {}
    if ent.get("s") == hashlib.sha1(raw).hexdigest():
        return False
    viejos, hechos, nuevos = set(bp.textos), getattr(cp, "hechos", ()), False
    hay_original = False
    for i, t in enumerate(cp.textos):
        if i in hechos:
            continue
        if ctx.cache.get(t, t) != t or ctx.sin_traducir(t, h.fmt):
            hay_original = True
            nuevos = nuevos or t not in viejos
        elif t not in viejos:
            en, es = _evidencia(h.fmt.sin(t))
            if t in ctx.values or t in ctx.purgadas or es > en:
                return False   # lleva castellano que el original no tenia: es una traduccion
    return hay_original and (nuevos or cp.skeleton() != bp.skeleton())


def comprobacion_inicial(base: Path, args, reparar: bool, propias: set | frozenset = frozenset(), ctx: Ctx | None = None) -> None:
    """Chequeo rapido al arrancar: temporales, archivos danados y diferencias con su .bak."""
    t0 = time.time()
    print("Comprobacion rapida...")
    if (base / ESTADO_DIR / MARCA).exists():
        print("  AVISO: la ejecucion anterior no termino bien (corte, error o cierre). Se revisa todo.")
    tmps = []
    for dp, dn, fn in os.walk(base):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f.endswith(".tmp"):
                p = Path(dp) / f
                if Path(str(p)[:-4]).exists() or f.endswith(".bak.tmp") or f == CACHE_NAME + ".tmp":
                    tmps.append(p)
    for t in tmps:
        if reparar:
            try:
                t.unlink()
            except OSError:
                pass
    if tmps:
        print(f"  {len(tmps)} temporales a medias {'borrados' if reparar else 'detectados'}")
    ok = restaurados = revertidas = raros = 0
    for bak in iter_files(base, {".bak"}):
        p = bak.with_suffix("")
        if es_archivo_propio(p, base) or (not p.exists() and not reparar):
            continue
        ext = p.suffix.lower()
        if ext in EXTS_TEXTO:
            bak = ultima_copia(p)
        if ext in PAQUETES_EXTS or es_paquete_unity(p):
            continue  # paquetes Unity y .pck de Godot (varios GB): se restauran solo con --restaurar, nunca se leen enteros al arrancar
        try:
            if bak.stat().st_size > (256 << 20):
                continue  # cualquier otro .bak enorme: tampoco se lee entero en memoria
            braw = bak.read_bytes()
        except OSError:
            continue
        if ext in IMG_EXTS:
            try:
                from PIL import Image
                with Image.open(p) as im:
                    im.verify()
                ok += 1
            except ImportError:
                continue
            except Exception:
                restaurados += 1
                print(f"  {p.name}: imagen danada; {'restaurada desde' if reparar else 'se restauraria desde'} su .bak")
                if reparar:
                    escritura_atomica(p, braw)
            continue
        h = detectar(p, base, args, braw)
        if h is None:
            continue
        try:
            bp = h.parse(braw, p)
        except Exception:
            continue
        try:
            raw = p.read_bytes()
            cp = h.parse(raw, p)
        except Exception as e:
            restaurados += 1
            print(f"  {p.name}: danado ({e}); {'restaurado desde' if reparar else 'se restauraria desde'} su .bak")
            if reparar:
                escritura_atomica(p, braw)
            continue
        ok += 1
        if ctx is not None and not args.no_backup and bp is not None and cp is not None and raw != braw \
                and es_version_nueva(ctx, p, h, raw, bp, cp):
            print(f"  {p.name}: version nueva del juego; " + (f"su original queda en {copia_version_nueva(p, raw).name} "
                  "(las copias anteriores se conservan)" if reparar else "se guardaria otra copia de su original"))
            continue
        # Un .rpy traducido con --traducir-base debe compararse en ese modo aunque esta vez no se pase la opcion
        antes_lit = HRenpy.LIT_PY
        modos = (antes_lit, not antes_lit) if h.nombre == "renpy" else (antes_lit,)
        pares, causa = None, ""
        try:
            for modo_lit in modos:
                HRenpy.LIT_PY = modo_lit
                bm, cm = h.parse(braw, p), h.parse(raw, p)
                if len(cm.textos) == len(bm.textos) and cm.skeleton() == bm.skeleton():
                    pares = [(i, i) for i in range(len(bm.textos))]
                else:
                    info: dict = {}
                    al = alinear_parsed(bm, cm, info)   # frases de codigo ya traducidas que el lector no reconoce
                    if al is None:
                        causa = causa or info.get("motivo", "")
                        continue
                    pares = al[0]
                bp, cp = bm, cm
                break
        finally:
            HRenpy.LIT_PY = antes_lit
        if pares is None:
            raros += 1
            print(f"  {p.name}: no coincide con su .bak (estructura distinta); revisalo a mano"
                  + (f"; causa: {causa}" if causa else ""))
            continue
        malas = [(i, j) for i, j in pares
                 if h.fmt.tags(cp.textos[j]) != h.fmt.tags(bp.textos[i]) and cp.textos[j] not in propias]
        if malas:
            revertidas += len(malas)
            print(f"  {p.name}: {len(malas)} lineas con etiquetas distintas a su .bak "
                  f"({'revertidas' if reparar else 'se revertirian'})")
            if reparar:
                nuevos = list(cp.textos)
                for i, j in malas:
                    nuevos[j] = bp.textos[i]
                escritura_atomica(p, cp.render(nuevos))
    print(f"  {ok} archivos con .bak revisados, {restaurados} restaurados, {revertidas} lineas revertidas, "
          f"{raros} con estructura distinta ({time.time() - t0:.1f}s)")


# ============================================================================ APRENDIZAJE DE FALLOS Y RED DE SEGURIDAD PARA REN'PY
def aprender_de_fallos(base: Path, ctx: Ctx) -> None:
    """Lee el fallos.log de la ejecucion anterior (una sola vez), aprende de el y lo archiva como fallos.anterior.log.
    Aprende: (1) textos que ya fallaron -> la proxima vez entran directos con el modelo de respaldo y aviso anti-rechazo;
    (2) estadisticas de motivos por modelo (global, sirve para otros juegos); (3) si el modelo rechaza a menudo,
    todas las peticiones llevan el aviso anti-rechazo desde el primer intento."""
    p = base / LOG_NAME
    mem = ctx.mem
    if not p.exists() or not mem.escribe:
        return
    try:
        lineas = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    motivos: Counter = Counter()
    textos = 0
    # limpia lo que versiones anteriores guardaron por error: mensajes de verificacion como si fueran textos del juego
    for k in [k for k in mem.dificiles
              if k.startswith(("numero de textos distinto (", "ha cambiado algo de la estructura", "no se puede releer:"))]:
        del mem.dificiles[k]
    for st_modelo in mem.ajustes.get("motivos", {}).values():
        for k in [k for k in st_modelo if k.startswith("ERROR DE VERIFICACION")]:
            del st_modelo[k]
    for ln in lineas:
        partes = ln.split("\t", 2)
        if len(partes) < 3 or partes[1].startswith(("repasado", "nota:", "ERROR DE VERIFICACION")) or re.match(r"linea \d+", partes[1]):
            continue
        if partes[1].startswith("repasar"):
            # son notas del repaso, no fallos del modelo, y apuntan al texto YA traducido (no al original): no se aprenden
            # y se borran las entradas viejas que dejaron versiones anteriores
            mem.dificiles.pop(partes[2].split("  =>  ")[0][:160], None)
            continue
        motivos[partes[1].split(":")[0].strip()[:60]] += 1
        clave = partes[2].split("  =>  ")[0][:160]
        if clave.strip():
            mem.dificiles[clave] = mem.dificiles.get(clave, 0) + 1
            textos += 1
    if motivos:
        st = mem.ajustes.setdefault("motivos", {}).setdefault(ctx.args.model, {})
        for m, n in motivos.items():
            st[m] = st.get(m, 0) + n
        rech = sum(n for m, n in motivos.items() if "rechazo" in m)
        if rech:
            aj = mem.ajustes.setdefault("rechazos", {})
            aj[ctx.args.model] = aj.get(ctx.args.model, 0) + rech
        ctx.nota_rechazo = int(mem.ajustes.get("rechazos", {}).get(ctx.args.model, 0) or 0) >= 3
        print(f"  Aprendido del fallos.log anterior: {textos} textos dificiles ("
              + ", ".join(f"{m} x{n}" for m, n in motivos.most_common(4)) + ")")
        if ctx.nota_rechazo and not ctx.tr.respaldo:
            print(f"  Este modelo acumula {mem.ajustes['rechazos'][ctx.args.model]} rechazos detectados entre todas las "
                  "ejecuciones: puedes usar --modelo-respaldo.")
    if len(mem.dificiles) > 2000:
        mem.dificiles = dict(list(mem.dificiles.items())[-2000:])
    try:
        os.replace(p, base / "fallos.anterior.log")
    except OSError:
        pass


def _rpy_con_bak(base: Path):
    """(rpy, bak) de cada .rpy que tiene copia .bak."""
    for bak in iter_files(base, {".bak"}):
        p = bak.with_suffix("")
        if p.suffix.lower() == ".rpy" and p.is_file():
            yield p, ultima_copia(p)


def _esqueleto_rpy(linea: str) -> str:
    return re.sub(_STR, '""', linea)


def retirar_compilado(viejo: Path, args) -> None:
    """Quita un .rpyc/.rpyb para que Ren'Py lo vuelva a generar. La primera vez queda en <nombre>.bak (no se pisa
    nunca); las siguientes, en <nombre>.ultimo.bak. Con --no-backup se borra."""
    if not viejo.is_file():
        return
    try:
        if args.no_backup:
            viejo.unlink()
            return
        copia = viejo.with_name(viejo.name + ".bak")
        if copia.exists():
            copia = viejo.with_name(viejo.name + ".ultimo.bak")
        os.replace(viejo, copia)
    except OSError as e:
        print(f"  AVISO: no se pudo apartar {viejo.name} ({e}). Se queda como estaba y el juego puede seguir en ingles.")


def retirar_compilados(base: Path, rpy: Path, args) -> None:
    for viejo in (rpy.with_suffix(".rpyc"), base / "game" / "cache" / "bytecode.rpyb"):
        retirar_compilado(viejo, args)


def _guardar_rpy(p: Path, cl: list[str], raw: bytes) -> None:
    escritura_atomica(p, (BOM if raw.startswith(BOM) else b"") + "".join(cl).encode("utf-8"))


def auditar_renpy(base: Path, ctx: Ctx, reparar: bool) -> int:
    """Red de seguridad: compara cada .rpy con su .bak. Cualquier linea cuyo texto haya cambiado y que el lector actual
    NO considera traducible (estilos, ids, style_prefix, acciones, python...) se revierte al original. Arregla juegos
    rotos por versiones antiguas y garantiza que ningun cambio peligroso se quede. Si alguien editó el codigo de la
    linea (no solo las cadenas) no se toca."""
    h = HANDLERS["renpy"]
    total = archivos = 0
    for p, bak in _rpy_con_bak(base):
        try:
            braw, raw = bak.read_bytes(), p.read_bytes()
            bl, _ = _lineas(braw)
            cl, _ = _lineas(raw)
            # Lo traducido con --traducir-base sigue siendo valido aunque esta vez no se pase la opcion:
            # se admite lo que el lector considere texto en cualquiera de los dos modos
            seguros = set()
            antes_lit = HRenpy.LIT_PY
            try:
                for modo_lit in (False, True):
                    HRenpy.LIT_PY = modo_lit
                    seguros.update(s[0] for s in h.parse(braw, p).slots)
            finally:
                HRenpy.LIT_PY = antes_lit
        except Exception:
            continue
        if len(bl) != len(cl):
            print(f"  [renpy] {p.name}: no tiene las mismas lineas que su .bak; revisalo a mano")
            continue
        malas = []
        for i, (a, b) in enumerate(zip(bl, cl)):
            if a == b or i in seguros:
                continue
            if _esqueleto_rpy(a) != _esqueleto_rpy(b):
                ctx.log.append(f"{p.name}\tlinea {i + 1}: codigo editado a mano, no se revierte\t{b.strip()[:120]}")
                continue
            malas.append(i)
        if not malas:
            continue
        total += len(malas)
        archivos += 1
        print(f"  [renpy] {p.name}: {len(malas)} lineas traducidas que rompen el juego "
              f"({'revertidas' if reparar else 'se revertirian'})")
        for i in malas[:3]:
            print(f"      linea {i + 1}: {cl[i].strip()[:80]}   ->   {bl[i].strip()[:80]}")
        for i in malas:
            ctx.log.append(f"{p.name}\tlinea {i + 1} revertida (no es texto de juego)\t{cl[i].strip()[:80]} => {bl[i].strip()[:80]}")
            for s in re.findall(_STR, bl[i]):
                ctx.cache.pop(s, None)
        if reparar:
            for i in malas:
                cl[i] = bl[i]
            _guardar_rpy(p, cl, raw)
            retirar_compilados(base, p, ctx.args)
            ctx.mem.reg.pop(p.relative_to(base).as_posix(), None)
    if total:
        print(f"  Auditoria Ren'Py: {total} lineas en {archivos} archivos" + ("" if reparar else " (dry-run: no se ha tocado nada)"))
        if reparar:
            ctx.values = set(ctx.cache.values())
            ctx._inv = None
            ctx.guardar_cache()
    return total


LOG_NOMBRES_RE = (re.compile(r"Style u?'([^']+)' does not exist"),
                  re.compile(r"Screen u?'([^']+)' is not known"),
                  re.compile(r"Could not find label u?'([^']+)'"))


def diagnosticar_log(base: Path, ctx: Ctx, ruta: str, dry: bool) -> None:
    """Lee log.txt / traceback.txt de Ren'Py (o --diagnosticar RUTA). Si el juego dice que falta un estilo, pantalla o
    etiqueta cuyo nombre una traduccion automatica cambio, restaura esa linea desde el .bak y apunta el texto original
    en la lista GLOBAL no_traducir (vale para todos los juegos)."""
    cands = [Path(ruta)] if ruta and ruta != "auto" else [base / "log.txt", base / "traceback.txt"]
    txt = ""
    for c in cands:
        try:
            txt += c.read_text(encoding="utf-8", errors="replace") + "\n"
        except OSError:
            continue
    nombres = {n for r in LOG_NOMBRES_RE for n in r.findall(txt)}
    say = "must return a Text object" in txt
    if not nombres and not say:
        return
    print("=== Diagnostico del log de Ren'Py ===")
    inv = ctx.inversa()
    mem = ctx.mem
    for nombre in sorted(nombres):
        print(f"  El juego busca '{nombre}' y no existe (lo cambio una traduccion automatica).")
        origenes = {inv[nombre]} if nombre in inv else set()
        for p, bak in _rpy_con_bak(base):
            try:
                braw, raw = bak.read_bytes(), p.read_bytes()
                bl, _ = _lineas(braw)
                cl, _ = _lineas(raw)
            except OSError:
                continue
            if len(bl) != len(cl):
                continue
            tocado = False
            for i, (a, b) in enumerate(zip(bl, cl)):
                if a != b and nombre in b:
                    origenes.update(s for s in re.findall(_STR, a) if ctx.cache.get(s) == nombre)
                    print(f"      {p.name} linea {i + 1}: {'restaurada' if not dry else 'se restauraria'} desde el .bak")
                    if not dry:
                        cl[i] = a
                        tocado = True
            if tocado:
                _guardar_rpy(p, cl, raw)
                mem.reg.pop(p.relative_to(base).as_posix(), None)
        for s in origenes:
            if not dry:
                mem.no_traducir.add(s)
            ctx.cache.pop(s, None)
        if origenes:
            print(f"      '{', '.join(sorted(origenes))[:80]}' no se volvera a traducir (en ningun juego)")
    if say:
        print("  'The say screen must return a Text object': la pantalla de dialogo (screens.rpy) quedo rota por una "
              "traduccion de ids/estilos. La auditoria ya revierte esas lineas; vuelve a abrir el juego para comprobarlo.")
    if not dry:
        ctx.values = set(ctx.cache.values())
        ctx._inv = None
        ctx.guardar_cache()
        mem.guardar()


# ============================================================================ FASE 2: procesar un archivo de texto
def procesar_archivo(path: Path, handler, raw: bytes | None, ctx: Ctx, idx: int, total: int, dry: bool) -> dict | None:
    args = ctx.args
    if raw is None:
        raw = path.read_bytes()
    try:
        parsed = handler.parse(raw, path)
    except Exception as e:
        OMITIDOS.add(str(path))
        print(f"[{idx}/{total}] Omitido {path.name}: {e}")
        return None
    if parsed is None or not parsed.textos:
        return None
    fmt = handler.fmt
    originales = parsed.textos
    crudo = list(parsed.textos)   # lo que hay ahora en el archivo
    if ctx.purgadas:   # lineas ya escritas con una traduccion que la cache descarto: se vuelve al ingles para rehacerlas
        originales = [ctx.purgadas.get(t, t) for t in originales]
    # Lineas a medio traducir (I No pienses-, Go casa, THablame...): el ingles original esta en la primera copia .bak.
    # Si ya no esta en la cache, se recupera de ahi (misma posicion) para rehacerlas en vez de darlas por buenas.
    bak = ultima_copia(path)
    if not args.no_backup and bak.is_file():
        try:
            pb = handler.parse(bak.read_bytes(), bak)
            if pb is not None and len(pb.textos) == len(originales):
                originales = [o if (o in ctx.rehacer and c != o) or (o != t and cache_sospechosa(o, t)) else t
                              for t, o, c in zip(originales, pb.textos, crudo)]
        except Exception:
            pass
    sustituidas = {i for i, (a, b) in enumerate(zip(originales, crudo)) if a != b}
    devueltas = 0   # traducciones dudosas ya escritas que vuelven al original
    ETIQ.ver(handler.nombre, originales, fmt)   # aprende las etiquetas que aun no conoce (antes de enmascarar)
    hechos = getattr(parsed, "hechos", ())
    quien = getattr(parsed, "quien", None) or None
    if ctx.rehacer:
        ctx.corridas_vistas.update(ctx.rehacer.intersection(originales))
    ctx.anotar_nombres(originales, fmt)
    pend = [(i, t) for i, t in enumerate(originales) if i not in hechos and ctx.pendiente(t, fmt)]
    if ctx.rendidos:
        ctx.perdidos.update(t for i, t in enumerate(originales) if i not in hechos and ctx.rendido(t) and ctx.sin_traducir(t, fmt))
    aplicables = sum(1 for t in originales if t in ctx.cache and ctx.cache[t] != t)
    if not pend and not aplicables:
        actualizar_cola(ctx, originales, lambda i: ctx.cache.get(originales[i], originales[i]), fmt, quien)
        return None
    print(f"[{idx}/{total}] {path.name} [{handler.nombre}]: {len(pend)} textos por traducir"
          + (f", {aplicables} con traduccion guardada por aplicar" if aplicables else ""))
    if args.muestra:
        q = getattr(parsed, "quien", None)
        if q:
            print("      hablantes: " + ", ".join(f"{k}({v})" for k, v in Counter(q).most_common()))
        for i, t in pend[: args.muestra]:
            print(f"      · {(q[i] + ' | ') if q else ''}{t[:110]}")
    if dry:
        return {"cambios": 0, "restantes": len(pend), "motivos": [], "restaurado": False}

    def actual(i: int) -> str:
        return ctx.cache.get(originales[i], originales[i])

    def contexto(a: int, b: int):
        ant, des = contexto_doc(originales, actual, fmt, a, b, quien)
        if len(ant) < CTX_ANTES and ctx.cola:  # principio de archivo: se completa con el final del anterior
            ant = ctx.cola[-(CTX_ANTES - len(ant)):] + ant
        return ant, des

    fallos: dict[str, str] = {}
    if pend:
        fallos = traducir_items(ctx, pend, fmt, contexto, path.name,
                                (lambda i: quien[i] if i < len(quien) else "") if quien else None)
    nuevos = [actual(i) for i in range(len(originales))]
    for i in sustituidas:   # el ingles recuperado no se pudo traducir: la linea se queda como estaba en el archivo
        if nuevos[i] == originales[i]:
            if (CONF["estricto"] and (originales[i] in ctx.rehacer or problemas_graves(originales[i], crudo[i]))
                    and fallos.get(originales[i], MOTIVO_RED) != MOTIVO_RED):
                devueltas += 1   # salvo que lo escrito cambie cifras, honorificos, censure o sea de otra linea: manda el original
                continue
            nuevos[i] = originales[i] = crudo[i]
    actualizar_cola(ctx, originales, actual, fmt, quien)
    cambios = sum(1 for a, b in zip(originales, nuevos) if a != b)
    restaurado, revertidas, latam = False, 0, 0
    if cambios or devueltas:
        hacer_backup(path, raw, args)
        escritura_atomica(path, parsed.render(nuevos))
        inf = verificar(path, handler, parsed, originales)
        if inf["criticos"]:
            escritura_atomica(path, raw)
            restaurado = True
            for m in inf["criticos"]:
                ctx.log.append(f"{path.name}\tERROR DE VERIFICACION\t{m}")
        else:
            latam = len(inf["latam"])
            for i in inf["latam"]:
                ctx.log.append(f"{path.name}\tposible latinismo\t{nuevos[i][:120]}")
            if inf["perdidas"]:   # nota para analizar (no es un fallo del modelo): frases de codigo ya traducidas que el lector no reconoce
                ctx.log.append(f"{path.name}\tnota: {len(inf['perdidas'])} frases de codigo traducidas que ya no se reconocen como texto (aceptado)\t"
                               "ocurre con --traducir-base cuando la traduccion es mas corta o lleva / ; ( _ ; no es un error")
                for li, i in inf["perdidas"][:8]:
                    ctx.log.append(f"{path.name}\tnota: linea {li + 1} sin releer (aceptado)\t{originales[i][:100]}  =>  {nuevos[i][:100]}")
            if inf["alteradas"]:
                for i in inf["alteradas"]:
                    ctx.cache.pop(originales[i], None)
                    to_, tn_, nn_ = inf["det"].get(i, ([], [], ""))
                    ctx.log.append(f"{path.name}\tetiquetas alteradas (revertida)\t{originales[i][:120]}  =>  "
                                   f"[diagnostico] etiquetas del original {to_[:6]} / de la traduccion {tn_[:6]} / traduccion: {nn_[:90]}")
                    nuevos[i] = originales[i]
                revertidas = len(inf["alteradas"])
                ctx.guardar_cache()
                escritura_atomica(path, parsed.render(nuevos))
                cambios -= revertidas
    if (cambios or devueltas) and not restaurado:
        ctx.mem.registrar(path.relative_to(ctx.base).as_posix(), handler.nombre, originales, nuevos, path.read_bytes())
        if handler.nombre == "renpy" and not dry:
            # Ren'Py ejecuta el .rpyc compilado: si queda el viejo, el juego sigue en ingles. Se aparta y el juego lo regenera.
            retirar_compilados(ctx.base, path, ctx.args)
    restantes = [t for i, t in enumerate(originales) if i not in hechos and ctx.pendiente(t, fmt)]
    for t in dict.fromkeys(restantes):
        ctx.log.append(f"{path.name}\t{fallos.get(t, 'sin traducir')}\t{t[:160]}"
                       + (f"  =>  [no guardada] {ctx.dudosas[t][1][:160]}" if t in ctx.dudosas else ""))
    if pend and not restaurado:
        intentados = {t for _, t in pend if fallos.get(t) != MOTIVO_RED}  # los fallos de Ollama no gastan intento
        ctx.anotar_fallos([t for t in dict.fromkeys(restantes) if t in intentados])
    partes = [f"{cambios} textos traducidos"]
    if restantes:
        partes.append(f"{len(restantes)} SIN traducir")
    if devueltas:
        partes.append(f"{devueltas} traducciones dudosas de antes devueltas al original")
    if latam:
        partes.append(f"{latam} con posible latinismo")
    if revertidas:
        partes.append(f"{revertidas} revertidos por etiquetas alteradas")
    if restaurado:
        print("   -> VERIFICACION FALLIDA: archivo restaurado a su estado anterior (ver fallos.log)")
    elif cambios or restantes or devueltas:
        limpio = not (restantes or latam or revertidas)
        print(f"   -> Guardado y verificado{' (todo OK)' if limpio else ''}: " + ", ".join(partes))
    return {"cambios": 0 if restaurado else cambios, "restantes": len(restantes),
            "motivos": [fallos.get(t, "sin traducir") for t in restantes], "restaurado": restaurado}


def contar_pendientes(archivos: list[tuple], ctx: Ctx) -> int:
    """Textos por traducir de los archivos a los que no se ha llegado (Ollama ha caido a mitad)."""
    n = 0
    for p, h, raw in archivos:
        try:
            parsed = h.parse(p.read_bytes() if raw is None else raw, p)
        except Exception:
            OMITIDOS.add(str(p))
            continue
        if parsed is not None:
            hechos = getattr(parsed, "hechos", ())
            n += sum(1 for i, t in enumerate(parsed.textos) if i not in hechos and ctx.pendiente(ctx.purgadas.get(t, t), h.fmt))
    return n


# ============================================================================ FASE 1: extraccion
def _nombre_zip(info: zipfile.ZipInfo) -> str:
    n = info.filename
    if not (info.flag_bits & 0x800):
        try:
            n = n.encode("cp437").decode("utf-8")
        except Exception:
            try:
                n = n.encode("cp437").decode("cp932")
            except Exception:
                pass
    return n


def _zip_excesivo(zf: zipfile.ZipFile, dest: Path, usado: int) -> tuple[int, str]:
    """(bytes que ocupara, motivo para no extraerlo o ''). Los tamanos declarados valen como tope: zipfile nunca escribe mas."""
    infos = zf.infolist()
    total = sum(i.file_size for i in infos)
    if len(infos) > MAX_ZIP_ENTRADAS:
        return total, f"tiene {len(infos)} archivos y el limite es {MAX_ZIP_ENTRADAS}"
    tope = CONF["max_zip"]
    if tope and usado + total > tope:
        return total, (f"descomprimido ocuparia {total / (1 << 30):.1f} GB y el limite por ejecucion es {tope >> 30} GB "
                       "(--max-zip-gb lo cambia)")
    libre = shutil.disk_usage(dest.parent).free
    if total > libre:
        return total, f"ocuparia {total / (1 << 30):.1f} GB y solo quedan {libre / (1 << 30):.1f} GB libres en el disco"
    return total, ""


def extraer_zips(base: Path, dry: bool) -> int:
    hechos = usado = 0
    rechazados: set[Path] = set()
    for _ in range(3):  # zips dentro de zips
        nuevos = 0
        for z in iter_files(base, {".zip"}):
            marca = z.with_name(z.name + ".extraido")
            dest = z.with_suffix("")
            en_curso = dest / ".omnibus_extrayendo"  # si sigue ahi, una extraccion anterior se corto a medias
            if marca.exists() or z in rechazados:
                continue
            if dest.exists() and any(dest.iterdir()) and not en_curso.exists():
                print(f"  [zip] {z.name}: ya existe la carpeta '{dest.name}', se asume extraido")
                marca.write_text("ya existia", encoding="utf-8")
                continue
            print(f"  [zip] {z.name} -> {dest.name}/" + (" (se repite: la extraccion anterior quedo a medias)" if en_curso.exists() else ""))
            if dry:
                continue
            try:
                with zipfile.ZipFile(z) as zf:
                    total, exceso = _zip_excesivo(zf, dest, usado)
                    if exceso:
                        rechazados.add(z)
                        OMITIDOS.add(str(z))
                        print(f"     no se extrae: {exceso}. Si te fias de el, extraelo a mano.")
                        continue
                    usado += total
                    dest.mkdir(parents=True, exist_ok=True)
                    en_curso.write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
                    raiz = dest.resolve()
                    for info in zf.infolist():
                        destino = (dest / _nombre_zip(info)).resolve()
                        if raiz != destino and raiz not in destino.parents:
                            print(f"     ruta peligrosa ignorada: {info.filename}")
                            continue
                        if info.is_dir() or info.filename.endswith("/"):
                            destino.mkdir(parents=True, exist_ok=True)
                            continue
                        destino.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(info) as src, open(destino, "wb") as out:
                            shutil.copyfileobj(src, out)
                en_curso.unlink()
                marca.write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
                nuevos += 1
                hechos += 1
            except Exception as e:
                OMITIDOS.add(str(z))
                print(f"     no se pudo extraer: {e}")
        if not nuevos:
            break
    return hechos


def extraer_rpas(base: Path, dry: bool) -> int:
    hechos = 0
    for rpa in iter_files(base, {".rpa"}):
        marca = rpa.with_name(rpa.name + ".extraido")
        if marca.exists():
            continue
        game = rpa.parent
        print(f"  [rpa] {rpa.name} -> {game}")
        if dry:
            continue
        if not asegurar_paquete("unrpa", "unrpa"):
            OMITIDOS.add(str(rpa))
            continue
        cmd = [sys.executable, "-P", "-m", "unrpa", "-mp", str(game), str(rpa)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, env=_env_python())
        except Exception as e:
            OMITIDOS.add(str(rpa))
            print(f"     no se pudo ejecutar unrpa: {e}")
            continue
        if r.returncode == 0:
            marca.write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
            hechos += 1
        else:
            OMITIDOS.add(str(rpa))
            print(f"     unrpa fallo ({r.returncode}): {(r.stderr or r.stdout).strip()[-300:]}\n"
                  f"     instalalo con: pip install unrpa")
    hechos += descompilar_rpyc(base, dry)
    return hechos


CONF = {"auto_instalar": True, "estricto": True, "max_texto": MAX_TEXTO_MB << 20, "max_zip": MAX_ZIP_GB << 30}

# Versiones comprobadas que se instalan si el usuario lo acepta. Al cambiar una, vuelve a pasar las pruebas.
VERSIONES = {"unrpa": "2.3.0", "UnityPy": "1.25.4", "TypeTreeGeneratorAPI": "0.0.10", "pillow": "13.0.0", "numpy": "2.5.5",
             "opencv-python": "5.1.0.95", "easyocr": "1.7.2", "rapidocr": "3.10.1", "rapidocr-onnxruntime": "1.4.4",
             "onnxruntime": "1.32.0",              "psutil": "7.2.2", "rpycdec": "0.2.0"}
PERMISOS: dict[str, bool] = {}   # respuesta del usuario por paquete ("*" = si a todo); no se pregunta dos veces lo mismo


def _fijado(pip_name: str) -> str:
    return f"{pip_name}=={VERSIONES[pip_name]}"


def _permiso(clave: str, que: str) -> bool:
    """Pregunta antes de instalar o descargar algo. Con --no-instalar, o si no hay nadie para contestar, la respuesta es no."""
    if PERMISOS.get("*") or clave in PERMISOS:
        return PERMISOS.get("*") or PERMISOS[clave]
    if not CONF["auto_instalar"]:
        return False
    if sys.stdin is None or not sys.stdin.isatty():
        print(f"  Hace falta {que}, pero no hay nadie para confirmarlo: no se instala nada.")
        PERMISOS[clave] = False
        return False
    try:
        resp = input(f"  Hace falta {que}. ¿Continuar? [s = si, t = si a todo, Intro = no] ").strip().lower()
    except EOFError:
        resp = ""
    if resp in ("t", "todo"):
        PERMISOS["*"] = True
    PERMISOS[clave] = resp in ("s", "si", "sí", "y", "yes", "t", "todo")
    return PERMISOS[clave]


def permisos_imagenes(args) -> bool:
    """Pregunta una sola vez, al empezar, por todo lo que falte para las imagenes: asi no se queda esperando una respuesta horas
    despues. False si falta algo y no se puede instalar."""
    rapid = args.ocr_motor == "rapid"
    faltan = [pip_name for pip_name, modulo in (("pillow", "PIL"), ("numpy", "numpy"), ("opencv-python", "cv2"),
                                                *((("onnxruntime", "onnxruntime"), ("rapidocr", "rapidocr")) if rapid
                                                  else (("easyocr", "easyocr"),)))
              if importlib.util.find_spec(modulo) is None]
    if "rapidocr" in faltan and importlib.util.find_spec("rapidocr_onnxruntime"):   # su sustituto en Pythons antiguos
        faltan.remove("rapidocr")
    if not faltan:
        return True
    clave = "imagenes:" + args.ocr_motor
    nuevo = clave not in PERMISOS
    si = _permiso(clave, "instalar con pip " + ", ".join(map(_fijado, faltan)) + " para traducir los menus y botones que son imagenes")
    if si:
        PERMISOS.update(dict.fromkeys([*faltan, *(["rapidocr-onnxruntime"] if "rapidocr" in faltan else [])], True))
    elif nuevo:
        PERMISOS[clave] = False
        print("  Las imagenes con texto se quedan como estan. Para traducirlas: pip install " + " ".join(map(_fijado, faltan))
              + ("" if args.imagenes else "\n  (con --sin-imagenes no se vuelve a preguntar)"))
    return si


def asegurar_paquete(pip_name: str, modulo: str, aviso: str = "") -> bool:
    """Importa el modulo; si falta, pregunta, instala con pip la version fijada en VERSIONES y vuelve a intentarlo.
    --no-instalar lo desactiva."""
    try:
        importlib.import_module(modulo)
        return True
    except ImportError:
        pass
    pip_spec = _fijado(pip_name)
    if not _permiso(pip_name, f"instalar {pip_spec} con pip{(' (' + aviso + ')') if aviso else ''}"):
        print(f"  Falta {pip_name}: pip install {pip_spec}")
        return False
    print(f"  Instalando {pip_spec}{(' (' + aviso + ')') if aviso else ''}...")
    try:
        r = subprocess.run([sys.executable, "-P", "-m", "pip", "install", "-q", "--disable-pip-version-check", pip_spec],
                           capture_output=True, text=True, env=_env_python())
    except Exception as e:
        print(f"     no se pudo ejecutar pip: {e}")
        return False
    if r.returncode != 0:
        print(f"     pip fallo: {(r.stderr or r.stdout).strip()[-300:]}\n     prueba a mano: pip install {pip_spec}")
        if "WinError 5" in (r.stderr or "") or "Acceso denegado" in (r.stderr or ""):
            print("     (Acceso denegado: cierra cualquier otro Python/IDLE abierto y reintenta, o crea un entorno propio:\n"
                  "      python -m venv venv  ->  venv\\Scripts\\activate  ->  pip install easyocr  y ejecuta el script desde ahi)")
        return False
    importlib.invalidate_caches()
    try:
        importlib.import_module(modulo)
        return True
    except ImportError as e:
        print(f"     instalado pero no se puede importar: {e}")
        return False


RPYCDEC_DIR = MEM_GLOBAL / "herramientas" / "rpycdec"


def _env_python(*primero: Path) -> dict:
    """Entorno para lanzar Python sin que importe modulos de la carpeta actual, que puede ser la del juego: con -P no basta,
    porque una entrada vacia o relativa de PYTHONPATH tambien es la carpeta actual."""
    env = dict(os.environ)
    rutas = [str(p) for p in primero] + [x for x in env.pop("PYTHONPATH", "").split(os.pathsep) if x and Path(x).is_absolute()]
    if rutas:
        env["PYTHONPATH"] = os.pathsep.join(rutas)
    return env


def _rpycdec_env() -> dict:
    env = _env_python(RPYCDEC_DIR)
    env["RPYCDEC_NO_WARNING"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _asegurar_rpycdec() -> bool:
    """rpycdec (descompilador de .rpyc de Ren'Py 7 y 8, en PyPI) se instala UNA vez en una carpeta propia
    (--target): no toca tu Python ni mezcla su paquete 'renpy' falso con nada tuyo."""
    def listo() -> bool:
        r = subprocess.run([sys.executable, "-P", "-c", "import rpycdec"], capture_output=True, env=_rpycdec_env())
        return r.returncode == 0

    if RPYCDEC_DIR.exists() and listo():
        return True
    pip_spec = _fijado("rpycdec")
    if not _permiso("rpycdec", f"instalar {pip_spec} con pip (descompilador de .rpyc, en una carpeta propia)"):
        print(f"  Falta rpycdec: pip install --target \"{RPYCDEC_DIR}\" {pip_spec}")
        return False
    print("  Instalando el descompilador rpycdec (solo la primera vez)...")
    try:
        RPYCDEC_DIR.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([sys.executable, "-P", "-m", "pip", "install", "--target", str(RPYCDEC_DIR), "--upgrade",
                            "--disable-pip-version-check", "-q", pip_spec], capture_output=True, text=True, env=_env_python())
    except Exception as e:
        print(f"     no se pudo ejecutar pip: {e}")
        return False
    if r.returncode != 0:
        print(f"     pip fallo: {(r.stderr or r.stdout).strip()[-300:]}\n"
              f"     prueba a mano: pip install {pip_spec} (necesita Python 3.10 o superior)")
        return False
    return listo()


UNRPYC_COMMIT = "3ae8334ed71a05535927dcc559663d3aca51215b"   # v2.0.4
# SHA-256 del CONTENIDO (ver _huella_zip), no del .zip: GitHub puede recomprimir el mismo commit y cambiar los bytes del .zip
UNRPYC_SHA256 = "1d55a4710fa55e994e1d0997ab18a1c493ae4677083463be8ab3c83b53cca1cc"
UNRPYC_DIR = MEM_GLOBAL / "herramientas" / f"unrpyc-{UNRPYC_COMMIT[:12]}"
UNRPYC_URL = f"https://github.com/CensoredUsername/unrpyc/archive/{UNRPYC_COMMIT}.zip"
UNRPYC_MAX = 20 << 20   # bytes: el .zip pesa menos de 2 MB


def _huella_zip(zf: zipfile.ZipFile) -> str:
    """SHA-256 de la lista ordenada 'ruta NUL sha256' de los archivos, sin la carpeta raiz que anade GitHub."""
    if sum(i.file_size for i in zf.infolist()) > UNRPYC_MAX:
        raise ValueError("el contenido es demasiado grande")
    lineas = sorted(f"{i.filename.partition('/')[2]}\0{hashlib.sha256(zf.read(i)).hexdigest()}\n"
                    for i in zf.infolist() if not i.is_dir())
    return hashlib.sha256("".join(lineas).encode("utf-8")).hexdigest()


def _asegurar_unrpyc():
    """unrpyc (descompilador alternativo, soporta Ren'Py 8 y la sentencia camera): se descarga UNA vez de GitHub
    a una carpeta propia, siempre el mismo commit, y solo se usa si su contenido coincide con UNRPYC_SHA256. Devuelve la ruta de unrpyc.py o None si no se pudo."""
    def buscar():
        if UNRPYC_DIR.exists():
            for q in UNRPYC_DIR.rglob("unrpyc.py"):
                return q
        return None

    q = buscar()
    if q:
        return q
    if not _permiso("unrpyc", f"descargar unrpyc de GitHub (commit {UNRPYC_COMMIT[:12]}, descompilador alternativo)"):
        print(f"  Falta unrpyc: descargalo de {UNRPYC_URL} y descomprimelo en {UNRPYC_DIR}")
        return None
    print("  Descargando unrpyc (solo la primera vez)...")
    try:
        import io
        import urllib.request
        with urllib.request.urlopen(UNRPYC_URL, timeout=90) as r:
            datos = r.read(UNRPYC_MAX + 1)
        if len(datos) > UNRPYC_MAX:
            raise ValueError("la descarga es demasiado grande")
        with zipfile.ZipFile(io.BytesIO(datos)) as zf:
            huella = _huella_zip(zf)
            if huella != UNRPYC_SHA256:
                print(f"     unrpyc NO se usa: lo descargado no coincide con la version comprobada\n"
                      f"     esperado {UNRPYC_SHA256}\n     recibido {huella}")
                return None
            UNRPYC_DIR.mkdir(parents=True, exist_ok=True)
            zf.extractall(UNRPYC_DIR)
    except Exception as e:
        print(f"     no se pudo descargar unrpyc: {e}\n"
              f"     descargalo a mano de {UNRPYC_URL} y descomprimelo en {UNRPYC_DIR}")
        return None
    return buscar()


def _descompilar_con_unrpyc(pendientes: list) -> None:
    """Segundo intento para los .rpyc que rpycdec no pudo: unrpyc escribe el .rpy junto a cada .rpyc."""
    unrpyc = _asegurar_unrpyc()
    if unrpyc is None:
        return
    print(f"  [rpyc] reintento con unrpyc para {len(pendientes)} scripts...")
    ultimo = None
    for i in range(0, len(pendientes), 40):
        lote = pendientes[i:i + 40]
        try:
            ultimo = subprocess.run([sys.executable, str(unrpyc), *map(str, lote)], capture_output=True, text=True,
                                    cwd=str(unrpyc.parent), timeout=1800,
                                    env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        except Exception as e:
            print(f"     unrpyc no se pudo ejecutar: {e}")
            return
    restantes = [f for f in pendientes if not f.with_suffix(".rpy").exists()]
    if restantes:
        # Segundo intento: --try-harder (documentado por unrpyc) prueba rodeos contra los trucos que algunos juegos usan
        # para bloquear el descompilador; es mas lento, por eso solo se usa con lo que falto.
        print(f"  [rpyc] unrpyc: faltan {len(restantes)}; reintento con --try-harder (mas lento)...")
        for i in range(0, len(restantes), 20):
            try:
                ultimo = subprocess.run([sys.executable, str(unrpyc), "--try-harder", *map(str, restantes[i:i + 20])],
                                        capture_output=True, text=True, cwd=str(unrpyc.parent), timeout=3600,
                                        env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            except Exception as e:
                print(f"     unrpyc --try-harder no se pudo ejecutar: {e}")
                break
    if ultimo is not None and not any(f.with_suffix(".rpy").exists() for f in pendientes):
        detalle = ((ultimo.stderr or "") + (ultimo.stdout or "")).strip()[-500:]
        print("     Mensaje de unrpyc:\n       " + (detalle or "(sin mensaje)").replace("\n", "\n       "))


def descompilar_rpyc(base: Path, dry: bool) -> int:
    """Genera el .rpy de cada .rpyc que no lo tiene (juegos que solo traen el script compilado). Nunca sobrescribe un
    .rpy existente y se salta los scripts del motor (carpeta renpy/)."""
    huerfanos = [f for f in iter_files(base, {".rpyc"})
                 if not f.with_suffix(".rpy").exists() and "renpy" not in {x.lower() for x in f.relative_to(base).parts[:-1]}]
    if not huerfanos:
        return 0
    print(f"  [rpyc] {len(huerfanos)} scripts compilados sin su .rpy: se descompilan"
          + (" (dry-run: no se toca nada)" if dry else ""))
    if dry:
        return 0
    if not _asegurar_rpycdec():
        OMITIDOS.update(map(str, huerfanos))
        return 0
    hechos = 0
    fallos: list[str] = []
    ultimo = None
    for i in range(0, len(huerfanos), 40):  # por tandas: la linea de comandos de Windows tiene limite
        lote = huerfanos[i:i + 40]
        try:
            ultimo = subprocess.run([sys.executable, "-P", "-m", "rpycdec", "decompile", *map(str, lote)],
                                    capture_output=True, text=True, env=_rpycdec_env(), timeout=1800)
        except Exception as e:
            OMITIDOS.update(str(f) for f in huerfanos if not f.with_suffix(".rpy").exists())
            print(f"     rpycdec no se pudo ejecutar: {e}")
            return hechos
        for f in lote:
            if f.with_suffix(".rpy").exists():
                hechos += 1
            else:
                fallos.append(f.name)
    pendientes = [f for f in huerfanos if not f.with_suffix(".rpy").exists()]
    if pendientes:
        print(f"  [rpyc] rpycdec: {hechos} descompilados, {len(pendientes)} con fallo")
        _descompilar_con_unrpyc(pendientes)
        hechos = sum(1 for f in huerfanos if f.with_suffix(".rpy").exists())
        fallos = [f.name for f in huerfanos if not f.with_suffix(".rpy").exists()]
    print(f"  [rpyc] {hechos} descompilados" + (f", {len(fallos)} con fallo: {', '.join(fallos[:5])}" if fallos else ""))
    if fallos:
        OMITIDOS.update(str(f) for f in huerfanos if not f.with_suffix(".rpy").exists())
        if not hechos and ultimo is not None:
            detalle = ((ultimo.stderr or "") + (ultimo.stdout or "")).strip()[-700:]
            print("     Mensaje de rpycdec (codigo de salida %s):\n       %s"
                  % (ultimo.returncode, (detalle or "(no ha escrito ningun mensaje)").replace("\n", "\n       ")))
        print("     (si fallan todos, el juego puede traer los scripts cifrados o de una version no soportada)")
        print("     SALIDA QUE SI FUNCIONA con los .rpyc que ningun descompilador externo abre (p. ej. por la sentencia 'camera' o un\n"
              "     Ren'Py modificado): el propio unrpyc trae un inyector (un.rpyc, en su pagina de releases de GitHub: usa el de\n"
              "     'Ren'Py 8' si el juego es 8.x). Copia ese un.rpyc a la carpeta game/, abre el juego una vez (descompila sus\n"
              "     scripts desde dentro, con el motor del propio juego) y vuelve a ejecutar este programa.")
    if hechos:
        print("     Los .rpyc viejos pueden seguir en la carpeta: si tras traducir ves el juego en ingles, borra los .rpyc.")
    return hechos


def _unitypy():
    try:
        import UnityPy
        return UnityPy
    except ImportError:
        if asegurar_paquete("UnityPy", "UnityPy"):
            import UnityPy
            return UnityPy
        return None


def _paquete_ilegible(env) -> bool:
    """UnityPy no da error con un paquete cortado o cifrado: lo deja como datos sin interpretar. Un paquete que solo lleva
    texturas o sonido sueltos (.resS, .resource) tampoco tiene objetos, pero esta bien."""
    if env.objects:
        return False
    hojas = []
    for ruta, f in env.files.items():
        hojas += list(f.files.items()) if hasattr(f, "files") else [(ruta, f)]
    return any(not hasattr(f, "objects") and not str(n).lower().endswith((".ress", ".resource")) for n, f in hojas)


def _corregir_listas(nodo):
    """TypeTreeGeneratorAPI llama "string" tambien a los campos string[] y List<string>. UnityPy los lee entonces como un solo
    texto, el tamano no cuadra y se pierde el objeto entero. Se rehace la estructura llamando "vector" a esas listas."""
    def es_lista(n) -> bool:
        h = n.m_Children
        return (n.m_Type == "string" and len(h) == 1 and h[0].m_Type == "Array" and len(h[0].m_Children) == 2
                and h[0].m_Children[1].m_Type != "char")

    nodos = list(nodo.traverse())
    if not any(es_lista(n) for n in nodos):
        return nodo
    clase = type(nodo)
    return clase.from_list([clase(n.m_Level, "vector" if es_lista(n) else n.m_Type, n.m_Name, n.m_ByteSize, n.m_Version,
                                  m_MetaFlag=n.m_MetaFlag) for n in nodos])


def _con_listas_corregidas(gen) -> None:
    """Hace que el generador entregue las estructuras ya corregidas, cada clase una sola vez."""
    pedir, listos = gen.get_nodes_up, {}

    def nodos(ensamblado, clase):
        gen.ultima_clase = clase
        k = (ensamblado, clase)
        if k not in listos:
            listos[k] = _corregir_listas(pedir(ensamblado, clase))
        return listos[k]
    gen.get_nodes_up = nodos


def _generador_typetree(env, base: Path, args):
    """Reconstruye la estructura de los MonoBehaviour a partir de los ensamblados del juego (Managed/*.dll).
    Los juegos Unity compilados en release no guardan esa estructura en el paquete; sin ella los MonoBehaviour
    (donde vive el texto de la interfaz) no se pueden leer. Devuelve el generador o None (el resto sigue igual)."""
    if getattr(args, "sin_typetree", False):
        return None
    managed = None
    for d in sorted(base.rglob("Managed")):
        if d.is_dir() and (d / "Assembly-CSharp.dll").exists():
            managed = d
            break
    if managed is None:
        print("     (typetree: no encuentro Managed/Assembly-CSharp.dll en la carpeta del juego; los MonoBehaviour seguiran ilegibles)")
        return None
    try:
        from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
    except Exception:
        TypeTreeGenerator = None
        asegurar_paquete("TypeTreeGeneratorAPI", "TypeTreeGeneratorAPI", "lee la estructura de los MonoBehaviour")
        try:
            from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
        except Exception:
            try:
                if _permiso("UnityPy (cambio de version)", f"cambiar tu UnityPy por {_fijado('UnityPy')} con pip"):
                    subprocess.run([sys.executable, "-P", "-m", "pip", "install", "-q", "--disable-pip-version-check",
                                    _fijado("UnityPy")], capture_output=True, text=True, env=_env_python())
                importlib.invalidate_caches()
                from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
            except Exception as e:
                print(f"     (typetree: no disponible en esta version de UnityPy: {e})\n"
                      "      prueba a mano: pip install -U UnityPy TypeTreeGeneratorAPI")
                return None
    if not asegurar_paquete("TypeTreeGeneratorAPI", "TypeTreeGeneratorAPI", "lee la estructura de los MonoBehaviour"):
        print("     (typetree: instala a mano con: pip install TypeTreeGeneratorAPI)")
        return None
    version = None
    try:
        for o in env.objects:
            version = getattr(o.assets_file, "unity_version", None)
            break
    except Exception:
        pass
    if not version:
        version = getattr(getattr(env, "file", None), "version_engine", None)
    if isinstance(version, (tuple, list)):
        version = ".".join(str(x) for x in version)
    version = str(version or "2021.3.44f1")
    try:
        gen = TypeTreeGenerator(version)
        cargado = False
        for intento in (lambda: gen.load_local_game(str(managed.parent.parent if managed.parent.name.endswith("_Data") else managed.parent)),
                        lambda: gen.load_dll_folder(str(managed))):
            try:
                intento()
                cargado = True
                break
            except Exception:
                continue
        if not cargado:
            for dll in sorted(managed.glob("*.dll")):
                try:
                    gen.load_dll(dll.read_bytes())
                    cargado = True
                except Exception:
                    continue
        if not cargado:
            raise RuntimeError("no se pudo cargar ningun ensamblado")
        _con_listas_corregidas(gen)
        env.typetree_generator = gen
        print(f"     typetree: estructura de MonoBehaviour generada desde {managed} (Unity {version})")
        return gen
    except Exception as e:
        print(f"     (typetree: fallo al generarlo: {e})")
        return None


class _LectorMono:
    """Lee MonoBehaviour sin repetir trabajo: la estructura se pide una vez por clase, y los objetos de las clases que no tienen
    ningun campo de texto (imagenes, colisiones...) no se abren. Suelen ser casi todos, y un juego puede tener millones."""

    def __init__(self, gen=None) -> None:
        self.gen = gen
        self.clases: dict = {}      # clase -> estructura, o None si no tiene campos de texto
        self.fallos: Counter = Counter()

    @staticmethod
    def clase(obj):
        """Guion + huella de su estructura: dos versiones del mismo guion no se confunden. None = no se puede saber."""
        st = getattr(obj, "serialized_type", None)
        guion, huella = getattr(st, "script_id", None), getattr(st, "old_type_hash", None)
        return (guion, huella) if guion and huella and any(guion) and hasattr(obj, "_get_typetree_node") else None

    @staticmethod
    def con_texto(nodo) -> bool:
        pila = [(h, "") for h in nodo.m_Children]
        while pila:
            n, padre = pila.pop()
            clave = padre if n.m_Name in ("Array", "data", "first", "second") else n.m_Name
            if n.m_Type == "string":
                if clave not in ("m_Name", "m_Script", "m_PathName") and not CLAVES_INTERNAS_RE.search(clave):
                    return True
            elif "anaged" in n.m_Type or "eferencedObject" in n.m_Type:
                return True   # [SerializeReference]: el contenido no se sabe hasta leerlo
            else:
                pila.extend((h, clave) for h in n.m_Children)
        return False

    def leer(self, obj) -> tuple:
        """(arbol, estructura), o (None, None) si su clase no puede tener texto. Lanza una excepcion si no se puede leer."""
        c = self.clase(obj)
        if c is None:
            return obj.read_typetree(), None
        if c not in self.clases:
            if self.fallos[c] >= 3:
                raise ValueError("estructura desconocida")   # fallaria igual en cada objeto de la clase
            try:
                if self.gen is not None:
                    self.gen.ultima_clase = ""
                nodo = obj._get_typetree_node()
                if getattr(self.gen, "ultima_clase", "") in CLASES_INTERNAS:
                    self.clases[c] = None
                    return None, None
                arbol = obj.read_typetree(nodo)
            except Exception:
                self.fallos[c] += 1
                raise
            self.clases[c] = nodo if self.con_texto(nodo) else None
            return arbol, nodo
        nodo = self.clases[c]
        return (None, None) if nodo is None else (obj.read_typetree(nodo), nodo)


class _TextosUnicos:
    """Textos de los MonoBehaviour, cada uno una sola vez aunque salga en miles de objetos.
      mono/_textos_0001.json...: lo que se traduce, con el formato de siempre: [{"p": primer sitio donde sale, "english": texto}]
      mono_refs.gz: el texto original, el que tiene ahora el paquete y todos los objetos y campos donde va cada uno."""
    POR_ARCHIVO = 2000

    def __init__(self, out: Path):
        self.out = out
        self.orig: list[str] = []
        self.puesto: list[str] = []
        self.sitio: list[list] = []
        self.refs: list = []                 # [cab, path_id, [[ruta, n de texto], ...]]
        self.actual: list[str] = []
        self.indice: dict[str, int] = {}

    def _trozos(self):
        for k in range(0, len(self.orig), self.POR_ARCHIVO):
            yield self.out / "mono" / f"_textos_{k // self.POR_ARCHIVO + 1:04d}.json", slice(k, k + self.POR_ARCHIVO)

    @classmethod
    def cargar(cls, out: Path) -> "_TextosUnicos | None":
        """Lo guardado, con la traduccion que haya ahora en los archivos. None si no hay nada; excepcion si esta danado."""
        f = out / TEXTOS_REFS
        if not f.is_file():
            return None
        u = cls(out)
        d = json.loads(gzip.decompress(f.read_bytes()).decode("utf-8"))
        u.orig, u.puesto, u.sitio, u.refs = d["orig"], d["puesto"], d["sitio"], d["refs"]
        for f, trozo in u._trozos():
            try:
                items = _cargar_json(f.read_bytes())
                if [i["p"] for i in items] != u.sitio[trozo] or not all(isinstance(i["english"], str) for i in items):
                    raise ValueError("no son los textos que se extrajeron")
                u.actual += [i["english"] for i in items]
            except Exception as e:
                OMITIDOS.add(str(f))
                print(f"     AVISO: {f.name} no se puede leer ({e}): sus textos se dejan como estaban")
                u.actual += u.puesto[trozo]
        return u

    def anadir(self, cab: str, pid: int, textos: list) -> None:
        """textos: [(ruta, original, como esta traducido, lo que hay ahora en el paquete)]"""
        refs = []
        for ruta, orig, actual, puesto in textos:
            i = self.indice.get(orig)
            if i is None:
                i = self.indice[orig] = len(self.orig)
                self.orig.append(orig)
                self.sitio.append(ruta)
                self.actual.append(actual)
                self.puesto.append(puesto)
            else:
                if self.actual[i] == orig:
                    self.actual[i] = actual
                if self.puesto[i] != puesto:   # no esta igual en todos los objetos: queda por meter
                    self.puesto[i] = orig
            refs.append([ruta, i])
        self.refs.append([cab, pid, refs])

    def guardar_refs(self) -> None:
        d = {"orig": self.orig, "puesto": self.puesto, "sitio": self.sitio, "refs": self.refs}
        escritura_atomica(self.out / TEXTOS_REFS, gzip.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 3))

    def guardar(self) -> None:
        (self.out / "mono").mkdir(parents=True, exist_ok=True)
        for f in list((self.out / "mono").glob("_textos_*")):
            f.unlink()
        for f, trozo in self._trozos():
            def datos(textos: list[str]) -> bytes:
                return json.dumps([{"p": p, "english": t} for p, t in zip(self.sitio[trozo], textos)], ensure_ascii=False, indent=1).encode("utf-8")
            escritura_atomica(f, datos(self.actual[trozo]))
            if self.actual[trozo] != self.orig[trozo]:   # ya traducido: su copia es el original, como si se tradujera ahora
                escritura_atomica(f.with_name(f.name + ".bak"), datos(self.orig[trozo]))
        self.guardar_refs()


def _textos_previos(out: Path, ent: dict) -> list:
    """[(ruta, original o None, como esta ahora)] de un objeto que una version anterior exporto a su propio archivo."""
    f = out / ent["file"]
    if not f.is_file():
        return []
    copia, orig = f.with_name(f.name + ".bak"), {}
    if copia.is_file():
        orig = {json.dumps(i["p"]): i["english"] for i in _cargar_json(copia.read_bytes())}
    return [(i["p"], orig.get(json.dumps(i["p"])), i["english"]) for i in _cargar_json(f.read_bytes())]


def _unir_textos(arbol, previos: list, candidatos: list | None = None) -> list:
    """Textos de un objeto para _TextosUnicos.anadir: los que se ven ahora en el paquete mas los ya exportados antes, con su
    traduccion. Si el paquete trae otra frase en ingles, el juego se ha actualizado y vale la nueva."""
    res, vistos = [], set()
    for ruta, orig, actual, *_ in previos:
        hay = _leer_en_arbol(arbol, ruta)
        if not isinstance(hay, str):
            continue
        orig = orig if orig is not None else hay
        if hay not in (orig, actual) and necesita_traduccion(hay, FMT_UTAGE):
            orig = actual = hay
        vistos.add(json.dumps(ruta))
        res.append((ruta, orig, actual, hay))
    if candidatos is None:
        candidatos = candidatos_mono(arbol)
    return res + [(ruta, t, t, t) for ruta, t in candidatos if json.dumps(ruta) not in vistos]


def _por_unificar(base: Path) -> bool:
    """Queda alguna extraccion con un archivo por objeto: antes de juntarlos hay que aprender las correcciones hechas a mano."""
    for mp in base.rglob("manifiesto.json"):
        if mp.parent.name.endswith(SUFIJO_UNITY) and (mp.parent / "mono").is_dir() and not (mp.parent / TEXTOS_REFS).is_file():
            return True
    return False


class _Entradas:
    """Entradas del manifiesto con indice: buscar una no recorre toda la lista (un juego puede tener cientos de miles) y
    cada una tiene su archivo, aunque el numero y el nombre se repitan en otra parte del paquete."""

    def __init__(self, lista: list[dict]):
        self.lista = lista
        self.indice: dict[tuple, list[dict]] = {}
        self.archivos: set[str] = set()
        for e in lista:
            self._apuntar(e)

    def _apuntar(self, e: dict) -> None:
        self.indice.setdefault((e["tipo"], e["id"]), []).append(e)
        self.archivos.add(e["file"].lower())   # en Windows, A.json y a.json son el mismo archivo

    def buscar(self, tipo: str, pid: int, cab: str) -> dict | None:
        return next((e for e in self.indice.get((tipo, pid), ()) if e.get("cab") in (None, "", cab)), None)

    def poner(self, e: dict) -> None:
        self.lista.append(e)
        self._apuntar(e)

    def libre(self, rel: str) -> str:
        """rel, o rel con -2, -3... si ya es el archivo de otra entrada."""
        base, punto, ext = rel.rpartition(".")
        n, sitio = 2, rel
        while sitio.lower() in self.archivos:
            sitio, n = f"{base}-{n}{punto}{ext}", n + 1
        return sitio


def _borrar_exportado(f: Path) -> None:
    for p in [f, *f.parent.glob(glob.escape(f.name) + ".bak*")]:
        try:
            p.unlink()
        except OSError:
            pass


def _separar_compartidos(man: dict, out: Path) -> int:
    """Extracciones de versiones anteriores: si varias entradas comparten archivo, no se sabe de cual es el texto. Se quitan
    para volver a sacarlas del paquete, cada una en su archivo. Devuelve cuantas eran."""
    veces = Counter(e["file"].lower() for e in man["entradas"])
    malas = [e for e in man["entradas"] if veces[e["file"].lower()] > 1]
    if malas:
        man["entradas"] = [e for e in man["entradas"] if veces[e["file"].lower()] == 1]
        repetir = {"texturas" if e["tipo"] == "Texture2D" else "texto" for e in malas}
        man["hecho"] = [h for h in man["hecho"] if h not in repetir]
        for rel in {e["file"] for e in malas}:
            _borrar_exportado(out / rel)
    return len(malas)


def extraer_unity(base: Path, args, texto: bool, texturas: bool, dry: bool) -> int:
    n = _extraer_unity(base, args, texto, texturas, dry)
    _DOCUMENTOS.clear()
    if n and texto and not dry:
        # los guiones pueden estar en un paquete y sus documentos en otro que se lee despues: esos guiones se leen otra vez
        documentos = lineas_con_documento(base)
        if documentos:
            print(f"  El juego ya trae parte en castellano ({len(documentos)} documentos): se completa lo que falta. "
                  "Elige Spanish en los ajustes del juego para verlo.")
        firma, repetir, ingles = _firma_documentos(documentos), 0, _guiones_ingleses(base)
        for mp in base.rglob("manifiesto.json"):
            try:
                man = json.loads(mp.read_text(encoding="utf-8"))
                if mp.parent.name.endswith(SUFIJO_UNITY) and (
                        man.get("documentos", firma) != firma or ingles.intersection(man.get("guiones", {}).get("otros", []))):
                    man["hecho"] = [h for h in man["hecho"] if h != "texto"]
                    escritura_atomica(mp, json.dumps(man, ensure_ascii=False, indent=1).encode("utf-8"))
                    repetir += 1
            except Exception:
                continue
        if repetir:
            n = max(n, _extraer_unity(base, args, texto, texturas, dry))
    return n


def _extraer_unity(base: Path, args, texto: bool, texturas: bool, dry: bool) -> int:
    paquetes = [p for p in iter_files(base, UNITY_EXTS | {".ab", ""})
                if es_paquete_unity(p) and not any(part.endswith(SUFIJO_UNITY) for part in p.parts)]
    paquetes.sort(key=lambda p: p.suffix.lower() == ".bundle")   # el guion original suele ir en un .bundle, y los demas idiomas fuera
    if not paquetes:
        return 0
    if dry:
        for p in paquetes:
            print(f"  [unity] {p.name}: se extraerian {'texto ' if texto else ''}{'texturas' if texturas else ''}")
        return 0
    UnityPy = _unitypy()
    if UnityPy is None:
        OMITIDOS.update(str(p) for p in paquetes)
        return 0
    hechos = 0
    documentos: dict[str, set[str]] | None = None
    for asset in paquetes:
        out = asset.with_name(asset.name + SUFIJO_UNITY)
        man_path = out / "manifiesto.json"
        man = {"asset": str(asset), "hecho": [], "entradas": [], "tam_origen": asset.stat().st_size}  # para --actualizar
        if man_path.exists():
            try:
                man = json.loads(man_path.read_text(encoding="utf-8"))
                man["asset"] = str(asset)
            except Exception:
                pass
        compartidos, internos = _separar_compartidos(man, out), 0
        if (man.get("filtro") != FILTRO_MONO or (man.get("textos") and not (out / TEXTOS_REFS).is_file())) and "texto" in man["hecho"]:
            man["hecho"] = [h for h in man["hecho"] if h != "texto"]
        man["filtro"] = FILTRO_MONO
        if (texto and "texto" in man["hecho"] and man.get("typetree") is not True
                and not getattr(args, "sin_typetree", False) and man.get("typetree_intentos", 0) < 2):
            man["hecho"] = [h for h in man["hecho"] if h != "texto"]  # aun no se ha leido con typetree: se reintenta (2 veces como mucho)
        faltan = [c for c, quiere in (("texto", texto), ("texturas", texturas)) if quiere and c not in man["hecho"]]
        if not faltan:
            continue
        print(f"  [unity] {asset.name}: extrayendo {', '.join(faltan)}...")
        try:
            env = UnityPy.load(str(asset))
        except Exception as e:
            OMITIDOS.add(str(asset))
            print(f"     no se pudo abrir: {e}")
            continue
        if _paquete_ilegible(env):
            OMITIDOS.add(str(asset))
            print("     no se ha podido leer ningun objeto (paquete danado, cifrado o de un formato no soportado)")
            continue
        if "texto" in faltan:
            gen = _generador_typetree(env, base, args)
            man["typetree"] = gen is not None
            man["typetree_intentos"] = man.get("typetree_intentos", 0) + 1
        n_ent = 0
        n_sin_tree = 0
        n_mono = 0
        ents = _Entradas(man["entradas"])
        lector, unicos, previos = _LectorMono(gen if "texto" in faltan else None), _TextosUnicos(out), {}
        if "texto" in faltan:
            man.pop("documentos", None)
            man.pop("guiones", None)
            try:
                viejo = _TextosUnicos.cargar(out)
                for cab, pid, refs in viejo.refs if viejo else ():
                    previos[(cab, pid)] = [(ruta, viejo.orig[i], viejo.actual[i], viejo.puesto[i]) for ruta, i in refs]
            except Exception as e:
                print(f"     ({TEXTOS_REFS} no se puede leer: {e}; el texto se saca otra vez del paquete)")
        objetos = list(env.objects)
        guiones: list[tuple] = []
        clases_guion: dict = {}
        aviso = time.monotonic() + 10
        for n_obj, obj in enumerate(objetos):
            if time.monotonic() >= aviso:
                print(f"     ...{n_obj} de {len(objetos)} objetos revisados, {n_ent} exportados", flush=True)
                aviso = time.monotonic() + 10
            try:
                t = obj.type.name
                pid = obj.path_id
                if "texto" in faltan and t == "TextAsset":
                    cab = getattr(obj.assets_file, "name", "")
                    previo = ents.buscar("TextAsset", pid, cab)
                    if previo and (out / previo["file"]).exists():
                        continue  # ya exportado: no se pisa (puede llevar traducciones)
                    d = obj.read()
                    s = d.m_Script
                    data = s.encode("utf-8", "surrogateescape") if isinstance(s, str) else bytes(s)
                    txt = data.decode("utf-8-sig")
                    ext = ".txt"
                    if txt.lstrip()[:1] in "{[":
                        try:
                            json.loads(txt)
                            ext = ".json"
                        except Exception:
                            pass
                    nombre = re.sub(r"[^\w.\-]+", "_", d.m_Name or "texto")[:60]
                    rel = previo["file"] if previo else ents.libre(f"textassets/{pid}_{nombre}{ext}")
                    f = out / rel
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_bytes(data)
                    huella = sha1_archivo(f)
                    if previo:   # se habia borrado el archivo exportado
                        previo.update(cab=cab, sha1=huella, inyectado=huella)
                    else:
                        ents.poner({"tipo": "TextAsset", "id": pid, "cab": cab, "file": rel, "sha1": huella, "inyectado": huella})
                    n_ent += 1
                elif "texto" in faltan and t == "MonoBehaviour":
                    n_mono += 1
                    cab = getattr(obj.assets_file, "name", "")
                    ent = ents.buscar("MonoBehaviour", pid, cab)
                    try:
                        if _es_guion_compilado(obj, clases_guion):
                            crudo = bytes(obj.get_raw_data())
                            guiones.append((cab, pid, _cad_unity(crudo, 28)[0], textos_guion_compilado(crudo), previos.get((cab, pid)) or []))
                            continue
                        tree, _ = lector.leer(obj)
                        if tree is None and ent:
                            tree = obj.read_typetree()
                    except Exception:
                        n_sin_tree += 1
                        if (cab, pid) in previos:   # antes si se leia: se conserva lo que se saco
                            unicos.anadir(cab, pid, previos[(cab, pid)])
                        continue
                    antes = previos.get((cab, pid)) or []
                    if tree is None:   # clase sin texto: lo que se saco antes de ella eran datos internos
                        internos += sum(x[3] != x[1] for x in antes)
                        continue
                    cands = None
                    if es_guion_naninovel(tree):
                        if documentos is None:
                            documentos = lineas_con_documento(base)
                        man["documentos"] = _firma_documentos(documentos)
                        con_doc = documentos.get(str(tree.get("path", "")), set())
                        claves = tree["textMap"]["idToText"]["keys"]
                        cands = candidatos_guion(tree, con_doc)

                    def sirve(x, tree=tree, cands=cands) -> bool:
                        return x[0][:3] == RUTA_GUION if cands is not None else not _es_dato_interno(_campo(x[0]), x[2])
                    previo = [x for x in antes if sirve(x)]
                    internos += sum(x[3] != x[1] for x in antes if x not in previo)   # los que ya se cambiaron en el paquete
                    if ent:   # exportado por una version anterior en su propio archivo: pasa a los textos unicos
                        try:
                            antes = _textos_previos(out, ent)
                            previo = [x for x in antes if sirve(x)]
                            internos += len(antes) - len(previo)
                        except Exception:
                            pass
                    if cands is not None:   # lo que ya se tradujo aqui se conserva; lo demas del documento se traduce alli
                        previo = [x for x in previo if x[2] != x[1] or not 0 <= x[0][3] < len(claves) or claves[x[0][3]] not in con_doc]
                    textos = _unir_textos(tree, previo, cands)
                    if ent:
                        ent["quitar"] = True
                    if not textos:
                        continue
                    unicos.anadir(cab, pid, textos)
                    n_ent += 1
                elif "texturas" in faltan and t == "Texture2D":
                    cab = getattr(obj.assets_file, "name", "")
                    previo = ents.buscar("Texture2D", pid, cab)
                    if previo and (out / previo["file"]).exists():
                        continue
                    d = obj.read()
                    if textura_peligrosa(d):
                        continue  # atlas de sprites, fuentes (SDF), mascaras...: no son pantallas con texto
                    img = d.image
                    if img.width < 48 or img.height < 16:
                        continue
                    nombre = re.sub(r"[^\w.\-]+", "_", d.m_Name or "tex")[:60]
                    rel = previo["file"] if previo else ents.libre(f"textures/{pid}_{nombre}.png")
                    f = out / rel
                    f.parent.mkdir(parents=True, exist_ok=True)
                    img.save(f, format="PNG")
                    huella = sha1_archivo(f)
                    if previo:
                        previo.update(cab=cab, sha1=huella, inyectado=huella)
                    else:
                        ents.poner({"tipo": "Texture2D", "id": pid, "cab": cab, "file": rel, "sha1": huella, "inyectado": huella})
                    n_ent += 1
            except Exception:
                continue
        if guiones:
            n_ent += _anadir_guiones(base, man, guiones, unicos)
        if "texto" in faltan:
            man["entradas"] = [e for e in man["entradas"] if not e.get("quitar")]
            if unicos.refs or (out / TEXTOS_REFS).is_file():
                unicos.guardar()
                man["textos"] = True
                print(f"     {len(unicos.orig)} textos distintos en la interfaz, que aparecen {sum(len(x[2]) for x in unicos.refs)} veces")
        man["hecho"] = sorted(set(man["hecho"]) | set(faltan))
        out.mkdir(exist_ok=True)
        escritura_atomica(man_path, json.dumps(man, ensure_ascii=False, indent=1).encode("utf-8"))
        if "texto" in faltan and (out / "mono").is_dir():   # los de un archivo por objeto, ya unidos, y restos de una extraccion cortada
            quedan = {e["file"].lower() for e in man["entradas"]}
            for f in list((out / "mono").glob("*.json")):
                if not f.name.startswith("_textos_") and f"mono/{f.name}".lower() not in quedan:
                    _borrar_exportado(f)
        print(f"     {n_ent} elementos exportados a {out.name}/")
        if (compartidos or internos) and asset.with_name(asset.name + ".bak").is_file():
            print("     AVISO: una version anterior del traductor ya modifico este paquete y pudo cambiar datos internos de los\n"
                  "     botones o mezclar textos. Para rehacerlo desde el original, ejecuta con --restaurar y despues con --actualizar.")
        if "texto" in faltan and n_sin_tree:
            print(f"     AVISO: {n_sin_tree} de {n_mono} MonoBehaviour no se pueden leer (el juego no guarda su estructura); "
                  f"el texto de interfaz que haya ahi no se puede traducir con este metodo.")
        hechos += 1
    return hechos


def _es_guion_compilado(obj, clases: dict) -> bool:
    """Guion de Naninovel con las lineas en [SerializeReference]. Se mira una vez por clase y solo si el archivo usa esas referencias."""
    if not getattr(obj.assets_file, "ref_types", None):
        return False
    sid = getattr(getattr(obj, "serialized_type", None), "script_id", None)
    sid = bytes(sid) if sid else None
    if not sid:
        return False
    if (id(obj.assets_file), sid) not in clases:
        crudo = bytes(obj.get_raw_data())
        clases[id(obj.assets_file), sid] = b"ScriptLine\0" in crudo and b"Elringus.Naninovel.Runtime" in crudo
    return clases[id(obj.assets_file), sid]


def _guiones_ingleses(base: Path) -> set[str]:
    """Guiones antiguos de Naninovel de los que el juego trae version en ingles, en cualquiera de sus paquetes ya leidos."""
    res: set[str] = set()
    for mp in base.rglob("manifiesto.json"):
        if mp.parent.name.endswith(SUFIJO_UNITY):
            try:
                res.update(json.loads(mp.read_text(encoding="utf-8")).get("guiones", {}).get("ingles", []))
            except Exception:
                continue
    return res


def _anadir_guiones(base: Path, man: dict, guiones: list, unicos: "_TextosUnicos") -> int:
    """Pasa a los textos por traducir los guiones compilados. guiones: [(cab, id, nombre, textos del paquete, extraccion anterior)].
    Si el juego trae el mismo guion en varios idiomas solo se saca el ingles, que es el que se vera en castellano."""
    listos: list[tuple] = []
    for cab, pid, nombre, ts, previo in guiones:
        antes = {ruta[1]: (orig, actual) for ruta, orig, actual, _ in previo if ruta[0] == "#guion"}
        textos = []
        for n, (_, t) in enumerate(ts):
            orig, actual = antes.get(n, (t, t))
            if t not in (orig, actual) and necesita_traduccion(t, FMT_UTAGE):
                orig = actual = t   # el juego se ha actualizado
            textos.append((["#guion", n], orig, actual, t))
        listos.append((cab, pid, nombre, [x for x in textos if x[0][1] in antes or (
            re.search(r"[^\W\d_]{2}", x[3]) and necesita_traduccion(x[3], FMT_UTAGE))], lengua_guion([x[1] for x in textos])))
    ingles = {x[2] for x in listos if x[4] == "en"}
    hay = ingles | _guiones_ingleses(base)
    ya = {x[2] for x in listos if x[4] == "es"} - hay   # el ingles que tradujo una ejecucion anterior
    hechos, otros, saltados = 0, set(), 0
    for cab, pid, nombre, textos, lengua in listos:
        if lengua != "en" and nombre in hay | ya and not (lengua == "es" and nombre in ya):
            saltados += 1
            continue
        if lengua == "otro":
            otros.add(nombre)
        if textos:
            unicos.anadir(cab, pid, textos)
            hechos += 1
    man["guiones"] = {"ingles": sorted(ingles | ya), "otros": sorted(otros)}
    if saltados:
        print("     el juego trae los guiones en varios idiomas: se traduce el ingles. Pon el juego en ingles para verlo en castellano.")
    return hechos


def _log_reinyeccion(base: Path, texto: str) -> None:
    OMITIDOS.add("reinyeccion: " + texto.split("\n", 1)[0])
    try:
        with open(base / "reinyeccion_error.log", "a", encoding="utf-8") as fh:
            fh.write(texto + "\n" + "-" * 60 + "\n")
    except Exception:
        pass


# ---------------------------------------------------------------------------- copias de seguridad y registro de cambios
def _copiar_archivo(src: Path, dst: Path) -> None:
    """Copia de disco a disco (sin cargar el archivo en memoria) y cambio atomico."""
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.copyfile(src, tmp)
    _reemplazar_archivo(tmp, dst)


def _ruta_en(base: Path, ruta: str) -> Path | None:
    """Donde esta en ESTA carpeta un paquete que se apunto con su ruta completa. Si el juego se ha copiado, movido o cambiado de
    nombre, la ruta apuntada es la de la otra carpeta, que no se debe tocar. None si aqui no esta ni el paquete ni su copia."""
    p = Path(ruta)
    if base.parts and p.is_relative_to(base) and ".." not in p.relative_to(base).parts:
        return p
    partes = [x for x in p.parts if x not in ("..", p.anchor)]   # con --dir relativo se apunta ../juego/x: eso es otra carpeta
    for i in range(len(partes)):
        q = base.joinpath(*partes[i:])
        if q.is_file() or q.with_name(q.name + ".bak").is_file():
            return q
    return p if not base.parts and len(partes) == len(p.parts) else None   # --dir . y falta el archivo: que se avise


def _leer_cambios(base: Path) -> dict:
    try:
        d = json.loads((base / CAMBIOS_JSON).read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("cambios"), list):
            aqui = []
            for c in d["cambios"]:
                a = _ruta_en(base, c["asset"]) if isinstance(c, dict) and c.get("asset") else None
                if a is not None:
                    bak = str(a.with_name(Path(c["bak"]).name)) if c.get("bak") else ""   # la copia va siempre al lado
                    aqui.append({**c, "asset": str(a), "bak": bak})
            d["cambios"] = aqui
            return d
    except Exception:
        pass
    return {"cambios": []}


def registrar_cambio(base: Path, asset: Path, bak: Path | None, tipos: dict, tam_antes: int, tam_despues: int,
                     sha1_despues: str = "") -> None:
    """Apunta que paquete se sustituyo y donde esta su copia original: lo usan --restaurar y el vigilante de cuelgues."""
    d = _leer_cambios(base)
    d["cambios"] = [c for c in d["cambios"] if c.get("asset") != str(asset)]
    d["cambios"].append({"asset": str(asset), "bak": str(bak) if bak else "", "fecha": time.strftime("%Y-%m-%d %H:%M:%S"),
                         "elementos": tipos, "tam_antes": tam_antes, "tam_despues": tam_despues,
                         "sha1_despues": sha1_despues})
    escritura_atomica(base / CAMBIOS_JSON, json.dumps(d, ensure_ascii=False, indent=1).encode("utf-8"))


# ---------------------------------------------------------------------------- texturas que NO se deben reinyectar
TEX_PELIGROSAS_RE = re.compile(r"atlas|sdf|font|fnt|sprite[_ ]?sheet|tileset|tilemap|lightmap|cubemap|reflection|"
                               r"\bnoise\b|\blut\b|\bmask\b|shadow|gradient", re.I)
TEX_UN_CANAL = {"Alpha8", "R8", "R16", "RHalf", "RFloat", "EAC_R", "EAC_R_SIGNED", "RG16", "RG32", "RGHalf", "RGFloat",
                "BC4", "BC5"}
TEX_MAX_PIXELES = 4096 * 4096


def textura_peligrosa(d) -> str:
    """Motivo por el que una Texture2D no se toca ('' si se puede reinyectar). Las fuentes (TextMeshPro SDF), atlas de
    sprites, mascaras y mapas de luz no son 'pantallas con texto': el OCR las estropea y el juego se queda cargando."""
    nombre = str(getattr(d, "m_Name", "") or "")
    if TEX_PELIGROSAS_RE.search(nombre):
        return f"'{nombre}' parece un atlas/fuente/efecto"
    try:
        w, h = int(d.m_Width), int(d.m_Height)
        if w * h > TEX_MAX_PIXELES:
            return f"demasiado grande ({w}x{h})"
    except Exception:
        pass
    try:
        dim = getattr(d, "m_TextureDimension", 2)
        if dim not in (2, None):
            return "no es una textura 2D normal (cubemap/3D)"
    except Exception:
        pass
    try:
        from UnityPy.enums import TextureFormat
        nf = TextureFormat(int(d.m_TextureFormat)).name
        if nf in TEX_UN_CANAL:
            return f"formato de un solo canal ({nf}): fuente o mascara"
    except Exception:
        pass
    return ""


from contextlib import contextmanager


@contextmanager
def _bloques_sin_comprimir(activo: bool, tam: int = 128 << 20):
    """Mientras dura, UnityPy parte en bloques de 128 MB los datos que NO lleva comprimidos (en vez de un solo bloque)."""
    if not activo:
        yield
        return
    try:
        from UnityPy.helpers import CompressionHelper as CH
    except Exception:
        yield
        return
    orig = CH.chunk_based_compress

    def multi(data, flag):
        if flag & 0x3F == 0 and len(data) > tam:
            return data, [(min(tam, len(data) - p),) * 2 + (flag,) for p in range(0, len(data), tam)]
        return orig(data, flag)
    CH.chunk_based_compress = multi
    try:
        yield
    finally:
        CH.chunk_based_compress = orig


def _es_bundle(f) -> bool:
    try:
        from UnityPy.files import BundleFile
        return isinstance(f, BundleFile)
    except Exception:
        return hasattr(f, "dataflags")


def _validar_paquete(UnityPy, ruta: Path, n_orig: int, modificados: list, gen) -> str | None:
    """Vuelve a abrir el paquete recien guardado y comprueba que tiene los mismos objetos y que lo reinyectado se lee.
    Devuelve el motivo del fallo o None si todo esta bien."""
    try:
        env2 = UnityPy.load(str(ruta))
    except Exception as e:
        return f"no se vuelve a abrir: {e}"
    try:
        if gen is not None:
            env2.typetree_generator = gen
        lista2 = list(env2.objects)
        # OJO: los path_id solo son unicos DENTRO de cada archivo interno del paquete (CAB-xxx); se cuentan objetos, no ids
        if len(lista2) != n_orig:
            return f"tiene {len(lista2)} objetos y el original {n_orig}"
        por_id2: dict = {}
        ids = {pid for _, pid in modificados}
        for o in (o for o in lista2 if o.path_id in ids):
            por_id2.setdefault(o.path_id, []).append(o)
        vistos: Counter = Counter()
        clases_guion: dict = {}
        for tipo, pid in modificados:
            cands = [o for o in por_id2.get(pid, []) if o.type.name == tipo]
            if not cands:
                return f"falta el objeto {pid} ({tipo})"
            o = cands[0]
            vistos[tipo] += 1
            if vistos[tipo] > 25:
                continue  # con una muestra basta; no se decodifican cientos de texturas
            try:
                if tipo == "Texture2D":
                    o.read().image.load()
                elif tipo == "TextAsset":
                    o.read()
                elif _es_guion_compilado(o, clases_guion):
                    textos_guion_compilado(bytes(o.get_raw_data()))
                elif gen is not None:
                    o.read_typetree()
            except Exception as e:
                return f"el objeto {pid} ({tipo}) no se puede leer tras guardar: {e}"
        return None
    except Exception as e:
        return f"error al comprobar: {e}"
    finally:
        env2 = None


def liberar_ollama(url: str, modelos) -> None:
    """Descarga los modelos de la memoria de Ollama (keep_alive=0): la FASE 4 necesita toda la RAM para abrir paquetes grandes."""
    for m in {x for x in modelos if x}:
        try:
            requests.post(url.rstrip("/") + "/api/generate", json={"model": m, "keep_alive": 0}, timeout=15)
        except Exception:
            pass


def _aviso_memoria(tam: int) -> None:
    """UnityPy carga el paquete entero y al guardar hace varias copias: hacen falta ~3 veces su tamano en RAM libre."""
    try:
        import psutil
        libre = psutil.virtual_memory().available
        virt = psutil.swap_memory().free
    except Exception:
        return
    print(f"     memoria libre: {libre / (1 << 30):.1f} GB (+{virt / (1 << 30):.1f} GB de memoria virtual); "
          f"el paquete pesa {tam / (1 << 30):.1f} GB y hacen falta unos {3 * tam / (1 << 30):.0f} GB")
    if libre < 3 * tam:
        print("     AVISO: puede quedarse sin memoria. Cierra Ollama (icono de la bandeja > Quit), navegador y juegos; si aun asi "
              "falla, aumenta la memoria virtual de Windows (ver mensaje de error).")


def _nombre_limpio(n: str) -> str:
    return re.sub(r"[^\w.\-]+", "_", str(n or ""))[:60]


def _buscar_objeto(por_id: dict, e: dict):
    """Objeto del paquete que corresponde a una entrada del manifiesto. Los path_id se REPITEN entre los archivos internos
    de un paquete (CAB-xxx, sharedassets...): se usa el archivo interno ('cab') si esta apuntado; si no, el tipo y, si aun
    hay varios, el nombre. Si sigue sin ser unico no se toca nada (mejor no inyectar que inyectar en el objeto equivocado)."""
    cands = por_id.get(e["id"], [])
    cab = e.get("cab")
    if cab:
        c2 = [o for o in cands if getattr(o.assets_file, "name", "") == cab and o.type.name == e["tipo"]]
        if len(c2) == 1:
            return c2[0]
    cands = [o for o in cands if o.type.name == e["tipo"]]
    if len(cands) == 1:
        return cands[0]
    if len(cands) > 1:
        quiero = re.sub(r"\.[A-Za-z0-9]+$", "", re.sub(r"^\d+_", "", Path(e["file"]).name))
        for o in cands:
            try:
                nm = o.read().m_Name if e["tipo"] != "MonoBehaviour" else o.read_typetree().get("m_Name")
            except Exception:
                continue
            if _nombre_limpio(nm) == quiero:
                return o
    return None


# ---------------------------------------------------------------------------- catalogo de Addressables (StreamingAssets/aa/catalog.json)
# Guarda el CRC de cada .bundle, y Unity no carga un paquete que no coincida con el suyo: uno traducido, aunque sea valido,
# dejaria el juego sin ese contenido. Un CRC 0 es "no comprobar" (AssetBundle.LoadFromFileAsync).
CRC_CATALOGO_RE = re.compile(r'("m_Crc":)(\d+)')


CATALOGO_BIN = struct.pack("<Ii", 0x0de38942, 2)   # principio de catalog.bin (Addressables 2): marca y version


def es_catalogo(path: Path, raw: bytes) -> bool:
    """catalog.json (Addressables 1) o catalog.bin (Addressables 2)."""
    nombre = path.name.lower()
    return nombre.startswith("catalog") and (raw.startswith(CATALOGO_BIN) if nombre.endswith(".bin") else b'"m_ExtraDataString"' in raw)


def _catalogos(base: Path) -> list[Path]:
    return [p for p in iter_files(base, {".json", ".bin"}) if p.name.lower().startswith("catalog") and es_catalogo(p, p.read_bytes())]


def _catalogo_sin_crc(raw: bytes, bundles: set[str] | None) -> tuple[bytes, int]:
    """(catalogo con el CRC de esos .bundle a 0, cuantos ha cambiado). bundles=None: todos. El 0 se rellena con espacios para
    que ocupe lo mismo: los demas datos se leen por su posicion y no se mueve ni un byte."""
    d = json.loads(raw.decode("utf-8-sig"))
    viejo = d["m_ExtraDataString"]
    extra, entradas = bytearray(base64.b64decode(viejo)), base64.b64decode(d["m_EntryDataString"])
    posiciones = set()
    for k in range(struct.unpack_from("<i", entradas)[0]):
        interno, _, _, _, dato = struct.unpack_from("<5i", entradas, 4 + 28 * k)
        nombre = re.split(r"[\\/]", d["m_InternalIds"][interno])[-1].lower()
        if d.get("m_InternalIdPrefixes"):
            nombre = re.sub(r"^\d+#", "", nombre)   # "3#datos.bundle": el principio de la ruta va en una lista aparte
        if dato >= 0 and (bundles is None or nombre in bundles):
            posiciones.add(dato)
    n = 0
    for p in posiciones:
        if extra[p] != 7:      # 7 = objeto JSON: tipo, ensamblado, clase, longitud (int32) y texto UTF-16
            continue
        p += 1
        for _ in range(2):
            p += 1 + extra[p]
        largo = struct.unpack_from("<i", extra, p)[0]
        p += 4
        texto = bytes(extra[p:p + largo]).decode("utf-16-le")
        m = CRC_CATALOGO_RE.search(texto)
        if m and int(m.group(2)):
            extra[p:p + largo] = (texto[:m.start(2)] + "0".ljust(len(m.group(2))) + texto[m.end(2):]).encode("utf-16-le")
            n += 1
    if not n:
        return raw, 0
    if raw.count(viejo.encode()) != 1:
        raise ValueError("no se puede situar m_ExtraDataString en el catalogo")
    return raw.replace(viejo.encode(), base64.b64encode(bytes(extra))), n


def _catalogo_bin_sin_crc(raw: bytes, bundles: set[str], tamanos: dict[str, set[int]]) -> tuple[bytes, int, list[str]]:
    """(catalog.bin con el CRC de esos .bundle a 0, cuantos ha cambiado, los que no se han podido situar con seguridad).
    Addressables 2 guarda de cada paquete cinco enteros: posicion de su huella, nombre, CRC, tamano y posicion de las opciones
    (AssetBundleRequestOptionsSerializationAdapter). Se busca por la huella, que suele ir en el nombre del archivo, o si no por el
    tamano. Solo se acepta si el tamano es el del archivo, las opciones tienen sentido y no hay otra ficha igual."""
    sal, n, dudosos = bytearray(raw), 0, []

    def posiciones(b: bytes):
        i = raw.find(b)
        while i >= 0:
            yield i
            i = raw.find(b, i + 1)

    def ficha(f: int, tams: set[int]) -> bool:
        if f < 0 or f + 20 > len(raw):
            return False
        huella, nombre, _, tam, op = struct.unpack_from("<5I", raw, f)
        if tam not in tams or huella + 16 > len(raw) or (nombre != 0xFFFFFFFF and nombre & 0x3FFFFFFF >= len(raw)) or op + 8 > len(raw):
            return False
        espera, redirecciones, reintentos, marcas = struct.unpack_from("<hBBI", raw, op)
        return espera >= 0 and redirecciones <= 128 and reintentos <= 128 and marcas < 256
    for nombre in sorted(b for b in bundles if b.endswith(".bundle")):
        m = re.search(r"(?:^|_)([0-9a-f]{32})\.bundle$", nombre)
        huellas = list(posiciones(bytes.fromhex(m.group(1)))) if m else []
        tams = tamanos.get(nombre, set())
        if huellas:
            fichas = {f for h in huellas for f in posiciones(struct.pack("<I", h)) if ficha(f, tams)}
        elif not tams or (m and m.group(1).encode() not in raw and m.group(1).encode("utf-16-le") not in raw):
            continue   # no va con este catalogo: el juego no lo carga con el
        else:
            fichas = {f - 12 for t in tams for f in posiciones(struct.pack("<I", t)) if ficha(f - 12, tams)}
        if len(fichas) != 1:
            dudosos.append(nombre)
            continue
        f = fichas.pop() + 8
        if struct.unpack_from("<I", raw, f)[0]:
            struct.pack_into("<I", sal, f, 0)
            n += 1
    return bytes(sal), n, dudosos


def _tamanos_bundles(cat: Path) -> dict[str, set[int]]:
    """Tamanos de cada .bundle que acompana al catalogo y de sus copias .bak (el catalogo guarda el del original)."""
    res: dict[str, set[int]] = {}
    for p in cat.parent.rglob("*.bundle*"):
        m = re.match(r"(.+\.bundle)(?:\.bak.*)?$", p.name.lower())
        if m and p.is_file():
            res.setdefault(m.group(1), set()).add(p.stat().st_size)
    return res


def _mismo_catalogo(a: bytes, b: bytes) -> bool:
    """Los dos son de la misma version del juego: solo se diferencian, como mucho, en los CRC."""
    if a.startswith(CATALOGO_BIN) and b.startswith(CATALOGO_BIN):
        return len(a) == len(b) and all(x == y or not x or not y for x, y in zip(a, b))
    try:
        return _catalogo_sin_crc(a, None)[0] == _catalogo_sin_crc(b, None)[0]
    except Exception:
        return a == b


def ajustar_catalogos(base: Path, bundles: set[str], args) -> None:
    """Quita la comprobacion de CRC de los .bundle que se van a sustituir (o ya se sustituyeron), con copia del catalogo."""
    for cat in _catalogos(base):
        raw = cat.read_bytes()
        if cat.suffix.lower() == ".bin":
            nuevo, n, dudosos = _catalogo_bin_sin_crc(raw, bundles, _tamanos_bundles(cat))
            if dudosos:
                raise ValueError(f"{cat.name}: no se encuentra el CRC de {', '.join(dudosos[:3])}; el juego podria rechazar el paquete traducido")
        else:
            nuevo, n = _catalogo_sin_crc(raw, bundles)
        if not n:
            continue
        copia = ultima_copia(cat)
        if copia.is_file() and not args.no_backup and not _mismo_catalogo(copia.read_bytes(), raw):
            copia_version_nueva(cat, raw)   # el juego se ha actualizado
        else:
            hacer_backup(cat, raw, args)
        escritura_atomica(cat, nuevo)
        print(f"     {cat.name}: {n} paquete(s) sin comprobacion de CRC, para que el juego acepte la traduccion")


def _revisar_catalogos(base: Path, args) -> None:
    """Paquetes que una version anterior del programa ya sustituyo sin tocar el catalogo: el juego los rechazaria."""
    puestos = set()
    for c in _leer_cambios(base)["cambios"]:
        a = Path(c.get("asset") or "")
        if a.is_file() and a.stat().st_size == c.get("tam_despues"):   # sigue siendo el traducido
            puestos.add(a.name.lower())
    if not puestos:
        return
    try:
        ajustar_catalogos(base, puestos, args)
    except Exception as e:
        print(f"     AVISO: no se pudo revisar el catalogo de Addressables ({type(e).__name__}: {e})")
        _log_reinyeccion(base, f"catalogo: {e}\n{traceback.format_exc()}")
    if any(p.stem.lower().startswith("catalog") and (p.suffix.lower() == ".bundle" or not _cabecera(p).startswith(CATALOGO_BIN))
           for p in iter_files(base, {".bin", ".bundle"})):
        print("     AVISO: el catalogo de este juego va comprimido o es de otra version, y este programa no sabe ajustarlo. Si el juego da\n"
              "     el error 'CRC Mismatch' o le falta contenido, usa --restaurar.")


def reinyectar_unity(base: Path, args) -> int:
    """FASE 4: mete en el paquete Unity lo que haya cambiado respecto a lo exportado.
    Seguridad: no toca atlas/fuentes, guarda con la compresion del original, VUELVE A ABRIR el resultado antes de sustituir
    el original (si no es valido, el juego no se toca) y apunta cada cambio en .omnibus_cambios.json para --restaurar."""
    mans = [m for m in base.rglob("manifiesto.json") if m.parent.name.endswith(SUFIJO_UNITY)]
    forzar = bool(getattr(args, "reaplicar", False))
    hechos = 0
    for mp in mans:
        try:
            man = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            continue
        cambiados = []
        for e in man["entradas"]:
            f = mp.parent / e["file"]
            if f.exists() and (forzar or sha1_archivo(f) != e.get("inyectado")):
                cambiados.append(e)
        unicos = None
        try:
            unicos = _TextosUnicos.cargar(mp.parent)
        except Exception as e:
            OMITIDOS.add(str(mp.parent / TEXTOS_REFS))
            print(f"     AVISO: {mp.parent.name}/{TEXTOS_REFS} no se puede leer ({e}): el texto de la interfaz no se mete en el juego")
        pend = {i for i, t in enumerate(unicos.actual) if t != (unicos.orig if forzar else unicos.puesto)[i]} if unicos else set()
        for cab, pid, refs in unicos.refs if pend else ():
            suyos = [(ruta, i) for ruta, i in refs if i in pend]
            if suyos:
                cambiados.append({"tipo": "MonoBehaviour", "id": pid, "cab": cab, "file": f"mono/{pid}", "_textos": suyos})
        if not cambiados:
            continue
        asset = mp.parent.with_name(mp.parent.name[:-len(SUFIJO_UNITY)])   # el de esta carpeta: el juego puede ser una copia de otro
        man["asset"] = str(asset)
        UnityPy = _unitypy()
        if UnityPy is None or not asset.exists():
            continue
        print(f"  [unity] reinyectando {len(cambiados)} elementos en {asset}")
        _aviso_memoria(asset.stat().st_size)
        nuevo = asset.with_name(asset.name + ".omnibus_nuevo")
        env = None
        try:
            from PIL import Image
            env = UnityPy.load(str(asset))
            n_orig = sum(1 for _ in env.objects)
            gen = _generador_typetree(env, base, args) if any(e["tipo"] == "MonoBehaviour" for e in cambiados) else None
            por_id: dict = {}
            ids = {e["id"] for e in cambiados}
            for o in env.objects:
                if o.path_id in ids:
                    por_id.setdefault(o.path_id, []).append(o)
            buenos, malos, omitidos, sin_obj = [], [], [], []
            lector, ya, aviso = _LectorMono(), 0, time.monotonic() + 10
            for n_e, e in enumerate(cambiados):
                if time.monotonic() >= aviso:
                    print(f"     ...{n_e} de {len(cambiados)} elementos", flush=True)
                    aviso = time.monotonic() + 10
                o = _buscar_objeto(por_id, e)
                f = mp.parent / e["file"]
                if o is None:
                    sin_obj.append(e)
                    continue
                try:
                    if e["tipo"] == "TextAsset":
                        d = o.read()
                        d.m_Script = f.read_bytes().decode("utf-8", "surrogateescape")
                        d.save()
                    elif "_textos" in e and e["_textos"][0][0][0] == "#guion":
                        crudo = bytes(o.get_raw_data())
                        sitios, nuevos_t = textos_guion_compilado(crudo), {}
                        for (_, n), i in e["_textos"]:
                            h = sitios[n][1] if n < len(sitios) else None
                            if h not in (unicos.orig[i], unicos.puesto[i], unicos.actual[i]):
                                raise ValueError("en su sitio hay otro texto (el juego ha cambiado)")
                            if h != unicos.actual[i]:
                                nuevos_t[sitios[n][0]] = unicos.actual[i]
                        if not nuevos_t:
                            ya += 1
                            continue
                        listo = poner_en_guion(crudo, nuevos_t)
                        if [t for _, t in textos_guion_compilado(listo)] != [nuevos_t.get(pos, t) for pos, t in sitios]:
                            raise ValueError("el guion no queda bien al cambiar el texto")
                        o.set_raw_data(listo)
                    elif "_textos" in e:
                        tree, nodo = lector.leer(o)
                        hay = [_leer_en_arbol(tree, ruta) for ruta, _ in e["_textos"]]
                        if all(h == unicos.actual[i] for h, (_, i) in zip(hay, e["_textos"])):
                            ya += 1   # este objeto ya lo tiene
                            continue
                        for h, (ruta, i) in zip(hay, e["_textos"]):
                            if h not in (unicos.orig[i], unicos.puesto[i], unicos.actual[i]):
                                raise ValueError("en su sitio hay otro texto (el juego ha cambiado)")
                            poner_en_arbol(tree, ruta, unicos.actual[i])
                        o.save_typetree(tree, nodo) if nodo is not None else o.save_typetree(tree)
                    elif e["tipo"] == "MonoBehaviour":
                        tree = o.read_typetree()
                        for item in _cargar_json(f.read_bytes()):
                            poner_en_arbol(tree, item["p"], item["english"])
                        o.save_typetree(tree)
                    elif e["tipo"] == "Texture2D":
                        d = o.read()
                        razon = textura_peligrosa(d)
                        if razon:
                            omitidos.append((e, razon))
                            continue
                        with Image.open(f) as im:
                            if (im.width, im.height) != (int(d.m_Width), int(d.m_Height)):
                                raise ValueError(f"el tamano cambio ({im.width}x{im.height} en vez de {d.m_Width}x{d.m_Height})")
                            im.load()
                            img = im.convert("RGBA") if im.mode not in ("RGB", "RGBA") else im.copy()
                        d.set_image(img)  # conserva el formato original (DXT, ETC, ASTC, RGBA32...)
                        try:
                            if getattr(d, "m_StreamingMipmaps", None):
                                d.m_StreamingMipmaps = False  # se quitaron los mipmaps: el juego no debe esperar a streamearlos
                        except Exception:
                            pass
                        d.save()
                    e["cab"] = getattr(o.assets_file, "name", "")
                    buenos.append(e)
                except Exception as ex:
                    malos.append((e, ex))
                    if len(malos) <= 3:
                        _log_reinyeccion(base, f"{e['tipo']} {e['file']}: {ex}\n{traceback.format_exc()}")
            if sin_obj:
                print(f"     {len(sin_obj)} elementos no se pueden situar con seguridad en el paquete (id repetido o ya no existe) "
                      f"y se dejan como estaban; p. ej. {sin_obj[0]['file']}")
            if omitidos:
                print(f"     {len(omitidos)} texturas omitidas a proposito (atlas, fuentes, mascaras o demasiado grandes); "
                      f"p. ej.: {omitidos[0][1]}")
                for e, _ in omitidos:
                    e["inyectado"] = sha1_archivo(mp.parent / e["file"])
            if malos:
                print(f"     {len(malos)} elementos no se pudieron reinyectar y se dejan como estaban (detalle en reinyeccion_error.log)")
                for e, ex in malos[:5]:
                    print(f"       - {e['file']}: {ex}")
            if unicos and pend:   # lo que quede bien puesto en todos sus objetos no se repite la proxima vez
                fallidos = {i for e in [x for x, _ in malos] + sin_obj for _, i in e.get("_textos", ())}
                puesto = [t if n in pend and n not in fallidos else p for n, (t, p) in enumerate(zip(unicos.actual, unicos.puesto))]
            if not buenos:
                if ya:
                    unicos.puesto = puesto
                    unicos.guardar_refs()
                print("     nada que guardar en este paquete (el original no se toca)")
                if omitidos:
                    escritura_atomica(mp, json.dumps(man, ensure_ascii=False, indent=1).encode("utf-8"))
                continue
            if getattr(env, "file", None) is None:
                print("     no se puede guardar este tipo de paquete")
                continue
            tam0 = asset.stat().st_size
            # Compresion: la ORIGINAL del paquete. Solo si es enorme (>3 GiB) se usa lz4, que parte los datos en bloques
            # de 128 KB (un unico bloque de mas de 4 GiB desborda el campo de 32 bits). Los .assets no tienen compresion.
            modo = getattr(args, "compresion", "auto")
            if _es_bundle(env.file):
                # (packer, varios bloques sin comprimir). UnityPy guarda un paquete SIN comprimir en UN solo bloque y el
                # tamano del bloque es de 32 bits: si descomprimido pasa de 4 GiB falla ('I' format requires 0 <= number <=
                # 4294967295). Con varios bloques sin comprimir el paquete sigue siendo "sin comprimir" para el juego.
                intentos = {"lz4": [("lz4", False)], "sin": [("none", True)]}.get(
                    modo, [("original", True), ("lz4", False)])
            else:
                intentos = [(None, False)]
            data = None
            for pk, multi in intentos:
                try:
                    with _bloques_sin_comprimir(multi):
                        data = env.file.save(packer=pk) if pk else env.file.save()
                    print(f"     guardado con compresion '{pk or 'sin cambios'}'" + (" (bloques de 128 MB)" if multi else ""))
                    break
                except Exception as ex:
                    data = None
                    _log_reinyeccion(base, f"env.file.save(packer={pk}): {ex}\n{traceback.format_exc()}")
                    print(f"     no se pudo guardar con compresion '{pk}': {ex}")
            if data is None:
                print("     fallo al guardar el paquete (detalle en reinyeccion_error.log); el original no se toca")
                continue
            # Soltar UnityPy ANTES de reemplazar: en Windows un archivo abierto no se puede sustituir.
            tam1 = len(data)
            modificados = [(e["tipo"], e["id"]) for e in buenos]
            tipos = dict(Counter(e["tipo"] for e in buenos))
            o = d = tree = por_id = env = None
            gc.collect()
            nuevo.write_bytes(data)
            del data
            gc.collect()
            if tam1 < tam0 * 0.5:
                print(f"     el paquete nuevo pesa {tam1 >> 20} MB y el original {tam0 >> 20} MB: algo va mal, no se sustituye")
                _log_reinyeccion(base, f"{asset}: tamano sospechoso {tam1} vs {tam0}")
                continue
            err = _validar_paquete(UnityPy, nuevo, n_orig, modificados, gen)
            if err:
                print(f"     el paquete resultante NO es valido ({err}); el original no se toca")
                _log_reinyeccion(base, f"{asset}: paquete nuevo invalido: {err}")
                continue
            bak = None
            if not args.no_backup:
                bak = asset.with_name(asset.name + ".bak")
                if not bak.exists():
                    _copiar_archivo(asset, bak)  # copia de disco a disco: sin cargar 3 GB en memoria
                if bak.stat().st_size == 0:
                    print(f"     la copia {bak} esta vacia: no se sustituye nada")
                    continue
            else:
                print("     AVISO: --no-backup: no se guarda copia del paquete original")
            try:
                sha_nuevo = sha1_archivo(nuevo)  # huella del paquete traducido: --actualizar distingue asi una version nueva
            except OSError:
                sha_nuevo = ""
            ajustar_catalogos(base, {asset.name.lower()}, args)   # antes de sustituir: si falla, el paquete no se toca
            _reemplazar_archivo(nuevo, asset)
            registrar_cambio(base, asset, bak, tipos, tam0, tam1, sha_nuevo)
            for e in buenos:
                if "_textos" not in e:
                    e["inyectado"] = sha1_archivo(mp.parent / e["file"])
            if unicos and pend:
                unicos.puesto = puesto
                unicos.guardar_refs()
            escritura_atomica(mp, json.dumps(man, ensure_ascii=False, indent=1).encode("utf-8"))
            print(f"     {len(buenos)} elementos reinyectados ({tam0 >> 20} MB -> {tam1 >> 20} MB; paquete validado)")
            if bak:
                print(f"     copia del original: {bak}")
                print("     si el juego no arranca: python traductor_omnibus.py --dir \"<juego>\" --restaurar")
            hechos += 1
        except BaseException as e:
            if isinstance(e, KeyboardInterrupt):
                raise
            nombre_err = type(e).__name__
            print(f"     fallo al reinyectar: {nombre_err}: {e}")
            _log_reinyeccion(base, f"{asset}: {nombre_err}: {e}\n{traceback.format_exc()}")
            if isinstance(e, MemoryError) or not str(e):
                print("     Un error SIN mensaje al abrir el paquete casi siempre es falta de memoria (RAM + memoria virtual).\n"
                      "     1) Cierra Ollama del todo (bandeja del sistema > Quit), el navegador y otros programas.\n"
                      "     2) Sube la memoria virtual: Windows > 'Ver configuracion avanzada del sistema' > Rendimiento > Configuracion >\n"
                      "        Opciones avanzadas > Memoria virtual > Cambiar > quita 'Administrar automaticamente' > Tamano personalizado:\n"
                      "        inicial 40000, maximo 60000 MB (en un disco con sitio libre) > Establecer > Aceptar y REINICIA el PC.\n"
                      "     3) Ejecuta solo esta fase, sin traducir:  python traductor_omnibus.py --dir \"<juego>\" --solo-reinyectar\n"
                      "     (el original no se ha tocado; si dudas, --restaurar lo devuelve a su .bak)")
        finally:
            env = None
            try:
                if nuevo.exists():
                    nuevo.unlink()
            except OSError:
                pass
    _revisar_catalogos(base, args)
    return hechos




# ---------------------------------------------------------------------------- GODOT: paquetes .pck
PCK_MAGIA = b"GDPC"
PCK_CIFRADO = 1         # bit de flags del paquete (directorio cifrado) y de cada archivo (contenido cifrado)
PCK_RELATIVO = 2        # bit de flags (formato 3): los desplazamientos van relativos al inicio de los datos


class PckError(Exception):
    pass


class NoEsGodot(PckError):
    """El .pck no es de Godot (Wwise y otros motores usan la misma extension): se ignora sin avisar."""


class Pck:
    """Paquete .pck de Godot sin cifrar (formato 1 = Godot 3.x, 2 = Godot 4.0-4.3, 3 = Godot 4.4+).

    No se fia de lo que recuerda del formato: al abrirlo comprueba el md5 de los archivos pequenos contra el propio
    paquete, y escribir() se niega si el directorio no se vuelve a codificar igual o si los datos no estan repartidos como
    los reparte Godot. Un .pck raro se queda como esta en vez de salir roto."""

    def __init__(self, ruta: Path):
        try:
            self._abrir(ruta)
        except (struct.error, ValueError, OverflowError, MemoryError) as e:   # cabecera cortada o desplazamientos imposibles
            raise PckError(f"paquete danado o incompleto ({e})") from e

    def _abrir(self, ruta: Path) -> None:
        self.ruta = ruta
        tam_total = ruta.stat().st_size
        with open(ruta, "rb") as f:
            cab = f.read(128)
            if cab[:4] != PCK_MAGIA:
                raise NoEsGodot("no empieza por GDPC")
            self.version = struct.unpack_from("<I", cab, 4)[0]
            if self.version not in (1, 2, 3):
                raise PckError(f"formato de paquete {self.version} desconocido")
            self.motor = struct.unpack_from("<3I", cab, 8)
            pos, self.flags, self.base, dir_ofs = 20, 0, 0, 0
            if self.version >= 2:
                self.flags, self.base = struct.unpack_from("<IQ", cab, pos)
                pos += 12
            if self.version >= 3:
                dir_ofs = struct.unpack_from("<Q", cab, pos)[0]
                pos += 8
            self.tam_cab = pos + 64
            self._cab = cab[:self.tam_cab]
            if self.flags & PCK_CIFRADO:
                raise PckError("el paquete esta cifrado (haria falta la clave; no esta soportado)")
            ini_dir = dir_ofs if self.version >= 3 else self.tam_cab
            self.dir_ofs = dir_ofs
            try:
                f.seek(ini_dir)
                n = struct.unpack("<I", f.read(4))[0]
                if n > 5_000_000:
                    raise PckError("directorio corrupto")
                self.entradas: list[dict] = []
                for _ in range(n):
                    ln = struct.unpack("<I", f.read(4))[0]
                    if ln > 4096:
                        raise PckError("directorio corrupto")
                    nombre = f.read(ln).rstrip(b"\0").decode("utf-8")
                    ofs, tam = struct.unpack("<QQ", f.read(16))
                    md5 = f.read(16)
                    fl = struct.unpack("<I", f.read(4))[0] if self.version >= 2 else 0
                    self.entradas.append({"n": nombre, "raw": ofs, "tam": tam, "md5": md5, "fl": fl})
                fin_dir = f.tell()
                f.seek(ini_dir)
                self._dir_bytes = f.read(fin_dir - ini_dir)
            except (struct.error, UnicodeDecodeError) as e:
                raise PckError(f"directorio ilegible ({e})")
            if any(e["fl"] & PCK_CIFRADO for e in self.entradas):
                raise PckError("el paquete tiene archivos cifrados (no esta soportado)")
            self.rel = self.version == 2 or (self.version == 3 and bool(self.flags & PCK_RELATIVO))
            self._fijar_desplazamientos()
            if any(e["ofs"] + e["tam"] > tam_total for e in self.entradas):
                raise PckError("el directorio apunta fuera del archivo (formato no reconocido)")
            if not self._md5_coincide(f) and self.version >= 2:
                self.rel = not self.rel   # ¿desplazamientos absolutos en lugar de relativos?
                self._fijar_desplazamientos()
            if not self._md5_coincide(f):
                raise PckError("el md5 de los archivos no coincide con el directorio (formato no reconocido)")
        self.indice = {e["n"]: e for e in self.entradas}
        self.prefijo = "res://" if any(e["n"].startswith("res://") for e in self.entradas[:50]) else ""

    def _fijar_desplazamientos(self) -> None:
        for e in self.entradas:
            e["ofs"] = e["raw"] + (self.base if self.rel else 0)

    def _md5_coincide(self, f, maximo: int = 30) -> bool:
        """md5 de los primeros archivos pequenos (los scripts lo son): confirma que los desplazamientos se leen bien."""
        for e in [x for x in self.entradas if 0 < x["tam"] <= 1 << 20 and x["md5"] != bytes(16)][:maximo]:
            f.seek(e["ofs"])
            if hashlib.md5(f.read(e["tam"])).digest() != e["md5"]:
                return False
        return True

    def leer(self, nombre: str) -> bytes:
        e = self.indice[nombre]
        with open(self.ruta, "rb") as f:
            f.seek(e["ofs"])
            return f.read(e["tam"])

    # ---- escritura
    def _dir_tam(self, entradas: list[dict]) -> int:
        return 4 + sum(4 + ((len(e["n"].encode("utf-8")) + 3) & ~3) + 32 + (4 if self.version >= 2 else 0) for e in entradas)

    def _codificar_dir(self, entradas: list[dict], crudos: list[int]) -> bytes:
        out = [struct.pack("<I", len(entradas))]
        for e, o in zip(entradas, crudos):
            b = e["n"].encode("utf-8")
            b += bytes(-len(b) % 4)
            out.append(struct.pack("<I", len(b)) + b + struct.pack("<QQ", o, e["tam"]) + e["md5"])
            if self.version >= 2:
                out.append(struct.pack("<I", e["fl"]))
        return b"".join(out)

    def _reparto(self, tams: list[int], alin: int, tam_dir: int) -> tuple[int, list[int], int, int]:
        """Como reparte Godot los datos: en orden, cada archivo alineado. -> (inicio, desplazamientos, fin, fin alineado)."""
        def al(x: int) -> int:
            return -(-x // alin) * alin
        inicio = self.base if self.version >= 3 else al(self.tam_cab + tam_dir)
        pos, offs, fin = inicio, [], inicio
        for t in tams:
            offs.append(pos)
            fin = pos + t
            pos = al(fin)
        return inicio, offs, fin, al(fin)

    def _alineacion(self) -> tuple[int, bool]:
        """(alineacion, directorio alineado) que reproducen EXACTAMENTE el reparto del paquete original, o PckError."""
        if self.version >= 3 and not (self.flags & PCK_RELATIVO and self.base >= self.tam_cab):
            raise PckError("formato 3 sin desplazamientos relativos (no esta soportado)")
        crudos = [e["raw"] for e in self.entradas]
        if self._cab != self._cabecera(self.base, self.dir_ofs) or self._dir_bytes != self._codificar_dir(self.entradas, crudos):
            raise PckError("el directorio no se vuelve a codificar igual que el original")
        for alin in (32, 16, 8, 4, 64, 1):
            inicio, offs, fin, fin_al = self._reparto([e["tam"] for e in self.entradas], alin, len(self._dir_bytes))
            if offs != [e["ofs"] for e in self.entradas]:
                continue
            if self.version < 3:
                return alin, False
            if self.dir_ofs in (fin_al, fin):
                return alin, self.dir_ofs == fin_al
        # Reparto no estandar (orden u alineacion distintos de los de Godot): Godot lee cada archivo por su desplazamiento
        # del directorio, asi que se recoloca todo en orden con alineacion 32. escribir() ya comprueba despues el resultado.
        return 32, True

    def _cabecera(self, base: int, dir_ofs: int) -> bytes:
        h = PCK_MAGIA + struct.pack("<4I", self.version, *self.motor)
        if self.version >= 2:
            h += struct.pack("<IQ", self.flags, base)
        if self.version >= 3:
            h += struct.pack("<Q", dir_ofs)
        return h + self._cab[len(h):self.tam_cab]   # el resto es la zona reservada, tal cual

    def escribir(self, destino: Path, cambios: dict[str, bytes], quitar: set[str]) -> None:
        """Escribe en `destino` un .pck igual a este con `cambios` {nombre: contenido} (sustituye o anade) y sin `quitar`."""
        alin, dir_alineado = self._alineacion()
        nuevas = [dict(e) for e in self.entradas if e["n"] not in quitar]
        sitio = {e["n"]: i for i, e in enumerate(nuevas)}
        for n, datos in cambios.items():
            e = {"n": n, "fl": 0} if n not in sitio else nuevas[sitio[n]]
            e.update(tam=len(datos), md5=hashlib.md5(datos).digest(), datos=datos)
            if n not in sitio:
                sitio[n] = len(nuevas)
                nuevas.append(e)
        tam_dir = self._dir_tam(nuevas)
        inicio, offs, fin, fin_al = self._reparto([e["tam"] for e in nuevas], alin, tam_dir)
        dir_ofs = fin_al if dir_alineado else fin
        base = inicio if self.version == 2 else self.base
        crudos = [o - base if self.rel else o for o in offs]
        dir_bytes = self._codificar_dir(nuevas, crudos)
        with open(self.ruta, "rb") as src, open(destino, "wb") as dst:
            dst.write(self._cabecera(base, dir_ofs))
            dst.write(dir_bytes if self.version < 3 else bytes(self.base - self.tam_cab))
            for e, o in zip(nuevas, offs):
                dst.write(bytes(o - dst.tell()))      # relleno de alineacion
                if "datos" in e:
                    dst.write(e["datos"])
                    continue
                src.seek(e["ofs"])
                resta = e["tam"]
                while resta:
                    bloque = src.read(min(1 << 22, resta))
                    if not bloque:
                        raise PckError("el paquete original termina antes de lo esperado")
                    dst.write(bloque)
                    resta -= len(bloque)
            if self.version >= 3:
                dst.write(bytes(dir_ofs - dst.tell()))
                dst.write(dir_bytes)
            dst.flush()
            os.fsync(dst.fileno())


# ---------------------------------------------------------------------------- GODOT: extraccion (FASE 1) y reinyeccion (FASE 4)
GODOT_DATOS_EXTS = GODOT_TEXTO_EXTS | {".json", ".txt"}   # lo que se saca directamente del .pck si los scripts no estan compilados


def _localizar_gdre(base: Path, args) -> str | None:
    """Ejecutable de GDRE Tools (Godot RE Tools): --gdre, la variable GDRE_TOOLS o el PATH. El que haya en la carpeta del
    juego NO se usa: un juego descargado podria traer ahi cualquier programa. shutil.which no vale, porque en Windows
    mira antes en la carpeta actual."""
    for c in (getattr(args, "gdre", ""), os.environ.get("GDRE_TOOLS", "")):
        if c and Path(c).is_file():
            return str(Path(c).absolute())
    juego = base.resolve()
    nombres = ("gdre_tools.exe", "gdre_tools.cmd", "gdre_tools.bat") if os.name == "nt" else ("gdre_tools",)
    for d in os.environ.get("PATH", "").split(os.pathsep):
        carpeta = Path(d.strip('"'))
        if not d or not carpeta.is_absolute():
            continue   # vacia o relativa: seria la carpeta actual
        for n in nombres:
            p = carpeta / n
            if p.is_file() and os.access(p, os.X_OK) and juego not in p.resolve().parents:
                return str(p)
    return None


def _recuperar_con_gdre(exe: str, pck: Path, destino: Path) -> str:
    """Recupera el proyecto (scripts descompilados, escenas en texto) con GDRE Tools. Devuelve '' si salio bien o el motivo."""
    ultimo = ""
    for opcion in ("--output", "--output-dir"):   # esta opcion se llama de una forma u otra segun la version de GDRE
        try:
            r = subprocess.run([exe, "--headless", f"--recover={pck}", f"{opcion}={destino}"],
                               capture_output=True, text=True, timeout=3600)
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"no se pudo ejecutar GDRE: {e}"
        if (destino / "project.godot").is_file():
            return ""
        ultimo = (r.stderr or r.stdout).strip()[-400:]
    return ultimo or "GDRE no genero project.godot"


def _extraer_entradas(paq: Pck, destino: Path) -> int:
    """Saca del .pck los archivos de texto sueltos (scripts sin compilar, escenas, json/txt). No hace falta GDRE."""
    n = 0
    raiz = destino.resolve()
    for e in paq.entradas:
        rel = e["n"][len(paq.prefijo):] if paq.prefijo and e["n"].startswith(paq.prefijo) else e["n"]
        if Path(rel).suffix.lower() not in GODOT_DATOS_EXTS:
            continue
        ruta = (destino / rel).resolve()
        if raiz not in ruta.parents:
            continue   # ruta peligrosa (../)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(paq.leer(e["n"]))
        n += 1
    return n


def extraer_godot(base: Path, args, dry: bool) -> int:
    """FASE 1 (Godot): <juego>.pck -> <juego>.pck_godot/ (proyecto con scripts y escenas en texto). Con los scripts
    compilados (.gdc) hace falta GDRE Tools para descompilarlos; con scripts en texto se saca todo sin nada mas.
    manifiesto.json marca la extraccion como completa (si falta, una extraccion anterior se corto y se repite)."""
    hechos = 0
    for pck in iter_files(base, {".pck"}):
        if any(x.endswith(SUFIJO_GODOT) for x in pck.relative_to(base).parts[:-1]):
            continue   # un .pck dentro de un proyecto ya recuperado
        dest = pck.with_name(pck.name + SUFIJO_GODOT)
        if (dest / "manifiesto.json").exists():
            continue
        try:
            paq = Pck(pck)
        except NoEsGodot:
            continue
        except (PckError, OSError) as e:
            OMITIDOS.add(str(pck))
            print(f"  [godot] {pck.name}: {e}")
            continue
        nombres = {e["n"] for e in paq.entradas}
        compilado = any(n.endswith((".gdc", ".gde", ".gd.remap")) for n in nombres)
        print(f"  [godot] {pck.name} (formato {paq.version}, Godot {'.'.join(map(str, paq.motor))}) -> {dest.name}/ "
              + ("(scripts compilados: se descompilan con GDRE Tools)" if compilado else "(scripts en texto)"))
        if dry:
            continue
        exe = _localizar_gdre(base, args) if compilado else None
        if compilado and not exe:
            print("     Los scripts estan compilados (.gdc) y hace falta GDRE Tools para descompilarlos:\n"
                  "     descargalo de https://github.com/GDRETools/gdsdecomp/releases y pasa su ruta con --gdre \"...\\gdre_tools.exe\"\n"
                  "     (o ponlo en el PATH). Por seguridad no se usa el que haya en la carpeta del juego.")
            continue
        if dest.exists():
            _quitar_arbol(dest)   # sin manifiesto: restos de una extraccion cortada
        try:
            if compilado:
                motivo = _recuperar_con_gdre(exe, pck, dest)
                if motivo:
                    print(f"     GDRE Tools no pudo recuperar el proyecto: {motivo}")
                    _quitar_arbol(dest)
                    continue
                via = "gdre"
            else:
                dest.mkdir(parents=True, exist_ok=True)
                if not _extraer_entradas(paq, dest):
                    print("     el paquete no trae scripts, escenas ni json/txt sueltos: no hay nada que traducir")
                    _quitar_arbol(dest)
                    continue
                via = "directo"
            man = {"asset": str(pck), "tam_origen": pck.stat().st_size, "via": via, "inyectado": {}}
            escritura_atomica(dest / "manifiesto.json", json.dumps(man, ensure_ascii=False, indent=1).encode("utf-8"))
            hechos += 1
        except Exception as e:
            print(f"     no se pudo extraer: {type(e).__name__}: {e}")
            _quitar_arbol(dest)
    return hechos


def reinyectar_godot(base: Path, args) -> int:
    """FASE 4 (Godot): mete en el .pck los archivos del proyecto recuperado que ya estan traducidos (los que tienen .bak).
    Un script o escena que el juego cargaba compilado (.gdc / .scn) pasa a cargarse en texto: se anade el archivo y se
    quita su .remap. Seguridad: guarda <juego>.pck.bak, escribe un .pck NUEVO, lo VUELVE A ABRIR y comprueba su contenido
    antes de sustituir el original (si algo no cuadra el juego no se toca) y apunta el cambio en .omnibus_cambios.json
    para --restaurar y --actualizar."""
    forzar = bool(getattr(args, "reaplicar", False))
    hechos = 0
    for mp in sorted(base.rglob("manifiesto.json")):
        if not mp.parent.name.endswith(SUFIJO_GODOT):
            continue
        try:
            man = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            continue
        proyecto = mp.parent
        junto = proyecto.with_name(proyecto.name[:-len(SUFIJO_GODOT)])   # el .pck que esta al lado de <juego>.pck_godot/ (el juego puede haberse copiado o movido de carpeta)
        pck = junto
        man["asset"] = str(junto)
        previos = man.setdefault("inyectado", {})
        pendientes: dict[str, Path] = {}
        for bak in iter_files(proyecto, {".bak"}):
            f = bak.with_suffix("")
            rel = f.relative_to(proyecto).as_posix()
            if f.is_file() and (forzar or previos.get(rel) != sha1_archivo(f)):
                pendientes[rel] = f
        if not pck.is_file():
            print(f"  [godot] no encuentro el paquete {pck} (el manifiesto apunta a una ruta que ya no existe)")
            continue
        if not pendientes:
            continue
        print(f"  [godot] reinyectando {len(pendientes)} archivos en {pck.name}")
        nuevo = pck.with_name(pck.name + ".omnibus_nuevo")
        try:
            paq = Pck(pck)
            cambios: dict[str, bytes] = {}
            quitar: set[str] = set()
            omitidos: list[str] = []
            texturas = man.get("texturas") or {}   # imagenes: su nombre dentro del paquete no es el de la carpeta
            for rel, f in pendientes.items():
                nombre = texturas.get(rel) or paq.prefijo + rel
                if nombre not in paq.indice:
                    compilado = nombre + ".remap" in paq.indice or (
                        f.suffix.lower() == ".gd" and any(nombre[:-3] + s in paq.indice for s in (".gdc", ".gde")))
                    if not (compilado and f.suffix.lower() in GODOT_TEXTO_EXTS):
                        omitidos.append(rel)   # p. ej. un .po: el juego lo trae compilado (.translation) y no se puede rehacer
                        continue
                    quitar.add(nombre + ".remap")
                cambios[nombre] = f.read_bytes()
            quitar &= set(paq.indice)
            if omitidos:
                print(f"     {len(omitidos)} archivos traducidos NO se meten en el paquete (no estan en el .pck como archivo suelto): "
                      + ", ".join(omitidos[:5]) + (" ..." if len(omitidos) > 5 else ""))
            if not cambios:
                continue
            paq.escribir(nuevo, cambios, quitar)
            rev = Pck(nuevo)
            esperado = (set(paq.indice) - quitar) | set(cambios)
            if set(rev.indice) != esperado:
                raise PckError("la lista de archivos del paquete nuevo no es la esperada")
            for n, datos in cambios.items():
                if rev.leer(n) != datos:
                    raise PckError(f"{n}: el contenido del paquete nuevo no coincide al releerlo")
            bak = pck.with_name(pck.name + ".bak")
            if not bak.exists():
                _copiar_archivo(pck, bak)
            tam_antes = pck.stat().st_size
            _reemplazar_archivo(nuevo, pck)
            registrar_cambio(base, pck, bak, {"archivos": len(cambios)}, tam_antes, pck.stat().st_size, sha1_archivo(pck))
            previos.update({rel: sha1_archivo(f) for rel, f in pendientes.items()
                            if (texturas.get(rel) or paq.prefijo + rel) in cambios})
            escritura_atomica(mp, json.dumps(man, ensure_ascii=False, indent=1).encode("utf-8"))
            hechos += 1
            print(f"     hecho: {len(cambios)} archivos dentro del paquete (original en {bak.name}; --restaurar lo devuelve)")
        except Exception as e:
            print(f"     fallo al reinyectar: {type(e).__name__}: {e}\n     (el .pck original no se ha tocado)")
            _log_reinyeccion(base, f"{pck}: {type(e).__name__}: {e}\n{traceback.format_exc()}")
        finally:
            try:
                if nuevo.exists():
                    nuevo.unlink()
            except OSError:
                pass
    return hechos


# ---------------------------------------------------------------------------- version del juego
def leer_versiones(ruta: Path) -> list[tuple[str, str]]:
    """[(fecha, version)] en orden; la ultima es la actual."""
    try:
        lineas = ruta.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return []
    res = []
    for ln in lineas:
        ln = ln.strip()
        if ln and not ln.startswith("#") and len(ln.split(None, 1)) == 2:
            fecha, ver = ln.split(None, 1)
            res.append((fecha, ver.strip()))
    return res


def version_pedida(base: Path, args) -> tuple[str, str]:
    """(version, de donde sale): --version, o la que lleve el nombre de la carpeta del juego."""
    if (getattr(args, "version_juego", "") or "").strip():
        return args.version_juego.strip(), "--version"
    ver = separar_version(base.resolve().name)[1]
    return ver, "nombre de la carpeta" if ver else ""


def comprobar_version(base: Path, args, mem: Memoria) -> str:
    """Compara la version del juego con la anotada. Si ha cambiado y quedan restos de la version anterior, activa
    --actualizar. Devuelve la version a anotar ('' si no hay ninguna); anotar_version() la guarda cuando la limpieza ya ha ido bien."""
    hist = leer_versiones(mem.informes / VERSION_TXT)
    guardada = hist[-1][1] if hist else ""
    ver, origen = version_pedida(base, args)
    if not ver:
        if guardada:
            print(f"Version del juego anotada: {guardada} (si has actualizado el juego, indica la nueva con --version X)")
        return ""
    if not guardada:
        print(f"Version del juego: {ver} ({origen}; es la primera vez que se anota)")
    elif ver == guardada:
        print(f"Version del juego: {ver} (la misma que la anotada)")
    else:
        print(f"Version del juego: {guardada} -> {ver} ({origen})")
        if not args.actualizar and not getattr(args, "solo_descompilar", False) \
                and any(d.is_dir() for d in base.rglob("*" + SUFIJO_UNITY)):
            args.actualizar = True
            print("  La version ha cambiado y hay extracciones de la version anterior: se activa --actualizar "
                  "(solo limpia los paquetes que han cambiado).")
    return ver


def anotar_version(mem: Memoria, ver: str, dry: bool) -> None:
    if not ver or dry:
        return
    ruta = mem.informes / VERSION_TXT
    hist = leer_versiones(ruta)
    if hist and hist[-1][1] == ver:
        return
    hist.append((time.strftime("%Y-%m-%d"), ver))
    texto = VERSION_CAB + "\n" + "\n".join(f"{f}  {v}" for f, v in hist) + "\n"
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        escritura_atomica(ruta, texto.encode("utf-8"))
    except OSError as e:
        print(f"  No se pudo anotar la version en {ruta}: {e}")


# ---------------------------------------------------------------------------- juego actualizado a una version nueva
def _quitar_arbol(d: Path) -> None:
    def _rw(func, path, _exc):  # en Windows un archivo de solo lectura no se deja borrar
        try:
            os.chmod(path, stat.S_IWRITE)
            func(path)
        except OSError:
            pass
    try:
        shutil.rmtree(d, onexc=_rw)
    except TypeError:  # Python < 3.12
        shutil.rmtree(d, onerror=_rw)


def estado_paquete(a: Path, bak: Path, rec: dict | None, man: dict) -> str:
    """Que ha pasado con un paquete Unity desde que se extrajo su texto:
    'ausente' (ya no existe), 'traducido' (sigue con nuestra traduccion puesta), 'intacto' (no ha cambiado desde que se
    extrajo), 'original' (devuelto a su .bak con --restaurar), 'nuevo' (otra version del juego) o 'desconocido'."""
    if not a.is_file():
        return "ausente"
    tam = a.stat().st_size

    def igual_a_bak() -> bool:
        return bak.is_file() and bak.stat().st_size == tam and sha1_archivo(a) == sha1_archivo(bak)

    if rec:
        if tam == rec.get("tam_despues"):
            sh = rec.get("sha1_despues")
            return "traducido" if not sh or sha1_archivo(a) == sh else "nuevo"
        return "original" if igual_a_bak() else "nuevo"
    if igual_a_bak():
        return "original"
    origen = man.get("tam_origen")
    if origen is None:
        return "desconocido"
    return "intacto" if tam == origen else "nuevo"


def actualizar_juego(base: Path, args, ctx: Ctx, dry: bool) -> int:
    """--actualizar: tras actualizar el juego, quita lo que quedo de la version vieja para que la FASE 1 vuelva a extraer
    y la FASE 4 vuelva a reinyectar. Por cada carpeta <paquete>_omnibus mira el paquete: si sigue con nuestra traduccion
    o no ha cambiado, no se toca; si es otra version, esta devuelto a su original o ya no existe, se borra la carpeta
    <paquete>_omnibus y el <paquete>.bak viejo. Antes recoge tus correcciones a mano para no perderlas. Lo ya traducido
    vive en la cache (texto original -> traduccion), asi que despues solo se pide al modelo lo nuevo o cambiado."""
    carpetas = sorted(p for suf in (SUFIJO_UNITY, SUFIJO_GODOT) for p in base.rglob("*" + suf) if p.is_dir())
    if not carpetas:
        print("  No hay carpetas *_omnibus ni *_godot: no queda nada de una version anterior que limpiar.")
        return 0
    if not dry:
        aprender_correcciones(base, ctx, dry)  # tus retoques a mano dentro de las _omnibus pasan a correcciones.json
    cambios = _leer_cambios(base)
    por_ruta = {os.path.normcase(str(c["asset"])): c for c in cambios["cambios"] if c.get("asset")}
    por_nombre: dict[str, list] = {}
    for c in cambios["cambios"]:
        if c.get("asset"):
            por_nombre.setdefault(Path(c["asset"]).name, []).append(c)
    frases = {"ausente": "ya no existe en esta version", "original": "esta devuelto a su original",
              "nuevo": "es otra version del juego"}
    limpias: list[str] = []
    quitar_rec: list[dict] = []
    for d in carpetas:
        a = d.with_name(d.name[: -len(SUFIJO_GODOT if d.name.endswith(SUFIJO_GODOT) else SUFIJO_UNITY)])
        bak = a.with_name(a.name + ".bak")
        try:
            man = json.loads((d / "manifiesto.json").read_text(encoding="utf-8"))
            man = man if isinstance(man, dict) else {}
        except Exception:
            man = {}
        rec = por_ruta.get(os.path.normcase(str(a)))
        if rec is None and len(por_nombre.get(a.name, [])) == 1:
            rec = por_nombre[a.name][0]
        est = estado_paquete(a, bak, rec, man)
        if est == "traducido":
            print(f"  {a.name}: sigue con la traduccion puesta (no se actualizo): no se toca")
            continue
        if est == "intacto":
            print(f"  {a.name}: no ha cambiado desde que se extrajo: no se toca")
            continue
        if est == "desconocido":
            print(f"  {a.name}: extraccion antigua sin datos para saber si cambio: no se toca.\n"
                  f"     Si el juego se actualizo y este paquete cambio, borra a mano la carpeta {d.name} y {bak.name}.")
            continue
        borra_bak = bak.is_file() and est != "ausente"  # sin paquete, el .bak podria ser la unica copia: se deja
        print(f"  {a.name}: {frases[est]} -> {'se borraria' if dry else 'borrando'} {d.name}"
              + (f" y {bak.name}" if borra_bak else ""))
        if dry:
            continue
        _quitar_arbol(d)
        if d.exists():
            print(f"     no se pudo borrar {d} del todo (cierra el juego y vuelve a probar)")
            continue
        for extra in ([bak] if borra_bak else []) + [a.with_name(a.name + ".omnibus_nuevo")]:
            try:
                extra.unlink()
            except FileNotFoundError:
                pass
            except OSError as e:
                print(f"     no se pudo borrar {extra.name}: {e}")
        if rec is not None:
            quitar_rec.append(rec)
        limpias.append(d.relative_to(base).as_posix())
    if dry:
        print("  (dry-run: no se ha borrado nada)")
        return 0
    if quitar_rec:
        cambios["cambios"] = [c for c in cambios["cambios"] if not any(c is r for r in quitar_rec)]
        escritura_atomica(base / CAMBIOS_JSON, json.dumps(cambios, ensure_ascii=False, indent=1).encode("utf-8"))
    for k in [k for k in ctx.mem.reg if any(k == r or k.startswith(r + "/") for r in limpias)]:
        ctx.mem.reg.pop(k, None)  # esos archivos ya no existen: se vuelven a extraer de cero
    if limpias:
        print(f"  {len(limpias)} paquetes limpiados. Ahora se vuelven a extraer, se reaplica lo ya traducido y solo se "
              "traduce lo nuevo o cambiado.")
    else:
        print("  Nada que limpiar: ningun paquete ha cambiado.")
    return len(limpias)


# ---------------------------------------------------------------------------- restaurar el juego a como estaba
def listar_modificados(base: Path, horas: float = 72, maximo: int = 40) -> list[tuple[float, int, Path]]:
    """Archivos del juego tocados en las ultimas horas (para encontrar que cambio aunque no haya .bak)."""
    limite = time.time() - horas * 3600
    res = []
    for dp, dn, fn in os.walk(base):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f.endswith((".log", ".tmp")) or f.startswith(".omnibus") or f in (CACHE_NAME, LOG_NAME):
                continue
            p = Path(dp) / f
            try:
                st = p.stat()
            except OSError:
                continue
            if st.st_mtime >= limite:
                res.append((st.st_mtime, st.st_size, p))
    res.sort(reverse=True)
    return res[:maximo]


def _pares_renpy(base: Path) -> dict[Path, Path]:
    """{archivo: copia} de los .rpyc apartados y sus .rpy. Nunca el compilado solo: el .rpy seguiria traducido."""
    pares: dict[Path, Path] = {}
    for bak in iter_files(base, {".bak"}):
        rpyc = bak.with_suffix("")
        if rpyc.suffix.lower() != ".rpyc":
            continue
        rpy = rpyc.with_suffix(".rpy")
        copia = ultima_copia(rpy)
        if copia.is_file() and copia.suffix != ".bak":
            pares[rpy] = copia   # el compilado apartado es de otra version: Ren'Py vuelve a compilar al ver el .rpy cambiado
            continue
        if not copia.is_file():
            print(f"  {rpyc.name}: no hay {copia.name}, no se restaura (la copia {bak.name} se conserva)")
            continue
        pares[rpy], pares[rpyc] = copia, bak
    bytecode = base / "game" / "cache" / "bytecode.rpyb"
    copia = bytecode.with_name(bytecode.name + ".bak")
    if pares and copia.is_file():
        pares[bytecode] = copia
    return pares


def restaurar_originales(base: Path, que: str = "unity", solo: set | None = None, dry: bool = False) -> int:
    """--restaurar: devuelve cada paquete Unity y .pck de Godot (y con 'todo' tambien las imagenes y el texto) a su copia .bak.
    'texto' = solo los archivos de texto. 'texto' y 'todo' recuperan ademas los .rpyc apartados, cada uno junto con su .rpy
    original, y bytecode.rpyb. Lo que habia en cada archivo de texto queda en <nombre>.antes_de_restaurar, por si llevaba
    correcciones a mano. Los textos sacados de paquetes (_omnibus, _godot) no se tocan: no son archivos del juego.
    'solo' = nombres de archivo (en minusculas) a restaurar; None = todos."""
    pares: dict[Path, Path] = {}
    if que != "texto":
        for c in _leer_cambios(base)["cambios"]:
            if c.get("bak"):
                pares[Path(c["asset"])] = Path(c["bak"])
    exts = {"unity": set(PAQUETES_EXTS), "texto": set(), "todo": set(PAQUETES_EXTS) | IMG_EXTS | IMG_CIFRADAS}[que]
    textos: set[Path] = set()
    for bak in iter_files(base, {".bak"}):
        dst = bak.with_suffix("")
        if dst.suffix.lower() in (".json", ".bin") and es_catalogo(dst, bak.read_bytes()):
            if que == "texto":
                continue   # va con los paquetes: con su CRC original, los traducidos no cargarian
            copia = ultima_copia(dst)
            if dst.is_file() and not _mismo_catalogo(copia.read_bytes(), dst.read_bytes()):
                print(f"  {dst.name}: es de otra version del juego que su copia; no se toca")
                continue
            pares[dst] = copia
        elif dst.suffix.lower() in exts or (que != "texto" and es_paquete_unity(dst)):
            pares.setdefault(dst, bak)
        elif (que != "unity" and (dst.suffix.lower() in EXTS_TEXTO or dst.name.lower() == "autotranslatorconfig.ini")
              and not es_archivo_propio(dst, base)
              and not any(x.endswith((SUFIJO_UNITY, SUFIJO_GODOT)) for x in dst.relative_to(base).parts[:-1])):
            pares[dst] = ultima_copia(dst)
            textos.add(dst)
    if solo is not None:
        pares = {d: b for d, b in pares.items() if d.name.lower() in solo}
    elif que in ("texto", "todo"):
        pares.update(_pares_renpy(base))
    n, fallidos = 0, []
    for dst, bak in sorted(pares.items()):
        if not bak.exists():
            print(f"  {dst.name}: la copia {bak} ya no existe")
            fallidos.append(dst)
            continue
        if dst.exists() and dst.stat().st_size == bak.stat().st_size:
            try:
                if sha1_archivo(dst) == sha1_archivo(bak):
                    continue  # ya esta como el original
            except OSError:
                pass
        print(f"  {'se restauraria' if dry else 'restaurando'} {dst}  <-  {bak.name}")
        if not dry:
            try:
                if dst in textos and dst.is_file():
                    _copiar_archivo(dst, dst.with_name(dst.name + ".antes_de_restaurar"))
                _copiar_archivo(bak, dst)
                n += 1
            except Exception as e:
                print(f"     no se pudo: {e}")
                fallidos.append(dst)
    if not pares and que != "unity":
        print("  No hay ninguna copia .bak " + ("de archivos de texto " if que == "texto" else "") + "en esta carpeta: no hay nada "
              "que restaurar.")
    elif not pares:
        print("  No hay ninguna copia .bak de paquetes Unity / Godot ni registro de cambios en esta carpeta.")
        print("  Eso significa que este programa NUNCA llego a sustituir un paquete Unity (la FASE 4 guarda la copia antes de")
        print("  sustituir). Los archivos de texto se devuelven con --restaurar texto (o todo).")
        print("  Si el juego no arranca, el culpable es otro archivo; estos son los modificados hace poco:")
        for mt, tam, p in listar_modificados(base):
            print(f"    {time.strftime('%d/%m %H:%M', time.localtime(mt))}  {tam / 1048576:9.1f} MB  {p}")
    else:
        print(f"  {n} archivos restaurados." if not dry else "  (dry-run: no se ha tocado nada)")
    if fallidos and not dry:
        OMITIDOS.update(map(str, fallidos))
        print(f"  {len(fallidos)} archivos NO se han podido restaurar: {', '.join(d.name for d in fallidos[:5])}"
              + (" ..." if len(fallidos) > 5 else "") + " (el motivo esta arriba).")
    return n


# ============================================================================ VIGILANCIA / DIAGNOSTICO DE JUEGOS UNITY
def es_unity(base: Path) -> bool:
    return ((base / "UnityPlayer.dll").exists() or base.name.endswith("_Data")
            or any(base.glob("*_Data/globalgamemanagers")) or any(base.glob("*_Data/app.info")))


def datos_app_unity(base: Path) -> tuple[Path | None, str, str]:
    """(carpeta *_Data, empresa, producto). Unity guarda los dos nombres en _Data/app.info (lineas 1 y 2)."""
    cands = [base] if base.name.endswith("_Data") else sorted(base.glob("*_Data"))
    for d in cands:
        try:
            ls = (d / "app.info").read_text(encoding="utf-8", errors="replace").splitlines()
            return d, ls[0].strip(), ls[1].strip()
        except (OSError, IndexError):
            return d, "", ""
    return None, "", ""


def logs_unity(base: Path) -> list[Path]:
    """Player.log del juego (el log real de Unity), el de la sesion anterior y output_log.txt de versiones viejas."""
    d, emp, prod = datos_app_unity(base)
    res: list[Path] = []
    if emp and prod:
        if os.name == "nt":
            raiz = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "AppData" / "LocalLow" / emp / prod
        elif sys.platform == "darwin":
            raiz = Path.home() / "Library" / "Logs" / emp / prod
        else:
            raiz = Path.home() / ".config" / "unity3d" / emp / prod
        res += [raiz / "Player.log", raiz / "Player-prev.log"]
    if d:
        res.append(d / "output_log.txt")
    res.append(base / "Player.log")
    return [p for p in res if p.exists()]


# (categoria, patron, explicacion)
UNITY_PATRONES = [
    ("memoria", re.compile(r"out of memory|OutOfMemory|Could not allocate memory|Failed to allocate|Allocation of \d+ bytes", re.I),
     "se quedo sin memoria: una textura o paquete mucho mas grande de lo normal"),
    ("textura", re.compile(r"Unsupported texture format|Texture2D.*(?:invalid|fail|corrupt)|texture.*(?:size|data).*(?:mismatch|invalid)|"
                           r"Cannot create texture|CreateTexture", re.I),
     "una textura reinyectada no es valida (formato/tamano)"),
    ("paquete", re.compile(r"Unable to (?:open|read) archive|Failed to read|Cannot read beyond|CRC|AssetBundle.{0,40}(?:fail|unable|invalid|corrupt)|"
                           r"Failed to load|Could not (?:open|load|find) file|serialized ?file|Unable to load", re.I),
     "un paquete/archivo no se puede leer: probablemente el que se modifico"),
    ("script", re.compile(r"NullReferenceException|KeyNotFoundException|ArgumentOutOfRange|IndexOutOfRange|InvalidCast|"
                          r"MissingReference|MissingComponent|The referenced script|Unhandled Exception", re.I),
     "error de codigo del juego (a veces por un texto cambiado que el juego usaba como clave)"),
    ("shader", re.compile(r"shader.{0,60}(?:not supported|error|fail)|Failed to create|GfxDevice", re.I),
     "problema grafico (no suele tener que ver con la traduccion)"),
    ("generico", re.compile(r"\b(?:error|exception|fatal|assert(?:ion)?)\b", re.I), "error en general"),
]
_FICHERO_RE = re.compile(r"([\w\-.]+\.(?:assets|bundle|unity3d|ress|resource|json|txt|png|jpg)|level\d+|sharedassets\d+(?:\.assets)?|"
                         r"globalgamemanagers(?:\.assets)?)", re.I)
_CARGANDO_RE = re.compile(r"Loading (?:scene|level)|LoadScene|Load(?:ing)? (?:level|scene)|Initialize engine|Begin MonoManager|"
                          r"Loading assetbundle|Mono path|Initialize mono", re.I)


def _leer_cola(p: Path, max_bytes: int = 400_000) -> list[str]:
    try:
        with p.open("rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - max_bytes))
            return f.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return []


def archivos_cambiados(base: Path) -> set[str]:
    """Nombres (minusculas) de los paquetes/imagenes que este programa ha modificado."""
    nombres = {Path(c["asset"]).name.lower() for c in _leer_cambios(base)["cambios"] if c.get("asset")}
    for bak in iter_files(base, {".bak"}):
        nombres.add(bak.with_suffix("").name.lower())
    return nombres


def analizar_log_unity(base: Path, log: Path | None = None, ultimas: int = 600) -> dict:
    """Lee el final del Player.log y saca: lo ultimo que cargaba, errores por categoria y archivos mencionados."""
    if log is None:
        ls = logs_unity(base)
        log = max(ls, key=lambda p: p.stat().st_mtime) if ls else None
    r = {"log": log, "lineas": [], "hallazgos": {}, "ficheros": [], "cargando": "", "tam": 0}
    if log is None:
        return r
    lineas = _leer_cola(log)[-ultimas:]
    r["lineas"] = lineas
    try:
        r["tam"] = log.stat().st_size
    except OSError:
        pass
    vistos: list[str] = []
    for i, l in enumerate(lineas):
        for cat, rx, _ in UNITY_PATRONES:
            if rx.search(l):
                lst = r["hallazgos"].setdefault(cat, [])
                if len(lst) < 4 and l.strip() not in lst:
                    lst.append(l.strip()[:220])
                break
        if _CARGANDO_RE.search(l):
            r["cargando"] = l.strip()[:200]
        for m in _FICHERO_RE.findall(l):
            m = m.strip()
            if m.lower() not in (x.lower() for x in vistos):
                vistos.append(m)
    r["ficheros"] = vistos[-25:]
    return r


def _implicados(base: Path, ficheros: list[str]) -> set[str]:
    """Archivos mencionados en el log que este programa modifico."""
    mios = archivos_cambiados(base)
    res = set()
    for f in ficheros:
        fl = Path(f.replace("\\", "/")).name.lower()
        for m in mios:
            if fl == m or fl.startswith(m) or m.startswith(fl):
                res.add(m)
    return res


def imprimir_analisis_log(base: Path, a: dict) -> set[str]:
    """Muestra lo que dice el Player.log. Devuelve los archivos modificados por este programa que aparecen implicados."""
    if a["log"] is None:
        print("  No encuentro el Player.log del juego (se crea al abrirlo una vez).")
        d, emp, prod = datos_app_unity(base)
        if emp and prod:
            print(f"  Deberia estar en: %USERPROFILE%\\AppData\\LocalLow\\{emp}\\{prod}\\Player.log")
        return set()
    print(f"  Log: {a['log']}  ({time.strftime('%d/%m %H:%M:%S', time.localtime(a['log'].stat().st_mtime))}, "
          f"{a['tam'] / 1024:.0f} KB)")
    if a["cargando"]:
        print(f"  Lo ultimo que estaba cargando: {a['cargando']}")
    if a["lineas"]:
        print("  Ultimas lineas del log:")
        for l in [x for x in a["lineas"] if x.strip()][-8:]:
            print(f"     | {l[:160]}")
    expl = {c: e for c, _, e in UNITY_PATRONES}
    orden = [c for c, _, _ in UNITY_PATRONES]
    for cat in orden:
        if cat in a["hallazgos"]:
            print(f"  [{cat}] {expl[cat]}")
            for l in a["hallazgos"][cat][:3]:
                print(f"     - {l}")
    imp = _implicados(base, a["ficheros"])
    if imp:
        print(f"  Archivos que el programa modifico y el log menciona: {', '.join(sorted(imp))}")
    return imp


def diagnostico_unity(base: Path, args) -> None:
    """--diagnosticar en un juego Unity: no traduce nada, solo explica por que el juego no arranca."""
    print("=== Diagnostico del juego Unity ===")
    a = analizar_log_unity(base)
    imp = imprimir_analisis_log(base, a)
    cambios = _leer_cambios(base)["cambios"]
    baks = [b for b in iter_files(base, {".bak"}) if es_paquete_unity(b.with_suffix("")) or b.with_suffix("").suffix.lower() in IMG_EXTS | IMG_CIFRADAS]
    print()
    if cambios:
        print("  Paquetes que este programa sustituyo:")
        for c in cambios:
            print(f"     {c['fecha']}  {c['asset']}  ({c.get('tam_antes', 0) >> 20} MB -> {c.get('tam_despues', 0) >> 20} MB; "
                  f"copia: {c.get('bak') or 'sin copia'})")
    else:
        print("  Este programa NO ha sustituido ningun paquete Unity (no hay .omnibus_cambios.json).")
    if baks:
        print(f"  Copias .bak encontradas ({len(baks)}):")
        for b in baks[:15]:
            print(f"     {b}")
    mod = listar_modificados(base, 72, 25)
    if mod:
        print("  Archivos de la carpeta del juego modificados en las ultimas 72 h:")
        for mt, tam, p in mod:
            print(f"     {time.strftime('%d/%m %H:%M', time.localtime(mt))}  {tam / 1048576:9.1f} MB  {p}")
    print()
    if imp or cambios or baks:
        print("  Para devolver el juego a como estaba: python traductor_omnibus.py --dir \"<juego>\" --restaurar")
    print("  Para vigilar el juego mientras arranca (detecta cuelgues): python traductor_omnibus.py --dir \"<juego>\" --vigilar")


# ---------------------------------------------------------------------------- vigilancia del proceso
from collections import deque as _deque

# Tipos de aviso. Los "fuertes" tienen una prueba clara (el sistema dice que no responde, la imagen no se mueve aunque
# pulses, el log repite el mismo error...): solo con ellos actua --auto-restaurar. SIN_ACTIVIDAD es una sospecha.
_FUERTES = {"NO_RESPONDE", "CONGELADO", "BUCLE_LOG", "CARGA_ATASCADA"}
_TITULOS = {
    "NO_RESPONDE": "LA VENTANA DEL JUEGO NO RESPONDE",
    "CONGELADO": "EL JUEGO SE HA CONGELADO EN UNA PANTALLA",
    "BUCLE_LOG": "EL JUEGO REPITE UN ERROR SIN PARAR",
    "CARGA_ATASCADA": "EL JUEGO SE HA ATASCADO CARGANDO",
    "SIN_ACTIVIDAD": "EL JUEGO NO AVANZA",
}
_REPETIR_AVISO = 300  # s: si sigue igual, se recuerda cada 5 minutos con UNA linea (no se repite el informe entero)
_CARGA_REAL_RE = re.compile(r"Loading (?:scene|level|assetbundle)|LoadScene|Load(?:ing)? (?:level|scene)", re.I)


def procesos_del_juego(psutil, base: Path, nombre: str = "") -> list:
    """Procesos del juego: los que corren desde la carpeta o, con --proceso, los que se llaman asi."""
    prefijos = {os.path.normcase(str(base)) + os.sep}
    try:
        prefijos.add(os.path.normcase(str(base.resolve())) + os.sep)
    except OSError:
        pass
    prefijos_t = tuple(prefijos)
    nombre = nombre.strip().lower()
    if nombre and os.name == "nt" and not nombre.endswith(".exe"):
        nombre += ".exe"
    res = []
    for p in psutil.process_iter(["pid", "name", "exe"]):
        try:
            if nombre:
                if (p.info.get("name") or "").lower() == nombre:
                    res.append(p)
                continue
            exe = p.info.get("exe") or ""
            e = os.path.normcase(exe)
            if exe and e.startswith(prefijos_t) and "crashhandler" not in e.lower() and "unitycrash" not in e.lower():
                res.append(p)
        except (psutil.Error, OSError):
            continue
    return res


class _Sensores:
    """Lo que se mide FUERA del juego. Esta clase base no mide nada (Linux/macOS): esas comprobaciones se omiten."""
    pantalla_posible = False

    def ventanas(self, pids: set) -> list:
        return []

    def responde(self, hwnd) -> bool | None:
        return None

    def primer_plano(self, pids: set) -> bool | None:
        return None

    def captura(self, hwnd) -> bytes | None:
        return None

    def acciones(self) -> int | None:
        return None


class _SensoresWin(_Sensores):
    """Windows: ¿responde la ventana?, ¿se mueve la imagen?, ¿esta pulsando el usuario? Solo lee; no toca el juego.
    La imagen se reduce a 64x36 en gris y se compara en memoria: no se guarda ninguna captura."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        u = self.u = ctypes.WinDLL("user32", use_last_error=True)
        H = wintypes.HWND
        u.SendMessageTimeoutW.argtypes = [H, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM, wintypes.UINT,
                                          wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
        u.SendMessageTimeoutW.restype = ctypes.c_ssize_t
        for nombre, args in (("IsWindowVisible", [H]), ("IsIconic", [H]), ("IsHungAppWindow", [H]),
                             ("GetWindowRect", [H, ctypes.c_void_p]), ("GetClientRect", [H, ctypes.c_void_p]),
                             ("ClientToScreen", [H, ctypes.c_void_p]),
                             ("GetWindowThreadProcessId", [H, ctypes.c_void_p])):
            getattr(u, nombre).argtypes = args
        u.GetAsyncKeyState.argtypes = [ctypes.c_int]
        u.GetAsyncKeyState.restype = ctypes.c_short
        try:
            u.SetProcessDPIAware()  # sin esto, con escalado de pantalla las coordenadas de la ventana no coinciden
        except Exception:
            pass
        try:
            from PIL import ImageGrab
            self.ImageGrab = ImageGrab
            self.pantalla_posible = True
        except Exception:
            self.pantalla_posible = False
        self.acciones()  # vacia las pulsaciones anteriores

    def _pid(self, hwnd) -> int:
        pid = self.wt.DWORD()
        self.u.GetWindowThreadProcessId(hwnd, self.ct.byref(pid))
        return pid.value

    def ventanas(self, pids: set) -> list:
        """Ventanas visibles y grandes de los procesos del juego, la mayor primero."""
        ct, wt, u = self.ct, self.wt, self.u
        res: list = []

        def cb(hwnd, _lp):
            try:
                if self._pid(hwnd) in pids and u.IsWindowVisible(hwnd):
                    r = wt.RECT()
                    u.GetWindowRect(hwnd, ct.byref(r))
                    area = (r.right - r.left) * (r.bottom - r.top)
                    if area >= 100 * 100:
                        res.append((area, hwnd))
            except Exception:
                pass
            return True
        u.EnumWindows(ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(cb), 0)
        return [h for _, h in sorted(res, key=lambda x: -x[0])]

    def responde(self, hwnd) -> bool | None:
        """Le manda un mensaje vacio a la ventana: si el juego esta vivo lo atiende al momento; si esta colgado no."""
        try:
            if self.u.IsHungAppWindow(hwnd):
                return False
            r = self.ct.c_size_t(0)
            ok = self.u.SendMessageTimeoutW(hwnd, 0, 0, 0, 0x0001 | 0x0002, 1500, self.ct.byref(r))  # BLOCK|ABORTIFHUNG
            return bool(ok)
        except Exception:
            return None

    def primer_plano(self, pids: set) -> bool | None:
        try:
            h = self.u.GetForegroundWindow()
            return bool(h) and self._pid(h) in pids
        except Exception:
            return None

    def captura(self, hwnd) -> bytes | None:
        if not self.pantalla_posible:
            return None
        try:
            if self.u.IsIconic(hwnd):
                return None
            ct, wt, u = self.ct, self.wt, self.u
            rc, pt = wt.RECT(), wt.POINT(0, 0)
            u.GetClientRect(hwnd, ct.byref(rc))
            u.ClientToScreen(hwnd, ct.byref(pt))
            w, h = rc.right - rc.left, rc.bottom - rc.top
            if w < 64 or h < 64:
                return None
            im = self.ImageGrab.grab(bbox=(pt.x, pt.y, pt.x + w, pt.y + h), all_screens=True)
            return im.convert("L").resize((64, 36)).tobytes()
        except Exception:
            return None

    def acciones(self) -> int | None:
        """Teclas y botones pulsados desde la ultima vez que se pregunto (el movimiento del raton no cuenta)."""
        try:
            return sum(1 for vk in range(1, 255) if self.u.GetAsyncKeyState(vk) & 1)
        except Exception:
            return None


def _crear_sensores() -> _Sensores:
    if os.name == "nt":
        try:
            return _SensoresWin()
        except Exception:
            pass
    return _Sensores()


def _pantalla_cambio(a: bytes, b: bytes) -> bool:
    """True si dos miniaturas difieren. Una imagen congelada es identica pixel a pixel; basta con que cambien 2 puntos."""
    if len(a) != len(b):
        return True
    return sum(1 for x, y in zip(a, b) if abs(x - y) > 10) >= 2


_CELDAS = 16 * 9  # la miniatura de 64x36 se divide en 144 celdas de 4x4 puntos


def _celdas_cambiadas(a: bytes, b: bytes) -> frozenset:
    """Celdas de la imagen que han cambiado entre dos miniaturas (para saber DONDE se mueve algo, no solo si se mueve)."""
    if len(a) != len(b) or len(a) != 64 * 36:
        return frozenset(range(_CELDAS))
    res = set()
    for cy in range(9):
        for cx in range(16):
            n = 0
            for y in range(cy * 4, cy * 4 + 4):
                o = y * 64 + cx * 4
                n += sum(1 for k in range(o, o + 4) if abs(a[k] - b[k]) > 10)
            if n >= 2:
                res.add(cy * 16 + cx)
    return frozenset(res)


def _clave_linea(l: str) -> str:
    """Linea del log sin numeros ni direcciones: 'error en objeto 0x1F, fila 7' y 'fila 8' cuentan como la misma."""
    return re.sub(r"0x[0-9a-fA-F]+|\d+", "#", l.strip())[:160]


def _muestra(psutil, procs: dict, base: Path) -> dict:
    cpu = rss = 0.0
    leido = None
    hilos = 0
    for pid, p in list(procs.items()):
        try:
            cpu += p.cpu_percent(None)
            rss += p.memory_info().rss
            hilos += p.num_threads()
            try:
                io = p.io_counters()
                leido = (leido or 0) + io.read_bytes
            except (AttributeError, psutil.Error, NotImplementedError):
                pass
        except psutil.Error:
            procs.pop(pid, None)
    tam_log = 0
    for l in logs_unity(base)[:1]:
        try:
            tam_log = l.stat().st_size
        except OSError:
            pass
    return {"t": time.time(), "cpu": cpu, "rss": rss, "leido": leido, "hilos": hilos, "log": tam_log}


def _clasificar(muestras: list[dict]) -> tuple[str, str]:
    """(codigo, explicacion) segun lo que hizo el proceso mientras no avanzaba."""
    if len(muestras) < 3:
        return "?", "pocas muestras"
    cpu = sum(m["cpu"] for m in muestras) / len(muestras)
    r0, r1 = muestras[0]["rss"], muestras[-1]["rss"]
    crece = r0 > 0 and (r1 - r0) / r0 > 0.10
    io = None
    if muestras[0]["leido"] is not None and muestras[-1]["leido"] is not None:
        io = (muestras[-1]["leido"] - muestras[0]["leido"]) / max(1.0, muestras[-1]["t"] - muestras[0]["t"])
    if cpu >= 40 and crece:
        return "memoria", (f"usa CPU ({cpu:.0f}%) y la memoria sube ({r0 / 1048576:.0f} -> {r1 / 1048576:.0f} MB): "
                           "esta cargando algo enorme (tipico de una textura o paquete mucho mas grande que el original)")
    if cpu >= 40:
        return "bucle", (f"usa CPU ({cpu:.0f}%) sin leer disco ni escribir log: o descomprime un paquete grande o esta en un "
                         "bucle (un script que no termina porque un texto/clave ya no es el que esperaba)")
    if io is not None and io > 2 * 1048576:
        return "disco", (f"lee disco ({io / 1048576:.1f} MB/s) pero no escribe log: carga lenta de un paquete (mas grande o "
                         "mas comprimido que el original)")
    if cpu < 3:
        return "bloqueado", (f"CPU casi a cero ({cpu:.1f}%), sin leer disco ni escribir log: esta BLOQUEADO esperando algo que no "
                             "llega (un archivo, un asset o una respuesta que el juego no consigue leer)")
    return "parado", (f"CPU baja ({cpu:.0f}%), sin leer disco ni escribir log: los hilos de dibujo/sonido siguen vivos pero la "
                      "logica del juego no avanza (esperando algo que no llega o detenida por un error)")


def analizar_cuelgue(base: Path, procs: dict, muestras: list[dict], motivo: str, args,
                     tipo: str = "SIN_ACTIVIDAD", detalles: list[str] | None = None) -> set[str]:
    """Informe completo de por que el juego no avanza. Devuelve los archivos implicados (modificados por este programa)."""
    print(f"\n  ===== {_TITULOS.get(tipo, _TITULOS['SIN_ACTIVIDAD'])} ({motivo}) =====")
    for d in detalles or []:
        print(f"  {d}")
    cod, expl = _clasificar(muestras)
    print(f"  Comportamiento del proceso: {expl}")
    abiertos = []
    for pid, p in list(procs.items()):
        try:
            for f in p.open_files():
                if Path(f.path).suffix.lower() in {".assets", ".bundle", ".unity3d", ".ress", ".resource", ".dll", ".json", ".txt",
                                                    ".png", ".bak", ""} or "level" in Path(f.path).name.lower():
                    if str(base).lower() in str(f.path).lower():
                        abiertos.append(f.path)
        except Exception:
            continue
    unity = es_unity(base)
    a = analizar_log_unity(base) if unity else {"lineas": [], "log": None, "hallazgos": {}, "ficheros": []}
    imp = imprimir_analisis_log(base, a) if unity else set()
    if abiertos:
        print("  Archivos del juego que tiene abiertos ahora mismo:")
        for f in sorted(set(abiertos))[:12]:
            print(f"     {f}")
        imp |= _implicados(base, [Path(f).name for f in abiertos])
    cambios = archivos_cambiados(base)
    if imp:
        print(f"\n  VEREDICTO: el juego esta atascado en {', '.join(sorted(imp))}, que lo modifico este programa. "
              "Es casi seguro el culpable.")
    elif cambios:
        print("\n  VEREDICTO: no se ve claro cual, pero este programa modifico: " + ", ".join(sorted(cambios)[:8])
              + ". Restauralos y prueba.")
    else:
        print("\n  VEREDICTO: este programa no ha modificado ningun paquete Unity en esta carpeta; el cuelgue "
              "probablemente no viene de la traduccion (otro mod, drivers graficos, guardado corrupto...).")
    try:
        informe = base / "diagnostico_cuelgue.txt"
        with informe.open("a", encoding="utf-8") as fh:
            fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {tipo}: {motivo} | {cod}: {expl}\n")
            fh.write("\n".join((detalles or []) + a["lineas"][-40:]) + "\n" + "-" * 60 + "\n")
        print(f"  (informe guardado en {informe})")
    except OSError:
        pass
    return imp or cambios


def _cerrar_juego(procs: dict) -> None:
    for p in list(procs.values()):
        try:
            p.kill()
        except Exception:
            pass


class _Vigia:
    """Reglas de --vigilar para UNA ejecucion del juego. No imprime nada: tick() devuelve el aviso (o None).

    Por que no basta con mirar el log: un menu quieto tampoco escribe ni lee disco, y un juego atascado a veces
    escribe sin parar. Por eso se mide ademas lo que el log no puede decir:
      NO_RESPONDE     Windows no consigue hablar con la ventana (el hilo principal esta colgado).
      CONGELADO       la imagen no cambia NI UN PIXEL aunque el usuario pulsa teclas o botones (juego en primer plano).
      BUCLE_LOG       el log solo repite la misma linea: la logica fallo y se reintenta en cada fotograma.
      CARGA_ATASCADA  lo ultimo que dijo el log fue que cargaba algo y se quedo callado.
      SIN_ACTIVIDAD   sospecha: lleva mucho sin log ni disco y no se puede comprobar nada mas (o es un menu quieto).
    """

    def __init__(self, base: Path, args, psutil, sens: _Sensores, unity: bool):
        self.base, self.psutil, self.sens, self.unity = base, psutil, sens, unity
        num = lambda n, d: int(getattr(args, n, d) or d)
        self.umbral = max(30, num("cuelgue_seg", 90))
        self.ventana = num("ventana_carga", 600)
        self.t_resp = max(10, num("no_responde_seg", 30))
        self.t_congelado = max(20, num("congelado_seg", 60))
        self.pantalla = bool(sens.pantalla_posible) and not getattr(args, "sin_captura", False)
        self.zona_max = max(0, min(100, num("zona_animada", 40))) / 100  # parte de la imagen que puede animarse sola
        self.activo = False
        self.estado_txt = ""
        self.procs: dict = {}

    def nueva(self, vivos: list, ahora: float) -> None:
        for p in vivos:
            p.cpu_percent(None)
        try:
            self.inicio = min(p.create_time() for p in vivos)  # cuando arranco de verdad, no cuando lo detecte yo
        except Exception:
            self.inicio = ahora
        self.activo = True
        self.procs = {p.pid: p for p in vivos}
        self.muestras: list[dict] = []
        self.ult_prog = ahora
        self.leido = None
        self.log_ruta, self.log_off = None, None
        self.repetidas: _deque = _deque()
        self.bucle, self.bucle_desde = None, None
        self.sin_resp = None
        self.thumb = None
        self.cambios: _deque = _deque()   # (instante, celdas que cambiaron, ocioso: sin pulsar en los 3 s previos)
        self.acciones: _deque = _deque()  # instantes en que el usuario pulso algo con el juego en primer plano
        self.ult_accion = 0.0
        self.ult_cambio = ahora
        self.pantalla_util = False
        self.avisos: dict[str, float] = {}
        self._cargando = (0.0, "")
        self.estado_txt = ""
        self.sens.acciones()

    def recientes(self, ahora: float, seg: float) -> list[dict]:
        return [x for x in self.muestras if ahora - x["t"] <= seg]

    def _leer_log(self, ahora: float) -> int:
        """Lee SOLO lo nuevo del Player.log. Deja en self.bucle la linea repetida si el log se limita a repetirla."""
        nuevas = 0
        ls = logs_unity(self.base)[:1] if self.unity else []
        ruta = ls[0] if ls else None
        if ruta != self.log_ruta:
            self.log_ruta, self.log_off = ruta, None
        if ruta is not None:
            try:
                tam = ruta.stat().st_size
                if self.log_off is None:
                    self.log_off = tam  # primera vez: solo importa lo que llegue a partir de ahora
                elif tam < self.log_off:
                    self.log_off = 0  # el juego recreo el log
                if tam > self.log_off:
                    with ruta.open("rb") as f:
                        f.seek(self.log_off)
                        datos = f.read(min(tam - self.log_off, 512_000))
                    self.log_off = tam
                    for l in datos.decode("utf-8", errors="replace").splitlines():
                        if l.strip():
                            nuevas += 1
                            self.repetidas.append((ahora, _clave_linea(l), l.strip()[:200]))
            except OSError:
                pass
        while self.repetidas and ahora - self.repetidas[0][0] > 20:
            self.repetidas.popleft()
        self.bucle = None
        if len(self.repetidas) >= 100:
            clave, n = Counter(k for _, k, _l in self.repetidas).most_common(1)[0]
            if n / len(self.repetidas) >= 0.8:
                self.bucle = (next(l for _, k, l in self.repetidas if k == clave), n)
        if self.bucle:
            if self.bucle_desde is None:
                self.bucle_desde = ahora
        else:
            self.bucle_desde = None
        return nuevas

    def _olvidar_imagen(self) -> None:
        self.thumb = None
        self.cambios.clear()
        self.acciones.clear()

    def _imagen(self, ahora: float, seg: float) -> tuple[bool, int, float, int]:
        """Que paso con la imagen en los ultimos `seg` segundos:
        (observado todo el tiempo, pulsaciones, parte de la imagen que se movia SOLA, celdas que se movieron al pulsar
        y que NO se movian solas). Un juego vivo reacciona al pulsar en zonas nuevas; uno atascado solo repite su
        animacion (o nada)."""
        ini = ahora - seg
        ven = [x for x in self.cambios if x[0] >= ini]
        cubierto = bool(self.cambios) and self.cambios[0][0] <= ini + 3
        acc = sum(1 for x in self.acciones if x >= ini)
        solas = set().union(*(c for _, c, oc in ven if oc))
        al_pulsar = set().union(*(c for _, c, oc in ven if not oc))
        return cubierto, acc, len(solas) / _CELDAS, len(al_pulsar - solas)

    def _log_cargando(self, ahora: float) -> str:
        """Si lo ULTIMO que dijo el log (sus 3 ultimas lineas) fue que cargaba una escena/paquete, esa linea."""
        t, v = self._cargando
        if ahora - t < 10:
            return v
        a = analizar_log_unity(self.base, None, 40)
        v = ""
        for l in reversed([x for x in a["lineas"] if x.strip()][-3:]):
            if _CARGA_REAL_RE.search(l):
                v = l.strip()[:200]
                break
        self._cargando = (ahora, v)
        return v

    def tick(self, vivos: list, ahora: float) -> dict | None:
        for p in vivos:
            self.procs.setdefault(p.pid, p)
        mu = _muestra(self.psutil, self.procs, self.base)
        self.muestras = (self.muestras + [mu])[-90:]
        pids = set(self.procs)

        # ---- progreso "de fondo": lee disco o escribe lineas distintas en el log
        prog = self.leido is not None and mu["leido"] is not None and mu["leido"] - self.leido > 512 * 1024
        self.leido = mu["leido"]
        if self._leer_log(ahora) and not self.bucle:
            prog = True  # una linea repetida en bucle NO es progreso
        if prog:
            self.ult_prog = ahora
        quieto = ahora - self.ult_prog

        # ---- ventana: ¿responde? ¿se mueve la imagen? ¿esta pulsando el usuario?
        hw = self.sens.ventanas(pids)
        resp = self.sens.responde(hw[0]) if hw else None
        if resp is False:
            if self.sin_resp is None:
                self.sin_resp = ahora
        else:
            self.sin_resp = None
        self.pantalla_util = False
        if self.pantalla and hw and resp is not False:
            foco = self.sens.primer_plano(pids)
            n = self.sens.acciones() or 0
            t = self.sens.captura(hw[0]) if foco else None
            if t is None or max(t) - min(t) < 6:
                # en segundo plano / minimizada / pantalla lisa (negro): no dice nada ni a favor ni en contra
                self._olvidar_imagen()
            else:
                self.pantalla_util = True
                if n:
                    self.acciones.extend([ahora] * min(n, 5))
                    self.ult_accion = ahora
                if self.thumb is not None:
                    celdas = _celdas_cambiadas(self.thumb, t)
                    if celdas:
                        self.ult_cambio = ahora
                    self.cambios.append((ahora, celdas, ahora - self.ult_accion > 3))
                self.thumb = t
                lim = ahora - (max(self.umbral, self.t_congelado) + 6)
                while self.cambios and self.cambios[0][0] < lim:
                    self.cambios.popleft()
                while self.acciones and self.acciones[0] < lim:
                    self.acciones.popleft()

        rec = self.recientes(ahora, self.umbral)
        cpu_med = sum(x["cpu"] for x in rec) / max(1, len(rec))
        en_carga = ahora - self.inicio < self.ventana
        fijo = ahora - self.ult_cambio
        self.estado_txt = (
            ("responde" if resp else "NO RESPONDE" if resp is False else "respuesta ?") + " | imagen "
            + (f"quieta {fijo:.0f}s" if self.pantalla_util and fijo >= 6 else "se mueve" if self.pantalla_util else "?")
            + f" | cpu {mu['cpu']:.0f}% | {mu['rss'] / 1073741824:.1f} GB | sin actividad {quieto:.0f}s")

        # ---- reglas (por orden de fuerza)
        conds: dict[str, tuple[str, list[str]]] = {}
        if self.sin_resp is not None and ahora - self.sin_resp >= self.t_resp:
            s = ahora - self.sin_resp
            conds["NO_RESPONDE"] = (f"ventana en 'No responde' desde hace {s:.0f} s",
                                    [f"Ventana: Windows la da por colgada desde hace {s:.0f} s (no atiende ni al raton ni al teclado)."])
        if self.bucle_desde is not None and ahora - self.bucle_desde >= 10 and self.bucle:
            linea, n = self.bucle
            conds["BUCLE_LOG"] = (f"el log repite la misma linea ({n} veces en 20 s)",
                                  [f"Log: {n} lineas casi iguales en 20 s (un error que se repite en cada fotograma):",
                                   f"     | {linea}"])
        cub, acc, sola, nuevas = self._imagen(ahora, self.t_congelado) if self.pantalla_util else (False, 0, 0.0, 0)
        if cub and acc >= 3 and nuevas <= 2 and sola <= self.zona_max and quieto >= self.t_congelado:
            que = ("la imagen no cambia" if sola == 0 else
                   f"la imagen se mueve sola (animacion en el {sola:.0%} de la pantalla) pero no cambia nada mas")
            conds["CONGELADO"] = (f"{que} durante {self.t_congelado} s aunque pulsas",
                                  [f"Pantalla: {que} durante {self.t_congelado} s, y has pulsado teclas/raton {acc} veces: "
                                   "ninguna zona nueva reacciona. El juego no te hace caso."])
        if quieto >= self.umbral:
            ln = self._log_cargando(ahora) if (self.unity and en_carga) else ""
            if ln:
                conds["CARGA_ATASCADA"] = (f"{quieto:.0f} s sin actividad cargando",
                                           ["Log: lo ultimo que dijo fue que cargaba algo y no ha vuelto a escribir:",
                                            f"     | {ln}"])
            elif not self.pantalla_util and (en_carga or cpu_med < 3):
                # no se puede mirar la imagen (no es Windows, pantalla negra, segundo plano): se conserva la regla de siempre
                conds["SIN_ACTIVIDAD"] = (f"{quieto:.0f} s sin escribir log ni leer disco",
                                          ["No puedo comprobar la imagen del juego (segundo plano, pantalla negra o sin captura): "
                                           "aviso solo por falta de actividad. Si estas en un menu, ignoralo."])
            elif self.pantalla_util and en_carga and self._imagen(ahora, self.umbral)[:2] == (True, 0):
                conds["SIN_ACTIVIDAD"] = (f"{quieto:.0f} s en la fase de carga sin log, disco ni pulsaciones",
                                          ["Pantalla: la imagen se mueve o esta quieta, pero no hay ninguna otra actividad. "
                                           "Puede ser una pantalla de carga atascada o un menu en el que no tocas nada."])

        for t in [t for t in self.avisos if t not in conds]:
            del self.avisos[t]  # lo que paso ya se arreglo: si vuelve, se avisa de nuevo
        nuevos = [t for t in conds if t not in self.avisos or ahora - self.avisos[t] >= _REPETIR_AVISO]
        if not nuevos:
            return None
        recordatorio = all(t in self.avisos for t in nuevos)  # ya se informo de esto y sigue igual
        for t in conds:
            self.avisos[t] = ahora
        tipo = nuevos[0]
        return {"tipo": tipo, "motivo": conds[tipo][0], "en_carga": en_carga, "fuerte": tipo in _FUERTES,
                "recordatorio": recordatorio, "detalles": [d for t in conds for d in conds[t][1]]}


def vigilar_juego(base: Path, args=None) -> None:
    """--vigilar: se queda abierto mientras juegas.
    - Ren'Py: si el juego escribe un traceback.txt/log.txt nuevo, repara solo el archivo culpable desde su .bak.
    - Cualquier juego: avisa si se CUELGA aunque el log no diga nada (ventana que no responde, imagen congelada mientras
      pulsas, error repetido sin parar, carga atascada) y explica por que: CPU/memoria/disco, Player.log, archivos
      abiertos y si son de los que modifico este programa."""
    auto = bool(getattr(args, "auto_restaurar", False))
    nombre = str(getattr(args, "proceso", "") or "")
    print("Vigilando el juego: abrelo y juega. Ctrl+C para salir.")
    print("  - Ren'Py: si se rompe, devuelvo el archivo culpable a su .bak.")
    unity = es_unity(base)
    psutil = None
    if asegurar_paquete("psutil", "psutil", "vigila el proceso del juego"):
        import psutil as _ps
        psutil = _ps
    sens = _crear_sensores()
    vigia = _Vigia(base, args, psutil, sens, unity) if psutil is not None else None
    if vigia is not None:
        print(f"  - Cuelgues: avisa si la ventana no responde {vigia.t_resp} s, si la imagen no se mueve {vigia.t_congelado} s "
              f"mientras pulsas, si el log repite el mismo error o si se atasca cargando ({vigia.umbral} s)"
              + (" y, en la fase de carga, lo cierra y restaura (--auto-restaurar)." if auto else
                 " (--auto-restaurar: ademas lo cierra y restaura durante la carga)."))
        if isinstance(sens, _SensoresWin):
            print("  - Mide la ventana del juego (¿responde?) y compara su imagen en memoria; no guarda ninguna captura"
                  + ("." if vigia.pantalla else " (--sin-captura: no mira la imagen)."))
        else:
            print("  - Sin Windows no puedo comprobar la ventana ni la imagen: solo CPU, disco y log.")
        if unity:
            ls = logs_unity(base)
            print("  - Log de Unity: " + (str(ls[0]) if ls else "aun no existe (se crea al abrir el juego)"))
    else:
        print("  (sin psutil no puedo vigilar cuelgues; pip install psutil)")

    def marca():
        r = []
        for n in ("traceback.txt", "log.txt"):
            try:
                r.append((base / n).stat().st_mtime)
            except OSError:
                r.append(0.0)
        return tuple(r)

    ultima = marca()
    hora = lambda: time.strftime("%H:%M:%S")
    tty = sys.stdout.isatty()
    linea = [False]

    ancho = lambda: max(40, shutil.get_terminal_size((100, 20)).columns - 2)

    def limpiar() -> None:  # borra la linea de estado antes de imprimir otra cosa
        if linea[0]:
            print("\r" + " " * ancho() + "\r", end="", flush=True)
            linea[0] = False

    t0 = time.time()
    buscado = False
    try:
        while True:
            time.sleep(2)
            m = marca()
            if m != ultima:
                ultima = m
                time.sleep(1)
                n = reparar_desde_traceback(base)
                limpiar()
                print(f"  {hora()} el juego escribio un error: "
                      + (f"{n} archivos reparados. Vuelve a abrir el juego." if n else
                         "no es de un archivo que yo haya tocado (no hay nada que reparar)."))
            if vigia is None:
                continue
            vivos = procesos_del_juego(psutil, base, nombre)
            ahora = time.time()
            if vivos and not vigia.activo:
                vigia.nueva(vivos, ahora)
                limpiar()
                print(f"  {hora()} juego detectado: {vivos[0].info.get('name')} (pid {vivos[0].pid}), "
                      f"abierto hace {max(0.0, ahora - vigia.inicio):.0f} s. Vigilando...")
                continue
            if not vigia.activo:
                if not buscado and ahora - t0 > 60:
                    buscado = True
                    limpiar()
                    print(f"  {hora()} sigo sin ver el juego. Si ya esta abierto: puede correr como administrador (ejecuta "
                          "tambien esto como administrador) o su .exe no esta dentro de --dir (usa --proceso Juego.exe).")
                continue
            if not vivos:
                dur = ahora - vigia.inicio
                limpiar()
                print(f"  {hora()} el juego se cerro tras {dur:.0f} s.")
                a = analizar_log_unity(base) if unity else {"hallazgos": {}, "log": None}
                if unity and (dur < 120 or a["hallazgos"]):
                    print("  " + ("Se cerro muy pronto (fallo de arranque)." if dur < 120 else "El log contiene errores:"))
                    imprimir_analisis_log(base, a)
                vigia.activo = False
                continue
            aviso = vigia.tick(vivos, ahora)
            if aviso is None:
                if tty:
                    w = ancho()
                    print("\r" + ("  " + vigia.estado_txt)[:w].ljust(w), end="", flush=True)
                    linea[0] = True
                continue
            limpiar()
            if aviso["recordatorio"]:
                print(f"  {hora()} sigue igual: {aviso['motivo']}. Si no se arregla, cierralo y ejecuta   --restaurar   "
                      "(el informe esta arriba y en diagnostico_cuelgue.txt).")
                continue
            culpables = analizar_cuelgue(base, vigia.procs, vigia.recientes(ahora, 45), aviso["motivo"], args,
                                         aviso["tipo"], aviso["detalles"])
            if auto and aviso["en_carga"] and aviso["fuerte"] and not culpables:
                print("\n  (--auto-restaurar: este programa no ha modificado ningun paquete de este juego, asi que no hay nada que "
                      "restaurar y no lo cierro: el problema no viene de la traduccion.)")
            elif auto and aviso["en_carga"] and aviso["fuerte"]:
                solo = {c.lower() for c in culpables} or None
                print(f"\n  {hora()} --auto-restaurar: cierro el juego y restauro {'los archivos implicados' if solo else 'todo lo modificado'}.")
                _cerrar_juego(vigia.procs)
                time.sleep(2)
                restaurar_originales(base, "unity", solo)
                print("  Listo. Vuelve a abrir el juego (sin --imagenes hasta revisar el informe).")
                vigia.activo = False
                continue
            if auto and not aviso["fuerte"]:
                print("\n  (--auto-restaurar no actua con este aviso: es solo una sospecha, no hay pruebas claras de que este colgado.)")
            elif auto and not aviso["en_carga"]:
                print(f"\n  (--auto-restaurar solo actua en los primeros {vigia.ventana} s tras abrir el juego: pasado ese "
                      "tiempo no lo cierro yo para que no pierdas partida sin guardar.)")
            print("\n  Si el juego sigue sin responder: cierralo y ejecuta   --restaurar   para devolver los paquetes al original.")
    except KeyboardInterrupt:
        limpiar()
        print("\nVigilancia terminada.")


# ============================================================================ FASE 3: imagenes con texto
FUENTES = [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf", "segoeui.ttf", "arial.ttf",
           "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf",
           "/Library/Fonts/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"]


NEGRITAS = {"segoeui.ttf": "segoeuib.ttf", "arial.ttf": "arialbd.ttf", "DejaVuSans.ttf": "DejaVuSans-Bold.ttf"}


def localizar_fuente(pedida: str) -> tuple[str, str | None] | None:
    """(fuente normal, fuente en negrita o None)."""
    from PIL import ImageFont
    for f in ([pedida] if pedida else []) + FUENTES:
        try:
            ImageFont.truetype(f, 12)
        except Exception:
            continue
        negrita = None
        cand = NEGRITAS.get(os.path.basename(f))
        if cand:
            ruta = os.path.join(os.path.dirname(f), cand) if os.path.dirname(f) else cand
            try:
                ImageFont.truetype(ruta, 12)
                negrita = ruta
            except Exception:
                negrita = None
        return f, negrita
    return None


def cargar_ocr(idiomas: list[str], cpu: bool):
    import easyocr
    gpu = False
    if not cpu:
        try:
            import torch
            gpu = bool(torch.cuda.is_available())
        except Exception:
            gpu = False
    print(f"  OCR easyocr ({'+'.join(idiomas)}) en {'GPU' if gpu else 'CPU'}")
    return easyocr.Reader(idiomas, gpu=gpu, verbose=False)


class LectorRapid:
    """OCR alternativo con RapidOCR (ONNX, sin PyTorch): mucho mas ligero que easyocr, rapido en CPU y con
    onnxruntime-directml puede usar tarjetas AMD en Windows. Expone readtext() igual que easyocr:
    devuelve [(caja de 4 puntos, texto, confianza)]."""

    def __init__(self):
        self.nuevo = True
        try:
            from rapidocr import RapidOCR
        except ImportError:
            from rapidocr_onnxruntime import RapidOCR
            self.nuevo = False
        try:
            self.motor = RapidOCR(params={"Global.log_level": "error"}) if self.nuevo else RapidOCR()
        except Exception:
            self.motor = RapidOCR()

    # RapidOCR recuerda las opciones de la llamada anterior: se pasan siempre todas. El detector de texto girado se deja apagado
    # (los rotulos de un juego no estan boca abajo y con palabras cortas se equivoca).
    def readtext(self, rgb):
        bgr = rgb[:, :, ::-1].copy() if getattr(rgb, "ndim", 0) == 3 and rgb.shape[2] >= 3 else rgb
        res = self.motor(bgr, use_det=True, use_cls=False, use_rec=True)
        salida = []
        if self.nuevo and not isinstance(res, tuple):
            if res is None or getattr(res, "boxes", None) is None or not getattr(res, "txts", None):
                return []
            for box, txt, conf in zip(res.boxes, res.txts, res.scores):
                salida.append(([[float(x), float(y)] for x, y in box], str(txt), float(conf)))
            return salida
        lista = res[0] if isinstance(res, tuple) else res
        for box, txt, conf in (lista or []):
            salida.append(([[float(x), float(y)] for x, y in box], str(txt), float(conf)))
        return salida

    def hay_texto(self, rgb, cv2) -> bool:
        """Solo la deteccion, en pequeno: es lo que permite repasar miles de imagenes. Ante la duda, True."""
        h, w = rgb.shape[:2]
        k = min(1.0, 1280 / max(h, w))
        if max(h, w) < 700:
            return True   # con las pequenas no se gana nada
        try:
            peq = cv2.resize(rgb, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA) if k < 1 else rgb
            res = self.motor(peq[:, :, ::-1].copy(), use_det=True, use_cls=False, use_rec=False)
            cajas = res[0] if isinstance(res, tuple) else getattr(res, "boxes", None)
            return cajas is not None and len(cajas) > 0
        except Exception:
            return True

    def leer_linea(self, rgb) -> tuple[str, float]:
        """Lee un recorte que es una sola linea."""
        try:
            res = self.motor(rgb[:, :, ::-1].copy(), use_det=False, use_cls=False, use_rec=True)
            if isinstance(res, tuple):
                return (str(res[0][0][0]), float(res[0][0][1])) if res[0] else ("", 0.0)
            return (str(res.txts[0]), float(res.scores[0])) if getattr(res, "txts", None) else ("", 0.0)
        except Exception:
            return "", 0.0


def ocr_basura(t: str) -> bool:
    """Texto latino que el OCR 'lee' en sprites, texturas y fondos (COO COOOO, XXX, AAAS, CBLP): letras repetidas
    3+ veces seguidas, o ninguna palabra con vocales."""
    if re.search(r"([A-Za-z])\1{2,}", t, re.I):
        return True
    palabras = re.findall(r"[A-Za-zÀ-ÿ]{2,}", t)
    return not any(re.search(r"[aeiouyAEIOUYÀ-ÿ]", w) for w in palabras)


def _kernel(cv2, r: int):
    r = max(1, int(r))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def _envolver(texto: str, font, ancho: float) -> list[str]:
    palabras, lineas, actual = texto.split(), [], ""
    for p in palabras:
        prueba = (actual + " " + p).strip()
        if actual and font.getlength(prueba) > ancho:
            lineas.append(actual)
            actual = p
        else:
            actual = prueba
    if actual:
        lineas.append(actual)
    return lineas or [texto]


# ---------------------------------------------------------------------------- borrar y volver a escribir con el mismo estilo
def _componer(np, rgba):
    """RGBA -> RGB sobre un fondo liso que contrasta con lo dibujado: un boton transparente se lee mejor asi que sobre negro."""
    a = rgba[..., 3]
    op = a > 128
    claro = bool(op.any()) and float(rgba[op][:, :3].mean()) > 110
    fondo = np.array((60, 60, 70) if claro else (225, 225, 225), np.uint16)
    al = a[..., None].astype(np.uint16)
    return ((rgba[..., :3].astype(np.uint16) * al + fondo * (255 - al)) // 255).astype(np.uint8)


MODOS_TINTA = ("suelto", "mediana", "colores", "floja")   # formas de separar la letra del fondo, de la mas fiable a la menos


def _tinta_linea(cv2, np, pre, p, lh: float, dx: int, dy: int, mascara, modo: str) -> bool:
    """Marca en 'mascara' los pixeles de letra de una linea. 'mediana': el fondo es la mediana de una ventana ancha (paneles lisos o
    en degradado). 'suelto': letras sin panel detras, rodeadas de transparencia; todo lo dibujado es letra.
    'colores': el fondo son los colores que rodean la linea (cuadros, tejados). 'floja': texto oscurecido o tenue.
    Los trozos que siguen fuera de la caja del OCR (el borde del boton, un adorno) no son letras."""
    H, W = pre.shape[:2]
    xs, ys = [q[0] - dx for q in p], [q[1] - dy for q in p]
    a, b, c, d = max(0, int(min(xs))), min(W, int(max(xs)) + 1), max(0, int(min(ys))), min(H, int(max(ys)) + 1)
    z = pre[c:d, a:b]
    if z.shape[0] < 6 or z.shape[1] < 6:
        return False
    if modo == "suelto":
        dibujo = z[..., 3] > 24
        borde = [pre[c - 3, a:b, 3] if c >= 3 else None, pre[d + 2, a:b, 3] if d + 2 < H else None,
                 pre[c:d, a - 3, 3] if a >= 3 else None, pre[c:d, b + 2, 3] if b + 2 < W else None]
        borde = [x for x in borde if x is not None]   # el borde de la imagen cuenta como transparente
        if dibujo.mean() < 0.02 or dibujo.mean() > 0.97 or any((x > 24).mean() > 0.12 for x in borde):
            return False
        esquinas = [dibujo[:4, :4].mean(), dibujo[:4, -4:].mean(), dibujo[-4:, :4].mean(), dibujo[-4:, -4:].mean()]
        fil = dibujo.mean(axis=1)
        if sum(x > 0.5 for x in esquinas) > 1 or (dibujo.mean() > 0.8 and float((fil > 0.97).mean()) > 0.75):
            return False   # un rectangulo lleno: es un boton, no letras sueltas
        mascara[c:d, a:b] |= dibujo
        return True
    difs = []
    if modo == "colores":
        g, r = max(2, int(lh * 0.1)), max(2, int(lh * 0.12))
        marco = np.concatenate([x.reshape(-1, 4) for x in (pre[max(0, c - g):c + r // 2, a:b], pre[d - r // 2:d + g, a:b],
                                                         pre[c:d, max(0, a - g):a + r // 2], pre[c:d, b - r // 2:b + g]) if x.size]).astype(np.float32)
        if len(marco) > 3000:
            marco = marco[np.random.default_rng(0).permutation(len(marco))[:3000]]
        k = min(6, max(1, len(marco) // 40))
        _, et, cen = cv2.kmeans(marco, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 2, cv2.KMEANS_PP_CENTERS)
        peso = np.bincount(et.ravel(), minlength=k) / len(marco)
        difs.append(np.min([np.abs(z.astype(np.float32) - cen[i]).max(axis=2) for i in range(k) if peso[i] > 0.04], axis=0))
    else:
        e = max(1.0, lh / 26)
        q = cv2.resize(z, (max(4, int(z.shape[1] / e)), max(4, int(z.shape[0] / e))), interpolation=cv2.INTER_AREA)
        q = cv2.copyMakeBorder(q, 14, 14, 14, 14, cv2.BORDER_REFLECT)
        for k in (41, 25):
            f = cv2.resize(cv2.medianBlur(q, k)[14:-14, 14:-14], (z.shape[1], z.shape[0]), interpolation=cv2.INTER_LINEAR)
            difs.append(np.abs(z.astype(np.int16) - f.astype(np.int16)).max(axis=2))
    mejor = None
    for dif in difs:
        tope = float(np.percentile(dif, 97))
        if tope < (40 if modo == "mediana" else 18):
            continue
        t = (dif > (max(24.0, 0.25 * tope) if modo == "mediana" else max(8.0, 0.33 * tope))).astype(np.uint8)
        n, et, st, _ = cv2.connectedComponentsWithStats(t, connectivity=8)
        con_fuerte = np.bincount(et[dif > (max(36.0, 0.5 * tope) if modo == "mediana" else 0.55 * tope)], minlength=n)
        h, w = t.shape
        vale = np.zeros(n, bool)
        for i in range(1, n):
            x, y, an, al, _ = st[i]
            toca = int(y == 0) + int(y + al == h) + int(x == 0) + int(x + an == w)
            vale[i] = con_fuerte[i] >= 3 and not (toca and (al < 0.45 * h or an > 0.9 * w or toca > 1)) and 0.12 * h < y + al / 2 < 0.9 * h
        m = vale[et]
        cub = float(m.mean())
        if not 0.02 < cub < 0.7:
            continue
        cols = np.nonzero(m.any(axis=0))[0]
        nota = (cols[-1] - cols[0]) / w - 0.3 * max(0.0, cub - 0.45)
        if mejor is None or nota > mejor[0] + 0.03:
            mejor = (nota, m)
    if mejor is None or mejor[0] < 0.6:
        return False
    mascara[c:d, a:b] |= mejor[1]
    return True


def _se_lee(cv2, np, pre, tinta, bloque, dx: int, dy: int, leer) -> bool:
    """El OCR vuelve a mirar el sitio ya borrado: si aun se lee el texto, no se ha borrado bien."""
    solo = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    for p, t in zip(bloque["polys"], bloque["lineas"]):
        a, b = max(0, int(min(q[0] for q in p)) - dx), int(max(q[0] for q in p)) - dx + 1
        c, d = max(0, int(min(q[1] for q in p)) - dy), int(max(q[1] for q in p)) - dy + 1
        z, t2 = pre[c:d, a:b], tinta[c:d, a:b]
        if not z.size or not t2.any():
            continue
        # sin contraste no se ve nada, aunque el OCR adivine la sombra de una letra
        fondo = cv2.medianBlur(z.copy(), min(31, 2 * (min(z.shape[:2]) // 3) + 1)) if min(z.shape[:2]) >= 6 else z
        if float(np.percentile(np.abs(z.astype(np.int16) - fondo.astype(np.int16)).max(axis=2)[t2], 96)) < 13:
            continue
        hay, conf = leer(pre[c:d, a:b, :3].copy())
        if conf > 0.4 and difflib.SequenceMatcher(None, solo(hay), solo(t)).ratio() > 0.4:
            return True
    return False


def borrar_bloque(cv2, np, rgba, bloque, leer=None) -> dict | None:
    """Quita el texto de un bloque en 'rgba' (se modifica) y devuelve su estilo: color, contorno, grosor y cajas de tinta."""
    H, W = rgba.shape[:2]
    lh = bloque["lh"]
    m = int(lh * 0.9) + 6
    x0, y0 = max(0, int(bloque["x0"]) - m), max(0, int(bloque["y0"]) - m)
    x1, y1 = min(W, int(bloque["x1"]) + m), min(H, int(bloque["y1"]) + m)
    zona = rgba[y0:y1, x0:x1]
    al = zona[..., 3:].astype(np.float32) / 255
    pre = np.dstack([zona[..., :3] * al, zona[..., 3:]]).astype(np.uint8)   # premultiplicado: lo transparente no aporta color
    for modo in MODOS_TINTA:
        tinta = np.zeros(zona.shape[:2], bool)
        if not all([_tinta_linea(cv2, np, pre, p, lh, x0, y0, tinta, modo) for p in bloque["polys"]]):
            continue
        limpio = False
        for k in (0.06, 0.12):   # si queda un halo que aun se lee, se borra un poco mas alrededor
            quitar = cv2.dilate(tinta.astype(np.uint8) * 255, _kernel(cv2, max(2, lh * k)))
            if modo == "suelto":
                nuevo = pre.copy()
                nuevo[quitar > 0] = 0
            else:
                nuevo = np.dstack([cv2.inpaint(pre[..., :3].copy(), quitar, 3, cv2.INPAINT_TELEA), cv2.inpaint(pre[..., 3].copy(), quitar, 3, cv2.INPAINT_TELEA)])
            limpio = leer is None or not _se_lee(cv2, np, nuevo, tinta, bloque, x0, y0, leer)
            if limpio:
                break
        if limpio:
            break
    else:
        return None   # no se separa bien del dibujo: mejor dejarlo como esta que emborronarlo
    # colores: el relleno esta en el centro de los trazos y el contorno en el borde
    dt = cv2.distanceTransform(tinta.astype(np.uint8), cv2.DIST_L2, 3)
    ys, xs = np.nonzero(tinta)
    sel = np.random.default_rng(0).permutation(len(ys))[:6000]
    ys, xs = ys[sel], xs[sel]
    a_px = pre[ys, xs, 3:].astype(np.float32)
    px = np.clip(pre[ys, xs, :3].astype(np.float32) * 255 / np.maximum(a_px, 1), 0, 255)
    fuerte = a_px[:, 0] > 200
    if fuerte.sum() >= 30:
        px, ys, xs = px[fuerte], ys[fuerte], xs[fuerte]
    k = min(4, max(1, len(px) // 20))
    _, et, cen = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 2, cv2.KMEANS_PP_CENTERS)
    et = et.ravel()
    prof = dt[ys, xs]
    grupos = []
    for i in range(k):
        c = et == i
        if c.any():
            grupos.append([cen[i], float(c.mean()), float(prof[c].mean())])
    grupos.sort(key=lambda g: -g[1])
    fb = nuevo[ys, xs]
    opaco = float(fb[:, 3].mean()) > 128
    bg = np.median(fb[:, :3], axis=0).astype(np.float32) if opaco else None
    puntos = [g[0] for g in grupos] + ([bg] if opaco else [])
    ce = min(1.0, max(0.12, max((float(np.linalg.norm(u - v)) for u in puntos for v in puntos), default=0.0) / 200))   # contraste: 1 = normal
    juntos: list = []
    for g in grupos:
        for j in juntos:
            if np.linalg.norm(j[0] - g[0]) < 45 * ce:
                t = j[1] + g[1]
                j[2], j[1] = (j[2] * j[1] + g[2] * g[1]) / t, t
                break
        else:
            juntos.append(g)
    cand = [g for g in juntos if g[1] >= 0.12] or juntos[:1]
    relleno = max(cand, key=lambda g: g[2] + 0.4 * g[1])
    fino = float(np.percentile(prof, 90)) < 2.2
    if fino and bg is not None:   # trazos de 1-3 pixeles: no hay centro que medir, el relleno es el color que mas destaca
        relleno = max(cand, key=lambda g: float(np.linalg.norm(g[0] - bg)) * (0.5 + min(0.5, g[1])))
    contorno, grosor = None, 0
    for g in sorted(cand, key=lambda g: g[2]):
        if g is relleno or fino or g[2] >= relleno[2] or np.linalg.norm(g[0] - relleno[0]) < 80 * ce:
            continue
        if bg is not None:   # un color a medio camino entre el fondo y la letra es solo el suavizado del borde
            v = relleno[0] - bg
            t = float(np.dot(g[0] - bg, v) / max(1.0, np.dot(v, v)))
            if 0.05 < t < 0.95 and np.linalg.norm(g[0] - bg - t * v) < 40 * ce or np.linalg.norm(g[0] - bg) < 40 * ce:
                continue
        contorno, grosor = g[0], max(1, min(int(round(g[2] * 1.5)), int(lh * 0.1) + 1))
        break
    # caja de la tinta de cada linea (coordenadas de la imagen)
    cajas = []
    for p in bloque["polys"]:
        a, b = max(0, int(min(q[1] for q in p)) - y0 - 2), int(max(q[1] for q in p)) - y0 + 3
        c, e = max(0, int(min(q[0] for q in p)) - x0 - 3), int(max(q[0] for q in p)) - x0 + 4
        t = tinta[a:b, c:e]
        fil, col = np.nonzero(t.sum(axis=1) >= 2)[0], np.nonzero(t.any(axis=0))[0]
        if len(fil) and len(col):
            cajas.append((x0 + c + int(col[0]), y0 + a + int(fil[0]), x0 + c + int(col[-1]) + 1, y0 + a + int(fil[-1]) + 1))
        else:
            cajas.append((int(p[0][0]), int(p[0][1]), int(p[2][0]), int(p[2][1])))
    a2 = nuevo[..., 3:].astype(np.float32)
    rgb = np.where(a2 > 0, np.clip(nuevo[..., :3].astype(np.float32) * 255 / np.maximum(a2, 1), 0, 255), zona[..., :3])
    cambia = quitar > 0
    zona[cambia] = np.dstack([rgb, a2]).astype(np.uint8)[cambia]
    tono = lambda c: tuple(int(round(float(v))) for v in c)
    return {"color": tono(relleno[0]), "contorno": tono(contorno) if contorno is not None else None, "grosor": grosor,
            "trazo": 2 * float(np.percentile(prof, 90)) - 2 * grosor, "cajas": cajas, "opaco": opaco}


def _sitio_libre(np, rgba, caja, tope: int, ocupado) -> tuple[int, int]:
    """Hasta donde se puede alargar una linea a izquierda y derecha sin salirse del boton o del panel donde esta."""
    x0, y0, x1, y1 = caja
    H, W = rgba.shape[:2]
    banda = rgba[max(0, y0):min(H, y1)].astype(np.int16)
    if banda.size == 0:
        return x0, x1

    def ir(x, paso, fin):
        ref = banda[:, min(W - 1, max(0, x))]
        ult = x
        for n in range(1, tope + 1):
            c = x + paso * n
            if c < 0 or c >= W or any(a - 6 <= c <= b + 6 and y0 < d and y1 > q for a, q, b, d in ocupado):
                break
            col = banda[:, c]
            if col[:, 3].min() < 200 or np.abs(col - ref).max(axis=1).mean() > 26:
                break
            ref = (ref * 3 + col) // 4
            ult = c
        return ult
    margen = max(3, int((y1 - y0) * 0.35))
    izq, der = ir(x0, -1, 0), ir(x1 - 1, 1, W)
    return min(x0, izq + margen), max(x1, der - margen)


def escribir_bloque(np, ImageFont, dr, texto: str, bloque: dict, estilo: dict, fuentes: tuple, rgba, ocupado, esc: int) -> None:
    """Escribe la traduccion con el tamano, el color, el contorno y la linea de base del texto que habia ('dr' va a esc x)."""
    cajas, orig = estilo["cajas"], bloque["lineas"]
    g = estilo["grosor"]
    altos = [c[3] - c[1] - 2 * g for c in cajas]
    probar = ImageFont.truetype(fuentes[0], 100)

    def alto_em(t):
        bb = probar.getbbox(t)
        return max(20, bb[3] - bb[1]) / 100
    # el cuerpo que da la altura medida al texto ORIGINAL (tiene en cuenta si llevaba mayusculas o letras con rabo)
    cuerpo = float(np.median([max(5, h) / alto_em(t) for h, t in zip(altos, orig)]))
    cuerpo = min(cuerpo, bloque["lh"] * 1.35)
    negrita = estilo.get("negrita")
    fuente = fuentes[1] if fuentes[1] and (estilo["trazo"] > 0.115 * cuerpo if negrita is None else negrita) else fuentes[0]
    x0, x1 = min(c[0] for c in cajas), max(c[2] for c in cajas)
    if estilo["opaco"]:
        izq = der = None
        for c in cajas:
            a, b = _sitio_libre(np, rgba, c, int((x1 - x0) * 0.8 + bloque["lh"] * 2), ocupado)
            izq, der = a if izq is None else max(izq, a), b if der is None else min(der, b)
        izq, der = min(izq, x0), max(der, x1)
    else:
        izq, der = x0, x1   # sin fondo: el juego puede recortar la imagen por el borde de las letras que habia
    if bloque.get("izquierda"):
        izq = x0
        ancho = der - izq
    else:   # centrado donde estaba
        cx = (x0 + x1) / 2
        ancho = max(x1 - x0, 2 * min(cx - izq, der - cx))
    paso0 = (cajas[-1][3] - cajas[0][3]) / (len(cajas) - 1) if len(cajas) > 1 else 0
    alto_total = cajas[-1][3] - cajas[0][1]
    tam = cuerpo
    while True:
        f = ImageFont.truetype(fuente, max(6, int(round(tam * esc))))
        lineas = _envolver(texto, f, (ancho - 2 * g) * esc) if len(cajas) > 1 else [texto]
        paso = min(paso0 or tam * 1.25, tam * 1.6)
        cabe = max(f.getlength(l) for l in lineas) <= (ancho - 2 * g) * esc * 1.01 and \
            (len(lineas) <= len(cajas) or (len(lineas) - 1) * paso + tam * 0.8 <= alto_total * 1.05)
        if cabe or tam <= max(6, cuerpo * 0.3):
            break
        tam *= 0.96
    # linea de base del original: si llevaba letras con rabo (g, p, q...) la tinta baja mas
    pb = ImageFont.truetype(fuente, 200)
    rabo = max(0, pb.getbbox(orig[0], anchor="ls")[3]) / 200 * cuerpo
    base = cajas[0][3] - g - rabo
    arriba = -pb.getbbox("H", anchor="ls")[1] / 200
    base -= (cuerpo - tam) * arriba / 2 if len(lineas) == 1 else 0   # letra mas pequena: centrada en la altura que habia
    base += (len(cajas) - len(lineas)) * paso / 2 if len(cajas) > 1 and not bloque.get("izquierda") else 0
    borde = estilo["contorno"]
    for n, l in enumerate(lineas):
        w = f.getlength(l) / esc
        x = izq + g if bloque.get("izquierda") else (x0 + x1) / 2 - w / 2
        x = max(g, min(x, rgba.shape[1] - w - g))
        kw = {"stroke_width": int(round(g * esc)), "stroke_fill": borde + (255,)} if borde else {}
        dr.text((x * esc, (base + n * paso) * esc), l, font=f, fill=estilo["color"] + (255,), anchor="ls", **kw)


def bloques_ocr(resultados, conf_min: float) -> list[dict]:
    """Lineas del OCR -> bloques. Solo se juntan las que son un mismo parrafo: dos botones seguidos son dos textos."""
    lineas = []
    for box, texto, conf in resultados:
        texto = re.sub(r"\s+", " ", (texto or "")).strip()
        letras = sum(c.isalpha() for c in texto)
        cjk = bool(CJK_RE.search(texto))
        if conf < conf_min or not letras or (letras < 2 and not cjk) or letras < 0.5 * len(texto.replace(" ", "")):
            continue
        if not cjk and (ocr_basura(texto) or not re.search(r"[A-Za-z]{2}", texto)):
            continue
        dx, dy = box[1][0] - box[0][0], box[1][1] - box[0][1]
        if abs(dy) > (0.09 + 0.17 * min(1.0, (max(q[1] for q in box) - min(q[1] for q in box)) / max(1.0, abs(dx)))) * max(1.0, abs(dx)) and abs(dy) > 4:
            continue   # texto inclinado: es un dibujo, no un rotulo
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        alto = max(ys) - min(ys)
        if alto > 1.6 * (max(xs) - min(xs)) or alto < 7:
            continue
        lineas.append({"x0": min(xs), "y0": min(ys), "x1": max(xs), "y1": max(ys), "t": texto,
                       "poly": [[float(p[0]), float(p[1])] for p in box], "lh": max(1.0, alto)})
    lineas.sort(key=lambda l: l["x0"])   # 'Quit' + 'Game': el OCR parte a veces una misma linea
    unidas: list[dict] = []
    for l in lineas:
        for u in unidas:
            h = min(u["lh"], l["lh"])
            if -0.5 * h <= l["x0"] - u["x1"] <= 0.45 * h and abs((l["y0"] + l["y1"]) - (u["y0"] + u["y1"])) < 0.5 * h and max(u["lh"], l["lh"]) < (1.4 if l["x0"] > u["x1"] else 1.8) * h:
                u["t"] += ("" if CJK_RE.search(u["t"][-1]) and CJK_RE.search(l["t"][0]) else " ") + l["t"]
                u["y0"], u["x1"], u["y1"] = min(u["y0"], l["y0"]), l["x1"], max(u["y1"], l["y1"])
                u["poly"] = [[u["x0"], u["y0"]], [u["x1"], u["y0"]], [u["x1"], u["y1"]], [u["x0"], u["y1"]]]
                break
        else:
            unidas.append(l)
    lineas = sorted(unidas, key=lambda l: (l["y0"], l["x0"]))
    bloques: list[dict] = []
    for l in lineas:
        for b in reversed(bloques):
            u = b["ult"]
            h = min(u["lh"], l["lh"])
            hueco = l["y0"] - u["y1"]
            if not -0.35 * h <= hueco <= 0.75 * h or abs(u["lh"] - l["lh"]) > 0.35 * h:
                continue
            izq = abs(u["x0"] - l["x0"]) <= 0.6 * h
            centro = abs((u["x0"] + u["x1"]) - (l["x0"] + l["x1"])) <= 1.2 * h
            ancho = max(b["x1"] - b["x0"], l["x1"] - l["x0"])
            largo = 7 if CJK_RE.search(u["t"]) else 18
            sigue = u["x1"] - u["x0"] >= 0.72 * ancho and len(u["t"]) >= largo or re.search(r"[,\u3001]$", u["t"])
            if (izq or centro) and not re.search(r"[.!?:\u3002\uff01\uff1f]$", u["t"]) and not re.match(r"[A-Z][\w' ]{1,16}:", l["t"]) and (
                    l["t"][:1].islower() or sigue):
                b["x0"], b["x1"], b["y1"] = min(b["x0"], l["x0"]), max(b["x1"], l["x1"]), l["y1"]
                b["t"] += " " + l["t"]
                b["polys"].append(l["poly"])
                b["lineas"].append(l["t"])
                b["ult"] = l
                b["izquierda"] = b["izquierda"] or (izq and not centro)
                break
        else:
            bloques.append({**{k: l[k] for k in ("x0", "y0", "x1", "y1", "t", "lh")}, "polys": [l["poly"]], "lineas": [l["t"]],
                            "ult": l, "izquierda": False})
    for b in bloques:   # columna de rotulos que empiezan en la misma x y no estan centrados entre si: alineados a la izquierda
        for c in bloques:
            if c is not b and abs(b["x0"] - c["x0"]) <= 0.25 * b["lh"] and abs(b["y0"] - c["y0"]) < 6 * b["lh"] and \
                    abs((b["x0"] + b["x1"]) - (c["x0"] + c["x1"])) > 0.8 * b["lh"]:
                b["izquierda"] = True
    return bloques


def igualar_estilos(np, hechos: list) -> None:
    """Los botones de un mismo menu llevan el mismo estilo: lo que se mide mal en uno se corrige con los demas."""
    for b, e in hechos:
        iguales = [f for c, f in hechos if abs(c["lh"] - b["lh"]) <= 0.35 * b["lh"]
                   and max(abs(x - y) for x, y in zip(e["color"], f["color"])) < 40 and bool(f["contorno"]) == bool(e["contorno"])]
        e["negrita"] = sum(f["trazo"] > 0.08 * c["lh"] for c, f in hechos if any(f is g for g in iguales)) * 2 > len(iguales)


# ---------------------------------------------------------------------------- imagenes sueltas, cifradas de RPG Maker y de Godot
_CAB_RPGM = bytes.fromhex("5250474d560000000003010000000000")


def _clave_rpgm(path: Path) -> bytes | None:
    """Clave con la que RPG Maker MV/MZ cifra las imagenes (esta a la vista en data/System.json)."""
    for d in list(path.parents)[:8]:
        s = d / "data" / "System.json"
        if s.is_file():
            try:
                return bytes.fromhex(json.loads(s.read_text(encoding="utf-8-sig")).get("encryptionKey") or "")[:16] or None
            except Exception:
                return None
    return None


def desenvolver_imagen(datos: bytes, ext: str, clave: bytes | None = None):
    """-> (png/webp/jpg, funcion que lo vuelve a envolver) o None. Entiende los .png_/.rpgmvp de RPG Maker y los .stex/.ctex de
    Godot, que por dentro llevan un PNG o un WebP normal."""
    if ext in IMG_CIFRADAS:
        if not clave or len(clave) != 16 or len(datos) < 48:
            return None
        xor = lambda b: bytes(x ^ y for x, y in zip(b, clave))
        dentro = xor(datos[16:32]) + datos[32:]
        if dentro[:8] != b"\x89PNG\r\n\x1a\n" and dentro[:4] != b"RIFF":
            return None
        return dentro, lambda n: datos[:16] + xor(n[:16]) + n[16:]
    if ext == ".stex" and datos[:4] == b"GDST" and len(datos) > 32:   # Godot 3
        fmt, mips, tam = struct.unpack_from("<III", datos, 16)
        if not fmt & (3 << 20) or mips != 1 or 28 + tam != len(datos) or datos[28:32] not in (b"PNG ", b"WEBP"):
            return None
        etiqueta = datos[28:32]
        return datos[32:], lambda n: datos[:24] + struct.pack("<I", len(n) + 4) + etiqueta + n
    if ext == ".ctex" and datos[:4] == b"GST2" and len(datos) > 60:   # Godot 4
        dfmt, _, _, mips, _ = struct.unpack_from("<IHHII", datos, 36)
        tam, = struct.unpack_from("<I", datos, 52)
        if dfmt not in (1, 2) or mips != 0 or 56 + tam != len(datos):
            return None
        return datos[56:], lambda n: datos[:52] + struct.pack("<I", len(n)) + n
    if ext in IMG_EXTS:
        return datos, lambda n: n
    return None


# ---------------------------------------------------------------------------- que imagenes merece la pena mirar
_IDIOMA_IMG_RE = re.compile(r"(?:^|[_\-. /\\])(?:jp|ja|jpn|japanese|cn|zh|chs|cht|tw|hk|chinese|zh[_-]\w+|ko|kr|korean|ru|rus|russian|"
                            r"th|thai|fr|french|de|ger|german|it|ita|italian|pt|ptbr|portuguese|vn|es|esp|spanish)(?=$|[_\-. /\\])", re.I)
_NO_IMG_RE = re.compile(r"logo|^(?:game|demo|main)?[ _-]?title[ _-]?(?:screen|bg|img|image|back|name)?[ _-]?\d*$|normal ?map|_nrm\b|_n$|height|rough|metal|emissi|specular|particle|noise|cursor|flare|smoke|cubemap|"
                        r"skybox|icon[ _-]?set|made[ _-]?with|powered[ _-]?by|patreon|subscribe|discord|steam|itch|unity|splash|watermark", re.I)
_UI_IMG_RE = re.compile(r"btn|button|menu|title|\bui\b|^ui|_ui|gui|teach|tutor|help|guide|start|continue|new_?game|load|save|option|setting|"
                        r"exit|quit|back|label|sign|text|word|banner|panel|window|dialog|popup|notice|tip|shop|quest|gallery|config|"
                        r"[_\-. /](?:en|eng|english)(?=$|[_\-. /])|按鈕|按钮|選單|菜单|標題|标题|底$|タイトル|メニュー|ボタン", re.I)
_DIR_IMG_NO = {"characters", "faces", "tilesets", "sv_actors", "sv_enemies", "enemies", "battlebacks1", "battlebacks2", "animations", "effects",
               "icon", "locales", "swiftshader", "backup"}
_PALABRAS_UI = set("""start new game load save continue exit quit settings options option config back return menu title yes no cancel confirm close next
previous skip auto log history gallery replay scene scenes music sound volume voice speed text window fullscreen language credits about help page
one two three day time morning noon afternoon evening night week monday tuesday wednesday thursday friday saturday sunday work home house room
bathroom kitchen bedroom toilet hallway backyard garden school street park shop store mall buy sell gift give item items bag inventory money gold
price energy stress health stamina affection level quest quests task tasks status stats skill skills attack defense win lose lost victory defeat retry
restart resume pause play stop open the and you your are for with not this that from have has can will what who how when all more less good bad love
like girl boy sister brother mother father friend housework cook clean sleep wait talk look take use eat drink go going to of in on at is it be do my
me we he she they was were there here just only also every ending endings unlock locked unlocked chapter part end purchase purchased successful success
failed failure not enough prepared cleanliness dinner lunch breakfast instructions tutorial press click any key button select choose name enter
warning error loading please expired empty full slot slots delete reset default apply accept decline ok high low normal easy hard mode""".split())
ROTULOS_IMG = {   # rotulos de menu: siempre igual y cortos, para que quepan en el boton
    "start the game": "Empezar partida", "start game": "Empezar partida", "start": "Empezar", "new game": "Nueva partida", "play": "Jugar",
    "load game": "Cargar partida", "load": "Cargar", "save game": "Guardar partida", "save": "Guardar", "save data": "Partidas", "continue": "Continuar",
    "resume": "Continuar", "cg replay": "Ver CG", "replay": "Repetir", "gallery": "Galería", "cg gallery": "Galería", "scene replay": "Ver escenas",
    "environment settings": "Ajustes", "settings": "Ajustes", "setting": "Ajustes", "options": "Opciones", "option": "Opciones", "config": "Ajustes",
    "exit game": "Salir", "exit": "Salir", "quit": "Salir", "quit game": "Salir", "end game": "Salir", "return": "Volver", "back": "Volver",
    "main menu": "Menú principal", "menu": "Menú", "title": "Título", "skip": "Saltar", "auto": "Auto", "log": "Historial", "game log": "Historial",
    "history": "Historial", "yes": "Sí", "no": "No", "cancel": "Cancelar", "confirm": "Confirmar", "close": "Cerrar", "next": "Siguiente",
    "previous": "Anterior", "prev": "Anterior", "credits": "Créditos", "help": "Ayuda", "language": "Idioma", "restart": "Reiniciar",
    "retry": "Reintentar", "pause": "Pausa", "delete": "Borrar", "page one": "Página 1", "page two": "Página 2", "expired": "Caducado",
    "locked": "Bloqueado", "loading": "Cargando", "loading...": "Cargando...", "now loading": "Cargando", "game over": "Fin de la partida",
    "victory": "Victoria", "defeat": "Derrota", "day": "Día", "time": "Hora", "money": "Dinero", "items": "Objetos", "item": "Objetos",
    "work": "Trabajar", "purchase successful!": "¡Compra realizada!", "not purchased": "Sin comprar", "instructions": "Instrucciones",
}


def vocabulario_juego(ctx: Ctx) -> Counter:
    """Palabras inglesas del propio juego (con cuanto salen): sirven para saber si lo que lee el OCR es ingles de verdad."""
    c: Counter = Counter()
    for k in ctx.cache:
        if isinstance(k, str) and not CJK_RE.search(k):
            c.update(re.findall(r"[a-z]{2,}", k.lower()))
    for w in _PALABRAS_UI:
        c[w] += 20
    return Counter({w: n for w, n in c.items() if n >= 2})


def separar_pegadas(t: str, voc) -> str:
    """'Notprepared' -> 'Not prepared': el OCR se come espacios. Solo si todos los trozos son palabras conocidas."""
    def partir(m):
        w = m.group(0)
        b = w.lower()
        if len(b) < 6 or b in voc:
            return w
        mejor: list = [(0.0, [])] + [None] * len(b)
        for i in range(1, len(b) + 1):
            for j in range(max(0, i - 14), i):
                p = b[j:i]
                if mejor[j] is None or p not in voc or (len(p) == 2 and p not in _DOS_LETRAS):
                    continue
                n = mejor[j][0] + (1.6 if len(p) == 2 else 1.0)
                if mejor[i] is None or n < mejor[i][0]:
                    mejor[i] = (n, mejor[j][1] + [(j, i)])
        fin = mejor[len(b)]
        if not fin or not 1 < len(fin[1]) <= 6:
            return w
        return " ".join(w[a:c] for a, c in fin[1])
    t = re.sub(r"[A-Za-z]+", partir, t)
    return re.sub(r"([a-z]{2}'s)(?=[A-Z])", r"\1 ", re.sub(r"([,!?:;])(?=[A-Za-z])", r"\1 ", t))


_DOS_LETRAS = {"to", "of", "in", "on", "at", "is", "it", "be", "do", "my", "me", "we", "he", "or", "if", "so", "up", "as", "by", "an", "am", "us", "no", "go"}


def _aciertos(t: str, voc) -> int:
    return sum(w in voc for w in re.findall(r"[a-z]{3,}", t.lower()))


def _traducible_img(b: dict, voc, cjk: bool) -> bool:
    t = b["t"]
    if CJK_RE.search(t):
        return cjk
    if t.lower() in ROTULOS_IMG:
        return ROTULOS_IMG[t.lower()].lower() != t.lower()
    return bool(necesita_traduccion(t, FMT_NONE))


class BuscadorImagenes:
    """Elige las imagenes con texto en ingles sin tener que mirarlas todas a fondo. De los fotogramas de una animacion
    (nombre + numero, mismo tamano) mira unos pocos; si ninguno lleva texto, se salta la serie."""

    def __init__(self, np, cv2, Image, reader, voc, conf: float, cjk: bool, minutos: float):
        self.np, self.cv2, self.Image, self.reader = np, cv2, Image, reader
        self.voc, self.conf, self.cjk = voc, conf, cjk
        self.fin = time.monotonic() + minutos * 60
        self.miradas = 0
        self.sin_tiempo = False
        self.aviso = time.monotonic() + 20

    @staticmethod
    def descartada(nombre: str, ruta: str = "") -> bool:
        return bool(TEX_PELIGROSAS_RE.search(nombre) or _NO_IMG_RE.search(nombre) or _IDIOMA_IMG_RE.search(nombre)
                    or (ruta and _IDIOMA_IMG_RE.search(re.sub(r"\.\w{2,5}$", "", ruta))))

    def elegir(self, candidatas: list[dict], cargar, guardar) -> set:
        """candidatas: {clave, nombre, ruta, w, h}. cargar(c) -> RGBA. guardar(c, rgba) se llama con las elegidas.
        Devuelve las claves ya vistas (las que faltan por falta de tiempo no estan)."""
        np = self.np
        vistas: set = set()
        series: dict = {}
        for c in candidatas:
            series.setdefault((re.sub(r"\d+", "#", c["nombre"]), c["w"], c["h"]), []).append(c)
        orden = sorted(series.values(), key=lambda g: (not _UI_IMG_RE.search(g[0]["ruta"] or g[0]["nombre"]), len(g)))
        total = sum(map(len, orden))
        for grupo in orden:
            muestra = grupo
            if len(grupo) > 12 and len({c["nombre"] for c in grupo}) > 0.5 * len(grupo):
                paso = len(grupo) / min(12, max(6, len(grupo) // 10))
                muestra = [grupo[int(i * paso)] for i in range(int(len(grupo) / paso))]
            hallados = self._mirar(muestra, cargar, vistas)
            if len(muestra) < len(grupo):
                if hallados:
                    ya = {id(c) for c in muestra}
                    hallados += self._mirar([c for c in grupo if id(c) not in ya], cargar, vistas)
                elif not self.sin_tiempo:
                    vistas.update(c["clave"] for c in grupo)
            # variantes con el mismo nombre (una por idioma): se traduce la que esta en ingles, no las demas
            por_nombre: dict = {}
            for h in hallados:
                por_nombre.setdefault(h[0]["nombre"], []).append(h)
            for hs in por_nombre.values():
                en = [h for h in hs if h[2] > 0]
                seguros = sum(h[3] for h in hs)
                for c, rgba, n, seguro in en or hs:
                    if n > 0 or seguro and seguros == 1 or n < 0:
                        guardar(c, rgba)
            if self.sin_tiempo:
                break
            if time.monotonic() > self.aviso:
                self.aviso = time.monotonic() + 20
                print(f"     ...{len(vistas)}/{total} imagenes repasadas", flush=True)
        return vistas

    def _mirar(self, lista: list, cargar, vistas: set) -> list:
        res = []
        for c in lista:
            if time.monotonic() > self.fin:
                self.sin_tiempo = True
                break
            try:
                rgba = cargar(c)
                r = self.mirar(rgba) if rgba is not None else None
            except (KeyboardInterrupt, MemoryError):
                raise
            except Exception:
                r = None
            self.miradas += 1
            vistas.add(c["clave"])
            if r:
                res.append((c, rgba, *r))
        return res

    def mirar(self, rgba):
        """-> (palabras inglesas reconocidas, lectura muy segura) o None si no hay texto que traducir. -1 = texto japones/chino."""
        np = self.np
        a = rgba[..., 3]
        if a.max() < 40:
            return None
        rgb = _componer(np, rgba)
        if rgb.max() - rgb.min() < 25 or (hasattr(self.reader, "hay_texto") and not self.reader.hay_texto(rgb, self.cv2)):
            return None
        lect = self.reader.readtext(rgb)
        bl = [b for b in bloques_ocr(lect, self.conf) if _traducible_img(b, self.voc, self.cjk)]
        if not bl:
            return None
        if any(CJK_RE.search(b["t"]) for b in bl):
            return -1, False
        n = sum(_aciertos(separar_pegadas(b["t"], self.voc), self.voc) for b in bl)
        # ilustracion a pantalla completa: hace falta algo mas que una palabra suelta (un cartel del decorado no se toca)
        if rgba.shape[0] * rgba.shape[1] > 600_000 and a.min() > 200 and n < 3:
            return None
        seguro = all(q >= 0.97 for _, t, q in lect if re.search(r"[A-Za-z]{3}", t or "")) and any(len(b["t"]) >= 5 for b in bl)
        return n, seguro


IMG_AUTO = 1   # version de la busqueda: al subirla se vuelven a mirar las imagenes


def _paquetes_unity(base: Path) -> list[Path]:
    return [p for p in iter_files(base, UNITY_EXTS | {".ab", ""})
            if es_paquete_unity(p) and not any(part.endswith(SUFIJO_UNITY) for part in p.parts)]


def buscar_en_unity(base: Path, args, bus: BuscadorImagenes) -> list[Path]:
    """Saca de los paquetes de Unity SOLO las texturas con texto en ingles (a <paquete>_omnibus/textures) y las apunta en el manifiesto."""
    salida: list[Path] = []
    UnityPy = None
    for asset in _paquetes_unity(base):
        out = asset.with_name(asset.name + SUFIJO_UNITY)
        mp = out / "manifiesto.json"
        man = {"asset": str(asset), "hecho": [], "entradas": [], "tam_origen": asset.stat().st_size}
        if mp.exists():
            try:
                man = {**json.loads(mp.read_text(encoding="utf-8")), "asset": str(asset)}
            except Exception:
                continue
        est = man.get("imagenes") or {}
        if est.get("v") != IMG_AUTO:
            est = {"v": IMG_AUTO, "completo": False, "vistas": []}
        salida += [out / e["file"] for e in man["entradas"] if e["tipo"] == "Texture2D" and (out / e["file"]).is_file()]
        if est["completo"] or bus.sin_tiempo:
            continue
        UnityPy = UnityPy or _unitypy()
        if UnityPy is None:
            return salida
        env = objs = None
        try:
            env = UnityPy.load(str(asset))
            if _paquete_ilegible(env):
                raise ValueError("no se ha podido leer ningun objeto")
            ents, ya = _Entradas(man["entradas"]), set(est["vistas"])
            cands, objs, esqueletos = [], {}, set()
            for o in env.objects:
                try:
                    t = o.type.name
                    if t == "TextAsset":
                        if ".atlas" in (o.peek_name() or ""):
                            s = o.read().m_Script
                            esqueletos.update(x[:-4] for x in re.findall(r"^(.+\.png)\s*$", s if isinstance(s, str) else "", re.M))
                    elif t == "Texture2D":
                        d = o.read()
                        w, h, nombre = int(d.m_Width), int(d.m_Height), str(d.m_Name or "")
                        cab = getattr(o.assets_file, "name", "")
                        clave = f"{cab}|{o.path_id}"
                        try:
                            ruta = str(o.container or "")
                        except Exception:
                            ruta = ""
                        if clave in ya or w < 48 or h < 16 or max(w, h) > 4096 or bus.descartada(nombre, ruta) or textura_peligrosa(d):
                            continue
                        objs[clave] = o
                        cands.append({"clave": clave, "nombre": nombre, "ruta": ruta, "w": w, "h": h, "cab": cab, "pid": o.path_id})
                except Exception:
                    continue
            cands = [c for c in cands if c["nombre"] not in esqueletos]
            if cands:
                print(f"  [unity] {asset.name}: buscando texto en {len(cands)} imagenes...", flush=True)

            def cargar(c):
                return bus.np.array(objs[c["clave"]].read().image.convert("RGBA"))

            def guardar(c, rgba):
                nombre = re.sub(r"[^\w.\-]+", "_", c["nombre"] or "tex")[:60]
                ent = ents.buscar("Texture2D", c["pid"], c["cab"])
                rel = ent["file"] if ent else ents.libre(f"textures/{c['pid']}_{nombre}.png")
                f = out / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                bus.Image.fromarray(rgba).save(f, format="PNG")
                huella = sha1_archivo(f)
                if ent:
                    ent.update(cab=c["cab"], sha1=huella, inyectado=huella)
                else:
                    ents.poner({"tipo": "Texture2D", "id": c["pid"], "cab": c["cab"], "file": rel, "sha1": huella, "inyectado": huella})
                salida.append(f)
            vistas = bus.elegir(cands, cargar, guardar) if cands else set()
            est["completo"] = not bus.sin_tiempo
            est["vistas"] = [] if est["completo"] else sorted(ya | vistas)
            man["imagenes"] = est
            out.mkdir(exist_ok=True)
            escritura_atomica(mp, json.dumps(man, ensure_ascii=False, indent=1).encode("utf-8"))
        except (KeyboardInterrupt, OllamaCaido):
            raise
        except Exception as e:   # MemoryError incluido: el texto no depende de esto
            OMITIDOS.add(str(asset))
            print(f"     no se han podido mirar las imagenes de {asset.name}: {type(e).__name__}: {e}")
        finally:
            env = objs = None
            gc.collect()
    return salida


def _abrir_rgba(np, Image, datos: bytes):
    with Image.open(io.BytesIO(datos)) as im:
        if getattr(im, "n_frames", 1) > 1 or im.width < 48 or im.height < 16 or max(im.size) > 4096:
            return None
        return np.array(im.convert("RGBA"))


def buscar_en_godot(base: Path, args, bus: BuscadorImagenes) -> list[Path]:
    """Lo mismo con las imagenes importadas de un .pck de Godot: las que llevan ingles se dejan en <juego>.pck_godot/_texturas."""
    salida: list[Path] = []
    for pck in iter_files(base, {".pck"}):
        proyecto = pck.with_name(pck.name + SUFIJO_GODOT)
        mp = proyecto / "manifiesto.json"
        if any(x.endswith(SUFIJO_GODOT) for x in pck.relative_to(base).parts[:-1]) or not mp.is_file():
            continue
        try:
            man = json.loads(mp.read_text(encoding="utf-8"))
            tex = man.setdefault("texturas", {})
            salida += [proyecto / r for r in tex if (proyecto / r).is_file()]
            est = man.get("imagenes") or {}
            if est.get("v") != IMG_AUTO:
                est = {"v": IMG_AUTO, "completo": False, "vistas": []}
            if est["completo"] or bus.sin_tiempo:
                continue
            paq = Pck(pck)
            ya, cands = set(est["vistas"]) | set(tex.values()), []
            for e in paq.entradas:
                ext = os.path.splitext(e["n"])[1].lower()
                nombre = re.sub(r"\.(?:png|webp|jpe?g)(?:-[0-9a-f]{32}.*)?$", "", e["n"].rsplit("/", 1)[-1], flags=re.I)
                if ext not in (".stex", ".ctex", ".png", ".webp") or e["n"] in ya or not 300 < e["tam"] < 40 << 20 or bus.descartada(nombre):
                    continue
                cands.append({"clave": e["n"], "nombre": nombre, "ruta": nombre, "w": 0, "h": 0, "ext": ext})
            print(f"  [godot] {pck.name}: buscando texto en {len(cands)} imagenes...", flush=True)

            def cargar(c):
                d = desenvolver_imagen(paq.leer(c["clave"]), c["ext"])
                return _abrir_rgba(bus.np, bus.Image, d[0]) if d else None

            def guardar(c, rgba):
                rel = f"_texturas/{hashlib.sha1(c['clave'].encode()).hexdigest()[:10]}_{re.sub(r'[^A-Za-z0-9_-]+', '_', c['nombre'])[:50]}{c['ext']}"
                f = proyecto / rel
                f.parent.mkdir(exist_ok=True)
                f.write_bytes(paq.leer(c["clave"]))
                tex[rel] = c["clave"]
                salida.append(f)
            vistas = bus.elegir(cands, cargar, guardar)
            est["completo"] = not bus.sin_tiempo
            est["vistas"] = [] if est["completo"] else sorted(set(est["vistas"]) | vistas)
            man["imagenes"] = est
            escritura_atomica(mp, json.dumps(man, ensure_ascii=False, indent=1).encode("utf-8"))
        except (KeyboardInterrupt, OllamaCaido):
            raise
        except Exception as e:
            OMITIDOS.add(str(pck))
            print(f"     no se han podido mirar las imagenes de {pck.name}: {type(e).__name__}: {e}")
    return salida


def buscar_sueltas(base: Path, args, bus: BuscadorImagenes) -> list[Path]:
    """Imagenes sueltas en la carpeta (RPG Maker, Ren'Py...). RPG Maker: solo menus y dibujos, no personajes ni mapas."""
    reg_path = base / REG_IMG_AUTO
    try:
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        reg = reg if reg.get("v") == IMG_AUTO else {}
    except Exception:
        reg = {}
    vistas = reg.setdefault("vistas", {})   # ruta -> tamano:fecha:1 si lleva texto
    reg["v"] = IMG_AUTO
    cands, salida = [], []
    for p in iter_files(base, IMG_EXTS | IMG_CIFRADAS):
        rel = p.relative_to(base).as_posix()
        partes = [x.lower() for x in rel.split("/")[:-1]]
        if any(x.endswith((SUFIJO_UNITY, SUFIJO_GODOT)) or x in _DIR_IMG_NO or x.startswith("backup") for x in partes) or bus.descartada(p.stem, rel):
            continue
        s = p.stat()
        marca = f"{s.st_size}:{s.st_mtime_ns}"
        v = vistas.get(rel, "")
        if v.startswith(marca):
            if v.endswith(":1"):
                salida.append(p)
            continue
        if s.st_size >= 300:
            cands.append({"clave": rel, "nombre": p.stem, "ruta": rel, "w": 0, "h": 0, "p": p, "marca": marca})
    if not cands:
        return salida
    print(f"  Buscando texto en {len(cands)} imagenes sueltas...", flush=True)
    por_clave = {c["clave"]: c for c in cands}
    claves: dict = {}

    def cargar(c):
        p = c["p"]
        ext = p.suffix.lower()
        if ext in IMG_CIFRADAS and p.parent not in claves:
            claves[p.parent] = _clave_rpgm(p)
        d = desenvolver_imagen(p.read_bytes(), ext, claves.get(p.parent))
        return _abrir_rgba(bus.np, bus.Image, d[0]) if d else None
    con_texto = []
    hechas = bus.elegir(cands, cargar, lambda c, rgba: con_texto.append(c["clave"]))
    for k in hechas:
        vistas[k] = por_clave[k]["marca"]
    for k in con_texto:
        vistas[k] = por_clave[k]["marca"] + ":1"
        salida.append(por_clave[k]["p"])
    escritura_atomica(reg_path, json.dumps(reg, ensure_ascii=False).encode("utf-8"))
    return salida


def _apuntar_sueltas(base: Path, cambiadas: list) -> None:
    """Las imagenes recien traducidas han cambiado de fecha: se apunta la nueva para no volver a mirarlas."""
    try:
        reg = json.loads((base / REG_IMG_AUTO).read_text(encoding="utf-8"))
        for p, rel in cambiadas:
            if rel in reg["vistas"]:
                reg["vistas"][rel] = f"{p.stat().st_size}:{p.stat().st_mtime_ns}:1"
        escritura_atomica(base / REG_IMG_AUTO, json.dumps(reg, ensure_ascii=False).encode("utf-8"))
    except (OSError, ValueError, KeyError):
        pass


def procesar_imagen(path: Path, ctx: Ctx, reader, libs: dict, fuente: tuple, dry: bool) -> str:
    """Devuelve 'sin_texto', 'traducida' o 'fallo'."""
    np, cv2, Image, ImageDraw, ImageFont = libs["np"], libs["cv2"], libs["Image"], libs["ImageDraw"], libs["ImageFont"]
    args, voc = ctx.args, libs.get("voc") or Counter()
    raw = path.read_bytes()
    ext = path.suffix.lower()
    env = desenvolver_imagen(raw, ext, _clave_rpgm(path) if ext in IMG_CIFRADAS else None)
    if env is None:
        return "sin_texto"
    dentro, envolver = env
    with Image.open(io.BytesIO(dentro)) as im:
        formato = im.format
        if getattr(im, "n_frames", 1) > 1 or im.width < 48 or im.height < 16:
            return "sin_texto"
        im.load()
        tenia_alfa = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
        rgba = np.array(im.convert("RGBA"))
    bloques = [b for b in bloques_ocr(reader.readtext(_componer(np, rgba)), args.ocr_conf) if _traducible_img(b, voc, libs.get("cjk", True))]
    if not bloques:
        return "sin_texto"
    for b in bloques:
        b["src"] = separar_pegadas(b["t"], voc) if voc else b["t"]
    textos = [b["src"] for b in bloques]
    print(f"   {path.name}: {len(bloques)} textos -> " + " | ".join(t[:40] for t in textos[:4]))
    fijos = {t: ROTULOS_IMG[t.lower()] for t in textos if t.lower() in ROTULOS_IMG and t not in ctx.mem.propias
              and not any(k.lower() == t.lower() for k in ctx.mem.glos)}
    pend = [(i, t) for i, t in enumerate(textos) if t not in ctx.cache and t not in fijos]

    def get_ctx(a, b):
        return [t[:CTX_CHARS] for t in textos[max(0, a - CTX_ANTES):a]], [t[:CTX_CHARS] for t in textos[b + 1:b + 1 + CTX_DESPUES]]

    if pend:
        fallos = traducir_items(ctx, pend, FMT_NONE, get_ctx, path.name, extra_guia=NOTA_OCR)
        for t, m in fallos.items():
            ctx.log.append(f"{path.name}\timagen: {m}\t{t[:120]}")
    hechos = []
    for b in bloques:
        t = fijos.get(b["src"]) or ctx.cache.get(b["src"])
        if not t or t.strip().lower() == b["src"].strip().lower():
            continue
        t = " ".join(t.split())
        if b["src"].isupper():
            t = t.upper()
        estilo = borrar_bloque(cv2, np, rgba, b, getattr(reader, "leer_linea", None))
        if estilo is None:
            ctx.log.append(f"{path.name}\timagen: no se separa la letra del dibujo, se deja como estaba\t{b['src'][:120]}")
            continue
        hechos.append((b, estilo, t))
    if not hechos:
        return "fallo"
    igualar_estilos(np, [(b, e) for b, e, _ in hechos])
    alto, ancho = rgba.shape[:2]
    esc = 3 if alto * ancho <= 2_500_000 else 2 if alto * ancho <= 9_000_000 else 1
    capa = Image.new("RGBA", (ancho * esc, alto * esc), (0, 0, 0, 0))
    dr = ImageDraw.Draw(capa)
    for b, e, t in hechos:
        otros = [c for x in bloques if x is not b for c in [(x["x0"], x["y0"], x["x1"], x["y1"])]]
        escribir_bloque(np, ImageFont, dr, t, b, e, fuente, rgba, otros, esc)
    final = Image.fromarray(rgba)
    if esc > 1:   # se reduce con el color premultiplicado: si no, sale un borde oscuro en las letras
        capa = capa.convert("RGBa").resize((ancho, alto), Image.Resampling.BOX).convert("RGBA")
    final.alpha_composite(capa)
    if formato == "JPEG" or not tenia_alfa:
        final = final.convert("RGB")
    sal = io.BytesIO()
    kw = {"quality": 95} if formato == "JPEG" else {"lossless": True} if formato == "WEBP" else {}
    final.save(sal, format=formato or "PNG", **kw)
    nuevo = envolver(sal.getvalue())
    chk = desenvolver_imagen(nuevo, ext, _clave_rpgm(path) if ext in IMG_CIFRADAS else None)
    if chk is None:
        return "fallo"
    with Image.open(io.BytesIO(chk[0])) as im:
        im.load()
        if im.size != (ancho, alto):
            return "fallo"
    hacer_backup(path, raw, args)
    escritura_atomica(path, nuevo)
    return "traducida"


def hay_imagenes(base: Path, args) -> bool:
    return bool(next(iter(iter_files(base, IMG_EXTS | IMG_CIFRADAS | {".pck"})), None) or (args.unity != "no" and _paquetes_unity(base)))


def fase_imagenes(base: Path, args, ctx: Ctx, dry: bool) -> dict:
    """FASE 3. Sin --imagenes busca sola las imagenes con texto en ingles; con --imagenes las mira todas."""
    stats = {"traducida": 0, "sin_texto": 0, "fallo": 0, "saltadas": 0}
    auto = not args.imagenes
    if auto and dry:
        print("  (se buscarian las imagenes con texto en ingles)")
        return stats
    if auto and not hay_imagenes(base, args):
        print("  (no hay imagenes)")
        return stats
    archivos = [] if auto else [p for p in iter_files(base, IMG_EXTS | IMG_CIFRADAS)
                                if not args.solo or args.solo.lower() in p.name.lower()]
    pcks = [] if auto else iter_files(base, {".pck"})   # con --imagenes, dentro de un .pck de Godot tambien se buscan solas
    if dry or not (auto or archivos or pcks):
        print(f"  {len(archivos)} imagenes")
        return stats
    rapid = args.ocr_motor == "rapid"
    if not permisos_imagenes(args):
        return stats
    if not all(asegurar_paquete(pp, mm) for pp, mm in (("pillow", "PIL"), ("numpy", "numpy"), ("opencv-python", "cv2"))):
        return stats
    import numpy as np
    import cv2
    from PIL import Image, ImageDraw, ImageFont
    fuente = localizar_fuente(args.fuente)
    if not fuente:
        print("  No encuentro ninguna fuente TrueType (arial.ttf / segoeui.ttf). Usa --fuente ruta.ttf")
        return stats
    if rapid:
        if not asegurar_paquete("onnxruntime", "onnxruntime", "motor del OCR") or not (
                asegurar_paquete("rapidocr", "rapidocr", "ligero, sin PyTorch")
                or asegurar_paquete("rapidocr-onnxruntime", "rapidocr_onnxruntime", "ligero, sin PyTorch")):
            return stats
        try:
            reader = LectorRapid()
            print("  OCR RapidOCR (ingles/chino/japones) en CPU")
        except Exception as e:
            print(f"  No se pudo cargar RapidOCR: {e}")
            return stats
    else:
        if not asegurar_paquete("easyocr", "easyocr", "descarga grande, solo la primera vez"):
            return stats
        try:
            reader = cargar_ocr([x.strip() for x in args.ocr_idiomas.split(",") if x.strip()], args.cpu)
        except ImportError as e:
            print(f"  No se pudo cargar easyocr: {e}")
            return stats
    if rapid and abs(args.ocr_conf - 0.4) < 1e-9:
        args.ocr_conf = 0.9 if auto else 0.75   # RapidOCR da confianzas altas al texto real: 0.4 deja pasar demasiada basura
    voc = vocabulario_juego(ctx)
    claves = [k for k in ctx.cache if isinstance(k, str)]
    cjk = not auto or bool(claves) and sum(bool(CJK_RE.search(k)) for k in claves) > 0.5 * len(claves)   # juego en japones o chino
    if auto or pcks:
        bus = BuscadorImagenes(np, cv2, Image, reader, voc, args.ocr_conf, cjk, max(1.0, args.minutos_imagenes))
        if any(p.stat().st_size > 1 << 30 for p in iter_files(base, UNITY_EXTS)):   # paquete enorme: hace falta la RAM
            liberar_ollama(args.url, [args.model, args.modelo_respaldo, args.modelo_revisor])
        for buscar in (buscar_sueltas, buscar_en_unity, buscar_en_godot) if auto else (buscar_en_godot,):
            if buscar is not buscar_en_unity or args.unity != "no":
                archivos += buscar(base, args, bus)
        archivos = [p for p in archivos if not args.solo or args.solo.lower() in p.name.lower()]
        if bus.sin_tiempo:
            stats["faltan"] = True
            print(f"  Se ha llegado al limite de {args.minutos_imagenes:g} minutos buscando: las que faltan se miran la proxima vez "
                  "(se cambia con --minutos-imagenes).")
    reg_path = base / REG_IMG
    registro: dict = {}
    if reg_path.exists():
        try:
            registro = json.loads(reg_path.read_text(encoding="utf-8"))
        except Exception:
            registro = {}
    pendientes = []
    for p in archivos:
        rel = str(p.relative_to(base)).replace("\\", "/")
        r = registro.get(rel)
        if r and r.get("sha") == sha1_archivo(p) and not (r.get("estado") == "fallo" and args.reintentar_todo):
            stats["saltadas"] += 1
        else:
            pendientes.append((p, rel))
    if args.max_imagenes:
        pendientes = pendientes[: args.max_imagenes]
    print(f"  {len(archivos)} imagenes{' con texto en ingles' if auto and not cjk else ''}, {len(pendientes)} por hacer "
          f"({stats['saltadas']} ya revisadas)")
    libs = {"np": np, "cv2": cv2, "Image": Image, "ImageDraw": ImageDraw, "ImageFont": ImageFont, "voc": voc, "cjk": cjk or not auto}
    t0 = time.time()
    cambiadas: list = []
    try:
        for n, (p, rel) in enumerate(pendientes, 1):
            fr0 = ctx.tr.fallos_red
            try:
                estado = procesar_imagen(p, ctx, reader, libs, fuente, dry)
            except (KeyboardInterrupt, OllamaCaido):
                raise
            except Exception as e:
                estado = "fallo"
                ctx.log.append(f"{p.name}\timagen: error {e}\t")
                print(f"   {p.name}: error {e}")
            stats[estado] += 1
            if auto and estado == "traducida":
                cambiadas.append((p, rel))
            if ctx.tr.fallos_red == fr0:   # si fallo Ollama y no la imagen, se reintenta la proxima vez
                k = 1 + (registro.get(rel) or {}).get("n", 0) if estado == "fallo" else 0
                registro[rel] = {"sha": sha1_archivo(p) if estado != "fallo" or k >= 2 else "", "estado": estado, "n": k}
            if n % 25 == 0:
                escritura_atomica(reg_path, json.dumps(registro).encode("utf-8"))
                print(f"  ... {n}/{len(pendientes)} imagenes ({time.time() - t0:.0f}s)")
    finally:
        escritura_atomica(reg_path, json.dumps(registro).encode("utf-8"))
        _apuntar_sueltas(base, cambiadas)
    return stats


# ============================================================================ preparacion previa (--preparar)
PREPARACION = "preparacion.sugerida.txt"
_HONOR_JA = r"(?:さん|ちゃん|くん|君|様|さま|先輩|先生|殿|たん)"
NOMBRE_JA_RE = re.compile(r"([\u4e00-\u9fff\u30a0-\u30ffー]{2,6})(?=" + _HONOR_JA + ")")
KATAKANA_RE = re.compile(r"[\u30a0-\u30ffー]{3,}")


def _json_dict(crudo: str) -> dict:
    for intento in (crudo, (re.search(r"\{.*\}", crudo or "", re.S) or [""])[0]):
        try:
            r = json.loads(intento)
            if isinstance(r, dict):
                return r
        except Exception:
            continue
    return {}


def preparar_juego(archivos: list, ctx: Ctx) -> None:
    """Paso previo: lee el juego, pide al modelo un resumen (genero, tono, ambientacion) y, si el original es japones/chino/
    coreano, una propuesta de romanizacion de los nombres y terminos que mas se repiten. Lo deja en
    preparacion.sugerida.txt para que lo REVISES y copies a contexto.txt / glosario.txt. No traduce ni toca el juego."""
    inv = ctx.inversa()
    textos: list[str] = []
    hablantes: Counter = Counter()
    vistos: set[str] = set()
    for p, h, _ in archivos:
        try:
            bak = ultima_copia(p)
            parsed = h.parse(bak.read_bytes() if bak.exists() else p.read_bytes(), p)
        except Exception:
            continue
        if not parsed:
            continue
        quien = getattr(parsed, "quien", None) or []
        for ti, t in enumerate(parsed.textos):
            t = inv.get(t, t)
            limpio = h.fmt.sin(t).strip()
            if ti < len(quien) and quien[ti] and quien[ti] not in ("Nar", "Narrator"):
                hablantes[quien[ti]] += 1
            if limpio in vistos or not necesita_traduccion(t, h.fmt):
                continue
            vistos.add(limpio)
            textos.append(limpio)
    if not textos:
        print("  --preparar: no hay textos por traducir; nada que preparar.")
        return
    idi = idioma_de(textos[:300])
    n, lim = (28, 90) if idi != "en" else (36, 170)
    paso = max(1, len(textos) // n)
    muestra = [t[:lim] for t in textos[::paso][:n]]
    # el modelo general (no un traductor puro) es quien entiende instrucciones
    modelo = ctx.tr.modelo if not es_translategemma(ctx.tr.modelo) else (ctx.tr.respaldo or ctx.tr.modelo)
    print(f"  Preparando con {modelo}: {len(textos)} textos ({NOMBRE_IDIOMA[idi]}), muestra de {len(muestra)}...")

    prompt = ("Below are sample lines, in story order, from a visual novel / game script (source language: "
              f"{NOMBRE_IDIOMA[idi]}). Write, in Spanish from Spain and in at most 4 short sentences, a description for a "
              "translator: genre and setting, era, tone and register of the dialogue (formal, colloquial, vulgar, childish, "
              "archaic...), who narrates, and anything that affects how it should be translated. Do not translate or quote "
              "the lines, do not judge them and do not censor. Output ONLY the description.\n\nLINES:\n"
              + "\n".join("- " + m for m in muestra))
    resumen = re.sub(r"\s+", " ", ctx.tr._llamar(prompt, False, 120, 0.3, modelo, sin_system=True)).strip()

    sugeridos: dict[str, str] = {}
    if idi != "en":  # en ingles los nombres ya se detectan solos; en japones hay que proponer su romanizacion
        cand: Counter = Counter()
        for t in textos:
            for m in NOMBRE_JA_RE.finditer(t):
                cand[m.group(1)] += 1
            for m in KATAKANA_RE.finditer(t):
                cand[m.group(0)] += 1
        for nom, c in hablantes.items():
            if CJK_RE.search(nom):
                cand[nom] += c
        terminos = [w for w, c in cand.most_common(60) if c >= 3][:40]
        if terminos:
            p2 = (f"These are recurring terms from a game script (source language: {NOMBRE_IDIOMA[idi]}). For each one: if it "
                  "is a person or place name, give its romanization in Latin letters without macrons (Hepburn for Japanese); "
                  "if it is an ordinary word or a loanword, give its short Spanish (Spain) translation. Return ONLY a JSON "
                  "object mapping each term to its suggestion.\n\n" + json.dumps(terminos, ensure_ascii=False))
            res = _json_dict(ctx.tr._llamar(p2, True, 180, 0.1, modelo, sin_system=True))
            sugeridos = {k: v.strip() for k, v in res.items() if k in terminos and isinstance(v, str) and v.strip()
                         and "=" not in v and "\n" not in v}

    ls = ["# SUGERENCIAS AUTOMATICAS de --preparar. Las ha escrito el modelo y pueden estar mal: REVISALAS.",
          "# Nada de esto se usa hasta que lo copies a contexto.txt / glosario.txt / personajes.txt.", "",
          f"# Idioma detectado: {NOMBRE_IDIOMA[idi]} | {len(textos)} textos por traducir | {len(archivos)} archivos", "",
          "# --- Copia a contexto.txt (descripcion del juego que recibe el modelo en cada peticion) ---",
          resumen or "(el modelo no ha devuelto ninguna descripcion)", ""]
    if hablantes:
        ls += ["# --- Hablantes mas frecuentes: pon su genero en personajes.txt (Nombre = f / m) ---"]
        ls += [f"# {nom} = ?   # {c} lineas" for nom, c in hablantes.most_common(25)] + [""]
    if sugeridos:
        ls += ["# --- Copia a glosario.txt (Original = Traduccion) los que sean correctos ---"]
        ls += [f"{k} = {v}" for k, v in sugeridos.items()]
    escritura_atomica(ctx.base / PREPARACION, ("\n".join(ls) + "\n").encode("utf-8"))
    print(f"  Escrito {PREPARACION}: revisalo y copia lo bueno a contexto.txt / glosario.txt / personajes.txt. "
          "Luego lanza la traduccion sin --preparar.")


# ============================================================================ contexto y nombres protegidos
def cargar_proteccion_y_contexto(base: Path, args) -> None:
    """Lee proteger.txt (un nombre por linea) y contexto.txt de la memoria global, de la carpeta del juego y de la
    carpeta de memoria de este juego."""
    global CONTEXTO_JUEGO
    propia = carpeta_usuario(base, args)
    carpetas = ([Path(args.memoria)] if args.memoria else []) + [base] + ([propia] if propia else [])
    for c in carpetas:
        try:
            for ln in (c / "proteger.txt").read_text(encoding="utf-8-sig").splitlines():
                ln = ln.split("#")[0].strip()
                if ln:
                    PROTEGIDOS.add(ln)
        except OSError:
            pass
    PROTEGIDOS.update(x.strip() for x in args.proteger.split(",") if x.strip())
    partes = []
    for c in carpetas:
        try:
            t = (c / "contexto.txt").read_text(encoding="utf-8-sig").strip()
            if t:
                partes.append(re.sub(r"\s+", " ", t))
        except OSError:
            pass
    if args.contexto.strip():
        partes.append(args.contexto.strip())
    CONTEXTO_JUEGO = " ".join(partes)[:1500]
    ETIQ.cargar(Path(args.memoria) if args.memoria else MEM_GLOBAL, "unity" if es_unity(base) else None)


# ============================================================================ main
APAGAR_AL_TERMINAR = False  # lo activa main() cuando empieza a traducir con --apagar; Ctrl+C lo desactiva


def main() -> None:
    global APAGAR_AL_TERMINAR
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=DEFAULT_DIR)
    ap.add_argument("--tipo", default="auto", choices=["auto", "utage", "tsvidiomas", "xunity", "renpy", "rpgmaker", "vntxt", "generico", "po", "naninovel", "naniloc", "idiomas", "godot"])
    ap.add_argument("--imagenes", action="store_true",
                    help="mirar TODAS las imagenes (sin esto se buscan solas las que llevan texto: menus, botones, tutoriales)")
    ap.add_argument("--sin-imagenes", action="store_true", help="no traducir nada que sea imagen")
    ap.add_argument("--minutos-imagenes", type=float, default=40,
                    help="tiempo maximo buscando imagenes con texto en cada ejecucion (lo que falte sigue la proxima vez)")
    ap.add_argument("--unity", default="auto", choices=["auto", "si", "no"],
                    help="extraer paquetes Unity (auto: solo si no hay textos sueltos)")
    ap.add_argument("--gdre", default="",
                    help="Godot: ruta a gdre_tools(.exe) (GDRE Tools), que descompila los scripts .gdc de un .pck. Tambien se busca en "
                         "la variable GDRE_TOOLS y en el PATH. Por seguridad no se usa el que haya en la carpeta del juego")
    ap.add_argument("--sin-typetree", action="store_true",
                    help="no reconstruir la estructura de los MonoBehaviour desde Managed/*.dll (comportamiento antiguo)")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--batch", type=int, default=0, help="lineas por lote (0 = automatico: se ajusta solo y se recuerda)")
    ap.add_argument("--repasar", nargs="?", const="malas", default="", choices=["malas", "todo"],
                    help="revisa lo YA traducido (no hace falta .bak): 'malas' = solo errores detectables, 'todo' = repaso completo")
    ap.add_argument("--genero-auto", action="store_true",
                    help="usar los generos que deduce la herramienta (por defecto solo los de personajes.txt)")
    ap.add_argument("--revisar", action="store_true",
                    help="segunda pasada del modelo que corrige tiempos, concordancia y pronombres (mas lento)")
    ap.add_argument("--memoria", default=str(MEM_GLOBAL),
                    help="carpeta de la memoria comun (glosario, claves aprendidas; por defecto ~/.traductor_omnibus)")
    ap.add_argument("--memoria-fuera", action="store_true",
                    help="sacar la memoria de este juego y su cache a <--memoria>/juegos/<juego>/")
    ap.add_argument("--no-aprender", action="store_true", help="no leer ni guardar nada de lo aprendido")
    ap.add_argument("--claves-json", default="", help="JSON desconocidos: claves que SI son texto, separadas por coma")
    ap.add_argument("--ignorar-claves", default="", help="JSON desconocidos: claves que NO hay que traducir")
    ap.add_argument("--solo", default="", help="solo archivos cuyo nombre contenga este texto")
    ap.add_argument("--dry-run", action="store_true", help="comprueba y cuenta; no extrae ni escribe nada")
    ap.add_argument("--no-backup", action="store_true")
    ap.add_argument("--muestra", type=int, default=0, help="en cada archivo, enseña los N primeros textos detectados")
    ap.add_argument("--hablantes", default="", help="VN .txt: lista blanca de hablantes separados por coma (ej: A,CJ,Nar)")
    ap.add_argument("--comandos-extra", default="", help="VN .txt: palabras con mayuscula inicial a ignorar, separadas por coma")
    ap.add_argument("--ocr-idiomas", default="en", help="idiomas de easyocr, p. ej. en o en,ja")
    ap.add_argument("--ocr-motor", choices=["easyocr", "rapid"], default=None,
                    help="OCR de la fase de imagenes: rapid = RapidOCR, ligero, sin PyTorch, rapido en CPU (el que se usa si no se "
                         "indica nada) o easyocr (el que usa --imagenes si no se indica otro, y con --ocr-idiomas)")
    ap.add_argument("--ocr-conf", type=float, default=0.4, help="confianza minima del OCR (0-1)")
    ap.add_argument("--cpu", action="store_true", help="forzar OCR en CPU")
    ap.add_argument("--xunity-no-tocar", action="store_true",
                    help="XUnity.AutoTranslator: solo traducir los .txt; NO revisar/corregir AutoTranslatorConfig.ini (Language=es)")
    ap.add_argument("--fuente", default="", help="ruta a una fuente .ttf para el texto de las imagenes")
    ap.add_argument("--max-imagenes", type=int, default=0, help="limite de imagenes por ejecucion (0 = todas)")
    ap.add_argument("--contexto", default="", help="descripcion del juego para el modelo (genero, epoca, tono, trato entre "
                                                   "personajes...). Tambien se lee de contexto.txt")
    ap.add_argument("--proteger", default="", help="nombres que NUNCA se tocan, separados por coma (tambien proteger.txt)")
    ap.add_argument("--modelo-respaldo", default="", help="modelo que entra cuando el principal se niega o falla")
    ap.add_argument("--modelo-revisor", default="", help="modelo (mas potente) para la pasada --revisar")
    ap.add_argument("--modelo-en", default="", help="modelo para textos en ingles (p. ej. translategemma:4b)")
    ap.add_argument("--modelo-ja", default="", help="modelo para textos en japones (tambien chino/coreano si no se dan)")
    ap.add_argument("--modelo-zh", default="", help="modelo para textos en chino (opcional)")
    ap.add_argument("--modelo-ko", default="", help="modelo para textos en coreano (opcional)")
    ap.add_argument("--num-ctx", type=int, default=8192, help="ventana de contexto que se pide a Ollama")
    ap.add_argument("--timeout", type=int, default=400,
                    help="segundos maximos de espera a Ollama por un lote (sube si tu GPU es lenta; mejor aun, baja --batch)")
    ap.add_argument("--timeout-una", type=int, default=180, help="segundos maximos de espera a Ollama por un texto suelto")
    ap.add_argument("--olvidar-fallos", action="store_true",
                    help="borra lo que la herramienta aprendio de sus propios fallos (modelos, palabras, ejemplos)")
    ap.add_argument("--preparar", action="store_true",
                    help="paso previo: propone contexto, hablantes y romanizacion de nombres en "
                         "preparacion.sugerida.txt. No traduce ni modifica el juego")
    ap.add_argument("--calidad", default="normal", choices=["normal", "maxima"],
                    help="maxima = activa --revisar (segunda pasada de correccion en cada linea)")
    ap.add_argument("--diagnosticar", nargs="?", const="auto", default="",
                    help="lee el log.txt/traceback.txt de Ren'Py (o la ruta dada) y repara lo que la traduccion rompio")
    ap.add_argument("--sin-politica-idiomas", action="store_true",
                    help="no filtrar por carpetas de idioma (por defecto, si hay carpeta de espanol solo se traduce esa)")
    ap.add_argument("--faltantes-estricto", action="store_true",
                    help="al comparar el guion base con tl/spanish, solo cuentan como ya traducidas las frases con old/new; "
                         "las que solo aparecen como comentario de un bloque translate <id> se consideran faltantes")
    ap.add_argument("--traducir-base", action="store_true",
                    help="ademas de tl/spanish, traduce directamente el guion base (game/story, etc.); "
                         "las demas carpetas de idioma (english, russian...) siguen intactas. Guarda .bak de cada archivo")
    ap.add_argument("--vigilar", action="store_true",
                    help="se queda abierto mientras juegas: si el juego se rompe por una traduccion (Ren'Py) repara el archivo "
                         "culpable desde su .bak; si se CUELGA (cualquier juego) avisa aunque el log no diga nada -ventana que no "
                         "responde, imagen congelada mientras pulsas, error repetido sin parar, carga atascada- y explica por que "
                         "(CPU/memoria/disco, Player.log, archivos abiertos, si es un paquete modificado)")
    ap.add_argument("--cuelgue-seg", type=int, default=90,
                    help="--vigilar: segundos sin log ni lectura de disco para avisar de una carga atascada o de falta de actividad (defecto 90)")
    ap.add_argument("--ventana-carga", type=int, default=600,
                    help="--vigilar: fase de carga = estos segundos tras ABRIR el juego (se cuentan desde que arranco el proceso); solo en ella "
                         "actua --auto-restaurar (defecto 600)")
    ap.add_argument("--no-responde-seg", type=int, default=30,
                    help="--vigilar (Windows): segundos con la ventana del juego en 'No responde' para avisar (defecto 30)")
    ap.add_argument("--congelado-seg", type=int, default=60,
                    help="--vigilar (Windows): segundos con la imagen del juego INMOVIL mientras pulsas teclas/raton, con el juego "
                         "en primer plano, para darlo por congelado en una pantalla (defecto 60)")
    ap.add_argument("--zona-animada", type=int, default=40,
                    help="--vigilar: %% maximo de la imagen que puede moverse SOLA (spinner, personaje, fondo) para dar el juego por "
                         "congelado si no reacciona a tus pulsaciones (defecto 40; si se balancea TODA la imagen, pon 100)")
    ap.add_argument("--sin-captura", action="store_true",
                    help="--vigilar: no mirar la imagen del juego (solo si responde la ventana, CPU, disco y log). La imagen "
                         "se compara en memoria en miniatura; nunca se guarda")
    ap.add_argument("--proceso", default="",
                    help="--vigilar: nombre del .exe del juego (p. ej. Juego.exe) si no esta dentro de --dir o corre con otros permisos")
    ap.add_argument("--auto-restaurar", action="store_true",
                    help="--vigilar: si el juego se cuelga durante la fase de carga (con pruebas claras: no responde, imagen congelada, "
                         "error en bucle, carga atascada), lo cierra y restaura los paquetes implicados desde su .bak. Pasada la fase "
                         "de carga solo avisa: nunca cierra una partida en marcha")
    ap.add_argument("--restaurar", nargs="?", const="unity", default="", choices=["unity", "texto", "todo"],
                    help="devuelve los paquetes Unity a su copia .bak (texto = los archivos de texto, incluidos los .rpy/.rpyc de "
                         "Ren'Py; todo = paquetes, imagenes y texto) y no hace nada mas")
    ap.add_argument("--compresion", default="auto", choices=["auto", "lz4", "sin"],
                    help="FASE 4, paquetes .unity3d/.bundle: auto = la del original (si pasa de 4 GiB, bloques de 128 MB), "
                         "lz4 = comprimir con lz4, sin = sin comprimir en bloques de 128 MB")
    ap.add_argument("--solo-reinyectar", action="store_true",
                    help="ejecuta solo la FASE 4 (meter en los paquetes Unity / .pck de Godot lo ya traducido); no usa Ollama ni traduce nada")
    ap.add_argument("--reaplicar", action="store_true",
                    help="FASE 4: vuelve a reinyectar todo lo exportado (tras --restaurar, ya con las protecciones nuevas)")
    ap.add_argument("--version", "--version-juego", dest="version_juego", default="",
                    help="version del juego (p. ej. 1.3): se anota en version.txt (carpeta de memoria) y, si cambia respecto a la "
                         "anotada, se activa --actualizar solo. Sin esto se usa la que lleve el nombre de la carpeta, si lleva")
    ap.add_argument("--actualizar", action="store_true",
                    help="el juego se ha actualizado a una version nueva: limpia las carpetas *_omnibus y los .bak de los "
                         "paquetes que han cambiado, vuelve a extraer y reaplica lo ya traducido; solo se traduce lo nuevo "
                         "(con --dry-run solo informa)")
    ap.add_argument("--sin-textos-python", action="store_true",
                    help="no buscar frases dentro de codigo Python (listas/tuplas de dialogos) al comparar con tl/spanish")
    ap.add_argument("--no-completar-tl", action="store_true",
                    help="no anadir a tl/spanish las frases del guion base que le faltan (omnibus_faltantes.rpy)")
    ap.add_argument("--solo-descompilar", action="store_true",
                    help="solo extrae paquetes (.rpa, .zip) y descompila .rpyc; no traduce nada")
    ap.add_argument("--reintentar-todo", action="store_true",
                    help=f"vuelve a intentar los textos que ya fallaron {MAX_INTENTOS} veces (por defecto se dan por perdidos para no gastar recursos)")
    ap.add_argument("--apagar", action="store_true",
                    help="apagar el ordenador al terminar (aviso de 60 s; se cancela con: shutdown /a). No se apaga si pulsas Ctrl+C")
    ap.add_argument("--no-instalar", action="store_true",
                    help="no instalar ni descargar nada (sin esta opcion se pregunta antes de cada instalacion)")
    ap.add_argument("--max-texto-mb", type=int, default=MAX_TEXTO_MB,
                    help=f"no leer archivos de texto o JSON mayores que esto, en MB (defecto {MAX_TEXTO_MB}; 0 = sin limite)")
    ap.add_argument("--max-zip-gb", type=int, default=MAX_ZIP_GB,
                    help=f"tope de GB descomprimidos entre todos los .zip de una ejecucion (defecto {MAX_ZIP_GB}; 0 = sin limite)")
    ap.add_argument("--no-estricto", action="store_true",
                    help="guardar tambien las traducciones que cambian cifras, pierden honorificos o parecen censuradas (por defecto "
                         "esas lineas conservan el original, se cuentan en el resumen y la propuesta queda en fallos.log)")
    ap.add_argument("--reparar", action="store_true", help=argparse.SUPPRESS)  # alias: la reparacion ya es automatica
    args = ap.parse_args()
    CONF["auto_instalar"] = not args.no_instalar
    CONF["max_texto"] = max(0, args.max_texto_mb) << 20
    CONF["max_zip"] = max(0, args.max_zip_gb) << 30
    CONF["estricto"] = not args.no_estricto

    if args.ocr_motor is None:   # RapidOCR de serie solo lee ingles, chino y japones
        args.ocr_motor = "easyocr" if args.imagenes or args.ocr_idiomas.strip().lower() not in ("", "en") else "rapid"
    if args.calidad == "maxima":
        args.revisar = True
    if args.actualizar:
        incompatibles = [n for n in ("restaurar", "solo_reinyectar", "vigilar", "diagnosticar",
                                     "solo_descompilar") if getattr(args, n)]
        if incompatibles:
            sys.exit("--actualizar no se puede combinar con: " + ", ".join("--" + n.replace("_", "-") for n in incompatibles))
    HANDLERS["vntxt"].hablantes = {x.strip() for x in args.hablantes.split(",") if x.strip()}
    HANDLERS["vntxt"].cmds_extra = {x.strip() for x in args.comandos_extra.split(",") if x.strip()}

    # En Windows, --dir "C:\Juegos\X\" llega con la comilla pegada (la \" se interpreta como comilla literal)
    ruta = args.dir.strip().strip('"').strip()
    if not ruta:
        sys.exit("Falta la carpeta del juego. Indicala con --dir, por ejemplo:\n"
                 "  python traductor_omnibus.py --dir \"C:\\ruta\\del\\juego\" --dry-run")
    base = Path(ruta)
    if not base.is_dir():
        sys.exit(f"No existe la carpeta: {base}")
    dry = args.dry_run
    if args.solo_reinyectar:
        print("=== FASE 4: reinyeccion en paquetes Unity / Godot (solo esta fase) ===")
        if not (reinyectar_unity(base, args) + reinyectar_godot(base, args)):
            print("  (nada que reinyectar, o ha fallado: mira los mensajes y reinyeccion_error.log)")
        return
    if args.restaurar:
        print(f"=== Restaurando originales en {base} ===")
        restaurar_originales(base, args.restaurar, None, dry)
        if OMITIDOS:
            print("Queda algo por hacer: el programa termina con el codigo de salida 3.")
            sys.exit(3)
        return
    if args.vigilar:
        vigilar_juego(base, args)
        return
    if args.diagnosticar and es_unity(base):
        diagnostico_unity(base, args)  # juego Unity: solo diagnostica (Player.log, paquetes modificados), no traduce
        return
    # --apagar solo vale cuando empieza el trabajo de verdad: un error de argumentos o los modos de utilidad no apagan nada
    APAGAR_AL_TERMINAR = args.apagar and not dry
    reparar_desde_traceback(base, dry)
    HRenpy.LIT_PY = bool(getattr(args, "traducir_base", False))
    cargar_proteccion_y_contexto(base, args)
    print(f"Modelo: {args.model}" + (f" | respaldo: {args.modelo_respaldo}" if args.modelo_respaldo else "")
          + (f" | revisor: {args.modelo_revisor}" if args.modelo_revisor else "")
          + "".join(f" | {i}: {getattr(args, 'modelo_' + i)}" for i in ("en", "ja", "zh", "ko")
                    if getattr(args, "modelo_" + i))
          + f" | nombres protegidos: {', '.join(sorted(PROTEGIDOS)) or '-'}"
          + (f" | contexto del juego: {len(CONTEXTO_JUEGO)} caracteres" if CONTEXTO_JUEGO else ""))
    if args.model == DEFAULT_MODEL and not args.modelo_respaldo:
        print("  Consejo: para mejor castellano prueba --model huihui_ai/gemma3-abliterated:12b o "
              "huihui_ai/qwen3-abliterated:14b (sin censura) y deja este como --modelo-respaldo.")
    tr = Traductor(args.url, args.model, args.modelo_respaldo, args.modelo_revisor, args.num_ctx,
                   {i: getattr(args, "modelo_" + i) for i in ("en", "ja", "zh", "ko")},
                   timeout_lote=args.timeout, timeout_una=args.timeout_una)
    if not dry and not args.solo_descompilar:
        tr.comprobar()

    carpeta = preparar_memoria(base, args, not dry)
    mem = Memoria(Path(args.memoria) if args.memoria else None, base, not args.no_aprender, not dry, carpeta,
                  carpeta_usuario(base, args))
    if carpeta:
        print(f"Memoria de este juego: {carpeta}")
    tr.mem = mem
    if args.olvidar_fallos and mem.activa:
        for k in ("fallos_modelo", "auto_estilo"):
            mem.ajustes.pop(k, None)
        mem.auto_ejemplos = []
        print("  Olvidado lo aprendido de los propios fallos (se guarda al terminar).")
    ctx = Ctx(tr, base, args, mem)

    actualizar_a_mano = args.actualizar
    ver_juego = comprobar_version(base, args, mem)
    limpiados = 0
    if args.actualizar:
        print("=== ACTUALIZAR: limpiando lo que dejo la version anterior del juego ===")
        try:
            limpiados = actualizar_juego(base, args, ctx, dry)
        except Exception as e:  # seguir con la extraccion vieja a medias seria peor que parar
            print(f"  --actualizar ha fallado ({type(e).__name__}: {e}). No se sigue; no se ha traducido nada.")
            sys.exit(1)
    if ver_juego and args.actualizar and not actualizar_a_mano and not dry and not limpiados:
        # La version cambio pero ningun paquete es distinto: casi seguro que aun no se ha metido la actualizacion.
        print("  AVISO: has indicado una version nueva pero ningun paquete del juego ha cambiado. Si aun no has metido la "
              "actualizacion, hazlo y vuelve a ejecutar: la version NO se anota todavia, asi que la limpieza se hara entonces.")
        ver_juego = ""
    anotar_version(mem, ver_juego, dry)  # despues de limpiar: si la limpieza falla, la proxima vez se detecta el cambio otra vez

    if not (dry or args.solo_descompilar or args.sin_imagenes or args.repasar or args.preparar) and (
            args.imagenes or hay_imagenes(base, args)):
        permisos_imagenes(args)
    print(f"=== FASE 1: extraccion de paquetes en {base} ===")
    z = extraer_zips(base, dry)
    r = extraer_rpas(base, dry)
    g = extraer_godot(base, args, dry)
    if args.solo_descompilar:
        print("\nListo: paquetes extraidos y scripts descompilados. No se ha traducido nada. Ahora prueba con --dry-run.")
        return
    extra = descubrir_json(base, args, mem, dry)
    sueltos = [x for x in archivos_texto(base, args) if not any(p.endswith(SUFIJO_UNITY) for p in x[0].parts)]
    unity_texto = args.unity == "si" or (args.unity == "auto" and not sueltos)
    u = 0
    if args.unity != "no" and (unity_texto or args.imagenes):
        if unity_texto and not dry and _por_unificar(base):
            aprender_correcciones(base, ctx, dry)
        u = extraer_unity(base, args, unity_texto, args.imagenes, dry)
        for rel in [k for k in mem.reg if f"{SUFIJO_UNITY}/mono/" in k and not dry and not (base / k).is_file()]:
            mem.reg.pop(rel)   # archivos de un solo objeto que ya estan en los textos unicos
        if u:
            extra = descubrir_json(base, args, mem, dry)
    if not (z or r or g or u):
        print("  (nada que extraer)")

    if mem.reg or mem.propias or mem.glos:
        print(f"\n=== Memoria: {len(mem.propias)} correcciones tuyas, {len(mem.glos)} terminos de glosario, "
              f"{len(mem.ejemplos)} ejemplos ===")
    aprender_de_fallos(base, ctx)
    auditar_renpy(base, ctx, reparar=not dry)
    diagnosticar_log(base, ctx, args.diagnosticar, dry)
    aprender_correcciones(base, ctx, dry)
    comprobacion_inicial(base, args, reparar=not dry, propias=frozenset(mem.propias.values()), ctx=ctx)
    completar_tl_renpy(base, args, dry)
    try:
        revisar_xunity(base, args, dry)
    except Exception as e:  # una revision de configuracion nunca debe parar la traduccion
        print(f"  [xunity] no se pudo revisar la configuracion: {e}")

    estado_dir = base / ESTADO_DIR
    marca = estado_dir / MARCA
    if not dry:
        estado_dir.mkdir(exist_ok=True)
        marca.write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")

    modificados = lineas_ok = pendientes = restaurados = 0
    motivos: Counter = Counter()
    t0 = time.time()
    ollama_caido = interrumpido = False
    stats_img = None
    archivos: list[tuple] = []
    vistos = 0   # archivos terminados: si Ollama cae, el resto tambien cuenta como pendiente
    try:
        archivos = archivos_texto(base, args)
        print(f"\n=== FASE 2: texto ({len(archivos)} archivos detectados) ===")
        if archivos and getattr(args, "preparar", False):
            if dry:
                print("  --preparar necesita el modelo: quita --dry-run.")
            else:
                preparar_juego(archivos, ctx)
            archivos, args.imagenes = [], False  # solo prepara: no traduce nada
        if archivos:
            inferir_generos(archivos, ctx, dry)
        for idx, (p, h, raw) in enumerate(archivos, 1):
            try:
                res = (repasar(p, h, ctx, idx, len(archivos), args.repasar, dry) if args.repasar
                       else procesar_archivo(p, h, raw, ctx, idx, len(archivos), dry))
            except (KeyboardInterrupt, OllamaCaido):
                raise  # Ollama caido: seguir con el resto de archivos solo repetiria el mismo fallo en cada uno
            except Exception as e:
                print(f"[{idx}/{len(archivos)}] Error en {p.name}: {type(e).__name__}: {e}")
                _registrar_error(base, p, e, dry)
                OMITIDOS.add(str(p))
                vistos = idx
                continue
            vistos = idx
            if res is None:
                continue
            modificados += 1 if res["cambios"] else 0
            lineas_ok += res["cambios"]
            pendientes += res["restantes"]
            restaurados += 1 if res["restaurado"] else 0
            motivos.update(res["motivos"])
            if idx % 25 == 0 and not dry:
                mem.guardar()

        stats_img = None
        if not (args.repasar or args.sin_imagenes or args.preparar):
            print("\n=== FASE 3: texto en imagenes ===")
            try:
                stats_img = fase_imagenes(base, args, ctx, dry)
            except (KeyboardInterrupt, OllamaCaido):
                raise
            except Exception as e:   # un fallo con las imagenes no puede dejar el texto sin meter en el juego
                print(f"  No se han podido traducir las imagenes: {type(e).__name__}: {e}")
                _registrar_error(base, base, e, dry)
                OMITIDOS.add("imagenes")
        if not dry and (u or any(p.name == "manifiesto.json" for p in base.rglob("manifiesto.json"))):
            print("\n=== FASE 4: reinyeccion en paquetes Unity / Godot ===")
            liberar_ollama(args.url, [args.model, args.modelo_respaldo, args.modelo_revisor]
                           + [getattr(args, "modelo_" + i) for i in ("en", "ja", "zh", "ko")])
            if not (reinyectar_unity(base, args) + reinyectar_godot(base, args)):
                print("  (nada que reinyectar)")
    except KeyboardInterrupt:
        print("\nInterrumpido. El progreso esta guardado (cache); vuelve a ejecutar para continuar.")
        APAGAR_AL_TERMINAR = False  # Ctrl+C: quien interrumpe no quiere que el equipo se apague
        stats_img = None
        interrumpido = True
    except OllamaCaido as e:
        print(f"\nSE PARA LA TRADUCCION: {e}")
        print("El progreso esta guardado (cache) y los textos que fallaron por esto NO han gastado ningun intento. "
              "Arregla Ollama y vuelve a ejecutar; no se han reinyectado paquetes Unity ni traducido imagenes.")
        stats_img = None
        ollama_caido = True
        if not args.repasar:
            pendientes += contar_pendientes(archivos[vistos:], ctx)
    finally:
        if not dry:
            if ctx.auto_lote:
                mem.ajustes.setdefault("batch", {})[args.model] = ctx.batch
            mem.guardar()
            try:
                escribir_sugerencias(base, ctx)
            except OSError:
                pass
            try:
                escribir_aprendizaje(base, mem)
            except OSError:
                pass
            try:
                if not dry:
                    ETIQ.guardar()
                ETIQ.resumen()
            except Exception:
                pass
            if not getattr(args, "preparar", False):
                try:
                    informe_ingles(base, args, ctx)
                except Exception:
                    pass
            (base / LOG_NAME).write_text("\n".join(l.replace("\r", "").replace("\n", "\\n") for l in ctx.log)
                                         + ("\n" if ctx.log else ""), encoding="utf-8")
            try:
                marca.unlink()
            except OSError:
                pass

    if not (dry or interrumpido or ollama_caido or args.repasar):
        ctx.cerrar_corridas()
    try:
        n_desc = informe_desconocidos(base, {x[0] for x in archivos_texto(base, args)}, extra) if not dry else 0
    except Exception:
        n_desc = 0
    if dry:
        print(f"\nPendientes: {pendientes} textos. (dry-run: no se ha escrito nada)")
        return
    if n_desc:
        print(f"\nAVISO: {n_desc} archivos con pinta de texto de juego en formatos que aun no se leen: ver {base / DESCONOCIDOS}")
    if (mem.informes / GLOSARIO_SUG).exists():
        print(f"Sugerencias de glosario (nombres propios, estilo): {mem.informes / GLOSARIO_SUG}")
    hecho, falta = (("lineas corregidas", "sin poder arreglar") if args.repasar
                    else ("textos traducidos", "aun sin traducir"))
    print(f"\nListo en {time.time() - t0:.0f}s: {modificados} archivos modificados, {lineas_ok} {hecho}, "
          f"{pendientes} {falta}, {restaurados} archivos restaurados por fallo de verificacion.")
    if interrumpido or (ollama_caido and args.repasar):
        print("El recuento no incluye los archivos a los que no se ha llegado.")
    if ctx.dudosas:
        tipos = Counter(m.split(", ", 1)[1] for m, _ in ctx.dudosas.values())
        print(f"{len(ctx.dudosas)} textos conservan el original porque su traduccion era dudosa ("
              + ", ".join(f"{m} x{n}" for m, n in tipos.most_common()) + "). La propuesta esta en el registro; "
              "--no-estricto las guarda igualmente.")
    if OMITIDOS:
        print(f"{len(OMITIDOS)} archivos no se han podido leer, extraer o reinyectar (los avisos estan mas arriba).")
    if stats_img:
        print(f"Imagenes: {stats_img['traducida']} traducidas, {stats_img['sin_texto']} sin texto, "
              f"{stats_img['fallo']} con fallo, {stats_img['saltadas']} ya revisadas.")
    if motivos:
        print("Motivos: " + ", ".join(f"{m} x{n}" for m, n in motivos.most_common()))
    if ctx.rendidos:
        print(f"{len(ctx.rendidos)} textos se dan por perdidos tras {MAX_INTENTOS} intentos y ya no se piden al modelo "
              "(tradúcelos a mano en correcciones, o usa --reintentar-todo para volver a probarlos).")
    if ctx.log:
        print(f"Detalle (archivo, motivo, texto) en {base / LOG_NAME}. Vuelve a ejecutar para reintentar lo pendiente.")
    if tr.llamadas >= 5 and tr.velocidad():
        v = tr.velocidad()
        print(f"Velocidad media del modelo: {v:.1f} tokens/s"
              + (" (muy baja: casi seguro corre en CPU y no en la GPU; mira el aviso de rendimiento de arriba)" if v < 6 else ""))
    if ollama_caido:
        sys.exit(2)
    if pendientes or restaurados or ctx.perdidos or OMITIDOS or interrumpido or (
            stats_img and (stats_img["fallo"] or stats_img.get("faltan"))):
        print("Queda algo por hacer: el programa termina con el codigo de salida 3.")
        sys.exit(3)


def _registrar_error(base: Path, p: Path, e: Exception, dry: bool) -> None:
    """Guarda el traceback completo en errores.log: el mensaje corto de la consola no basta para arreglar un fallo."""
    if dry:
        return
    try:
        with (base / "errores.log").open("a", encoding="utf-8") as f:
            f.write(f"=== {time.strftime('%Y-%m-%d %H:%M:%S')} {p}\n{''.join(traceback.format_exception(type(e), e, e.__traceback__))}\n")
    except OSError:
        pass


def _evitar_suspension() -> None:
    """Mientras el script corre, Windows no suspende ni hiberna el equipo (la pantalla si puede apagarse)."""
    if os.name != "nt":
        return
    try:
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    except Exception:
        pass


def _apagar_equipo() -> None:
    print("\nEl ordenador se apagara en 60 segundos. Para cancelarlo: shutdown /a")
    try:
        if os.name == "nt":
            subprocess.run(["shutdown", "/s", "/t", "60"])
        else:
            subprocess.run(["shutdown", "-h", "+1"])
    except Exception as e:
        print(f"No se pudo programar el apagado: {e}")


if __name__ == "__main__":
    _evitar_suspension()
    try:
        main()
    except KeyboardInterrupt:
        APAGAR_AL_TERMINAR = False
        raise
    finally:
        if APAGAR_AL_TERMINAR:
            _apagar_equipo()
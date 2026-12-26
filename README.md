# Traductor Omnibus

Traduce el texto de videojuegos al español de España con un modelo de lenguaje que se ejecuta en tu ordenador, mediante [Ollama](https://ollama.com). No envía los textos a ningún servicio de internet, salvo que indiques un servidor remoto con `--url`.

*Command-line tool that translates game text into European Spanish with a local Ollama model. The documentation and the program's messages are in Spanish.*

> **Estado: versión 0.1.0, en pruebas.** Haz una copia del juego antes de usarlo. La tabla de abajo dice qué está probado y qué no.

## Qué hace

- Detecta el motor del juego, extrae el texto, lo traduce y lo vuelve a meter en su sitio.
- Protege las etiquetas y variables del juego (`{i}`, `\C[2]`, `%s`…) y rechaza las traducciones que las alteran.
- Conserva el original de las líneas dudosas: cifras cambiadas, honoríficos perdidos, posible censura o texto a medio traducir. Con `--no-estricto`, las cifras, los honoríficos y la censura solo se avisan.
- Guarda una copia `.bak` de cada archivo antes de cambiarlo y puede restaurarla.
- Recuerda lo ya traducido, así que repetir la ejecución solo traduce lo pendiente.

## Motores y grado de prueba

Las pruebas usan un Ollama simulado: comprueban que el programa no estropea los archivos, no la calidad literaria.

| Motor o formato | Archivos | Cómo se ha probado |
| --- | --- | --- |
| Ren'Py | `.rpy`, `.rpyc`, `.rpa` | Juego sintético, dos demos y un juego libres. No se ha jugado el resultado |
| RPG Maker MV y MZ | `.json` | Juegos sintéticos y tres juegos libres (MV y MZ). No se ha jugado el resultado |
| Godot | `.pck` | Paquetes sintéticos |
| Unity | `.assets`, `.bundle`, `.unity3d`, `.ab`, `level0`, `mainData` | Paquetes sintéticos pequeños y la lectura de un juego de Unity 4.6 |
| XUnity.AutoTranslator, Naninovel, Utage, `.po`, VN `.txt`, JSON | texto | Muestras sintéticas |
| Menús, botones y tutoriales que son imágenes | `.png`, `.jpg`, `.webp`, RPG Maker cifradas, texturas de Unity y Godot | Imágenes sintéticas y las de tres juegos libres, con RapidOCR. EasyOCR, sin probar |
| `--vigilar` y `--apagar` | Windows | Sin probar |

El desarrollo se ha probado en Linux con Python 3.12 y 3.13. En Windows pasan las pruebas automáticas, que usan juegos sintéticos y un modelo simulado.

## Instalación

Necesitas Python 3.12 o superior y [Ollama](https://ollama.com/download).

```
python -m pip install requests
ollama pull dolphin-llama3:8b
```

`dolphin-llama3:8b` es el modelo por defecto. Puedes usar otro con `--model`.

Lo demás es opcional. Si falta algo que el juego necesita, el programa pregunta antes de instalarlo; con `--no-instalar` nunca instala nada. También puedes instalarlo tú, desde la carpeta del proyecto:

| Para | Orden |
| --- | --- |
| Ren'Py (`.rpa`, `.rpyc`) | `python -m pip install ".[renpy]"` |
| Unity | `python -m pip install ".[unity]"` |
| Imágenes con RapidOCR (el que usa de serie) | `python -m pip install ".[ocr]"` |
| Imágenes con EasyOCR (descarga grande) | `python -m pip install ".[easyocr]"` |
| `--vigilar` | `python -m pip install ".[vigilar]"` |

Los scripts compilados de Godot (`.gdc`) necesitan [GDRE Tools](https://github.com/GDRETools/gdsdecomp), que se indica con `--gdre`, la variable `GDRE_TOOLS` o el `PATH`.

## Uso

```
python traductor_omnibus.py --dir "C:\ruta\del\juego" --dry-run
python traductor_omnibus.py --dir "C:\ruta\del\juego"
python traductor_omnibus.py --dir "C:\ruta\del\juego" --sin-imagenes
python traductor_omnibus.py --dir "C:\ruta\del\juego" --restaurar todo
```

La primera orden solo mira qué hay, sin cambiar nada. La tercera deja las imágenes como están. La última devuelve el juego a su original.

El programa busca solo los menús, botones y tutoriales que son imágenes con texto en inglés: borra el inglés y escribe el español con un color y un tamaño parecidos. La primera vez pregunta si puede instalar lo necesario para leerlas; si contestas que no, traduce lo demás y no las toca.

| Opción | Para qué sirve |
| --- | --- |
| `--model`, `--modelo-respaldo` | Modelo principal y el que entra si el principal falla o se niega |
| `--modelo-en`, `--modelo-ja`, `--modelo-zh`, `--modelo-ko` | Un modelo por idioma de origen |
| `--contexto` | Descripción del juego para el modelo |
| `--proteger` | Nombres que no se deben tocar |
| `--memoria-fuera` | Guarda la memoria fuera de la carpeta del juego |
| `--sin-imagenes` | No busca ni toca las imágenes |
| `--minutos-imagenes` | Tiempo máximo para buscarlas (40 minutos); lo que falte sigue la próxima vez |
| `--imagenes` | Repasa todas las imágenes, no solo las que parecen menús o carteles. Tarda mucho más |
| `--actualizar` | Reaprovecha la traducción cuando sale otra versión del juego |

La lista completa sale con `python traductor_omnibus.py --help`.

Puedes poner junto al juego `glosario.txt` (`Original = Traducción`), `proteger.txt` (nombres que no se tocan) y `contexto.txt` (género, época y tono).

### Códigos de salida

| Código | Significado |
| --- | --- |
| 0 | Todo traducido |
| 1 | No ha podido empezar: falta la carpeta, el modelo u Ollama |
| 2 | Ollama ha dejado de responder, o hay argumentos no válidos |
| 3 | Ha terminado, pero queda algo sin traducir o sin poder leer |

## Elegir modelo

La calidad depende del modelo. Para comparar los que tengas instalados con 100 frases en inglés y 100 en japonés:

```
python evaluacion/evaluar_modelos.py modelo1 modelo2
```

El programa pide una traducción fiel, también en obras de ficción para adultos. Algunos modelos se niegan o suavizan el texto; para eso está `--modelo-respaldo`.

## Límites conocidos

- El idioma de destino es siempre español de España.
- No admite `.pck` cifrados ni incluidos dentro del `.exe`.
- En los juegos de Unity con Addressables ajusta `catalog.json` y `catalog.bin`, pero no los catálogos comprimidos (`catalog.bundle`): avisa, y el juego puede rechazar los paquetes traducidos. Si no encuentra con seguridad un paquete en `catalog.bin`, no lo sustituye y termina con el código 3.
- Si el juego trae cada texto en varios idiomas y ninguno es español, se traduce el inglés en su sitio: hay que poner el juego en inglés para ver la traducción.
- En los juegos de Naninovel que ya traen español completa lo que falta en sus documentos: hay que elegir Spanish en los ajustes del juego para verlo.
- En las imágenes no toca los logotipos, el texto inclinado ni las hojas de iconos. Si no puede separar la letra del dibujo, deja la imagen como estaba.
- La letra que escribe en las imágenes no es idéntica a la original, y a veces se nota dónde estaba el texto borrado.
- En RPG Maker no traduce los comandos de plugin (código 357) ni los scripts.
- El control de censura usa listas de palabras: puede dejar sin traducir alguna línea correcta. La propuesta queda en `fallos.log`.
- Si el modelo cambia de sitio las traducciones de un grupo, el programa lo detecta por la forma de las frases. En grupos muy pequeños o con frases muy parecidas puede no notarlo.
- Una frase extranjera que deba conservarse entre etiquetas puede quedar pendiente.
- `fallos.log` y los demás registros contienen textos y rutas. Revísalos antes de compartirlos.

## Uso responsable

Los juegos y sus textos tienen derechos de autor. Traduce solo aquello que tengas permiso para modificar y no publiques archivos del juego sin autorización. Este proyecto no incluye contenido de ningún juego comercial.

## Colaborar

Lee [CONTRIBUTING.md](CONTRIBUTING.md). Para avisar de un problema de seguridad, sigue [SECURITY.md](SECURITY.md).

## Licencia

[MIT](LICENSE). Las dependencias, las herramientas externas y los modelos tienen sus propias licencias.

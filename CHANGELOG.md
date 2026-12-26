# Cambios

Sigue el formato de [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el [versionado semántico](https://semver.org/lang/es/).

## [0.1.0] - Sin publicar

Primera versión pública. Cambios respecto a la versión privada anterior:

### Añadido

- `--restaurar texto` devuelve los archivos de texto a su original. `--restaurar todo` también los incluye.
- `--no-estricto`, `--max-texto-mb` y `--max-zip-gb`.
- Los menús, botones y tutoriales que son imágenes se buscan y se traducen solos en Unity, Godot, RPG Maker (también cifradas) e imágenes sueltas.
- `--sin-imagenes` y `--minutos-imagenes`.
- Pruebas automáticas y comparación de modelos.

### Cambiado

- `--dir` es obligatorio para trabajar con un juego.
- No hay ningún nombre protegido de serie: se indican con `proteger.txt` o `--proteger`.
- Las traducciones con cifras cambiadas, honoríficos perdidos, posible censura o texto a medio traducir no se guardan: la línea conserva el original.
- El programa pregunta antes de instalar paquetes o descargar herramientas, y usa versiones fijadas.
- La búsqueda de texto en imágenes está activada de serie y usa RapidOCR. `--imagenes` sigue repasándolas todas, con EasyOCR si no se indica otro.
- Termina con el código 3 si queda algo sin traducir o sin poder leer, o si `--restaurar` no puede devolver algún archivo.
- Al actualizarse un juego, se guarda otra copia del original nuevo sin borrar la anterior.

### Corregido

- Las líneas con etiquetas ya no aceptan trozos sin traducir ni caracteres chinos colados.
- Un `.pck` dañado ya no detiene toda la ejecución.
- En los juegos de Unity con Addressables, se quita del catálogo la comprobación (CRC) de los paquetes traducidos, para que el juego no los rechace. `--restaurar` devuelve también el catálogo.
- Una frase en inglés a la que solo se le añadió «¡» o «¿» ya no se da por traducida, tampoco si quedó así en un juego traducido antes.
- Se traducen los tartamudeos como «Y-yeah...» y las palabras inglesas acabadas en «-sion», como «Indecision».
- Se añaden «¡» y «¿» a las frases que acaban en `!~`, `?~`, `!♪` o `!♥`.
- En las novelas visuales en `.txt`, una marca desconocida como `\pink` se conserva entera y no parte la palabra.
- Los juegos de Unity con muchos textos se leen mucho más rápido, y el programa muestra el avance.
- En Unity ya no se traducen los datos internos de los botones, como `UnityEngine.GameObject, UnityEngine`.
- En Unity, dos textos con el mismo número interno y el mismo nombre ya no acaban con la misma traducción. Si una versión anterior ya modificó el paquete, usa `--restaurar` y después `--actualizar`.
- En los juegos enormes de Unity no se abren los objetos que no pueden tener texto, y cada texto repetido se guarda y se traduce una sola vez. Lo ya traducido con una versión anterior se conserva.
- En Unity se leen los objetos que guardan sus frases en listas, como los diálogos de algunos juegos. Antes se quedaban enteros en inglés.
- En Unity ya no se traducen los campos que guardan direcciones internas o la lista de contenido desbloqueado.
- Las palabras de los menús, como «Skirt» o «Pants», ya no se toman por nombres propios. Las líneas que quedaron así se rehacen una vez. Un nombre que solo salga en menús se puede proteger con `proteger.txt` o el glosario.
- En Unity se leen también las escenas guardadas en archivos sueltos, como `level0` o `mainData`.
- En Unity ya no se traducen los nombres de los controles, como `Mouse ScrollWheel`.
- En RPG Maker se traducen las palabras que el motor trae de serie, como «Defense», «Agility» o «M.Attack». Si un personaje se llama así, ponlo en `proteger.txt`.
- En los juegos en portugués ya no se toman por español las frases que se parecen en los dos idiomas.
- Ya no se rechazan las traducciones que conservan un nombre compuesto («To-Do»), la sigla «IT» o un nombre protegido que también es una palabra inglesa.
- Los dibujos de las fuentes de iconos ya no se toman por texto.
- En Unity se traducen las frases que llevan una barra, como «24/7», o etiquetas como `<b>…</b>`. Antes se tomaban por rutas de archivo y se quedaban en inglés.
- Si el modelo se salta una línea de un grupo, las demás ya no reciben la traducción de la línea de al lado: el grupo se repite línea a línea. Las que quedaron así en un juego traducido antes se rehacen una vez.
- En las imágenes, se unen las líneas que el OCR parte en dos y se separan los botones cercanos.
- No se envían al modelo los nombres internos del programa (`Espacio.Tipo, Ensamblado, Version=...`). De los guiones compilados de Naninovel solo se saca el diálogo, y no se tocan los ajustes del motor.
- En los juegos de Unity con `catalog.bin` (Addressables 2) también se quita la comprobación (CRC) de los paquetes traducidos, con copia y restauración.
- En los juegos de Naninovel que ya traen documentos en español se respeta lo traducido y se completa solo lo que falta. Los documentos de otros idiomas no se tocan.
- Al trabajar en la copia de un juego de Unity o Godot ya traducido no se toca el juego de la otra carpeta. `--restaurar` funciona también si la carpeta se ha movido o ha cambiado de nombre.
- No se traducen los nombres de las animaciones de DragonBones y Spine: el juego los busca letra a letra. Si una versión anterior los cambió, `--restaurar texto` los devuelve.
- Se abren los paquetes de Unity terminados en `.ab`.
- Se traducen los diálogos de los guiones compilados de versiones antiguas de Naninovel y, si el juego no trae español, sus menús en inglés. Hay que poner el juego en inglés para verlo.
- En los JSON que guardan cada frase en varios idiomas se traduce solo el inglés.
- En Unity se protegen las variables con nombre, como `{Jugador}`.

### Seguridad

- No se ejecuta GDRE Tools ni ningún módulo de Python que venga en la carpeta del juego.
- unrpyc se descarga en una versión fija y se rechaza si su contenido no coincide.
- Hay límites de tamaño para los archivos de texto y los ZIP.

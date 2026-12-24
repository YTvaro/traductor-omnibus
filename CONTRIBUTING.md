# Cómo colaborar

Gracias por querer ayudar. Quien mantiene el proyecto revisa y fusiona todos los cambios.

## Antes de empezar

- Para un fallo o una idea, abre un issue con la plantilla correspondiente.
- Para un cambio grande, acuerda primero el enfoque en un issue.
- Los problemas de seguridad no van en un issue: sigue [SECURITY.md](SECURITY.md).

## Preparar el entorno

```
python -m venv .venv
.venv\Scripts\activate            (Windows)
source .venv/bin/activate         (Linux y macOS)
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
```

Las pruebas usan carpetas temporales y un Ollama simulado. No tocan tus juegos y no necesitan GPU ni modelos. Las de Unity, imágenes y Ren'Py se saltan si faltan sus dependencias, que se instalan con `python -m pip install -e ".[dev,unity,ocr,renpy]"`. Más detalles en [pruebas/LEEME.txt](pruebas/LEEME.txt).

## Qué debe cumplir un pull request

1. Resuelve una sola cosa y explica el problema y la solución.
2. Trae una prueba que falla sin el cambio y pasa con él.
3. Pasan todas las pruebas y ruff.
4. No cambia ni quita opciones de consola, códigos de salida o funciones sin acuerdo previo.
5. Actualiza `CHANGELOG.md` si el cambio lo nota quien usa el programa.
6. No contiene rutas personales, claves, registros ni archivos de juegos comerciales. Las muestras deben ser sintéticas o tener una licencia compatible.

Se revisan con especial cuidado los cambios que ejecutan programas, descargan archivos, instalan paquetes, borran o sobrescriben. Nunca se debe ejecutar nada que venga en la carpeta del juego.

## Dependencias

Las versiones que el programa ofrece instalar están en `VERSIONES`, dentro de `traductor_omnibus.py`, y se repiten como mínimo en `pyproject.toml`. Cambia las dos a la vez: `pruebas/test_proyecto.py` comprueba que coinciden.

## Añadir un motor

Cada formato es una clase `H…` en `traductor_omnibus.py`, con un método que lee los textos y otro que los escribe. Toma como modelo uno pequeño, regístralo en `HANDLERS` y añade a `pruebas/test_formatos.py` una muestra sintética que compruebe la ida y vuelta: solo cambia el texto, y las etiquetas quedan intactas.

## Licencia de las contribuciones

Al enviar un cambio aceptas que se publique con la [licencia MIT](LICENSE) del proyecto. Todas las personas deben respetar el [código de conducta](CODE_OF_CONDUCT.md).

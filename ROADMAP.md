# Hoja de ruta

Sin fechas comprometidas. El orden puede cambiar.

## Antes de la versión 1.0

- [ ] Pasar las pruebas en Windows y corregir lo que aparezca, incluido `--vigilar`.
- [ ] Probar con juegos reales de RPG Maker, Godot y Unity con licencia que lo permita.
- [ ] Publicar una comparación de modelos con el corpus de `evaluacion/`.
- [ ] Probar EasyOCR.

## Mejoras previstas

- [ ] Extracción opcional de los comandos de plugin de RPG Maker (código 357).
- [ ] No enviar al modelo frases cortas que ya están en español, como «Guardar partida».
- [ ] Distinguir el japonés escrito solo con kanji del chino.
- [ ] Mostrar el consejo de idioma de Ren'Py solo en juegos de Ren'Py.
- [ ] Conservar la sangría y los escapes originales al reescribir JSON.

## Organización del código

- [ ] Decidir si el archivo único se divide en módulos. En ese caso, `traductor_omnibus.py` seguiría siendo el punto de entrada, con las mismas opciones.

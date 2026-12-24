# Seguridad

## Versiones con soporte

Solo recibe correcciones la última versión publicada.

## Avisar de un problema

No abras un issue público. En la página del repositorio entra en **Security**, elige **Report a vulnerability** y describe:

- qué puede pasar y en qué condiciones,
- los pasos o un archivo sintético para reproducirlo,
- la versión, el sistema operativo y la versión de Python.

No adjuntes archivos de juegos comerciales. Quita rutas, nombres de usuario y claves de los registros.

Si no ves esa opción, escribe a yojo13245@gmail.com.

## Qué se considera un problema de seguridad

- Que un juego consiga ejecutar código o escribir fuera de su carpeta.
- Que el programa instale o descargue algo sin permiso, o sin comprobar que es lo esperado.
- Que envíe textos o datos a un servidor que no se le ha indicado.

## Lo que conviene saber

- El programa abre archivos de terceros con herramientas externas como unrpa, rpycdec, unrpyc, UnityPy y GDRE Tools. Este proyecto no las audita. Usa juegos de origen fiable.
- Con `--url` hacia otro equipo por `http://`, el texto del juego viaja sin cifrar.

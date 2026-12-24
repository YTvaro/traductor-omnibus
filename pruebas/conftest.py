"""Permite ejecutar todo con `python -m pytest pruebas`, sin preparar variables. OMNIBUS_SRC sigue sirviendo para probar otra copia."""
import os
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
os.environ.setdefault("OMNIBUS_SRC", str(AQUI.parent / "traductor_omnibus.py"))
os.environ.setdefault("OMNIBUS_OUT", tempfile.mkdtemp(prefix="omnibus_pruebas_"))

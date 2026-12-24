"""Pruebas del lector/escritor de .pck de Godot con paquetes SINTETICOS construidos aqui (no son de ningun juego real)."""
import hashlib
import importlib.util
import json
import os
import random
import struct
import sys
from pathlib import Path

import pytest

SRC = os.environ["OMNIBUS_SRC"]
OBS = {}
SALIDA = Path(os.environ.get("OMNIBUS_OUT", "/tmp")) / "godot_obs.json"


@pytest.fixture(scope="module")
def omn(tmp_path_factory):
    os.environ["HOME"] = str(tmp_path_factory.mktemp("h"))
    spec = importlib.util.spec_from_file_location("omn3", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module", autouse=True)
def _volcar():
    yield
    SALIDA.write_text(json.dumps(OBS, ensure_ascii=False, indent=1), encoding="utf-8")


def al(x, a=32):
    return -(-x // a) * a


ARCHIVOS = {
    "res://project.godot": b"config_version=4\n[application]\nconfig/name=\"Demo\"\n",
    "res://dialog.gd": b'extends Node\nvar l = ["Rose||Hello there, who is it?"]\n',
    "res://data/strings.json": json.dumps({"start": "Start Game"}).encode(),
    "res://img/a.png": bytes(range(256)) * 3,
}


def nombre_bytes(n):
    b = n.encode()
    return b + bytes(-len(b) % 4)


def construir(version, archivos=ARCHIVOS, relativo=True):
    nombres = list(archivos)
    if version == 1:
        tam_cab = 20 + 64
        tam_dir = 4 + sum(4 + len(nombre_bytes(n)) + 32 for n in nombres)
        pos = al(tam_cab + tam_dir)
        offs = []
        for n in nombres:
            offs.append(pos)
            pos = al(pos + len(archivos[n]))
        d = struct.pack("<I", len(nombres))
        for n, o in zip(nombres, offs):
            d += struct.pack("<I", len(nombre_bytes(n))) + nombre_bytes(n) + struct.pack("<QQ", o, len(archivos[n])) + hashlib.md5(archivos[n]).digest()
        h = b"GDPC" + struct.pack("<4I", 1, 3, 6, 0) + bytes(64)
        out = bytearray(h + d)
        for n, o in zip(nombres, offs):
            out += bytes(o - len(out)) + archivos[n]
        return bytes(out)
    if version == 2:
        tam_cab = 20 + 12 + 64
        tam_dir = 4 + sum(4 + len(nombre_bytes(n)) + 36 for n in nombres)
        base = al(tam_cab + tam_dir)
        offs, pos = [], base
        for n in nombres:
            offs.append(pos)
            pos = al(pos + len(archivos[n]))
        d = struct.pack("<I", len(nombres))
        for n, o in zip(nombres, offs):
            d += struct.pack("<I", len(nombre_bytes(n))) + nombre_bytes(n) + struct.pack("<QQ", o - base, len(archivos[n])) + hashlib.md5(archivos[n]).digest() + struct.pack("<I", 0)
        out = bytearray(b"GDPC" + struct.pack("<4I", 2, 4, 2, 0) + struct.pack("<IQ", 0, base) + bytes(64) + d)
        for n, o in zip(nombres, offs):
            out += bytes(o - len(out)) + archivos[n]
        return bytes(out)
    if version == 3:
        tam_cab = 20 + 12 + 8 + 64
        base = al(tam_cab)
        offs, pos = [], base
        for n in nombres:
            offs.append(pos)
            pos = al(pos + len(archivos[n]))
        dir_ofs = pos
        d = struct.pack("<I", len(nombres))
        for n, o in zip(nombres, offs):
            d += struct.pack("<I", len(nombre_bytes(n))) + nombre_bytes(n) + struct.pack("<QQ", o - base, len(archivos[n])) + hashlib.md5(archivos[n]).digest() + struct.pack("<I", 0)
        h = b"GDPC" + struct.pack("<4I", 3, 4, 4, 0) + struct.pack("<IQ", 2, base) + struct.pack("<Q", dir_ofs) + bytes(64)
        out = bytearray(h + bytes(base - len(h)))
        for n, o in zip(nombres, offs):
            out += bytes(o - len(out)) + archivos[n]
        out += bytes(dir_ofs - len(out)) + d
        return bytes(out)
    raise ValueError


@pytest.mark.parametrize("version", [1, 2, 3])
def test_lectura_y_roundtrip(omn, tmp_path, version):
    p = tmp_path / f"v{version}.pck"
    p.write_bytes(construir(version))
    pck = omn.Pck(p)
    assert pck.version == version
    for n, datos in ARCHIVOS.items():
        assert pck.leer(n) == datos
    # sustituir un archivo por otro mas largo y anadir otro
    nuevo = b'extends Node\nvar l = ["Rose||Hola, quien es? " + "x" * 300]\n'
    dst = tmp_path / f"v{version}_out.pck"
    pck.escribir(dst, {"res://dialog.gd": nuevo, "res://nuevo.txt": b"hola"}, set())
    q = omn.Pck(dst)
    assert q.leer("res://dialog.gd") == nuevo
    assert q.leer("res://nuevo.txt") == b"hola"
    for n in ("res://project.godot", "res://data/strings.json", "res://img/a.png"):
        assert q.leer(n) == ARCHIVOS[n]
    OBS[f"roundtrip_v{version}"] = "ok"


def test_pck_basura_solo_lanza_errores_controlados(omn, tmp_path):
    base = bytearray(construir(3))
    rnd = random.Random(1234)
    otros, controlados, abiertos_ok = [], 0, 0
    for i in range(400):
        b = bytearray(base)
        for _ in range(rnd.choice((1, 2, 4, 8))):
            b[rnd.randrange(len(b))] = rnd.randrange(256)
        if rnd.random() < 0.2:
            b = b[: rnd.randrange(8, len(b))]
        p = tmp_path / "f.pck"
        p.write_bytes(bytes(b))
        try:
            omn.Pck(p)
            abiertos_ok += 1
        except (omn.PckError, omn.NoEsGodot, OSError):   # OSError lo captura el llamador
            controlados += 1
        except Exception as e:          # cualquier otra cosa seria un fallo no controlado
            otros.append(f"{type(e).__name__}: {e}")
    OBS["fuzz_pck_v3"] = {"casos": 400, "controlados": controlados, "abiertos": abiertos_ok, "excepciones_no_controladas": sorted(set(otros))[:8]}
    assert not otros, otros[:5]


def test_pck_directorio_enorme_no_cuelga(omn, tmp_path):
    h = b"GDPC" + struct.pack("<4I", 1, 3, 6, 0) + bytes(64) + struct.pack("<I", 4_999_999)
    p = tmp_path / "big.pck"
    p.write_bytes(h + b"\x00" * 100)
    import time
    t0 = time.time()
    with pytest.raises((omn.PckError, omn.NoEsGodot)):
        omn.Pck(p)
    OBS["pck_dir_enorme_seg"] = round(time.time() - t0, 2)


def test_pck_wwise_ignorado(omn, tmp_path):
    p = tmp_path / "audio.pck"
    p.write_bytes(b"AKPK" + bytes(100))
    with pytest.raises(omn.NoEsGodot):
        omn.Pck(p)

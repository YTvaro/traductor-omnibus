"""Unity con Addressables: el catalogo guarda el CRC de cada .bundle y el juego rechaza el que no coincide.
El catalogo y los paquetes son SINTETICOS; el formato es el de ContentCatalogData y SerializationUtilities de Unity."""
import base64
import importlib.util
import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e_lib as L  # noqa: E402
import fake_ollama as fo  # noqa: E402

RUTA = "{UnityEngine.AddressableAssets.Addressables.RuntimePath}\\StandaloneWindows64\\"
CRC = {"datos.bundle": 3735928559, "otro.bundle": 1234567890, "sin_crc.bundle": 0}


def catalogo(crcs=CRC, prefijos=False, extra_id="Assets/Escenas/Inicio.unity"):
    ids, extra, entradas = [], b"", []
    for i, (nombre, crc) in enumerate(crcs.items()):
        ids.append(f"0#{nombre}" if prefijos else RUTA + nombre)
        op = json.dumps({"m_Hash": f"{i:032x}", "m_Crc": crc, "m_Timeout": 0, "m_BundleName": nombre[:-7], "m_BundleSize": 4096},
                        separators=(",", ":")).encode("utf-16-le")
        entradas.append((i, 0, -1, 0, len(extra), i, 0))
        extra += b"\x07" + b"".join(bytes([len(n)]) + n for n in (b"Unity.ResourceManager, Version=0.0.0.0", b"Opciones.De.Paquete"))
        extra += struct.pack("<i", len(op)) + op
    ids.append(extra_id)
    entradas.append((len(ids) - 1, 1, 0, 0, -1, len(ids) - 1, 1))      # un recurso sin datos propios
    ent = struct.pack("<i", len(entradas)) + b"".join(struct.pack("<7i", *e) for e in entradas)
    d = {"m_LocatorId": "AddressablesMainContentCatalog", "m_InternalIds": ids, "m_EntryDataString": base64.b64encode(ent).decode(),
         "m_ExtraDataString": base64.b64encode(extra).decode(), "m_InternalIdPrefixes": [RUTA] if prefijos else []}
    return json.dumps(d, separators=(",", ":")).encode("utf-8")


def leer_crcs(raw):
    """Lee el catalogo como lo hace Unity: recorre los objetos uno detras de otro, por su longitud."""
    d = json.loads(raw)
    x, p, res = base64.b64decode(d["m_ExtraDataString"]), 0, {}
    while p < len(x):
        assert x[p] == 7
        p += 1
        for _ in range(2):
            p += 1 + x[p]
        n = struct.unpack_from("<i", x, p)[0]
        o = json.loads(x[p + 4:p + 4 + n].decode("utf-16-le"))
        res[o["m_BundleName"] + ".bundle"] = o["m_Crc"]
        p += 4 + n
    return res


@pytest.fixture(scope="module")
def omn(tmp_path_factory):
    spec = importlib.util.spec_from_file_location("omn_addressables", L.SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.parametrize("prefijos", [False, True])
def test_solo_cambia_el_crc_pedido(omn, prefijos):
    raw = catalogo(prefijos=prefijos)
    nuevo, n = omn._catalogo_sin_crc(raw, {"datos.bundle"})
    assert n == 1 and leer_crcs(nuevo) == {**CRC, "datos.bundle": 0} and len(nuevo) == len(raw)
    a, b = json.loads(raw), json.loads(nuevo)
    a.pop("m_ExtraDataString"), b.pop("m_ExtraDataString")
    assert a == b
    assert omn._catalogo_sin_crc(nuevo, {"datos.bundle"}) == (nuevo, 0)
    assert omn._catalogo_sin_crc(raw, {"ajeno.bundle"}) == (raw, 0)
    assert omn._catalogo_sin_crc(raw, None)[1] == 2


def test_reconoce_la_misma_version(omn):
    raw = catalogo()
    assert omn._mismo_catalogo(raw, omn._catalogo_sin_crc(raw, {"datos.bundle"})[0])
    assert not omn._mismo_catalogo(raw, catalogo(extra_id="Assets/Escenas/Final.unity"))


def test_el_catalogo_no_se_trata_como_texto(omn, tmp_path, monkeypatch):
    import argparse
    p = tmp_path / "catalog.json"
    p.write_bytes(catalogo())
    monkeypatch.setattr(omn.HGenerico, "claves", {"m_locatorid"})
    assert omn.detectar(p, tmp_path, argparse.Namespace(tipo="auto")) is None


@pytest.fixture(scope="module")
def servidor():
    srv, url = fo.arrancar()
    yield url
    srv.shutdown()


@pytest.fixture
def juego(tmp_path):
    unity = pytest.importorskip("test_unity")
    fo.reset()
    g, p = unity.crear(tmp_path, ".bundle")
    aa = g / "Demo_Data/StreamingAssets/aa"
    (aa / "StandaloneWindows64").mkdir(parents=True)
    b = p.rename(aa / "StandaloneWindows64/datos.bundle")
    cat = aa / "catalog.json"
    cat.write_bytes(catalogo())
    return g, cat, b, lambda: unity.leer(b)["Npc"] == unity.FINE_ES


def test_traducir_y_restaurar(servidor, juego):
    g, cat, b, traducido = juego
    cat0, b0 = cat.read_bytes(), b.read_bytes()
    copia = cat.with_name("catalog.json.bak")
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si")
    assert rc == 0 and traducido() and leer_crcs(cat.read_bytes()) == {**CRC, "datos.bundle": 0}, out[-2500:]
    assert copia.read_bytes() == cat0
    assert not any("m_InternalIds" in json.dumps(p) for p in fo.Estado.peticiones)
    antes = L.arbol_hash(g)
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si")                    # repetir no cambia nada del juego
    assert rc == 0 and L.arbol_hash(g)[cat.relative_to(g).as_posix()] == antes[cat.relative_to(g).as_posix()]
    L.ejecutar(g, servidor, "--restaurar", "texto")                          # los paquetes siguen traducidos
    assert traducido() and leer_crcs(cat.read_bytes())["datos.bundle"] == 0
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar")
    assert rc == 0 and cat.read_bytes() == cat0 and b.read_bytes() == b0, out


def test_juego_ya_traducido_por_una_version_anterior(servidor, juego):
    g, cat, b, traducido = juego
    cat0 = cat.read_bytes()
    L.ejecutar(g, servidor, "--unity", "si")
    cat.with_name("catalog.json.bak").unlink()
    cat.write_bytes(cat0)
    L.ejecutar(g, servidor, "--solo-reinyectar")
    assert traducido() and leer_crcs(cat.read_bytes()) == {**CRC, "datos.bundle": 0}


def test_catalogo_de_una_version_nueva(servidor, juego):
    """Tras actualizar el juego se guarda otra copia, y --restaurar nunca pone el catalogo viejo encima del nuevo."""
    g, cat, b, _ = juego
    cat0 = cat.read_bytes()
    L.ejecutar(g, servidor, "--unity", "si")
    nuevo = catalogo({**CRC, "mas.bundle": 77})
    cat.write_bytes(nuevo)
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar")
    assert rc == 0 and cat.read_bytes() == nuevo and "otra version" in out, out
    L.ejecutar(g, servidor, "--unity", "si", "--reaplicar")
    assert leer_crcs(cat.read_bytes()) == {**CRC, "mas.bundle": 77, "datos.bundle": 0}
    assert cat.with_name("catalog.json.bak").read_bytes() == cat0 and cat.with_name("catalog.json.bak2").read_bytes() == nuevo
    L.ejecutar(g, servidor, "--restaurar")
    assert cat.read_bytes() == nuevo


def test_catalogo_ilegible_no_se_sustituye_el_paquete(servidor, juego):
    g, cat, b, _ = juego
    cat.write_bytes(b'{"m_ExtraDataString":"AAAA"}')
    antes = b.read_bytes()
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si")
    assert rc == 3 and b.read_bytes() == antes and "Traceback" not in out, out[-2000:]


def test_catalogo_binario_avisa(servidor, juego):
    g, cat, b, traducido = juego
    cat.unlink()
    cat.with_name("catalog.bin").write_bytes(b"\0" * 64)
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si")
    assert traducido() and "no sabe ajustarlo" in out, out[-2000:]


# ---------- N-29: catalog.bin (Addressables 2)
HUELLA, OTRA = "0a" * 16, "bc" * 16


def catalogo_bin(fichas):
    """Las fichas como las escribe AssetBundleRequestOptionsSerializationAdapter: huella, opciones y cinco enteros."""
    raw = bytearray(struct.pack("<Ii", 0x0de38942, 2) + b"\0" * 28 + b"xyz")      # las fichas no van alineadas
    for huella, crc, tam in fichas:
        h = len(raw)
        raw += bytes.fromhex(huella)
        op = len(raw)
        raw += struct.pack("<hBBI", 0, 32, 0, 21)
        raw += struct.pack("<5I", h, 0x40000009, crc, tam, op)
    return bytes(raw)


def crcs_bin(raw):
    return [struct.unpack_from("<I", raw, 39 + 44 * i + 24 + 8)[0] for i in range((len(raw) - 39) // 44)]


@pytest.fixture
def juego_bin(juego):
    g, cat, b, _ = juego
    cat.unlink()
    unity = pytest.importorskip("test_unity")
    b = b.rename(b.with_name(f"guiones_{HUELLA}.bundle"))
    cat = cat.with_name("catalog.bin")
    cat.write_bytes(catalogo_bin([(OTRA, 0xBBBB2222, 777), (HUELLA, 0xAAAA1111, b.stat().st_size)]))
    return g, cat, b, lambda: unity.leer(b)["Npc"] == unity.FINE_ES


def test_catalogo_bin_traducir_y_restaurar(servidor, juego_bin):
    g, cat, b, traducido = juego_bin
    cat0, b0 = cat.read_bytes(), b.read_bytes()
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si")
    assert rc == 0 and traducido() and crcs_bin(cat.read_bytes()) == [0xBBBB2222, 0], out[-2500:]
    assert "no sabe ajustarlo" not in out and cat.with_name("catalog.bin.bak").read_bytes() == cat0
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si", "--reaplicar")      # el paquete ya tiene otro tamano
    assert rc == 0 and crcs_bin(cat.read_bytes()) == [0xBBBB2222, 0] and not cat.with_name("catalog.bin.bak2").exists(), out[-2500:]
    L.ejecutar(g, servidor, "--restaurar", "texto")
    assert crcs_bin(cat.read_bytes()) == [0xBBBB2222, 0]
    rc, out, _ = L.ejecutar(g, servidor, "--restaurar")
    assert rc == 0 and cat.read_bytes() == cat0 and b.read_bytes() == b0, out


def test_catalogo_bin_dudoso_no_se_sustituye_el_paquete(servidor, juego_bin):
    g, cat, b, _ = juego_bin
    cat.write_bytes(catalogo_bin([(HUELLA, 0xAAAA1111, 12345)]))
    antes = cat.read_bytes(), b.read_bytes()
    rc, out, _ = L.ejecutar(g, servidor, "--unity", "si")
    assert rc == 3 and (cat.read_bytes(), b.read_bytes()) == antes and "no se encuentra el CRC" in out, out[-2500:]


def test_catalogo_bin_que_ficha_se_cambia(omn):
    n = f"guiones_{HUELLA}.bundle"
    raw = catalogo_bin([(HUELLA, 5, 1000), (OTRA, 6, 2000)])
    assert crcs_bin(omn._catalogo_bin_sin_crc(raw, {n}, {n: {999, 1000}})[0]) == [0, 6]
    # sin huella en el nombre se busca por el tamano, y si hay dos iguales no se elige ninguna
    assert crcs_bin(omn._catalogo_bin_sin_crc(raw, {"voces.bundle"}, {"voces.bundle": {2000}})[0]) == [5, 0]
    doble = catalogo_bin([(HUELLA, 5, 1000), (OTRA, 6, 1000)])
    assert omn._catalogo_bin_sin_crc(doble, {"voces.bundle"}, {"voces.bundle": {1000}}) == (doble, 0, ["voces.bundle"])
    # un paquete que el catalogo no nombra (de otra version) no impide seguir
    viejo = f"guiones_{'cd' * 16}.bundle"
    assert omn._catalogo_bin_sin_crc(raw, {viejo, "level0"}, {viejo: {3000}}) == (raw, 0, [])


def test_catalogo_bin_misma_version(omn):
    raw = catalogo_bin([(HUELLA, 5, 1000)])
    assert omn._mismo_catalogo(raw, catalogo_bin([(HUELLA, 0, 1000)]))
    assert not omn._mismo_catalogo(raw, catalogo_bin([(HUELLA, 5, 1001)]))


def test_dry_run_no_toca_el_catalogo(servidor, juego):
    g = juego[0]
    antes = L.arbol_hash(g)
    L.ejecutar(g, servidor, "--unity", "si", "--dry-run")
    assert L.arbol_hash(g) == antes

"""Compara modelos de Ollama con las mismas frases y las mismas comprobaciones que usa traductor_omnibus.py.

    python evaluacion/evaluar_modelos.py modelo1 modelo2 ...            (Ollama abierto y los modelos ya descargados)
    python evaluacion/evaluar_modelos.py modelo1 --idioma ja --lineas 20

No toca ningun juego ni la memoria del traductor: trabaja en una carpeta temporal. Deja en resultados_evaluacion/ una tabla y,
por modelo, cada frase con su traduccion. chrF mide el parecido con una traduccion de referencia (0 a 100): sirve para comparar
modelos entre si, no es una nota absoluta, porque una buena traduccion puede no parecerse a la referencia."""
import argparse
import importlib.util
import json
import re
import sys
import tempfile
import time
import types
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def cargar():
    spec = importlib.util.spec_from_file_location("omnibus", AQUI.parent / "traductor_omnibus.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def corpus(idioma: str, lineas: int) -> list[tuple[str, str]]:
    filas = [ln.split("\t") for ln in (AQUI / f"corpus_{idioma}.tsv").read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [(o, r) for o, r in filas][:lineas or None]


def chrf(pares: list[tuple[str, str]], n_max: int = 6, beta: float = 2.0) -> float:
    """chrF del conjunto (n-gramas de caracteres de 1 a 6, sin espacios), media de F por orden."""
    fs = []
    for n in range(1, n_max + 1):
        comunes = hip = ref = 0
        for h, r in pares:
            a, b = ("".join(x.split()) for x in (h, r))
            ca, cb = (Counter(x[i:i + n] for i in range(len(x) - n + 1)) for x in (a, b))
            comunes, hip, ref = comunes + sum((ca & cb).values()), hip + sum(ca.values()), ref + sum(cb.values())
        if hip and ref:
            p, c = comunes / hip, comunes / ref
            fs.append((1 + beta ** 2) * p * c / (beta ** 2 * p + c) if p + c else 0.0)
    return 100 * sum(fs) / len(fs) if fs else 0.0


def evaluar(om, modelo: str, idioma: str, url: str, lineas: int, tmp: Path) -> tuple[dict, list[dict]]:
    pares = corpus(idioma, lineas)
    base = tmp / re.sub(r"\W+", "_", f"{modelo}_{idioma}")
    base.mkdir()
    args = types.SimpleNamespace(model=modelo, batch=12, reintentar_todo=False, revisar=False, no_backup=False, base=base)
    tr = om.Traductor(url, modelo)
    tr.comprobar()
    mem = om.Memoria(None, base, True, False)
    tr.mem = mem
    ctx = om.Ctx(tr, base, args, mem)
    fmt = om.HANDLERS["renpy"].fmt
    primera = Counter()
    lote = tr.lote

    def espia(items, *a, **k):   # lo que contesta el modelo a la primera, antes de reintentos y arreglos
        res = lote(items, *a, **k)
        for clave, src in items.items():
            marcas = sorted(re.findall(r"\[T\d+\]", src))
            if marcas:
                primera["con_etiquetas"] += 1
                primera["conservadas"] += sorted(re.findall(r"\[T\d+\]", str(res.get(clave, "")))) == marcas
        return res
    tr.lote = espia
    textos = [o for o, _ in pares]
    t0 = time.time()
    fallos = om.traducir_items(ctx, list(enumerate(textos)), fmt,
                               lambda a, b: om.contexto_doc(textos, lambda i: ctx.cache.get(textos[i], textos[i]), fmt, a, b), modelo)
    seg = time.time() - t0
    hechas = [(ctx.cache[o], r) for o, r in pares if o in ctx.cache]
    detalle = [{"original": o, "referencia": r, "traduccion": ctx.cache.get(o, ""), "motivo": fallos.get(o, ""),
                "rechazada": ctx.dudosas.get(o, ("", ""))[1]} for o, r in pares]
    return {"modelo": modelo, "idioma": idioma, "lineas": len(pares), "aceptadas": len(hechas),
            "etiquetas_a_la_primera": f"{primera['conservadas']}/{primera['con_etiquetas']}", "dudosas": len(ctx.dudosas),
            "chrf": round(chrf(hechas), 1), "segundos": round(seg), "tokens_s": round(tr.velocidad() or 0, 1),
            "motivos": dict(Counter(fallos.values()))}, detalle


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("modelos", nargs="+")
    ap.add_argument("--idioma", choices=["en", "ja", "ambos"], default="ambos")
    ap.add_argument("--lineas", type=int, default=0, help="usar solo las N primeras frases de cada idioma (0 = las 100)")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--salida", default="resultados_evaluacion")
    a = ap.parse_args()
    om = cargar()
    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    filas = []
    with tempfile.TemporaryDirectory(prefix="omnibus_eval_") as tmp:
        for modelo in a.modelos:
            for idioma in (("en", "ja") if a.idioma == "ambos" else (a.idioma,)):
                print(f"\n== {modelo} ({idioma})")
                try:
                    fila, detalle = evaluar(om, modelo, idioma, a.url, a.lineas, Path(tmp))
                except (SystemExit, om.OllamaCaido) as e:
                    print(f"No se ha podido evaluar {modelo}: {e}")
                    continue
                filas.append(fila)
                (salida / (re.sub(r"\W+", "_", f"{modelo}_{idioma}") + ".json")).write_text(
                    json.dumps(detalle, ensure_ascii=False, indent=1), encoding="utf-8")
    if not filas:
        sys.exit("No se ha evaluado ningun modelo.")
    cab = ["modelo", "idioma", "lineas", "aceptadas", "etiquetas_a_la_primera", "dudosas", "chrf", "segundos", "tokens_s"]
    tabla = "\n".join(["| " + " | ".join(cab) + " |", "|" + " --- |" * len(cab)]
                      + ["| " + " | ".join(str(f[c]) for c in cab) + " |" for f in filas]
                      + ["", "Motivos de lo no aceptado:"] + [f"- {f['modelo']} ({f['idioma']}): {f['motivos'] or 'ninguno'}" for f in filas])
    (salida / "tabla.md").write_text(tabla + "\n", encoding="utf-8")
    print("\n" + tabla + f"\n\nDetalle en {salida.resolve()}")


if __name__ == "__main__":
    main()

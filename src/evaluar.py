import json

from config import CANDIDATOS, CONFIG_DEFECTO, CONFIGS, K_DEFECTO, RAIZ
from ingesta import abrir_coleccion
from recuperacion import buscar, buscar_con_traza

METRICAS = ["sección@1", "sección@3", "documento@1", "documento@3"]
CONSULTAS_EXACTAS = [
    ("REM-1042", "borrador.cliente", "catalogo", "REM-1042 Remera Lola manga corta"),
    ("REM-1024", "borrador.cliente", "catalogo", "REM-1024 Remera Nina manga corta"),
    ("JEA-2210", "borrador.cliente", "catalogo", "JEA-2210 Jean mom Roma negro elastizado"),
    ("curva JEA-2201", "borrador.cliente", "catalogo", "JEA-2201 Jean mom Roma celeste"),
    ("precio BUZ-3150", "borrador.cliente", "catalogo", "BUZ-3150 Buzo Alma cuello redondo"),
    ("colores del VES-4804", "borrador.cliente", "catalogo", "VES-4804 Vestido Greta de morley"),
    ("TOP-9160", "borrador.cliente", "catalogo", "TOP-9160 Top Luz de satén"),
    ("Vestido Olivia largo", "borrador.cliente", "catalogo", "VES-4480 Vestido Olivia largo"),
    ("Cruz del Sur", "borrador.cliente", "envios_y_cambios", "Envíos por expreso al interior"),
    ("Tienda Las Magnolias", "dueno.lyk", "acuerdos_clientes", "Tienda Las Magnolias (CLI-0208)"),
]


def medir(preguntas, coleccion):
    aciertos = dict.fromkeys(METRICAS, 0)
    for p in preguntas:
        resultados = buscar(p["consulta"], p["usuario"], k=3, coleccion=coleccion)
        secciones = [(r["documento"], r["seccion"]) == (p["documento"], p["seccion"]) for r in resultados]
        documentos = [r["documento"] == p["documento"] for r in resultados]
        for k in (1, 3):
            aciertos[f"sección@{k}"] += any(secciones[:k])
            aciertos[f"documento@{k}"] += any(documentos[:k])
        detalle = " ".join(f"{m}={'sí' if any(v[:k]) else 'no'}" for m, v, k in (
            ("s@1", secciones, 1), ("s@3", secciones, 3), ("d@1", documentos, 1), ("d@3", documentos, 3)))
        print(f"  {p['id']} {detalle}  {p['consulta']}")
    return aciertos


def revisar_restringida(p, coleccion):
    dueno = buscar(p["consulta"], "dueno.lyk", k=K_DEFECTO, coleccion=coleccion)
    traza = buscar_con_traza(p["consulta"], p["usuario"], coleccion=coleccion)
    lo_ve = any(r["documento"] == p["documento"] for r in dueno)
    filtrado = all(
        f["documento"] != p["documento"] for lista in ("vectorial", "bm25", "rrf") for f in traza[lista]
    )
    print(
        f"  {p['id']} {p['documento']}: dueno.lyk {'lo encuentra' if lo_ve else 'NO lo encuentra'} (k={K_DEFECTO}), "
        f"{p['usuario']} {'no lo ve' if filtrado else 'LO VE'}"
    )


def puesto(filas, documento, seccion):
    return next((f["puesto"] for f in filas if (f["documento"], f["seccion"]) == (documento, seccion)), None)


def comparar_busquedas(coleccion):
    print("| Consulta | Puesto solo vectorial | Puesto híbrida | Híbrida |")
    print("|---|---|---|---|")
    cuenta = {"gana": 0, "empata": 0, "pierde": 0}
    for consulta, usuario, documento, seccion in CONSULTAS_EXACTAS:
        traza = buscar_con_traza(consulta, usuario, coleccion=coleccion)
        v = puesto(traza["vectorial"], documento, seccion)
        h = puesto(traza["rrf"], documento, seccion)
        orden_v, orden_h = v or float("inf"), h or float("inf")
        estado = "gana" if orden_h < orden_v else "empata" if orden_h == orden_v else "pierde"
        cuenta[estado] += 1
        print(f"| {consulta} | {v or 'no aparece'} | {h or 'no aparece'} | {estado} |")
    print(f"\nHíbrida contra vectorial: {cuenta['gana']} gana, {cuenta['empata']} empata, {cuenta['pierde']} pierde.")


def barrer_k(preguntas, coleccion):
    puestos = {"vectorial": [], "rrf": []}
    caracteres = [0] * CANDIDATOS
    for p in preguntas:
        traza = buscar_con_traza(p["consulta"], p["usuario"], coleccion=coleccion)
        for lista in puestos:
            puestos[lista].append(puesto(traza[lista], p["documento"], p["seccion"]))
        for k in range(CANDIDATOS):
            caracteres[k] += sum(len(f["texto"]) for f in traza["rrf"][: k + 1])
        if (puestos["rrf"][-1] or CANDIDATOS + 1) > 1:
            print(f"  {p['id']} vectorial={puestos['vectorial'][-1]} híbrida={puestos['rrf'][-1]}  {p['consulta']}")
    n = len(preguntas)
    print("\n| k | Vectorial | Híbrida | Caracteres promedio al LLM |\n|---|---|---|---|")
    for k in range(1, CANDIDATOS + 1):
        v, h = (sum(x is not None and x <= k for x in puestos[lista]) for lista in ("vectorial", "rrf"))
        print(f"| {k} | {v}/{n} | {h}/{n} | {caracteres[k - 1] // n} |")


def main():
    preguntas = json.loads((RAIZ / "preguntas.json").read_text(encoding="utf-8"))
    por_tipo = {t: [p for p in preguntas if p["tipo"] == t] for t in ("normal", "sin_respuesta", "restringida")}
    colecciones = {c: abrir_coleccion(c) for c in CONFIGS}
    puntajes = {}
    for config, coleccion in colecciones.items():
        print(f"\n## Configuración {config} {CONFIGS[config]}")
        print("Preguntas normales:")
        puntajes[config] = medir(por_tipo["normal"], coleccion)
        print("Preguntas restringidas:")
        for p in por_tipo["restringida"]:
            revisar_restringida(p, coleccion)

    total = len(por_tipo["normal"])
    print(f"\n## Resumen (aciertos sobre {total} preguntas normales)")
    print("| Configuración | " + " | ".join(METRICAS) + " |")
    print("|---" * (len(METRICAS) + 1) + "|")
    for config, a in puntajes.items():
        print(f"| {config} | " + " | ".join(f"{a[m]}/{total}" for m in METRICAS) + " |")
    print("\nSin respuesta en los documentos, no medibles con top-k (el buscador siempre devuelve algo):")
    for p in por_tipo["sin_respuesta"]:
        print(f"  {p['id']} {p['consulta']}")

    claves = {c: [a[m] for m in METRICAS] for c, a in puntajes.items()}
    mejor = max(claves.values())
    ganadoras = [c for c, v in claves.items() if v == mejor]
    print(f"\nRegla: gana la que tiene más aciertos comparando en orden {', '.join(METRICAS)}.")
    if len(ganadoras) > 1:
        elegida = CONFIG_DEFECTO
        print(f"Resultado: empate entre {' y '.join(ganadoras)}. Se mantiene {CONFIG_DEFECTO} por defecto.")
    else:
        elegida = ganadoras[0]
        print(f"Resultado: gana {elegida}.")

    print(f"\n## Vectorial contra híbrida en términos exactos (configuración {elegida})")
    comparar_busquedas(colecciones[elegida])

    extra = json.loads((RAIZ / "preguntas_extra.json").read_text(encoding="utf-8"))
    for config, coleccion in colecciones.items():
        print(f"\n## Barrido de k, sección correcta, preguntas normales más extra (configuración {config})")
        print("Preguntas donde la híbrida no la pone primera:")
        barrer_k(por_tipo["normal"] + extra, coleccion)


if __name__ == "__main__":
    main()

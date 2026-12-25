import re
import unicodedata

from rank_bm25 import BM25Okapi

from config import CANDIDATOS, K_DEFECTO, RRF_K, USUARIOS
from ingesta import abrir_coleccion

STOPWORDS = set(
    "a al algo como con cual cuales cuando cuanto de del desde donde e el ella en entre es esa ese eso esta este "
    "esto hay la las le les lo los me mi mis muy no nos o para pero por que se si sin sobre son su sus te tiene "
    "tienen tu un una unas uno unos y ya yo hola buen buenas buenos dia".split()
)


def tokenizar(texto):
    plano = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return [t for t in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", plano) if t not in STOPWORDS]


def rol_de(usuario):
    if usuario not in USUARIOS:
        raise PermissionError(f"Usuario desconocido: {usuario!r}")
    return USUARIOS[usuario]


def fusionar(ids_vectorial, ids_bm25):
    puestos_v = {id_: n for n, id_ in enumerate(ids_vectorial, 1)}
    puestos_b = {id_: n for n, id_ in enumerate(ids_bm25, 1)}
    filas = []
    for id_ in puestos_v.keys() | puestos_b.keys():
        pv, pb = puestos_v.get(id_), puestos_b.get(id_)
        av = 1 / (RRF_K + pv) if pv else 0.0
        ab = 1 / (RRF_K + pb) if pb else 0.0
        filas.append(
            {"fragmento_id": id_, "puesto_vectorial": pv, "puesto_bm25": pb,
             "aporte_vectorial": av, "aporte_bm25": ab, "puntaje": av + ab}
        )
    filas.sort(key=lambda f: (-f["puntaje"], f["fragmento_id"]))
    return [{"puesto": n, **fila} for n, fila in enumerate(filas, 1)]


def buscar_con_traza(consulta, usuario, k=K_DEFECTO, coleccion=None):
    rol = rol_de(usuario)
    filtro = {f"rol_{rol}": True}
    coleccion = coleccion or abrir_coleccion()
    visibles = coleccion.get(where=filtro, include=["documents", "metadatas"])
    fragmentos = {
        id_: {"fragmento_id": id_, "documento": meta["documento"], "seccion": meta["seccion"], "texto": texto}
        for id_, texto, meta in zip(visibles["ids"], visibles["documents"], visibles["metadatas"])
    }
    todos = {m["documento"] for m in coleccion.get(include=["metadatas"])["metadatas"]}
    documentos_visibles = sorted({f["documento"] for f in fragmentos.values()})
    terminos = tokenizar(consulta)
    vectorial, bm25 = [], []
    if fragmentos:
        hallados = coleccion.query(query_texts=[consulta], n_results=CANDIDATOS, where=filtro)
        vectorial = [
            {"puesto": n, **fragmentos[id_], "similitud": 1 - distancia}
            for n, (id_, distancia) in enumerate(zip(hallados["ids"][0], hallados["distances"][0]), 1)
        ]
        puntajes = BM25Okapi([tokenizar(f["texto"]) for f in fragmentos.values()]).get_scores(terminos)
        mejores = sorted(
            ((float(p), id_) for p, id_ in zip(puntajes, fragmentos) if p > 0), key=lambda x: (-x[0], x[1])
        )[:CANDIDATOS]
        bm25 = [{"puesto": n, **fragmentos[id_], "puntaje_bm25": p} for n, (p, id_) in enumerate(mejores, 1)]
    rrf = [
        {**fila, **fragmentos[fila["fragmento_id"]]}
        for fila in fusionar([f["fragmento_id"] for f in vectorial], [f["fragmento_id"] for f in bm25])
    ]
    claves = ("documento", "fragmento_id", "seccion", "texto", "puntaje")
    return {
        "consulta": consulta,
        "usuario": usuario,
        "rol": rol,
        "filtro": filtro,
        "k": k,
        "total": coleccion.count(),
        "visibles": len(fragmentos),
        "documentos_visibles": documentos_visibles,
        "documentos_excluidos": sorted(todos - set(documentos_visibles)),
        "vectorial": vectorial,
        "bm25": bm25,
        "terminos_bm25": terminos,
        "rrf": rrf,
        "resultados": [{c: f[c] for c in claves} for f in rrf[:k]],
    }


def buscar(consulta, usuario, k=K_DEFECTO, coleccion=None):
    return buscar_con_traza(consulta, usuario, k, coleccion)["resultados"]

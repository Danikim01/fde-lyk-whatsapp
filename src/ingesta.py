import hashlib
import re

import chromadb
from chromadb.utils.embedding_functions import OllamaEmbeddingFunction

from config import CHROMA, CONFIG_DEFECTO, CONFIGS, DOCS, MODELO_EMBEDDING, ROLES, URL_OLLAMA


def leer_documento(ruta):
    _, cabecera, cuerpo = ruta.read_text(encoding="utf-8").split("---", 2)
    meta = dict(linea.split(":", 1) for linea in cabecera.strip().splitlines())
    roles = [r.strip() for r in meta["roles"].split(",")]
    if set(roles) - set(ROLES):
        raise ValueError(f"Roles desconocidos en {ruta.name}: {set(roles) - set(ROLES)}")
    return meta["titulo"].strip(), roles, cuerpo


def partir(texto, tamano, solapamiento):
    if len(texto) <= tamano:
        return [texto]
    corte = tamano
    for separador in ("\n\n", "\n", ". ", " "):
        posicion = texto.rfind(separador, tamano // 2, tamano)
        if posicion != -1:
            corte = posicion + len(separador)
            break
    inicio = corte - solapamiento
    espacio = texto.find(" ", inicio, corte - 1)
    if espacio != -1:
        inicio = espacio + 1
    return [texto[:corte].strip()] + partir(texto[inicio:].strip(), tamano, solapamiento)


def secciones(titulo, cuerpo):
    previo, *partes = re.split(r"^## ", cuerpo, flags=re.MULTILINE)
    if previo.strip():
        yield titulo, previo.strip()
    for parte in partes:
        seccion, _, texto = parte.partition("\n")
        yield seccion.strip(), texto.strip()


def fragmentar(carpeta, config):
    for ruta in sorted(carpeta.glob("*.md")):
        titulo, roles, cuerpo = leer_documento(ruta)
        huella = hashlib.sha256(ruta.read_bytes()).hexdigest()
        n = 0
        for seccion, texto in secciones(titulo, cuerpo):
            for trozo in partir(texto, **CONFIGS[config]):
                metadatos = {
                    "documento": ruta.stem,
                    "seccion": seccion,
                    "hash": huella,
                    "roles": ",".join(roles),
                    **{f"rol_{rol}": rol in roles for rol in ROLES},
                }
                yield f"{ruta.stem}#{n}", f"{titulo} > {seccion}\n{trozo}", metadatos
                n += 1


def _embedder():
    return OllamaEmbeddingFunction(url=URL_OLLAMA, model_name=MODELO_EMBEDDING)


def ingestar(carpeta=DOCS, config=CONFIG_DEFECTO, embedder=None):
    ids, textos, metadatos = zip(*fragmentar(carpeta, config))
    cliente = chromadb.PersistentClient(path=str(CHROMA))
    nombre = f"lyk_{config}"
    if nombre in [c.name for c in cliente.list_collections()]:
        cliente.delete_collection(nombre)
    coleccion = cliente.create_collection(
        nombre, embedding_function=embedder or _embedder(), configuration={"hnsw": {"space": "cosine"}}
    )
    coleccion.add(ids=list(ids), documents=list(textos), metadatas=list(metadatos))
    return coleccion


def abrir_coleccion(config=CONFIG_DEFECTO, embedder=None):
    cliente = chromadb.PersistentClient(path=str(CHROMA))
    return cliente.get_collection(f"lyk_{config}", embedding_function=embedder or _embedder())


if __name__ == "__main__":
    for config in CONFIGS:
        metadatos = ingestar(config=config).get()["metadatas"]
        print(f"\nlyk_{config}: {len(metadatos)} fragmentos")
        for documento in sorted({m["documento"] for m in metadatos}):
            propios = [m for m in metadatos if m["documento"] == documento]
            print(f"  {documento}: {len(propios)} | {propios[0]['roles']}")
    print(f"\nMetadatos de ejemplo: {metadatos[0]}")

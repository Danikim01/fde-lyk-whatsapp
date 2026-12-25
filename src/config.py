from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs_cliente"
CHROMA = RAIZ / "chroma_db"
REGISTRO = RAIZ / "registros" / "respuestas.jsonl"

ROLES = ["cliente", "vendedora_sede_1", "vendedora_sede_2", "vendedora_sede_3", "dueno"]
USUARIOS = {
    "borrador.cliente": "cliente",
    "ana.sede1": "vendedora_sede_1",
    "bea.sede2": "vendedora_sede_2",
    "caro.sede3": "vendedora_sede_3",
    "dueno.lyk": "dueno",
}

CONFIGS = {
    "chico": {"tamano": 250, "solapamiento": 25},
    "mediano": {"tamano": 600, "solapamiento": 60},
}
CONFIG_DEFECTO = "mediano"
K_DEFECTO = 6
RRF_K = 60
CANDIDATOS = 10
MODELO_EMBEDDING = "bge-m3"
URL_OLLAMA = "http://localhost:11434"

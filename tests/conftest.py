import hashlib
import json
import sys
from pathlib import Path

import pytest
from chromadb import Documents, EmbeddingFunction, Embeddings

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import generacion
import ingesta
import motor


class EmbeddingFalso(EmbeddingFunction[Documents]):
    def __init__(self):
        pass

    def __call__(self, input: Documents) -> Embeddings:
        vectores = []
        for texto in input:
            vector = [0.0] * 64
            for palabra in texto.lower().split():
                vector[hashlib.sha256(palabra.encode()).digest()[0] % 64] += 1.0
            vector[0] += 0.1
            vectores.append(vector)
        return vectores

    @staticmethod
    def name():
        return "embedding_falso"

    def get_config(self):
        return {}

    @staticmethod
    def build_from_config(config):
        return EmbeddingFalso()


@pytest.fixture(scope="session")
def coleccion(tmp_path_factory):
    original = ingesta.CHROMA
    ingesta.CHROMA = tmp_path_factory.mktemp("chroma")
    yield ingesta.ingestar(embedder=EmbeddingFalso())
    ingesta.CHROMA = original


@pytest.fixture(autouse=True)
def registro(tmp_path, monkeypatch):
    ruta = tmp_path / "registros" / "respuestas.jsonl"
    monkeypatch.setattr(generacion, "REGISTRO", ruta)
    return ruta


@pytest.fixture
def modelo_falso(monkeypatch):
    llamadas = []
    respuesta = {
        "intencion": "consulta_politica",
        "items": [],
        "es_ambiguo": False,
        "requiere_aprobacion_humana": False,
        "borrador_respuesta": "El mínimo de la primera compra es de 18 prendas.",
        "confianza": 0.9,
        "requiere_humano": False,
        "fuentes": ["condiciones_venta"],
    }

    def llamar(messages, modelo, system=None):
        llamadas.append({"messages": list(messages), "system": system})
        return json.dumps(respuesta), {"tokens_entrada": 10, "tokens_salida": 5}

    monkeypatch.setattr(motor, "llamar_modelo", llamar)
    return llamadas, respuesta

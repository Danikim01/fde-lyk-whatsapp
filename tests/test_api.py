import pytest
from chromadb.errors import NotFoundError
from fastapi.testclient import TestClient

from config import K_DEFECTO
import api

cliente = TestClient(api.app)
CUERPO = {"consulta": "La REM-1042 viene en XL?", "usuario": "dueno.lyk", "destino": "cliente", "config": "chico", "k": 3}


@pytest.fixture(autouse=True)
def falsos(monkeypatch):
    monkeypatch.setattr(api, "abrir_coleccion", lambda config: config)
    monkeypatch.setattr(
        api, "buscar_con_traza", lambda consulta, usuario, k, coleccion: {"usuario": usuario, "k": k, "coleccion": coleccion}
    )
    monkeypatch.setattr(api, "responder", lambda entrada, k, coleccion: {"ok": True, "destino": entrada.destino})


def test_opciones():
    datos = cliente.get("/api/opciones").json()
    assert {"usuario": "ana.sede1", "rol": "vendedora_sede_1"} in datos["usuarios"]
    assert datos["k_defecto"] == K_DEFECTO and len(datos["ejemplos"]) == 3


@pytest.mark.parametrize("destino, esperado", [("cliente", "borrador.cliente"), ("interno", "dueno.lyk")])
def test_buscar_aplica_la_regla_del_lector(destino, esperado):
    respuesta = cliente.post("/api/buscar", json={**CUERPO, "destino": destino})
    assert respuesta.json() == {"usuario": esperado, "k": 3, "coleccion": "chico"}


@pytest.mark.parametrize("cambio", [{"consulta": "   "}, {"k": 0}, {"k": 11}, {"config": "enorme"}, {"destino": "otro"}])
def test_entrada_invalida(cambio):
    respuesta = cliente.post("/api/buscar", json={**CUERPO, **cambio})
    assert respuesta.status_code == 422
    assert respuesta.json()["detail"] == f"Datos inválidos en: {next(iter(cambio))}."


@pytest.mark.parametrize("ruta", ["/api/buscar", "/api/responder"])
def test_usuario_desconocido(monkeypatch, ruta):
    def rechaza(*args):
        raise PermissionError("nadie")

    monkeypatch.setattr(api, "buscar_con_traza", rechaza)
    monkeypatch.setattr(api, "responder", rechaza)
    respuesta = cliente.post(ruta, json={**CUERPO, "usuario": "nadie", "destino": "interno"})
    assert respuesta.status_code == 403


@pytest.mark.parametrize("error, codigo, texto", [
    (NotFoundError("secreto"), 409, "python src/ingesta.py"),
    (ConnectionError("secreto"), 503, "ollama serve"),
])
@pytest.mark.parametrize("ruta", ["/api/buscar", "/api/responder"])
def test_errores_de_busqueda(monkeypatch, ruta, error, codigo, texto):
    def falla(config):
        raise error

    monkeypatch.setattr(api, "abrir_coleccion", falla)
    respuesta = cliente.post(ruta, json=CUERPO)
    assert respuesta.status_code == codigo
    assert texto in respuesta.json()["detail"] and "secreto" not in respuesta.text


def test_modelo_no_disponible_no_filtra_el_detalle(monkeypatch):
    fallo = {"ok": False, "error": {"tipo": "api_error", "detalle": "sk-secreta"}}
    monkeypatch.setattr(api, "responder", lambda *a: fallo)
    respuesta = cliente.post("/api/responder", json=CUERPO)
    assert respuesta.status_code == 503
    assert "sk-secreta" not in respuesta.text


def test_responder():
    assert cliente.post("/api/responder", json=CUERPO).json() == {"ok": True, "destino": "cliente"}

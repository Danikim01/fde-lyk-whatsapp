from typing import Literal

import httpx
import ollama
from chromadb.errors import NotFoundError
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from config import CONFIG_DEFECTO, CONFIGS, K_DEFECTO, MODELO_EMBEDDING, RAIZ, RRF_K, USUARIOS
from generacion import responder, usuario_de_busqueda
from ingesta import abrir_coleccion
from motor import Entrada, Sede
from recuperacion import buscar_con_traza

EJEMPLOS = [
    "La REM-1042 viene en XL?",
    "Que hago si me llego una prenda fallada?",
    "Que margen tiene la REM-1042?",
]
MODELO_NO_DISPONIBLE = (
    "El modelo no está disponible. Revisá ANTHROPIC_API_KEY y, si usás Ollama, que esté levantado con `ollama serve`."
)

app = FastAPI(title="Visor de RAG híbrido - L&K")


class Busqueda(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    consulta: str = Field(min_length=3, max_length=1500)
    usuario: str
    destino: Literal["cliente", "interno"] = "cliente"
    config: Literal[tuple(CONFIGS)] = CONFIG_DEFECTO
    k: int = Field(default=K_DEFECTO, ge=1, le=10)


class Pedido(Busqueda):
    id_cliente: str = Field(default="CLI-0000", pattern=r"^CLI-\d{4}$")
    sede: Sede = Sede.sede_1


@app.exception_handler(RequestValidationError)
def entrada_invalida(request, exc):
    campos = ", ".join(sorted({str(e["loc"][-1]) for e in exc.errors()}))
    return JSONResponse({"detail": f"Datos inválidos en: {campos}."}, status_code=422)


@app.exception_handler(PermissionError)
def sin_permiso(request, exc):
    return JSONResponse({"detail": "Usuario desconocido: no tiene permisos para buscar."}, status_code=403)


@app.exception_handler(NotFoundError)
def sin_indice(request, exc):
    return JSONResponse(
        {"detail": "Todavía no hay índice. Creálo desde la raíz del repo con: python src/ingesta.py"}, status_code=409
    )


@app.exception_handler(ConnectionError)
@app.exception_handler(httpx.HTTPError)
@app.exception_handler(ollama.ResponseError)
def sin_ollama(request, exc):
    return JSONResponse(
        {"detail": f"Ollama no está disponible. Corré `ollama serve` y `ollama pull {MODELO_EMBEDDING}`."},
        status_code=503,
    )


@app.get("/api/opciones")
def opciones():
    return {
        "usuarios": [{"usuario": u, "rol": r} for u, r in USUARIOS.items()],
        "configs": [{"nombre": n, **c} for n, c in CONFIGS.items()],
        "config_defecto": CONFIG_DEFECTO,
        "k_defecto": K_DEFECTO,
        "rrf_k": RRF_K,
        "ejemplos": EJEMPLOS,
    }


@app.post("/api/buscar")
def buscar(datos: Busqueda):
    usuario = usuario_de_busqueda(usuario=datos.usuario, destino=datos.destino)
    return buscar_con_traza(datos.consulta, usuario, datos.k, abrir_coleccion(datos.config))


@app.post("/api/responder")
def generar(datos: Pedido):
    entrada = Entrada(
        id_cliente=datos.id_cliente,
        sede=datos.sede,
        mensaje=datos.consulta,
        usuario=datos.usuario,
        destino=datos.destino,
    )
    resultado = responder(entrada, datos.k, abrir_coleccion(datos.config))
    if not resultado["ok"] and resultado["error"]["tipo"].startswith("api_"):
        raise HTTPException(503, MODELO_NO_DISPONIBLE)
    return resultado


if (RAIZ / "web" / "dist").is_dir():
    app.mount("/", StaticFiles(directory=RAIZ / "web" / "dist", html=True), name="web")

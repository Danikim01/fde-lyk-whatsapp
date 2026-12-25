import os
import re
import time
import logging
from enum import Enum
from typing import Literal, Optional
from urllib.parse import urlparse

from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError
import anthropic

from prompts import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE, RETRY_PROMPT_TEMPLATE

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


# 1. CONTRATO DE DATOS (Pydantic)
class Sede(str, Enum):
    sede_1 = "sede_1"
    sede_2 = "sede_2"
    sede_3 = "sede_3"


class Intencion(str, Enum):
    consulta_stock_precio = "consulta_stock_precio"
    armar_pedido = "armar_pedido"
    consulta_politica = "consulta_politica"
    reclamo_o_cambio = "reclamo_o_cambio"
    descuento_especial = "descuento_especial"
    fuera_de_tema = "fuera_de_tema"


class Entrada(BaseModel):
    id_cliente: str = Field(pattern=r"^CLI-\d{4}$")
    sede: Sede
    mensaje: str = Field(min_length=3, max_length=1500)
    usuario: Optional[str] = None
    destino: Literal["cliente", "interno"] = "cliente"


class ItemPedido(BaseModel):
    prenda: str = Field(min_length=2)
    talle: Optional[str] = None
    color: Optional[str] = None
    cantidad: Optional[int] = Field(default=None, ge=1)


class Salida(BaseModel):
    intencion: Intencion
    items: list[ItemPedido] = Field(default_factory=list)
    es_ambiguo: bool
    requiere_aprobacion_humana: bool
    borrador_respuesta: str = Field(min_length=15)
    confianza: float = Field(ge=0.0, le=1.0)


# 2. CONFIGURACIÓN DE PRECIOS (USD por 1M de tokens)
# Fuente: precios publicados de Anthropic (ajustar si cambiás de modelo)
PRECIOS_USD_POR_1M = {
    "claude-haiku-4-5-20251001": {"entrada": 1.00, "salida": 5.00},
    "claude-haiku-4-5": {"entrada": 1.00, "salida": 5.00},
    "claude-3-5-haiku-latest": {"entrada": 0.80, "salida": 4.00},
    "claude-haiku-5-5": {"entrada": 1.00, "salida": 5.00}
}


def limpiar_json(texto: str) -> str:
    """Quita posibles fences markdown ```json ... ``` sin ocultar JSON malformado."""
    texto = texto.strip()
    bloque = re.match(r"^```(?:json)?\s*(.*?)\s*```$", texto, flags=re.DOTALL)
    return bloque.group(1).strip() if bloque else texto


# 3. LLAMADA REAL AL MODELO (Anthropic)
def llamar_modelo(messages: list[dict], modelo: str, system: str = SYSTEM_PROMPT) -> tuple[str, dict]:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("Falta la variable de entorno ANTHROPIC_API_KEY.")

    client = anthropic.Anthropic(api_key=api_key)
    respuesta = client.messages.create(
        model=modelo,
        max_tokens=2048,
        system=system,
        messages=messages,
    )
    texto = "".join(
        bloque.text for bloque in respuesta.content if bloque.type == "text"
    )
    uso = {
        "tokens_entrada": respuesta.usage.input_tokens,
        "tokens_salida": respuesta.usage.output_tokens,
    }
    return texto, uso


def calcular_costo_usd(uso: dict, modelo: str) -> float:
    local = urlparse(os.getenv("ANTHROPIC_BASE_URL", "")).hostname in ("localhost", "127.0.0.1")
    if local and modelo not in PRECIOS_USD_POR_1M:
        return 0.0
    tarifas = PRECIOS_USD_POR_1M.get(modelo, {"entrada": 1.00, "salida": 5.00})
    costo_entrada = (uso["tokens_entrada"] / 1_000_000) * tarifas["entrada"]
    costo_salida = (uso["tokens_salida"] / 1_000_000) * tarifas["salida"]
    return round(costo_entrada + costo_salida, 6)


def formatear_errores_pydantic(exc: ValidationError) -> list[dict]:
    return [
        {
            "campo": ".".join(str(p) for p in err["loc"]) or "json_raiz",
            "mensaje": err["msg"],
            "tipo": err["type"],
        }
        for err in exc.errors()
    ]


# 4 y 5. MOTOR CON MEDICIÓN, REINTENTO Y MANEJO DE ERRORES
def motor(
    entrada: Entrada,
    max_reintentos: int = 1,
    system_prompt: str = SYSTEM_PROMPT,
    user_prompt: Optional[str] = None,
    esquema: type[BaseModel] = Salida,
) -> dict:
    modelo = os.getenv("LLM_MODEL") or "claude-haiku-4-5-20251001"
    user_prompt = user_prompt or USER_PROMPT_TEMPLATE.format(**entrada.model_dump(mode="json"))
    messages = [{"role": "user", "content": user_prompt}]

    uso_total = {"tokens_entrada": 0, "tokens_salida": 0}
    inicio = time.perf_counter()
    ultimo_error = None

    for intento in range(1, max_reintentos + 2):
        try:
            texto_crudo, uso = llamar_modelo(messages, modelo, system_prompt)
            uso_total["tokens_entrada"] += uso["tokens_entrada"]
            uso_total["tokens_salida"] += uso["tokens_salida"]
        except anthropic.RateLimitError as e:
            latencia_ms = round((time.perf_counter() - inicio) * 1000, 1)
            logger.error("Límite de uso de la API alcanzado: %s", e)
            return {
                "ok": False,
                "error": {"tipo": "api_rate_limit", "detalle": str(e)},
                "tokens": uso_total,
                "costo_usd": calcular_costo_usd(uso_total, modelo),
                "latencia_ms": latencia_ms,
                "intentos": intento,
            }
        except anthropic.APIConnectionError as e:
            latencia_ms = round((time.perf_counter() - inicio) * 1000, 1)
            logger.error("Error de conexión con la API: %s", e)
            return {
                "ok": False,
                "error": {"tipo": "api_connection_error", "detalle": str(e)},
                "tokens": uso_total,
                "costo_usd": calcular_costo_usd(uso_total, modelo),
                "latencia_ms": latencia_ms,
                "intentos": intento,
            }
        except (anthropic.APIError, ValueError) as e:
            latencia_ms = round((time.perf_counter() - inicio) * 1000, 1)
            logger.error("Error en la llamada a la API: %s", e)
            return {
                "ok": False,
                "error": {"tipo": "api_error", "detalle": str(e)},
                "tokens": uso_total,
                "costo_usd": calcular_costo_usd(uso_total, modelo),
                "latencia_ms": latencia_ms,
                "intentos": intento,
            }

        try:
            salida = esquema.model_validate_json(limpiar_json(texto_crudo))
            latencia_ms = round((time.perf_counter() - inicio) * 1000, 1)
            return {
                "ok": True,
                "modelo": modelo,
                "salida": salida.model_dump(mode="json"),
                "tokens": uso_total,
                "costo_usd": calcular_costo_usd(uso_total, modelo),
                "latencia_ms": latencia_ms,
                "intentos": intento,
            }
        except ValidationError as e:
            errores = formatear_errores_pydantic(e)
            ultimo_error = errores
            logger.warning(
                "Intento %d/%d inválido. Campos con error: %s",
                intento,
                max_reintentos + 1,
                errores,
            )
            if intento <= max_reintentos:
                messages.append({"role": "assistant", "content": texto_crudo})
                messages.append(
                    {
                        "role": "user",
                        "content": RETRY_PROMPT_TEMPLATE.format(errores=errores),
                    }
                )

    latencia_ms = round((time.perf_counter() - inicio) * 1000, 1)
    return {
        "ok": False,
        "modelo": modelo,
        "error": {
            "tipo": "validation_error",
            "campos_fallidos": ultimo_error,
        },
        "tokens": uso_total,
        "costo_usd": calcular_costo_usd(uso_total, modelo),
        "latencia_ms": latencia_ms,
        "intentos": max_reintentos + 1,
    }


if __name__ == "__main__":
    import json

    ejemplo = Entrada(
        id_cliente="CLI-0142",
        sede=Sede.sede_1,
        mensaje="Hola! Quiero 12 remeras básicas manga corta talle M color negro y 6 en blanco. ¿Tienen stock y a cuánto me quedan?",
    )
    resultado = motor(ejemplo)
    print(json.dumps(resultado, indent=2, ensure_ascii=False))
import json
import logging
from datetime import datetime, timezone

from config import K_DEFECTO, REGISTRO
from ingesta import abrir_coleccion
from motor import Entrada, Salida, Sede, motor
from prompts import PROMPT_VERSION, SYSTEM_PROMPT_RAG, USER_PROMPT_RAG
from recuperacion import buscar_con_traza, rol_de

logger = logging.getLogger(__name__)

MENSAJE_NEUTRO = "¡Gracias por tu consulta! La reviso con el equipo y te confirmo a la brevedad."


class SalidaRAG(Salida):
    requiere_humano: bool
    fuentes: list[str]


def escalar(salida):
    base = salida or {"intencion": "consulta_politica", "items": [], "es_ambiguo": False, "confianza": 0.0}
    return {
        **base,
        "requiere_aprobacion_humana": True,
        "requiere_humano": True,
        "fuentes": [],
        "borrador_respuesta": MENSAJE_NEUTRO,
    }


def usuario_de_busqueda(usuario, destino):
    if destino == "cliente":
        return "borrador.cliente"
    rol_de(usuario)
    return usuario


def registrar(resultado, destino, config):
    traza, salida = resultado["traza"], resultado["salida"]
    fila = {
        "fecha": datetime.now(timezone.utc).isoformat(),
        "modelo": resultado.get("modelo"),
        "prompt_version": PROMPT_VERSION,
        "config": config,
        "k": traza["k"],
        "rol": traza["rol"],
        "destino": destino,
        "documentos": sorted({r["documento"] for r in traza["resultados"]}),
        "fuentes": salida["fuentes"],
        "requiere_humano": salida["requiere_humano"],
        **{c: resultado[c] for c in ("ok", "tokens", "costo_usd", "latencia_ms")},
    }
    try:
        REGISTRO.parent.mkdir(parents=True, exist_ok=True)
        with REGISTRO.open("a", encoding="utf-8") as archivo:
            archivo.write(json.dumps(fila, ensure_ascii=False) + "\n")
    except OSError as e:
        logger.warning("No se pudo escribir el registro de respuestas: %s", e)


def responder(entrada, k=K_DEFECTO, coleccion=None):
    usuario = usuario_de_busqueda(entrada.usuario, entrada.destino)
    coleccion = coleccion or abrir_coleccion()
    resultado = _generar(entrada, buscar_con_traza(entrada.mensaje, usuario, k, coleccion))
    registrar(resultado, entrada.destino, coleccion.name.removeprefix("lyk_"))
    return resultado


def _generar(entrada, traza):
    if not traza["resultados"]:
        return {
            "ok": True,
            "salida": escalar(None),
            "tokens": {"tokens_entrada": 0, "tokens_salida": 0},
            "costo_usd": 0.0,
            "latencia_ms": 0.0,
            "intentos": 0,
            "prompt": None,
            "traza": traza,
        }

    fragmentos = "\n\n".join(
        f'<fragmento documento="{r["documento"]}">\n{r["texto"]}\n</fragmento>' for r in traza["resultados"]
    )
    prompt = USER_PROMPT_RAG.format(fragmentos=fragmentos, **entrada.model_dump(mode="json"))
    resultado = motor(entrada, system_prompt=SYSTEM_PROMPT_RAG, user_prompt=prompt, esquema=SalidaRAG)

    salida = resultado.get("salida")
    if salida:
        recuperados = {r["documento"] for r in traza["resultados"]}
        citados = [f.removesuffix(".md") for f in salida["fuentes"]]
        salida["fuentes"] = list(dict.fromkeys(f for f in citados if f in recuperados))
    if not salida or salida["requiere_humano"] or not salida["fuentes"]:
        salida = escalar(salida)
    return {**resultado, "salida": salida, "prompt": prompt, "traza": traza}


if __name__ == "__main__":
    ejemplo = Entrada(id_cliente="CLI-0208", sede=Sede.sede_2, mensaje="¿Cuál es el mínimo de la primera compra?")
    print(json.dumps(responder(ejemplo)["salida"], indent=2, ensure_ascii=False))

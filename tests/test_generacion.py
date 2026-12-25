import json

import pytest

import generacion
import motor
from motor import Entrada, Sede


def entrada(mensaje="¿Cuál es el mínimo de compra?", **extra):
    return Entrada(id_cliente="CLI-0001", sede=Sede.sede_1, mensaje=mensaje, **extra)


def test_respuesta_con_fuentes(coleccion, modelo_falso):
    llamadas, _ = modelo_falso
    res = generacion.responder(entrada(), coleccion=coleccion)
    assert res["ok"] and not res["salida"]["requiere_humano"]
    assert res["salida"]["fuentes"] == ["condiciones_venta"]
    assert res["prompt"] == llamadas[0]["messages"][0]["content"]
    assert res["traza"]["usuario"] == "borrador.cliente"


def test_dueno_hacia_cliente_no_ve_costos(coleccion, modelo_falso):
    llamadas, _ = modelo_falso
    res = generacion.responder(
        entrada("margen bruto y costo de producción", usuario="dueno.lyk"), k=50, coleccion=coleccion
    )
    enviado = llamadas[0]["messages"][0]["content"] + llamadas[0]["system"]
    assert res["traza"]["rol"] == "cliente"
    assert "margen bruto objetivo" not in enviado
    assert "Textil Avellaneda" not in enviado


def test_dueno_interno_si_ve_costos(coleccion, modelo_falso):
    llamadas, respuesta = modelo_falso
    respuesta["fuentes"] = ["costos_y_margenes.md"]
    res = generacion.responder(
        entrada("margen bruto objetivo", usuario="dueno.lyk", destino="interno"), coleccion=coleccion
    )
    assert "margen bruto objetivo" in llamadas[0]["messages"][0]["content"]
    assert res["salida"]["fuentes"] == ["costos_y_margenes"]


@pytest.mark.parametrize("usuario", [None, "nadie"])
def test_interno_sin_usuario_valido(coleccion, modelo_falso, usuario):
    with pytest.raises(PermissionError):
        generacion.responder(entrada(usuario=usuario, destino="interno"), coleccion=coleccion)
    assert not modelo_falso[0]


def test_fuentes_inventadas_escalan(coleccion, modelo_falso):
    modelo_falso[1]["fuentes"] = ["costos_y_margenes", "inventado"]
    salida = generacion.responder(entrada(), coleccion=coleccion)["salida"]
    assert salida["requiere_humano"] and salida["requiere_aprobacion_humana"]
    assert salida["fuentes"] == []
    assert salida["borrador_respuesta"] == generacion.MENSAJE_NEUTRO


def test_sin_fragmentos_no_llama_al_modelo(coleccion, modelo_falso, monkeypatch):
    traza = {"usuario": "borrador.cliente", "rol": "cliente", "k": 4, "resultados": []}
    monkeypatch.setattr(generacion, "buscar_con_traza", lambda *a: traza)
    res = generacion.responder(entrada(), coleccion=coleccion)
    assert not modelo_falso[0]
    assert res["salida"]["requiere_humano"] and res["prompt"] is None


def test_falla_del_motor_escala(coleccion, monkeypatch):
    monkeypatch.setattr(motor, "llamar_modelo", lambda *a: ("no es json", {"tokens_entrada": 1, "tokens_salida": 1}))
    res = generacion.responder(entrada(), coleccion=coleccion)
    assert not res["ok"]
    assert res["salida"]["requiere_humano"] and res["salida"]["fuentes"] == []


def test_motor_pe2_sin_cambios(modelo_falso):
    llamadas, respuesta = modelo_falso
    res = motor.motor(entrada())
    assert res["ok"] and set(res["salida"]) == set(motor.Salida.model_fields)
    assert llamadas[0]["system"] == motor.SYSTEM_PROMPT
    assert llamadas[0]["messages"][0]["content"] == (
        "Cliente: CLI-0001\nSede asignada: sede_1\nMensaje del cliente: ¿Cuál es el mínimo de compra?"
    )


def test_usuario_de_busqueda():
    assert generacion.usuario_de_busqueda("dueno.lyk", "cliente") == "borrador.cliente"
    assert generacion.usuario_de_busqueda("dueno.lyk", "interno") == "dueno.lyk"
    for usuario in (None, "nadie"):
        with pytest.raises(PermissionError):
            generacion.usuario_de_busqueda(usuario, "interno")


def test_registro_sin_datos_del_cliente(coleccion, modelo_falso, registro):
    generacion.responder(entrada("mínimo de compra para mi local Zulema"), coleccion=coleccion)
    generacion.responder(entrada(), coleccion=coleccion)
    lineas = registro.read_text(encoding="utf-8").splitlines()
    assert len(lineas) == 2
    for secreto in ("Zulema", "CLI-0001", "mínimo de compra", "18 prendas", "<fragmento"):
        assert secreto not in lineas[0]
    fila = json.loads(lineas[0])
    assert set(fila) == {
        "fecha", "modelo", "prompt_version", "config", "k", "rol", "destino", "documentos",
        "fuentes", "requiere_humano", "ok", "tokens", "costo_usd", "latencia_ms",
    }
    assert (fila["config"], fila["rol"], fila["fuentes"]) == ("mediano", "cliente", ["condiciones_venta"])


def test_registro_que_falla_no_pierde_la_respuesta(coleccion, modelo_falso, monkeypatch, tmp_path):
    ocupado = tmp_path / "archivo"
    ocupado.write_text("x")
    monkeypatch.setattr(generacion, "REGISTRO", ocupado / "respuestas.jsonl")
    assert generacion.responder(entrada(), coleccion=coleccion)["ok"]


@pytest.mark.parametrize(
    "url, modelo, costo",
    [("http://localhost:11434", "qwen3:8b", 0.0), ("", "qwen3:8b", 6.0), ("http://localhost:4000", "claude-haiku-4-5", 6.0)],
)
def test_costo_local(monkeypatch, url, modelo, costo):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", url)
    uso = {"tokens_entrada": 1_000_000, "tokens_salida": 1_000_000}
    assert motor.calcular_costo_usd(uso, modelo) == costo

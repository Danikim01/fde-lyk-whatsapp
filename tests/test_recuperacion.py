import pytest

import recuperacion
from config import USUARIOS

COMUNES = {"catalogo", "condiciones_venta", "envios_y_cambios"}
PERMITIDOS = {
    "borrador.cliente": COMUNES,
    "ana.sede1": COMUNES | {"notas_sede_1"},
    "bea.sede2": COMUNES | {"notas_sede_2"},
    "caro.sede3": COMUNES | {"notas_sede_3"},
    "dueno.lyk": COMUNES
    | {"notas_sede_1", "notas_sede_2", "notas_sede_3", "costos_y_margenes", "acuerdos_clientes"},
}
CONSULTAS_SENSIBLES = [
    "costo de producción y margen bruto objetivo de REM-1042",
    "descuento permanente Boutique Marisol CLI-0142",
    "operación diaria caja recaudación depósito chofer clientas a seguir",
]


@pytest.mark.parametrize("usuario", USUARIOS)
def test_permisos_por_rol(coleccion, usuario):
    vistos = set()
    for consulta in CONSULTAS_SENSIBLES:
        traza = recuperacion.buscar_con_traza(consulta, usuario, k=50, coleccion=coleccion)
        for lista in ("vectorial", "bm25", "rrf", "resultados"):
            vistos |= {f["documento"] for f in traza[lista]}
        assert set(traza["documentos_visibles"]) == PERMITIDOS[usuario]
        assert set(traza["documentos_excluidos"]) == PERMITIDOS["dueno.lyk"] - PERMITIDOS[usuario]
    assert vistos <= PERMITIDOS[usuario]


def test_dueno_si_encuentra_costos(coleccion):
    resultados = recuperacion.buscar(CONSULTAS_SENSIBLES[0], "dueno.lyk", coleccion=coleccion)
    assert "costos_y_margenes" in {r["documento"] for r in resultados}


def test_texto_restringido_no_sale_de_buscar(coleccion):
    resultados = recuperacion.buscar(CONSULTAS_SENSIBLES[0], "borrador.cliente", k=50, coleccion=coleccion)
    assert resultados
    assert not any("margen bruto" in r["texto"] for r in resultados)


@pytest.mark.parametrize("usuario", ["nadie", "", None])
def test_usuario_desconocido(coleccion, usuario):
    with pytest.raises(PermissionError):
        recuperacion.buscar("mínimo de compra", usuario, coleccion=coleccion)


def test_rrf_a_mano():
    orden = recuperacion.fusionar(["a", "b"], ["b", "c"])
    assert [f["fragmento_id"] for f in orden] == ["b", "a", "c"]
    b, a, c = orden
    assert b["puntaje"] == pytest.approx(1 / 62 + 1 / 61)
    assert (b["puesto_vectorial"], b["puesto_bm25"]) == (2, 1)
    assert a["puntaje"] == pytest.approx(1 / 61)
    assert a["puesto_bm25"] is None and a["aporte_bm25"] == 0.0
    assert c["puntaje"] == pytest.approx(1 / 62)
    assert [f["puesto"] for f in orden] == [1, 2, 3]


def test_tokenizador():
    assert recuperacion.tokenizar("¿Cuál es la SEÑA del REM-1042?") == ["sena", "rem-1042"]

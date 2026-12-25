import ingesta


def test_solapamiento_entre_trozos():
    texto = " ".join(f"palabra{n}" for n in range(200))
    trozos = ingesta.partir(texto, 250, 25)
    assert len(trozos) > 1
    assert all(len(t) <= 250 for t in trozos)
    for anterior, siguiente in zip(trozos, trozos[1:]):
        assert siguiente.split()[0] in anterior.split()
    assert {p for t in trozos for p in t.split()} == set(texto.split())


def test_texto_sin_separadores_no_se_pierde_ni_cuelga():
    trozos = ingesta.partir("x" * 700, 250, 25)
    assert all(len(t) <= 250 for t in trozos)
    assert sum(map(len, trozos)) >= 700


def test_prefijo_de_seccion_y_metadatos(coleccion):
    datos = coleccion.get()
    assert datos["ids"]
    for id_, texto, meta in zip(datos["ids"], datos["documents"], datos["metadatas"]):
        assert id_.startswith(meta["documento"] + "#")
        titulo = texto.split("\n")[0]
        assert titulo.endswith("> " + meta["seccion"])
        assert len(meta["hash"]) == 64
        assert meta["rol_dueno"] is True

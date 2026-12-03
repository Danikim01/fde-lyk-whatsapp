import json
from motor import Entrada, Sede, motor

CONSULTAS = [
    {
        "tipo": "Pedido concreto (stock y precio)",
        "entrada": Entrada(
            id_cliente="CLI-0142",
            sede=Sede.sede_1,
            mensaje="Hola! Quiero 12 remeras básicas manga corta talle M color negro y 6 en blanco. ¿Tienen stock y a cuánto me quedan?",
        ),
    },
    {
        "tipo": "Consulta de políticas (mínimos y envíos)",
        "entrada": Entrada(
            id_cliente="CLI-0208",
            sede=Sede.sede_2,
            mensaje="Buen día, soy revendedora del interior. ¿Cuál es el mínimo de compra mayorista y hacen envíos por expreso a Córdoba?",
        ),
    },
    {
        "tipo": "Pedido con descuento especial",
        "entrada": Entrada(
            id_cliente="CLI-0087",
            sede=Sede.sede_1,
            mensaje="Hola, necesito 3 curvas completas de jean mom celeste del 36 al 44. Si pago todo por transferencia hoy me hacen un 10% de descuento?",
        ),
    },
    {
        "tipo": "Confusa / ambigua",
        "entrada": Entrada(
            id_cliente="CLI-0315",
            sede=Sede.sede_3,
            mensaje="Hola che, mandame lo mismo de la vez pasada pero un par más de los oscuros, y fijate si entraron los otros que te dije",
        ),
    },
    {
        "tipo": "Fuera de tema",
        "entrada": Entrada(
            id_cliente="CLI-0401",
            sede=Sede.sede_2,
            mensaje="Hola disculpá, sabés a qué hora abre el banco de la esquina o si tenés el contacto de un flete particular?",
        ),
    },
]


def main():
    resultados = []
    print("| # | Consulta | ¿Validó? | Tokens (entrada / salida) | Costo USD | Latencia ms |")
    print("|---|---|---|---|---|---|")

    for i, caso in enumerate(CONSULTAS, start=1):
        res = motor(caso["entrada"])
        resultados.append((caso, res))
        valido = "Sí" if res["ok"] else "No"
        t_in = res["tokens"]["tokens_entrada"]
        t_out = res["tokens"]["tokens_salida"]
        costo = res["costo_usd"]
        lat = res["latencia_ms"]
        print(f"| {i} | {caso['tipo']} | {valido} | {t_in} / {t_out} | ${costo:.6f} | {lat:.1f} |")

    n = len(resultados)
    exitosas = sum(1 for _, r in resultados if r["ok"])
    prom_in = sum(r["tokens"]["tokens_entrada"] for _, r in resultados) / n
    prom_out = sum(r["tokens"]["tokens_salida"] for _, r in resultados) / n
    prom_costo = sum(r["costo_usd"] for _, r in resultados) / n
    prom_lat = sum(r["latencia_ms"] for _, r in resultados) / n

    print(
        f"| **Promedio** | **5 consultas ({exitosas}/{n} válidas)** | **{exitosas/n*100:.0f}%** | "
        f"**{prom_in:.0f} / {prom_out:.0f}** | **${prom_costo:.6f}** | **{prom_lat:.1f}** |"
    )

    print("\n--- DETALLE DE SALIDAS ---")
    for i, (caso, res) in enumerate(resultados, start=1):
        print(f"\n[{i}] {caso['tipo']}:")
        print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
# fde-lyk-whatsapp - Asistente mayorista con RAG (PE3)

Asistente para las consultas mayoristas que las clientas de **L&K** (indumentaria femenina) escriben por WhatsApp.
El motor de PE2 valida la salida con Pydantic y registra tokens, costo en USD y latencia.
PE3 agrega recuperación sobre los documentos de `docs_cliente/`, permisos por rol y respuestas con fuentes.
La vendedora aprueba cada borrador antes de enviarlo.

## Estructura del repositorio

```text
fde-lyk-whatsapp/
├── docs_cliente/        documentos de L&K con sus roles en el encabezado
├── preguntas.json       10 preguntas de evaluación
├── preguntas_extra.json 20 preguntas más, para elegir k
├── src/
│   ├── config.py        roles, usuarios y parámetros
│   ├── motor.py         llamada al modelo, validación y métricas
│   ├── prompts.py       prompts de PE2 y de RAG
│   ├── ingesta.py       fragmenta los documentos y los carga en Chroma
│   ├── recuperacion.py  búsqueda híbrida (vectorial y BM25) con filtro por rol
│   ├── generacion.py    respuesta con fuentes y escalamiento a una persona
│   ├── evaluar.py       medición de la recuperación
│   ├── api.py           API con FastAPI
│   └── pruebas.py       batería de consultas de PE2
├── web/                 visor en React y shadcn/ui
└── tests/
```

## Requisitos previos

* Python 3.10 o superior.
* [Ollama](https://ollama.com) corriendo en `http://localhost:11434`, que se usa siempre para los embeddings.
* Una API key de Anthropic, o el modelo local de Ollama.

```bash
ollama pull bge-m3
ollama pull qwen3:8b   # solo para generar respuestas sin API paga
```

## Instalación

```bash
git clone https://github.com/Danikim01/fde-lyk-whatsapp.git
cd fde-lyk-whatsapp
python3 -m venv .venv
source .venv/bin/activate   # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

## Variables de entorno

| Variable | Uso |
|---|---|
| `ANTHROPIC_API_KEY` | API key de Anthropic, o `ollama` en modo local. |
| `LLM_MODEL` | Modelo a usar. Vacía o ausente usa `claude-haiku-4-5-20251001`. |
| `ANTHROPIC_BASE_URL` | Solo en modo local: `http://localhost:11434`. |

En modo local, sin API paga:

```bash
ANTHROPIC_BASE_URL=http://localhost:11434 ANTHROPIC_API_KEY=ollama LLM_MODEL=qwen3:8b python src/generacion.py
```

En modo local el costo informado es 0.
Un modelo remoto que no está en la tabla de precios de `motor.py` se calcula con la tarifa por defecto, así que ese número es una estimación.

## Uso

```bash
python src/ingesta.py          # crea las dos colecciones (chico y mediano) en chroma_db/
python src/evaluar.py          # mide la recuperación, sin LLM
python src/generacion.py       # una respuesta de ejemplo
python src/pruebas.py          # batería de 5 consultas de PE2
pytest                         # tests sin red
```

Hay que volver a correr la ingesta cada vez que cambia un documento.

## Visor

Necesita Node.js y npm.

```bash
cd web && npm ci && npm run build
cd ..
uvicorn api:app --app-dir src --host 127.0.0.1 --port 8000
```

Después abrí http://127.0.0.1:8000.

## Registro de respuestas

Cada llamada a `responder()` agrega una línea JSON en `registros/respuestas.jsonl` con fecha, modelo, versión del prompt, configuración, rol, destino, documentos, fuentes, tokens, costo y latencia.
No se guarda el mensaje de la clienta, su identificador, el prompt ni el borrador.

## Permisos

El que lee la respuesta decide qué documentos se pueden usar.
Con destino `cliente` siempre se busca como `borrador.cliente`, aunque pregunte el dueño.
Con destino `interno` se busca con el usuario indicado, y un usuario desconocido es rechazado.
El filtro por rol se aplica antes de buscar, tanto en Chroma como en BM25.

| Documento | Lo ven |
|---|---|
| catálogo, condiciones de venta, envíos y cambios | todos |
| notas de cada sede | la vendedora de esa sede y el dueño |
| costos y márgenes, acuerdos con clientas | el dueño |

El stock no está en los documentos, así que esas consultas se derivan a una persona.

# fde-lyk-whatsapp — Motor LLM Base (PE2)

Motor base de procesamiento de consultas mayoristas por WhatsApp para **L&K** (indumentaria femenina). Recibe un mensaje libre, extrae intención e ítems (`prenda`, `talle`, `color`, `cantidad`), valida la salida contra un contrato Pydantic y registra tokens, costo en USD y latencia en milisegundos.

## Estructura del repositorio

```text
fde-lyk-whatsapp/
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
└── src/
    ├── motor.py
    └── prompts.py
    └── pruebas.py
```

## Requisitos previos
* Python 3.10+
* API key válida de Anthropic

## Instalación y ejecución desde un clon limpio
### 1. Clonar el repositorio y entrar a la carpeta:

```bash
git clone <URL_DE_TU_REPO>
cd fde-lyk-whatsapp
```

### 2. Crear y activar el entorno virtual:

```bash
python3 -m venv venv
source venv/bin/activate  # En Linux/Mac
venv\Scripts\activate  # En Windows
```

### 3. Instalar dependencias:

```bash
pip install -r requirements.txt
```

### 4. Configurar variables de entorno:

```bash
cp .env.example .env
# Editar .env y colocar tu API key de Anthropic
```

### 5. Ejecutar una consulta de prueba:

```bash
python src/pruebas.py
```

### 6. Ejecutar la batería de 5 consultas reales de L&K con tabla de métricas:

```bash
python src/pruebas.py
```

### Paso 7: Commit, push a GitHub y etiqueta `pe2`

1. Verificá que `.env` **NO** aparezca en los archivos a subir:
   ```bash
   git status
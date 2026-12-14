# Agente de consulta de cartera de crédito con IA generativa

Prototipo de un agente que responde preguntas de negocio sobre una cartera de crédito
en lenguaje natural, usando la API de OpenAI con *function calling*.

## ¿Cómo funciona?

1. El usuario hace una pregunta (por ejemplo, "¿Qué segmento tiene la mayor mora?").
2. El modelo elige cuál de las herramientas disponibles usar y con qué parámetros.
3. El código ejecuta esa herramienta: una consulta SQL predefinida sobre la base de datos.
4. El modelo redacta la respuesta usando únicamente los datos devueltos.

El modelo **no escribe SQL libre**: solo elige entre consultas predefinidas y validadas.
Esto garantiza definiciones de negocio consistentes, seguridad y trazabilidad.

## Estructura

| Archivo | Descripción |
|---|---|
| `crear_base.py` | Genera una cartera ficticia (clientes y créditos) en SQLite |
| `herramientas.py` | Consultas SQL predefinidas y su descripción para el modelo |
| `agente.py` | Ciclo del agente con *function calling* |
| `app.py` | Interfaz web en Streamlit |
| `pruebas.py` | Batería de pruebas contra resultados calculados en SQL |

## Herramientas del agente

- `resumen_cartera`: indicadores generales de la cartera
- `mora_por_segmento`: índice de mora por segmento, con umbral configurable
- `top_clientes`: ranking de clientes por saldo, con filtro por estado
- `distribucion_por_rating`: créditos, saldo, PD e índice de mora por rating
- `cartera_por_dimension`: composición por segmento, región o producto

## Validación

`pruebas.py` evalúa cada pregunta en tres capas: herramienta elegida, argumentos y dato
de la respuesta. Los valores de referencia se calculan con SQL independiente.
Incluye casos fuera de alcance para verificar que el agente no invente datos.

## Cómo ejecutarlo

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Crear un archivo `.env` con:

```
OPENAI_API_KEY=tu-api-key
MODELO=gpt-6-luna
```

Luego:

```bash
python crear_base.py     # genera la base de datos
streamlit run app.py     # abre la interfaz en el navegador
python pruebas.py        # ejecuta la batería de pruebas
```

## Tecnologías

Python · OpenAI API (*function calling*) · SQLite · SQL · pandas · Streamlit · Git

> Los datos son ficticios y se generan con fines demostrativos.
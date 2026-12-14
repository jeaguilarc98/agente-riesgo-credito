"""
app.py
Interfaz web del agente de cartera.
Ejecutar con:  streamlit run app.py
"""
import os

import pandas as pd
import streamlit as st

from agente import preguntar
from herramientas import TOOLS

# Precios de gpt-6-luna (USD por token)
PRECIO_ENTRADA = 0.10 / 1_000_000
PRECIO_SALIDA = 0.50 / 1_000_000

PREGUNTAS_RAPIDAS = [
    "Resumen general de la cartera",
    "¿Qué segmento tiene la mayor mora?",
    "Top 5 clientes con más saldo en default",
    "¿Cómo se distribuye la cartera por producto?",
    "Distribución de la cartera por rating",
]


def texto_seguro(texto: str) -> str:
    """Streamlit interpreta '$' como fórmula matemática; lo escapamos para mostrar montos."""
    return texto.replace("$", "\\$")


# ---------------- Configuración de la página ----------------
st.set_page_config(page_title="Agente de Cartera", page_icon="📊", layout="wide")

# El historial se guarda en session_state para que no se borre en cada clic
if "historial" not in st.session_state:
    st.session_state.historial = []

# ---------------- Barra lateral ----------------
with st.sidebar:
    st.header("ℹ️ Acerca del agente")
    st.write(f"**Modelo:** {os.getenv('MODELO', 'gpt-6-luna')}")
    st.write("**Herramientas disponibles:**")
    for tool in TOOLS:
        st.write(f"- `{tool['name']}`")

    total_entrada = sum(item["tokens"]["entrada"] for item in st.session_state.historial)
    total_salida = sum(item["tokens"]["salida"] for item in st.session_state.historial)
    costo_total = total_entrada * PRECIO_ENTRADA + total_salida * PRECIO_SALIDA
    st.divider()
    st.metric("Preguntas en la sesión", len(st.session_state.historial))
    st.metric("Costo aproximado de la sesión", f"${costo_total:.4f}")

    if st.button("🗑️ Limpiar historial"):
        st.session_state.historial = []
        st.rerun()

# ---------------- Encabezado ----------------
st.title("📊 Agente de consulta de cartera de crédito")
st.caption("Prototipo con la API de OpenAI y function calling sobre una base SQLite ficticia.")

# ---------------- Botones de preguntas rápidas ----------------
st.subheader("Preguntas rápidas")
pregunta = None
columnas = st.columns(len(PREGUNTAS_RAPIDAS))
for columna, texto in zip(columnas, PREGUNTAS_RAPIDAS):
    if columna.button(texto):
        pregunta = texto

# ---------------- Caja de texto libre ----------------
texto_libre = st.chat_input("Escribe tu pregunta sobre la cartera...")
if texto_libre:
    pregunta = texto_libre

# ---------------- Ejecutar el agente ----------------
if pregunta:
    with st.spinner("El agente está consultando la cartera..."):
        resultado = preguntar(pregunta, mostrar_pasos=False)
    st.session_state.historial.append({"pregunta": pregunta, **resultado})

# ---------------- Mostrar historial ----------------
st.divider()
for item in st.session_state.historial:
    with st.chat_message("user"):
        st.markdown(texto_seguro(item["pregunta"]))

    with st.chat_message("assistant"):
        st.markdown(texto_seguro(item["respuesta"]))

        with st.expander("🔧 Ver herramientas usadas y datos"):
            if not item["herramientas"]:
                st.write("No se usó ninguna herramienta.")
            for h in item["herramientas"]:
                st.markdown(f"**{h['nombre']}** · argumentos: `{h['argumentos']}`")
                datos = h["resultado"]
                if isinstance(datos, list) and datos:
                    st.dataframe(pd.DataFrame(datos))
                else:
                    st.json(datos)

        t = item["tokens"]
        costo = t["entrada"] * PRECIO_ENTRADA + t["salida"] * PRECIO_SALIDA
        st.caption(
            f"Tokens: {t['entrada']:,} entrada · {t['salida']:,} salida · "
            f"costo aprox. ${costo:.5f}"
        )
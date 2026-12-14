"""
primera_llamada.py
Primera conexión con la API de OpenAI.
"""
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # carga las variables del archivo .env

client = OpenAI()  # busca automáticamente OPENAI_API_KEY en el entorno
MODELO = os.getenv("MODELO", "gpt-6-luna")

respuesta = client.responses.create(
    model=MODELO,
    instructions="Eres un analista de riesgo de crédito. Responde en español, de forma breve.",
    input="Explícame en 3 líneas qué es la PD y para qué se usa en IFRS 9.",
)

print("Respuesta del modelo:\n")
print(respuesta.output_text)

print("\n--- Uso de la llamada ---")
print("Modelo:", respuesta.model)
print("Tokens de entrada:", respuesta.usage.input_tokens)
print("Tokens de salida:", respuesta.usage.output_tokens)
print("Tokens totales:", respuesta.usage.total_tokens)
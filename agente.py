"""
agente.py
Agente de consulta de cartera: el modelo elige qué herramienta usar
y responde con base en los datos que esta devuelve.
"""
import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from herramientas import HERRAMIENTAS, TOOLS

load_dotenv()
client = OpenAI()
MODELO = os.getenv("MODELO", "gpt-6-luna")
MAX_ITERACIONES = 5  # tope de vueltas del ciclo, por seguridad

INSTRUCCIONES = """
Eres un asistente de análisis de riesgo de crédito de un banco.
Respondes preguntas sobre la cartera de créditos usando EXCLUSIVAMENTE
los datos que devuelven las herramientas disponibles.

Reglas:
- Nunca inventes cifras. Si ninguna herramienta permite responder la pregunta,
  dilo claramente y sugiere qué tipo de consulta sí puedes hacer.
- Responde en español, de forma breve y clara, destacando las cifras más relevantes.
- Los montos están en dólares; usa separador de miles.
- Si una herramienta devuelve un error, corrige los parámetros e inténtalo una vez más.
"""


def ejecutar_herramienta(nombre: str, argumentos_json: str):
    """Ejecuta la función de Python que pidió el modelo."""
    funcion = HERRAMIENTAS.get(nombre)
    if funcion is None:
        return {"error": f"La herramienta '{nombre}' no existe"}
    try:
        argumentos = json.loads(argumentos_json or "{}")
        return funcion(**argumentos)
    except Exception as e:
        return {"error": f"Error al ejecutar {nombre}: {e}"}


def preguntar(pregunta: str, mostrar_pasos: bool = True) -> dict:
    """
    Ciclo del agente.
    Devuelve la respuesta final, las herramientas usadas y los tokens consumidos.
    """
    conversacion = [{"role": "user", "content": pregunta}]
    herramientas_usadas = []
    tokens = {"entrada": 0, "salida": 0}  # NUEVO

    for _ in range(MAX_ITERACIONES):
        # ① Enviar la conversación y las herramientas al modelo
        respuesta = client.responses.create(
            model=MODELO,
            instructions=INSTRUCCIONES,
            input=conversacion,
            tools=TOOLS,
        )

        # NUEVO: sumar los tokens de cada vuelta del ciclo
        tokens["entrada"] += respuesta.usage.input_tokens
        tokens["salida"] += respuesta.usage.output_tokens

        # ② ¿El modelo pidió usar herramientas?
        llamadas = [item for item in respuesta.output if item.type == "function_call"]

        # ⑤ Si no pidió ninguna, ya tenemos la respuesta final
        if not llamadas:
            return {
                "respuesta": respuesta.output_text,
                "herramientas": herramientas_usadas,
                "tokens": tokens,  # NUEVO
            }

        # Guardar lo que respondió el modelo (la API no tiene memoria)
        conversacion += respuesta.output

        # ③ y ④ Ejecutar cada herramienta y devolver el resultado al modelo
        for llamada in llamadas:
            resultado = ejecutar_herramienta(llamada.name, llamada.arguments)
            herramientas_usadas.append({
                "nombre": llamada.name,
                "argumentos": llamada.arguments,
                "resultado": resultado,
            })
            if mostrar_pasos:
                print(f"  🔧 El modelo usó: {llamada.name}({llamada.arguments})")

            conversacion.append({
                "type": "function_call_output",
                "call_id": llamada.call_id,
                "output": json.dumps(resultado, ensure_ascii=False),
            })

    return {
        "respuesta": "No pude completar la consulta: se alcanzó el máximo de pasos.",
        "herramientas": herramientas_usadas,
        "tokens": tokens,  # NUEVO
    }


# ---------------- Chat en la terminal ----------------
if __name__ == "__main__":
    print("Agente de cartera de crédito. Escribe 'salir' para terminar.\n")
    while True:
        pregunta = input("Tú: ").strip()
        if pregunta.lower() in ("salir", "exit", "q"):
            break
        if not pregunta:
            continue
        resultado = preguntar(pregunta)
        print(f"\nAgente: {resultado['respuesta']}\n")
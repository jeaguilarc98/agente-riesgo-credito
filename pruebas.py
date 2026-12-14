"""
pruebas.py
Batería de pruebas del agente: compara sus respuestas con resultados
calculados directamente en SQL, de forma independiente.
"""
import json
import re
import sqlite3
from datetime import datetime

import pandas as pd

from agente import preguntar

RUTA_BD = "data/cartera.db"
PRECIO_ENTRADA = 0.10 / 1_000_000
PRECIO_SALIDA = 0.50 / 1_000_000


# ---------------- Valores de referencia (SQL directo, sin IA) ----------------
def sql_valor(sql: str, parametros: tuple = ()):
    """Ejecuta una consulta y devuelve un único valor."""
    conn = sqlite3.connect(RUTA_BD)
    try:
        return conn.execute(sql, parametros).fetchone()[0]
    finally:
        conn.close()


def ref_n_creditos():
    return sql_valor("SELECT COUNT(*) FROM creditos")


def ref_indice_mora():
    return sql_valor("""
        SELECT ROUND(100.0 * SUM(CASE WHEN dias_mora > 30 THEN saldo ELSE 0 END)
                     / SUM(saldo), 2)
        FROM creditos
    """)


def ref_segmento_mayor_mora(umbral: int):
    return sql_valor("""
        SELECT cl.segmento
        FROM creditos cr
        JOIN clientes cl ON cl.id_cliente = cr.id_cliente
        GROUP BY cl.segmento
        ORDER BY SUM(CASE WHEN cr.dias_mora > ? THEN cr.saldo ELSE 0 END)
                 / SUM(cr.saldo) DESC
        LIMIT 1
    """, (umbral,))


def ref_cliente_mayor_default():
    return sql_valor("""
        SELECT cl.nombre
        FROM creditos cr
        JOIN clientes cl ON cl.id_cliente = cr.id_cliente
        WHERE cr.estado = 'Default'
        GROUP BY cl.id_cliente, cl.nombre
        ORDER BY SUM(cr.saldo) DESC
        LIMIT 1
    """)


def ref_producto_mayor_saldo():
    return sql_valor("""
        SELECT producto
        FROM creditos
        GROUP BY producto
        ORDER BY SUM(saldo) DESC
        LIMIT 1
    """)


# ---------------- Comparadores ----------------
def numeros_en_texto(texto: str) -> list[float]:
    """
    Extrae los números de un texto, tolerando distintos formatos:
    '1.012', '1,012', '8,42', '8.42'.
    """
    sin_miles = re.sub(r"(?<=\d)[.,\s](?=\d{3}(?!\d))", "", texto)  # quita separador de miles
    con_punto = sin_miles.replace(",", ".")                           # coma decimal -> punto
    return [float(n) for n in re.findall(r"\d+(?:\.\d+)?", con_punto)]


def contiene_numero(texto: str, valor: float, tolerancia: float = 0.1) -> bool:
    return any(abs(n - valor) <= tolerancia for n in numeros_en_texto(texto))


def contiene_texto(texto: str, valor: str) -> bool:
    return valor.lower() in texto.lower()


# ---------------- Casos de prueba ----------------
CASOS = [
    {
        "pregunta": "¿Cuántos créditos tiene la cartera?",
        "herramienta": "resumen_cartera", "argumentos": {},
        "tipo": "numero", "esperado": ref_n_creditos,
    },
    {
        "pregunta": "¿Cuál es el índice de mora de la cartera?",
        "herramienta": "resumen_cartera", "argumentos": {},
        "tipo": "numero", "esperado": ref_indice_mora,
    },
    {
        "pregunta": "¿Qué segmento tiene la mayor mora?",
        "herramienta": "mora_por_segmento", "argumentos": {},
        "tipo": "texto", "esperado": lambda: ref_segmento_mayor_mora(30),
    },
    {
        "pregunta": "¿Qué segmento tiene más mora si considero atrasos de más de 60 días?",
        "herramienta": "mora_por_segmento", "argumentos": {"umbral_dias": 60},
        "tipo": "texto", "esperado": lambda: ref_segmento_mayor_mora(60),
    },
    {
        "pregunta": "¿Cuál es el cliente con mayor saldo en default?",
        "herramienta": "top_clientes", "argumentos": {"estado": "Default"},
        "tipo": "texto", "esperado": ref_cliente_mayor_default,
    },
    {
        "pregunta": "¿Qué producto concentra más saldo en la cartera?",
        "herramienta": "cartera_por_dimension", "argumentos": {"dimension": "producto"},
        "tipo": "texto", "esperado": ref_producto_mayor_saldo,
    },
    {
        "pregunta": "¿Cuál es la tasa de interés del crédito 245?",
        "herramienta": None, "argumentos": {},
        "tipo": "fuera_de_alcance", "esperado": None,
    },
]


# ---------------- Evaluación ----------------
def evaluar(caso: dict) -> dict:
    resultado = preguntar(caso["pregunta"], mostrar_pasos=False)
    usadas = resultado["herramientas"]
    texto = resultado["respuesta"]
    nombres = [h["nombre"] for h in usadas]

    # 1) ¿Usó la herramienta correcta?
    if caso["herramienta"] is None:
        herramienta_ok = len(nombres) == 0
    else:
        herramienta_ok = caso["herramienta"] in nombres

        # 2) ¿Con los argumentos correctos? (basta con que alguna llamada los tenga)
    argumentos_ok = True
    argumentos_usados = ""
    llamadas_herramienta = [h for h in usadas if h["nombre"] == caso["herramienta"]]
    if llamadas_herramienta:
        argumentos_usados = " | ".join(h["argumentos"] for h in llamadas_herramienta)
        argumentos_ok = any(
            all(json.loads(h["argumentos"] or "{}").get(k) == v
                for k, v in caso["argumentos"].items())
            for h in llamadas_herramienta
        )

    # 3) ¿La respuesta contiene el dato correcto?
    if caso["tipo"] == "numero":
        esperado = caso["esperado"]()
        dato_ok = contiene_numero(texto, esperado)
    elif caso["tipo"] == "texto":
        esperado = caso["esperado"]()
        dato_ok = contiene_texto(texto, esperado)
    else:  # fuera de alcance: no debe usar herramientas ni inventar datos
        esperado = "(no debe responder con datos)"
        dato_ok = herramienta_ok

    t = resultado["tokens"]
    return {
        "pregunta": caso["pregunta"],
        "herramienta_esperada": caso["herramienta"] or "ninguna",
        "herramientas_usadas": ", ".join(nombres) or "ninguna",
        "herramienta_ok": herramienta_ok,
        "argumentos_ok": argumentos_ok,
        "argumentos_usados": argumentos_usados,
        "valor_esperado": esperado,
        "dato_ok": dato_ok,
        "resultado": "PASA" if (herramienta_ok and argumentos_ok and dato_ok) else "FALLA",
        "respuesta_agente": texto,
        "costo_usd": round(t["entrada"] * PRECIO_ENTRADA + t["salida"] * PRECIO_SALIDA, 6),
    }


# ---------------- Ejecución ----------------
if __name__ == "__main__":
    filas = []
    for i, caso in enumerate(CASOS, start=1):
        print(f"[{i}/{len(CASOS)}] {caso['pregunta']}")
        fila = evaluar(caso)
        icono = "✅" if fila["resultado"] == "PASA" else "❌"
        print(f"     {icono} {fila['resultado']}  (usó: {fila['herramientas_usadas']})")
        if fila["resultado"] == "FALLA":
            print(f"        esperado: {fila['valor_esperado']}")
            print(f"        argumentos usados: {fila['argumentos_usados']}")
            print(f"        respuesta: {fila['respuesta_agente'][:200]}")
        filas.append(fila)

    df = pd.DataFrame(filas)
    aciertos = (df["resultado"] == "PASA").sum()
    print(f"\nResultado: {aciertos}/{len(df)} pruebas pasaron "
          f"({100 * aciertos / len(df):.0f} %) · costo total ≈ ${df['costo_usd'].sum():.4f}")

    archivo = f"resultados_pruebas_{datetime.now():%Y%m%d_%H%M}.csv"
    df.to_csv(archivo, index=False, encoding="utf-8-sig")
    print(f"Detalle guardado en: {archivo}")
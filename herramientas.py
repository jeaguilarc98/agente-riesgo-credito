"""
herramientas.py
Herramientas que el agente puede usar para consultar la cartera de crédito.
Cada función ejecuta una consulta SQL predefinida y devuelve datos simples
(listas y diccionarios) que luego se envían al modelo en formato JSON.
"""
import sqlite3

import pandas as pd

RUTA_BD = "data/cartera.db"

ESTADOS_VALIDOS = ["Al día", "En mora", "Default"]
DIMENSIONES_VALIDAS = {
    "segmento": "cl.segmento",
    "region": "cl.region",
    "producto": "cr.producto",
}


# ---------------- Función auxiliar ----------------
def _consultar(sql: str, parametros: tuple = ()) -> list[dict]:
    """Ejecuta una consulta SQL y devuelve una lista de diccionarios."""
    conn = sqlite3.connect(RUTA_BD)
    try:
        df = pd.read_sql(sql, conn, params=parametros)
    finally:
        conn.close()
    return df.to_dict(orient="records")


# ---------------- Herramientas ----------------
def resumen_cartera() -> dict:
    """Indicadores generales de toda la cartera."""
    sql = """
        SELECT COUNT(DISTINCT id_cliente) AS n_clientes,
               COUNT(*)                   AS n_creditos,
               ROUND(SUM(saldo), 2)       AS saldo_total,
               ROUND(100.0 * SUM(CASE WHEN dias_mora > 30 THEN saldo ELSE 0 END)
                     / SUM(saldo), 2)     AS indice_mora_30_pct,
               ROUND(100.0 * SUM(CASE WHEN estado = 'Default' THEN saldo ELSE 0 END)
                     / SUM(saldo), 2)     AS pct_saldo_default
        FROM creditos
    """
    return _consultar(sql)[0]


def mora_por_segmento(umbral_dias: int = 30) -> list[dict]:
    """Índice de mora por segmento, con un umbral de días de atraso configurable."""
    sql = """
        SELECT cl.segmento,
               COUNT(*)                AS n_creditos,
               ROUND(SUM(cr.saldo), 2) AS saldo_total,
               ROUND(100.0 * SUM(CASE WHEN cr.dias_mora > ? THEN cr.saldo ELSE 0 END)
                     / SUM(cr.saldo), 2) AS indice_mora_pct
        FROM creditos cr
        JOIN clientes cl ON cl.id_cliente = cr.id_cliente
        GROUP BY cl.segmento
        ORDER BY indice_mora_pct DESC
    """
    return _consultar(sql, (umbral_dias,))


def top_clientes(n: int = 10, estado: str | None = None) -> list[dict] | dict:
    """Los N clientes con mayor saldo, con filtro opcional por estado del crédito."""
    if not 1 <= n <= 50:
        return {"error": "n debe estar entre 1 y 50"}

    filtro = ""
    parametros = []
    if estado is not None:
        if estado not in ESTADOS_VALIDOS:
            return {"error": f"estado debe ser uno de {ESTADOS_VALIDOS}"}
        filtro = "WHERE cr.estado = ?"
        parametros.append(estado)

    sql = f"""
        SELECT cl.id_cliente,
               cl.nombre,
               cl.segmento,
               ROUND(SUM(cr.saldo), 2) AS saldo_total,
               MAX(cr.dias_mora)       AS max_dias_mora
        FROM creditos cr
        JOIN clientes cl ON cl.id_cliente = cr.id_cliente
        {filtro}
        GROUP BY cl.id_cliente, cl.nombre, cl.segmento
        ORDER BY saldo_total DESC
        LIMIT ?
    """
    parametros.append(n)
    return _consultar(sql, tuple(parametros))


def distribucion_por_rating() -> list[dict]:
    """Número de créditos, saldo, PD promedio e índice de mora por rating."""
    sql = """
        SELECT rating,
               COUNT(*)             AS n_creditos,
               ROUND(SUM(saldo), 2) AS saldo_total,
               ROUND(AVG(pd), 4)    AS pd_promedio,
               ROUND(100.0 * SUM(CASE WHEN dias_mora > 30 THEN saldo ELSE 0 END)
                     / SUM(saldo), 2) AS indice_mora_pct
        FROM creditos
        GROUP BY rating
        ORDER BY pd_promedio
    """
    return _consultar(sql)


def cartera_por_dimension(dimension: str) -> list[dict] | dict:
    """Saldo y participación de la cartera agrupada por segmento, región o producto."""
    if dimension not in DIMENSIONES_VALIDAS:
        return {"error": f"dimension debe ser una de {list(DIMENSIONES_VALIDAS)}"}

    columna = DIMENSIONES_VALIDAS[dimension]
    sql = f"""
        SELECT {columna}               AS {dimension},
               COUNT(*)                AS n_creditos,
               ROUND(SUM(cr.saldo), 2) AS saldo_total,
               ROUND(100.0 * SUM(cr.saldo)
                     / (SELECT SUM(saldo) FROM creditos), 2) AS pct_del_total
        FROM creditos cr
        JOIN clientes cl ON cl.id_cliente = cr.id_cliente
        GROUP BY {columna}
        ORDER BY saldo_total DESC
    """
    return _consultar(sql)


# ---------------- Catálogo para el agente ----------------
# Relaciona el nombre que usa el modelo con la función real de Python.
HERRAMIENTAS = {
    "resumen_cartera": resumen_cartera,
    "mora_por_segmento": mora_por_segmento,
    "top_clientes": top_clientes,
    "distribucion_por_rating": distribucion_por_rating,
    "cartera_por_dimension": cartera_por_dimension,
}

# Descripción de cada herramienta para el modelo (esquema JSON).
# El modelo NO ve el código: solo ve estos nombres y descripciones.
TOOLS = [
    {
        "type": "function",
        "name": "resumen_cartera",
        "description": (
            "Indicadores generales de toda la cartera: número de clientes y créditos, "
            "saldo total, índice de mora (>30 días) y % del saldo en default. "
            "Úsala para preguntas generales sobre el tamaño o la calidad de la cartera."
        ),
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "type": "function",
        "name": "mora_por_segmento",
        "description": (
            "Índice de mora por segmento de cliente (Personas, Pymes, Empresas, Corporativo). "
            "Úsala para comparar la mora entre segmentos."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "umbral_dias": {
                    "type": "integer",
                    "description": (
                        "Se considera en mora el saldo con MÁS de este número de días de atraso "
                        "(estrictamente mayor). Ejemplo: 'más de 60 días' -> 60. Por defecto 30."
                    ),
                }
            },
            "required": [],
        },
    },
    {
        "type": "function",
        "name": "top_clientes",
        "description": (
            "Lista de los clientes con mayor saldo, con filtro opcional por estado del crédito. "
            "Úsala para rankings de clientes, por ejemplo los mayores deudores en default."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "n": {
                    "type": "integer",
                    "description": "Cantidad de clientes a devolver (entre 1 y 50). Por defecto 10.",
                },
                "estado": {
                    "type": "string",
                    "enum": ESTADOS_VALIDOS,
                    "description": "Filtra por estado del crédito. Omitir para incluir todos.",
                },
            },
            "required": [],
        },
    },
    {
        "type": "function",
        "name": "distribucion_por_rating",
        "description": (
            "Número de créditos, saldo, PD promedio e índice de mora por rating "
            "(de AAA a CCC). Úsala para analizar la calidad crediticia de la cartera."
        ),
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "type": "function",
        "name": "cartera_por_dimension",
        "description": (
            "Saldo, número de créditos y % del total agrupados por segmento, región o producto. "
            "Úsala para ver la composición o concentración de la cartera."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "dimension": {
                    "type": "string",
                    "enum": list(DIMENSIONES_VALIDAS),
                    "description": "Cómo agrupar la cartera.",
                }
            },
            "required": ["dimension"],
        },
    },
]


# ---------------- Pruebas rápidas (sin IA) ----------------
if __name__ == "__main__":
    import json

    def mostrar(titulo, resultado):
        print(f"\n=== {titulo} ===")
        print(json.dumps(resultado, indent=2, ensure_ascii=False))

    mostrar("Resumen de cartera", resumen_cartera())
    mostrar("Mora por segmento (>30 días)", mora_por_segmento())
    mostrar("Top 5 clientes en Default", top_clientes(n=5, estado="Default"))
    mostrar("Distribución por rating", distribucion_por_rating())
    mostrar("Cartera por producto", cartera_por_dimension("producto"))
    mostrar("Prueba de error", cartera_por_dimension("color"))
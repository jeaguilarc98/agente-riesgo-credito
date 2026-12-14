"""
explorar.py
Consultas SQL de prueba para conocer la cartera.
"""
import sqlite3
import pandas as pd

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)

conn = sqlite3.connect("data/cartera.db")


def consulta(sql: str) -> pd.DataFrame:
    return pd.read_sql(sql, conn)


print("\n1) Primeros 5 créditos:")
print(consulta("SELECT * FROM creditos LIMIT 5"))

print("\n2) Saldo e índice de mora (>30 días) por segmento:")
print(consulta("""
    SELECT cl.segmento,
           COUNT(*)                AS n_creditos,
           ROUND(SUM(cr.saldo), 0) AS saldo_total,
           ROUND(100.0 * SUM(CASE WHEN cr.dias_mora > 30 THEN cr.saldo ELSE 0 END)
                 / SUM(cr.saldo), 2) AS indice_mora_pct
    FROM creditos cr
    JOIN clientes cl ON cl.id_cliente = cr.id_cliente
    GROUP BY cl.segmento
    ORDER BY saldo_total DESC
"""))

print("\n3) Distribución por rating:")
print(consulta("""
    SELECT rating,
           COUNT(*)          AS n_creditos,
           ROUND(AVG(pd), 4) AS pd_promedio
    FROM creditos
    GROUP BY rating
    ORDER BY pd_promedio
"""))

print("\n4) Clientes con mayor saldo en mora:")
print(consulta("""
    SELECT cl.id_cliente,
           cl.nombre,
           cl.segmento,
           ROUND(SUM(cr.saldo), 0) AS saldo_total_en_mora
    FROM creditos cr
    INNER JOIN clientes cl ON cl.id_cliente = cr.id_cliente
    WHERE cr.estado = 'En mora'
    GROUP BY cl.id_cliente, cl.nombre, cl.segmento
    ORDER BY saldo_total_en_mora DESC
    LIMIT 10
"""))

conn.close()
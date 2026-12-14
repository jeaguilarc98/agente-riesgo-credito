"""
crear_base.py
Genera una cartera de crédito ficticia y la guarda en SQLite (data/cartera.db).
"""
import random
import sqlite3
from datetime import date, timedelta

import pandas as pd

random.seed(42)  # misma semilla = mismos datos cada vez que se ejecuta

# ---------------- Parámetros ----------------
N_CLIENTES = 500
FECHA_CORTE = date(2026, 11, 30)

SEGMENTOS = ["Personas", "Pymes", "Empresas", "Corporativo"]
PESOS_SEGMENTO = [0.55, 0.25, 0.15, 0.05]

REGIONES = ["Norte", "Centro", "Sur", "Oriente"]

RATINGS = ["AAA", "AA", "A", "BBB", "BB", "B", "CCC"]
PESOS_RATING = [0.05, 0.10, 0.20, 0.30, 0.20, 0.10, 0.05]
PD_POR_RATING = {"AAA": 0.002, "AA": 0.005, "A": 0.01, "BBB": 0.03,
                 "BB": 0.07, "B": 0.15, "CCC": 0.30}

PRODUCTOS_POR_SEGMENTO = {
    "Personas": ["Consumo", "Tarjeta", "Hipotecario"],
    "Pymes": ["Comercial", "Tarjeta"],
    "Empresas": ["Comercial"],
    "Corporativo": ["Comercial"],
}
TASA_BASE = {"Consumo": 0.15, "Tarjeta": 0.25, "Hipotecario": 0.09, "Comercial": 0.11}
MONTO_POR_SEGMENTO = {
    "Personas": (1_000, 50_000),
    "Pymes": (10_000, 200_000),
    "Empresas": (100_000, 2_000_000),
    "Corporativo": (1_000_000, 20_000_000),
}


# ---------------- Funciones auxiliares ----------------
def fecha_aleatoria(desde: date, hasta: date) -> date:
    """Devuelve una fecha al azar entre 'desde' y 'hasta'."""
    dias = (hasta - desde).days
    return desde + timedelta(days=random.randint(0, dias))


def generar_dias_mora(pd_cliente: float) -> int:
    """A mayor PD, mayor probabilidad de estar en mora."""
    if random.random() < pd_cliente * 3:
        tramo = random.choice([(1, 30), (31, 60), (61, 90), (91, 180)])
        return random.randint(*tramo)
    return 0


def estado_segun_mora(dias: int) -> str:
    if dias == 0:
        return "Al día"
    if dias <= 90:
        return "En mora"
    return "Default"


# ---------------- Tabla clientes ----------------
clientes = []
for i in range(1, N_CLIENTES + 1):
    clientes.append({
        "id_cliente": i,
        "nombre": f"Cliente {i:04d}",
        "segmento": random.choices(SEGMENTOS, weights=PESOS_SEGMENTO)[0],
        "region": random.choice(REGIONES),
        "fecha_alta": fecha_aleatoria(date(2015, 1, 1), date(2024, 12, 31)),
    })

# ---------------- Tabla creditos ----------------
creditos = []
id_credito = 1
for c in clientes:
    rating = random.choices(RATINGS, weights=PESOS_RATING)[0]  # rating del cliente
    pd_cliente = PD_POR_RATING[rating]

    for _ in range(random.randint(1, 3)):  # cada cliente tiene entre 1 y 3 créditos
        producto = random.choice(PRODUCTOS_POR_SEGMENTO[c["segmento"]])
        monto = round(random.uniform(*MONTO_POR_SEGMENTO[c["segmento"]]), 2)
        plazos = [120, 180, 240] if producto == "Hipotecario" else [6, 12, 24, 36, 48, 60]
        dias_mora = generar_dias_mora(pd_cliente)

        creditos.append({
            "id_credito": id_credito,
            "id_cliente": c["id_cliente"],
            "producto": producto,
            "monto_original": monto,
            "saldo": round(monto * random.uniform(0.2, 1.0), 2),
            "tasa": round(TASA_BASE[producto] + random.uniform(-0.02, 0.02), 4),
            "plazo_meses": random.choice(plazos),
            "fecha_desembolso": fecha_aleatoria(c["fecha_alta"], FECHA_CORTE),
            "rating": rating,
            "pd": pd_cliente,
            "dias_mora": dias_mora,
            "estado": estado_segun_mora(dias_mora),
        })
        id_credito += 1

# ---------------- Guardar en SQLite ----------------
df_clientes = pd.DataFrame(clientes)
df_creditos = pd.DataFrame(creditos)

# Las fechas se guardan como texto (formato AAAA-MM-DD)
df_clientes["fecha_alta"] = df_clientes["fecha_alta"].astype(str)
df_creditos["fecha_desembolso"] = df_creditos["fecha_desembolso"].astype(str)

conn = sqlite3.connect("data/cartera.db")
df_clientes.to_sql("clientes", conn, if_exists="replace", index=False)
df_creditos.to_sql("creditos", conn, if_exists="replace", index=False)
conn.close()

print(f"Base creada: {len(df_clientes)} clientes y {len(df_creditos)} créditos")
print(df_creditos["estado"].value_counts())

"""
Load script — Proyecto Final
Paso: LOAD.
Lee los documentos transformados desde transformed_data/ y
los inserta en la colección country_health_economy de MongoDB.
"""

import json
import os
import sys
from datetime import date

from pymongo import MongoClient, UpdateOne

INPUT_FILE = os.path.join("transformed_data", "country_health_economy.json")
DB_NAME = "proyecto_final"
COLLECTION_NAME = "country_health_economy"
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
BATCH_SIZE = 1000


def main() -> None:
    if not os.path.exists(INPUT_FILE):
        print(f"ERROR: {INPUT_FILE} no encontrado.")
        print("Ejecute primero: python transform.py")
        sys.exit(1)

    print(f"Conectando a MongoDB: {MONGO_URI}")
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=10000)

    try:
        client.admin.command("ping")
        print("Conexión exitosa.\n")
    except Exception:
        print("ERROR: No se pudo conectar a MongoDB.")
        print("Asegúrese de que el servidor esté corriendo:")
        print("  docker compose up -d")
        sys.exit(1)

    db = client[DB_NAME]
    collection = db[COLLECTION_NAME]

    print("Cargando documentos transformados...")
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        documents = json.load(f)
    print(f"  {len(documents)} documentos leídos.\n")

    print(f"Insertando en la colección '{DB_NAME}.{COLLECTION_NAME}'...")
    total = len(documents)
    upserted = 0
    modified = 0

    for i in range(0, total, BATCH_SIZE):
        batch = documents[i : i + BATCH_SIZE]
        operations = []
        for doc in batch:
            operations.append(
                UpdateOne(
                    {
                        "country.code": doc["country"]["code"],
                        "year": doc["year"],
                    },
                    {"$set": doc},
                    upsert=True,
                )
            )

        result = collection.bulk_write(operations, ordered=False)
        upserted += result.upserted_count
        modified += result.modified_count

        done = min(i + BATCH_SIZE, total)
        print(f"  {done}/{total} documentos procesados", end="\r")

    print(f"\n\nCarga completada. Upserts: {upserted}, Modificados: {modified}")

    print("\nCreando índices...")
    collection.create_index([("country.code", 1), ("year", 1)], unique=True)
    collection.create_index([("country.region", 1)])
    collection.create_index([("year", 1)])
    collection.create_index([("economy.gdp_current_usd", 1)])
    print("  Índices creados: (country.code + year) unique, region, year, gdp_current_usd")

    sample = collection.find_one({"country.code": "GTM", "year": 2021})
    print(f"\nVerificación — GTM 2021:")
    if sample:
        print(f"  País: {sample['country']['name']}")
        print(f"  GDP: {sample['economy']['gdp_current_usd']:,}")
        print(f"  Población: {sample['economy']['population']:,}")
        print(f"  COVID cases: {sample['pandemic']['covid_cases']:,}")
        print(f"  Vacunación: {sample['pandemic']['vaccination_rate']}%")
        print(f"  Esperanza de vida: {sample['health_indicators']['life_expectancy']}")

    client.close()
    print("\nListo. Datos cargados en MongoDB.")


if __name__ == "__main__":
    main()

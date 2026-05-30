"""
Export para Power BI — Proyecto Final
Aplana los documentos JSON anidados a un CSV tabular listo para
importar en Power BI, Excel, Tableau, etc.
"""

import csv
import json
import os

INPUT_FILE = os.path.join("transformed_data", "country_health_economy.json")
OUTPUT_FILE = os.path.join("transformed_data", "country_health_economy.csv")

HEADERS = [
    "country_code",
    "country_name",
    "region",
    "income_level",
    "year",
    "gdp_current_usd",
    "population",
    "gdp_per_capita",
    "current_health_expenditure_gdp_pct",
    "government_health_expenditure_gdp_pct",
    "life_expectancy",
    "mortality_rate_u5_per_1000",
    "tuberculosis_incidence_per_100k",
    "covid_cases",
    "covid_deaths",
    "people_vaccinated",
    "vaccination_rate_pct",
    "data_sources",
]


def flatten(doc: dict) -> dict:
    return {
        "country_code": doc["country"]["code"],
        "country_name": doc["country"]["name"],
        "region": doc["country"]["region"],
        "income_level": doc["country"]["income_level"],
        "year": doc["year"],
        "gdp_current_usd": doc["economy"]["gdp_current_usd"],
        "population": doc["economy"]["population"],
        "gdp_per_capita": doc["economy"]["gdp_per_capita"],
        "current_health_expenditure_gdp_pct": doc["health_spending"]["current_health_expenditure_gdp_percent"],
        "government_health_expenditure_gdp_pct": doc["health_spending"]["government_health_expenditure_gdp_percent"],
        "life_expectancy": doc["health_indicators"]["life_expectancy"],
        "mortality_rate_u5_per_1000": doc["health_indicators"]["mortality_rate"],
        "tuberculosis_incidence_per_100k": (
            doc["health_indicators"]["disease_cases"][0]["incidence_per_100k"]
            if doc["health_indicators"]["disease_cases"]
            else None
        ),
        "covid_cases": doc["pandemic"]["covid_cases"],
        "covid_deaths": doc["pandemic"]["covid_deaths"],
        "people_vaccinated": doc["pandemic"]["people_vaccinated"],
        "vaccination_rate_pct": doc["pandemic"]["vaccination_rate"],
        "data_sources": "; ".join(doc["metadata"]["sources"]),
    }


def main() -> None:
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        documents = json.load(f)

    with open(OUTPUT_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=HEADERS)
        writer.writeheader()
        for doc in documents:
            writer.writerow(flatten(doc))

    print(f"CSV exportado: {OUTPUT_FILE}")
    print(f"  Filas: {len(documents):,}")
    print(f"  Columnas: {len(HEADERS)}")
    print("\nListo. Importe este CSV en Power BI: Get Data -> CSV")


if __name__ == "__main__":
    main()

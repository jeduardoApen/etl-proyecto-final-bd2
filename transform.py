"""
Transform script — Proyecto Final
Paso: TRANSFORM.
Lee los datos crudos desde raw_data/, los normaliza por país+año,
integra datos COVID de Our World in Data y metadatos de país,
generando documentos con la estructura definida en la Propuesta de esquema MongoDB.
"""

import csv
import io
import json
import os
from datetime import date

import requests

RAW_DIR = "raw_data"
OUTPUT_DIR = "transformed_data"
REQUEST_TIMEOUT = 60

WORLD_BANK_COUNTRY_API = "https://api.worldbank.org/v2/country"

WORLD_BANK_FILES = {
    "gdp_usd": "worldbank_gdp_usd.json",
    "population": "worldbank_population.json",
    "gov_health_exp_pct_gdp": "worldbank_gov_health_exp_pct_gdp.json",
    "health_exp_pct_gdp": "worldbank_health_exp_pct_gdp.json",
}

WHO_FILES = {
    "MDG_0000000020": "who_MDG_0000000020.json",
    "WHOSIS_000001": "who_WHOSIS_000001.json",
    "MDG_0000000007": "who_MDG_0000000007.json",
}

OWID_CSV_FILE = "owid_covid.csv"


def load_world_bank_records(filepath: str) -> list:
    with open(filepath, "r", encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, list) and len(raw) > 1:
        return raw[1]
    return []


def load_who_records(filepath: str) -> list:
    with open(filepath, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return raw.get("value", [])


def normalize_world_bank(records: list, field: str) -> list:
    normalized = []
    for r in records:
        iso3 = (r.get("countryiso3code") or "").strip()
        if not iso3:
            continue
        val = r.get("value")
        if val is not None:
            try:
                val = float(val)
            except (ValueError, TypeError):
                val = None
        year_str = r.get("date", "")
        try:
            year = int(year_str)
        except (ValueError, TypeError):
            continue
        normalized.append({
            "country_code": iso3,
            "year": year,
            "field": field,
            "value": val,
        })
    return normalized


def normalize_who(records: list, indicator_code: str) -> list:
    normalized = []
    for r in records:
        iso3 = (r.get("SpatialDim") or "").strip()
        if not iso3:
            continue

        dim1_type = r.get("Dim1Type")
        dim1 = r.get("Dim1")
        if dim1_type == "SEX" and dim1 != "SEX_BTSX":
            continue

        val = r.get("NumericValue")
        if val is None:
            val = r.get("Value")
        if val is not None:
            try:
                val = float(val)
            except (ValueError, TypeError):
                val = None

        try:
            year = int(r.get("TimeDim", 0))
        except (ValueError, TypeError):
            continue
        if year == 0:
            continue

        normalized.append({
            "country_code": iso3,
            "year": year,
            "field": indicator_code,
            "value": val,
        })
    return normalized


def fetch_country_metadata() -> dict:
    metadata = {}

    url = WORLD_BANK_COUNTRY_API
    page = 1
    while True:
        params = {"format": "json", "per_page": 500, "page": page}
        resp = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        records = data[1] if isinstance(data, list) and len(data) > 1 else []
        if not records:
            break

        for r in records:
            iso3 = (r.get("id") or "").strip()
            if not iso3 or len(iso3) != 3:
                continue
            metadata[iso3] = {
                "name": r.get("name", ""),
                "region": (r.get("region") or {}).get("value"),
                "income_level": (r.get("incomeLevel") or {}).get("value"),
            }

        page_info = data[0] if isinstance(data, list) else {}
        total_pages = page_info.get("pages", 1)
        if page >= total_pages:
            break
        page += 1

    return metadata


def parse_owid_covid(filepath: str) -> dict:
    data = {}
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            iso3 = (row.get("iso_code") or "").strip()
            if not iso3 or len(iso3) != 3:
                continue
            date_str = row.get("date", "")
            try:
                year = int(date_str[:4])
            except (ValueError, TypeError):
                continue

            if iso3 not in data:
                data[iso3] = {}

            if year not in data[iso3]:
                data[iso3][year] = {
                    "total_cases": None,
                    "total_deaths": None,
                    "people_vaccinated": None,
                    "population": None,
                }

            existing = data[iso3][year]
            for col in ("total_cases", "total_deaths", "people_vaccinated", "population"):
                val = row.get(col)
                if val is not None and val != "":
                    try:
                        existing[col] = float(val)
                    except (ValueError, TypeError):
                        pass

    return data


def merge_all(wb_records: list, who_records: list, country_meta: dict, covid_data: dict) -> dict:
    merged = {}

    def _ensure_key(code, yr):
        key = (code, yr)
        if key not in merged:
            merged[key] = {}
        return merged[key]

    for rec in wb_records:
        bucket = _ensure_key(rec["country_code"], rec["year"])
        bucket[rec["field"]] = rec["value"]

    for rec in who_records:
        bucket = _ensure_key(rec["country_code"], rec["year"])
        bucket[rec["field"]] = rec["value"]

    for (code, year), bucket in list(merged.items()):
        if code not in country_meta:
            del merged[(code, year)]
            continue

        meta = country_meta[code]
        bucket["_country_name"] = meta["name"]
        bucket["_region"] = meta["region"]
        bucket["_income_level"] = meta["income_level"]

        if code in covid_data and year in covid_data[code]:
            c = covid_data[code][year]
            bucket["_covid_cases"] = c["total_cases"]
            bucket["_covid_deaths"] = c["total_deaths"]
            bucket["_people_vaccinated"] = c["people_vaccinated"]
            bucket["_covid_population"] = c["population"]

    return merged


def build_document(code: str, year: int, values: dict, last_etl_run: str) -> dict:
    gdp = values.get("gdp_usd")
    population = values.get("population")

    gdp_per_capita = None
    if gdp is not None and population and population > 0:
        gdp_per_capita = round(gdp / population, 2)

    economy = {
        "gdp_current_usd": gdp,
        "population": population,
        "gdp_per_capita": gdp_per_capita,
    }

    health_spending = {
        "current_health_expenditure_gdp_percent": values.get("health_exp_pct_gdp"),
        "government_health_expenditure_gdp_percent": values.get("gov_health_exp_pct_gdp"),
    }

    disease_cases = []
    tb_value = values.get("MDG_0000000020")
    if tb_value is not None:
        disease_cases.append({
            "disease": "Tuberculosis",
            "incidence_per_100k": tb_value,
            "source": "WHO GHO API",
        })

    health_indicators = {
        "life_expectancy": values.get("WHOSIS_000001"),
        "mortality_rate": values.get("MDG_0000000007"),
        "disease_cases": disease_cases,
    }

    covid_cases = values.get("_covid_cases")
    covid_deaths = values.get("_covid_deaths")
    people_vaccinated = values.get("_people_vaccinated")

    vaccination_rate = None
    covid_pop = values.get("_covid_population")
    if people_vaccinated is not None and covid_pop and covid_pop > 0:
        vaccination_rate = round(people_vaccinated / covid_pop * 100, 2)
    elif people_vaccinated is not None and population and population > 0:
        vaccination_rate = round(people_vaccinated / population * 100, 2)

    pandemic = {
        "covid_cases": covid_cases,
        "covid_deaths": covid_deaths,
        "people_vaccinated": people_vaccinated,
        "vaccination_rate": vaccination_rate,
    }

    sources = ["World Bank API", "WHO GHO API"]
    if any(v is not None for v in [covid_cases, covid_deaths, people_vaccinated]):
        sources.append("Our World in Data")

    metadata = {
        "sources": sources,
        "last_etl_run": last_etl_run,
    }

    return {
        "country": {
            "code": code,
            "name": values.get("_country_name", ""),
            "region": values.get("_region"),
            "income_level": values.get("_income_level"),
        },
        "year": year,
        "economy": economy,
        "health_spending": health_spending,
        "health_indicators": health_indicators,
        "pandemic": pandemic,
        "metadata": metadata,
    }


def main() -> None:
    today = str(date.today())
    print("=== TRANSFORM: Construyendo documentos MongoDB ===\n")

    print("[1/5] Procesando datos del Banco Mundial...")
    all_wb = []
    for field, filename in WORLD_BANK_FILES.items():
        path = os.path.join(RAW_DIR, filename)
        if not os.path.exists(path):
            print(f"  [!] {path} no encontrado, omitiendo.")
            continue
        records = load_world_bank_records(path)
        normalized = normalize_world_bank(records, field)
        print(f"  {field}: {len(normalized)} registros válidos")
        all_wb.extend(normalized)

    print("\n[2/5] Procesando datos de WHO GHO...")
    all_who = []
    for indicator, filename in WHO_FILES.items():
        path = os.path.join(RAW_DIR, filename)
        if not os.path.exists(path):
            print(f"  [!] {path} no encontrado, omitiendo.")
            continue
        records = load_who_records(path)
        normalized = normalize_who(records, indicator)
        print(f"  {indicator}: {len(normalized)} registros válidos")
        all_who.extend(normalized)

    print("\n[3/5] Obteniendo metadatos de países (región, income level)...")
    country_meta = fetch_country_metadata()
    print(f"  {len(country_meta)} países con metadatos")

    print("\n[4/5] Procesando datos COVID-19 (Our World in Data)...")
    covid_path = os.path.join(RAW_DIR, OWID_CSV_FILE)
    covid_data = {}
    if os.path.exists(covid_path):
        covid_data = parse_owid_covid(covid_path)
        print(f"  {len(covid_data)} países con datos COVID")
    else:
        print(f"  [!] {covid_path} no encontrado, omitiendo.")

    print("\n[5/5] Integrando por país + año y construyendo documentos...")
    merged = merge_all(all_wb, all_who, country_meta, covid_data)

    documents = []
    for (code, year) in sorted(merged.keys()):
        doc = build_document(code, year, merged[(code, year)], today)
        documents.append(doc)

    print(f"  {len(documents)} documentos generados")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_path = os.path.join(OUTPUT_DIR, "country_health_economy.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(documents, f, ensure_ascii=False, indent=2)

    print(f"\nDocumentos guardados en: {output_path}")
    print("Listo. Datos transformados — listos para carga en MongoDB.")


if __name__ == "__main__":
    main()

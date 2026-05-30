"""
ETL script — Proyecto Final
Paso: EXTRACT.
Descarga los datos crudos desde el Banco Mundial, WHO GHO y Our World in Data,
y los guarda en archivos locales sin transformar.
"""

import json
import os

import requests

RAW_DIR = "raw_data"
REQUEST_TIMEOUT = 60

WORLD_BANK_INDICATORS = {
    "gdp_usd": "NY.GDP.MKTP.CD",
    "population": "SP.POP.TOTL",
    "gov_health_exp_pct_gdp": "SH.XPD.GHED.GD.ZS",
    "health_exp_pct_gdp": "SH.XPD.CHEX.GD.ZS",
}

WHO_INDICATORS = {
    "MDG_0000000020": "Tuberculosis incidence (per 100k)",
    "WHOSIS_000001": "Life expectancy at birth (years)",
    "MDG_0000000007": "Under-five mortality rate (per 1000)",
}

OWID_COVID_URL = (
    "https://raw.githubusercontent.com/owid/covid-19-data/master/"
    "public/data/owid-covid-data.csv"
)


def fetch_world_bank(indicator: str) -> list:
    url = f"https://api.worldbank.org/v2/country/all/indicator/{indicator}"
    params = {"format": "json", "per_page": 20000}
    response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.json()


def fetch_who(indicator: str) -> dict:
    url = f"https://ghoapi.azureedge.net/api/{indicator}"
    response = requests.get(url, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.json()


def fetch_owid_covid_csv() -> str:
    response = requests.get(OWID_COVID_URL, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.text


def save_raw(data, filename: str) -> str:
    os.makedirs(RAW_DIR, exist_ok=True)
    path = os.path.join(RAW_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


def save_raw_text(text: str, filename: str) -> str:
    os.makedirs(RAW_DIR, exist_ok=True)
    path = os.path.join(RAW_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def main() -> None:
    print("=== Descargando datos del Banco Mundial ===")
    for field, indicator in WORLD_BANK_INDICATORS.items():
        data = fetch_world_bank(indicator)
        records = data[1] if isinstance(data, list) and len(data) > 1 else []
        path = save_raw(data, f"worldbank_{field}.json")
        print(f"  {field}: {len(records)} registros -> {path}")

    print("\n=== Descargando datos de WHO GHO ===")
    for indicator, description in WHO_INDICATORS.items():
        try:
            who_data = fetch_who(indicator)
            who_records = who_data.get("value", [])
            path = save_raw(who_data, f"who_{indicator}.json")
            print(f"  {indicator} ({description}): {len(who_records)} registros -> {path}")
        except Exception as exc:
            print(f"  [!] {indicator} ({description}): ERROR — {exc}")

    print("\n=== Descargando datos COVID-19 (Our World in Data) ===")
    try:
        csv_text = fetch_owid_covid_csv()
        path = save_raw_text(csv_text, "owid_covid.csv")
        lines = len(csv_text.strip().split("\n"))
        print(f"  COVID-19: {lines - 1} filas de datos -> {path}")
    except Exception as exc:
        print(f"  [!] COVID-19: ERROR — {exc}")

    print("\nListo. Datos crudos guardados en la carpeta:", RAW_DIR)


if __name__ == "__main__":
    main()

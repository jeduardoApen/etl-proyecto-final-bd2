# Documentación Técnica — ETL Proyecto Final BD2

> Pipeline ETL para integrar indicadores de salud global, economía y pandemia en MongoDB, con exportación a Power BI.

---

## Tabla de Contenidos

1. [Descripción General del Proyecto](#1-descripción-general-del-proyecto)
2. [Fuentes de Datos](#2-fuentes-de-datos)
3. [Arquitectura del Pipeline](#3-arquitectura-del-pipeline)
4. [Fase 1: Extract (etl.py)](#4-fase-1-extract-etlpy)
5. [Fase 2: Transform (transform.py)](#5-fase-2-transform-transformpy)
6. [Fase 3: Load (load.py)](#6-fase-3-load-loadpy)
7. [Modelo de Datos — Esquema MongoDB](#7-modelo-de-datos--esquema-mongodb)
8. [Reglas de Transformación](#8-reglas-de-transformación)
9. [Exportación a Power BI (export_powerbi.py)](#9-exportación-a-power-bi-export_powerbipy)
10. [Guía de Ejecución](#10-guía-de-ejecución)
11. [Resultados Obtenidos](#11-resultados-obtenidos)
12. [Estructura del Proyecto](#12-estructura-del-proyecto)
13. [Dependencias](#13-dependencias)

---

## 1. Descripción General del Proyecto

Proyecto final para la materia **Bases de Datos 2**. Consiste en un pipeline ETL completo que integra datos de tres fuentes públicas internacionales — **Banco Mundial**, **OMS (WHO GHO)** y **Our World in Data** — en un data warehouse documental sobre **MongoDB**, orientado al análisis de la relación entre economía, inversión en salud, indicadores sanitarios e impacto pandémico por país y año.

**Objetivo analítico:** permitir consultas como:
- PIB vs gasto en salud por país
- Mortalidad infantil vs inversión sanitaria
- Cobertura de vacunación vs impacto económico
- Comparaciones regionales pre y post pandemia
- Correlación entre tuberculosis y gasto público en salud

---

## 2. Fuentes de Datos

| Fuente | Endpoint / URL | Autenticación | Datos obtenidos |
|---|---|---|---|
| **World Bank API v2** | `https://api.worldbank.org/v2/country/all/indicator/{code}` | Ninguna (pública) | PIB (USD), población, gasto público en salud (% PIB), gasto corriente en salud (% PIB) |
| **WHO GHO OData API** | `https://ghoapi.azureedge.net/api/{indicator}` | Ninguna (pública) | Incidencia de tuberculosis, esperanza de vida al nacer, tasa de mortalidad infantil (<5 años) |
| **Our World in Data** | `https://raw.githubusercontent.com/owid/covid-19-data/master/public/data/owid-covid-data.csv` | Ninguna (GitHub) | Casos COVID-19, muertes, personas vacunadas (serie temporal diaria) |

### Indicadores específicos descargados

**Banco Mundial (4 indicadores):**

| Campo interno | Código World Bank | Descripción |
|---|---|---|
| `gdp_usd` | `NY.GDP.MKTP.CD` | GDP (current US\$) |
| `population` | `SP.POP.TOTL` | Population, total |
| `gov_health_exp_pct_gdp` | `SH.XPD.GHED.GD.ZS` | Domestic general government health expenditure (% of GDP) |
| `health_exp_pct_gdp` | `SH.XPD.CHEX.GD.ZS` | Current health expenditure (% of GDP) |

**WHO GHO (3 indicadores):**

| Código | Descripción |
|---|---|
| `MDG_0000000020` | Tuberculosis incidence (per 100,000 population) |
| `WHOSIS_000001` | Life expectancy at birth (years) |
| `MDG_0000000007` | Under-five mortality rate (per 1,000 live births) |

**Our World in Data (1 dataset):**

| Archivo | Campos utilizados |
|---|---|
| `owid-covid-data.csv` | `iso_code`, `date`, `total_cases`, `total_deaths`, `people_vaccinated`, `population` |

---

## 3. Arquitectura del Pipeline

```
┌──────────────────────────────────────────────────────────────────────┐
│                           PIPELINE ETL                               │
│                                                                      │
│  ┌──────────┐    ┌──────────────┐    ┌───────────┐    ┌───────────┐ │
│  │ etl.py   │    │ transform.py │    │ load.py   │    │ export_   │ │
│  │ EXTRACT  │───▶│ TRANSFORM    │───▶│ LOAD      │───▶│ powerbi.py│ │
│  │          │    │              │    │           │    │           │ │
│  └──────────┘    └──────────────┘    └───────────┘    └───────────┘ │
│       │               │                   │                │        │
│       ▼               ▼                   ▼                ▼        │
│  raw_data/     transformed_data/     MongoDB           CSV para     │
│  *.json        country_health_       proyecto_final.   Power BI     │
│  *.csv         economy.json          country_health_               │
│                                      economy                        │
└──────────────────────────────────────────────────────────────────────┘
```

**Cada fase es independiente:** los archivos intermedios se persisten en disco, permitiendo re-ejecutar cualquier paso sin repetir los anteriores.

---

## 4. Fase 1: Extract (`etl.py`)

### Propósito

Descargar los datos crudos desde las APIs y almacenarlos localmente **sin ninguna transformación**, preservando la respuesta original de cada fuente.

### Flujo de ejecución

```
1. Itera los 4 indicadores del Banco Mundial
   ├── GET https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&per_page=20000
   └── Guarda en raw_data/worldbank_{field}.json

2. Itera los 3 indicadores de WHO GHO
   ├── GET https://ghoapi.azureedge.net/api/{indicator}
   └── Guarda en raw_data/who_{indicator}.json

3. Descarga el dataset COVID-19 de Our World in Data
   ├── GET https://raw.githubusercontent.com/owid/covid-19-data/.../owid-covid-data.csv
   └── Guarda en raw_data/owid_covid.csv (texto plano CSV)
```

### Manejo de errores

Cada fuente se descarga independientemente con `try/except`. Si una API falla, las demás continúan. El pipeline de transformación simplemente omitirá los archivos faltantes.

### Salida generada

```
raw_data/
├── worldbank_gdp_usd.json                        # ~17,500 registros
├── worldbank_population.json                     # ~17,500 registros
├── worldbank_gov_health_exp_pct_gdp.json         # ~17,500 registros
├── worldbank_health_exp_pct_gdp.json             # ~17,500 registros
├── who_MDG_0000000020.json                       # ~5,100 registros
├── who_WHOSIS_000001.json                        # ~12,900 registros (crudos, incluye desglose por sexo)
├── who_MDG_0000000007.json                       # ~63,000 registros (crudos, incluye desglose por sexo)
└── owid_covid.csv                                # ~429,000 filas (datos diarios por país)
```

---

## 5. Fase 2: Transform (`transform.py`)

### Propósito

Leer los datos crudos, normalizarlos, integrarlos por clave compuesta `(country.code ISO3, year)` y generar documentos JSON con la estructura definida en el esquema MongoDB.

### Pipeline de transformación (5 pasos)

#### Paso 1 — Normalización World Bank

- Extrae de cada archivo `data[1]` (arreglo de registros)
- Filtra registros sin `countryiso3code`
- Convierte `date` (string) a `year` (int)
- Convierte `value` a float (o `null` si no es numérico)
- Resultado: lista plana de `{country_code, year, field, value}`

#### Paso 2 — Normalización WHO GHO

- Extrae de cada archivo el arreglo `value`
- **Filtro crítico:** cuando `Dim1Type == "SEX"`, solo toma registros con `Dim1 == "SEX_BTSX"` (ambos sexos). Esto evita duplicados por sexo y asegura que el valor agregado sea el correcto.
- Usa `NumericValue` (float limpio) en lugar de `Value` (string con intervalos)
- Convierte `TimeDim` a `year` (int)
- Resultado: lista plana de `{country_code, year, field, value}`

#### Paso 3 — Metadatos de país

- Consulta la API de países del Banco Mundial: `https://api.worldbank.org/v2/country?format=json&per_page=500`
- Itera todas las páginas hasta agotar los resultados
- Extrae para cada país: `name`, `region.value`, `incomeLevel.value`
- Resultado: diccionario `{ISO3: {name, region, income_level}}` con **296 países**

#### Paso 4 — Datos COVID-19 (Our World in Data)

- Lee el CSV con `csv.DictReader`
- Agrupa por `iso_code` (ISO3) y por año (extraído de los primeros 4 caracteres de `date`)
- Por cada día, actualiza los valores acumulativos (`total_cases`, `total_deaths`, `people_vaccinated`); el último día del año tendrá el acumulado anual
- Resultado: diccionario anidado `{ISO3: {year: {total_cases, total_deaths, people_vaccinated, population}}}` con **237 países**

#### Paso 5 — Merge e integración

- Combina todos los registros normalizados por clave `(country_code, year)`
- **Filtra agregados:** descarta registros cuyo `country_code` no esté en los metadatos de país (elimina códigos como `WLD`, `HIC`, `LIC`, `ARB`, etc.)
- Adjunta metadatos del país: `name`, `region`, `income_level`
- Adjunta datos COVID por país+año
- Construye el documento final según el esquema MongoDB
- **Campos calculados:**
  - `gdp_per_capita` = `gdp_current_usd / population`
  - `vaccination_rate` = `people_vaccinated / population * 100`

### Reglas de valor nulo

Siguiendo la especificación del esquema, los valores faltantes se almacenan como `null` (nunca `""`, `"N/A"` o `0`).

### Salida generada

```
transformed_data/
└── country_health_economy.json    # 18,431 documentos, ~25 MB
```

---

## 6. Fase 3: Load (`load.py`)

### Propósito

Insertar los documentos transformados en una colección de MongoDB con estrategia **upsert** (insertar si no existe, actualizar si ya existe), lo que permite re-ejecuciones seguras sin duplicar datos.

### Configuración

| Parámetro | Valor por defecto | Descripción |
|---|---|---|
| `MONGO_URI` | `mongodb://localhost:27017` | URI de conexión (configurable por variable de entorno) |
| `DB_NAME` | `proyecto_final` | Base de datos destino |
| `COLLECTION_NAME` | `country_health_economy` | Colección destino |
| `BATCH_SIZE` | `1000` | Documentos por lote en `bulk_write` |

### Estrategia de carga

```python
UpdateOne(
    filter={"country.code": doc["country"]["code"], "year": doc["year"]},
    update={"$set": doc},
    upsert=True
)
```

- Clave de negocio: `(country.code, year)`
- Usa `bulk_write` con lotes de 1,000 documentos para maximizar rendimiento
- `ordered=False` permite que MongoDB procese los lotes en paralelo

### Índices creados

| Índice | Tipo | Propósito |
|---|---|---|
| `{country.code: 1, year: 1}` | Unique | Clave de negocio, garantiza unicidad |
| `{country.region: 1}` | Regular | Filtros y agrupaciones regionales |
| `{year: 1}` | Regular | Tendencias temporales |
| `{economy.gdp_current_usd: 1}` | Regular | Ordenamiento y filtros económicos |

### Requisito previo: MongoDB

El proyecto incluye un `docker-compose.yml` para levantar MongoDB 7:

```yaml
services:
  mongodb:
    image: mongo:7
    container_name: proyecto_mongo
    ports:
      - "27017:27017"
    volumes:
      - mongo_data:/data/db
```

```bash
docker compose up -d
```

**Nota:** Se requiere Docker Desktop corriendo en Windows. Alternativamente, se puede usar [MongoDB Atlas](https://www.mongodb.com/atlas) (gratuito, hasta 512 MB) configurando `MONGO_URI` con la cadena de conexión de Atlas.

---

## 7. Modelo de Datos — Esquema MongoDB

### Colección: `country_health_economy`

**Unidad de análisis:** 1 país + 1 año. Cada documento representa todos los indicadores disponibles para un país en un año específico.

### Justificación del diseño documental embebido

> Se decidió utilizar un modelo documental embebido debido a que los indicadores económicos, sanitarios y pandémicos se consultan normalmente de forma conjunta por país y año. Esta estrategia permite reducir operaciones de unión complejas (`$lookup`), mejorar el rendimiento de lectura y aprovechar la naturaleza flexible de MongoDB para integrar datos heterogéneos provenientes de múltiples APIs y datasets públicos.

### Estructura del documento

```json
{
  "country": {
    "code": "GTM",                              // ISO3 (string)
    "name": "Guatemala",                         // string
    "region": "Latin America & Caribbean",       // string | null
    "income_level": "Upper middle income"        // string | null
  },
  "year": 2021,                                  // int

  "economy": {
    "gdp_current_usd": 86455522272.74,           // double | null
    "population": 17598650.0,                     // double | null
    "gdp_per_capita": 4912.62                    // double | null (calculado)
  },

  "health_spending": {
    "current_health_expenditure_gdp_percent": 7.36,   // double | null
    "government_health_expenditure_gdp_percent": 2.66  // double | null
  },

  "health_indicators": {
    "life_expectancy": 72.70,                    // double | null
    "mortality_rate": 26.84,                     // double | null (por 1000 nacidos vivos)
    "disease_cases": [                           // array
      {
        "disease": "Tuberculosis",
        "incidence_per_100k": 23.0,
        "source": "WHO GHO API"
      }
    ]
  },

  "pandemic": {
    "covid_cases": 625029.0,                    // double | null
    "covid_deaths": 16095.0,                    // double | null
    "people_vaccinated": 6535250.0,             // double | null
    "vaccination_rate": 36.62                    // double | null (porcentaje, calculado)
  },

  "metadata": {
    "sources": [                                 // array de strings
      "World Bank API",
      "WHO GHO API",
      "Our World in Data"
    ],
    "last_etl_run": "2026-05-29"                // fecha de ejecución del ETL
  }
}
```

### Ejemplo de consulta en MongoDB

```javascript
// Guatemala 2021: todos los indicadores en un solo documento
db.country_health_economy.findOne({
  "country.code": "GTM",
  "year": 2021
})

// Top 10 países con mayor GDP y su tasa de vacunación COVID (2021)
db.country_health_economy.aggregate([
  { $match: { year: 2021 } },
  { $sort: { "economy.gdp_current_usd": -1 } },
  { $limit: 10 },
  { $project: {
      _id: 0,
      country: "$country.name",
      gdp: "$economy.gdp_current_usd",
      vaccination: "$pandemic.vaccination_rate"
  }}
])

// Correlación regional: gasto en salud vs esperanza de vida (promedio por región)
db.country_health_economy.aggregate([
  { $match: { year: 2020 } },
  { $group: {
      _id: "$country.region",
      avg_life_expectancy: { $avg: "$health_indicators.life_expectancy" },
      avg_health_spending: { $avg: "$health_spending.current_health_expenditure_gdp_percent" }
  }},
  { $sort: { avg_life_expectancy: -1 } }
])
```

---

## 8. Reglas de Transformación

### Código de país

- **Formato:** ISO3 (3 letras mayúsculas)
- **Ejemplos:** `GTM`, `MEX`, `USA`, `DEU`, `JPN`
- **Filtrado de agregados:** se excluyen códigos no nacionales como `WLD` (World), `HIC` (High income), `LIC` (Low income), `ARB` (Arab World), etc. Estos se identifican verificando contra la lista de países reales obtenida de la API del Banco Mundial.

### Año

- **Formato:** `int` (ej: `2021`)
- **World Bank:** el campo `date` (string `"2021"`) se convierte a `int`
- **WHO:** el campo `TimeDim` (int `2021`) se usa directamente
- **OWID:** se extraen los primeros 4 caracteres del campo `date` (`"2021-12-31"` → `2021`)

### Tipos de datos numéricos

Todos los indicadores se almacenan como `double` / `number` (float). No se usan strings para valores numéricos.

### Valores nulos

- Los valores faltantes se almacenan como `null`
- **No se usan:** `"N/A"`, `""`, `"-"`, `0` como placeholder

### Desglose por sexo en WHO

Los indicadores de WHO con dimensión `SEX` (`Dim1Type: "SEX"`) incluyen múltiples registros por año-país (`SEX_BTSX`, `SEX_MLE`, `SEX_FMLE`). La transformación **filtra exclusivamente `SEX_BTSX`** (both sexes) para evitar:
1. Duplicación de documentos por sexo
2. Sobrescritura incorrecta de valores en el merge

---

## 9. Exportación a Power BI (`export_powerbi.py`)

### Decisión técnica

**Intento inicial con conexión directa MongoDB → Power BI:**

Se investigó la conexión nativa desde Power BI Desktop a MongoDB. Power BI no incluye un conector nativo para MongoDB. Las opciones disponibles son:

| Opción | Requisito | Estado |
|---|---|---|
| MongoDB Connector for BI | Licencia MongoDB Enterprise o Atlas (M10+) | ❌ No disponible en entorno académico |
| ODBC Driver (Progress/Devart) | Licencia comercial de terceros | ❌ Costo prohibitivo |
| Python script en Power Query | Requiere configuración de Python en Power BI | ⚠️ Complejo, no portable |
| MongoDB Atlas SQL Interface | Solo en cluster M10+ de Atlas | ❌ Requiere plan de pago |

**Solución adoptada: exportación a CSV tabular plano**

Dado que Power BI Desktop importa CSV de forma nativa y gratuita, se desarrolló `export_powerbi.py`, que aplana los documentos JSON anidados en una tabla relacional de 18 columnas, lista para importar directamente en Power BI con **Get Data > CSV**.

### Estructura del CSV exportado

| Columna | Tipo | Origen |
|---|---|---|
| `country_code` | texto | `country.code` |
| `country_name` | texto | `country.name` |
| `region` | texto | `country.region` |
| `income_level` | texto | `country.income_level` |
| `year` | entero | `year` |
| `gdp_current_usd` | decimal | `economy.gdp_current_usd` |
| `population` | decimal | `economy.population` |
| `gdp_per_capita` | decimal | `economy.gdp_per_capita` |
| `current_health_expenditure_gdp_pct` | decimal | `health_spending.current_health_expenditure_gdp_percent` |
| `government_health_expenditure_gdp_pct` | decimal | `health_spending.government_health_expenditure_gdp_percent` |
| `life_expectancy` | decimal | `health_indicators.life_expectancy` |
| `mortality_rate_u5_per_1000` | decimal | `health_indicators.mortality_rate` |
| `tuberculosis_incidence_per_100k` | decimal | `health_indicators.disease_cases[0].incidence_per_100k` |
| `covid_cases` | decimal | `pandemic.covid_cases` |
| `covid_deaths` | decimal | `pandemic.covid_deaths` |
| `people_vaccinated` | decimal | `pandemic.people_vaccinated` |
| `vaccination_rate_pct` | decimal | `pandemic.vaccination_rate` |
| `data_sources` | texto | `metadata.sources` (separados por `;`) |

**Salida:** `transformed_data/country_health_economy.csv` (18 columnas, 18,431 filas)

### Flujo en Power BI

```
Power BI Desktop
  → Get Data
    → Text/CSV
      → Seleccionar transformed_data/country_health_economy.csv
        → Load
          → Dashboard
```

---

## 10. Guía de Ejecución

### Requisitos

- Python 3.8 o superior
- Docker Desktop (para MongoDB local, opcional — se puede usar MongoDB Atlas)
- Dependencias Python: `pip install -r requirements.txt`

### Ejecución paso a paso

```powershell
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. FASE EXTRACT — Descargar datos crudos
python etl.py
# Salida: raw_data/*.json + raw_data/owid_covid.csv

# 3. FASE TRANSFORM — Integrar y normalizar
python transform.py
# Salida: transformed_data/country_health_economy.json

# 4. FASE LOAD — Cargar en MongoDB
docker compose up -d                  # Iniciar MongoDB (primera vez)
python load.py                        # Insertar documentos

# 5. EXPORT — Generar CSV para Power BI
python export_powerbi.py
# Salida: transformed_data/country_health_economy.csv
```

### Variables de entorno

| Variable | Script | Valor por defecto | Descripción |
|---|---|---|---|
| `MONGO_URI` | `load.py` | `mongodb://localhost:27017` | URI de conexión a MongoDB (útil para Atlas) |

### Uso con MongoDB Atlas (opción sin Docker)

```powershell
# Configurar URI de Atlas (reemplazar <usuario> y <password>)
$env:MONGO_URI = "mongodb+srv://<usuario>:<password>@cluster.mongodb.net"
python load.py
```

---

## 11. Resultados Obtenidos

### Volumetría

| Métrica | Valor |
|---|---|
| Documentos generados | **18,431** |
| Países únicos | **262** |
| Rango de años | **1932 – 2025** |
| Fuentes integradas | 3 (Banco Mundial, WHO GHO, Our World in Data) |
| Indicadores totales | 8 (4 económicos + 3 sanitarios + 1 pandémico compuesto) |



## 12. Estructura del Proyecto

```
ETL-Proyecto-Final-BD2/
│
├── etl.py                         # Fase 1: EXTRACT — descarga datos crudos
├── transform.py                   # Fase 2: TRANSFORM — normaliza e integra
├── load.py                        # Fase 3: LOAD — inserta en MongoDB
├── export_powerbi.py              # Utilidad: exporta CSV para Power BI
│
├── requirements.txt               # Dependencias Python (requests, pymongo)
├── docker-compose.yml             # MongoDB 7 local
├── .gitignore                     # Excluye raw_data/, transformed_data/
│
├── DOCUMENTACION.md               # Este archivo
│
├── Propuesta de esquema MongoDB 368dee98aaa08098b6f1ce39dee779c1.md
│                                  # Documento de diseño del esquema
│
├── raw_data/                      # [gitignored] Datos crudos descargados
│   ├── worldbank_gdp_usd.json
│   ├── worldbank_population.json
│   ├── worldbank_gov_health_exp_pct_gdp.json
│   ├── worldbank_health_exp_pct_gdp.json
│   ├── who_MDG_0000000020.json
│   ├── who_WHOSIS_000001.json
│   ├── who_MDG_0000000007.json
│   └── owid_covid.csv
│
├── transformed_data/              # [gitignored] Datos transformados
│   ├── country_health_economy.json    # Documentos MongoDB (JSON)
│   └── country_health_economy.csv     # Exportación tabular para Power BI
│
└── etl-enviroment/                # [gitignored] Entorno virtual Python
```

---

## 13. Dependencias

```
requests>=2.31.0    # Cliente HTTP para consumo de APIs REST
pymongo>=4.5        # Driver oficial de MongoDB para Python
```

**Módulos de biblioteca estándar utilizados:** `json`, `os`, `csv`, `io`, `sys`, `datetime`.

---

> **Proyecto Final — Bases de Datos 2**
> Universidad Mariano Galvez / Bases de Datos
> Fecha de generación: 2026-05-29

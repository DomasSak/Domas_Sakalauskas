"""Settings: which years and tables of the French road crash data (BAAC) to use.
Source once again: https://data.europa.eu/data/datasets/53698f4ca3a729239d2036df

To use fewer years or tables, edit YEARS and TABLES below.
FILES is the list of where each file is; you normally don't need to change it."""
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent   # project folder, found from where config.py is
RESULTS_DIR = PROJECT_DIR / "results" # path to save numbers
FIGURES_DIR = PROJECT_DIR / "results" / "figures" # path to save figures
RAW_DIR = PROJECT_DIR / "data" / "raw" # path to save raw data
PROCESSED_DIR = PROJECT_DIR / "data" / "processed" # path to save clean data

# --- Choose what you want -------------------------------------------------
YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025]
TABLES = ["characteristics", "places", "road_users"]

# --- Where each file is (download links) ---------------------------------
# Each link = BASE + the file's resource_id (the ID at the end of the
# file's page link on data.gouv.fr)
BASE = "https://www.data.gouv.fr/api/1/datasets/r/"

FILES = {
    2019: {
        "characteristics":  BASE + "e22ba475-45a3-46ac-a0f7-9ca9ed1e283a",
        "places":           BASE + "2ad65965-36a1-4452-9c08-61a6c874e3e6",
        "road_users":       BASE + "36b1b7b3-84b4-4901-9163-59ae8a9e3028",
    },
    2020: {
        "characteristics":  BASE + "07a88205-83c1-4123-a993-cba5331e8ae0",
        "places":           BASE + "e85c41f7-d4ea-4faf-877f-ab69a620ce21",
        "road_users":       BASE + "78c45763-d170-4d51-a881-e3147802d7ee",
    },
    2021: {
        "characteristics":  BASE + "85cfdc0c-23e4-4674-9bcd-79a970d7269b",
        "places":           BASE + "8a4935aa-38cd-43af-bf10-0209d6d17434",
        "road_users":       BASE + "ba5a1956-7e82-41b7-a602-89d7dd484d7a",
    },
    2022: {
        "characteristics":  BASE + "5fc299c0-4598-4c29-b74c-6a67b0cc27e7",
        "places":           BASE + "a6ef711a-1f03-44cb-921a-0ce8ec975995",
        "road_users":       BASE + "62c20524-d442-46f5-bfd8-982c59763ec8",
    },
    2023: {
        "characteristics":  BASE + "104dbb32-704f-4e99-a71e-43563cb604f2",
        "places":           BASE + "8bef19bf-a5e4-46b3-b5f9-a145da4686bc",
        "road_users":       BASE + "68848e2a-28dd-4efc-9d5f-d512f7dbe66f",
    },
    2024: {
        "characteristics":  BASE + "83f0fb0e-e0ef-47fe-93dd-9aaee851674a",
        "places":           BASE + "228b3cda-fdfb-4677-bd54-ab2107028d2d",
        "road_users":       BASE + "f57b1f58-386d-4048-8f78-2ebe435df868",
    },
    2025: {
        "characteristics":  BASE + "e5a1c21d-17cb-4ee0-b85f-8e34aba4d309",
        "places":           BASE + "29db11b7-dad2-480f-943d-725ffdeb9a27",
        "road_users":       BASE + "513b5a4a-20cc-4ee2-a0c8-5e5a82ad69a4",
    },
}

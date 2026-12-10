"""Clean the raw crash data into one tidy table."""
import pandas as pd
import numpy as np
from config import YEARS, RAW_DIR, PROCESSED_DIR
# setup dictionary for renaming the french data to english later, to work with it easier

ENGLISH_NAMES = {
    "Num_Acc": "crash_id",
    "Accident_Id": "crash_id",   # 2022 uses this name instead of Num_Acc
    "jour": "day",
    "mois": "month",
    "an": "year",
    "hrmn": "time",
    "lum": "lighting",
    "dep": "department",
    "com": "town_code",
    "agg": "in_town",
    "int": "junction",
    "atm": "weather",
    "col": "collision",
    "adr": "address",
    "lat": "latitude",
    "long": "longitude",
    "surf": "surface",
    "grav": "severity"
}

tables = []     # empty list, one table per year goes in here
for year in YEARS:
    df = pd.read_csv(RAW_DIR / f"characteristics_{year}.csv", sep=";", dtype=str)
    df = df.rename(columns=ENGLISH_NAMES)   # french to english and also there was one file which used a different column name - fixes that
    print(year, len(df), "All crashes are unique:", df["crash_id"].is_unique)          # print year, how many crashse during it and if they are all unique
    tables.append(df)

crashes = pd.concat(tables, ignore_index=True)   # stack all years into one table

# --- Date and time ---
# glue the text together into "2019-11-30 01:30", then turn it into a real date and time
crashes["datetime"] = pd.to_datetime(
    crashes["year"] + "-" + crashes["month"] + "-" + crashes["day"] + " " + crashes["time"], #write the year-month-day hour:minutes
    format="%Y-%m-%d %H:%M",
)

#overwrite the text into numbers in the columns
crashes["year"] = crashes["datetime"].dt.year          # 2019 
crashes["month"] = crashes["datetime"].dt.month        # 1-12
#add new columns for hours and weekdays
crashes["hour"] = crashes["datetime"].dt.hour          # 0-23
crashes["weekday"] = crashes["datetime"].dt.day_of_week  # 0 = Monday ... 6 = Sunday

# --- Road surface (from the places files) ---
surfaces = []
for year in YEARS:
    df = pd.read_csv(RAW_DIR / f"places_{year}.csv", sep=";", dtype=str)
    df = df.rename(columns=ENGLISH_NAMES)
    df = df.drop_duplicates(subset="crash_id")
    surfaces.append(df[["crash_id", "surface"]])

places = pd.concat(surfaces, ignore_index=True)
crashes = crashes.merge(places, on="crash_id", how="left")

# --- Fatal crashes (from the road_users files) ---
fatal_ids = []
for year in YEARS:
    df = pd.read_csv(RAW_DIR / f"road_users_{year}.csv", sep=";", dtype=str)
    df = df.rename(columns=ENGLISH_NAMES)
    killed = df[df["severity"] == "2"]          # only the people who were killed
    fatal_ids.append(killed["crash_id"])        # the crash IDs they were in

fatal_ids = pd.concat(fatal_ids)
crashes["fatal"] = crashes["crash_id"].isin(fatal_ids)

# --- Missing values ---
for column in ["lighting", "weather", "surface"]:
    crashes[column] = pd.to_numeric(crashes[column])        # text " -1" -> number -1
    missing = (crashes[column] == -1).sum()                 # how many are -1
    print(column, "not filled in (-1):", missing)
    crashes[column] = crashes[column].replace(-1, np.nan)   # -1 -> empty (NaN)

# --- Save the clean table ---
KEEP = ["crash_id", "datetime", "year", "month", "weekday", "hour",
        "department", "in_town", "lighting", "weather", "surface", "fatal"]
crashes = crashes[KEEP]                                  # keep only the columns we need

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)         # create data/processed if missing
crashes.to_csv(PROCESSED_DIR / "crashes.csv", index=False)

print(crashes.shape)
print(crashes.head())
print("Saved to", PROCESSED_DIR / "crashes.csv")
import pandas as pd
from pathlib import Path

root = Path(__file__).parent.parent
pathprocessed = root / "data" / "processed"
csvfile = pathprocessed / "Archigos_4.1.csv"

df = pd.read_csv(csvfile)

for col in df.select_dtypes(["object"]).columns:
    df[col] = df[col].str.strip()

df["continent"] = pd.cut(df["ccode"], bins=[0, 100, 200, 400, 630, 700, 900, 1000], labels=["North America", "South America", "Europe", "Africa", "Middle East", "Asia", "Oceania"], right=False)
df.loc[df["ccode"] == 651, "continent"] = "Africa" # egypt from middle east to africa
df.loc[df["ccode"] == 640, "continent"] = "Asia" # turkey from middle east to asia
df.loc[df["ccode"].isin([352, 371, 372, 373]), "continent"] = "Asia" # cyprus, armenia, georgia, azerbaijan from europe to asia

df["irregular_entry"] = df["entry"].isin(["Irregular", "Foreign Imposition"])
df["irregular_entry"] = df["irregular_entry"].astype(float)
df["irregular_entry"] = df["irregular_entry"].mask(df["entry"].isin(["Unknown"]))

df["irregular_exit"] = df["exit"].isin(["Irregular", "Foreign"])
df["irregular_exit"] = df["irregular_exit"].astype(float)
df["irregular_exit"] = df["irregular_exit"].mask(df["exit"].isin(["Unknown", "Still in Office"]))

datestart = pd.to_datetime(df["startdate"])
df["startyear"] = datestart.dt.year
df["decadestart"] = df["startyear"] // 10 * 10

dateend = pd.to_datetime(df["enddate"])
df["endyear"] = dateend.dt.year
df["decadeend"] = df["endyear"] // 10 * 10



df = df[["obsid", "leadid", "ccode", "idacr", "leader", "startdate", "startyear", "decadestart", "enddate", "endyear", "decadeend", "entry", "exit", "exitcode", "prevtimesinoffice", "gender", "continent", "irregular_entry", "irregular_exit"]]

cleanfile = pathprocessed / "Archigos_4.1_clean.csv"
df.to_csv(cleanfile, index=False, encoding="utf-8")

import pandas as pd
from pathlib import Path

root = Path(__file__).parent.parent
pathprocessed = root / "data" / "processed"
csvfile = pathprocessed / "Archigos_4.1.csv"

df = pd.read_csv(csvfile)

print("Number of rows and columns:")
print(df.shape)
print("")

print("% of Irregular entries")
print(df["entry"].value_counts(dropna=False, normalize = True))
print("")
print("% of Irregular exits")
print(df["exit"].value_counts(dropna=False, normalize = True))
print("")

crosstab = pd.crosstab(df["entry"], df["exit"]).to_string()
country_sort = df[["ccode", "idacr"]].drop_duplicates().sort_values("ccode").to_string()

print("Crosstable of entry and exit:")
print(crosstab)
print("")
print("list of countries and their codes:")
print(country_sort)
print("")

df["continent"] = pd.cut(df["ccode"], bins=[0, 100, 200, 400, 630, 700, 900, 1000], labels=["North America", "South America", "Europe", "Africa", "Middle East", "Asia", "Oceania"], right=False)

df.loc[df["ccode"] == 651, "continent"] = "Africa" # egypt from middle east to africa
df.loc[df["ccode"] == 640, "continent"] = "Asia" # turkey from middle east to asia
df.loc[df["ccode"].isin([352, 371, 372, 373]), "continent"] = "Asia" # cyprus, armenia, georgia, azerbaijan from europe to asia

print("Rows per continent")
print(df["continent"].value_counts(dropna=False))
print("")

df["Irregular_entry"] = df["entry"].isin(["Irregular", "Foreign Imposition"])
df["Irregular_entry"] = df["Irregular_entry"].astype(float)
df["Irregular_entry"] = df["Irregular_entry"].mask(df["entry"].isin(["Unknown"]))

df["Irregular_exit"] = df["exit"].isin(["Irregular", "Foreign"])
df["Irregular_exit"] = df["Irregular_exit"].astype(float)
df["Irregular_exit"] = df["Irregular_exit"].mask(df["exit"].isin(["Unknown", "Still in Office"]))

print("Entry - value_counts(dropna=False)")
print("")
print(df["Irregular_entry"].value_counts(dropna=False))
print("")
print("Exit - value_counts(dropna=False)")
print(df["Irregular_exit"].value_counts(dropna=False))
print("")

print("Irregular entry data:")
print(df.groupby("continent")["Irregular_entry"].agg(["count", "mean"]))
print("Irregular exit data:")
print(df.groupby("continent")["Irregular_exit"].agg(["count", "mean"]))
print("")

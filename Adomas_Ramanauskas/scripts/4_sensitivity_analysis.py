# This file is the same as #3, except with continent_sensitivity, 
# so middle east is now seperate from asia 
# and russia is moved from europe to asia.
# Output file is now sensitivity_by_decade.csv


import pandas as pd
from pathlib import Path


root = Path(__file__).parent.parent
pathprocessed = root / "data" / "processed"
inputcsv = pathprocessed / "Archigos_4.1_clean.csv"
resultsfolder = root / "results"
outputcsv = resultsfolder / "sensitivity_by_decade.csv"
resultsfolder.mkdir(exist_ok=True)


df = pd.read_csv(inputcsv)


df.loc[df["ccode"] == 365, "continent_sensitivity"] = "Asia" # russia moved to asia


df["startmask"] = (df["decadestart"] >= 1900) & (df["decadestart"] <= 1999)
df["endmask"] = (df["decadeend"] >= 1900) & (df["decadeend"] <= 1999)
dfentry = df[df["startmask"]]
dfexit = df[df["endmask"]]


print('\ntotal rows and columns (should print "(3409, 20)")')
print(df.shape)


print("\nvalue counts of irregular entries:")
print("\n", dfentry["irregular_entry"].value_counts(dropna = False), sep = "")


print("\nirregular entries by continent (Middle East seperate, russia moved to Asia):")
print("\n", dfentry.groupby("continent_sensitivity")["irregular_entry"].agg(["count", "sum", "mean"]), sep = "")
print(f'\nsum of irregular entries (should be 507):')
print(dfentry["irregular_entry"].agg(["count", "sum", "mean"]))


print("\nvalue counts of irregular exits:")
print("\n", dfexit["irregular_exit"].value_counts(dropna = False), sep = "")


print("\nirregular exits by continent (Middle East seperate, russia moved to Asia):")
print("\n", dfexit.groupby("continent_sensitivity")["irregular_exit"].agg(["count", "sum", "mean"]), sep = "")
print(f'\nsum of irregular exits (should be 556):')
print(dfexit["irregular_exit"].agg(["count", "sum", "mean"]))


print(f"\nnumber of irregular entries per decade:")
irregular_entries = dfentry.groupby(["continent_sensitivity", "decadestart"])["irregular_entry"].agg(["count", "sum", "mean"])
irregular_entries = irregular_entries.reset_index()
irregular_entries = irregular_entries.rename(columns={"decadestart": "decade", "count": "n_entry", "sum": "irregular_entries", "mean": "share_entry"})
irregular_entries["se_entry"] = (irregular_entries["share_entry"] * (1 - irregular_entries["share_entry"]) / irregular_entries["n_entry"]) ** 0.5
print("\n", irregular_entries.to_string(), sep = "")


print(f"\nnumber of irregular exits per decade:")
irregular_exits = dfexit.groupby(["continent_sensitivity", "decadeend"])["irregular_exit"].agg(["count", "sum", "mean"])
irregular_exits = irregular_exits.reset_index()
irregular_exits = irregular_exits.rename(columns={"decadeend": "decade", "count": "n_exit", "sum": "irregular_exits", "mean": "share_exit"})
irregular_exits["se_exit"] = (irregular_exits["share_exit"] * (1 - irregular_exits["share_exit"]) / irregular_exits["n_exit"]) ** 0.5
print("\n", irregular_exits.to_string(), sep = "")


results_table = pd.merge(irregular_entries, irregular_exits, on = ["continent_sensitivity", "decade"], how ="outer")
print("\n", results_table.to_string(), sep = "")
results_table.to_csv(outputcsv, index = False, encoding = "utf-8")


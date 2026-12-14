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
bycontinentcsv = resultsfolder / "by_continent_sensitivity.csv"
bydecadecsv = resultsfolder / "by_decade_sensitivity.csv"
resultsfolder.mkdir(exist_ok=True)


df = pd.read_csv(inputcsv)


print('\ntotal rows and columns (should print "(3409, 20)")')
print(df.shape)


df.loc[df["ccode"] == 365, "continent_sensitivity"] = "Asia" # russia moved to asia


df["startmask"] = (df["decadestart"] >= 1900) & (df["decadestart"] <= 1999)
df["endmask"] = (df["decadeend"] >= 1900) & (df["decadeend"] <= 1999)
dfentry = df[df["startmask"]]
dfexit = df[df["endmask"]]


print("\nvalue counts of irregular entries:")
print("\n", dfentry["irregular_entry"].value_counts(dropna = False), sep = "")


print("\nirregular entries by continent (Middle East seperate, russia moved to Asia):")
irregular_entries_cont = dfentry.groupby("continent_sensitivity")["irregular_entry"].agg(["count", "sum", "mean"])
irregular_entries_cont = irregular_entries_cont.reset_index()
irregular_entries_cont = irregular_entries_cont.rename(columns={"continent": "continent", "count": "n_entry", "sum": "irregular_entries", "mean": "share_entry"})
irregular_entries_cont["se_entry"] = (irregular_entries_cont["share_entry"] * (1 - irregular_entries_cont["share_entry"]) / irregular_entries_cont["n_entry"]) ** 0.5
print("\n", irregular_entries_cont, sep = "")
print(f'\nsum of irregular entries (should be 507):')
print(dfentry["irregular_entry"].agg(["count", "sum", "mean"]))


print("\nvalue counts of irregular exits:")
print("\n", dfexit["irregular_exit"].value_counts(dropna = False), sep = "")


print("\nirregular exits by continent (Middle East seperate, russia moved to Asia):")
irregular_exits_cont = dfexit.groupby("continent_sensitivity")["irregular_exit"].agg(["count", "sum", "mean"])
irregular_exits_cont = irregular_exits_cont.reset_index()
irregular_exits_cont = irregular_exits_cont.rename(columns={"continent": "continent", "count": "n_exit", "sum": "irregular_exits", "mean": "share_exit"})
irregular_exits_cont["se_exit"] = (irregular_exits_cont["share_exit"] * (1 - irregular_exits_cont["share_exit"]) / irregular_exits_cont["n_exit"]) ** 0.5
print("\n", irregular_exits_cont, sep = "")
print(f'\nsum of irregular exits (should be 556):')
print(dfexit["irregular_exit"].agg(["count", "sum", "mean"]))


results_table_cont = pd.merge(irregular_entries_cont, irregular_exits_cont, on = ["continent_sensitivity"], how ="outer")
print("irregular entries and exits by continent, results table:")
print("\n", results_table_cont.to_string(), sep = "")
results_table_cont.to_csv(bycontinentcsv, index = False, encoding = "utf-8")


print(f"\nnumber of irregular entries per decade:")
irregular_entries_dec = dfentry.groupby(["continent_sensitivity", "decadestart"])["irregular_entry"].agg(["count", "sum", "mean"])
irregular_entries_dec = irregular_entries_dec.reset_index()
irregular_entries_dec = irregular_entries_dec.rename(columns={"decadestart": "decade", "count": "n_entry", "sum": "irregular_entries", "mean": "share_entry"})
irregular_entries_dec["se_entry"] = (irregular_entries_dec["share_entry"] * (1 - irregular_entries_dec["share_entry"]) / irregular_entries_dec["n_entry"]) ** 0.5
print("\n", irregular_entries_dec.to_string(), sep = "")


print(f"\nnumber of irregular exits per decade:")
irregular_exits_dec = dfexit.groupby(["continent_sensitivity", "decadeend"])["irregular_exit"].agg(["count", "sum", "mean"])
irregular_exits_dec = irregular_exits_dec.reset_index()
irregular_exits_dec = irregular_exits_dec.rename(columns={"decadeend": "decade", "count": "n_exit", "sum": "irregular_exits", "mean": "share_exit"})
irregular_exits_dec["se_exit"] = (irregular_exits_dec["share_exit"] * (1 - irregular_exits_dec["share_exit"]) / irregular_exits_dec["n_exit"]) ** 0.5
print("\n", irregular_exits_dec.to_string(), sep = "")


results_table_dec = pd.merge(irregular_entries_dec, irregular_exits_dec, on = ["continent_sensitivity", "decade"], how ="outer")
print("irregular entries and exits by decade, results table:")
print("\n", results_table_dec.to_string(), sep = "")
results_table_dec.to_csv(bydecadecsv, index = False, encoding = "utf-8")


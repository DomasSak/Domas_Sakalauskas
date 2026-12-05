from pathlib import Path

import numpy as np
import pandas as pd

data_file = Path(__file__).resolve().parents[1] / "data" / "planetary_systems.csv"
df = pd.read_csv(data_file)

df["ecc"] = df["pl_orbeccen"].fillna(0.0)

#calculating the habitable zone (using the Stefan-Boltzmann law and Kopparapu habitable zone boundaries)

lum_solar = (df["st_rad"] ** 2) * ((df["st_teff"] / 5778.0) ** 4)
insol_calc = lum_solar / ((df["pl_orbsmax"] ** 2) * np.sqrt(1 - df["ecc"] ** 2))
df["insol"] = df["pl_insol"].fillna(insol_calc) if "pl_insol" in df.columns else insol_calc

t_star = df["st_teff"] - 5780.0
s_hz_inner = 1.107 + 1.332e-4 * t_star + 1.580e-8 * (t_star**2) - 8.308e-12 * (t_star**3) - 1.931e-15 * (t_star**4)
s_hz_outer = 0.356 + 6.171e-5 * t_star + 1.698e-9 * (t_star**2) - 3.198e-12 * (t_star**3) - 5.575e-16 * (t_star**4)
df["in_hz"] = (df["insol"] <= s_hz_inner) & (df["insol"] >= s_hz_outer)

#calculating terrestrial size and mass (using the bulk density formula)

df["density_gcm3"] = 5.51 * (df["pl_bmasse"] / (df["pl_rade"] ** 3))
valid_radius = df["pl_rade"].between(0.5, 1.6)
valid_mass = df["pl_bmasse"].isna() | (df["pl_bmasse"] <= 5.0)
valid_density = df["density_gcm3"].isna() | (df["density_gcm3"] >= 3.5)
df["is_terrestrial"] = valid_radius & valid_mass & valid_density

#calculating orbital stability and distance

df["is_stable"] = df["ecc"] < 0.2
df["light_travel_yr"] = df["sy_dist"] * 3.26156     #converting to light-years

#printing insights

total_planets = len(df)
ins1 = df["in_hz"].sum()
ins2 = (df["in_hz"] & df["is_terrestrial"]).sum()
candidates = df[df["in_hz"] & df["is_terrestrial"] & df["is_stable"]].copy()
ins3 = len(candidates)

print("Insight 1: Planet habitability filter")
print(f"Total confirmed planets:       {total_planets:,} (100.0%)")
print(f"1. In habitable zone:          {ins1:,} ({ins1/total_planets*100:.2f}%)")
print(f"2. + terrestrial size/mass:    {ins2:,} ({ins2/total_planets*100:.2f}%)")
print(f"3. + low eccentricity (<0.2):  {ins3:,} ({ins3/total_planets*100:.2f}%)")

print("\nInsight 2: Host star types")
bins = [0, 3900, 5300, 6000, 10000]
labels = ["M-Dwarf (Cool Red)", "K-Dwarf (Orange)", "G-Dwarf (Sun-like)", "F-Star (Hot)"]
candidates["star_type"] = pd.cut(candidates["st_teff"], bins=bins, labels=labels)
for stype, count in candidates["star_type"].value_counts().items():
    print(f"{stype:<20}: {count:>2} planets ({count/ins3*100:.1f}%)")

print("\nInsight 3: Orbit shape")
lost_to_ecc = ins2 - ins3
print(f"Rocky HZ planets eliminated by elliptical orbits (ecc >= 0.2): {lost_to_ecc} of {ins2} ({lost_to_ecc/ins2*100:.1f}%)")

print("\nInsight 4: Radio travel time and communication lag")
inside_radio_bubble = candidates[candidates["light_travel_yr"] <= 100]
median_dist = candidates["light_travel_yr"].median()
print(f"Candidates inside Earth's 100-ly radio bubble: {len(inside_radio_bubble)} of {ins3}")
print(f"Median one-way signal time to candidates:      {median_dist:.1f} years (round-trip: {median_dist*2:.1f} years)")


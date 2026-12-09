from pathlib import Path

import numpy as np
import pandas as pd

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "planetary_systems.csv"


def load_and_analyze() -> pd.DataFrame:
    df = pd.read_csv(DATA_FILE)

    #treating planets without a measured eccentricity as having circular orbits

    df["ecc"] = df["pl_orbeccen"].fillna(0.0)

    #calculating habitable zone (using the Stefan-Boltzmann law and Kopparapu formula)

    lum_solar = (df["st_rad"] ** 2) * ((df["st_teff"] / 5778.0) ** 4)
    insol_calc = lum_solar / ((df["pl_orbsmax"] ** 2) * np.sqrt(1 - df["ecc"] ** 2))
    df["insol"] = (df["pl_insol"].fillna(insol_calc) if "pl_insol" in df.columns else insol_calc)

    t_star = df["st_teff"] - 5780.0
    s_hz_inner = (1.107 + 1.332e-4 * t_star + 1.580e-8 * t_star**2 - 8.308e-12 * t_star**3 - 1.931e-15 * t_star**4)
    s_hz_outer = (0.356 + 6.171e-5 * t_star + 1.698e-9 * t_star**2 - 3.198e-12 * t_star**3 - 5.575e-16 * t_star**4)
    df["in_hz"] = (df["insol"] <= s_hz_inner) & (df["insol"] >= s_hz_outer)

    #calculating bulk density, terrestrial size and mass

    df["density_gcm3"] = 5.51 * (df["pl_bmasse"] / df["pl_rade"] ** 3)
    valid_radius = df["pl_rade"].between(0.5, 1.6)
    valid_mass = df["pl_bmasse"].isna() | (df["pl_bmasse"] <= 5.0)
    valid_density = df["density_gcm3"].isna() | (df["density_gcm3"] >= 3.5)
    df["is_terrestrial"] = valid_radius & valid_mass & valid_density

    #calculating orbital stability and light travel time

    df["is_stable"] = df["ecc"] < 0.2
    df["light_travel_yr"] = df["sy_dist"] * 3.26156     #converting to light-years

    return df
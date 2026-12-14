import pandas as pd

from src.analysis import load_and_analyze

#printing insights

def main() -> None:
    df = load_and_analyze()
    total_planets = len(df)
    ins1 = int(df["in_hz"].sum())
    ins2 = int((df["in_hz"] & df["is_terrestrial"]).sum())
    candidates = df[df["in_hz"] & df["is_terrestrial"] & df["is_stable"]].copy()
    ins3 = len(candidates)

    print("Insight 1: Planet habitability filter")
    print(f"Total confirmed planets:       {total_planets:,} (100.0%)")
    print(f"1. In habitable zone:          {ins1:,} ({ins1 / total_planets * 100:.2f}%)")
    print(f"2. + terrestrial size/mass:    {ins2:,} ({ins2 / total_planets * 100:.2f}%)")
    print(f"3. + low eccentricity (<0.2):  {ins3:,} ({ins3 / total_planets * 100:.2f}%)")

    print("\nInsight 2: Host star types")
    bins = [0, 3900, 5300, 6000, 10000]
    labels = ["M-Dwarf (Cool Red)", "K-Dwarf (Orange)", "G-Dwarf (Sun-like)", "F-Star (Hot)"]
    candidates["star_type"] = pd.cut(candidates["st_teff"], bins=bins, labels=labels)
    for star_type, count in candidates["star_type"].value_counts().items():
        print(f"{star_type:<20}: {count:>2} planets ({count / ins3 * 100:.1f}%)")

    print("\nInsight 3: Orbit shape")
    lost_to_ecc = ins2 - ins3
    print(f"Rocky HZ planets eliminated by elliptical orbits (ecc >= 0.2): " f"{lost_to_ecc} of {ins2} ({lost_to_ecc / ins2 * 100:.1f}%)")
    measured_ecc = int(candidates["pl_orbeccen"].notna().sum())
    measured_mass = int(candidates["pl_bmasse"].notna().sum())
    both_measured = int(
        (candidates["pl_orbeccen"].notna() & candidates["pl_bmasse"].notna()).sum()
    )
    print(f"Candidates with measured eccentricity: {measured_ecc} of {ins3}")
    print(f"Candidates with measured mass:         {measured_mass} of {ins3}")
    print(f"Candidates with both measurements:     {both_measured} of {ins3}")

    print("\nInsight 4: Radio travel time and communication lag")
    inside_radio_bubble = candidates[candidates["light_travel_yr"] <= 100]
    median_dist = candidates["light_travel_yr"].median()
    print(f"Candidates inside Earth's 100-ly radio bubble: {len(inside_radio_bubble)} of {ins3}")
    print(f"Median one-way signal time to candidates:      " f"{median_dist:.1f} years (round-trip: {median_dist * 2:.1f} years)")


if __name__ == "__main__":
    main()


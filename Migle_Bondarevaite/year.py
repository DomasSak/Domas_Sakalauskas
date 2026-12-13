# How often does the astrology sign match the real constellation of the Sun?
import csv
from datetime import date, timedelta
from pathlib import Path

import matplotlib.pyplot as plt
from astropy.coordinates import GeocentricTrueEcliptic, get_body, get_constellation
from astropy.time import Time

YEAR = 2006

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
         "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
# official astronomy names that differ from the astrology names
RENAME = {"Scorpius": "Scorpio", "Capricornus": "Capricorn",
          "Ophiucus": "Ophiuchus"}  # the library spells it without the second h

# 1. Check the Sun at noon (UTC) on every day of the year
rows = []
day = date(YEAR, 1, 1)
while day.year == YEAR:
    time = Time(f"{day} 12:00")
    sun = get_body("sun", time)
    angle = sun.transform_to(GeocentricTrueEcliptic(equinox=time)).lon.deg
    sign = SIGNS[int(angle // 30)]
    constellation = get_constellation(sun)
    constellation = RENAME.get(constellation, constellation)
    rows.append([day, sign, constellation, sign == constellation])
    day += timedelta(days=1)

# 2. Save the data as a CSV table (opens in Excel or any text editor)
Path("results").mkdir(exist_ok=True)
with open("results/sun_by_day.csv", "w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["date", "astrology_sign", "real_constellation", "match"])
    writer.writerows(rows)

# 3. Count the matching days
matches = sum(row[3] for row in rows)
print(f"{matches} of {len(rows)} days match ({100 * matches / len(rows):.1f}%)")

# 4. Compare how many days the Sun gets in each sign and each constellation
names = SIGNS[:8] + ["Ophiuchus"] + SIGNS[8:]
sign_days = [sum(row[1] == name for row in rows) for name in names]
real_days = [sum(row[2] == name for row in rows) for name in names]

positions = range(len(names))
plt.figure(figsize=(11, 5))
plt.bar([p - 0.2 for p in positions], sign_days, width=0.4, label="Astrology sign")
plt.bar([p + 0.2 for p in positions], real_days, width=0.4, label="Real constellation")
plt.xticks(positions, names, rotation=45, ha="right")
plt.ylabel("Days")
plt.title(f"Days the Sun spends in each sign and constellation, {YEAR}")
plt.legend()
plt.tight_layout()
plt.savefig("results/days_per_sign.png", dpi=150)
print("Saved results/sun_by_day.csv and results/days_per_sign.png")

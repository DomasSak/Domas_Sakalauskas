# Where were the Sun, Moon and planets when you were born?
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib.pyplot as plt
import numpy as np

from astropy.coordinates import GeocentricTrueEcliptic, get_body, get_constellation
from astropy.time import Time

BIRTH = "2006-06-19 13:45"
TIME_ZONE = "Europe/Vilnius"

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
         "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
BODIES = ["sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn"]

# 2. Turn local birth time into the time format astronomers use
local_time = datetime.strptime(BIRTH, "%Y-%m-%d %H:%M")
local_time = local_time.replace(tzinfo=ZoneInfo(TIME_ZONE))
time = Time(local_time)

# 3. For each body, find its astrological sign and its real constellation
print(f"Born {BIRTH} ({TIME_ZONE})\n")
print(f"{'Body':<10}{'Astrology sign':<18}Real constellation")

positions = []  # remember the results for the picture

for name in BODIES:
    body = get_body(name, time)
    # angle (0-360 degrees) along the Sun's yearly path
    angle = body.transform_to(GeocentricTrueEcliptic(equinox=time)).lon.deg
    sign = SIGNS[int(angle // 30)]  # each sign is a 30 degree slice
    constellation = get_constellation(body)
    print(f"{name.title():<10}{sign:<18}{constellation}")
    positions.append((name.title(), angle, constellation))

# 4. Draw the chart as a circle
fig, ax = plt.subplots(figsize=(8, 8), subplot_kw={"projection": "polar"})
ax.set_theta_zero_location("W")  # start Aries on the left, like astrology charts
ax.set_ylim(0, 10)
ax.set_yticks([])
ax.set_xticks([])
ax.grid(False)

# the 12 sign slices (matplotlib measures angles in radians)
for i, sign in enumerate(SIGNS):
    start = np.radians(i * 30)
    ax.plot([start, start], [0, 10], color="lightgray", linewidth=1)
    ax.text(start + np.radians(15), 9.2, sign, ha="center", va="center")

# one dot per body, each at its own distance from the centre so labels don't overlap
for i, (name, angle, constellation) in enumerate(positions):
    theta = np.radians(angle)
    radius = 2 + i
    ax.scatter(theta, radius, s=80)
    ax.annotate(f"{name}\n(in {constellation})", (theta, radius), xytext=(0, 8),
                textcoords="offset points", ha="center", fontsize=8)

ax.set_title(f"Birth chart: {BIRTH} ({TIME_ZONE})", pad=20)

# 5. Save the picture
Path("results").mkdir(exist_ok=True)
plt.savefig("results/birth_chart.png", dpi=150, bbox_inches="tight")
print("\nPicture saved to results/birth_chart.png")

# Most Challenging Sightseeing Walks in Vilnius

## Summary

**Question:** How physically demanding is a sightseeing walk in Vilnius, and which route between the well-known sights is the hardest?

Vilnius Old Town is flat, but many famous viewpoints (Gediminas Hill, the Three Crosses, Tauras Hill) are on steep ground. I compare a set of walking routes between popular sights by total climb, steepness and route length, and rank them with a combined challenge score.

The project has two parts:

1. **Route tool** (`src/freehand.py`): a Streamlit app where I draw a route freehand on a map, a function Google Maps does not offer, or find one between places. It computes distance, elevation profile, total climb, estimated time and energy expenditure (kcal), and exports everything as GeoJSON.
At first I treated the app itself as the project, but it is also a data collection tool: freehand drawing lets me create routes that standard routing services would not produce, and the exported data can be analysed.

[Screen recording of the route tool](https://drive.google.com/file/d/19tlZl-T1e-DNZ0mKEmNPSqqhRxYZUjgR/view?usp=sharing)

2. **Analysis** (`notebooks/analysis.ipynb`): loads the exported routes from `data/`, measures how hard each one is, and ranks them. It also compares route types and tests how sensitive the ranking is to my choice of weights, to check whether the conclusions hold up under a different definition of "hard".

## Data

The data is created with the app itself, not downloaded from a single source. I drew ten walking routes between sights in Vilnius, in four categories: Urban (Old Town and city centre), Hilly / Trail (hills and viewpoints), Park / Forest and Riverside. Each route is exported as a GeoJSON file (`Download GeoJSON` in the Save panel) and stored in `data/`.

Each file contains the route geometry (`LineString`) and these properties:

| Property | Meaning |
|---|---|
| `route_name`, `category` | Name and type (Park / Forest, Urban, Riverside, Hilly / Trail) |
| `activity` | `walk`, `run` or `bike` (all routes in this project are `walk`) |
| `distance_km` | Route length |
| `estimated_time_min`, `avg_speed_kmh` | Estimated from a default walking speed (5 km/h); I did not enter my own times, so all routes are comparable |
| `calories_kcal`, `weight_kg` | Energy estimate based on MET values, speed and body weight (70 kg) |
| `elevation_max_m`, `elevation_min_m`, `elevation_gain_m` | Elevation summary (gain counts only uphill steps) |
| `elevation_profile` | List of `{km, elevation_m}` points along the route |

External services used by the app (internet connection required):

* Map tiles and geocoding: OpenStreetMap, Photon (Komoot), Nominatim
* Routing along footpaths and bike routes: routing.openstreetmap.de
* Elevation: Open-Meteo Elevation API (fallback: OpenTopoData SRTM 30 m)
* Front-end libraries and fonts loaded from CDNs: Leaflet, Chart.js, Google Fonts

No API keys or credentials are needed. The notebook itself works offline, because it only reads the saved GeoJSON files.

## How to run

```
cd 2026_FF_Student_Projects/Egle_Indicianskyte
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**Step 1: collect routes (optional, the routes I used are already in `data/`)**

```
streamlit run src/freehand.py
```

Draw a route or find one between two sights, choose **Walking** and your weight in the Statistics view (leave "Your time" empty so that all routes use the same default pace), then pick a name and category and save it from the Route view. Move the downloaded `.geojson` files into `data/`, either by hand or from the terminal:

```
mv ~/Downloads/*.geojson data/
```

**Step 2: run the analysis**

Open `notebooks/analysis.ipynb`, select a Python kernel and use *Restart & Run All*. It reads the files from `data/` with relative paths and writes figures and tables to `results/`.

## Method

Difficulty comes mainly from climbing, with route length as a secondary factor. For every route the notebook measures total climb, total descent, climb per km, the steepest uphill stretch and the distance spent on grades of at least 5%. The last two are reported for description and are not part of the score. Descents count at a reduced weight (0.3 of a metre of climb), because walking downhill still loads the knees and quads.

The **challenge score (0-100)** combines three components: distance, effective load (climb plus weighted descent) and load per km (steepness), with weights 0.25 / 0.40 / 0.35. Each component is rescaled between the easiest and the hardest route in the data. This means the score is **relative**: 100 is the hardest route in this set and 0 the easiest. It is not an absolute measure of difficulty and would change if routes were added.

The weights are my own choices, so the notebook also recomputes the ranking with other weightings (distance only, load only, steepness only, no descent, double descent) to see which routes stay at the top.

## Results

**Hardest walk.** Vingis Park Loop ranks first (score 68.9), followed by Hill to Hill (66.6), Sakuros Tauras Gediminas (58.6) and Three Crosses (58.5). Vingis wins by combining the longest distance (5.3 km) with a large climb (96 m) and the highest effective load (123.4 m). The gap between #1 and #2 is only 2.3 points, and #3 and #4 are essentially tied (0.1 points). With a ~30 m terrain model, these pairs should be read as near-ties, not strict orderings.

**Short and steep vs long and flat.** The four highest scores belong to the four routes with the most climb (Hill to Hill 101 m, Vingis 96 m, Sakuros 88 m, Three Crosses 77 m), whether they are short or long. Spearman ρ between climb and score is 0.98, against 0.14 for distance. This is partly built into the score: 75% of it comes from climb-based load, and dividing by distance in load per km cancels most of the distance effect. The result therefore shows that climbing drives the ranking *as defined here*, not that nothing else makes a walk hard. Changing the descent weight (0.0 or 0.6) barely changes the order (ρ = 0.99).

**Route type.** Hilly / Trail (4 routes) is hardest (mean score 56.8, median 58.6), ahead of Riverside (2 routes, mean 26.7) and Urban (3 routes, mean 21.9, median 22.0). Park / Forest has only one route, so it cannot be compared. With so few routes per category, this describes this set of routes only. The categories are my own labels: Sakuros Tauras Gediminas is filed as Hilly / Trail because it links two hills (88 m of climb), even though it is long and mostly urban.

**Stability.** The six weightings fall into three families: distance, load (baseline, no descent, double descent, load only) and steepness. Vingis ranks #1 in five of the six scenarios, but those five are mostly variants of the same load-based idea. It drops to #6 when only steepness counts, and Three Crosses takes #1 there. Hill to Hill and Three Crosses stay near the top under load-based weightings but fall to #9 and #10 when only distance counts. Sakuros is the most consistent route (#3 or #4 in every scenario, rank SD 0.55). Spearman correlations with the baseline ranking are 0.99 for no descent, double descent and load only, 0.67 for steepness only and 0.14 for distance only.

**For a visitor.**
- *Easy:* Old Town Spine (1.4 km, 4 m climb) and Vilnia River Path (2.6 km, 26 m).
- *Long but gentle:* Neris Embankment (4.1 km, 38 m climb, 12.5 m of load per km) and Grand Old Town Loop (4.0 km, 52 m, 16.6 m/km).
- *Moderate:* University and Churches (1.7 km, 41 m) is short but steeper per km (27.5 m/km) than the two long walks above.
- *Demanding:* Vingis Park Loop, Hill to Hill, Sakuros Tauras Gediminas and Three Crosses (77 m of climb in just 0.6 km). Gediminas Hill (1.8 km, 66 m) is a milder version of the same effort. Good shoes and some fitness help on all of these.

**Limitations.** The sample is small and hand-picked (10 routes, some overlapping). Elevation comes from a ~30 m terrain model sampled at up to 60 points and smoothed with a 3-point median, which lowers the measured climb (for Vingis, 159 m in the app versus 96 m after smoothing). Maximum grades (up to 170%) are sampling artifacts on short segments; they are shown for description only and are not used in the score. Calories ignore slope (Spearman ρ between distance and calories = 1.00), so they are excluded from the score. Distance, load and load per km are mathematically related. The score weights, descent weight and category labels are judgement calls, and scores are relative to this set of routes.

### Ranking

| Rank | Route | Category | Distance (km) | Climb (m) | Score |
|---|---|---|---|---|---|
| 1 | Vingis Park Loop | Park / Forest | 5.3 | 96 | 68.9 |
| 2 | Hill to Hill | Hilly / Trail | 1.2 | 101 | 66.6 |
| 3 | Sakuros Tauras Gediminas | Hilly / Trail | 3.7 | 88 | 58.6 |
| 4 | Three Crosses | Hilly / Trail | 0.6 | 77 | 58.5 |
| 5 | Gediminas Hill | Hilly / Trail | 1.8 | 66 | 43.5 |
| 6 | Grand Old Town Loop | Urban | 4.0 | 52 | 39.3 |
| 7 | Neris Embankment | Riverside | 4.1 | 38 | 32.7 |
| 8 | University and Churches | Urban | 1.7 | 41 | 22.0 |
| 9 | Vilnia River Path | Riverside | 2.6 | 26 | 20.7 |
| 10 | Old Town Spine | Urban | 1.4 | 4 | 4.4 |

![Top routes](results/top_routes.png)

### Key files

Figures:
* [Top routes, score breakdown](results/top_routes.png)
* [Elevation profiles of the top 3](results/profiles_walk.png)
* [Length versus climb](results/length_vs_climb.png)
* [Rank sensitivity across weightings](results/sensitivity_walk.png)

Tables:
* [Full ranking](results/ranking.csv)
* [Descriptive statistics](results/descriptive_stats.csv)
* [Spearman correlations with score](results/spearman_correlations.csv)
* [Scores by category](results/by_category.csv)
* [Rank stability](results/sensitivity_walk.csv)

## Limitations

* The routes are a small sample that I chose myself, and several of them overlap or lie in the same area (the hills, the Old Town), so they are not independent. The results describe these routes, not Vilnius in general.
* The challenge score is relative to the routes in the data, and its weights and the descent weight are judgement calls.
* Elevation is sampled at up to about 60 points per route, so total climb is an approximation and small ups and downs can be missed. Long routes are sampled more coarsely than short ones.
* Elevation data resolution (about 30 m for SRTM-based sources) limits accuracy on short, steep sections, and bridges or stairs may be smoothed out.
* Distance, load and steepness are related (steepness is load divided by distance), so the three components are not fully independent. Energy (kcal) is exported by the app but not used in the score, because it is estimated from speed and body weight and does not account for slope. 
* New routes created with the app depend on OpenStreetMap data and on the public routing and elevation services being available, and the same route may give slightly different values later if these services change. The analysis itself only reads the saved GeoJSON files, so it can be reproduced at any time, even offline.
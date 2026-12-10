# Most Challenging Sightseeing Walks in Vilnius

## Summary

**Question:** How physically demanding is a sightseeing walk in Vilnius, and which route between the well-known sights is the hardest?

Vilnius Old Town is flat, but many famous viewpoints (Gediminas Hill, the Three Crosses, Tauras Hill) are on steep ground. I compare a set of walking routes between popular sights by total climb, steepness and route length, and rank them with a combined challenge score.

The project has two parts:

1. **Route tool** (`src/freehand.py`): a Streamlit app where I draw a route freehand on a map, a function Google Maps does not offer, or find one between places. It computes distance, elevation profile, total climb, estimated time and energy expenditure (kcal), and exports everything as GeoJSON.
At first I treated the app itself as the project, but it is also a data collection tool: freehand drawing lets me create routes that standard routing services would not produce, and the exported data can be analysed.
2. **Analysis** (`notebooks/analysis.ipynb`): loads the exported routes from `data/`, measures how hard each one is, and ranks them. It also compares route types and tests how sensitive the ranking is to my choice of weights, to check whether the conclusions hold up under a different definition of "hard".

## Data

The data is created with the app itself, not downloaded from a single source. I drew about ten walking routes between sights in Vilnius, in four categories: Urban (Old Town and city centre), Hilly / Trail (hills and viewpoints), Park / Forest and Riverside. Each route is exported as a GeoJSON file (`Download GeoJSON` in the Save panel) and stored in `data/`.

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

*To be completed after the analysis.* Planned content:

* A ranking of the sightseeing walks from most to least challenging, with the hardest route and the reason it is hard
* Whether short steep walks (such as the hill climbs) or long flat walks rank higher
* Which route category is hardest on average
* How stable the ranking is when the weights change
* Figures: top routes, elevation profiles of the top 3, length versus climb
* Links to the key files in `results/`

## Limitations

* The routes are a small sample that I chose myself, and several of them overlap or lie in the same area (the hills, the Old Town), so they are not independent. The results describe these routes, not Vilnius in general.
* The challenge score is relative to the routes in the data, and its weights and the descent weight are judgement calls.
* Elevation is sampled at up to about 60 points per route, so total climb is an approximation and small ups and downs can be missed. Long routes are sampled more coarsely than short ones.
* Elevation data resolution (about 30 m for SRTM-based sources) limits accuracy on short, steep sections, and bridges or stairs may be smoothed out.
* Distance, load and steepness are related (steepness is load divided by distance), so the three components are not fully independent. Energy (kcal) is exported by the app but not used in the score, because it is estimated from speed and body weight and does not account for slope. 
* New routes created with the app depend on OpenStreetMap data and on the public routing and elevation services being available, and the same route may give slightly different values later if these services change. The analysis itself only reads the saved GeoJSON files, so it can be reproduced at any time, even offline.
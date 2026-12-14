# Exploring the Fermi Paradox with Python

## Summary

The program analyses real astronomical data and tests possible explanations for the Fermi Paradox – the contradiction between the high probability of extraterrestrial civilizations and the total lack of evidence for them.

## Data

The project uses a reduced snapshot saved as `data/planetary_systems.csv`.

**Source:** [NASA Exoplanet Archive — Planetary Systems table](https://exoplanetarchive.ipac.caltech.edu/cgi-bin/TblView/nph-tblView?app=ExoTbls&config=PS)

DOI: [10.26133/NEA12](https://doi.org/10.26133/NEA12)

**Retrieved:** 2026-11-22

**Filter:** `default_flag = 1` (one row per planet)

**Columns used:** `pl_name`, `hostname`, `pl_orbsmax`, `pl_rade`, `pl_bmasse`, `pl_insol`, `st_teff`, `sy_dist`, `st_rad`, `pl_orbeccen`

## How to run

Clone the repository and move into the project folder:

```
git clone https://github.com/[your-username]/2026_FF_Student_Projects.git
cd 2026_FF_Student_Projects/Rusne_Staisiunaite
```

Then create and activate a virtual environment:

```
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS/Linux
source .venv/bin/activate
```

Lastly, install the dependencies and run the analysis report:

```
python -m pip install -r requirements.txt
python -m src.script
```

And generate the plots:

```
python -m src.plots
```

## Results

Several conclusions can be made from this data analysis project:

1. **Planets are common, but the habitable ones are scarce** – out of all 6473 planets analysed, less than 1% of them pass all three physical checks (is in the habitable zone, terrestrial and has stable eccentricity).

   ![Planet habitability filter](results/planet_habitability_filter.png)

2. **Almost all rocky habitable zone candidates orbit cool, dim M-dwarfs (red dwarfs)** – true Sun-like (G-dwarf) systems are nearly absent.

   ![Exoplanet distribution by starlight and host-star temperature](results/exoplanet_distribution.png)

3. **Orbits are mostly circular or unmeasured** – none of the candidates were eliminated by extreme oval orbits and the few with measured orbits are nearly circular, although most of the candidates have unmeasured orbits. Of the 8 candidates, 2 have measured eccentricities, 3 have measured masses, and none have both measurements.

   ![Orbit shapes of candidates](results/orbit_shapes.png)

4. **Almost all candidates lie far from Earth's current 100-year radio sphere** – the median one-way signal travel time is around 440 years, which leaves us with a delay of centuries.

   ![Radio travel time for all candidates](results/radio_travel_time.png)

How this correlates with what we know from the Fermi Paradox itself:

* **The results support the "Rare Earth" hypothesis** – the number of truly habitable planets drops drastically to near zero, which suggests that intelligent life may simply be exceptionally rare;

* **"The great silence" may be a speed-of-light delay** – even if intelligent civilizations do exist, our radio signals have not yet reached even the closest ones, and since there is no faster way to exchange in signals than at the speed of light, a two-way conversation with another civilization could take up almost 9 centuries, which makes it impractical.

**Important note:** small rocky planets are much easier for telescopes to spot when they pass in front of small and dim red dwarfs than large and bright Sun-like stars, which means that the results partly reflect what the instruments can see best, and not necessarily what exists across the entire galaxy. Moreover, most small rocky candidates still lack direct eccentricity and mass measurements, meaning future telescopes could still eliminate some of these candidates once their orbits and atmospheres are measured.


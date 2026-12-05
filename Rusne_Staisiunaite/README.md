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






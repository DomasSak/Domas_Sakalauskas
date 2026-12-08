# When are road crashes in France most likely and most deadly?

Project for CERN Methods of Data Analysis by Algirdas Karnilavičius, VU FF. 

## Topics
When do road crashes in France happen, how random they are and in which conditions are they deadlier

## Data 

Data is taken from source below.

Annual Road Traffic Injury Databases - Years 2005 to 2025: https://data.europa.eu/data/datasets/53698f4ca3a729239d2036df?locale=en

French national road accident database (BAAC), Ministère de l'Intérieur, Licence Ouverte (landing page and the data itself):
https://www.data.gouv.fr/datasets/bases-de-donnees-annuelles-des-accidents-corporels-de-la-circulation-routiere-annees-de-2005-a-2025.
The data is downloaded with a script, not stored in this repository.

This project uses the years 2019–2025. The settings are in `src/config.py`, used to change which year or table you want to download the data from:
- `YEARS`: the years that are downloaded
- `TABLES`: the three files used for each year:
  - `characteristics` (caract): when and where the crash happened, lighting and weather
  - `places` (lieux): the road, including its surface
  - `road_users` (usagers): the people involved, including injury severity
- `FILES`: the download link for each year and table

## How to run

1. `pip install -r requirements.txt` installs the required libraries.
2. `python src/download.py` downloads the data into data/raw.

## Results
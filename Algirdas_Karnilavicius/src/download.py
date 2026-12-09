"""Download the crash data files chosen in config.py into data/raw."""
import os
import requests
from config import YEARS, TABLES, FILES

os.makedirs("data/raw", exist_ok=True)       # create the folder if it isn't there

for year in YEARS:                           # only the years you chose
    for table in TABLES:                     # only the tables you chose
        link = FILES[year][table]            # get the link for each data file
        path = f"data/raw/{table}_{year}.csv"   # create the path of where the data file will be placed
        if os.path.exists(path):             # if the file is already downloaded and the path is created, skip this iteration of the loop
            print("Already have", path)
            continue
        print("Downloading", path)
        answer = requests.get(link)          # fetch the data file from the internet
        answer.raise_for_status()            # stop with an error if the download failed
        with open(path, "wb") as f:          # "wb" = write the raw bytes
            # answer.content = only the data file, excluding the rest of the website response
            f.write(answer.content)          # write the file into path

print("Done")
# Is your zodiac sign really your sign?
[Watch the demo video](recording_of_the_project.mp4)

## Question
How often does the astrological sign match the constellation the Sun is actually in?

## Data
No download needed. The positions are calculated with the `astropy` library
(its built-in solar system model). The calculated daily table is saved to
`results/sun_by_day.csv`.

## How to run (Windows)
Run these in a terminal opened in this folder (requires Python 3.12 or newer):

    py -m pip install -r requirements.txt
    py chart.py
    py year.py

- `chart.py` draws a birth chart. Change `BIRTH` and `TIME_ZONE` at the top to use your own.
- `year.py` compares sign and constellation for every day of 2006 (change `YEAR` for another).

On macOS or Linux use `python3` instead of `py`.

## Results
In 2006 the sign and the constellation matched on **44 of 365 days (12.1%)**.

- The main reason is precession: the slow wobble of Earth's axis has shifted the
  constellations relative to the signs, which follow the seasons.
- Signs are equal 30° slices, but constellations differ in size: the Sun spends
  44 days in Virgo and 6 in Scorpius.
- The Sun also crosses a 13th constellation, Ophiuchus (18 days).

![Days per sign](results/days_per_sign.png)
![Birth chart](results/birth_chart.png)

## Limitations
- The table checks the Sun once a day, at 12:00 UTC.
- The chart has no rising sign (ascendant) or houses.

## AI use
The code and text were written with help from an AI assistant (Claude).

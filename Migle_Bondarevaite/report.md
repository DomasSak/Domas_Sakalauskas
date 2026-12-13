# Is your zodiac sign really your sign?

**Miglė Bondarevaitė**

## Question
A birth chart says which sign the Sun, Moon and planets were "in" when one was born. But does it match where they really were in the sky at that time?

## Method
The `astropy` library calculates the position of each body for a given moment. The astrology sign is the position along the Sun's yearly path divided into 12 equal 30° slices. The real constellation is found from the official constellation borders.

- `chart.py` does this for one birth moment and draws a chart.
- `year.py` does it for the Sun at 12:00 UTC on every day of 2006, saves a table and draws a graph.

## Results
The sign and the constellation matched on only **44 of 365 days (12.1%)**. That is wild to think.

![Days per sign](results/days_per_sign.png)

- Earth's axis slowly wobbles (precession), so the constellations have shifted relative to the signs, which follow the seasons.
- Constellations have unequal sizes: the Sun spends 44 days in Virgo but 6 in Scorpius.
- The Sun also spends 18 days in Ophiuchus, which is not one of the 12 signs.

## Good practices used
- **Tools:** free Python libraries; results saved as CSV and PNG, which many programs can open.
- **Reproducibility:** library versions are fixed, and a fresh copy in a clean environment gave the same result.
- **Automation:** one command per script rebuilds its results.
- **Data check:** the first graph showed no days for Ophiuchus because the library spells it "Ophiucus". The bars did not add up to 365, which revealed the error.

## Limitations and next steps
Only one year and one time of day were checked, and the chart has no rising sign. Comparing several years would be a natural next step.

*Code and text were written with help from an AI assistant (Claude).* :D


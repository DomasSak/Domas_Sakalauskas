# Do smaller animals see "faster"?

Smilte Tuskenaite - CERN lessons on data analysis

## Question

Do animals with bigger bodies see flicker more slowly? Critical flicker fusion frequency (CFF) is the rate at which a blinking light starts to look steady, so a higher CFF means an animal can follow faster changes. I tested whether CFF changes with body mass across 34 vertebrate species, and whether the light level changes the answer.

## Data

The data come from Table 1 of Healy, McNally, Ruxton, Cooper & Jackson (2013), Animal Behaviour 86(4):685-696. For each species it gives CFF in Hz, body mass in grams and the light level of the measurement: 19 species in bright light (H) and 15 in low light (L). The raw table is never edited; every step is done by a script.

## Method

For each light level, and for all species together, I fitted a straight line of CFF against log10(body mass) and calculated the correlation r. I used the logarithm because body masses span several orders of magnitude. The slope then reads as the change in CFF for every tenfold increase in body mass. The fit is done in Python with pandas and numpy.

## Results

In bright light, heavier animals tend to have a lower CFF, by 9.3 Hz for every tenfold increase in body mass (r = -0.55, moderate correlation). In low light there is no clear trend (+0.53 Hz per 10x body mass, r = +0.07). For all species together there is no clear trend (-3.65 Hz per 10x body mass, r = -0.18). Pooling all species hides the pattern, because the two light levels are mixed together.

| Light level | Species | Change in CFF per 10x body mass | Correlation r |
|---|---|---|---|
| All | 34 | -3.65 Hz | -0.18 |
| Bright (H) | 19 | -9.31 Hz | -0.55 |
| Low (L) | 15 | +0.53 Hz | +0.07 |

![CFF against body mass](cff_vs_mass.png)

## Limits

The groups are small, and related species share ancestry, so they are not fully independent data points. The paper also uses metabolic rate, which I did not include. The result suggests a pattern; it does not prove one.

## Reproducibility and website

One command, python scripts/run_all.py, rebuilds the fit, the plot, the website data, the vision pictures and this report from the raw table. Package versions are pinned in requirements.txt, and I tested the project in a fresh clone. The website shows all 34 animals, an interactive plot with trend lines, and a viewer that shows a meadow as eight animals might see it. The vision pictures are simple models, and the gecko and seal acuity values are stand-ins from related species. Every photo is credited in site/images/CREDITS.md.

## Use of AI assistance

I used Claude, an AI assistant, to help find the source paper, to draft the scripts and to explain the Git steps. The website and data visualization were also built with Claude's help.

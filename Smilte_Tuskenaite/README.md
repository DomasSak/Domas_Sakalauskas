# Do smaller animals see "faster"?

Flicker fusion frequency (CFF) is the flicker rate at which a blinking light starts to look steady. A higher CFF means an animal can see faster changes. This project asks whether CFF changes with body mass across 34 vertebrate species, and whether light level matters.

## Data

- `data/raw/flicker_fusion_raw.csv`: one row per species, with CFF (Hz), body mass (g), light level (H = bright, L = low), how CFF was measured, and the original source for each number.
- Source of the table: Healy, K., McNally, L., Ruxton, G. D., Cooper, N. & Jackson, A. L. (2013). Metabolic rate and body size are linked with perception of temporal information. *Animal Behaviour* 86(4), 685-696, Table 1.
- The raw file is committed and is never edited by hand.

## How to run

You need Python 3 (tested with 3.14). From this folder (`Smilte_Tuskenaite`):

```bash
pip install -r requirements.txt
python scripts/run_all.py
```

`run_all.py` runs every step in order:

1. `analyse_cff.py` fits a straight line of CFF against log10(body mass) for each light level and writes `results/fit_summary.csv`.
2. `plot_cff_vs_mass.py` draws the plot and writes `results/cff_vs_mass.png`.
3. `build_site_data.py` combines the data and species names into `site/species_data.js`, and passes the fit results on as `site/fit_data.js`, for the website.
4. `make_vision_images.py` makes the animal-view pictures used by the website's vision slider.
5. `make_report.py` writes the one-page report to `results/report.pdf` (and the same text as `results/report.md`). The numbers in it are read from `results/fit_summary.csv`, so the report always matches the results.

Each script can also be run on its own, for example `python scripts/analyse_cff.py`. Paths are relative, so it works from any computer.

### Opening the website

The website is a normal file, so you open it in a browser. You do not need to start a server.

- **Any computer:** open the folder `site`, then double-click `index.html`. Or drag `index.html` into an open browser window.
- **Windows:** in the terminal, run `start site/index.html`.
- **macOS:** in the terminal, run `open site/index.html`.
- **Linux:** in the terminal, run `xdg-open site/index.html`.

The page needs an internet connection only for the font. Everything else works offline.

To add or change an animal photo: save it as `site/images/<species_id>.jpg`, add its credit to `site/images/CREDITS.md`, then run `python scripts/shrink_images.py`. This resizes every photo in place, so copy the `site/images` folder somewhere safe first. It is not part of `run_all.py` because it only needs to run when photos change.

A 30-second screen recording of the website is in [video/website_demo.mp4](video/website_demo.mp4).

## Results

![CFF against body mass](results/cff_vs_mass.png)

Fit of CFF against log10(body mass), from `results/fit_summary.csv`:

| Light level | Species | Change in CFF per 10x body mass | Correlation r |
|---|---|---|---|
| All | 34 | -3.65 Hz | -0.18 |
| Bright (H) | 19 | -9.31 Hz | -0.55 |
| Low (L) | 15 | +0.53 Hz | +0.07 |

In bright light, heavier animals tend to have a lower CFF. In low light there is no clear trend. Pooling all animals hides the trend, because light level separates the groups.

Limits: the groups are small, species are related by evolution so they are not independent points, and metabolic rate (which the paper also uses) is not included here. This suggests a pattern. It does not prove one.

A one-page report is in [results/report.pdf](results/report.pdf).

## Use of AI assistance
I used Claude, an AI assistant, to help find the source paper, to draft the scripts and to explain the Git steps. Website and data visualization was built with Claude's and Youtube's help.

## Photo credits
All animal photos and the meadow photo are from Pexels (https://www.pexels.com) and are used under the Pexels licence. The photographer and link for every photo are listed in [site/images/CREDITS.md](site/images/CREDITS.md). Some photos are illustrative and may show a related species, not the exact one named.

The page font is Fraunces, loaded from Google Fonts (open licence). The page needs an internet connection to show it; offline it falls back to a standard serif font.

## Vision viewer

The "How do they see it?" section on the website shows a meadow photo as a
human sees it and as eight animals might see it. The animal versions are
simple models, not exact pictures. Colour comes from how many cone types
the animal has, and blur comes from its visual acuity (cycles per degree;
humans resolve about 60). The numbers are in `data/vision_parameters.csv`.
The script `scripts/make_vision_images.py` turns the meadow photo
(`site/vision/scene.jpg`) into one picture per animal. It assumes the photo
covers 10 degrees of the view. Ultraviolet (chicken, pigeon) cannot be
shown on a screen. The gecko's acuity is a stand-in value from a wall lizard, and the seal's is from a harbour seal.

Dog and cat acuity are approximate: the dog value is the middle of a published range, and the cat value is about one seventh of human acuity.

To remake the pictures:

    python scripts/make_vision_images.py

The first time it runs, the script also shrinks `scene.jpg` to 1000 pixels wide so the page loads fast. This replaces the file. To use a different meadow photo, save it as `site/vision/scene.jpg` and run the script again.

The meadow photo is from Pexels; see `site/images/CREDITS.md` for the photographer.

### Sources for the vision numbers

- Neitz J, Geist T, Jacobs GH (1989). Color vision in the dog. Visual Neuroscience 3(2):119-125.
- Daw NW, Pearlman AL (1969). Cat colour vision: one cone process or several? Journal of Physiology 201:745-764.
- Bowmaker JK, Knowles A (1977). The visual pigments and oil droplets of the chicken retina. Vision Research 17:755-764.
- Jarvis JR et al. (2009). Measuring and modelling the spatial contrast sensitivity of the chicken. Vision Research 49(11):1448-1454.
- Bowmaker JK et al. (1991). Photosensitive and photostable pigments in the retinae of Old World monkeys. Journal of Experimental Biology 156:1-19.
- Ver Hoeve JN et al. (1999). VEP and PERG acuity in anesthetized young adult rhesus monkeys. Visual Neuroscience 16(4):607-617.
- Peichl L, Behrmann G, Kröger RHH (2001). For whales and seals the ocean is not blue: a visual pigment loss in marine mammals. European Journal of Neuroscience 13(8):1520-1528.
- Hanke FD, Dehnhardt G (2009). Aerial visual acuity in harbor seals (Phoca vitulina) as a function of luminance. Journal of Comparative Physiology A 195:643-650.
- Blow NS (2004). Molecular evolution of visual pigments of the Tokay gecko and bluefin killifish. PhD dissertation, Syracuse University.
- Kawamoto A, Pérez i de Lanuza G, Vie Giner D, Brejcha J, Font E (2025). How lacertids resolve spatial details: visual acuity in the common wall lizard (Podarcis muralis). Journal of Experimental Biology. doi:10.1242/jeb.249422
- Jacobs GH, Yolton RL (1969). Dichromacy in the ground squirrel. Nature 223:414-415.
- Jacobs GH, Calderone JB, Sakai T, Lewis GP, Fisher SK (2002). An animal model for studying cone function in retinal detachment. Documenta Ophthalmologica 104(1):119-132.
- Rounsley KJ, McFadden SA (2005). Limits of visual acuity in the frontal field of the rock pigeon (Columba livia). Perception 34(8). doi:10.1068/p5205
- Caves EM, Brandley NC, Johnsen S (2018). Visual acuity and the evolution of signals. Trends in Ecology & Evolution 33(5):358-372.
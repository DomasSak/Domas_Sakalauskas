# Data files

All files here are plain CSV. Each row is one species, identified by `species_id` (the Latin name in lower case with hyphens, for example `ambystoma-tigrinum`).

## `raw/flicker_fusion_raw.csv`

The original table, copied from Healy et al. (2013), Animal Behaviour 86(4):685-696, Table 1. It has 34 rows. It is raw data, so it is never edited by hand.

| Column | Meaning |
|---|---|
| `species_id` | Unique species key, used to join all the other files |
| `latin_name` | Scientific name |
| `flicker_fusion_hz` | Critical flicker fusion frequency in Hz (higher means the animal sees faster changes) |
| `body_mass_g` | Body mass in grams |
| `light_level` | `H` = bright light, `L` = low light |
| `measurement_type` | How CFF was measured: `electroretinogram` or `behavioural` |
| `methodology` | Whether the original measurement conditions were `optimum` or `suboptimum`, as classed in the paper |
| `cff_source` | Original study the CFF value comes from |
| `mass_source` | Original study the body mass comes from |

## `species_names.csv`

Added by me so the website can show friendly names. It has 34 rows.

| Column | Meaning |
|---|---|
| `species_id` | Same key as in the raw file |
| `common_name` | English common name, for example "Tiger salamander" |

## `vision_parameters.csv`

Numbers for the website's vision viewer. It has 8 rows (dog, cat, chicken, rhesus macaque, harp seal, gecko, ground squirrel, rock pigeon). These are simplified values chosen to make a model picture, not exact measurements.

| Column | Meaning |
|---|---|
| `species_id` | Same key as in the raw file |
| `colour_model` | Number of cone types: `monochromat`, `dichromat`, `trichromat` or `tetrachromat` |
| `acuity_cpd` | Visual acuity in cycles per degree (humans are about 60) |
| `source` | Where the number comes from; full references are in the main README |

## Generated files

The files in `results/` and `site/` (such as `site/species_data.js`) are made by the scripts. Run `python scripts/run_all.py` to rebuild them. Do not edit them by hand.
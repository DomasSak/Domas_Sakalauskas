# Upsilon mass fit in PbPb collisions

This project fits the invariant mass of muon pairs recorded by LHCb in 2025 PbPb collisions. It estimates the yields of the Υ(1S), Υ(2S), and Υ(3S) states and plots the three peaks and the background.

## 1. Set up the environment

Open a terminal in the `Letizia_Puddu` folder, where this README is located. You need Conda. If you are starting from scratch, you can install it with [Miniforge](https://github.com/conda-forge/miniforge#install).

Run this command once to create `cern_env`. It installs Python, ROOT (including PyROOT and RooFit), and the Google Drive downloader.

```bash
conda env create -f environment.yml
```

If you **already have** `cern_env`, use `conda env update -n cern_env -f environment.yml` to add any missing dependencies.

If you use VS Code, open the `Letizia_Puddu` folder, run **Python: Select Interpreter** from the Command Palette, and choose `cern_env`.

## 2. Run the analysis

```bash
conda activate cern_env
python src/download_data.py
python src/fitmass.py
```

The first script downloads the data and simulation samples (about 597 MB) into `data/`. It verifies their checksums and reuses valid local copies. The fit reads the data sample. [Samples on Google Drive](https://drive.google.com/drive/folders/1K9I33wll4jbsyhfssnait1_3vphh-Wx1)

## 3. View the results

- Open `results/fitmass.pdf` to see the mass spectrum, the fitted peaks, and the residuals.
- Open `results/result.txt` for the signal yields, uncertainties, and yield ratios. With the supplied data and cuts, the Υ(1S) yield is about **420 ± 28** candidates.

## Other analyses

Run these from the same folder with `cern_env` active.

| Command | What it does |
| --- | --- |
| `python src/variables.py` | Compares the data and simulation distributions and saves a PDF for each variable. Press Enter at the end to exit. |
| `python src/fitmass_2CB.py` | Fits each peak with two Crystal Ball functions. Copy the main fit outputs first if you want to keep both versions. This script writes to the same two files. |
| `python src/ratio_plot.py` | Plots yield ratios and writes a table of systematic uncertainties using the values stored in the script. |

The `src/scan_*.py` scripts compare selection thresholds using tabulated fit results. For example, run `python src/scan_with_cut.py`. To run the C++ version of the mass fit with its own selection, use `root -l -b -q src/fitmass.C`.

**If ROOT reports that the C++ header `new` is missing**, open a fresh terminal in this folder and run `conda activate cern_env`. Check the interpreter with `python -c "import sys; print(sys.executable)"`. Its path should contain `cern_env`.


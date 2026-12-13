#!/usr/bin/env bash
# The one command: rebuilds data/processed/ and results/ from data/raw/.
# Run from the Ervinas_Trusilo folder, inside the conda environment:
#   conda activate food-claims
#   bash scripts/rebuild.sh
set -euo pipefail
cd "$(dirname "$0")/.."

python scripts/download.py   # keeps the files already in data/raw/ (the fixed snapshot)
python scripts/clean.py      # data/raw/ -> data/processed/products.csv
python scripts/analyze.py    # data/processed/ -> results/
echo "Done: see results/"

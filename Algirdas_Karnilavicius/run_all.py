"""Run the whole project with one command: python run_all.py"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent / "src"))   # lets Python find the files in src/

# importing a file runs it from top to bottom, so these lines run every step in order
import download      # data files -> data/raw
import clean_data    # one tidy table -> data/processed/crashes.csv
import timing        # when crashes happen -> results/numbers.txt + figures
import deadliness    # when crashes are deadly -> results/deadliness.txt + figures
import trend         # crashes per year -> results/trend.txt + figures

print("All done")
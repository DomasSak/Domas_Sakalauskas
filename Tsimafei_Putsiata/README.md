# Wordle Answer Research

This project compares Wordle opening guesses and a feedback-driven multi-turn guessing heuristic against a list of possible solutions.

## Word list

The source lists are `data/raw/valid_guesses.csv` and `data/raw/valid_solutions.csv`. Both contain a `word` column with five-letter words. The valid-guesses list supplies possible opening guesses; the valid-solutions list is the set of possible answers each guess is scored against. The lists are sourced from the [Wordle Valid Words dataset on Kaggle](https://www.kaggle.com/datasets/bcruise/wordle-valid-words/code). The older `data/raw/words.csv` list is no longer used.

## Setup

Requires Python 3 and pandas. From the project directory, install the dependency with:

```bash
python -m pip install -r requirements.txt
```

## Run

From the project directory, run:

```bash
python scripts/sort.py
python scripts/letter_position_statistics.py
python scripts/compare_opening_strategies.py
python scripts/create_visual_deck.py
```

The preparation script (`scripts/sort.py`) validates both source lists and creates `data/processed/valid_solutions_by_position.csv` from the possible solutions:

- `data/processed/valid_solutions_by_position.csv` contains one solution letter per column, with numeric headers `1` through `5`. For example, `break` is written as `b,r,e,a,k`.

The statistics script reads `data/processed/valid_solutions_by_position.csv`, counts each letter at each position, and writes counts and percentages to `data/processed/letter_position_statistics.csv`. It includes all letters from `a` to `z`, including letters with zero occurrences at a position.

The opening-guess analysis scores every word in `data/raw/valid_guesses.csv` against the possible solutions in `data/raw/valid_solutions.csv`. Its primary metric is **average distinct letters found per solution**: for each solution, it counts how many different letters from the guess appear anywhere in that solution, then averages that count over the solution list. Repeated copies of a guessed letter count once. The secondary context, **percentage of solutions containing at least one distinct guessed letter**, is reported alongside the primary ranking; the guesses are not separately ranked by that percentage.

For this opening ranking, guesses with the same letters in different positions are grouped into one ranked combination, since their distinct-letter score and any-letter coverage are identical. Their spelling variants are shown together; the feedback-based multi-turn simulation still uses the actual word spellings because positions affect Wordle feedback.

In addition, it simulates up to six guesses for every possible solution. After each guess, Wordle-style green/yellow/gray feedback filters the remaining solutions. The next guess is selected from the union of the valid guesses and valid solutions by maximizing average distinct-letter hits among the remaining candidates; ties are broken by any-letter coverage, preference for a remaining solution, number of unique letters, then alphabetical order. Each remaining solution is treated as equally likely. The union is necessary because the supplied valid-guesses and valid-solutions lists have no words in common.

The simulation evaluates this specific frequency heuristic, not an optimal Wordle solver. Its solve rate and average guesses are measured over the supplied answer list and a six-guess limit; they should not be generalized to other lists or strategies. Per-answer guess and feedback paths are written to `data/processed/multi_turn_simulation.csv`.

The visual-deck script combines the solution-list letter statistics, opening-guess rankings, and multi-turn simulation results into `results/letter_position_visual_deck.html`. Open the deck in a browser; use the finding buttons to jump to opening rankings, multi-turn results, or a letter position, or use keyboard arrows and scrolling to navigate. You can also print it to PDF.

## Project structure

```text
data/
├── processed/
│   ├── letter_position_statistics.csv
│   ├── multi_turn_simulation.csv
│   ├── opening_strategy_rankings.csv
│   └── valid_solutions_by_position.csv
└── raw/
    ├── valid_guesses.csv
    ├── valid_solutions.csv
    └── words.csv (legacy, unused)
results/
├── letter_position_visual_deck.html
scripts/
├── compare_opening_strategies.py
├── create_visual_deck.py
├── letter_position_statistics.py
├── sort.py
└── word_lists.py
requirements.txt
```

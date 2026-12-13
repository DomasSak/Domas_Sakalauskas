# Wordle Answer Research

This project compares deterministic Wordle guessing strategies by simulating each one against the same list of possible solutions.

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

The multi-turn analysis simulates four strategies against every possible solution, with the same six-guess limit and equal probability assigned to each solution:

1. **Letter-frequency heuristic (OATER opener):** starts with OATER, then selects guesses by expected distinct-letter frequency among the remaining candidates.
2. **Candidate-only frequency:** uses the same frequency score but restricts every guess to the remaining possible answers.
3. **CRANE opener + letter-frequency follow-ups:** starts with CRANE, then uses the same follow-up rule as the OATER heuristic.
4. **Expected-remaining candidates (OATER opener):** starts with OATER, then chooses the guess that minimizes the expected number of candidates left after Wordle feedback. For each guess, feedback partitions the candidates into groups; the expected remainder is the sum of each group size squared divided by the number of current candidates.

After each guess, duplicate-aware green/yellow/gray feedback filters the remaining solutions. The full guess pool combines the valid-guesses and valid-solutions lists, because the supplied lists have no words in common; this lets a strategy enter a possible answer once it is identified. These are deterministic heuristic comparisons, not a proof of the globally optimal strategy. Solve rate and guess counts apply only to the supplied solution list, the listed assumptions, and the six-guess limit.

`data/processed/multi_turn_simulation.csv` contains the per-answer paths for the OATER letter-frequency strategy. `data/processed/strategy_comparison.csv` contains aggregate results for all four strategies. `data/processed/strategy_comparison_paths.csv` contains per-answer paths for every strategy. The app reports solve rate and average guesses per answer. The latter includes every solution; a game that reaches the six-guess limit unsolved counts as six guesses.

The app generator combines solution-list letter statistics, opening-guess rankings, and multi-turn strategy comparisons into `results/letter_position_visual_deck.html`. Open the HTML file in a browser and scroll through the analysis. In the solution-letter section, select a position tile to open its full frequency summary and chart.

The final app section includes a centered five-letter guess rater. It scores a word by its average number of distinct letters present in a possible solution, normalized against the highest-scoring letter combination; OATER, ORATE, and ROATE each receive 100. It also reports how many solutions contain at least one of the guessed letters and gives a brief qualitative assessment. This is a relative letter-coverage score for opening guesses, not a win probability or a measure of a complete adaptive strategy. Only words in the supplied guess or solution lists can be rated.

## Project structure

```text
data/
├── processed/
│   ├── letter_position_statistics.csv
│   ├── multi_turn_simulation.csv
│   ├── opening_strategy_rankings.csv
│   ├── strategy_comparison.csv
│   ├── strategy_comparison_paths.csv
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

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / 'data/raw'
PROCESSED_DIR = ROOT / 'data/processed'
VALID_GUESSES_FILE = RAW_DIR / 'valid_guesses.csv'
VALID_SOLUTIONS_FILE = RAW_DIR / 'valid_solutions.csv'


def load_word_list(path):
    if not path.is_file():
        raise FileNotFoundError(f'Word list not found: {path}')

    frame = pd.read_csv(
        path,
        encoding='utf-8-sig',
        dtype={'word': 'string'},
        keep_default_na=False,
    )
    if 'word' not in frame.columns:
        raise ValueError(f'{path} must contain a "word" column')

    words = frame['word'].str.strip().str.lower()
    invalid = ~words.str.fullmatch(r'[a-z]{5}')
    if invalid.any():
        examples = frame.loc[invalid, 'word'].head(5).tolist()
        raise ValueError(f'{path} contains entries that are not five-letter words: {examples}')
    if words.duplicated().any():
        examples = words[words.duplicated()].head(5).tolist()
        raise ValueError(f'{path} contains duplicate words: {examples}')
    if words.empty:
        raise ValueError(f'{path} contains no words')

    return words.tolist()

import pandas as pd

from word_lists import (
    PROCESSED_DIR,
    VALID_GUESSES_FILE,
    VALID_SOLUTIONS_FILE,
    load_word_list,
)


valid_guesses = load_word_list(VALID_GUESSES_FILE)
valid_solutions = load_word_list(VALID_SOLUTIONS_FILE)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

letters_file = PROCESSED_DIR / 'valid_solutions_by_position.csv'
letters = pd.DataFrame(
    [list(word) for word in valid_solutions],
    columns=range(1, 6),
)
letters.to_csv(letters_file, index=False)

print(f'Validated {len(valid_guesses)} valid guesses and {len(valid_solutions)} valid solutions.')
print(f'Solution letter positions have been saved to {letters_file}')
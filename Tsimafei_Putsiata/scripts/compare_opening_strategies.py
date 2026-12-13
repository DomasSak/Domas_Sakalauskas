from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from word_lists import (
    PROCESSED_DIR,
    VALID_GUESSES_FILE,
    VALID_SOLUTIONS_FILE,
    load_word_list,
)

OUTPUT_FILE = PROCESSED_DIR / 'opening_strategy_rankings.csv'
SIMULATION_FILE = PROCESSED_DIR / 'multi_turn_simulation.csv'
STRATEGY_COMPARISON_FILE = PROCESSED_DIR / 'strategy_comparison.csv'
STRATEGY_PATHS_FILE = PROCESSED_DIR / 'strategy_comparison_paths.csv'
MAX_GUESSES = 6
DEFAULT_OPENING = 'oater'
FIXED_OPENING = 'crane'
STRATEGIES = (
    {
        'strategy': 'letter_frequency_oater',
        'name': 'Letter-frequency heuristic',
        'policy': 'letter_frequency',
        'opening': DEFAULT_OPENING,
    },
    {
        'strategy': 'candidate_only',
        'name': 'Candidate-only frequency',
        'policy': 'candidate_only',
        'opening': '',
    },
    {
        'strategy': 'crane_frequency',
        'name': 'CRANE + letter-frequency follow-ups',
        'policy': 'letter_frequency',
        'opening': FIXED_OPENING,
    },
    {
        'strategy': 'expected_remaining_oater',
        'name': 'Expected-remaining candidates',
        'policy': 'expected_remaining',
        'opening': DEFAULT_OPENING,
    },
)


def wordle_feedback(guess, answer):
    feedback = ['-'] * len(answer)
    remaining = Counter(answer)

    for position, letter in enumerate(guess):
        if letter == answer[position]:
            feedback[position] = 'G'
            remaining[letter] -= 1

    for position, letter in enumerate(guess):
        if feedback[position] == '-' and remaining[letter] > 0:
            feedback[position] = 'Y'
            remaining[letter] -= 1

    return ''.join(feedback)


def precompute_feedback_codes(guess_pool, answers):
    answer_letters = np.array(
        [[ord(letter) - ord('a') for letter in answer] for answer in answers],
        dtype=np.uint8,
    )
    powers = np.array([81, 27, 9, 3, 1], dtype=np.uint16)
    codes_by_guess = {}

    for guess in guess_pool:
        remaining = {
            letter: np.count_nonzero(answer_letters == ord(letter) - ord('a'), axis=1)
            .astype(np.int8)
            for letter in set(guess)
        }
        code = np.zeros(len(answers), dtype=np.uint16)
        green_by_position = []

        for position, letter in enumerate(guess):
            letter_id = ord(letter) - ord('a')
            green = answer_letters[:, position] == letter_id
            green_by_position.append(green)
            code[green] += 2 * powers[position]
            remaining[letter][green] -= 1

        for position, letter in enumerate(guess):
            yellow = ~green_by_position[position] & (remaining[letter] > 0)
            code[yellow] += powers[position]
            remaining[letter][yellow] -= 1

        codes_by_guess[guess] = code.astype(np.uint8).tobytes()

    return codes_by_guess


def simulate_games(
    guesses,
    answers,
    strategy,
    feedback_codes=None,
):
    guess_pool = sorted(set(guesses) | set(answers))
    answer_set = set(answers)
    guess_letters = {guess: frozenset(guess) for guess in guess_pool}
    answer_letters = {answer: frozenset(answer) for answer in answers}
    answer_indices = {answer: index for index, answer in enumerate(answers)}
    recommendations = {}
    guess_orders = {}
    frequency_scores = {}
    policy = strategy['policy']
    if policy == 'expected_remaining' and feedback_codes is None:
        feedback_codes = precompute_feedback_codes(guess_pool, answers)

    def choose_frequency_guess(candidates, available_guesses, used_guesses):
        letter_frequencies = Counter(
            letter
            for candidate in candidates
            for letter in answer_letters[candidate]
        )
        candidate_set = set(candidates)
        if candidates not in frequency_scores:
            grouped = defaultdict(list)
            for guess in available_guesses:
                letter_score = sum(
                    letter_frequencies[letter] for letter in guess_letters[guess]
                )
                grouped[letter_score].append(guess)
            frequency_scores[candidates] = grouped

        for letter_score in sorted(frequency_scores[candidates], reverse=True):
            eligible = [
                guess for guess in frequency_scores[candidates][letter_score]
                if guess not in used_guesses
            ]
            if not eligible:
                continue
            return min(
                eligible,
                key=lambda guess: (
                    -sum(
                        bool(guess_letters[guess] & answer_letters[candidate])
                        for candidate in candidates
                    ),
                    -(guess in candidate_set),
                    -len(guess_letters[guess]),
                    guess,
                ),
            )
        return None

    def ranked_expected_remaining(candidates):
        if candidates in guess_orders:
            return guess_orders[candidates]

        candidate_indices = np.fromiter(
            (answer_indices[candidate] for candidate in candidates),
            dtype=np.intp,
            count=len(candidates),
        )
        candidate_set = set(candidates)
        scored_guesses = []
        for guess in guess_pool:
            patterns = np.frombuffer(feedback_codes[guess], dtype=np.uint8)
            counts = np.bincount(patterns[candidate_indices], minlength=243)
            expected_remaining_numerator = int(np.dot(counts, counts))
            scored_guesses.append((
                expected_remaining_numerator,
                guess not in candidate_set,
                guess,
            ))
        scored_guesses.sort()
        guess_orders[candidates] = [row[2] for row in scored_guesses[:MAX_GUESSES + 1]]
        return guess_orders[candidates]

    def choose_guess(candidates, used_guesses):
        cache_key = (candidates, tuple(sorted(used_guesses)))
        if cache_key in recommendations:
            return recommendations[cache_key]

        if policy == 'expected_remaining':
            ranked_guesses = ranked_expected_remaining(candidates)
            guess = next(
                (guess for guess in ranked_guesses if guess not in used_guesses),
                None,
            )
        else:
            available_guesses = (
                candidates if policy == 'candidate_only' else guess_pool
            )
            guess = choose_frequency_guess(
                candidates,
                available_guesses,
                used_guesses,
            )

        if guess is None:
            raise ValueError('No unused guesses remain in the simulation guess pool')

        recommendations[cache_key] = guess
        return guess

    rows = []
    for answer in answers:
        candidates = tuple(answers)
        used_guesses = set()
        guess_sequence = []
        feedback_sequence = []

        for _ in range(MAX_GUESSES):
            if not guess_sequence and strategy['opening']:
                guess = strategy['opening']
            elif len(candidates) == 1:
                guess = candidates[0]
            else:
                guess = choose_guess(candidates, frozenset(used_guesses))

            guess_sequence.append(guess)
            used_guesses.add(guess)
            feedback = wordle_feedback(guess, answer)
            feedback_sequence.append(feedback)
            if guess == answer:
                break

            candidates = tuple(
                candidate for candidate in candidates
                if wordle_feedback(guess, candidate) == feedback
            )
            if not candidates:
                raise ValueError(
                    f'Feedback from guess {guess!r} removed the actual answer {answer!r}'
                )

        solved = guess_sequence[-1] == answer
        rows.append({
            'answer': answer,
            'strategy': strategy['strategy'],
            'solved': solved,
            'guesses_used': len(guess_sequence),
            'guesses_to_solve': len(guess_sequence) if solved else '',
            'guess_sequence': ' > '.join(guess_sequence),
            'feedback_sequence': ' > '.join(feedback_sequence),
        })

    return rows


def summarize_strategies(simulation_rows):
    summaries = []
    for strategy in STRATEGIES:
        rows = [row for row in simulation_rows if row['strategy'] == strategy['strategy']]
        if not rows:
            raise ValueError(f'No simulation results for {strategy["strategy"]}')

        solved_rows = [row for row in rows if row['solved']]
        solved_guesses = [row['guesses_to_solve'] for row in solved_rows]
        summaries.append({
            'strategy': strategy['strategy'],
            'name': strategy['name'],
            'opening_guess': rows[0]['guess_sequence'].split(' > ')[0],
            'answer_count': len(rows),
            'solved_count': len(solved_rows),
            'solve_rate_pct': len(solved_rows) / len(rows) * 100,
            'average_guesses_solved': (
                sum(solved_guesses) / len(solved_guesses) if solved_guesses else ''
            ),
            'average_guesses_all_games': sum(
                row['guesses_used'] for row in rows
            ) / len(rows),
            **{
                f'solved_in_{turn}': sum(
                    row['guesses_to_solve'] == turn for row in solved_rows
                )
                for turn in range(1, MAX_GUESSES + 1)
            },
        })
    return summaries


def main():
    guesses = load_word_list(VALID_GUESSES_FILE)
    answers = load_word_list(VALID_SOLUTIONS_FILE)

    answer_letter_sets = [set(word) for word in answers]
    answer_count = len(answers)
    positional_counts = [Counter(word[position] for word in answers) for position in range(5)]
    independent_best_letters = [
        min(counts, key=lambda letter: (-counts[letter], letter))
        for counts in positional_counts
    ]
    independent_best_word = ''.join(independent_best_letters)
    independent_best_score = sum(
        counts[letter] / answer_count
        for counts, letter in zip(positional_counts, independent_best_letters)
    )

    rows = []
    for guess in guesses:
        guess_letters = set(guess)
        covered_answers = sum(bool(guess_letters & letters) for letters in answer_letter_sets)
        expected_distinct_hits = sum(
            len(guess_letters & letters) for letters in answer_letter_sets
        ) / answer_count
        expected_position_matches = sum(
            guess[position] == answer[position]
            for answer in answers
            for position in range(5)
        ) / answer_count
        rows.append({
            'guess': guess,
            'unique_letters': len(guess_letters),
            'answers_covered': covered_answers,
            'answer_coverage_pct': covered_answers / answer_count * 100,
            'expected_distinct_letter_hits': expected_distinct_hits,
            'expected_position_matches': expected_position_matches,
        })

    rankings = pd.DataFrame(rows)
    coverage_order = rankings.sort_values(
        ['expected_distinct_letter_hits', 'answer_coverage_pct', 'unique_letters', 'guess'],
        ascending=[False, False, False, True],
    )
    position_order = rankings.sort_values(
        ['expected_position_matches', 'expected_distinct_letter_hits', 'guess'],
        ascending=[False, False, True],
    )
    coverage_order['coverage_rank'] = range(1, len(coverage_order) + 1)
    position_order['position_rank'] = range(1, len(position_order) + 1)
    rankings = coverage_order.merge(
        position_order[['guess', 'position_rank']],
        on='guess',
        validate='one_to_one',
    )
    rankings.to_csv(OUTPUT_FILE, index=False, float_format='%.4f')
    if FIXED_OPENING not in set(guesses) | set(answers):
        raise ValueError(f'Fixed opening {FIXED_OPENING.upper()} is not in the guess pool')
    if DEFAULT_OPENING not in set(guesses) | set(answers):
        raise ValueError(f'Default opening {DEFAULT_OPENING.upper()} is not in the guess pool')

    feedback_codes = precompute_feedback_codes(
        sorted(set(guesses) | set(answers)),
        answers,
    )
    strategy_paths = []
    strategy_results = {}
    for strategy in STRATEGIES:
        print(f'Simulating {strategy["name"]}...', flush=True)
        paths = simulate_games(
            guesses,
            answers,
            strategy,
            feedback_codes=feedback_codes,
        )
        strategy_paths.extend(paths)
        strategy_results[strategy['strategy']] = paths

    simulation = strategy_results['letter_frequency_oater']
    legacy_columns = [
        'answer',
        'solved',
        'guesses_used',
        'guesses_to_solve',
        'guess_sequence',
        'feedback_sequence',
    ]
    pd.DataFrame(simulation)[legacy_columns].to_csv(SIMULATION_FILE, index=False)
    pd.DataFrame(strategy_paths).to_csv(STRATEGY_PATHS_FILE, index=False)
    summaries = summarize_strategies(strategy_paths)
    pd.DataFrame(summaries).to_csv(
        STRATEGY_COMPARISON_FILE,
        index=False,
        float_format='%.4f',
    )

    coverage_order = coverage_order.copy()
    coverage_order['letter_set'] = coverage_order['guess'].map(lambda word: ''.join(sorted(word)))
    grouped_coverage = (
        coverage_order.groupby('letter_set', as_index=False)
        .agg(
            guesses=('guess', lambda words: ' / '.join(word.upper() for word in sorted(words))),
            unique_letters=('unique_letters', 'first'),
            answers_covered=('answers_covered', 'first'),
            answer_coverage_pct=('answer_coverage_pct', 'first'),
            expected_distinct_letter_hits=('expected_distinct_letter_hits', 'first'),
        )
        .sort_values(
            ['expected_distinct_letter_hits', 'answer_coverage_pct', 'unique_letters', 'letter_set'],
            ascending=[False, False, False, True],
        )
        .reset_index(drop=True)
    )
    grouped_coverage['rank'] = range(1, len(grouped_coverage) + 1)

    best_coverage_group = grouped_coverage.iloc[0]
    best_coverage_score = best_coverage_group['expected_distinct_letter_hits']
    best_position = position_order.iloc[0]
    print(
        f'Evaluated {len(guesses)} valid opening guesses against '
        f'{answer_count} possible solutions.'
    )
    print('\nTop 5 letter combinations by average distinct letters found per solution:')
    print(grouped_coverage.head(5)[[
        'rank', 'guesses', 'unique_letters', 'answers_covered', 'expected_distinct_letter_hits',
    ]].to_string(index=False, formatters={
        'expected_distinct_letter_hits': '{:.3f}'.format,
    }))
    print('\nTop 10 by average exact-position matches per solution:')
    print(position_order.head(10)[[
        'guess', 'expected_position_matches',
    ]].to_string(index=False, formatters={
        'expected_position_matches': '{:.3f}'.format,
    }))
    print(
        f'\nIndependent position-wise best: {independent_best_word} '
        f'({independent_best_score:.3f} expected position matches).'
    )
    print(
        f'Best valid guess for position matches: {best_position["guess"]} '
        f'({best_position["expected_position_matches"]:.3f}).'
    )
    print(
        f'Top letter combination by the distinct-letter metric: '
        f'{best_coverage_group["guesses"]} '
        f'({best_coverage_score:.3f} distinct letters found per solution).'
    )
    print(
        f'Secondary any-match percentage: {best_coverage_group["answer_coverage_pct"]:.1f}% '
        'of solutions contain at least one guessed letter.'
    )
    print(f'\nFull rankings saved to {OUTPUT_FILE}')
    print(f'\nStrategy comparison across {answer_count} possible solutions:')
    print(pd.DataFrame(summaries)[[
        'name',
        'opening_guess',
        'solved_count',
        'solve_rate_pct',
        'average_guesses_solved',
        'average_guesses_all_games',
    ]].to_string(index=False, formatters={
        'solve_rate_pct': '{:.1f}%'.format,
        'average_guesses_solved': lambda value: f'{float(value):.2f}',
        'average_guesses_all_games': '{:.2f}'.format,
    }))
    print(f'\nPrimary paths saved to {SIMULATION_FILE}')
    print(f'All strategy paths saved to {STRATEGY_PATHS_FILE}')
    print(f'Aggregate strategy comparison saved to {STRATEGY_COMPARISON_FILE}')


if __name__ == '__main__':
    main()

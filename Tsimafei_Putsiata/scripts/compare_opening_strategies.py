from collections import Counter

import pandas as pd

from word_lists import (
    PROCESSED_DIR,
    VALID_GUESSES_FILE,
    VALID_SOLUTIONS_FILE,
    load_word_list,
)

OUTPUT_FILE = PROCESSED_DIR / 'opening_strategy_rankings.csv'
SIMULATION_FILE = PROCESSED_DIR / 'multi_turn_simulation.csv'
MAX_GUESSES = 6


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


def simulate_games(guesses, answers):
    guess_pool = sorted(set(guesses) | set(answers))
    guess_letters = {guess: frozenset(guess) for guess in guess_pool}
    answer_letters = {answer: frozenset(answer) for answer in answers}
    recommendations = {}

    def choose_guess(candidates, used_guesses):
        cache_key = (candidates, tuple(sorted(used_guesses)))
        if cache_key in recommendations:
            return recommendations[cache_key]

        letter_frequencies = Counter(
            letter
            for candidate in candidates
            for letter in answer_letters[candidate]
        )
        best_letter_score = -1
        top_letter_guesses = []
        for guess in guess_pool:
            if guess in used_guesses:
                continue
            letter_score = sum(
                letter_frequencies[letter] for letter in guess_letters[guess]
            )
            if letter_score > best_letter_score:
                best_letter_score = letter_score
                top_letter_guesses = [guess]
            elif letter_score == best_letter_score:
                top_letter_guesses.append(guess)

        if not top_letter_guesses:
            raise ValueError('No unused guesses remain in the simulation guess pool')

        candidate_set = set(candidates)
        best_guess = None
        best_tie_break = None
        for guess in top_letter_guesses:
            letters = guess_letters[guess]
            coverage = sum(
                bool(letters & answer_letters[candidate])
                for candidate in candidates
            )
            tie_break = (
                coverage,
                int(guess in candidate_set),
                len(letters),
            )
            if best_tie_break is None or tie_break > best_tie_break:
                best_guess = guess
                best_tie_break = tie_break

        recommendations[cache_key] = best_guess
        return best_guess

    rows = []
    for answer in answers:
        candidates = tuple(answers)
        used_guesses = set()
        guess_sequence = []
        feedback_sequence = []

        for _ in range(MAX_GUESSES):
            if len(candidates) == 1:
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
            'solved': solved,
            'guesses_used': len(guess_sequence),
            'guesses_to_solve': len(guess_sequence) if solved else '',
            'guess_sequence': ' > '.join(guess_sequence),
            'feedback_sequence': ' > '.join(feedback_sequence),
        })

    pd.DataFrame(rows).to_csv(SIMULATION_FILE, index=False)
    return rows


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
    simulation = simulate_games(guesses, answers)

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
    solved_games = [row for row in simulation if row['solved']]
    solve_rate = len(solved_games) / len(simulation) * 100
    print(
        f'\nAdaptive six-guess simulation: solved {len(solved_games)} of {len(simulation)} '
        f'possible solutions ({solve_rate:.1f}%).'
    )
    if solved_games:
        average_guesses = sum(row['guesses_to_solve'] for row in solved_games) / len(solved_games)
        print(f'Average guesses among solved games: {average_guesses:.2f}.')
    print(f'Per-answer simulation paths saved to {SIMULATION_FILE}')


if __name__ == '__main__':
    main()

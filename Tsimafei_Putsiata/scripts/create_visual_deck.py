import csv
import html
import json
from collections import Counter, defaultdict

from word_lists import ROOT, VALID_GUESSES_FILE, VALID_SOLUTIONS_FILE, load_word_list


RESULTS_DIR = ROOT / 'results'
STATS_FILE = ROOT / 'data/processed/letter_position_statistics.csv'
RANKINGS_FILE = ROOT / 'data/processed/opening_strategy_rankings.csv'
SIMULATION_FILE = ROOT / 'data/processed/multi_turn_simulation.csv'
STRATEGY_COMPARISON_FILE = ROOT / 'data/processed/strategy_comparison.csv'
OUTPUT_FILE = RESULTS_DIR / 'letter_position_visual_deck.html'
ALPHABET = set('abcdefghijklmnopqrstuvwxyz')
MAX_SIMULATION_GUESSES = 6
TOP_OPENING_GUESSES = 5
TOP_POSITION_LETTERS = 5


def load_statistics():
    statistics = defaultdict(list)
    with STATS_FILE.open(newline='', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        expected_columns = {'position', 'letter', 'count'}
        if reader.fieldnames is None or not expected_columns.issubset(reader.fieldnames):
            raise ValueError(f'{STATS_FILE} must include position, letter, and count columns')

        for row in reader:
            position = int(row['position'])
            letter = row['letter']
            count = int(row['count'])
            if letter not in ALPHABET or count < 0:
                raise ValueError(f'Invalid statistics row: {row}')
            statistics[position].append({'letter': letter, 'count': count})

    if set(statistics) != set(range(1, 6)):
        raise ValueError('Statistics must include positions 1 through 5')

    totals = set()
    for position, rows in statistics.items():
        if len(rows) != len(ALPHABET) or {row['letter'] for row in rows} != ALPHABET:
            raise ValueError(f'Position {position} must include each letter a-z exactly once')
        totals.add(sum(row['count'] for row in rows))

    if len(totals) != 1 or 0 in totals:
        raise ValueError('Each position must have the same non-zero word count')

    total_words = totals.pop()
    for rows in statistics.values():
        rows.sort(key=lambda row: (-row['count'], row['letter']))
        for row in rows:
            row['percentage'] = row['count'] / total_words * 100

    return statistics, total_words


def load_strategy_rankings(valid_guesses):
    with RANKINGS_FILE.open(newline='', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        expected_columns = {
            'guess',
            'answers_covered',
            'answer_coverage_pct',
            'expected_distinct_letter_hits',
            'coverage_rank',
        }
        if reader.fieldnames is None or not expected_columns.issubset(reader.fieldnames):
            raise ValueError(f'{RANKINGS_FILE} is missing required ranking columns')

        rankings = list(reader)

    if len(rankings) != len(valid_guesses):
        raise ValueError(
            f'{RANKINGS_FILE} contains {len(rankings)} guesses, but the valid guess list '
            f'contains {len(valid_guesses)} words. Run scripts/compare_opening_strategies.py again.'
        )
    if len({row['guess'] for row in rankings}) != len(rankings):
        raise ValueError(f'{RANKINGS_FILE} contains duplicate guesses')
    if {row['guess'] for row in rankings} != set(valid_guesses):
        raise ValueError(
            f'{RANKINGS_FILE} does not match {VALID_GUESSES_FILE}. '
            'Run scripts/compare_opening_strategies.py again.'
        )

    for row in rankings:
        row['coverage_rank'] = int(row['coverage_rank'])
        row['answers_covered'] = int(row['answers_covered'])
        row['answer_coverage_pct'] = float(row['answer_coverage_pct'])
        row['expected_distinct_letter_hits'] = float(row['expected_distinct_letter_hits'])

    return rankings


def load_simulation(answers, guesses):
    with SIMULATION_FILE.open(newline='', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        expected_columns = {
            'answer',
            'solved',
            'guesses_used',
            'guesses_to_solve',
            'guess_sequence',
            'feedback_sequence',
        }
        if reader.fieldnames is None or not expected_columns.issubset(reader.fieldnames):
            raise ValueError(f'{SIMULATION_FILE} is missing required simulation columns')
        simulation = list(reader)

    answer_set = set(answers)
    if {row['answer'] for row in simulation} != answer_set:
        raise ValueError(
            f'{SIMULATION_FILE} does not contain exactly one row for each valid solution. '
            'Run scripts/compare_opening_strategies.py again.'
        )
    if len(simulation) != len(answer_set):
        raise ValueError(f'{SIMULATION_FILE} contains duplicate solution rows')

    guess_pool = set(guesses) | answer_set
    opening_guesses = {
        row['guess_sequence'].split(' > ')[0]
        for row in simulation
        if row['guess_sequence']
    }
    if len(opening_guesses) != 1:
        raise ValueError(f'{SIMULATION_FILE} must use one consistent opening guess')

    for row in simulation:
        if row['solved'].lower() not in {'true', 'false'}:
            raise ValueError(f'Invalid solved status for {row["answer"]}')
        row['solved'] = row['solved'].lower() == 'true'
        row['guesses_used'] = int(row['guesses_used'])
        row['guesses_to_solve'] = (
            int(row['guesses_to_solve']) if row['guesses_to_solve'] else None
        )
        guess_sequence = row['guess_sequence'].split(' > ')
        feedback_sequence = row['feedback_sequence'].split(' > ')
        if (
            len(guess_sequence) != row['guesses_used']
            or len(feedback_sequence) != row['guesses_used']
        ):
            raise ValueError(f'Invalid guess or feedback sequence for {row["answer"]}')
        if not 1 <= row['guesses_used'] <= MAX_SIMULATION_GUESSES:
            raise ValueError(f'Invalid guess count for {row["answer"]}')
        if len(set(guess_sequence)) != len(guess_sequence):
            raise ValueError(f'Repeated guess in simulation path for {row["answer"]}')
        if any(guess not in guess_pool for guess in guess_sequence):
            raise ValueError(f'Invalid guess in simulation path for {row["answer"]}')
        if any(
            len(pattern) != 5 or set(pattern) - {'G', 'Y', '-'}
            for pattern in feedback_sequence
        ):
            raise ValueError(f'Invalid feedback pattern in simulation path for {row["answer"]}')
        if row['solved'] != (guess_sequence[-1] == row['answer']):
            raise ValueError(f'Solved status does not match simulation path for {row["answer"]}')
        if row['solved'] != (row['guesses_to_solve'] == row['guesses_used']):
            raise ValueError(f'Guess count does not match solved status for {row["answer"]}')
    return simulation


def load_strategy_comparison(answer_count):
    with STRATEGY_COMPARISON_FILE.open(newline='', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        expected_columns = {
            'strategy',
            'name',
            'opening_guess',
            'answer_count',
            'solved_count',
            'solve_rate_pct',
            'average_guesses_all_games',
        }
        if reader.fieldnames is None or not expected_columns.issubset(reader.fieldnames):
            raise ValueError(
                f'{STRATEGY_COMPARISON_FILE} is missing required comparison columns'
            )
        comparison = list(reader)

    expected_strategies = {
        'letter_frequency_oater',
        'candidate_only',
        'crane_frequency',
        'expected_remaining_oater',
    }
    if {row['strategy'] for row in comparison} != expected_strategies:
        raise ValueError(
            f'{STRATEGY_COMPARISON_FILE} must include exactly one row for each strategy. '
            'Run scripts/compare_opening_strategies.py again.'
        )
    if len(comparison) != len(expected_strategies):
        raise ValueError(f'{STRATEGY_COMPARISON_FILE} contains duplicate strategy rows')

    for row in comparison:
        row['answer_count'] = int(row['answer_count'])
        row['solved_count'] = int(row['solved_count'])
        row['solve_rate_pct'] = float(row['solve_rate_pct'])
        row['average_guesses_all_games'] = float(row['average_guesses_all_games'])
        if row['answer_count'] != answer_count:
            raise ValueError(
                f'{STRATEGY_COMPARISON_FILE} has results for {row["answer_count"]} answers, '
                f'but the current solution list contains {answer_count}. '
                'Run scripts/compare_opening_strategies.py again.'
            )
        if not 0 <= row['solved_count'] <= answer_count:
            raise ValueError(f'Invalid solved count for {row["strategy"]}')

    return comparison


def group_anagram_guesses(rankings):
    groups = {}
    for row in rankings:
        letter_key = ''.join(sorted(row['guess']))
        group = groups.setdefault(letter_key, {
            'letter_key': letter_key,
            'guesses': [],
            'expected_distinct_letter_hits': row['expected_distinct_letter_hits'],
            'answer_coverage_pct': row['answer_coverage_pct'],
            'unique_letters': len(set(row['guess'])),
        })
        if (
            group['expected_distinct_letter_hits'] != row['expected_distinct_letter_hits']
            or group['answer_coverage_pct'] != row['answer_coverage_pct']
        ):
            raise ValueError(f'Anagram guesses have inconsistent scores: {letter_key}')
        group['guesses'].append(row['guess'])

    ordered_groups = sorted(
        groups.values(),
        key=lambda group: (
            -group['expected_distinct_letter_hits'],
            -group['answer_coverage_pct'],
            -group['unique_letters'],
            group['letter_key'],
        ),
    )
    for rank, group in enumerate(ordered_groups, start=1):
        group['rank'] = rank
        group['guesses'].sort()
    return ordered_groups


def render_ranking_table(title, subtitle, rows, score_key, score_label):
    table_rows = []
    for row in rows[:TOP_OPENING_GUESSES]:
        score = row[score_key]
        guess_variants = ' / '.join(guess.upper() for guess in row['guesses'])
        table_rows.append(
            '<tr>'
            f'<td class="strategy-rank">{row["rank"]}</td>'
            f'<th scope="row" class="strategy-word">{html.escape(guess_variants)}</th>'
            f'<td><span class="strategy-score">{score:.3f}</span>'
            f'<span class="strategy-extra">{score_label}</span>'
            f'<span class="strategy-extra">{row["answer_coverage_pct"]:.1f}% of solutions contain '
            'at least one guessed letter</span></td>'
            '</tr>'
        )
    return (
        '<article class="strategy-panel">'
        f'<h3>{title}</h3><p class="strategy-subtitle">{subtitle}</p>'
        '<table><thead><tr><th scope="col">RANK</th><th scope="col">SAME-LETTER GUESSES</th>'
        '<th scope="col">SCORE</th></tr></thead>'
        f'<tbody>{"".join(table_rows)}</tbody></table></article>'
    )


def render_strategy_comparison_table(comparison):
    rows = ''.join(
        '<tr>'
        f'<th scope="row">{html.escape(row["name"])}</th>'
        f'<td>{html.escape(row["opening_guess"].upper())}</td>'
        f'<td><strong>{row["solve_rate_pct"]:.1f}%</strong>'
        f'<span class="strategy-extra">{row["solved_count"]:,} / {row["answer_count"]:,}</span></td>'
        f'<td>{row["average_guesses_all_games"]:.2f}</td>'
        '</tr>'
        for row in comparison
    )
    return (
        '<div class="comparison-table-wrap"><table class="comparison-table">'
        '<caption>All strategies tested against the same possible solutions, with the same six-guess limit.</caption>'
        '<thead><tr><th scope="col">STRATEGY</th><th scope="col">FIRST GUESS</th>'
        '<th scope="col">SOLVED WITHIN 6</th><th scope="col">AVG. GUESSES PER ANSWER</th></tr></thead>'
        f'<tbody>{rows}</tbody></table></div>'
    )


def render_guess_rater():
    tiles = ''.join(
        f'<input class="guess-rater-tile" type="text" maxlength="1" '
        f'aria-label="Letter {position}" autocomplete="off" autocapitalize="characters" '
        f'spellcheck="false" inputmode="text">'
        for position in range(1, 6)
    )
    return (
        '<div class="guess-rater" aria-labelledby="guess-rater-heading">'
        '<p class="eyebrow">TRY YOUR OWN WORD</p>'
        '<h2 id="guess-rater-heading">How strong is your opener?</h2>'
        '<p class="guess-rater-intro">Enter a five-letter word to rate its distinct-letter coverage '
        'against the possible solutions.</p>'
        '<form id="guess-rater-form" class="guess-rater-form" novalidate>'
        f'<div class="guess-rater-tiles" aria-label="Five-letter guess">{tiles}</div>'
        '<button class="guess-rater-submit" type="submit">Rate guess</button>'
        '</form>'
        '<div id="guess-rater-result" class="guess-rater-result" role="status" '
        'aria-live="polite" aria-atomic="true" hidden></div>'
        '<p class="guess-rater-note">The score compares average distinct letters found per solution '
        'with the top score. OATER, ORATE, and ROATE score 100. It measures opener coverage, '
        'not your chance of winning or the strength of a complete strategy.</p>'
        '</div>'
    )


def render_strategy_slide(statistics, rankings, total_words):
    coverage_order = group_anagram_guesses(rankings)
    best_coverage_score = coverage_order[0]['expected_distinct_letter_hits']
    best_group = coverage_order[0]
    best_guess_names = ' / '.join(guess.upper() for guess in best_group['guesses'])
    best_guess_coverage = best_group['answer_coverage_pct']
    return (
        '<section class="slide strategy-slide"><div class="slide-content">'
        '<p class="eyebrow">SUPPORTING ANALYSIS · FIRST GUESS</p>'
        '<h2>A strong opener is only one part of a strategy</h2>'
        f'<p class="slide-intro">We compare {len(rankings):,} valid guesses against {total_words:,} possible solutions '
        'using a letter-discovery score. This helps describe the first guess, but does not measure how well a '
        'complete strategy solves Wordle.</p>'
        '<div class="strategy-highlights">'
        f'<div><span>TOP OPENING LETTER COMBINATION</span><strong>{html.escape(best_guess_names)}</strong>'
        f'<p>{best_coverage_score:.3f} distinct letters found per solution</p></div>'
        f'<div><span>SECONDARY CONTEXT · SAME COMBINATION</span><strong>{best_guess_coverage:.1f}%</strong>'
        '<p>of solutions contain at least one distinct guessed letter. This percentage is shown as context, '
        'not used as a separate ranking.</p></div>'
        '</div>'
        '<p class="metric-note"><strong>How to read this:</strong> for each solution, count how many different '
        'letters from the guess appear anywhere in it, then average that count across the solution list. '
        'Repeated copies of a letter count once.</p>'
        + '<div class="strategy-tables">'
        + render_ranking_table(
            f'Top {TOP_OPENING_GUESSES} opening combinations by distinct letters found',
            'Guesses made from the same letters share one rank because their distinct-letter scores are identical.',
            coverage_order,
            'expected_distinct_letter_hits',
            'AVG. LETTERS / SOLUTION',
        )
        + '</div>'
        '<p class="strategy-caveat"><strong>How this fits:</strong> this is a one-guess comparison, not a ranking '
        'of complete strategies. The adaptive simulation starts with OATER and evaluates how the heuristic uses '
        'feedback to choose later guesses.</p>'
        '</div></section>'
    )


def render_simulation_slide(simulation, answer_count, comparison):
    solved_games = [row for row in simulation if row['solved']]
    opening_guess = simulation[0]['guess_sequence'].split(' > ')[0].upper()
    solved_rate = len(solved_games) / len(simulation) * 100
    average_guesses_all_games = sum(row['guesses_used'] for row in simulation) / len(simulation)
    turn_counts = Counter(row['guesses_to_solve'] for row in solved_games)
    bars = ''.join(
        '<div class="turn-row">'
        f'<span>{turn} { "guess" if turn == 1 else "guesses"}</span>'
        f'<span class="turn-track"><span style="width: '
        f'{turn_counts[turn] / max(turn_counts.values(), default=1) * 100:.1f}%"></span></span>'
        f'<strong>{turn_counts[turn]:,}</strong></div>'
        for turn in range(1, MAX_SIMULATION_GUESSES + 1)
    )
    sample = next(
        (row for row in simulation if row['answer'] == 'crane' and row['solved']),
        next((row for row in simulation if row['solved'] and row['guesses_used'] <= 3), None),
    )
    example = ''
    if sample:
        guesses = sample['guess_sequence'].split(' > ')
        feedback = sample['feedback_sequence'].split(' > ')
        path = ' → '.join(
            f'{html.escape(guess.upper())} <span class="feedback-pattern">[{pattern}]</span>'
            for guess, pattern in zip(guesses, feedback)
        )
        example = (
            '<p class="simulation-example"><strong>Example path:</strong> '
            f'{html.escape(sample["answer"].upper())} · {path}</p>'
            '<p class="feedback-key">Feedback key: G = correct letter and position; '
            'Y = letter is in the answer, different position; - = letter not present.</p>'
        )

    return (
        '<section class="slide simulation-slide"><div class="slide-content">'
        '<p class="eyebrow">THE STRATEGY · ADAPTIVE MULTI-TURN TEST</p>'
        '<h2>Use each clue to choose what to try next</h2>'
        f'<p class="slide-intro">Starting with {opening_guess}, we test the same feedback-driven strategy against '
        f'each of {answer_count:,} possible solutions, allowing up to {MAX_SIMULATION_GUESSES} guesses per game.</p>'
        '<div class="strategy-highlights">'
        f'<div><span>OATER BASELINE · SOLVED WITHIN {MAX_SIMULATION_GUESSES}</span>'
        f'<strong>{solved_rate:.1f}%</strong>'
        f'<p>{len(solved_games):,} of {len(simulation):,} possible solutions</p></div>'
        f'<div><span>OATER BASELINE · AVG. GUESSES PER ANSWER</span>'
        f'<strong>{average_guesses_all_games:.2f}</strong>'
        '<p>All possible solutions are included; games that reach the six-guess limit count as six.</p></div>'
        '</div>'
        '<div class="simulation-chart"><h3>Guesses used to solve</h3>'
        f'{bars}</div>'
        '<h3 class="comparison-heading">How do the strategies compare?</h3>'
        + render_strategy_comparison_table(comparison)
        + '<p class="strategy-caveat comparison-note"><strong>Comparison rules:</strong> average guesses per answer '
        'includes every test, with each unsolved game counted as six guesses. Candidate-only chooses from the '
        'remaining possible answers; CRANE uses the '
        'letter-frequency follow-up rule; expected-remaining selects guesses that minimize the average number of '
        'candidates left after feedback. OATER is held fixed to compare the two adaptive policies.</p>'
        '<p class="metric-note"><strong>How the strategy works:</strong> after a guess, use the green, yellow, and '
        'gray feedback to remove solutions that do not fit. Then choose a word expected to reveal many distinct '
        'letters among the remaining candidates. Ties favor broader candidate coverage, then remaining solution '
        'words, then more unique letters; alphabetical order breaks any remaining tie. Each remaining solution is '
        'treated as equally likely.</p>'
        + example
        + '<p class="strategy-caveat"><strong>Interpretation:</strong> this evaluates one frequency-based heuristic; '
        'it does not establish the best possible strategy or compare every alternative. The guess pool combines '
        '<code>valid_guesses.csv</code> and '
        '<code>valid_solutions.csv</code>, because the supplied lists have no words in common; this lets the solver '
        'eventually enter a possible answer.</p>'
        '</div></section>'
    )


def render_top_five_cards(rows):
    cards = []
    for rank, row in enumerate(rows[:5], start=1):
        cards.append(
            f'<div class="top-card podium-place podium-rank-{rank}" role="listitem">'
            f'<span class="rank">#{rank}</span>'
            '<span class="letter-pedestal">'
            f'<span class="top-letter">{html.escape(row["letter"].upper())}</span>'
            '<span class="pedestal-base" aria-hidden="true"></span>'
            '</span>'
            f'<span class="top-value">{row["count"]:,} solutions</span>'
            f'<span class="top-percent">{row["percentage"]:.1f}%</span>'
            f'</div>'
        )
    return ''.join(cards)


def render_position_dialog(position, rows, total_words):
    top_letter = rows[0]
    return (
        f'<dialog class="position-dialog" id="position-dialog-{position}" '
        f'aria-labelledby="position-dialog-title-{position}">'
        '<div class="dialog-content">'
        '<form method="dialog" class="dialog-close-form">'
        '<button type="submit" class="dialog-close" aria-label="Close statistics">×</button>'
        '</form>'
        f'<p class="eyebrow">SOLUTION LIST · POSITION {position} OF 5</p>'
        f'<h2 id="position-dialog-title-{position}">Letter {position}</h2>'
        f'<p class="slide-intro">In the possible-solution list, the most common letter at this position is '
        f'<strong>{html.escape(top_letter["letter"].upper())}</strong>, appearing in '
        f'{top_letter["count"]} of {total_words} possible solutions '
        f'({top_letter["percentage"]:.1f}%).</p>'
        f'<h3 class="podium-heading">Top {TOP_POSITION_LETTERS} letters by frequency</h3>'
        f'<div class="top-five podium" role="list" aria-label="Top five letters by frequency">'
        f'{render_top_five_cards(rows)}</div>'
        '</div></dialog>'
    )


def render_letter_overview_slide(overview, dialogs):
    return (
        '<section class="slide overview-slide"><div class="slide-content overview-content">'
        '<p class="eyebrow">SUPPORTING EVIDENCE · SOLUTION LETTERS</p>'
        '<h2>What letter patterns does the strategy work with?</h2>'
        '<p class="slide-intro">These frequencies describe the possible-solution list, not strategy performance. '
        'Select a position tile to open its full frequency summary and chart.</p>'
        f'<div class="overview">{overview}</div>'
        f'{"".join(dialogs)}'
        '</div></section>'
    )


def render_guess_rater_slide():
    return (
        '<section class="slide guess-rater-slide">'
        '<div class="guess-rater-content">'
        '<p class="eyebrow">WORDLE · OPENER LAB</p>'
        + render_guess_rater()
        + '</div></section>'
    )


def render_deck(statistics, rankings, simulation, comparison, valid_words, solutions, total_words):
    solved_games = [row for row in simulation if row['solved']]
    solved_rate = len(solved_games) / len(simulation) * 100
    average_guesses_all_games = sum(row['guesses_used'] for row in simulation) / len(simulation)
    overview = ''.join(
        f'<div class="overview-item">'
        f'<button type="button" class="overview-trigger" aria-haspopup="dialog" '
        f'aria-controls="position-dialog-{position}" '
        f'aria-label="Position {position}: {rows[0]["letter"].upper()} is most common, '
        f'{rows[0]["percentage"]:.1f} percent of solutions. Select to view all position statistics.">'
        f'<span class="overview-position">POSITION {position}</span>'
        f'<strong class="overview-letter">{html.escape(rows[0]["letter"].upper())}</strong>'
        f'<span class="overview-frequency">{rows[0]["percentage"]:.1f}% of solutions</span>'
        f'</button></div>'
        for position, rows in sorted(statistics.items())
    )
    position_dialogs = [
        render_position_dialog(position, rows, total_words)
        for position, rows in sorted(statistics.items())
    ]
    valid_words_json = json.dumps(sorted(valid_words))
    solutions_json = json.dumps(solutions)
    best_letter_score = max(row['expected_distinct_letter_hits'] for row in rankings)
    slides = [
        '<section class="slide cover-slide"><div class="cover-content">'
        '<p class="eyebrow">WORDLE · STRATEGY ANALYSIS</p>'
        '<h1>Can each clue<br><span>improve the next guess?</span></h1>'
        '<p class="cover-intro">We compare four feedback-driven guessing policies across the same list of possible '
        'solutions. Each uses Wordle feedback to narrow candidates and guide later guesses.</p>'
        '<div class="strategy-highlights">'
        f'<div><span>OATER BASELINE · SOLVED WITHIN {MAX_SIMULATION_GUESSES}</span>'
        f'<strong>{solved_rate:.1f}%</strong>'
        f'<p>{len(solved_games):,} of {len(simulation):,} possible solutions</p></div>'
        f'<div><span>OATER BASELINE · AVG. GUESSES PER ANSWER</span>'
        f'<strong>{average_guesses_all_games:.2f}</strong>'
        '<p>All possible solutions are included; games that reach the six-guess limit count as six.</p></div>'
        '</div>'
        '<p class="metric-note"><strong>What this result means:</strong> these headline values are the OATER '
        'letter-frequency baseline. The next section compares four deterministic policies on the same solution '
        'list and guess limit; none of the results proves a globally optimal strategy.</p>'
        '</div></section>'
    ]
    slides.append(render_simulation_slide(simulation, total_words, comparison))
    slides.append(render_strategy_slide(statistics, rankings, total_words))
    slides.append(render_letter_overview_slide(overview, position_dialogs))
    slides.append(render_guess_rater_slide())

    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="A Wordle strategy analysis testing a feedback-driven guessing heuristic across the valid solution list.">
<title>Wordle Strategy Analysis</title>
<style>
:root {{ color-scheme: dark; --bg: #121213; --panel: #1a1a1b; --text: #f8f8f8; --muted: #a7a7a7; --accent: #538d4e; --green: #538d4e; --yellow: #b59f3b; --tile: #3a3a3c; --bar: #538d4e; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--text); font-family: "Clear Sans", "Helvetica Neue", Arial, sans-serif; }}
.deck {{ height: auto; overflow: visible; }}
.slide {{ min-height: 100vh; display: grid; align-items: center; padding: 36px max(5vw, 24px); border-bottom: 1px solid #303030; }}
.slide-content, .cover-content {{ width: min(1180px, 100%); margin: 0 auto; }}
.cover-slide {{ background: transparent; }}
.eyebrow {{ color: var(--muted); font-size: .76rem; font-weight: 800; letter-spacing: .16em; }}
h1 {{ margin: 28px 0 18px; font-size: clamp(3.2rem, 9vw, 7rem); line-height: .96; letter-spacing: -.065em; }}
h1 span {{ color: var(--accent); }}
h2 {{ margin: 6px 0 8px; font-size: clamp(2.4rem, 5vw, 4.5rem); letter-spacing: -.05em; }}
.cover-intro, .slide-intro {{ max-width: 720px; color: var(--muted); font-size: clamp(1.05rem, 2vw, 1.35rem); line-height: 1.55; }}
.metric-note {{ color: var(--muted); line-height: 1.5; }}
.overview {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; margin: 28px 0; }}
.overview-item {{ min-width: 0; }}
.overview-trigger {{ width: 100%; min-height: 146px; display: grid; justify-items: center; align-content: center; gap: 8px; padding: 14px 8px; border: 2px solid var(--tile); background: var(--panel); color: var(--text); font: inherit; cursor: pointer; transition: border-color .15s, transform .15s; }}
.overview-trigger:hover, .overview-trigger:focus-visible {{ border-color: var(--green); transform: translateY(-2px); outline: none; }}
.overview-position, .rank {{ color: var(--muted); font-size: .72rem; font-weight: 750; letter-spacing: .1em; }}
.overview-letter {{ display: grid; place-items: center; width: 54px; height: 54px; border: 2px solid var(--green); background: var(--green); color: white; font-size: 2rem; font-weight: 800; }}
.overview-frequency {{ color: var(--muted); font-size: .86rem; }}
.position-dialog {{ position: fixed; inset: 50% auto auto 50%; transform: translate(-50%, -50%); width: min(920px, calc(100vw - 32px)); max-width: none; max-height: min(900px, calc(100vh - 32px)); max-height: min(900px, calc(100dvh - 32px)); margin: 0; overflow: auto; padding: 0; border: 1px solid #5a5a5c; background: var(--bg); color: var(--text); box-shadow: 0 16px 48px rgba(0,0,0,.65); }}
.position-dialog[open] {{ display: block; }}
.position-dialog::backdrop {{ background: rgba(0,0,0,.72); }}
.dialog-content {{ position: relative; padding: 28px clamp(18px, 4vw, 40px) 32px; }}
.dialog-close-form {{ position: sticky; z-index: 1; top: 0; display: flex; justify-content: flex-end; height: 0; margin-right: -12px; }}
.dialog-close {{ display: grid; place-items: center; width: 40px; height: 40px; margin-top: -12px; border: 1px solid var(--tile); background: var(--panel); color: var(--text); font: inherit; font-size: 1.7rem; line-height: 1; cursor: pointer; }}
.dialog-close:hover, .dialog-close:focus-visible {{ border-color: var(--green); outline: 2px solid var(--green); outline-offset: 2px; }}
.position-dialog h2 {{ padding-right: 36px; }}
.position-dialog .slide-intro {{ font-size: 1.05rem; }}
.top-five {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); align-items: end; gap: 10px; margin: 24px 0 28px; }}
.podium-place {{ min-width: 0; display: grid; justify-items: center; align-self: end; gap: 7px; padding: 8px 6px 12px; border: 1px solid var(--tile); background: var(--panel); text-align: center; }}
.podium-rank-4 {{ grid-column: 1; grid-row: 1; }}
.podium-rank-2 {{ grid-column: 2; grid-row: 1; }}
.podium-rank-1 {{ grid-column: 3; grid-row: 1; }}
.podium-rank-3 {{ grid-column: 4; grid-row: 1; }}
.podium-rank-5 {{ grid-column: 5; grid-row: 1; }}
.podium-heading {{ margin: 24px 0 0; font-size: 1.1rem; }}
.rank {{ letter-spacing: 0; }}
.letter-pedestal {{ display: grid; justify-items: center; width: min(100%, 96px); margin: 3px 0 4px; }}
.top-letter {{ display: grid; place-items: center; width: 54px; height: 54px; border: 2px solid #6aaa64; background: var(--green); color: #fff; font-size: 2.1rem; font-weight: 800; line-height: 1; box-shadow: inset 0 2px 0 rgba(255,255,255,.14), 0 5px 0 #386438; }}
.pedestal-base {{ display: block; width: min(100%, 72px); height: 34px; margin-top: 5px; border: 1px solid #547f50; background: linear-gradient(180deg, #5f9a58 0%, #3f713b 100%); box-shadow: 0 4px 0 #2c492a; }}
.podium-rank-1 .pedestal-base {{ height: 88px; }}
.podium-rank-2 .pedestal-base, .podium-rank-3 .pedestal-base {{ height: 60px; }}
.top-value {{ max-width: 100%; font-size: .82rem; font-weight: 700; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }}
.top-percent {{ color: var(--muted); font-size: .82rem; }}
h3 {{ margin: 0; font-size: 1.1rem; }}
.simulation-chart {{ max-width: 720px; margin: 20px 0; }}
.simulation-chart h3 {{ margin-bottom: 12px; }}
.turn-row {{ display: grid; grid-template-columns: 90px minmax(80px, 1fr) 56px; gap: 12px; align-items: center; margin: 8px 0; color: var(--muted); font-size: .9rem; }}
.turn-row strong {{ color: var(--text); text-align: right; font-variant-numeric: tabular-nums; }}
.turn-track {{ height: 12px; overflow: hidden; border-radius: 0; background: var(--tile); }}
.turn-track span {{ display: block; height: 100%; border-radius: inherit; background: var(--green); }}
.simulation-example, .feedback-key {{ margin: 16px 0; color: var(--muted); line-height: 1.7; overflow-wrap: anywhere; }}
.feedback-key {{ margin-top: -10px; font-size: .86rem; }}
.simulation-example strong {{ color: var(--text); }}
.feedback-pattern {{ color: var(--green); font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: .85em; }}
.strategy-highlights {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; margin: 24px 0; }}
.strategy-highlights > div {{ padding: 18px 0; border-top: 2px solid var(--green); }}
.strategy-highlights span {{ color: var(--muted); font-size: .72rem; font-weight: 800; letter-spacing: .12em; }}
.strategy-highlights strong {{ display: block; margin-top: 5px; color: var(--green); font-size: 2.7rem; }}
.strategy-highlights p, .strategy-subtitle, .strategy-baseline, .strategy-caveat {{ color: var(--muted); line-height: 1.45; }}
.strategy-highlights p {{ margin: 4px 0 0; }}
.metric-note {{ margin: 0 0 18px; padding: 12px 14px; border: 1px solid var(--tile); background: var(--panel); }}
.metric-note strong, .strategy-caveat strong {{ color: var(--text); }}
.strategy-tables {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px; }}
.comparison-heading {{ margin: 30px 0 10px; font-size: 1.25rem; }}
.comparison-table-wrap {{ overflow-x: auto; margin: 12px 0; border: 1px solid var(--tile); }}
.comparison-table {{ width: 100%; min-width: 760px; border-collapse: collapse; text-align: left; }}
.comparison-table caption {{ padding: 10px; color: var(--muted); text-align: left; font-size: .82rem; }}
.comparison-table th, .comparison-table td {{ padding: 10px; border-top: 1px solid var(--tile); vertical-align: top; }}
.comparison-table thead {{ color: var(--muted); font-size: .68rem; letter-spacing: .06em; }}
.comparison-table tbody tr:nth-child(even) {{ background: var(--panel); }}
.comparison-table td strong {{ color: var(--green); }}
.comparison-note {{ margin: 12px 0 20px; }}
.strategy-panel h3 {{ font-size: 1.2rem; }}
.strategy-subtitle {{ margin: 5px 0 12px; font-size: .88rem; }}
.strategy-panel table {{ width: 100%; border-collapse: collapse; text-align: left; }}
.strategy-panel th, .strategy-panel td {{ padding: 7px 8px; }}
.strategy-panel thead {{ color: var(--muted); font-size: .65rem; letter-spacing: .08em; }}
.strategy-panel tbody tr {{ background: #222223; }}
.strategy-panel tbody tr:nth-child(odd) {{ background: #2a2a2b; }}
.strategy-rank {{ color: var(--muted); width: 42px; }}
.strategy-word {{ color: var(--green); font-size: 1rem; letter-spacing: .07em; }}
.strategy-score {{ display: block; font-weight: 750; font-variant-numeric: tabular-nums; }}
.strategy-extra {{ display: block; color: var(--muted); font-size: .72rem; }}
.strategy-baseline {{ margin: 20px 0 6px; }}
.strategy-baseline strong {{ color: var(--text); }}
.strategy-caveat {{ margin: 0; font-size: .8rem; }}
.guess-rater-slide {{ text-align: center; }}
.guess-rater-content {{ width: min(900px, 100%); margin: 0 auto; }}
.guess-rater {{ display: flex; flex-direction: column; align-items: center; gap: 20px; width: 100%; margin: 24px auto; padding: clamp(24px, 6vw, 64px); border: 1px solid #565758; background: var(--panel); }}
.guess-rater .eyebrow {{ margin: 0; }}
.guess-rater h2 {{ margin: 0; }}
.guess-rater-intro {{ max-width: 620px; margin: 0; color: var(--muted); font-size: clamp(1.05rem, 2.2vw, 1.35rem); line-height: 1.5; }}
.guess-rater-form {{ display: flex; flex-direction: column; align-items: center; gap: 22px; width: 100%; }}
.guess-rater-tiles {{ display: flex; justify-content: center; gap: clamp(6px, 1.5vw, 12px); }}
.guess-rater-tile {{ width: clamp(52px, 11vw, 82px); height: clamp(58px, 12vw, 88px); border: 2px solid #565758; border-radius: 0; background: var(--bg); color: var(--text); font: inherit; font-size: clamp(2rem, 6vw, 3.25rem); font-weight: 800; text-align: center; text-transform: uppercase; }}
.guess-rater-tile:focus {{ border-color: var(--green); outline: none; }}
.guess-rater-submit {{ min-height: 58px; min-width: 180px; padding: 0 28px; border: 0; background: var(--green); color: white; font: inherit; font-size: 1.1rem; font-weight: 800; cursor: pointer; }}
.guess-rater-submit:hover, .guess-rater-submit:focus-visible {{ background: #6aaa64; outline: 2px solid white; outline-offset: 2px; }}
.guess-rater-result {{ display: flex; flex-direction: column; align-items: center; gap: 10px; width: min(620px, 100%); padding: 20px; border-top: 4px solid var(--green); background: var(--bg); }}
.guess-rater-result[hidden] {{ display: none; }}
.guess-rater-result p {{ margin: 8px 0 0; color: var(--muted); line-height: 1.5; }}
.guess-rating-score {{ color: var(--green); font-size: clamp(3rem, 8vw, 5rem); line-height: 1; text-align: center; }}
.guess-rating-strong {{ border-color: var(--green); }}
.guess-rating-average {{ border-color: var(--yellow); }}
.guess-rating-average .guess-rating-score {{ color: var(--yellow); }}
.guess-rating-low {{ border-color: #b15a4a; }}
.guess-rating-low .guess-rating-score, .guess-rating-error {{ color: #e27d6b; }}
.guess-rating-error {{ display: block; border-top-color: #b15a4a; color: #e27d6b; font-weight: 700; }}
.guess-rater-note {{ max-width: 660px; margin: 0; color: var(--muted); font-size: .9rem; line-height: 1.5; }}
@media (max-width: 700px) {{
    .slide {{ padding: 30px 20px; }}
  .overview {{ grid-template-columns: repeat(2, 1fr); }}
  .overview-item:last-child {{ grid-column: span 2; }}
  .overview {{ margin: 18px 0; }}
  .overview-trigger {{ min-height: 122px; }}
  .slide-content {{ overflow: auto; max-height: calc(100vh - 100px); }}
  .overview-slide .slide-content {{ overflow: visible; max-height: none; }}
  .position-dialog {{ width: calc(100vw - 20px); max-height: calc(100vh - 20px); max-height: calc(100dvh - 20px); }}
  .position-dialog .top-five {{ grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 4px; }}
  .position-dialog .podium-place {{ padding: 7px 2px 10px; gap: 6px; }}
  .position-dialog .top-letter {{ width: 38px; height: 38px; font-size: 1.55rem; }}
  .position-dialog .pedestal-base {{ width: min(100%, 52px); height: 28px; }}
  .position-dialog .podium-rank-1 .pedestal-base {{ height: 72px; }}
  .position-dialog .podium-rank-2 .pedestal-base, .position-dialog .podium-rank-3 .pedestal-base {{ height: 50px; }}
  .position-dialog .top-value, .position-dialog .top-percent {{ font-size: .65rem; }}
  .position-dialog .rank {{ font-size: .62rem; }}
  .strategy-tables, .strategy-highlights {{ grid-template-columns: 1fr; }}
  .strategy-highlights {{ gap: 8px; }}
  .guess-rater {{ gap: 18px; }}
  .strategy-panel th, .strategy-panel td {{ padding: 6px 4px; }}
  .turn-row {{ grid-template-columns: 72px minmax(40px, 1fr) 42px; gap: 8px; }}
}}
@media (max-height: 700px) and (min-width: 701px) {{
  .slide {{ align-items: start; padding-top: 82px; padding-bottom: 24px; }}
  h1 {{ margin: 14px 0; font-size: clamp(3rem, 7vw, 5rem); }}
  .overview {{ margin: 20px 0 16px; }}
}}
@media print {{
  .deck {{ height: auto; overflow: visible; }}
  .slide {{ min-height: 100vh; break-after: page; print-color-adjust: exact; -webkit-print-color-adjust: exact; }}
}}
</style>
</head>
<body>
<main class="deck" id="deck">
{"".join(slides)}
</main>
<script>
const validWords = new Set({valid_words_json});
const possibleAnswers = {solutions_json};
const bestLetterScore = {best_letter_score};
const guessRaterForm = document.getElementById('guess-rater-form');
const guessRaterTiles = [...document.querySelectorAll('.guess-rater-tile')];
const guessRaterResult = document.getElementById('guess-rater-result');

guessRaterTiles.forEach((tile, index) => {{
  tile.addEventListener('input', () => {{
    tile.value = tile.value.replace(/[^a-z]/gi, '').slice(-1).toUpperCase();
    if (tile.value && index < guessRaterTiles.length - 1) guessRaterTiles[index + 1].focus();
  }});
  tile.addEventListener('keydown', event => {{
    if (event.key === 'Backspace' && !tile.value && index > 0) {{
      guessRaterTiles[index - 1].focus();
    }} else if (event.key === 'ArrowLeft' && index > 0) {{
      guessRaterTiles[index - 1].focus();
    }} else if (event.key === 'ArrowRight' && index < guessRaterTiles.length - 1) {{
      guessRaterTiles[index + 1].focus();
    }}
  }});
  tile.addEventListener('paste', event => {{
    const pasted = event.clipboardData.getData('text').trim().toUpperCase();
    if (!/^[A-Z]{{2,5}}$/.test(pasted)) return;
    event.preventDefault();
    guessRaterTiles.forEach((input, pastedIndex) => {{
      input.value = pasted[pastedIndex] || '';
    }});
    guessRaterTiles[Math.min(pasted.length, guessRaterTiles.length - 1)].focus();
  }});
}});

guessRaterForm.addEventListener('submit', event => {{
  event.preventDefault();
  const guess = guessRaterTiles.map(tile => tile.value.trim()).join('').toLowerCase();
  guessRaterResult.hidden = false;
  guessRaterResult.className = 'guess-rater-result';

  if (!/^[a-z]{{5}}$/.test(guess)) {{
    guessRaterResult.textContent = 'Enter five letters to rate your guess.';
    guessRaterResult.classList.add('guess-rating-error');
    return;
  }}
  if (!validWords.has(guess)) {{
    guessRaterResult.textContent = 'This is not a valid word.';
    guessRaterResult.classList.add('guess-rating-error');
    return;
  }}

  const guessedLetters = new Set(guess);
  let distinctLetterHits = 0;
  let answersCovered = 0;
  for (const answer of possibleAnswers) {{
    const answerLetters = new Set(answer);
    let hits = 0;
    for (const letter of guessedLetters) {{
      if (answerLetters.has(letter)) hits += 1;
    }}
    distinctLetterHits += hits;
    if (hits > 0) answersCovered += 1;
  }}

  const averageHits = distinctLetterHits / possibleAnswers.length;
  const coverage = answersCovered / possibleAnswers.length * 100;
  const rating = Math.min(100, Math.max(1, Math.round(averageHits / bestLetterScore * 100)));
  let quickFeedback;
  let ratingClass;
  if (rating >= 95) {{
    quickFeedback = 'Excellent opener: it is very close to the strongest letter-coverage score.';
    ratingClass = 'guess-rating-excellent';
  }} else if (rating >= 85) {{
    quickFeedback = 'Strong opener: it is likely to reveal a broad set of solution letters.';
    ratingClass = 'guess-rating-strong';
  }} else if (rating >= 70) {{
    quickFeedback = 'Decent coverage, though a different mix of letters could reveal more.';
    ratingClass = 'guess-rating-average';
  }} else {{
    quickFeedback = 'There is room to improve: try a word with more distinct, common letters.';
    ratingClass = 'guess-rating-low';
  }}
  const uniqueNote = guessedLetters.size < 5
    ? ` It uses ${{guessedLetters.size}} distinct letters, so repeated letters reduce its breadth.`
    : ' It uses five distinct letters.';
  guessRaterResult.innerHTML = `<strong class="guess-rating-score">${{rating}}</strong>`
    + `<div><strong>${{quickFeedback}}</strong>`
    + `<p>Average: ${{averageHits.toFixed(2)}} distinct letters per solution; at least one appears in `
    + `${{coverage.toFixed(1)}}% of solutions.${{uniqueNote}}</p></div>`;
  guessRaterResult.classList.add(ratingClass);
}});

document.querySelectorAll('.overview-trigger').forEach(button => {{
  button.addEventListener('click', () => {{
    const dialog = document.getElementById(button.getAttribute('aria-controls'));
    if (dialog && !dialog.open) dialog.showModal();
  }});
}});
document.querySelectorAll('.position-dialog').forEach(dialog => {{
  dialog.addEventListener('click', event => {{
    if (event.target === dialog) dialog.close();
  }});
}});
</script>
</body>
</html>
'''


if __name__ == '__main__':
    solutions = load_word_list(VALID_SOLUTIONS_FILE)
    valid_guesses = load_word_list(VALID_GUESSES_FILE)
    data, word_count = load_statistics()
    if word_count != len(solutions):
        raise ValueError(
            f'Letter statistics cover {word_count} words, but {VALID_SOLUTIONS_FILE} '
            f'contains {len(solutions)} solutions. Run scripts/sort.py and '
            'scripts/letter_position_statistics.py again.'
        )
    rankings = load_strategy_rankings(valid_guesses)
    simulation = load_simulation(solutions, valid_guesses)
    comparison = load_strategy_comparison(word_count)
    RESULTS_DIR.mkdir(exist_ok=True)
    OUTPUT_FILE.write_text(
        render_deck(
            data,
            rankings,
            simulation,
            comparison,
            set(valid_guesses) | set(solutions),
            solutions,
            word_count,
        ),
        encoding='utf-8',
    )
    print(f'Visual deck saved to {OUTPUT_FILE.relative_to(ROOT)}')

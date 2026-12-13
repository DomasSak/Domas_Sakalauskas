import csv
import html
from collections import Counter, defaultdict

from word_lists import ROOT, VALID_GUESSES_FILE, VALID_SOLUTIONS_FILE, load_word_list


RESULTS_DIR = ROOT / 'results'
STATS_FILE = ROOT / 'data/processed/letter_position_statistics.csv'
RANKINGS_FILE = ROOT / 'data/processed/opening_strategy_rankings.csv'
SIMULATION_FILE = ROOT / 'data/processed/multi_turn_simulation.csv'
OUTPUT_FILE = RESULTS_DIR / 'letter_position_visual_deck.html'
ALPHABET = set('abcdefghijklmnopqrstuvwxyz')
BAR_WIDTH = 740
ROW_HEIGHT = 32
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


def render_strategy_slide(statistics, rankings, total_words):
    coverage_order = group_anagram_guesses(rankings)
    best_coverage_score = coverage_order[0]['expected_distinct_letter_hits']
    best_group = coverage_order[0]
    best_guess_names = ' / '.join(guess.upper() for guess in best_group['guesses'])
    best_guess_coverage = best_group['answer_coverage_pct']
    return (
        '<section class="slide strategy-slide"><div class="slide-content">'
        '<p class="eyebrow">OPENING-GUESS ANALYSIS</p>'
        '<h2>Which opener reveals more letters?</h2>'
        f'<p class="slide-intro">We score {len(rankings):,} valid guesses against {total_words:,} possible solutions. '
        'The primary score counts distinct guessed letters found anywhere in each solution.</p>'
        '<div class="strategy-highlights">'
        f'<div><span>TOP LETTER COMBINATION</span><strong>{html.escape(best_guess_names)}</strong>'
        f'<p>{best_coverage_score:.3f} distinct letters found per solution</p></div>'
        f'<div><span>SECONDARY CONTEXT</span><strong>{best_guess_coverage:.1f}%</strong>'
        '<p>of solutions contain at least one distinct guessed letter. This percentage is shown as context, '
        'not used as a separate ranking.</p></div>'
        '</div>'
        '<p class="metric-note"><strong>How to read this:</strong> for each solution, count how many different '
        'letters from the guess appear anywhere in it, then average that count across the solution list. '
        'Repeated copies of a letter count once.</p>'
        '<div class="strategy-tables">'
        + render_ranking_table(
            f'Top {TOP_OPENING_GUESSES} letter combinations by distinct letters found',
            'Guesses made from the same letters share one rank because their distinct-letter scores are identical.',
            coverage_order,
            'expected_distinct_letter_hits',
            'AVG. LETTERS / SOLUTION',
        )
        + '</div>'
        '<p class="strategy-caveat"><strong>Scope:</strong> this table ranks opening guesses by a one-turn letter '
        'discovery proxy. The next slide evaluates feedback-driven multi-turn attempts.</p>'
        '</div></section>'
    )


def render_simulation_slide(simulation, answer_count):
    solved_games = [row for row in simulation if row['solved']]
    opening_guess = simulation[0]['guess_sequence'].split(' > ')[0].upper()
    solved_rate = len(solved_games) / len(simulation) * 100
    average_guesses = (
        sum(row['guesses_to_solve'] for row in solved_games) / len(solved_games)
        if solved_games
        else None
    )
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
        '<p class="eyebrow">ADAPTIVE MULTI-TURN SIMULATION</p>'
        '<h2>Each clue changes the next guess</h2>'
        f'<p class="slide-intro">Each run starts with {opening_guess}. The simulation tests each of '
        f'{answer_count:,} possible solutions as the hidden answer, with up to {MAX_SIMULATION_GUESSES} guesses.</p>'
        '<div class="strategy-highlights">'
        f'<div><span>SOLVED WITHIN SIX GUESSES</span><strong>{solved_rate:.1f}%</strong>'
        f'<p>{len(solved_games):,} of {len(simulation):,} possible solutions</p></div>'
        f'<div><span>AVERAGE GUESSES WHEN SOLVED</span><strong>{average_guesses:.2f}</strong>'
        f'<p>Across solved simulations; unsolved cases are also shown in the solve rate.</p></div>'
        '</div>'
        '<div class="simulation-chart"><h3>Guesses used to solve</h3>'
        f'{bars}</div>'
        '<p class="metric-note"><strong>How the next guess is chosen:</strong> after each guess, keep only solutions '
        'that match the exact green, yellow, and gray feedback. From the valid guesses and possible solutions, choose '
        'the word with the highest average number of distinct letters present in the remaining candidates. '
        'Ties favor broader candidate coverage, then remaining solution words, then more unique letters. '
        'Alphabetical order breaks any remaining tie. Each remaining solution is treated '
        'as equally likely.</p>'
        + example
        + '<p class="strategy-caveat"><strong>Interpretation:</strong> this is one frequency-based heuristic, not an '
        'optimal solver. The guess pool combines <code>valid_guesses.csv</code> and '
        '<code>valid_solutions.csv</code>, because the supplied lists have no words in common; this lets the solver '
        'eventually enter a possible answer.</p>'
        '</div></section>'
    )


def render_top_five_cards(rows):
    cards = []
    for rank, row in enumerate(rows[:5], start=1):
        cards.append(
            f'<div class="top-card">'
            f'<span class="rank">#{rank}</span>'
            f'<span class="top-letter">{html.escape(row["letter"].upper())}</span>'
            f'<span class="top-value">{row["count"]} solutions</span>'
            f'<span class="top-percent">{row["percentage"]:.1f}%</span>'
            f'</div>'
        )
    return ''.join(cards)


def render_chart(position, rows, total_words):
    chart_rows_to_show = rows[:TOP_POSITION_LETTERS]
    height = 50 + len(chart_rows_to_show) * ROW_HEIGHT
    chart_rows = []
    max_count = max(row['count'] for row in chart_rows_to_show)

    for index, row in enumerate(chart_rows_to_show):
        y = 30 + index * ROW_HEIGHT
        width = row['count'] / max_count * BAR_WIDTH if max_count else 0
        top_class = ' top-five'
        chart_rows.append(
            f'<g class="chart-row{top_class}">'
            f'<text class="letter-label" x="30" y="{y + 18}">{html.escape(row["letter"].upper())}</text>'
            f'<rect class="bar" x="70" y="{y}" width="{width:.2f}" height="23" rx="5">'
            f'<title>{row["count"]} solutions, {row["percentage"]:.2f}%</title></rect>'
            f'<text class="count-label" x="835" y="{y + 18}">{row["count"]}</text>'
            f'<text class="percent-label" x="910" y="{y + 18}">{row["percentage"]:.1f}%</text>'
            '</g>'
        )

    return (
        f'<svg class="chart" viewBox="0 0 1000 {height}" role="img" '
        f'aria-label="Letter frequency at position {position}, out of {total_words} solutions">'
        '<text class="axis-label" x="70" y="15">FREQUENCY</text>'
        '<text class="axis-label" x="835" y="15">COUNT</text>'
        '<text class="axis-label" x="910" y="15">SHARE</text>'
        f'{"".join(chart_rows)}</svg>'
    )


def render_position_slide(position, rows, total_words):
    top_letter = rows[0]
    return (
        '<section class="slide position-slide">'
        '<div class="slide-content">'
        f'<p class="eyebrow">SOLUTION LIST · POSITION {position} OF 5</p>'
        f'<h2>Letter {position}</h2>'
        f'<p class="slide-intro">The most common letter is '
        f'<strong>{html.escape(top_letter["letter"].upper())}</strong>, appearing in '
        f'{top_letter["count"]} of {total_words} possible solutions '
        f'({top_letter["percentage"]:.1f}%).</p>'
        f'<div class="top-five">{render_top_five_cards(rows)}</div>'
        f'<div class="chart-heading"><h3>Top {TOP_POSITION_LETTERS} letters</h3>'
        '<p>Sorted by frequency</p></div>'
        f'{render_chart(position, rows, total_words)}'
        '</div></section>'
    )


def render_deck(statistics, rankings, simulation, total_words):
    letter_groups = group_anagram_guesses(rankings)
    best_group = letter_groups[0]
    best_score = best_group['expected_distinct_letter_hits']
    top_guess_names = ' / '.join(guess.upper() for guess in best_group['guesses'])
    overview = ''.join(
        f'<div class="overview-item">'
        f'<button type="button" class="overview-trigger" aria-describedby="letter-tip-{position}" '
        f'aria-label="Position {position}: {rows[0]["letter"].upper()} is most common, '
        f'{rows[0]["percentage"]:.1f} percent of solutions. Focus or hover to view the top five.">'
        f'<span class="overview-position">POSITION {position}</span>'
        f'<strong class="overview-letter">{html.escape(rows[0]["letter"].upper())}</strong>'
        f'<span class="overview-frequency">{rows[0]["percentage"]:.1f}% of solutions</span>'
        '</button>'
        f'<span class="letter-tooltip" id="letter-tip-{position}" role="tooltip">'
        f'<strong>Position {position} · most common letters</strong>'
        '<span class="tooltip-caption">Share of possible solutions</span>'
        '<span class="tooltip-rows">'
        + ''.join(
            f'<span class="tooltip-row"><b>{html.escape(row["letter"].upper())}</b>'
            f'<span>{row["count"]:,} solutions</span><strong>{row["percentage"]:.1f}%</strong></span>'
            for row in rows[:TOP_POSITION_LETTERS]
        )
        + '</span></span></div>'
        for position, rows in sorted(statistics.items())
    )
    finding_buttons = (
        '<button type="button" class="finding-button" data-slide-index="1">'
        'Opening analysis</button>'
        '<button type="button" class="finding-button" data-slide-index="2">'
        'Multi-turn results</button>'
    )
    finding_buttons += ''.join(
        f'<button type="button" class="finding-button" data-slide-index="{index}">'
        f'P{position} · {html.escape(rows[0]["letter"].upper())}</button>'
        for index, (position, rows) in enumerate(sorted(statistics.items()), start=3)
    )
    slides = [
        '<section class="slide cover-slide"><div class="cover-content">'
        '<p class="eyebrow">WORDLE · OPENING-GUESS RESEARCH</p>'
        '<h1>Which opener<br><span>reveals more?</span></h1>'
        '<p class="cover-intro">How much can an opening guess reveal, and how should later guesses adapt to feedback?</p>'
        '<div class="cover-result">'
        '<span class="result-label">TOP LETTER COMBINATION</span>'
        f'<strong>{html.escape(top_guess_names)}</strong>'
        f'<span class="result-score">{best_score:.3f} distinct letters found per solution</span>'
        '</div>'
        '<h2 class="supporting-heading">Letter patterns in the solution list</h2>'
        '<p class="overview-hint">Hover over or focus a green letter tile to see the top five letters for that position.</p>'
        f'<div class="overview">{overview}</div>'
        '</div></section>'
    ]
    slides.append(render_strategy_slide(statistics, rankings, total_words))
    slides.append(render_simulation_slide(simulation, total_words))
    slides.extend(
        render_position_slide(position, rows, total_words)
        for position, rows in sorted(statistics.items())
    )

    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="An analysis of Wordle opening guesses and a feedback-driven multi-turn guessing heuristic.">
<title>Wordle Guess Strategy Analysis</title>
<style>
:root {{ color-scheme: dark; --bg: #121213; --panel: #1a1a1b; --text: #f8f8f8; --muted: #a7a7a7; --accent: #538d4e; --green: #538d4e; --yellow: #b59f3b; --tile: #3a3a3c; --bar: #538d4e; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--text); font-family: "Clear Sans", "Helvetica Neue", Arial, sans-serif; }}
.deck {{ scroll-snap-type: y mandatory; height: 100vh; overflow-y: auto; }}
.slide {{ min-height: 100vh; scroll-snap-align: start; display: grid; align-items: center; padding: 84px max(5vw, 24px) 36px; border-bottom: 1px solid #303030; }}
.slide-content, .cover-content {{ width: min(1180px, 100%); margin: 0 auto; }}
.cover-slide, .position-slide {{ background: transparent; }}
.eyebrow {{ color: var(--muted); font-size: .76rem; font-weight: 800; letter-spacing: .16em; }}
h1 {{ margin: 28px 0 18px; font-size: clamp(3.2rem, 9vw, 7rem); line-height: .96; letter-spacing: -.065em; }}
h1 span {{ color: var(--accent); }}
h2 {{ margin: 6px 0 8px; font-size: clamp(2.4rem, 5vw, 4.5rem); letter-spacing: -.05em; }}
.cover-intro, .slide-intro {{ max-width: 720px; color: var(--muted); font-size: clamp(1.05rem, 2vw, 1.35rem); line-height: 1.55; }}
.cover-result {{ display: grid; gap: 7px; width: fit-content; max-width: 100%; margin: 22px 0 12px; padding: 18px 22px; border: 1px solid var(--tile); background: var(--panel); }}
.result-label, .metric-note {{ color: var(--muted); line-height: 1.5; }}
.result-label {{ font-size: .72rem; font-weight: 800; letter-spacing: .1em; }}
.cover-result strong {{ color: var(--green); font-size: clamp(1.6rem, 3.2vw, 2.6rem); letter-spacing: .04em; overflow-wrap: anywhere; }}
.result-score {{ font-size: 1.05rem; font-weight: 700; }}
.supporting-heading {{ margin-top: 24px; font-size: clamp(1.35rem, 2vw, 1.8rem); letter-spacing: -.02em; }}
.overview-hint {{ margin: 5px 0 -12px; color: var(--muted); font-size: .88rem; }}
.overview {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; margin: 28px 0; }}
.overview-item {{ position: relative; min-width: 0; }}
.overview-trigger {{ width: 100%; min-height: 146px; display: grid; justify-items: center; align-content: center; gap: 8px; padding: 14px 8px; border: 2px solid var(--tile); background: var(--panel); color: var(--text); font: inherit; cursor: pointer; transition: border-color .15s, transform .15s; }}
.overview-trigger:hover, .overview-trigger:focus-visible {{ border-color: var(--green); transform: translateY(-2px); outline: none; }}
.overview-position, .rank, .chart-heading p {{ color: var(--muted); font-size: .72rem; font-weight: 750; letter-spacing: .1em; }}
.overview-letter {{ display: grid; place-items: center; width: 54px; height: 54px; border: 2px solid var(--green); background: var(--green); color: white; font-size: 2rem; font-weight: 800; }}
.overview-frequency {{ color: var(--muted); font-size: .86rem; }}
.letter-tooltip {{ position: absolute; z-index: 5; top: calc(100% + 10px); left: 50%; width: min(290px, calc(100vw - 40px)); padding: 14px; transform: translate(-50%, 6px); border: 1px solid #5a5a5c; background: #222223; box-shadow: 0 8px 26px rgba(0,0,0,.55); opacity: 0; visibility: hidden; pointer-events: none; transition: opacity .12s, transform .12s, visibility .12s; }}
.overview-item:hover .letter-tooltip, .overview-trigger:focus + .letter-tooltip {{ opacity: 1; visibility: visible; transform: translate(-50%, 0); }}
.letter-tooltip > strong, .tooltip-caption {{ display: block; }}
.letter-tooltip > strong {{ font-size: .95rem; }}
.tooltip-caption {{ margin: 3px 0 10px; color: var(--muted); font-size: .75rem; }}
.tooltip-rows {{ display: grid; gap: 4px; }}
.tooltip-row {{ display: grid; grid-template-columns: 28px 1fr auto; align-items: center; gap: 8px; padding: 5px 7px; background: #303031; font-size: .8rem; }}
.tooltip-row b {{ display: grid; place-items: center; width: 24px; height: 24px; background: var(--green); color: #fff; }}
.tooltip-row span {{ color: var(--muted); }}
.tooltip-row strong {{ font-variant-numeric: tabular-nums; }}
.top-five {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin: 30px 0 28px; }}
.top-card {{ position: relative; display: grid; gap: 5px; padding: 15px; border: 1px solid var(--tile); background: var(--panel); }}
.rank {{ letter-spacing: 0; }}
.top-letter {{ color: var(--green); font-size: 2.25rem; font-weight: 800; line-height: 1.05; }}
.top-value {{ font-weight: 700; font-variant-numeric: tabular-nums; }}
.top-percent {{ color: var(--muted); font-size: .88rem; }}
.chart-heading {{ display: flex; justify-content: space-between; align-items: baseline; gap: 16px; margin: 8px 0 2px; }}
h3 {{ margin: 0; font-size: 1.1rem; }}
.chart-heading p {{ margin: 0; letter-spacing: .02em; }}
.chart {{ display: block; width: 100%; max-height: 62vh; overflow: visible; margin-top: 12px; }}
.axis-label {{ fill: var(--muted); font-size: 10px; font-weight: 700; letter-spacing: .1em; }}
.letter-label {{ fill: var(--muted); font-size: 15px; font-weight: 700; }}
.bar {{ fill: var(--tile); }}
.top-five .bar {{ fill: var(--green); }}
.count-label, .percent-label {{ fill: var(--text); font-size: 14px; font-variant-numeric: tabular-nums; }}
.position-slide .slide-content {{ padding: 12px 0; }}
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
.findings-nav {{ position: fixed; z-index: 10; inset: 0 0 auto; display: flex; align-items: center; gap: 8px; padding: 8px max(5vw, 24px); overflow-x: auto; background: #121213; border-bottom: 1px solid #3a3a3c; }}
.findings-label {{ flex: 0 0 auto; margin-right: 4px; color: var(--muted); font-size: .68rem; font-weight: 800; letter-spacing: .12em; }}
.finding-button {{ flex: 0 0 auto; padding: 8px 11px; border: 1px solid var(--tile); background: #1a1a1b; color: var(--text); font: inherit; font-size: .78rem; font-weight: 700; cursor: pointer; }}
.finding-button:hover, .finding-button[aria-current="location"] {{ border-color: var(--green); color: #fff; background: var(--green); }}
.finding-button:focus-visible {{ outline: 2px solid #fff; outline-offset: 2px; }}
@media (max-width: 700px) {{
    .findings-nav {{ padding: 8px 20px; }}
    .slide {{ padding: 68px 20px 30px; }}
  .overview, .top-five {{ grid-template-columns: repeat(2, 1fr); }}
  .overview-item:last-child, .top-card:last-child {{ grid-column: span 2; }}
  .overview {{ margin: 18px 0; }}
  .overview-trigger {{ min-height: 122px; }}
  .letter-tooltip {{ position: fixed; top: auto; bottom: 12px; left: 50%; width: min(320px, calc(100vw - 24px)); transform: translate(-50%, 6px); }}
  .overview-item:hover .letter-tooltip, .overview-trigger:focus + .letter-tooltip {{ transform: translate(-50%, 0); }}
  .chart-heading {{ align-items: flex-start; flex-direction: column; gap: 4px; }}
  .chart {{ max-height: 55vh; }} .slide-content {{ overflow: auto; max-height: calc(100vh - 100px); }}
  .strategy-tables, .strategy-highlights {{ grid-template-columns: 1fr; }}
  .strategy-highlights {{ gap: 8px; }}
  .strategy-panel th, .strategy-panel td {{ padding: 6px 4px; }}
  .turn-row {{ grid-template-columns: 72px minmax(40px, 1fr) 42px; gap: 8px; }}
}}
@media (max-height: 700px) and (min-width: 701px) {{
  .slide {{ align-items: start; padding-top: 82px; padding-bottom: 24px; }}
  h1 {{ margin: 14px 0; font-size: clamp(3rem, 7vw, 5rem); }}
  .overview {{ margin: 20px 0 16px; }}
  .position-slide .top-five {{ margin: 18px 0; }}
  .position-slide .chart {{ max-height: 55vh; }}
}}
@media print {{
  .deck {{ height: auto; overflow: visible; }}
  .slide {{ min-height: 100vh; break-after: page; print-color-adjust: exact; -webkit-print-color-adjust: exact; }}
}}
</style>
</head>
<body>
<nav class="findings-nav" aria-label="Research findings">
<span class="findings-label">WORDLE DATA LAB</span>
{finding_buttons}
</nav>
<main class="deck" id="deck">
{"".join(slides)}
</main>
<script>
const deck = document.getElementById('deck');
const slides = Array.from(document.querySelectorAll('.slide'));
const findingButtons = Array.from(document.querySelectorAll('.finding-button'));
let current = 0;
function goTo(index) {{
  current = Math.max(0, Math.min(index, slides.length - 1));
  slides[current].scrollIntoView({{ behavior: 'smooth' }});
}}
findingButtons.forEach(button => {{
    button.addEventListener('click', () => goTo(Number(button.dataset.slideIndex)));
}});
function updateFindingButton() {{
    findingButtons.forEach(button => {{
        if (Number(button.dataset.slideIndex) === current) {{
            button.setAttribute('aria-current', 'location');
        }} else {{
            button.removeAttribute('aria-current');
        }}
    }});
}}
updateFindingButton();
document.addEventListener('keydown', event => {{
  if (['ArrowRight', 'PageDown', ' '].includes(event.key)) {{ event.preventDefault(); goTo(current + 1); }}
  if (['ArrowLeft', 'PageUp'].includes(event.key)) {{ event.preventDefault(); goTo(current - 1); }}
}});
let scrollTimer;
deck.addEventListener('scroll', () => {{
  clearTimeout(scrollTimer);
  scrollTimer = setTimeout(() => {{
    const nearest = slides.reduce((best, slide, index) =>
      Math.abs(slide.getBoundingClientRect().top) < Math.abs(slides[best].getBoundingClientRect().top) ? index : best, 0);
    current = nearest;
        updateFindingButton();
  }}, 80);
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
    RESULTS_DIR.mkdir(exist_ok=True)
    OUTPUT_FILE.write_text(
        render_deck(data, rankings, simulation, word_count),
        encoding='utf-8',
    )
    print(f'Visual deck saved to {OUTPUT_FILE.relative_to(ROOT)}')

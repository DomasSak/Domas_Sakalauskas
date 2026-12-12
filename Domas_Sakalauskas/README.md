# Football Analysis Hub

A personal dashboard for a football club analyst. It turns the match exports of the club's tagging system into season statistics, visualisations and opposition scouting, all in one local dashboard.

## Question

How can one analyst get **reliable** season statistics, readable visuals and opposition scouting from the club's tagged match data?

## Data

| Source | What | How to get it |
| --- | --- | --- |
| Club tagging system | One JSON export per match: team and player statistics, every tagged event with coordinates, substitutions | Exported by hand from the club's system (login required, not public). Real exports go in `data/raw/` |
| `data/raw/example.json` | **Anonymised** example match (fake player, club and opponent names, dates and jersey numbers) | Included in this repository, so everything can be tried without the real data |
| lietuvosfutbolas.lt | Public league pages (fixtures, match events, lineups, squad) of one opponent at a time, league games only | Downloaded by `scripts/opposition_scrape.py`; raw HTML is cached locally |

Real exports, the processed tables and scraped pages contain real names, so they are **git-ignored** (`data/processed/`, everything in `data/raw/` except `example.json`).

## How to run

Tested with Python 3.13. Run all commands from this folder.

### **1. Install (once)**

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # includes requests and beautifulsoup4 for the scraper
```

### **2. Import a match into CSV tables**

Try it with the example match:

```bash
python scripts/import_game.py data/raw/example.json --no-prompt
```

With a real export (it asks home/away, competition and optional position changes; importing the same game again replaces it):

```bash
python scripts/import_game.py path/to/game.json
```

The importer writes the tables to `data/processed/` and copies the original JSON to `data/raw/`.
Note: the example has the same game id as a real match, so do not import it into a folder that already holds real games. Use a fresh clone, or add `--data-dir` with another folder.

### **3. Start the dashboard**

```bash
python -m streamlit run ui/app.py
```

### **4. Optional: opposition data (needs internet)**

Open the opponent's team page on lietuvosfutbolas.lt and copy the club id (the number at the end of the club URL) and the league id (`cid=...` in the URL). Then, for the whole season:

```bash
python scripts/opposition_scrape.py --club 29188 --competition 23383524 \
    --club-url "https://lietuvosfutbolas.lt/klubai/fk-nevezis-29188/?cid=23383524" --all
```

| Option | Meaning |
| --- | --- |
| `--club` | club id from the URL (required) |
| `--competition` | league id, the `cid=` value (required); only games of this league are stored |
| `--club-url` or `--club-slug` | team page URL (easiest) or the slug from it |
| `--all` | every finished league game of the season |
| `--last N` | only the latest N league games (default 10) |
| `--delay` | seconds between requests (default 2) |

Running it again is safe: finished matches are cached and not downloaded twice, and rows are updated by key instead of duplicated. If the parser or the tables change, run the same command again and the cached pages are re-read without any new download.

Then open **Opposition** in the dashboard and pick the club.

## What is in the dashboard

- **Overview:** results, goals, xG per game.
- **Team stats:** season averages (ours vs opponent) and a game-by-game table with "compare to average" colouring.
- **Player stats:** season overview (per 90, per game or total) and one player game by game.
- **Visuals:** a folder of plug-in graphs (`ui/visuals/`; one file per graph, found automatically). The first one is a **shot map** (team or player, one game or many, PNG download).
- **Opposition:** scouting of one opponent from public league data, for the last 5 / 10 games or the whole season, in four tabs:
  - *Overview:* form as small W / D / L chips (gold = win, grey = draw, black = loss), home/away record, goals scored and conceded by 15-minute period, discipline table (yellow/red cards, optional "ban after N yellows" rule).
  - *Squad and lineups:* a colour matrix of lineups game by game (gold = starter, cyan = came on, charcoal = bench, light grey = not in the squad; each cell still shows S / ↑ / ↓ and minutes; columns for games, starts, sub appearances and minutes), the typical eleven, rotation between games, bench usage, and substitution timing.
  - *Games:* every game with score, scorers, cards and substitutions.
  - *Our games against them:* our own results against the opponent, linked through `club_map.csv`. One opponent can have several spellings in our matches table, so several names can be linked (accents and "FK/FC" prefixes are ignored).

## Project structure

```bash
.streamlit/
  config.toml        app theme (colours, font)
data/raw/            original exports (only example.json is committed)
data/processed/      CSV tables written by the importer (git-ignored)
  opposition/        opp_matches / opp_lineups / opp_events / opp_squad / club_map .csv, cache/ (raw HTML)
scripts/
  game_parser.py     JSON -> tables (pure parsing)
  import_game.py     importer / updates the season database
  opposition_scrape.py   downloads pages politely, upserts the CSVs (the only file that touches the network)
  opposition_parser.py   HTML -> pandas tables (pure parsing, no network)
ui/
  app.py             Streamlit pages
  hub_tables.py      all table maths (pure pandas)
  opposition_tables.py   opposition table maths (pure pandas)
  opposition_page.py     opposition page (drawing only)
  visuals/           theme, data helpers and one file per graph
```

Data flow: club export (JSON) -> `import_game.py` -> CSV tables -> dashboard. Opposition: lietuvosfutbolas.lt -> `opposition_scrape.py` (+ `opposition_parser.py`) -> CSV tables -> dashboard. The dashboard only reads the tables.

## Results

What the hub gives the analyst:
 
- **Reliable season statistics** for the team and every player, matching the club system's own tables, with percentages correct over a whole season.
- **Visuals** such as a shot map for a team or player, for one game or many, ready to download as a PNG.
- **Opposition scouting from public data, in one command.** One call to `opposition_scrape.py` turns a club's whole season on lietuvosfutbolas.lt into CSV tables, and the dashboard then shows:
  - form, home and away record, and when the opponent scores and concedes (15-minute blocks);
  - who starts, who comes off the bench and how rotation works, in a colour lineup matrix game by game, with the typical eleven;
  - when the opponent makes its 1st, 2nd and 3rd substitution, as median, earliest and latest, and as a boxplot with every substitution visible;
  - scorers, cards and discipline, including cards shown after the final whistle;
  - our own results against that opponent, even when the club is spelled differently in our data.
- **Re-runnable and safe to keep up to date.** Pages are cached and rows are updated by key, so running the scraper again after a new round adds only the new games, and a match page that cannot be read is skipped and listed instead of stopping the run.
- **One consistent view of data from different tagging versions.** The differences between versions are handled (older versions divide pass accuracy by all passes, the newest by all passes minus `ball_lost_other`) and numbers with no recoverable formula are marked with `~`.
- **Respectful data collection.** The scraper checks `robots.txt`, waits between requests, stops if the site refuses, and never downloads a finished match twice. The data is public, but it contains player names, so it is for personal club analysis, is git-ignored, and the league (LFF) can be asked before anything is shared. This is not legal advice.
- **A club-styled, extendable app.** One theme file controls the look, each graph is one plug-in file in `ui/visuals/`, and table maths is separated from the pages, so new graphs and tables can be added without touching the rest.

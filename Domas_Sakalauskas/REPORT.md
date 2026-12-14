# Football Analysis Hub: report

**Author:** Domas Sakalauskas

## Question

How can one analyst get **reliable** season statistics, readable visuals and opposition scouting from the club's tagged match data?

## Data

- **Club tagging system:** one JSON export per match (team and player statistics, every tagged event with coordinates, substitutions). It needs a login, so the real exports are private. An anonymised example match (`data/raw/example.json`) is included so the project can be tried without them.
- **lietuvosfutbolas.lt:** public league pages (fixtures, match events, lineups, squad) used for opposition analysis, league games only.

Real exports, processed tables and scraped pages contain real names, so they are git-ignored.

## Method

The project is a local Streamlit dashboard with three layers, each kept separate so it can be checked on its own:

1. **Parse:** `game_parser.py` turns a match JSON into CSV tables, and `opposition_parser.py` turns saved league-site pages into tables. Both are pure parsing, with no network and no dashboard code.
2. **Store:** `import_game.py` adds a match to the season database (importing a game again replaces it). `opposition_scrape.py` downloads a club's season, checks `robots.txt`, waits between requests, caches every page and updates rows by key, so it can be re-run safely.
3. **Show:** table maths is in pandas files (`hub_tables.py`, `opposition_tables.py`), and the Streamlit pages only draw. Graphs are plug-ins in `ui/visuals/`, one file each, sharing one theme.

Percentages are recalculated from summed counts, never averaged. For example, 90% on 10 passes and 50% on 90 passes is 54/100 = 54%, not 70%.

## Results

- **Reliable season statistics:** the importer reproduces the club system's own team stats, player stats, substitutions and sequences for a compared game, and season percentages are correct over many games.
- **Visuals:** a shot map for a team or a player, for one game or many, downloadable as a PNG.
- **Opposition scouting from one command:** for a chosen opponent the dashboard shows form, home and away record, goals by minute, a colour lineup matrix game by game, the typical eleven, substitution timing (median, earliest, latest and a boxplot of every substitution), scorers, cards, and our own results against them.
- **One dashboard in the club's colours,** updated by importing a match or re-running the scraper.
- **Example of dashboard:**
![Example of team's stats tab](images/team_stats_tab.png)

## Findings about the data

- The club system defines percentages differently between tagging versions, and some have no recoverable formula. These are marked with `~` in the tables.
- Opponent shot totals do not add up in the system, and pitch coordinates are mirrored depending on half and venue. Both are handled in the shot map.
- The public site lists own goals under the player who scored them, shows no minute for cards after the final whistle, and has no positions. The scraper and parser handle the first two, and no formation is shown.

## Limits and next steps

Only a handful of own games are imported so far, shot outcomes are read from tag names, and events have no per-shot xG. The opposition parser depends on the site's current HTML. Next steps: import more of the season and add further visuals as plug-ins.

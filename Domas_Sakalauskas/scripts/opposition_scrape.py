"""Fetch a club's recent league matches from lietuvosfutbolas.lt and store them as CSVs.

Run from the project root:

    python scripts/opposition_scrape.py --club 29188 --competition 23383524 --last 10
    Example: python scripts/opposition_scrape.py --club 29188 --competition 23383524 --club-url "https://lietuvosfutbolas.lt/klubai/fk-nevezis-29188/?cid=23383524" --all

Needs:  pip install requests beautifulsoup4 pandas
Data:   data/processed/opposition/*.csv  (+ .../cache/ with the raw HTML pages)

Polite by design: checks robots.txt, waits between requests, identifies itself,
and never downloads a finished match twice (raw HTML is cached).
"""
import argparse
import sys
import time
import urllib.robotparser
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opposition_parser as parser  # noqa: E402

BASE = "https://lietuvosfutbolas.lt"
USER_AGENT = "Football-scouting-project (personal analysis; low volume)"
MAX_FIXTURE_PAGES = 5


# table name -> columns that identify a row (used for upsert)
CSV_KEYS = {
    "opp_matches": ["match_id"],
    "opp_lineups": ["match_id", "player_id"],
    "opp_events": None,  # replaced per match_id, rows have no natural key
    "opp_squad": ["club_id", "season", "player_id"],
}


class Fetcher:
    """Downloads pages with a delay between requests and an on-disk cache."""

    def __init__(self, cache_dir, delay):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.delay = delay
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self._last = 0.0
        self.robots = urllib.robotparser.RobotFileParser()
        self.robots.set_url(BASE + "/robots.txt")
        try:
            self.robots.read()
        except Exception as exc:  # robots.txt unreachable: carry on, but say so
            print(f"  warning: could not read robots.txt ({exc})")
            self.robots = None

    def allowed(self, url):
        return self.robots is None or self.robots.can_fetch(USER_AGENT, url)

    def get(self, url, cache_name=None):
        """Return the HTML text. If cache_name is given, use and fill the cache."""
        path = self.cache_dir / cache_name if cache_name else None
        if path and path.exists():
            return path.read_text(encoding="utf-8")
        if not self.allowed(url):
            raise SystemExit(f"robots.txt does not allow fetching {url}. Stopping.")
        wait = self.delay - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        for attempt in range(3):
            try:
                resp = self.session.get(url, timeout=30)
                self._last = time.time()
                if resp.status_code == 200:
                    resp.encoding = "utf-8"
                    if path:
                        path.write_text(resp.text, encoding="utf-8")
                    return resp.text
                print(f"  HTTP {resp.status_code} for {url}")
                if resp.status_code in (403, 429):  # blocked or rate limited: do not push
                    raise SystemExit("The site is refusing requests. Stopping; try later.")
            except requests.RequestException as exc:
                print(f"  network error ({exc}), attempt {attempt + 1}/3")
            time.sleep(5 * (attempt + 1))
        raise RuntimeError(f"Could not fetch {url}")


def upsert(data_dir, name, new, replace_by=None):
    """Merge new rows into data/opposition/<name>.csv.

    replace_by: columns whose values in `new` mark the rows to drop first
    (default: the table's key columns).
    """
    if new is None or new.empty:
        return
    path = Path(data_dir) / f"{name}.csv"
    keys = replace_by or CSV_KEYS[name]
    if path.exists():
        old = pd.read_csv(path)
        if keys:
            drop = old.merge(new[keys].drop_duplicates(), on=keys, how="left", indicator=True)
            old = old[(drop["_merge"] == "left_only").to_numpy()]
        new = pd.concat([old, new], ignore_index=True)
    new.to_csv(path, index=False)


def update_club_map(data_dir, clubs):
    """Add the analysed club to club_map.csv. Fill our_opponent_slug by hand once."""
    path = Path(data_dir) / "club_map.csv"
    new = pd.DataFrame(clubs, columns=["club_id", "site_name"]).drop_duplicates("club_id")
    new["our_opponent_slug"] = ""
    if path.exists():
        old = pd.read_csv(path, dtype={"our_opponent_slug": str}).fillna("")
        new = new[~new["club_id"].isin(old["club_id"])]
        new = pd.concat([old, new], ignore_index=True)
    new.to_csv(path, index=False)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--club", type=int, required=True, help="club id from the URL, e.g. 29188")
    ap.add_argument("--club-slug", default=None,
                    help="club slug from the URL, e.g. fk-nevezis (not needed if --club-url is given)")
    ap.add_argument("--club-url", default=None, help="full team page URL (easiest: paste it)")
    ap.add_argument("--competition", type=int, required=True,
                    help="league id (the cid=... in the URL), e.g. 23383524")
    ap.add_argument("--last", type=int, default=10, help="how many latest league games")
    ap.add_argument("--all", action="store_true", help="whole season: every finished league game (ignores --last)")
    ap.add_argument("--delay", type=float, default=2.0, help="seconds between requests")
    ap.add_argument("--data-dir", default=None, help="default: <project>/data/processed/opposition")
    args = ap.parse_args()
    if args.all:
        args.last = None

    root = Path(__file__).resolve().parent.parent
    data_dir = Path(args.data_dir) if args.data_dir else root / "data" / "processed" / "opposition"
    data_dir.mkdir(parents=True, exist_ok=True)
    fetcher = Fetcher(data_dir / "cache", args.delay)

    team_url = args.club_url or f"{BASE}/klubai/{args.club_slug}-{args.club}/?cid={args.competition}"
    if not args.club_url and not args.club_slug:
        ap.error("give --club-url (or --club-slug)")
    print(f"Team page: {team_url}")

    # 1. team page: squad, standings, first page of fixtures (always fresh, never cached)
    html = fetcher.get(team_url)
    team = parser.parse_team_page(html)
    upsert(data_dir, "opp_squad", team["squad"])
    fixtures = [team["fixtures"]]

    def finished_league(frames):
        df = pd.concat(frames, ignore_index=True).drop_duplicates("match_id")
        df = df[(df["competition_id"] == args.competition) & df["home_goals"].notna()]
        return df.sort_values(["date", "time"], ascending=False)

    # 2. more fixture pages until we have enough finished league games
    page = 1
    while (args.last is None or len(finished_league(fixtures)) < args.last) and page < MAX_FIXTURE_PAGES:
        page += 1
        url = f"{team_url}&pg={page}&tab=fixtures"
        extra = parser.parse_fixtures(fetcher.get(url))
        if extra.empty:
            break
        fixtures.append(extra)
    todo = finished_league(fixtures)
    if args.last:
        todo = todo.head(args.last)
    print(f"{len(todo)} finished league games selected")

    # 3. match pages (cached forever: a finished match never changes)
    all_clubs, failed = [], []
    for i, row in enumerate(todo.itertuples(), 1):
        cached = (data_dir / "cache" / f"match_{row.match_id}.html").exists()
        print(f"[{i}/{len(todo)}] {row.date} {row.home_name} {row.home_goals}:{row.away_goals} "
              f"{row.away_name}" + ("  (cached)" if cached else ""))
        url = row.url if row.url.startswith("http") else BASE + row.url
        match_html = fetcher.get(url, cache_name=f"match_{row.match_id}.html")
        try:
            parsed = parser.parse_match(match_html, row.match_id)
        except Exception as exc:  # one odd page must not stop a whole-season run
            print(f"  !! could not read match {row.match_id} ({exc!r}); skipped. "
                  f"Saved page: {data_dir / 'cache' / f'match_{row.match_id}.html'}")
            failed.append((row.match_id, row.date, row.home_name, row.away_name))
            continue
        upsert(data_dir, "opp_matches", parsed["matches"])
        # lineups: only the club we analyse, not the team it played against
        upsert(data_dir, "opp_lineups", parsed["lineups"].query("club_id == @args.club"))
        upsert(data_dir, "opp_events", parsed["events"], replace_by=["match_id"])
        all_clubs += [(args.club, row.home_name if row.home_club_id == args.club else row.away_name)]

    update_club_map(data_dir, all_clubs)
    print(f"Done. CSV files are in {data_dir}")
    if failed:
        print(f"\n{len(failed)} match(es) could not be read and were skipped:")
        for mid, date, home, away in failed:
            print(f"  {mid}  {date}  {home} - {away}")
        print("Send me the saved page of one of them (path shown above) and I will fix the parser. "
              "Run the same command again afterwards: matches already stored are not downloaded again.")


if __name__ == "__main__":
    main()

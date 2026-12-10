"""Parse lietuvosfutbolas.lt pages: HTML text -> pandas tables.

Pure parsing: no network, no file I/O (same idea as game_parser.py).
Uses numeric ids from the links (club, player, match) as keys, never names.
"""
import re
import warnings

import pandas as pd
from bs4 import BeautifulSoup

POSITION_GROUPS = {
    "Vartininkai": "GK",
    "Gynėjai": "DEF",
    "Saugai": "MID",
    "Puolėjai": "FWD",
}
# td class on the "Rungtynių eiga" tab -> our event type
EVENT_TYPES = {
    "goal": "goal",
    "penalty": "goal",
    "own_goal": "goal",  # listed in the column of the player who scored it, but counts for the other team
    "yellow": "yellow",
    "second_yellow": "second_yellow",
    "red": "red",
    "substitution": "sub",
}
# li class in the protocol that means the player left the pitch
LEFT_PITCH = {"substitutionOut", "second_yellow", "red"}


def _soup(html):
    return BeautifulSoup(html, "html.parser")


def _clean(text):
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ")).strip()


def _id_from_href(href):
    """'/zaidejai/robertas-granauskas-5158/' -> 5158 (clubs and matches too)."""
    m = re.search(r"-(\d+)/?(?:\?|$)", href or "")
    return int(m.group(1)) if m else None


def _cid_from_href(href):
    m = re.search(r"cid=(\d+)", href or "")
    return int(m.group(1)) if m else None


def _minute(text):
    """"90'+4'" or "90+2" -> (90, 4)."""
    m = re.search(r"(\d+)'?\s*(?:\+\s*(\d+))?", text or "")
    if not m:
        return None, 0
    return int(m.group(1)), int(m.group(2) or 0)


def _int(text):
    """'-' or '' -> 0, '+48' -> 48."""
    text = _clean(text)
    return int(text) if re.fullmatch(r"[+-]?\d+", text) else 0


def _season(text):
    m = re.search(r"(\d{4})", text or "")
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- match page

def parse_match(html, match_id):
    """Returns {"matches", "lineups", "events"} DataFrames for one match page."""
    soup = _soup(html)

    # header
    h2 = soup.select_one(".matchData h2")
    competition = _clean(h2.span.get_text())
    round_m = re.search(r"(\d+)", _clean(h2.get_text()).replace(competition, "", 1))
    club1 = soup.select_one(".matchData .club1 a")
    club2 = soup.select_one(".matchData .club2 a")
    home_id = _id_from_href(club1["href"])
    away_id = _id_from_href(club2["href"])
    when = re.search(
        r"(\d{2})-(\d{2})-(\d{4})\s+(\d{2}:\d{2})",
        _clean(soup.select_one(".matchData .line2 h4").get_text()),
    )
    stadium = soup.select_one(".matchData .line2 h5")
    attendance = referee = None
    for li in soup.select("ul.officials li"):
        text = _clean(li.get_text())
        if text.startswith("Žiūrovai") and li.b:
            attendance = _int(li.b.get_text()) or None
        if text.startswith("Teisėjas") and li.b:
            referee = _clean(li.b.get_text())

    # events tab
    events = []
    for tr in soup.select("table.matchprogress tr"):
        if "separator" in (tr.get("class") or []):
            continue
        tds = tr.find_all("td", recursive=False)
        if len(tds) != 3:
            continue
        minute, added = _minute(tds[1].get_text())
        for side, td in (("home", tds[0]), ("away", tds[2])):
            classes = td.get("class") or []
            if not classes:
                continue
            raw = classes[0]
            own_goal = raw == "own_goal"
            credited = ("away" if side == "home" else "home") if own_goal else side  # who gets the goal
            links = td.find_all("a")
            score = re.search(r"\d+:\d+", td.get_text())
            events.append({
                "match_id": match_id,
                "club_id": home_id if credited == "home" else away_id,
                "side": credited,
                "minute": minute,
                "added_time": added,
                # unknown classes are kept as they are, so nothing is lost silently
                "type": EVENT_TYPES.get(raw, raw),
                "is_penalty": raw == "penalty",
                "is_own_goal": own_goal,
                # sub: first link = player coming on, second = player going off
                "player_id": _id_from_href(links[0]["href"]) if links else None,
                "player_off_id": (
                    _id_from_href(links[1]["href"])
                    if raw == "substitution" and len(links) > 1 else None
                ),
                "score_after": score.group(0) if raw in ("goal", "penalty", "own_goal") and score else None,
            })
    events = pd.DataFrame(events, columns=[
        "match_id", "club_id", "side", "minute", "added_time", "type",
        "is_penalty", "is_own_goal", "player_id", "player_off_id", "score_after",
    ])

    # full time = 90 + longest stoppage time seen at minute 90
    stoppage = events.loc[events["minute"] == 90, "added_time"]
    full_time = 90 + (int(stoppage.max()) if len(stoppage) else 0)

    # minutes taken from the events tab, used when the protocol shows an event without a minute
    came_at, left_at = {}, {}
    for e in events.itertuples():
        if pd.isna(e.minute):
            continue
        t = int(e.minute) + int(e.added_time)
        if e.type == "sub":
            if pd.notna(e.player_id):
                came_at[int(e.player_id)] = t
            if pd.notna(e.player_off_id):
                left_at[int(e.player_off_id)] = t
        elif e.type in ("red", "second_yellow") and pd.notna(e.player_id):
            left_at.setdefault(int(e.player_id), t)

    # protocol tab
    lineups = []
    coaches = {"home": None, "away": None}
    section = "start"
    for tr in soup.select("table.teams tr"):
        classes = tr.get("class") or []
        if "subtitle" in classes:
            section = "coach" if _clean(tr.get_text()).startswith("Trener") else "bench"
            continue
        tds = tr.find_all("td", recursive=False)
        if len(tds) != 5:
            continue
        if section == "coach":
            coaches["home"] = _clean(tds[0].get_text()) or None
            coaches["away"] = _clean(tds[4].get_text()) or None
            continue
        for side, ptd, ntd in (("home", tds[0], tds[1]), ("away", tds[4], tds[3])):
            a = ptd.find("a")
            if a is None:  # empty slot, shown as "-"
                continue
            raw_name = _clean(a.get_text())
            started = section == "start"
            minute_in = 0 if started else None
            minute_out = None
            pid = _id_from_href(a["href"])
            for li in ptd.select("ul.events li"):
                kind = (li.get("class") or [""])[0]
                if kind != "substitutionIn" and kind not in LEFT_PITCH:
                    continue
                m, added = _minute(li.get_text())
                if m is not None:
                    t = m + added
                else:  # no minute in the protocol: use the events tab
                    t = (came_at if kind == "substitutionIn" else left_at).get(pid)
                    if t is None:
                        # a card shown after the final whistle has no minute: he played to the end, nothing to record
                        if kind == "substitutionIn" or kind == "substitutionOut":
                            warnings.warn(f"match {match_id}: no minute for '{kind}' of {raw_name}; ignored")
                        continue
                if kind == "substitutionIn":
                    minute_in = t
                else:
                    minute_out = t
            if minute_in is None:
                minutes = 0  # unused substitute
            else:
                minutes = (minute_out if minute_out is not None else full_time) - minute_in
            lineups.append({
                "match_id": match_id,
                "club_id": home_id if side == "home" else away_id,
                "side": side,
                "player_id": pid,
                "player_name": re.sub(r"\s*\([GC]\)", "", raw_name),
                "shirt_no": _int(ntd.get_text()) or None,
                "started": started,
                "is_gk": "(G)" in raw_name,
                "is_captain": "(C)" in raw_name,
                "minute_in": minute_in,
                "minute_out": minute_out,
                "minutes_played": minutes,
            })
    lineups = pd.DataFrame(lineups)
    for col in ("player_id", "shirt_no", "minute_in", "minute_out"):
        lineups[col] = lineups[col].astype("Int64")
    for col in ("player_id", "player_off_id"):
        events[col] = events[col].astype("Int64")

    matches = pd.DataFrame([{
        "match_id": match_id,
        "competition_id": _cid_from_href(club1["href"]),
        "competition": competition,
        "season": _season(competition),
        "round": int(round_m.group(1)) if round_m else None,
        "date": f"{when.group(3)}-{when.group(2)}-{when.group(1)}" if when else None,
        "time": when.group(4) if when else None,
        "home_club_id": home_id,
        "home_name": _clean(club1.get_text()),
        "away_club_id": away_id,
        "away_name": _clean(club2.get_text()),
        "home_goals": _int(soup.select_one(".matchData .res1").get_text()),
        "away_goals": _int(soup.select_one(".matchData .res2").get_text()),
        "stadium": _clean(stadium.get_text()) if stadium else None,
        "attendance": attendance,
        "referee": referee,
        "home_coach": coaches["home"],
        "away_coach": coaches["away"],
        "full_time": full_time,
    }])
    return {"matches": matches, "lineups": lineups, "events": events}


# ---------------------------------------------------------------- team page

def parse_fixtures(html):
    """Rows of the fixtures table (works on the team page and on ?tab=fixtures&pg=N)."""
    rows = []
    for tr in _soup(html).select("table.fixtures tr[data-id]"):
        tds = tr.find_all("td", recursive=False)
        home_a, away_a = tds[2].find("a"), tds[3].find("a")
        res1, res2 = tds[4].select_one(".res1"), tds[4].select_one(".res2")
        link = tds[4].find("a")
        rows.append({
            "match_id": int(tr["data-id"]),
            "url": link["href"] if link else f"/rungtynes/{int(tr['data-id'])}/",
            "date": _clean(tds[0].select_one(".date").get_text()),
            "time": _clean(tds[0].select_one(".time").get_text()),
            "competition": _clean(tds[1].get_text()),
            "competition_id": _cid_from_href(home_a["href"]),
            "home_club_id": _id_from_href(home_a["href"]),
            "home_name": home_a.get("title") or _clean(home_a.get_text()),
            "away_club_id": _id_from_href(away_a["href"]),
            "away_name": away_a.get("title") or _clean(away_a.get_text()),
            # empty for games not played yet
            "home_goals": int(res1.get_text()) if res1 else None,
            "away_goals": int(res2.get_text()) if res2 else None,
        })
    df = pd.DataFrame(rows)
    for col in ("home_goals", "away_goals"):
        if col in df:
            df[col] = df[col].astype("Int64")
    return df


def parse_team_page(html):
    """Returns {"squad", "standings", "fixtures"} for a club page."""
    soup = _soup(html)
    season = _season(_clean(soup.select_one(".clubHeader h3").get_text()).split("Sezonas")[-1])

    # squad: season totals per player, grouped by line
    box = soup.select_one("div[data-id^=playerslist]")
    ids = re.search(r"playerslist_new_(\d+)_(\d+)", box["data-id"])
    club_id, competition_id = int(ids.group(1)), int(ids.group(2))
    squad, group = [], None
    for tr in box.select("table.playerslist tr"):
        if "th1" in (tr.get("class") or []):
            group = POSITION_GROUPS.get(_clean(tr.get_text()), "Other")
            continue
        if not tr.get("data-id"):
            continue
        tds = tr.find_all("td")
        squad.append({
            "club_id": club_id,
            "season": season,
            "player_id": int(tr["data-id"]),
            "player_name": _clean(tds[0].get_text()),
            "position_group": group,
            "games": _int(tds[1].get_text()),
            "minutes": _int(tds[2].get_text()),
            "goals": _int(tds[3].get_text()),
            "yellow": _int(tds[4].get_text()),
            "red": _int(tds[5].get_text()),
        })

    # league table
    standings = []
    for tr in soup.select("table.rankings tr[data-id]"):
        tds = tr.find_all("td")
        standings.append({
            "competition_id": competition_id,
            "season": season,
            "club_id": int(tr["data-id"]),
            "position": _int(tds[0].get_text().rstrip(".")),
            "club_name": _clean(tds[1].get_text()),
            "played": _int(tds[2].get_text()),
            "won": _int(tds[3].get_text()),
            "drawn": _int(tds[4].get_text()),
            "lost": _int(tds[5].get_text()),
            "goals_for": _int(tds[6].get_text()),
            "goals_against": _int(tds[7].get_text()),
            "goal_diff": _int(tds[8].get_text()),
            "points": _int(tds[9].get_text()),
        })

    return {
        "squad": pd.DataFrame(squad),
        "standings": pd.DataFrame(standings),
        "fixtures": parse_fixtures(html),
    }
"""Pure pandas logic for the Opposition page (no Streamlit in this file).

The input tables come from scripts/opposition_scrape.py (data/processed/opposition/*.csv).
They can hold several clubs and games of those clubs' opponents, so every function takes the
club id of the team being analysed and a `cm` table (that club's games, see club_matches).
Never assume that all rows in a file belong to the club you are looking at.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

import pandas as pd

GROUP_ORDER = {"GK": 0, "DEF": 1, "MID": 2, "FWD": 3, "Other": 4, "?": 5}
GROUP_LABEL = {"GK": "Goalkeeper", "DEF": "Defender", "MID": "Midfielder", "FWD": "Forward", "Other": "Other", "?": "?"}
# (label, last minute of the period). Stoppage time counts into its half: 45+2 -> 31-45+, 90+4 -> 76-90+.
PERIODS = [("1-15", 15), ("16-30", 30), ("31-45+", 45), ("46-60", 60), ("61-75", 75), ("76-90+", 10_000)]
CARD_LABEL = {"yellow": "Yellow", "second_yellow": "2nd yellow", "red": "Red"}
RESULT_ICON = {"W": "🟩", "D": "🟨", "L": "🟥", "?": "⬜"}


# ----------------------------------------------------------------------------- small helpers
def prepare_matches(m: pd.DataFrame) -> pd.DataFrame:
    m = m.copy()
    if not m.empty:
        m["date"] = pd.to_datetime(m["date"])
    return m


def period_of(minute) -> str | None:
    if pd.isna(minute):
        return None
    for label, last in PERIODS:
        if minute <= last:
            return label
    return PERIODS[-1][0]


def fmt_minute(minute, added=0) -> str:
    if pd.isna(minute):
        return "?"
    out = f"{int(minute)}"
    if pd.notna(added) and int(added) > 0:
        out += f"+{int(added)}"
    return out + "'"


def fmt_stored(minute) -> str:
    """A stored minute (stoppage time added to 90) as text: 94 -> 90+4'."""
    minute = int(minute)
    return f"90+{minute - 90}'" if minute > 90 else f"{minute}'"


def _result(gf, ga) -> str:
    if pd.isna(gf) or pd.isna(ga):
        return "?"
    return "W" if gf > ga else "L" if gf < ga else "D"


def _ordinal(n: int) -> str:
    return {1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th")


def player_names(lineups: pd.DataFrame, squad: pd.DataFrame) -> dict:
    names: dict = {}
    for df in (lineups, squad):  # the squad table (read last) wins
        if not df.empty:
            names.update(dict(zip(df["player_id"], df["player_name"])))
    return names


def player_groups(lineups: pd.DataFrame, squad: pd.DataFrame) -> dict:
    """player_id -> GK/DEF/MID/FWD/Other. The site gives lines only (no exact positions)."""
    groups: dict = {}
    if not squad.empty:
        groups.update(dict(zip(squad["player_id"], squad["position_group"])))
    if not lineups.empty:
        for pid in lineups.loc[lineups["is_gk"].astype(bool), "player_id"].unique():
            groups[pid] = "GK"
    return groups


def _squad(squad: pd.DataFrame, club_id: int, season=None) -> pd.DataFrame:
    if squad.empty:
        return squad
    s = squad[squad["club_id"] == club_id]
    if season is not None and not s.empty:
        s = s[s["season"] == season]
    return s


def _club_lineups(lineups: pd.DataFrame, cm: pd.DataFrame, club_id: int) -> pd.DataFrame:
    if lineups.empty or cm.empty:
        return lineups.iloc[0:0].copy()
    return lineups[(lineups["club_id"] == club_id) & lineups["match_id"].isin(cm["match_id"])].copy()


def _club_events(events: pd.DataFrame, cm: pd.DataFrame, club_id: int | None = None, types=None) -> pd.DataFrame:
    """Events of the games in cm. club_id=None -> both teams.

    club_id is the club that GETS the event; for an own goal that is the club that benefits.
    """
    if events.empty or cm.empty:
        e = events.iloc[0:0]
    else:
        e = events[events["match_id"].isin(cm["match_id"])]
        if club_id is not None:
            e = e[e["club_id"] == club_id]
        if types is not None:
            e = e[e["type"].isin(types)]
    e = e.copy()
    for col in ("is_penalty", "is_own_goal"):  # files written by an older scraper have no is_own_goal
        e[col] = e[col].fillna(False).astype(bool) if col in e else False
    return e


def match_labels(cm: pd.DataFrame) -> dict:
    """Column header per game: 'Opponent (H)'; the date is added only if that repeats."""
    labels = {m: f"{o} ({'H' if v == 'home' else 'A'})" for m, o, v in zip(cm["match_id"], cm["opponent"], cm["venue"])}
    dates = dict(zip(cm["match_id"], pd.to_datetime(cm["date"]).dt.strftime("%d %b")))
    dup = pd.Series(labels).duplicated(keep=False)
    for m in labels:
        if dup[m]:
            labels[m] += f" {dates[m]}"
    dup = pd.Series(labels).duplicated(keep=False)  # same opponent on the same day: add the match id
    for m in labels:
        if dup[m]:
            labels[m] += f" #{m}"
    return labels


# ----------------------------------------------------------------------------- clubs and games
def available_clubs(matches: pd.DataFrame, lineups: pd.DataFrame) -> list[tuple[int, str]]:
    """Clubs we have lineups for (= the ones that were scraped), as (club_id, name)."""
    out = []
    for cid in lineups["club_id"].dropna().unique():
        cid = int(cid)
        m = matches[(matches["home_club_id"] == cid) | (matches["away_club_id"] == cid)].sort_values("date")
        if m.empty:
            name = str(cid)
        else:
            last = m.iloc[-1]
            name = last["home_name"] if last["home_club_id"] == cid else last["away_name"]
        out.append((cid, name))
    return sorted(out, key=lambda r: r[1].lower())


def club_matches(matches: pd.DataFrame, club_id: int, season=None, n: int | None = None) -> pd.DataFrame:
    """The club's games from ITS point of view, oldest -> newest (last n if given)."""
    m = matches[(matches["home_club_id"] == club_id) | (matches["away_club_id"] == club_id)].copy()
    if season is not None:
        m = m[m["season"] == season]
    if m.empty:
        return m
    home = m["home_club_id"] == club_id
    m["venue"] = home.map({True: "home", False: "away"})
    m["opponent_id"] = m["away_club_id"].where(home, m["home_club_id"])
    m["opponent"] = m["away_name"].where(home, m["home_name"])
    m["goals_for"] = m["home_goals"].where(home, m["away_goals"])
    m["goals_against"] = m["away_goals"].where(home, m["home_goals"])
    m["result"] = [_result(a, b) for a, b in zip(m["goals_for"], m["goals_against"])]
    m["score"] = [f"{int(a)}-{int(b)}" if pd.notna(a) and pd.notna(b) else "?"
                  for a, b in zip(m["goals_for"], m["goals_against"])]
    keys = [c for c in ("date", "time", "match_id") if c in m]
    m = m.sort_values(keys, ascending=False)
    if n:
        m = m.head(n)
    return m.sort_values(keys).reset_index(drop=True)


def form_summary(cm: pd.DataFrame) -> dict:
    r = cm["result"]
    w, d, l = (int((r == x).sum()) for x in "WDL")
    return {"games": len(cm), "w": w, "d": d, "l": l, "points": 3 * w + d,
            "gf": int(cm["goals_for"].sum()), "ga": int(cm["goals_against"].sum()),
            "clean_sheets": int((cm["goals_against"] == 0).sum()),
            "failed_to_score": int((cm["goals_for"] == 0).sum())}


def form_string(cm: pd.DataFrame) -> str:
    return " ".join(RESULT_ICON[r] for r in cm["result"])


def record_by_venue(cm: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for venue in ("home", "away"):
        v = cm[cm["venue"] == venue]
        w, d, l = (int((v["result"] == x).sum()) for x in "WDL")
        rows.append({"Venue": venue.capitalize(), "Games": len(v), "W": w, "D": d, "L": l,
                     "Goals for": int(v["goals_for"].sum()), "Goals against": int(v["goals_against"].sum()),
                     "Points": 3 * w + d})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- goals
def goal_timing(events: pd.DataFrame, cm: pd.DataFrame, club_id: int) -> pd.DataFrame:
    """Goals scored / conceded per period of the game (15-minute blocks)."""
    counts = {label: [0, 0] for label, _ in PERIODS}
    for r in _club_events(events, cm, types=["goal"]).itertuples():
        p = period_of(r.minute)
        if p:
            counts[p][0 if r.club_id == club_id else 1] += 1
    return pd.DataFrame([{"Period": k, "Scored": v[0], "Conceded": v[1]} for k, v in counts.items()])


def check_events(events: pd.DataFrame, cm: pd.DataFrame, club_id: int) -> pd.DataFrame:
    """Games where the goals in the event list do not add up to the final score (e.g. an own goal
    that the site lists differently). Empty table = everything matches."""
    g = _club_events(events, cm, types=["goal"])
    rows = []
    for m in cm.itertuples():
        e = g[g["match_id"] == m.match_id]
        gf, ga = int((e["club_id"] == club_id).sum()), int((e["club_id"] != club_id).sum())
        if gf != m.goals_for or ga != m.goals_against:
            rows.append({"Date": m.date.date(), "Opponent": m.opponent, "Score": m.score,
                         "Goals in events": f"{gf}-{ga}"})
    return pd.DataFrame(rows)


def scorers(events: pd.DataFrame, lineups: pd.DataFrame, squad: pd.DataFrame, cm: pd.DataFrame,
            club_id: int, season=None) -> pd.DataFrame:
    names = player_names(lineups, squad)
    ev = _club_events(events, cm, club_id, ["goal"])
    ev = ev[~ev["is_own_goal"]]  # an own goal is scored by an opponent: not in this club's scorers
    win = ev.groupby("player_id").agg(goals=("match_id", "size"), pens=("is_penalty", "sum"))
    sq = _squad(squad, club_id, season).set_index("player_id")["goals"] if not squad.empty else pd.Series(dtype=float)
    ids = sorted(set(win.index) | set(sq.index[sq > 0]))
    rows = [{"Player": names.get(i, f"#{int(i)}"),
             "Goals (selected games)": int(win["goals"].get(i, 0)),
             "of which penalties": int(win["pens"].get(i, 0)),
             "Goals (season)": int(sq.get(i, 0))} for i in ids]
    df = pd.DataFrame(rows, columns=["Player", "Goals (selected games)", "of which penalties", "Goals (season)"])
    return df.sort_values(["Goals (selected games)", "Goals (season)"], ascending=False).reset_index(drop=True)


def discipline(events: pd.DataFrame, lineups: pd.DataFrame, squad: pd.DataFrame, cm: pd.DataFrame,
               club_id: int, season=None, ban_every: int = 0) -> pd.DataFrame:
    """Cards per player. Season numbers come from the site's squad table, the rest from the game events.

    ban_every: a ban comes with every Nth yellow card (set from the competition rules; 0 = don't flag).
    """
    names, groups = player_names(lineups, squad), player_groups(lineups, squad)
    ev = _club_events(events, cm, club_id, list(CARD_LABEL))
    w = ev.pivot_table(index="player_id", columns="type", values="match_id", aggfunc="size", fill_value=0)
    for c in CARD_LABEL:
        if c not in w:
            w[c] = 0
    sq = _squad(squad, club_id, season).set_index("player_id") if not squad.empty else pd.DataFrame(columns=["yellow", "red"])
    carded = sq.index[(sq["yellow"] > 0) | (sq["red"] > 0)] if len(sq) else []
    ids = sorted(set(w.index) | set(carded))

    last_txt: dict = {}
    if not cm.empty:
        last_id = cm.sort_values(["date", "match_id"]).iloc[-1]["match_id"]
        for pid, d in ev[ev["match_id"] == last_id].groupby("player_id"):
            last_txt[pid] = ", ".join(CARD_LABEL[t] for t in d["type"])

    rows = []
    for i in ids:
        y = int(sq["yellow"].get(i, 0)) if len(sq) else 0
        row = {"Player": names.get(i, f"#{int(i)}"), "Pos": GROUP_LABEL.get(groups.get(i, "?"), "?"),
               "Yellow (season)": y, "Red (season)": int(sq["red"].get(i, 0)) if len(sq) else 0,
               "Yellow (selected games)": int(w["yellow"].get(i, 0)),
               "2nd yellow / red (selected games)": int(w["second_yellow"].get(i, 0) + w["red"].get(i, 0)),
               "Cards in latest game": last_txt.get(i, "")}
        if ban_every >= 2:
            row["Next yellow = ban?"] = "Yes" if (y + 1) % ban_every == 0 else ""
        rows.append(row)
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.sort_values(["Yellow (season)", "Red (season)"], ascending=False).reset_index(drop=True)


# ----------------------------------------------------------------------------- lineups
def lineup_games(lineups: pd.DataFrame, cm: pd.DataFrame, club_id: int) -> int:
    """In how many of the selected games do we have this club's lineup?"""
    return int(_club_lineups(lineups, cm, club_id)["match_id"].nunique())


def _cell(r) -> tuple[str, str]:
    """Text and state of one player in one game: s = started, so = started and went off,
    on = came on, b = unused substitute (n = not in the squad, see lineup_matrix)."""
    if r.started:
        return (f"S ↓{fmt_stored(r.minute_out)}", "so") if pd.notna(r.minute_out) else ("S", "s")
    if pd.notna(r.minute_in):
        if pd.notna(r.minute_out):
            return f"↑{fmt_stored(r.minute_in)} ↓{fmt_stored(r.minute_out)}", "on"
        return f"↑{fmt_stored(r.minute_in)}", "on"
    return "–", "b"


GOLD, CYAN = "#D4AF37", "#1FB9B4"   # same as visuals/theme.py
STATE_COLOURS = {"s": GOLD, "so": GOLD, "on": CYAN, "b": "#3C3C3C", "n": "#E4E4E8"}
STATE_TEXT = {"s": "#111111", "so": "#111111", "on": "#111111", "b": "#FFFFFF", "n": "#8A8A8A"}
LEGEND = [("Starter", GOLD), ("Substitute (came on)", CYAN), ("Bench (unused)", "#3C3C3C"), ("Not in squad", "#E4E4E8")]
CELL_CSS = {k: f"background-color: {c}; color: {STATE_TEXT[k]}" for k, c in STATE_COLOURS.items()}
CELL_CSS[""] = ""


def lineup_matrix(lineups: pd.DataFrame, squad: pd.DataFrame, cm: pd.DataFrame, club_id: int):
    """Players x games. Returns (text table, css table with the same shape) or two empty tables.

    Cell: S = started and played on, S ↓67' = started and went off (a sending-off shows the same way),
    ↑46' = came on, – = unused substitute, empty = not in the matchday squad. Every state has its own colour.
    Games = games played (started or came on).
    """
    lu = _club_lineups(lineups, cm, club_id)
    if lu.empty:
        return pd.DataFrame(), pd.DataFrame()
    names, groups = player_names(lu, squad), player_groups(lu, squad)
    labels = match_labels(cm)
    order = [m for m in cm["match_id"] if m in set(lu["match_id"])]

    cells = [_cell(r) for r in lu.itertuples()]
    lu["txt"], lu["state"] = [c[0] for c in cells], [c[1] for c in cells]
    txt = lu.pivot_table(index="player_id", columns="match_id", values="txt", aggfunc="first").reindex(columns=order)
    state = lu.pivot_table(index="player_id", columns="match_id", values="state", aggfunc="first").reindex(columns=order)

    lu["came_on"] = (~lu["started"].astype(bool)) & lu["minute_in"].notna()
    g = lu.groupby("player_id")
    summ = pd.DataFrame({
        "Pos": [groups.get(i, "?") for i in g.size().index],
        "#": g["shirt_no"].agg(lambda s: s.mode().iat[0] if s.notna().any() else pd.NA).astype("Int64"),
        "Games": (g["started"].sum() + g["came_on"].sum()).astype(int),
        "Starts": g["started"].sum().astype(int),
        "Sub on": g["came_on"].sum().astype(int),
        "Minutes": g["minutes_played"].sum().astype(int),
    }, index=g.size().index)
    summ["_g"] = summ["Pos"].map(GROUP_ORDER).fillna(9)
    summ = summ.sort_values(["_g", "Starts", "Minutes"], ascending=[True, False, False]).drop(columns="_g")

    txt, state = txt.loc[summ.index], state.loc[summ.index]
    txt.columns = state.columns = [labels[m] for m in order]
    disp = summ.join(txt).fillna({c: "" for c in txt.columns})
    disp["Pos"] = disp["Pos"].map(GROUP_LABEL).fillna("?")

    index = [names.get(i, f"#{int(i)}") for i in disp.index]
    if len(set(index)) < len(index):  # two players with the same name: add the id
        index = [f"{n} #{int(i)}" for n, i in zip(index, disp.index)]
    disp.index = index
    css = pd.DataFrame("", index=disp.index, columns=disp.columns)
    for c in state.columns:
        css[c] = state[c].fillna("n").map(CELL_CSS).to_numpy()  # n = not in the matchday squad
    disp.index.name = "Player"
    return disp, css


def typical_eleven(lineups: pd.DataFrame, squad: pd.DataFrame, cm: pd.DataFrame, club_id: int) -> pd.DataFrame:
    """The goalkeeper and the 10 outfield players with the most starts in the selected games."""
    lu = _club_lineups(lineups, cm, club_id)
    if lu.empty:
        return pd.DataFrame()
    games_n = lu["match_id"].nunique()
    names, groups = player_names(lu, squad), player_groups(lu, squad)
    started = lu[lu["started"].astype(bool)]
    g = started.groupby("player_id")
    stat = pd.DataFrame({
        "Starts": g.size(),
        "gk": g["is_gk"].any(),
        "#": g["shirt_no"].agg(lambda s: s.mode().iat[0] if s.notna().any() else pd.NA).astype("Int64"),
    })
    stat["Minutes"] = lu.groupby("player_id")["minutes_played"].sum().reindex(stat.index).astype(int)
    stat = stat.sort_values(["Starts", "Minutes"], ascending=False)
    gk = stat[stat["gk"]].head(1)
    top = pd.concat([gk, stat[~stat["gk"]].head(11 - len(gk))])
    top["Player"] = [names.get(i, f"#{int(i)}") for i in top.index]
    top["Pos"] = [groups.get(i, "?") for i in top.index]
    top["Start %"] = (top["Starts"] / games_n * 100).round(0).astype(int)
    top["_g"] = top["Pos"].map(GROUP_ORDER).fillna(9)
    top = top.sort_values(["_g", "Starts", "Minutes"], ascending=[True, False, False])
    top["Pos"] = top["Pos"].map(GROUP_LABEL).fillna("?")
    return top[["Player", "#", "Pos", "Starts", "Start %", "Minutes"]].reset_index(drop=True)


def rotation(lineups: pd.DataFrame, cm: pd.DataFrame, club_id: int) -> pd.DataFrame:
    """How many players of the starting eleven are new compared with the previous game."""
    lu = _club_lineups(lineups, cm, club_id)
    lu = lu[lu["started"].astype(bool)]
    labels = match_labels(cm)
    rows, prev = [], None
    for m in cm.itertuples():
        xi = set(lu.loc[lu["match_id"] == m.match_id, "player_id"])
        if not xi:
            continue
        rows.append({"Date": m.date.date(), "Game": labels[m.match_id],
                     "Changes to the starting eleven": None if prev is None else len(xi - prev)})
        prev = xi
    df = pd.DataFrame(rows)
    if not df.empty:
        df["Changes to the starting eleven"] = df["Changes to the starting eleven"].astype("Int64")
    return df


# ----------------------------------------------------------------------------- substitutions
def _numbered_substitutions(events: pd.DataFrame, cm: pd.DataFrame, club_id: int) -> pd.DataFrame:
    """The club's substitutions, with t = minute incl. stoppage time and nth = 1st, 2nd... of that game."""
    ev = _club_events(events, cm, club_id, ["sub"]).dropna(subset=["minute"])
    if ev.empty:
        return ev.assign(t=pd.Series(dtype=float), nth=pd.Series(dtype=int))
    ev["t"] = ev["minute"] + ev["added_time"].fillna(0)
    ev = ev.sort_values(["match_id", "t"], kind="stable")
    ev["nth"] = ev.groupby("match_id").cumcount() + 1
    return ev


def substitution_timing(events: pd.DataFrame, cm: pd.DataFrame, club_id: int):
    """(table, average number of substitutions per game). Row k = the k-th substitution of a game."""
    ev = _numbered_substitutions(events, cm, club_id)
    if ev.empty or cm.empty:
        return pd.DataFrame(), 0.0
    t = ev.groupby("nth")["t"].agg(["size", "median", "min", "max"])
    t.columns = ["Games", "Median", "Earliest", "Latest"]  # minutes, stoppage time included
    t.insert(1, "% games", (t["Games"] / len(cm) * 100).round(0).astype(int))
    t.index = [f"{_ordinal(n)} substitution" for n in t.index]
    t.index.name = "Substitution"
    return t.reset_index(), len(ev) / len(cm)


def substitution_points(events: pd.DataFrame, lineups: pd.DataFrame, squad: pd.DataFrame, cm: pd.DataFrame,
                        club_id: int) -> pd.DataFrame:
    """One row per substitution (for the boxplot): which one in the game, minute, players, game."""
    ev = _numbered_substitutions(events, cm, club_id)
    if ev.empty:
        return pd.DataFrame()
    names = player_names(lineups, squad)
    labels = match_labels(cm)
    dates = dict(zip(cm["match_id"], pd.to_datetime(cm["date"]).dt.strftime("%d %b")))
    return pd.DataFrame({
        "nth": ev["nth"].to_numpy(),
        "Substitution": [f"{_ordinal(n)} substitution" for n in ev["nth"]],
        "Minute": ev["t"].to_numpy(),
        "Player on": [names.get(p, "?") for p in ev["player_id"]],
        "Player off": [names.get(p, "?") for p in ev["player_off_id"]],
        "Game": [labels[m] for m in ev["match_id"]],
        "Date": [dates[m] for m in ev["match_id"]],
    })


def bench_usage(events: pd.DataFrame, lineups: pd.DataFrame, squad: pd.DataFrame, cm: pd.DataFrame,
                club_id: int) -> pd.DataFrame:
    """Players who start on the bench: how often they come on, from which minute, and goals scored."""
    lu = _club_lineups(lineups, cm, club_id)
    b = lu[~lu["started"].astype(bool)].copy()
    if b.empty:
        return pd.DataFrame()
    names, groups = player_names(lu, squad), player_groups(lu, squad)
    b["came_on"] = b["minute_in"].notna()
    goals = _club_events(events, cm, club_id, ["goal"])[["match_id", "player_id"]]
    goals = goals.merge(b[["match_id", "player_id"]], on=["match_id", "player_id"])
    g = b.groupby("player_id")
    t = pd.DataFrame({
        "On the bench": g.size(),
        "Came on": g["came_on"].sum().astype(int),
        "Average minute in": b[b["came_on"]].groupby("player_id")["minute_in"].mean().round(0),
        "Minutes": g["minutes_played"].sum().astype(int),
        "Goals as a substitute": goals.groupby("player_id").size(),
    })
    t["Goals as a substitute"] = t["Goals as a substitute"].fillna(0).astype(int)
    t.insert(0, "Pos", [GROUP_LABEL.get(groups.get(i, "?"), "?") for i in t.index])
    t.insert(0, "Player", [names.get(i, f"#{int(i)}") for i in t.index])
    return t.sort_values(["Came on", "Minutes"], ascending=False).reset_index(drop=True)


# ----------------------------------------------------------------------------- recent games
def recent_games_table(events: pd.DataFrame, lineups: pd.DataFrame, squad: pd.DataFrame, cm: pd.DataFrame,
                       club_id: int) -> pd.DataFrame:
    """One row per game, newest first, with scorers (names only exist for the club's own players)."""
    names = player_names(lineups, squad)
    rows = []
    for m in cm.sort_values(["date", "match_id"], ascending=False).itertuples():
        e = _club_events(events, cm[cm["match_id"] == m.match_id])
        if not e.empty:
            e = e.sort_values(["minute", "added_time"])

        def goal_text(r, ours):
            minute = fmt_minute(r.minute, r.added_time)
            if r.is_own_goal:  # scored by a player of the other team (name only known for this club's own players)
                return f"own goal {minute}" if ours else f"{names.get(r.player_id, '?')} {minute} (og)"
            who = f"{names.get(r.player_id, '?')} " if ours else ""
            return f"{who}{minute}" + (" (pen)" if r.is_penalty else "")

        ours = [goal_text(r, True) for r in e[(e["club_id"] == club_id) & (e["type"] == "goal")].itertuples()]
        conceded = [goal_text(r, False) for r in e[(e["club_id"] != club_id) & (e["type"] == "goal")].itertuples()]
        off = [f"{names.get(r.player_id, '?')} " + ("(after the game)" if pd.isna(r.minute) else fmt_minute(r.minute, r.added_time))
               for r in e[(e["club_id"] == club_id) & e["type"].isin(["red", "second_yellow"])].itertuples()]
        rows.append({"Date": m.date.date(), "Round": m.round, "Venue": m.venue, "Opponent": m.opponent,
                     "Score": m.score, "Result": m.result, "Goals scored": ", ".join(ours),
                     "Goals conceded (minute)": ", ".join(conceded), "Sent off": ", ".join(off),
                     "Coach": m.home_coach if m.venue == "home" else m.away_coach, "Referee": m.referee})
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- link to our own matches
def norm_name(name: str) -> str:
    """Club name for comparing: no accents, no punctuation, no leading FK/FC/FS/FKS, lower case."""
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(c for c in text if not unicodedata.combining(c))
    words = re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split()
    if words and words[0] in {"fk", "fc", "fs", "fks"}:
        words = words[1:]
    return " ".join(words)


def suggest_slugs(site_name: str, opponents: list[str], cutoff: float = 0.6) -> tuple[list[str], list[str]]:
    """(names that are the same club after normalising, other similar names), from your own matches table."""
    target = norm_name(site_name)
    same, similar = [], []
    for o in dict.fromkeys(opponents):
        if norm_name(o) == target:
            same.append(o)
        elif difflib.SequenceMatcher(None, norm_name(o), target).ratio() >= cutoff:
            similar.append(o)
    return same, similar


def games_against(our_matches: pd.DataFrame, names: list[str]) -> pd.DataFrame:
    """Our games against any of these names (accents, case and a leading FK do not matter)."""
    wanted = {norm_name(n) for n in names}
    return our_matches[our_matches["opponent"].map(norm_name).isin(wanted)]
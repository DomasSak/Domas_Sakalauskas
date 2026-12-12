"""Opposition page: scouting tables for one club, from data/processed/opposition/.

The data is made by scripts/opposition_scrape.py. All numbers are calculated in
opposition_tables.py; this file only draws them (same split as app.py / hub_tables.py).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit.errors import StreamlitAPIException

import opposition_tables as ot
from visuals import theme as vtheme

WINDOWS = {"All games loaded": None, "Last 10 games": 10, "Last 5 games": 5, "Last 3 games": 3}
NOT_LINKED = "(not linked)"


# ----------------------------------------------------------------------------- loading
@st.cache_data(show_spinner=False)
def _read(path: str, mtime: float) -> pd.DataFrame:
    return pd.read_csv(path)  # mtime is only here so the cache refreshes when a file changes


def _load(folder: Path, name: str) -> pd.DataFrame:
    p = folder / f"{name}.csv"
    return _read(str(p), p.stat().st_mtime) if p.exists() else pd.DataFrame()


def _save_link(path: Path, club_id: int, site_name: str, slug: str) -> None:
    """Write 'this site club = that name in my matches' into club_map.csv (the scraper keeps it)."""
    cols = ["club_id", "site_name", "our_opponent_slug"]
    df = pd.read_csv(path, dtype={"our_opponent_slug": str}) if path.exists() else pd.DataFrame(columns=cols)
    df["our_opponent_slug"] = df["our_opponent_slug"].fillna("")
    if (df["club_id"] == club_id).any():
        df.loc[df["club_id"] == club_id, "our_opponent_slug"] = slug
    else:
        df = pd.concat([df, pd.DataFrame([{"club_id": club_id, "site_name": site_name, "our_opponent_slug": slug}])],
                       ignore_index=True)
    df.to_csv(path, index=False)


# ----------------------------------------------------------------------------- UI helpers
def show_table(df: pd.DataFrame, fit_rows: bool = False) -> None:
    """fit_rows=True: make the table tall enough to show every row (no inner scrolling)."""
    extra = {"height": int(min(900, 40 + 35 * len(df)))} if fit_rows else {}  # only pass height when needed
    try:
        st.dataframe(df, width="stretch", hide_index=True, **extra)
    except (TypeError, StreamlitAPIException):
        st.dataframe(df, use_container_width=True, hide_index=True, **extra)


def show_matrix(sty, rows: int) -> None:
    """Lineup matrix; the player column stays frozen when scrolling sideways."""
    height = int(min(900, 40 + 35 * rows))
    try:
        st.dataframe(sty, width="stretch", height=height, column_config={"_index": st.column_config.Column(pinned=True)})
    except (TypeError, StreamlitAPIException):
        st.dataframe(sty, use_container_width=True, height=height)


def show_chart(fig: go.Figure, name: str) -> None:
    try:
        st.plotly_chart(fig, width="stretch", config=vtheme.plotly_config(name))
    except (TypeError, StreamlitAPIException):
        st.plotly_chart(fig, use_container_width=True, config=vtheme.plotly_config(name))


def _nice_step(top) -> int:
    """Tick spacing that gives about 4-6 gridlines: 1, 2, 5, 10, 20 ..."""
    for step in (1, 2, 5, 10, 20, 50, 100):
        if top / step <= 6:
            return step
    return 200


CHIP_STYLE = {  # result -> (background, text colour)
    "W": (vtheme.GOLD, vtheme.BLACK), "D": ("#B9B9BF", vtheme.BLACK),
    "L": (vtheme.BLACK, "#FFFFFF"), "?": ("transparent", vtheme.GREY),
}


def form_chips_html(cm: pd.DataFrame) -> str:
    """Last results as small W / D / L chips, oldest first."""
    chips = "".join(
        f"<span style='display:inline-block;width:24px;height:24px;line-height:24px;text-align:center;"
        f"font-size:12px;font-weight:600;margin-right:4px;border-radius:3px;border:1px solid #8883;"
        f"background:{CHIP_STYLE.get(r, CHIP_STYLE['?'])[0]};color:{CHIP_STYLE.get(r, CHIP_STYLE['?'])[1]}'>{r}</span>"
        for r in cm["result"])
    return (f"<div style='margin:4px 0 8px'><span style='font-size:14px;margin-right:10px'>"
            f"Form, oldest to newest</span>{chips}</div>")


def goal_timing_figure(gt: pd.DataFrame, club_name: str, games: int) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=gt["Period"], y=gt["Scored"], name="Scored", marker_color=vtheme.GOLD)
    fig.add_bar(x=gt["Period"], y=gt["Conceded"], name="Conceded", marker_color=vtheme.GREY)
    fig.update_layout(
        barmode="group", font={"family": vtheme.FONT}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        title={"text": vtheme.title_text(f"{club_name}: goals by minute", f"{games} games, 15-minute blocks")},
        xaxis={"title": "Minute of the game"},
        yaxis={"title": "Goals", "rangemode": "tozero", "gridcolor": "rgba(128,128,128,0.25)",
               "dtick": _nice_step(max(gt["Scored"].max(), gt["Conceded"].max())), "gridwidth": 0.5,
               "zeroline": False},
        legend={"orientation": "h", "y": -0.25}, margin={"t": 80, "b": 40, "l": 40, "r": 10},
    )
    return fig


def substitution_figure(points: pd.DataFrame, games: int) -> go.Figure:
    """One box per substitution of the game (1st, 2nd...), every substitution is a dot, spread sideways (jitter)."""
    fig = go.Figure()
    for _, d in points.groupby("nth"):
        fig.add_trace(go.Box(
            y=d["Minute"], name=d["Substitution"].iloc[0].replace(" substitution", ""), showlegend=False,
            boxpoints="all", jitter=0.6, pointpos=0, hoveron="points",
            line={"color": vtheme.GOLD}, fillcolor="rgba(212, 175, 55, 0.25)",
            marker={"color": vtheme.GOLD, "size": 9, "line": {"width": 1, "color": vtheme.BLACK}},
            customdata=d[["Player on", "Player off", "Game", "Date"]].to_numpy(),
            hovertemplate="<b>%{customdata[0]}</b> on for %{customdata[1]}<br>minute %{y} · %{customdata[2]}, "
                          "%{customdata[3]}<extra></extra>"))
    fig.add_hline(y=45, line_dash="dot", line_color=vtheme.GREY, annotation_text="half-time",
                  annotation_position="bottom right")
    fig.update_layout(
        font={"family": vtheme.FONT}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        title={"text": vtheme.title_text("When substitutions are made", f"{games} games, one dot = one substitution",
                                         "box = middle 50 %, line = median")},
        xaxis={"title": "Substitution of the game"},
        yaxis={"title": "Minute", "range": [0, max(95, points["Minute"].max() + 3)], "gridcolor": "rgba(128,128,128,0.25)"},
        margin={"t": 105, "b": 40, "l": 40, "r": 10},
    )
    return fig


def legend_html() -> str:
    boxes = "".join(
        f"<span style='display:inline-block;width:14px;height:14px;background:{colour};border:1px solid #888;"
        f"margin:0 6px 0 16px;vertical-align:middle'></span>{name}" for name, colour in ot.LEGEND)
    return f"<div style='font-size:14px;margin-bottom:6px'>{boxes}</div>"


# ----------------------------------------------------------------------------- tabs
def tab_overview(cm, events, club_id, club_name):
    s = ot.form_summary(cm)
    cols = st.columns(5)
    cols[0].metric("Games", s["games"])
    cols[1].metric("W - D - L", f"{s['w']} - {s['d']} - {s['l']}")
    cols[2].metric("Goals for", s["gf"])
    cols[3].metric("Goals against", s["ga"])
    cols[4].metric("Clean sheets", s["clean_sheets"])
    st.markdown(form_chips_html(cm), unsafe_allow_html=True)

    st.subheader("Home and away")
    show_table(ot.record_by_venue(cm))

    st.subheader("When they score and concede")
    show_chart(goal_timing_figure(ot.goal_timing(events, cm, club_id), club_name, len(cm)), "goal_timing")
    bad = ot.check_events(events, cm, club_id)
    if not bad.empty:
        st.warning(f"In {len(bad)} game(s) the goals in the event list do not add up to the final score "
                   "(for example an own goal that the site lists differently). The chart can miss those goals.")
        with st.expander("Which games"):
            show_table(bad)


def tab_squad(cm, lineups, events, squad, club_id, season):
    n_lineups = ot.lineup_games(lineups, cm, club_id)
    if n_lineups < len(cm):
        st.warning(f"Lineups exist for {n_lineups} of the {len(cm)} selected games; the tables below use those.")
    if n_lineups == 0:
        st.info("No lineups for these games.")
        return

    st.subheader("Typical eleven")
    show_table(ot.typical_eleven(lineups, squad, cm, club_id), fit_rows=True)
    st.caption(f"The goalkeeper and 10 outfield players with the most starts in {n_lineups} games. "
               "The site gives a line (defender, midfielder...) but no exact position, so no formation is shown.")

    st.subheader("Lineups game by game")
    disp, css = ot.lineup_matrix(lineups, squad, cm, club_id)
    st.markdown(legend_html(), unsafe_allow_html=True)
    show_matrix(disp.style.apply(lambda _: css, axis=None), len(disp))
    st.caption("Games oldest → newest. S = started, S ↓67' = started and went off (a sending-off shows the same way), "
               "↑46' = came on, – = unused substitute, empty = not in the matchday squad. "
               "Games = games played (started or came on).")

    rot = ot.rotation(lineups, cm, club_id)
    if len(rot) > 1:
        with st.expander("How much does the starting eleven change?"):
            changes = rot["Changes to the starting eleven"].dropna()
            st.write(f"Average changes from one game to the next: **{changes.mean():.1f}** players.")
            show_table(rot)

    st.subheader("Substitutions")
    timing, avg = ot.substitution_timing(events, cm, club_id)
    if timing.empty:
        st.info("No substitutions recorded in these games.")
    else:
        st.write(f"On average **{avg:.1f}** substitutions per game.")
        show_table(timing, fit_rows=True)
        show_chart(substitution_figure(ot.substitution_points(events, lineups, squad, cm, club_id), len(cm)),
                   "substitutions")
    bench = ot.bench_usage(events, lineups, squad, cm, club_id)
    if not bench.empty:
        with st.expander("Who comes off the bench"):
            show_table(bench)

    st.subheader("Scorers")
    show_table(ot.scorers(events, lineups, squad, cm, club_id, season))

    st.subheader("Cards")
    ban_every = st.number_input(
        "A ban comes with every ... yellow card (0 = don't show)", min_value=0, max_value=10, value=0, step=1,
        key="opp_ban_every",
        help="Check the competition regulations and enter the number. Nothing is assumed here.")
    cards = ot.discipline(events, lineups, squad, cm, club_id, season, int(ban_every))
    if cards.empty:
        st.info("No cards.")
    else:
        show_table(cards)
        st.caption("Season columns come from the site's squad table (the whole league season); the "
                   "'selected games' columns count the card events of the games you selected.")


def tab_games(cm, events, lineups, squad, club_id):
    show_table(ot.recent_games_table(events, lineups, squad, cm, club_id), fit_rows=True)
    st.caption("Newest first. Names are only available for the club's own players (we store lineups of this club only), "
               "so conceded goals show the minute only.")


def tab_ours(opp_dir, club_id, club_name, club_map, our_matches):
    if our_matches.empty:
        st.info("No games of your own are imported yet.")
        return
    opponents = sorted(our_matches["opponent"].dropna().unique())
    saved: list[str] = []
    if not club_map.empty and "our_opponent_slug" in club_map:
        row = club_map[club_map["club_id"] == club_id]
        if not row.empty and pd.notna(row.iloc[0]["our_opponent_slug"]):
            saved = [n.strip() for n in str(row.iloc[0]["our_opponent_slug"]).split("|") if n.strip()]
    saved = [n for n in saved if n in opponents]
    same, similar = ot.suggest_slugs(club_name, opponents)
    choice = st.multiselect(
        f"What is '{club_name}' called in your own matches?", opponents, default=saved or same or similar[:1],
        key=f"opp_link_{club_id}",
        help="Pick every spelling your matches table uses for this club. Accents, upper/lower case and a "
             "leading FK are ignored when games are counted.")
    rest = [n for n in similar if n not in choice]
    if rest:
        st.caption("Similar names in your matches: " + ", ".join(rest))
    if choice and sorted(choice) != sorted(saved) and st.button("Save link", key=f"opp_save_{club_id}"):
        _save_link(opp_dir / "club_map.csv", club_id, club_name, " | ".join(choice))
        st.success("Saved in club_map.csv.")
    if not choice:
        st.info("Pick the name your own matches use for this club to see your games against them.")
        return
    games = ot.games_against(our_matches, choice)
    if games.empty:
        st.info("No games of yours against this club.")
        return
    w, d, l = (int((games["result"] == r).sum()) for r in "WDL")
    st.write(f"Your games against **{club_name}**: **{len(games)}** games, **{w}** won, **{d}** drawn, **{l}** lost.")
    show_table(games.assign(date=games["date"].dt.date)[["date", "opponent", "venue", "competition", "score", "result"]])
    st.caption("If a game you played is missing, it is probably not imported yet (python scripts/import_game.py), "
               "or your matches table spells the club in a way that is not in the list above.")


# ----------------------------------------------------------------------------- page
def page_opposition(proc: Path, our_matches: pd.DataFrame) -> None:
    opp_dir = Path(proc) / "opposition"
    st.header("Opposition")
    matches = ot.prepare_matches(_load(opp_dir, "opp_matches"))
    lineups, events = _load(opp_dir, "opp_lineups"), _load(opp_dir, "opp_events")
    squad, club_map = _load(opp_dir, "opp_squad"), _load(opp_dir, "club_map")
    if matches.empty or lineups.empty:
        st.info("No opposition data yet. Get it with:  python scripts/opposition_scrape.py --club-url <team page> "
                "--club <id> --competition <id>")
        return

    clubs = ot.available_clubs(matches, lineups)
    names = dict(clubs)
    st.sidebar.subheader("Opposition")
    club_id = st.sidebar.selectbox("Club", [c for c, _ in clubs], format_func=names.get, key="opp_club")
    own = matches[(matches["home_club_id"] == club_id) | (matches["away_club_id"] == club_id)]
    seasons = sorted(own["season"].dropna().unique(), reverse=True)
    season = st.sidebar.selectbox("Season", seasons, key="opp_season") if len(seasons) > 1 else (seasons[0] if seasons else None)
    window = st.sidebar.selectbox("Games to include", list(WINDOWS), key="opp_window")

    cm = ot.club_matches(matches, club_id, season, WINDOWS[window])
    if cm.empty:
        st.info("No games for these filters.")
        return
    club_name = names[club_id]
    st.subheader(club_name)
    st.caption(f"{len(cm)} games, {cm['date'].min().date()} to {cm['date'].max().date()}. "
               "Data from lietuvosfutbolas.lt.")

    tab1, tab2, tab3, tab4 = st.tabs(["Overview", "Squad and lineups", "Recent games", "Our games against them"])
    with tab1:
        tab_overview(cm, events, club_id, club_name)
    with tab2:
        tab_squad(cm, lineups, events, squad, club_id, season)
    with tab3:
        tab_games(cm, events, lineups, squad, club_id)
    with tab4:
        tab_ours(opp_dir, club_id, club_name, club_map, our_matches)
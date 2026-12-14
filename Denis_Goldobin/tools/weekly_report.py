"""Weekly air & play report from the board's logs (tools/logs/board, not included in this repo).

Run:  python tools/weekly_report.py [last | this | YYYY-MM-DD]
      -> tools/logs/reports/<year>-W<week>.html   (Monday-Sunday, local time)

"last" (default) is the previous full week, "this" the current week so far, a
date picks the week that contains it. auto_brightness.py also writes this
week's and last week's report after each backup. The page is self-contained
(no internet needed): stat tiles, a CO2 day-by-hour heatmap, the week's CO2 /
temperature / humidity, nights, airings and play sessions, and a daily table.
"""
import json, sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

LOGS = Path(__file__).with_name("logs")
BOARD, OUT = LOGS / "board", LOGS / "reports"
TZ = ZoneInfo("Europe/Vilnius")
HIGH = 1200        # ppm, "air out"
GAP_S = 120        # rows further apart than this are a gap (board off), not time spent
MERGE_S = 180      # play sessions less than 3 min apart are one session
SHORT_S = 300      # sessions shorter than 5 min are listed separately (launchers, overlays)
AIR_FIX_UNIX = 1792686600  # 2026-10-22 19:30: firmware before this never saw a window close (bug), so open times are unknown


def load_readings():
    files = sorted(BOARD.glob("????-??-??.csv"))
    if not files:
        sys.exit(f"no logs in {BOARD}")
    d = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)
    d = d.drop_duplicates("unix").sort_values("unix")
    d["t"] = pd.to_datetime(d["unix"], unit="s", utc=True).dt.tz_convert(TZ)
    dt = d["unix"].diff().shift(-1).fillna(30)
    d["dt"] = dt.where(dt <= GAP_S, 0)  # seconds this row stands for
    return d.set_index("t")


def load_csv(name, col="start_unix"):
    p = BOARD / name
    if not p.exists():
        return pd.DataFrame()
    d = pd.read_csv(p)
    for c in [c for c in d.columns if c.endswith("_unix")]:
        d[c.replace("_unix", "_t")] = pd.to_datetime(d[c], unit="s", utc=True).dt.tz_convert(TZ)
    return d


def merged_sessions(p):
    """play_sessions.csv with duplicates dropped and sessions < 3 min apart joined."""
    if p.empty:
        return p
    p = p.sort_values(["start_unix", "end_unix"]).drop_duplicates("start_unix", keep="last")
    rows = []
    for r in p.itertuples():
        if rows and r.start_unix - rows[-1]["end_unix"] < MERGE_S:
            m = rows[-1]
            m["end_unix"] = max(m["end_unix"], r.end_unix)
            m["play_s"] += r.duration_s
            m["co2_end_ppm"], m["temp_end_c"], m["parts"] = r.co2_end_ppm, r.temp_end_c, m["parts"] + 1
        else:
            rows.append(dict(start_unix=r.start_unix, end_unix=r.end_unix, play_s=r.duration_s, parts=1,
                             co2_start_ppm=r.co2_start_ppm, co2_end_ppm=r.co2_end_ppm,
                             temp_start_c=r.temp_start_c, temp_end_c=r.temp_end_c))
    m = pd.DataFrame(rows)
    m["start_t"] = pd.to_datetime(m["start_unix"], unit="s", utc=True).dt.tz_convert(TZ)
    m["end_t"] = pd.to_datetime(m["end_unix"], unit="s", utc=True).dt.tz_convert(TZ)
    return m


def week_bounds(arg):
    today = datetime.now(TZ).date()
    if arg == "this":
        d = today
    elif arg == "last":
        d = today - timedelta(days=7)
    else:
        d = date.fromisoformat(arg)
    mon = d - timedelta(days=d.weekday())
    start = datetime(mon.year, mon.month, mon.day, tzinfo=TZ)
    return start, start + timedelta(days=7)


def stats(w):
    hours = w["dt"].sum() / 3600
    hi = w.loc[w["co2_ppm"] >= HIGH, "dt"].sum() / 3600
    return dict(hours=hours, co2=w["co2_ppm"].mean(), high_h=hi, temp=w["temp_c"].mean(), rh=w["rh_pct"].mean())


def nights(d, start, end):
    out = []
    for k in range(7):
        a = start + timedelta(days=k, hours=22)
        n = d[(d.index >= a) & (d.index < a + timedelta(hours=10))]
        if n["dt"].sum() < 3 * 3600:  # less than 3 h logged: skip
            continue
        pk = n["co2_ppm"].idxmax()
        out.append(dict(night=f"{a:%a %d} → {(a + timedelta(days=1)):%a %d}", peak=int(n["co2_ppm"].max()),
                        peak_at=f"{pk:%H:%M}", high_h=f'{n.loc[n["co2_ppm"] >= HIGH, "dt"].sum() / 3600:.1f}',
                        mean=int(round(n["co2_ppm"].mean())), temp=f'{n["temp_c"].mean():.1f}'))
    return out


def build(arg="last"):
    start, end = week_bounds(arg)
    d = load_readings()
    w = d[(d.index >= start) & (d.index < end)]
    if w.empty:
        print(f"weekly report: no readings for the week of {start:%Y-%m-%d}")
        return None
    pw = d[(d.index >= start - timedelta(days=7)) & (d.index < start)]
    s, ps = stats(w), (stats(pw) if pw["dt"].sum() > 5 * 24 * 3600 else None)  # compare only with 5+ logged days

    air = load_csv("airings.csv")
    if not air.empty:
        air = air[(air["start_t"] >= start) & (air["start_t"] < end)]
    play_all = merged_sessions(load_csv("play_sessions.csv"))
    def in_week(p, a, b):
        return p[(p["start_t"] >= a) & (p["start_t"] < b)] if not p.empty else p
    play = in_week(play_all, start, end)
    games = play[play["play_s"] >= SHORT_S] if not play.empty else play
    short = play[play["play_s"] < SHORT_S] if not play.empty else play
    pplay = in_week(play_all, start - timedelta(days=7), start)
    play_h = games["play_s"].sum() / 3600 if not games.empty else 0.0
    pplay_h = pplay[pplay["play_s"] >= SHORT_S]["play_s"].sum() / 3600 if not pplay.empty and ps else None

    # 5-min series for the line charts, the day x hour heatmap, the daily table
    r5 = w[["co2_ppm", "temp_c", "rh_pct"]].resample("5min").mean()
    r5 = r5.reindex(pd.date_range(start, end - timedelta(minutes=5), freq="5min", tz=TZ))
    series = dict(t=[int(x.timestamp() * 1000) for x in r5.index],
                  co2=[None if np.isnan(v) else round(v) for v in r5["co2_ppm"]],
                  temp=[None if np.isnan(v) else round(v, 2) for v in r5["temp_c"]],
                  rh=[None if np.isnan(v) else round(v, 1) for v in r5["rh_pct"]])
    days = [start + timedelta(days=k) for k in range(7)]
    heat = []
    for dd in days:
        day = w[(w.index >= dd) & (w.index < dd + timedelta(days=1))]
        hm = day["co2_ppm"].groupby(day.index.hour).mean()
        heat.append([None if h not in hm.index else int(round(hm[h])) for h in range(24)])
    daily = []
    for dd in days:
        day = w[(w.index >= dd) & (w.index < dd + timedelta(days=1))]
        if day.empty:
            daily.append(dict(day=f"{dd:%a %d %b}", none=True))
            continue
        nd = dd + timedelta(days=1)
        g = games[(games["start_t"] >= dd) & (games["start_t"] < nd)] if not games.empty else games
        a = air[(air["start_t"] >= dd) & (air["start_t"] < nd)] if not air.empty else air
        daily.append(dict(day=f"{dd:%a %d %b}", hours=round(day["dt"].sum() / 3600, 1),
                          co2=int(round(day["co2_ppm"].mean())), co2max=int(day["co2_ppm"].max()),
                          high_h=round(day.loc[day["co2_ppm"] >= HIGH, "dt"].sum() / 3600, 1),
                          tmin=f'{day["temp_c"].min():.1f}', tmax=f'{day["temp_c"].max():.1f}',
                          rh=int(round(day["rh_pct"].mean())), airings=len(a),
                          play_h=round(g["play_s"].sum() / 3600, 1) if not g.empty else 0.0))
    nts = nights(d, start, end)

    def fmt_dur(sec):
        sec = int(sec)
        return f"{sec // 3600}:{sec // 60 % 60:02d}"
    air_rows = [dict(when=f"{r.start_t:%a %H:%M}", co2=f"{r.co2_start_ppm:.0f} → {r.co2_min_ppm:.0f}",
                     drop=int(r.co2_start_ppm - r.co2_min_ppm), dtemp=round(r.temp_min_c - r.temp_start_c, 1),
                     dur="unknown*" if r.start_unix < AIR_FIX_UNIX else fmt_dur(r.duration_s) if r.end_reason != "timeout" else "90+ (left open)")
                for r in air.itertuples()] if not air.empty else []
    game_rows = [dict(when=f"{r.start_t:%a %H:%M}", until=f"{r.end_t:%H:%M}", dur=fmt_dur(r.play_s), parts=int(r.parts),
                      dco2=int(r.co2_end_ppm - r.co2_start_ppm), dtemp=round(r.temp_end_c - r.temp_start_c, 1))
                 for r in games.itertuples()] if not games.empty else []

    year, wk, _ = start.isocalendar()
    data = dict(
        title=f"Week {wk}", range=f"{start:%d %b} – {(end - timedelta(days=1)):%d %b %Y}",
        partial=datetime.now(TZ) < end, generated=f"{datetime.now(TZ):%Y-%m-%d %H:%M}", high=HIGH,
        logged_h=round(s["hours"], 1),
        tiles=[
            dict(label="Average CO₂", value=f"{s['co2']:.0f}", unit="ppm",
                 prev=None if not ps else round(s["co2"] - ps["co2"]), better="down"),
            dict(label=f"Time above {HIGH} ppm", value=f"{s['high_h']:.1f}", unit=f"h · {100 * s['high_h'] / max(s['hours'], 1e-9):.0f}% of logged",
                 prev=None if not ps else round(s["high_h"] - ps["high_h"], 1), better="down"),
            dict(label="Night peak, average", value=f"{np.mean([n['peak'] for n in nts]):.0f}" if nts else "–", unit="ppm",
                 prev=None, better="down"),
            dict(label="Airings", value=str(len(air_rows)), unit="windows opened", prev=None, better="up"),
            dict(label="Played", value=f"{play_h:.1f}", unit=f"h · {len(game_rows)} sessions",
                 prev=None if pplay_h is None else round(play_h - pplay_h, 1), better="none"),
            dict(label="Room temperature", value=f"{s['temp']:.1f}", unit=f"°C · RH {s['rh']:.0f}%", prev=None, better="none"),
        ],
        series=series, heat=heat, heat_days=[f"{x:%a %d}" for x in days],
        daily=daily, nights=nts, airings=air_rows, games=game_rows, short=len(short),
        air_note=any(r["dur"] == "unknown*" for r in air_rows),
        start_ms=int(start.timestamp() * 1000), end_ms=int(end.timestamp() * 1000))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{year}-W{wk:02d}.html"
    path.write_text(PAGE.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False)), encoding="utf-8")
    print(f"weekly report: {path}")
    return path


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Air & play report</title>
<style>
.viz-root{color-scheme:light;--page:#f9f9f7;--surface-1:#fcfcfb;--text-primary:#0b0b0b;--text-secondary:#52514e;--muted:#898781;
 --grid:#e1e0d9;--axis:#c3c2b7;--border:rgba(11,11,11,.10);--series-1:#2a78d6;--series-1-wash:rgba(42,120,214,.10);
 --good:#006300;--bad:#d03b3b;--seq:#cde2fb,#b7d3f6,#9ec5f4,#86b6ef,#6da7ec,#5598e7,#3987e5,#2a78d6,#256abf,#1c5cab,#184f95,#104281,#0d366b}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;--page:#0d0d0d;--surface-1:#1a1a19;
 --text-primary:#f0efec;--text-secondary:#c3c2b7;--grid:#2c2c2a;--axis:#383835;--border:rgba(255,255,255,.10);--series-1:#3987e5;
 --series-1-wash:rgba(57,135,229,.12);--good:#0ca30c;--bad:#e66767;--seq:#0d366b,#104281,#184f95,#1c5cab,#256abf,#2a78d6,#3987e5,#5598e7,#6da7ec,#86b6ef,#9ec5f4,#b7d3f6,#cde2fb}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--page:#0d0d0d;--surface-1:#1a1a19;--text-primary:#f0efec;--text-secondary:#c3c2b7;
 --grid:#2c2c2a;--axis:#383835;--border:rgba(255,255,255,.10);--series-1:#3987e5;--series-1-wash:rgba(57,135,229,.12);--good:#0ca30c;--bad:#e66767;--seq:#0d366b,#104281,#184f95,#1c5cab,#256abf,#2a78d6,#3987e5,#5598e7,#6da7ec,#86b6ef,#9ec5f4,#b7d3f6,#cde2fb}
html,body{margin:0;background:var(--page)}
.viz-root{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--text-primary);background:var(--page);
 max-width:1040px;margin:0 auto;padding:24px 16px 48px;box-sizing:border-box}
h1{font-size:28px;margin:0 0 4px;font-weight:600} h2{font-size:17px;font-weight:600;margin:0 0 2px}
.sub{color:var(--text-secondary);font-size:14px;margin:0 0 20px} .note{color:var(--muted);font-size:13px;margin:4px 0 0}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px;margin-bottom:16px}
.card{background:var(--surface-1);border:1px solid var(--border);border-radius:12px;padding:16px;margin-bottom:16px}
.tile{background:var(--surface-1);border:1px solid var(--border);border-radius:12px;padding:14px}
.tile .l{font-size:13px;color:var(--text-secondary)} .tile .v{font-size:28px;font-weight:600;margin:4px 0 0}
.tile .u{font-size:12px;color:var(--muted)} .tile .d{font-size:12px;margin-top:6px;color:var(--text-secondary)}
.d.good{color:var(--good)} .d.bad{color:var(--bad)}
svg{display:block;width:100%;height:auto;overflow:visible} svg text{font-size:12px;fill:var(--muted)}
table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}
th{text-align:left;color:var(--text-secondary);font-weight:500;border-bottom:1px solid var(--axis);padding:6px 8px}
td{border-bottom:1px solid var(--grid);padding:6px 8px} td.n,th.n{text-align:right}
.scroll{overflow-x:auto} .two{display:grid;grid-template-columns:1fr 1fr;gap:16px} @media(max-width:760px){.two{grid-template-columns:1fr}}
.two .card{margin-bottom:0} .legend{display:flex;gap:6px;align-items:center;font-size:12px;color:var(--text-secondary);margin:6px 0 0}
.legend span.sw{display:inline-block;width:14px;height:10px;border-radius:2px}
#tip{position:fixed;pointer-events:none;background:var(--surface-1);border:1px solid var(--border);border-radius:8px;padding:8px 10px;
 font-size:12px;color:var(--text-secondary);box-shadow:0 4px 16px rgba(0,0,0,.12);display:none;z-index:9;white-space:nowrap}
#tip b{color:var(--text-primary);font-size:14px} .key{display:inline-block;width:12px;height:2px;vertical-align:middle;margin-right:6px}
.empty{color:var(--muted);font-size:13px} .clabel{font-size:13px;color:var(--text-secondary);margin:14px 0 2px}
</style></head><body><div class="viz-root" id="root"></div><div id="tip"></div>
<script>
const D = /*DATA*/null;
if (location.hash === "#light" || location.hash === "#dark") document.documentElement.dataset.theme = location.hash.slice(1);
const root = document.getElementById("root"), tip = document.getElementById("tip");
const css = n => getComputedStyle(root).getPropertyValue(n).trim();
const el = (tag, attrs = {}, parent) => { const ns = ["svg","path","line","rect","text","g","circle"].includes(tag);
  const e = ns ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k === "text" ? e.textContent = v : e.setAttribute(k, v);
  if (parent) parent.appendChild(e); return e; };
function showTip(ev, lines) { tip.replaceChildren(); lines.forEach((l, i) => { const row = el("div", {}, tip);
    if (l.key) el("span", {class: "key", style: "background:" + l.key}, row);
    el(i === 0 ? "b" : "span", {text: l.text}, row); });
  tip.style.display = "block"; const r = tip.getBoundingClientRect();
  let x = ev.clientX + 14, y = ev.clientY + 14; if (x + r.width > innerWidth - 8) x = ev.clientX - r.width - 14;
  if (y + r.height > innerHeight - 8) y = ev.clientY - r.height - 14; tip.style.left = x + "px"; tip.style.top = y + "px"; }
const hideTip = () => tip.style.display = "none";
const fmtTime = ms => new Date(ms).toLocaleString("en-GB", {timeZone: "Europe/Vilnius", weekday: "short", hour: "2-digit", minute: "2-digit"});

// header + tiles
el("h1", {text: `${D.title} · ${D.range}`}, root);
el("p", {class: "sub", text: `${D.partial ? "Week so far" : "Full week"} · ${D.logged_h} h of readings · generated ${D.generated}`}, root);
const tiles = el("div", {class: "tiles"}, root);
for (const t of D.tiles) { const c = el("div", {class: "tile"}, tiles);
  el("div", {class: "l", text: t.label}, c); el("div", {class: "v", text: t.value}, c); el("div", {class: "u", text: t.unit}, c);
  if (t.prev !== null && t.prev !== undefined) { const up = t.prev > 0, same = t.prev === 0;
    const cls = same || t.better === "none" ? "" : (up === (t.better === "up") ? "good" : "bad");
    el("div", {class: "d " + cls, text: `${same ? "–" : up ? "▲" : "▼"} ${up ? "+" : ""}${t.prev} vs last week`}, c); } }

// line charts (small multiples, one shared crosshair)
const lines = el("div", {class: "card"}, root);
el("h2", {text: "The week, every 5 minutes"}, lines);
el("p", {class: "note", text: `CO₂ with the ${D.high} ppm line, room temperature and humidity. Gaps are times the board was off.`}, lines);
const W = 960, PADL = 46, PADR = 12, charts = [];
function lineChart(key, label, unit, h, ref) {
  const vals = D.series[key].filter(v => v !== null); if (!vals.length) return;
  let lo = Math.min(...vals), hi = Math.max(...vals); if (ref) { lo = Math.min(lo, ref); hi = Math.max(hi, ref); }
  const pad = (hi - lo) * .08 || 1; lo -= pad; hi += pad;
  el("div", {class: "clabel", text: `${label} (${unit})`}, lines);
  const svg = el("svg", {viewBox: `0 0 ${W} ${h + 26}`, role: "img", "aria-label": label}, lines);
  const X = ms => PADL + (ms - D.start_ms) / (D.end_ms - D.start_ms) * (W - PADL - PADR), Y = v => 8 + (hi - v) / (hi - lo) * (h - 16);
  const step = niceStep(hi - lo);
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) {
    el("line", {x1: PADL, x2: W - PADR, y1: Y(v), y2: Y(v), stroke: css("--grid"), "stroke-width": 1}, svg);
    el("text", {x: PADL - 6, y: Y(v) + 4, "text-anchor": "end", text: (+v.toFixed(2)).toString()}, svg); }
  for (let k = 0; k <= 7; k++) { const x = X(D.start_ms + k * 86400000);
    el("line", {x1: x, x2: x, y1: 8, y2: h - 8, stroke: css("--grid"), "stroke-width": 1}, svg);
    if (k < 7) el("text", {x: x + (X(D.start_ms + 86400000) - X(D.start_ms)) / 2, y: h + 14, "text-anchor": "middle", text: D.heat_days[k]}, svg); }
  if (ref) { el("line", {x1: PADL, x2: W - PADR, y1: Y(ref), y2: Y(ref), stroke: css("--axis"), "stroke-width": 1}, svg);
    el("text", {x: W - PADR, y: Y(ref) - 4, "text-anchor": "end", text: `${ref} ppm`}, svg); }
  let d = "", pen = false; D.series.t.forEach((t, i) => { const v = D.series[key][i];
    if (v === null) { pen = false; return; } d += (pen ? "L" : "M") + X(t).toFixed(1) + "," + Y(v).toFixed(1); pen = true; });
  el("path", {d, fill: "none", stroke: css("--series-1"), "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round"}, svg);
  const cross = el("line", {y1: 8, y2: h - 8, stroke: css("--muted"), "stroke-width": 1, visibility: "hidden"}, svg);
  const dot = el("circle", {r: 4, fill: css("--series-1"), stroke: css("--surface-1"), "stroke-width": 2, visibility: "hidden"}, svg);
  const hit = el("rect", {x: PADL, y: 0, width: W - PADL - PADR, height: h, fill: "transparent"}, svg);
  charts.push({svg, X, Y, key, cross, dot, hit, unit});
}
function niceStep(r) { const p = Math.pow(10, Math.floor(Math.log10(r / 4))); return [1, 2, 2.5, 5, 10].map(m => m * p).find(s => r / s <= 5); }
lineChart("co2", "CO₂", "ppm", 170, D.high); lineChart("temp", "Temperature", "°C", 110); lineChart("rh", "Humidity", "%", 110);
function crosshair(i, ev) {
  for (const c of charts) { const v = D.series[c.key][i], x = c.X(D.series.t[i]);
    c.cross.setAttribute("x1", x); c.cross.setAttribute("x2", x); c.cross.setAttribute("visibility", "visible");
    if (v === null) c.dot.setAttribute("visibility", "hidden");
    else { c.dot.setAttribute("cx", x); c.dot.setAttribute("cy", c.Y(v)); c.dot.setAttribute("visibility", "visible"); } }
  const s = D.series, f = (v, u) => v === null ? "no reading" : `${v} ${u}`;
  showTip(ev, [{text: f(s.co2[i], "ppm CO₂"), key: css("--series-1")}, {text: f(s.temp[i], "°C")}, {text: f(s.rh[i], "% RH")}, {text: fmtTime(s.t[i])}]);
}
for (const c of charts) {
  c.hit.addEventListener("pointermove", ev => { const r = c.svg.getBoundingClientRect(), sx = (ev.clientX - r.left) * W / r.width;
    const ms = D.start_ms + (sx - PADL) / (W - PADL - PADR) * (D.end_ms - D.start_ms);
    crosshair(Math.max(0, Math.min(D.series.t.length - 1, Math.round((ms - D.start_ms) / 300000))), ev); });
  c.hit.addEventListener("pointerleave", () => { hideTip(); for (const k of charts) { k.cross.setAttribute("visibility", "hidden"); k.dot.setAttribute("visibility", "hidden"); } });
}

// heatmap: day x hour, mean CO2
const hm = el("div", {class: "card"}, root);
el("h2", {text: "CO₂ by hour of day"}, hm);
el("p", {class: "note", text: "Mean CO₂ for each hour, on the scale below. Blank hours had no readings."}, hm);
const seq = css("--seq").split(",").map(s => s.trim()), allV = D.heat.flat().filter(v => v !== null);
const hLo = 400, hHi = Math.max(1600, ...allV);
const HW = 960, cellW = (HW - 70) / 24, cellH = 26, hsvg = el("svg", {viewBox: `0 0 ${HW} ${7 * cellH + 30}`, role: "img", "aria-label": "CO2 heatmap"}, hm);
const colorOf = v => seq[Math.max(0, Math.min(seq.length - 1, Math.floor((v - hLo) / (hHi - hLo) * seq.length)))];
D.heat.forEach((row, r) => { el("text", {x: 62, y: r * cellH + cellH / 2 + 4, "text-anchor": "end", text: D.heat_days[r]}, hsvg);
  row.forEach((v, h) => { if (v === null) return;
    const c = el("rect", {x: 70 + h * cellW + 1, y: r * cellH + 1, width: cellW - 2, height: cellH - 2, rx: 3, fill: colorOf(v), tabindex: 0}, hsvg);
    const show = ev => showTip(ev, [{text: `${v} ppm`}, {text: `${D.heat_days[r]}, ${String(h).padStart(2, "0")}:00–${String(h + 1).padStart(2, "0")}:00`}]);
    c.addEventListener("pointermove", show); c.addEventListener("pointerleave", hideTip);
    c.addEventListener("focus", ev => { const b = c.getBoundingClientRect(); show({clientX: b.right, clientY: b.bottom}); }); c.addEventListener("blur", hideTip); }); });
for (let h = 0; h < 24; h += 3) el("text", {x: 70 + h * cellW + cellW / 2, y: 7 * cellH + 18, "text-anchor": "middle", text: String(h).padStart(2, "0")}, hsvg);
const lg = el("div", {class: "legend"}, hm); el("span", {text: `${hLo} ppm`}, lg);
seq.forEach(c => el("span", {class: "sw", style: "background:" + c}, lg)); el("span", {text: `${Math.round(hHi)}+ ppm`}, lg);

// tables
function table(parent, title, note, cols, rows, empty) {
  const c = el("div", {class: "card"}, parent); el("h2", {text: title}, c); if (note) el("p", {class: "note", text: note}, c);
  if (!rows.length) { el("p", {class: "empty", text: empty}, c); return c; }
  const sc = el("div", {class: "scroll"}, c), t = el("table", {}, sc), hr = el("tr", {}, el("thead", {}, t));
  cols.forEach(([k, label, num]) => el("th", {class: num ? "n" : "", text: label}, hr));
  const tb = el("tbody", {}, t);
  rows.forEach(r => { const tr = el("tr", {}, tb); cols.forEach(([k, , num]) => el("td", {class: num ? "n" : "", text: r[k] ?? "–"}, tr)); });
  return c;
}
const sgn = v => (v > 0 ? "+" : "") + v;
table(root, "Days", null, [["day", "Day"], ["hours", "Logged h", 1], ["co2", "CO₂ mean", 1], ["co2max", "max", 1], ["high_h", `h ≥ ${D.high}`, 1],
  ["tmin", "Temp min", 1], ["tmax", "max", 1], ["rh", "RH %", 1], ["airings", "Airings", 1], ["play_h", "Played h", 1]],
  D.daily.map(r => r.none ? {day: r.day} : r), "");
const two = el("div", {class: "two"}, root); two.style.marginBottom = "16px";
table(two, "Nights", "22:00 to 08:00, the evening's date first.", [["night", "Night"], ["peak", "Peak", 1], ["peak_at", "at", 1], ["high_h", `h ≥ ${D.high}`, 1], ["temp", "°C", 1]],
  D.nights, "No full night logged yet.");
table(two, "Airings", "Detected window openings. CO₂ before → lowest." + (D.air_note ? " *Open times before 22 Oct weren't measured (a firmware bug, now fixed)." : ""), [["when", "Opened"], ["co2", "CO₂"], ["drop", "Drop", 1], ["dtemp", "Δ °C", 1], ["dur", "Open h:mm", 1]],
  D.airings.map(r => ({...r, dtemp: sgn(r.dtemp)})), "No airings detected.");
table(root, "Play sessions", `Sessions under 3 min apart are joined. ${D.short} short one${D.short === 1 ? "" : "s"} (< 5 min, probably not games) left out.`,
  [["when", "Start"], ["until", "End", 1], ["dur", "h:mm", 1], ["parts", "Parts", 1], ["dco2", "Δ CO₂", 1], ["dtemp", "Δ °C", 1]],
  D.games.map(r => ({...r, dco2: sgn(r.dco2), dtemp: sgn(r.dtemp)})), "No games this week.");
</script></body></html>
"""

if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "last")

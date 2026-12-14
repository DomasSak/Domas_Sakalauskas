"""The training week from config.json: which days are hard, double or rest, and which
have a morning practice (every double day early; hard days in `late_days` later).

    w = Week(cfg)
    w.early, w.late, w.no_morning   # ['Mon', 'Wed', 'Fri'], ['Sat'], ['Tue', 'Thu', 'Sun']
    w.short(w.early)                # 'Mon/Wed/Fri'
"""

WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
FULL = {"Mon": "Monday", "Tue": "Tuesday", "Wed": "Wednesday", "Thu": "Thursday",
        "Fri": "Friday", "Sat": "Saturday", "Sun": "Sunday"}


class Week:
    def __init__(self, cfg):
        t = cfg["training"]
        self.usual = t["usual_week"]
        mp = t.get("morning_practice", {})
        self.early_time = mp.get("early_time", "06:00")
        self.late_time = mp.get("late_time", "morning")
        self.hard = self.of("hard")
        self.double = self.of("double")
        self.rest = self.of("rest")
        self.training = [d for d in WEEK if self.usual[d] in ("hard", "double")]
        self.early = self.double
        self.late = [d for d in mp.get("late_days", []) if self.usual.get(d) == "hard"]
        self.no_morning = [d for d in WEEK if d not in self.early and d not in self.late]

    def of(self, kind):
        return [d for d in WEEK if self.usual[d] == kind]

    @staticmethod
    def short(days, sep="/"):
        """'Mon/Wed/Fri'; three or more days in a row become a range: 'Mon-Sat'."""
        idx = [WEEK.index(d) for d in days]
        if len(idx) >= 3 and idx == list(range(idx[0], idx[0] + len(idx))):
            return f"{days[0]}-{days[-1]}"
        return sep.join(days)

    @staticmethod
    def name(days):
        """One day: its full name ('Sunday'); several: the short form."""
        return FULL[days[0]] if len(days) == 1 else Week.short(days)

    @staticmethod
    def plural(days, fallback):
        """'Sundays' for one day, else `fallback` (e.g. 'rest days')."""
        return FULL[days[0]] + "s" if len(days) == 1 else fallback

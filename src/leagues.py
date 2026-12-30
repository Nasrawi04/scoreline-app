"""Results, ratings and tables for one league, in the shape the app reads."""
import datetime as dt, json, re
from pathlib import Path
import numpy as np, pandas as pd
from clubs import key, show
from ratings import *
from sources import boxes, halves, pages, read_file, tarball, wiki_table

HERE = Path(__file__).resolve().parent.parent; DATA = HERE / "data"
# file: openfootball's files. wiki: how Wikipedia names the league and the one below. zones: places from the top and from the bottom
LEAGUES = {
 "ENG": dict(name="Premier League", repo="england", file=r"(20\d\d-\d\d)/([12])-[a-z0-9]+\.txt$", wiki=("Premier League", "EFL Championship"), head="Premier League", zones=dict(cl=4, down=3), half=False),
 "ESP": dict(name="La Liga", repo="espana", file=r"(20\d\d-\d\d)/([12])-[a-z0-9]+\.txt$", wiki=("La Liga", "Segunda División"), head="La ?[Ll]iga", zones=dict(cl=4, el=1, conf=1, down=3), h2h=True),
 "ITA": dict(name="Serie A", repo="italy", file=r"(20\d\d-\d\d)/([12])-[a-z0-9]+\.txt$", wiki=("Serie A", "Serie B"), head="Serie A", zones=dict(cl=4, el=1, conf=1, down=3), h2h=True),
 "GER": dict(name="Bundesliga", repo="deutschland", file=r"(20\d\d-\d\d)/([12])-[a-z0-9]+\.txt$", wiki=("Bundesliga", "2. Bundesliga"), head="Bundesliga", zones=dict(cl=4, el=1, conf=1, play=1, down=2)),
 "FRA": dict(name="Ligue 1", repo="europe", file=r"france/(20\d\d-\d\d)_fr([12])\.txt$", wiki=("Ligue 1", "Ligue 2"), head="Ligue 1", zones=dict(cl=4, el=1, conf=1, play=1, down=2))}
COLUMNS = ["season", "tier", "match_date", "time", "home", "away", "home_goals", "away_goals", "home_half", "away_half"]
label = lambda s: s.replace("-", "–"); before = lambda s: f"{int(s[:4]) - 1}-{s[2:4]}"

def history(code, files=None):
    c = LEAGUES[code]; rows = []
    for name, text in sorted((files or tarball(c["repo"])).items()):
        if m := re.search(c["file"], name): rows += [[m[1], int(m[2]), *r] for r in read_file(text, m[1])]
    d = pd.DataFrame(rows, columns=COLUMNS).drop_duplicates(["season", "tier", "home", "away"]); d["match_date"] = pd.to_datetime(d.match_date)
    for k in COLUMNS[6:]: d[k] = pd.to_numeric(d[k]).astype("Int64")
    return d.reset_index(drop=True)

def season_now(d, today):
    """The newest season with fixtures, from six weeks before it starts. This is what moves the app to a new season."""
    first = d[d.tier == 1].groupby("season").match_date.min(); return max(s for s, x in first.items() if x <= today + pd.Timedelta(days=42))

def with_wikipedia(d, code, season):
    """Adds the scores openfootball doesn't have yet, for this season and the one before, and this season's dates and goals."""
    c = LEAGUES[code]; ask = [f"{p}{label(s)} {w}{e}" for s in (season, before(season)) for w in c["wiki"] for p, e in (("Template:", " table"), ("", ""))]; got = pages(ask); notes = {}; names = {}; take = {}
    for s in (season, before(season)):
        for tier, w in enumerate(c["wiki"], 1):
            n, scores, off = max((wiki_table(got[t]) for t in (f"Template:{label(s)} {w} table", f"{label(s)} {w}")), key=lambda x: len(x[1])); m = (d.season == s) & (d.tier == tier)
            if s == season and tier == 1: names, take = n, off; grid_now = scores
            if not m.any(): continue
            at = {k: i for i, k in zip(d.index[m], zip(d.home[m], d.away[m]))}; lost = set(scores) - set(at)
            if lost: print(code, s, tier, "in the table but not in the fixtures:", sorted(lost)[:4], len(lost))
            for k, v in scores.items():
                if k not in at: continue
                i = at[k]
                if pd.isna(d.home_goals[i]): d.loc[i, ["home_goals", "away_goals"]] = v
                elif (d.home_goals[i], d.away_goals[i]) != v:
                    if s == season: d.loc[i, ["home_goals", "away_goals", "home_half", "away_half"]] = [*v, pd.NA, pd.NA]; notes[k] = "score"
    now = d[(d.season == season) & (d.tier == 1)]; at = {(r.home, r.away): r.Index for r in now.itertuples()}; found, goals, moved = {}, {}, 0
    titles = [f"{label(season)} {t} season" for t, _ in names.values()]; club_pages = pages(titles) if titles else {}
    for t, text in club_pages.items():
        for b in boxes(text, rf"(?:\d{{4}}[–-]\d\d )?{c['head']}\s*$"):
            side = [re.search(r"\[\[([^|\]]+)", b[x]) for x in ("team1", "team2")]; k = tuple(key(plain_name(b[x], s)) for x, s in zip(("team1", "team2"), side))
            if k in at and b["day"]: found.setdefault(k, []).append(b)
    for k, v in found.items():
        i = at[k]; days = [b["day"] for b in v if b["score"]] or [b["day"] for b in v]; day = max(set(days), key=days.count)
        if abs((pd.Timestamp(day) - d.match_date[i]).days) < 200 and pd.Timestamp(day) != d.match_date[i]: d.loc[i, "match_date"] = pd.Timestamp(day); moved += 1
        if t := next((b["time"] for b in v if b["time"]), None): d.loc[i, "time"] = t
        scores = {b["score"] for b in v if b["score"]}; have = None if pd.isna(d.home_goals[i]) else (int(d.home_goals[i]), int(d.away_goals[i])); full = [b for b in v if b["score"] and all(sum(g[0] == s for g in b["goals"]) == b["score"][s] for s in (0, 1))]
        if have is None and full and len(scores) == 1: have = full[0]["score"]; d.loc[i, ["home_goals", "away_goals"]] = have
        good = [b for b in full if b["score"] == have]
        if good: goals[k] = good[0]["goals"]; d.loc[i, ["home_half", "away_half"]] = halves(good[0]["goals"])
        elif have == (0, 0): goals[k] = []
    print(code, season, "club pages", sum(bool(v) for v in club_pages.values()), "of", len(titles), "- dates changed", moved, "- goals for", len(goals), "matches - scores corrected", list(notes)[:5])
    return d, names, take, goals

def plain_name(text, link):
    from sources import plain
    n = plain(text); return link[1] if link and key(link[1]) != key(n) and len(key(n).split()) < 2 and not key(n) in __import__("clubs").SHOW else n

def record(t, name):
    H = (t.home == name).to_numpy(); f, a = (np.where(H, t[x], t[y]).astype(int) for x, y in (("home_goals", "away_goals"), ("away_goals", "home_goals"))); part = lambda m: [int(m.sum()), int((f > a)[m].sum()), int((f == a)[m].sum()), int((f < a)[m].sum()), int(f[m].sum()), int(a[m].sum())]
    return dict(all=part(H | True), home=part(H), away=part(~H))

def build(code, today=None, files=None, test=None):
    c = LEAGUES[code]; today = pd.Timestamp(today or dt.date.today()); d = history(code, files); season = season_now(d, today); d, names, off, goals = with_wikipedia(d, code, season)
    d = d[d.home_goals.notna() | ((d.season == season) & (d.tier == 1))].copy(); d["day"] = (d.match_date - ZERO).dt.days
    early = d.index[(d.season == season) & (d.tier == 1) & d.home_goals.notna() & (d.match_date > today)]
    for i in list(early):     # two clubs sometimes swap which match is at home: then the dates swap too
        j = d.index[(d.season == season) & (d.tier == 1) & (d.home == d.away[i]) & (d.away == d.home[i]) & d.home_goals.isna() & (d.match_date <= today)]
        if len(j): d.loc[[i, j[0]], "match_date"] = d.loc[[j[0], i], "match_date"].to_numpy(); print(code, "home and away swapped:", d.home[i], d.away[i]); early = early.drop(i)
    d["day"] = (d.match_date - ZERO).dt.days
    if len(early): print(code, "played, but the date on file is later:", [(d.home[i], d.away[i], str(d.match_date[i].date())) for i in early][:6]); d.loc[early, "match_date"] = today; d.loc[early, "day"] = day_of(today)
    now = d[(d.season == season) & (d.tier == 1)].sort_values(["match_date", "home"], kind="stable"); clubs = sorted(set(now.home) | set(now.away), key=lambda k: show(k)["name"]); n = len(clubs)
    assert n in (18, 20, 16, 22) and len(now) == n * (n - 1), (code, n, len(now), clubs); wiki = {key(t): (l, x) for x, (t, l) in names.items()}; article = {key(t): t for t, _ in names.values()}; assert not wiki or set(wiki) == set(clubs), (code, set(wiki) ^ set(clubs))
    done = now[now.home_goals.notna()]; r = Ratings(d, day_of(today) + 1, **SETTINGS); newcomer = (float(r.b[2]), float(r.b[3])); rate = {k: tuple(map(float, r.club(k))) if k in r.at else newcomer for k in clubs}; base = float(r.b[0]), float(r.b[1]); at = {k: i for i, k in enumerate(clubs)}
    ex = lambda h, a: (np.exp(base[0] + base[1] + rate[h][0] - rate[a][1]), np.exp(base[0] + rate[a][0] - rate[h][1])); rows = []
    for k in clubs: rows.append(dict(key=k, page=article.get(k, ''), **show(k, *wiki.get(k, ("", ""))), attack=round(rate[k][0], 5), defence=round(rate[k][1], 5), usual=round(float(np.mean([v for o in clubs if o != k for v in (ex(k, o)[0], ex(o, k)[1])])), 4), **record(done[(done.home == k) | (done.away == k)], k), squad=[], covered=0, total=False, **({"off": off[k]} if off.get(k) else {})))
    codes = [x["code"] for x in rows]; assert len(set(codes)) == n, (code, [x for x in codes if codes.count(x) > 1])
    met = {}; old = d[(d.tier == 1) & d.home_goals.notna() & d.home.isin(clubs) & d.away.isin(clubs)].sort_values("match_date")
    for m in old.itertuples(): met.setdefault("-".join(map(str, sorted((at[m.home], at[m.away])))), []).append([str(m.match_date.date()), at[m.home], int(m.home_goals), int(m.away_goals)])
    matches = []
    for m in now.itertuples():
        x = dict(d=str(m.match_date.date()), h=at[m.home], a=at[m.away])
        if isinstance(m.time, str): x["t"] = m.time.replace(".", ":")
        if pd.notna(m.home_goals):
            x["s"] = [int(m.home_goals), int(m.away_goals)]
            if pd.notna(m.home_half): x["half"] = [int(m.home_half), int(m.away_half)]
            x["goals"] = goals.get((m.home, m.away), [])
        matches.append(x)
    h = d[(d.tier == 1) & (d.season < season) & (d.season >= "2019-20") & d.home_half.notna()]; share = float((h.home_half + h.away_half).sum() / (h.home_goals + h.away_goals).sum())
    return dict(id=code, name=c["name"], season=season, updated=str(today.date()), data_to=str(done.match_date.max().date()) if len(done) else None, share=round(share, 4), rho=RHO, base=list(base), clubs=rows, since=int(d.season.min()[:4]), zones=c["zones"], h2h=c.get("h2h", False),
                met={k: [len(v), sum((x[2] > x[3]) if x[1] == int(k.split("-")[0]) else (x[3] > x[2]) for x in v), sum(x[2] == x[3] for x in v), v[-5:]] for k, v in met.items()}, matches=matches, record=[]), d

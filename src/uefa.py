"""Champions League and Europa League. Club ratings (Elo) that move with every league and European match, then expected goals.
The same method as my Champions League project. data/uefa_base.json holds the ratings before the season named inside it."""
import datetime as dt, json, re
import numpy as np, pandas as pd
from clubs import key, show
from leagues import DATA, LEAGUES, before, label, plain_name, record
from sources import boxes, pages, plain, read_file, wiki_table

BIG, SET = {"ENG", "ESP", "GER", "ITA", "FRA"}, dict(league=10, europe=30, home=50, small=150, share=.2)
CUPS = {"UCL": dict(name="Champions League", wiki="UEFA Champions League"), "UEL": dict(name="Europa League", wiki="UEFA Europa League")}
OTHER = {"NED": ("netherlands", "nl1", "Eredivisie"), "POR": ("portugal", "pt1", "Primeira Liga"), "TUR": ("turkey", "tr1", "Süper Lig"), "GRE": ("greece", "gr1", "Super League Greece"), "SCO": ("scotland", "sco1", "Scottish Premiership")}
NICE = {"sporting cp": ("Sporting CP", "Sporting", "SCP", "#0a7a4b", "#fff"), "porto": ("Porto", "Porto", "FCP", "#0a4ea2", "#fff"), "benfica": ("Benfica", "Benfica", "SLB", "#e2231a", "#fff"), "psv eindhoven": ("PSV Eindhoven", "PSV", "PSV", "#ed1c24", "#fff"), "feyenoord": ("Feyenoord", "Feyenoord", "FEY", "#fff", "#e3171b"), "ajax": ("Ajax", "Ajax", "AJA", "#fff", "#d2122e"),
        "club brugge": ("Club Brugge", "Brugge", "CLB", "#0a5bab", "#111"), "galatasaray": ("Galatasaray", "Galatasaray", "GAL", "#a90432", "#fdb912"), "fenerbahce": ("Fenerbahçe", "Fenerbahçe", "FEN", "#0b2c6b", "#ffed00"), "celtic": ("Celtic", "Celtic", "CEL", "#018749", "#fff"), "rangers": ("Rangers", "Rangers", "RAN", "#1b458f", "#fff"), "olympiacos": ("Olympiacos", "Olympiacos", "OLY", "#d8101e", "#fff"),
        "shakhtar donetsk": ("Shakhtar Donetsk", "Shakhtar", "SHK", "#f58220", "#111"), "slavia prague": ("Slavia Prague", "Slavia", "SLA", "#d7141a", "#fff"), "sparta prague": ("Sparta Prague", "Sparta", "SPA", "#a8122a", "#ffd200"), "bodo glimt": ("Bodø/Glimt", "Bodø/Glimt", "BOD", "#ffe600", "#111"), "red star belgrade": ("Red Star Belgrade", "Red Star", "RSB", "#e2001a", "#fff"), "aek athens": ("AEK Athens", "AEK", "AEK", "#ffd800", "#111")}

class Elo:
    def __init__(self, b): self.club = {tuple(k.split("|")): v for k, v in b["club"].items()}; self.league = dict(b["league"])
    def lg(self, c): return self.league.setdefault(c, 1500 - (0 if c in BIG else SET["small"]))
    def of(self, k, c): return self.club.get((k, c), 0.) + self.lg(c)
    def play(self, h, hc, a, ac, hg, ag, europe, neutral=False):
        gap = self.of(a, ac) - self.of(h, hc) - (0 if neutral else SET["home"]); want = 1 / (1 + 10 ** (gap / 400)); got = 1. if hg > ag else .5 if hg == ag else 0.
        move = SET["europe" if europe else "league"] * np.log1p(abs(hg - ag) + 1) * (got - want); both = SET["share"] * move if hc != ac else 0.
        self.club[h, hc] = self.club.get((h, hc), 0.) + move - both; self.club[a, ac] = self.club.get((a, ac), 0.) - move + both; self.league[hc] += both; self.league[ac] -= both
    def save(self): return dict(club={"|".join(k): round(v, 4) for k, v in self.club.items()}, league={k: round(v, 4) for k, v in self.league.items()})

def cup(code, season):
    """Every match of one cup this season, from its Wikipedia pages."""
    w = f"{label(season)} {CUPS[code]['wiki']}"; names = [f"{w} league phase", f"{w} knockout phase", f"{label(season)[:4]}–{label(season)[-2:]} {CUPS[code]['wiki']} final"]; final = f"{int(season[:4]) + 1} {CUPS[code]['wiki']} final"; got = pages([*names[:2], final]); out = []
    for t, part in ((names[0], "League phase"), (names[1], "")):
        for b in boxes(got[t]):
            two = []
            for x in ("team1", "team2"):
                link, c = re.search(r"\[\[([^|\]]+)(?:\|([^\]]*))?\]\]", b[x]), re.search(r"fbaicon\|(\w+)", b[x])
                if link and c: two.append((key(link[2] or link[1]), c[1].upper(), (link[2] or link[1]).strip(), link[1].strip()))
            if len(two) < 2 or not b["day"]: continue
            stage = part or next((n for q, n in (("play-off", "Play-offs"), ("16", "Round of 16"), ("quarter", "Quarter-finals"), ("semi", "Semi-finals"), ("final", "Final")) if any(q in v.lower() for v in b["path"])), "Knockout")
            out.append(dict(b, home=two[0], away=two[1], stage=stage, no=next((int(m[1]) for v in b["path"] if (m := re.match(r"Matchday (\d+)", v))), None)))
    return out

def domestic(season, leagues, europe):
    """League results this season, for clubs from ten countries."""
    rows = []
    for c, d in leagues.items():
        for r in d[(d.season == season) & d.home_goals.notna()].itertuples(): rows.append((r.match_date, r.home, c, r.away, c, int(r.home_goals), int(r.away_goals))) if r.tier == 1 else None
    ask = [f"{p}{label(season)} {w}{e}" for _, _, w in OTHER.values() for p, e in (("Template:", " table"), ("", ""))]; got = pages(ask)
    for c, (folder, f, w) in OTHER.items():
        text = europe.get(f"{folder}/{season}_{f}.txt"); m = {}
        for r in sorted(read_file(text, season), key=lambda r: r[0]) if text else []:     # in Scotland the same two clubs can play twice at one ground
            k = (r[2], r[3]); m[k if k not in m else (*k, 2)] = r
        score = {k: (r[4], r[5]) for k, r in m.items() if r[4] is not None}; wiki = max((wiki_table(got[t])[1] for t in (f"Template:{label(season)} {w} table", f"{label(season)} {w}")), key=len); lost = [k for k in wiki if k not in m]
        if lost: print(c, "in the table but not in the fixtures:", len(lost), sorted({x for k in lost for x in k[:2]} - {x for k in m for x in k[:2]}), "against", sorted({x for k in m for x in k[:2]} - {x for k in wiki for x in k[:2]}))
        score |= {k: v for k, v in wiki.items() if k in m}; print(c, "league results", len(score)); rows += [(pd.Timestamp(m[k][0]), k[0], c, k[1], c, *v) for k, v in score.items()]
    return rows

def run(season, leagues, europe, today):
    """Ratings after every match so far, starting from the saved ones."""
    base = json.load(open(DATA / "uefa_base.json"))
    if base["season"] > season: raise SystemExit("saved ratings are newer than this season")
    while True:
        s = base["season"]; e = Elo(base); cups = {c: cup(c, s) for c in CUPS}; rows = [(d, 0, *r) for d, *r in domestic(s, leagues, europe)] + [(pd.Timestamp(b["day"]), 1, *b["home"][:2], *b["away"][:2], *b["score"], b["stage"] == "Final") for v in cups.values() for b in v if b["score"]]
        for d, eu, h, hc, a, ac, hg, ag, *n in sorted(rows, key=lambda r: (min(r[0], today), r[1], r[2])): e.play(h, hc, a, ac, hg, ag, eu, bool(n and n[0]))
        if s == season: return base, e, cups
        if len(cups["UCL"]) < 189: raise SystemExit("last season's Champions League isn't complete, so its ratings can't be carried over")
        base = {**base, **e.save(), "season": f"{int(s[:4]) + 1}-{int(s[-2:]) + 1:02d}", "history": base["history"] + [[c, str(b["day"]), b["home"][0], b["away"][0], *b["score"]] for c, v in cups.items() for b in v if b["score"]]}; json.dump(base, open(DATA / "uefa_base.json", "w"), ensure_ascii=False, separators=(",", ":"))

def build(code, season, base, e, cup_matches, today):
    v = sorted(cup_matches, key=lambda b: (b["day"], b["time"] or "", b["home"][0])); art = {x[:2]: x[3] for b in v for x in (b['home'], b['away'])}; who = {x[:2]: x[2] for b in v if b["stage"] == "League phase" for x in (b["home"], b["away"])}; ks = sorted(who, key=lambda k: who[k]); at = {k: i for i, k in enumerate(ks)}
    count = {k: sum(b["stage"] == "League phase" and k in (b["home"][:2], b["away"][:2]) for b in v) for k in ks}; assert len(ks) == 36 and set(count.values()) == {8}, (code, len(ks), count)
    a, slope, c = base["goals"][code]; elo = {k: e.of(*k) for k in ks}; mid = float(np.mean(list(elo.values()))); q = {k: slope * (x - mid) / 400 for k, x in elo.items()}; first = (a - c, 2 * c); ex = lambda h, w: (np.exp(first[0] + first[1] + q[h] - q[w]), np.exp(first[0] + q[w] - q[h]))
    done = pd.DataFrame([dict(home=b["home"][:2], away=b["away"][:2], home_goals=b["score"][0], away_goals=b["score"][1]) for b in v if b["score"] and b["stage"] == "League phase"], columns=["home", "away", "home_goals", "away_goals"]); rows = []; used = set()
    for k in ks:
        s = show(k[0], who[k]); 
        if k[0] in NICE: s = dict(zip(("name", "short", "code"), NICE[k[0]][:3]), colors=list(NICE[k[0]][3:]))
        letters = re.sub(r"[^A-Z]", "", k[0].upper()); options = [s["code"], *(letters[:2] + x for x in letters[2:]), *(letters[0] + x + k[1][0] for x in letters[1:])]; s["code"] = next(o for o in options if o not in used); used.add(s["code"])
        t = done[[h == k or w == k for h, w in zip(done.home, done.away)]]; mine = lambda x: [y == k for y in x]; r = record(t.assign(home=[1 if y else 0 for y in mine(t.home)]), 1) if len(t) else dict(all=[0] * 6, home=[0] * 6, away=[0] * 6)
        rows.append(dict(key=k[0], page=art[k], **s, country=k[1], attack=round(q[k], 5), defence=round(q[k], 5), usual=round(float(np.mean([y for o in ks if o != k for y in (ex(k, o)[0], ex(o, k)[1])])), 4), **r, squad=[], covered=0, total=False))
    keys = {k[0]: i for k, i in at.items()}; met = {}
    for _, d, h, w, hg, ag in sorted(base["history"] + [[code, str(b["day"]), b["home"][0], b["away"][0], *b["score"]] for b in v if b["score"]], key=lambda r: r[1]):
        if h in keys and w in keys: met.setdefault("-".join(map(str, sorted((keys[h], keys[w])))), []).append([d, keys[h], hg, ag])
    from sources import halves
    ms = []
    for b in v:
        x = dict(d=str(b["day"]), h=at[b["home"][:2]], a=at[b["away"][:2]], r=b["stage"] + (f", matchday {b['no']}" if b["no"] else ""))
        if b["stage"] != "League phase": x["ko"] = 1
        if b["stage"] == "Final": x["n"] = 1
        if b["time"]: x["t"] = b["time"]
        if b["score"]:
            full = len(b["goals"]) == sum(b["score"]); x.update(s=list(b["score"]), goals=b["goals"] if full else [], **({"half": halves(b["goals"])} if full else {}))
            if b["aet"]: x["aet"] = 1
        ms.append(x)
    played = [m["d"] for m in ms if "s" in m]
    return dict(id=code, name=CUPS[code]["name"], season=season, updated=str(today.date()), data_to=max(played) if played else None, share=base["share"], rho=0, base=[round(x, 5) for x in first], clubs=rows, since=2011 if code == "UCL" else 2011, zones=dict(top=8, mid=16, out=12), h2h=False, met={k: [len(y), sum((x[2] > x[3]) if x[1] == int(k.split("-")[0]) else (x[3] > x[2]) for x in y), sum(x[2] == x[3] for x in y), y[-5:]] for k, y in met.items()}, matches=ms, record=[], euro=True)

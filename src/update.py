"""Makes the data for every competition. Runs by itself every 3 hours on GitHub. Run here: python src/update.py"""
import concurrent.futures as cf, datetime as dt, json, sys, traceback
import pandas as pd
import leagues as L, uefa as U
from sources import tarball

def save(code, s):
    """Writes one competition. When a new season starts, the finished one is kept under its own name so you can still look at it."""
    f = L.DATA / f"{code}.json"
    if f.exists():
        old = json.load(open(f))
        if old["season"] < s["season"]: old["finished"] = True; json.dump(old, open(L.DATA / f"{code}-{old['season']}.json", "w"), ensure_ascii=False, separators=(",", ":")); print("NEW SEASON", code, s["season"])
        elif old["season"] == s["season"]:
            assert old["season"] == s["season"]; had, has = sum("s" in m for m in old["matches"]), sum("s" in m for m in s["matches"]); assert has >= had - 2, f"{code}: {had} results before and only {has} now"
        else: raise SystemExit(f"{code}: older season than the one saved")
        s["record"] = record(old, s)
    s["past"] = sorted(p.stem[len(code) + 1:] for p in L.DATA.glob(f"{code}-20*.json")); json.dump(s, open(f, "w"), ensure_ascii=False, separators=(",", ":"))

def record(old, s):
    """What was said before kick-off. Each match keeps the last chances saved on an earlier day than the match, and never changes after that."""
    from ratings import grid, outcome, shown
    import numpy as np
    kept = {(r["home"], r["away"], r["date"]): r for r in old.get("record", [])} if old["season"] == s["season"] else {}; C = s["clubs"]; today, soon = s["updated"], str((pd.Timestamp(s["updated"]) + pd.Timedelta(days=2)).date()); live = {(C[m["h"]]["name"], C[m["a"]]["name"], m["d"]): m for m in s["matches"]}
    for k, m in live.items():
        if "s" in m or not today < m["d"] <= soon: continue     # only from the day before or two days before
        h, a = C[m["h"]], C[m["a"]]; b = [s["base"][0] + s["base"][1] / 2, 0] if m.get("n") else s["base"]; x, y = float(np.exp(b[0] + b[1] + h["attack"] - a["defence"])), float(np.exp(b[0] + a["attack"] - h["defence"])); g = grid(x, y, s["rho"])[0]; i = int(g.argmax())
        kept[k] = dict(date=m["d"], made=dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), home=k[0], away=k[1], chance=[round(float(v), 3) for v in outcome(g[None])[0]], goals=[round(x, 2), round(y, 2)], score=[f"{i // 11}-{i % 11}", round(float(g.max()), 3)], call="-".join(str(int(v[0])) for v in shown(x, y, g[None])), real=None)
    out = []
    for k, r in kept.items():
        if k in live: r["real"] = live[k].get("s"); out.append(r)     # a match that moved to another day gets a new one
    return sorted(out, key=lambda r: r["date"])

def main():
    L.DATA.mkdir(exist_ok=True); today = pd.Timestamp(dt.datetime.now(dt.timezone.utc).date()); bad, made, tables = [], {}, {}
    with cf.ThreadPoolExecutor(5) as pool: repos = dict(zip(("england", "espana", "italy", "deutschland", "europe"), pool.map(tarball, ("england", "espana", "italy", "deutschland", "europe"))))
    for c, x in L.LEAGUES.items():
        try:
            s, d = L.build(c, today, repos[x["repo"]]); made[c] = s; tables[c] = d; save(c, s); print(c, s["season"], "results to", s["data_to"])
        except Exception: traceback.print_exc(); bad.append(c)     # that league keeps yesterday's data, the others go on
    if len(tables) == 5:
        first = json.load(open(L.DATA / "uefa_base.json"))["season"]; season = max(first, made["ENG"]["season"])
        if season > first and len(U.cup("UCL", season)) < 100: season = first     # wait for the draw at the end of August
        try:
            base, elo, cups = U.run(season, tables, repos["europe"], today)
            for c, v in cups.items():
                try: s = U.build(c, season, base, elo, v, today); made[c] = s; save(c, s); print(c, s["season"], "results to", s["data_to"])
                except Exception: traceback.print_exc(); bad.append(c)
        except (Exception, SystemExit): traceback.print_exc(); bad += ["UCL", "UEL"]
    codes = [*U.CUPS, *L.LEAGUES]; everything = {}
    for c in codes:
        f = L.DATA / f"{c}.json"
        if f.exists(): everything[c] = json.load(open(f)); t = L.DATA / f"tests/{c}.json"; everything[c]["test"] = json.load(open(t)) if t.exists() else None
    json.dump(everything, open(L.DATA / "all.json", "w"), ensure_ascii=False, separators=(",", ":")); print("all.json", (L.DATA / "all.json").stat().st_size // 1024, "KB"); return bad

if __name__ == "__main__":
    bad = main()
    if bad: sys.exit("kept the old data for: " + ", ".join(bad))

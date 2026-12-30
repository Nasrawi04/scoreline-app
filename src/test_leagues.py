"""How good are the predictions? Every match from 2019/20 is predicted from earlier matches only. Run: python src/test_leagues.py ESP"""
import json, sys
from leagues import *

def binary(p, y): p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y, float); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def main(code):
    s, d = build(code); d = d[d.home_goals.notna()].reset_index(drop=True); old = d[(d.tier == 1) & (d.season < "2019-20")]; t = walk_forward(d, "2019-20", d.season.max(), **SETTINGS)
    h, a = t.home_goals.to_numpy(int), t.away_goals.to_numpy(int); y = result(h, a); g = grid(t.xh, t.xa, RHO); p = outcome(g); oh, oa = old.home_goals.to_numpy(int), old.away_goals.to_numpy(int); o = result(oh, oa); base = np.bincount(o, minlength=3) / len(o); same = np.tile(base, (len(y), 1))
    ll = lambda q: -np.log(q[np.arange(len(y)), y]); diff = ll(same) - ll(p); rng = np.random.default_rng(0); boot = [diff[rng.integers(0, len(y), len(y))].mean() for _ in range(1000)]; tot = np.add.outer(np.arange(11), np.arange(11)); more = (g * (tot > 2)).sum((1, 2)); both = g[:, 1:, 1:].sum((1, 2)); top = g.reshape(len(g), -1).argmax(1)
    bins = pd.DataFrame(dict(p=p.ravel(), y=np.eye(3)[y].ravel())); bins["b"] = (bins.p * 10).astype(int); q = bins.groupby("b").agg(said=("p", "mean"), real=("y", "mean"), n=("y", "size")); now = (t.season == t.season.max()).to_numpy()
    out = dict(matches=len(t), right=float((p.argmax(1) == y).mean()), home=float((y == 0).mean()), loss=float(ll(p).mean()), usual=float(ll(same).mean()), gain=[float(diff.mean()), *map(float, np.percentile(boot, [2.5, 97.5]))], draws=[float(p[:, 1].mean()), float((y == 1).mean())], goals=[float((t.xh + t.xa).mean()), float((h + a).mean())], over25=[binary(more, h + a > 2), binary(np.full(len(y), (oh + oa > 2).mean()), h + a > 2)], both=[binary(both, (h > 0) & (a > 0)), binary(np.full(len(y), ((oh > 0) & (oa > 0)).mean()), (h > 0) & (a > 0))], exact=float(((top // 11 == h) & (top % 11 == a)).mean()), miss=float((q.n * (q.said - q.real).abs()).sum() / q.n.sum()), calibration=q.round(4).to_numpy().tolist(), season=dict(matches=int(now.sum()), right=float((p.argmax(1) == y)[now].mean()), loss=float(ll(p)[now].mean()), usual=float(ll(same)[now].mean())))
    (DATA / "tests").mkdir(parents=True, exist_ok=True); json.dump(out, open(DATA / f"tests/{code}.json", "w"), indent=1); return out
if __name__ == "__main__": print(sys.argv[1], json.dumps(main(sys.argv[1])))

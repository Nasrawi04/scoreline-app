"""Gets results and fixtures. History and fixtures: openfootball (CC0). This season's scores, dates and scorers: Wikipedia (CC BY-SA 4.0)."""
import datetime as dt, io, json, re, tarfile, time, urllib.parse, urllib.request
from clubs import key

AGENT = {"User-Agent": "student-football-project/1.0"}
MONTH = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
DAY = re.compile(r"^\s*\[?(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+([A-Z][a-z]{2})[ /](\d+)(?:\s+(\d{4}))?\]?\s*$")
TIME = r"^\s+(?:(\d{1,2}[:.]\d\d)\s+)?"
WITH_V = re.compile(TIME + r"(\S.*?)\s+v\s+(\S.*?)(?:\s{2,}(\d+)-(\d+)\s*(?:\((\d+)-(\d+).*)?)?\s*$")
NO_V = re.compile(TIME + r"(\S.*?)\s{2,}(\d+)-(\d+)\s*(?:\((\d+)-(\d+)[^)]*\))?\s+(\S.*?)\s*$")

def get(url, data=None):
    for wait in (10, 60, 120, 240, None):
        try: return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=AGENT), timeout=90).read()
        except Exception as e:
            if wait is None: raise
            asked = str(getattr(e, "headers", None) and e.headers.get("Retry-After") or ""); wait = min(max(wait, int(asked) if asked.isdigit() else 0), 300); print("waiting", wait, "seconds:", e); time.sleep(wait)     # when a site says "slow down", wait at least as long as it asks

def tarball(repo):
    """Every text file in an openfootball repository."""
    with tarfile.open(fileobj=io.BytesIO(get(f"https://codeload.github.com/openfootball/{repo}/tar.gz/refs/heads/master"))) as t: return {f.name.split("/", 1)[1]: t.extractfile(f).read().decode("utf-8", "replace") for f in t if f.isfile() and f.name.endswith(".txt")}

def read_file(text, season):
    """One season file into matches: day, time, home, away, goals, half-time goals. Play-offs are left out."""
    year, day, rows, league = int(season[:4]), None, [], True; num = lambda v: None if v is None else int(v)
    for line in text.splitlines():
        if re.match(r"^\s*[▪»]", line): league = not re.search(r"play-?off|play-?out|relegation|promotion|final", line, re.I)
        elif m := DAY.match(line):
            month = MONTH[m[1]]; y = int(m[3]) if m[3] else year + (month < 7 or (season == "2019-20" and month in (7, 8) and day is not None and day.year > year)); day = dt.date(y, month, int(m[2]))
        elif not league or line.lstrip().startswith("(") or re.search(r"\[(?:cancel|postpon|abandon|annul)", line): continue
        elif m := WITH_V.match(re.sub(r"\s*\[.*", "", line)): rows.append([day, m[1], key(m[2]), key(m[3]), *map(num, m.groups()[3:7])])
        elif m := NO_V.match(re.sub(r"\s*\[.*", "", line)): rows.append([day, m[1], key(m[2]), key(m[7]), *map(num, m.groups()[2:6])])
    for r in rows:
        if r[4] == r[5] == 0 and r[6] is None: r[6] = r[7] = 0     # the file leaves half-time out when a match ends 0-0
    return rows

def pages(titles):
    """Several Wikipedia pages in as few requests as possible."""
    out, back = {}, {}
    for i in range(0, len(titles), 25):
        q = {"action": "query", "prop": "revisions", "titles": "|".join(titles[i:i + 25]), "rvprop": "content", "rvslots": "main", "redirects": 1, "format": "json", "formatversion": 2}; more = {}
        while True:
            r = json.loads(get("https://en.wikipedia.org/w/api.php", urllib.parse.urlencode({**q, **more}).encode()))
            for x in r["query"].get("normalized", []) + r["query"].get("redirects", []): back[x["from"]] = x["to"]
            for p in r["query"]["pages"]:
                if "revisions" in p: out[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
            time.sleep(3)     # one calm request at a time
            if "continue" not in r: break
            more = r["continue"]
    def find(t):
        while t in back and t not in out: t = back[t]
        return out.get(t)
    return {t: find(t) for t in titles}

def clean(s): return re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>", "", s, flags=re.S)
def plain(s): return re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", re.sub(r"\{\{(?:nowrap|nobr)\|([^{}]*)\}\}", r"\1", clean(s))).replace("'''", "").strip()

def wiki_table(text):
    """The results table: who the clubs are, and every score so far. Also any points taken away."""
    s = clean(text or ""); names = {c: (t.strip(), (l or t).strip()) for c, t, l in re.findall(r"\|\s*name_([^\s=]+)\s*=\s*\[\[([^|\]]+)(?:\|([^\]]*))?\]\]", s)}; scores = {}
    for leg, h, a, v in re.findall(r"\|\s*match(\d?)_([^\s_=]+)_([^\s_=]+)\s*=([^\n]*)", s):
        m = re.search(r"(?:^|\||\s)(\d+)\s*[–-]\s*(\d+)(?:\]\])?\s*$", v.strip())
        if m and h in names and a in names: scores[(key(names[h][0]), key(names[a][0]), *([int(leg)] if leg > "1" else []))] = (int(m[1]), int(m[2]))
    return names, scores, {key(names[c][0]): int(n) for c, n in re.findall(r"\|\s*adjust_points_([^\s=]+)\s*=\s*([-+]?\d+)", s) if c in names}

def when(text):
    if m := re.search(r"(\d{4})\|(\d+)\|(\d+)", text): return dt.date(*map(int, m.groups()))
    if m := re.search(r"(\d+) ([A-Z][a-z]{2})[a-z]* (\d{4})", text): return dt.date(int(m[3]), MONTH[m[2]], int(m[1]))
    if m := re.search(r"([A-Z][a-z]{2})[a-z]* (\d+), (\d{4})", text): return dt.date(int(m[3]), MONTH[m[1]], int(m[2]))

def boxes(text, inside=None):
    """Every match box on a page: date, time, clubs, score and goals. inside: only those under a heading that starts like this."""
    s = clean(text or ""); path, out = {}, []
    for part in re.split(r"(?m)^(?==+[^=\n].*?=+\s*$)", s):
        if m := re.match(r"(=+)\s*(.*?)\s*=+\s*\n", part): path = {k: v for k, v in path.items() if k < len(m[1])} | {len(m[1]): plain(m[2])}
        if inside and not any(re.match(inside, v) for v in path.values()): continue
        for box in re.split(r"\{\{\s*(?:#invoke:\s*)?[Ff]ootball ?box", part)[1:]:
            f = {m[1]: m[2] for m in re.finditer(r"\|\s*(date|time|team1|team2|score|goals1|goals2|round|penaltyscore|aet)\s*=(.*?)(?=\n?\s*\|\s*[a-z]+\d?\s*=|\n\}\}|\Z)", box, re.S)}
            if not f.get("team1") or not f.get("team2") or not f.get("date"): continue
            score = re.search(r"(\d+)\s*[-–−‒—]\s*(\d+)", plain(f.get("score", ""))); goals = []
            for side, k in ((0, "goals1"), (1, "goals2")):
                for line in re.split(r"\*|<br ?/?>", f.get(k, "")):
                    for kind, body in re.findall(r"\{\{\s*([Gg]oals?|[Oo]g|[Pp]en)\s*\|([^}]*)\}\}", line):
                        bits = [b.strip() for b in body.split("|")]; who = re.sub(r"\s*\(.*?\)$", "", re.search(r"\[\[([^|\]]*)", line)[1] if "[[" in line else plain(line.split("{{")[0]))
                        for i, b in enumerate(bits):
                            if re.match(r"\d", b): note = re.sub(r"^[\d+'\s]+", "", b).lower() or (bits[i + 1].lower() if i + 1 < len(bits) and not re.match(r"\d", bits[i + 1]) else ""); goals.append([side, who.strip(), re.match(r"\d+(?:\+\d+)?", b)[0], "own goal" if kind.lower() == "og" or note.startswith("o") else "penalty" if kind.lower() == "pen" or note.startswith("p") else ""])
            t = re.search(r"\b(\d{1,2}:\d\d)\b", plain(f.get("time", ""))); out.append(dict(day=when(plain(f["date"])), time=t and t[1], team1=f["team1"], team2=f["team2"], score=score and (int(score[1]), int(score[2])), goals=goals, aet="aet" in f and bool(plain(f["aet"])) or "a.e.t" in f.get("score", ""), path=list(path.values())))
    return out

def halves(goals):
    first = [g[0] for g in goals if int(re.match(r"\d+", g[2])[0]) <= 45]; return [first.count(0), first.count(1)]

"""Generates animated, self-hosted stat cards (no third-party image servers).
Writes assets/github-stats.svg and assets/coding-profiles.svg.
Run by .github/workflows/stats.yml. `--demo` renders with sample numbers for a visual test."""
import json, os, sys, urllib.request
from xml.sax.saxutils import escape as E

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CFG = json.load(open(os.path.join(os.path.dirname(__file__), "profile_config.json")))
SANS = "'Segoe UI',Helvetica,Arial,sans-serif"
LANG_COL = {"Python":"#3572A5","Jupyter Notebook":"#DA5B0B","JavaScript":"#f1e05a","Java":"#b07219","HTML":"#e34c26","CSS":"#563d7c",
            "TypeScript":"#3178c6","C++":"#f34b7d","C":"#888","SQL":"#e38c00","Shell":"#89e051","R":"#198CE7"}

def post(url, payload, headers):
    req = urllib.request.Request(url, json.dumps(payload).encode(), headers, method="POST")
    return json.load(urllib.request.urlopen(req, timeout=20))

def github_data():
    tok = os.environ.get("GITHUB_TOKEN")
    if not tok: return None
    q = """query($l:String!){user(login:$l){followers{totalCount}
      contributionsCollection{contributionCalendar{totalContributions}}
      repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false){totalCount nodes{stargazerCount primaryLanguage{name}}}}}"""
    try:
        u = post("https://api.github.com/graphql", {"query": q, "variables": {"l": CFG["github_user"]}},
                 {"Authorization": f"bearer {tok}", "Content-Type": "application/json"})["data"]["user"]
        langs = {}
        for r in u["repositories"]["nodes"]:
            if r["primaryLanguage"]: langs[r["primaryLanguage"]["name"]] = langs.get(r["primaryLanguage"]["name"], 0) + 1
        return dict(repos=u["repositories"]["totalCount"], stars=sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
                    followers=u["followers"]["totalCount"],
                    contribs=u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
                    langs=sorted(langs.items(), key=lambda x: -x[1])[:5])
    except Exception as e:
        print("GitHub fetch failed:", e); return None

def leetcode_data():
    try:
        q = "query($u:String!){matchedUser(username:$u){submitStatsGlobal{acSubmissionNum{difficulty count}}}}"
        r = post("https://leetcode.com/graphql", {"query": q, "variables": {"u": CFG["leetcode_user"]}},
                 {"Content-Type": "application/json", "Referer": "https://leetcode.com"})
        d = {x["difficulty"]: x["count"] for x in r["data"]["matchedUser"]["submitStatsGlobal"]["acSubmissionNum"]}
        return dict(total=d["All"], easy=d["Easy"], medium=d["Medium"], hard=d["Hard"])
    except Exception as e:
        print("LeetCode fetch failed:", e); return None

def frame(w, h, body, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}"><defs>'
            '<linearGradient id="tl" x1="0" x2="1"><stop offset="0" stop-color="#0891b2" stop-opacity="0"/><stop offset=".5" stop-color="#22d3ee"/><stop offset="1" stop-color="#0891b2" stop-opacity="0"/></linearGradient>'
            f'<clipPath id="fc"><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="14"/></clipPath>{defs}</defs>'
            f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="14" fill="#0b1220" stroke="#164e63" stroke-width="1.5"/>'
            f'<g clip-path="url(#fc)"><rect x="-300" y="1" width="300" height="3" fill="url(#tl)"><animate attributeName="x" from="-300" to="{w}" dur="4s" repeatCount="indefinite"/></rect></g>{body}</svg>')

def fade(i, inner, dx=-12):
    return (f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" dur=".6s" begin="{0.15*i:.2f}s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" from="{dx} 0" to="0 0" dur=".6s" begin="{0.15*i:.2f}s" fill="freeze"/>{inner}</g>')

def github_card(d):
    v = lambda k: f"{d[k]:,}" if d else "—"
    b = [f'<text x="25" y="36" font-family="{SANS}" font-size="17" font-weight="700" fill="#22d3ee">{E(CFG["display_name"])}\'s GitHub Stats</text>']
    for i, (lab, key, ic) in enumerate([("Public repositories", "repos", "📦"), ("Total stars earned", "stars", "⭐"), ("Followers", "followers", "👥")]):
        y = 72 + i*27
        b.append(fade(i+1, f'<text x="25" y="{y}" font-family="{SANS}" font-size="13" fill="#94a3b8">{ic}  {lab}</text>'
                           f'<text x="270" y="{y}" font-family="{SANS}" font-size="14" font-weight="700" fill="#f1f5f9" text-anchor="end">{v(key)}</text>'))
    # ring
    cx, cy = 400, 88
    b.append(f'<circle cx="{cx}" cy="{cy}" r="46" fill="none" stroke="#164e63" stroke-width="6"/>'
             f'<circle cx="{cx}" cy="{cy}" r="46" fill="none" stroke="#22d3ee" stroke-width="6" stroke-linecap="round" stroke-dasharray="90 200" transform="rotate(-90 {cx} {cy})">'
             f'<animateTransform attributeName="transform" type="rotate" from="-90 {cx} {cy}" to="270 {cx} {cy}" dur="6s" repeatCount="indefinite"/></circle>'
             f'<text x="{cx}" y="{cy+4}" font-family="{SANS}" font-size="22" font-weight="800" fill="#f1f5f9" text-anchor="middle">{v("contribs")}</text>'
             f'<text x="{cx}" y="{cy+22}" font-family="{SANS}" font-size="9.5" fill="#94a3b8" text-anchor="middle">contributions · last year</text>')
    # language bar
    b.append(f'<text x="25" y="165" font-family="{SANS}" font-size="11" fill="#94a3b8">Top languages</text>')
    if d and d["langs"]:
        tot = sum(c for _, c in d["langs"]); x = 25; bw = 445; lx = 25
        for j, (name, c) in enumerate(d["langs"]):
            w = bw*c/tot; col = LANG_COL.get(name, "#22d3ee")
            b.append(f'<rect x="{x:.1f}" y="172" width="0" height="9" fill="{col}"><animate attributeName="width" from="0" to="{max(w-2,2):.1f}" dur="1.2s" begin="{0.8+0.2*j:.1f}s" fill="freeze"/></rect>')
            b.append(f'<circle cx="{lx+4}" cy="197" r="4" fill="{col}"/><text x="{lx+12}" y="201" font-family="{SANS}" font-size="10.5" fill="#cbd5e1">{E(name)}</text>')
            x += w; lx += 20 + len(name)*6.3
    return frame(495, 215, "".join(b))

def coding_card(lc):
    CFGH = CFG["hackerrank_skills"]
    b = [f'<text x="25" y="36" font-family="{SANS}" font-size="17" font-weight="700" fill="#22d3ee">Coding Profiles</text>',
         '<line x1="258" y1="52" x2="258" y2="196" stroke="#164e63" stroke-width="1.5"/>',
         f'<text x="25" y="68" font-family="{SANS}" font-size="12" fill="#ffa116" font-weight="700">LeetCode · @{E(CFG["leetcode_user"])}</text>',
         f'<text x="25" y="106" font-family="{SANS}" font-size="32" font-weight="800" fill="#f1f5f9">{lc["total"] if lc else "—"}</text>'
         f'<text x="{25+ (len(str(lc["total"]))*20 if lc else 26) + 8}" y="106" font-family="{SANS}" font-size="12" fill="#94a3b8">solved</text>']
    for i, (lab, key, col) in enumerate([("Easy", "easy", "#00b8a3"), ("Medium", "medium", "#ffc01e"), ("Hard", "hard", "#ef4743")]):
        y = 130 + i*24; val = lc[key] if lc else 0; w = 150*val/max(lc["total"], 1) if lc else 0
        b.append(fade(i+1, f'<text x="25" y="{y+4}" font-family="{SANS}" font-size="11" fill="#94a3b8">{lab}</text>'
                           f'<rect x="75" y="{y-4}" width="150" height="8" rx="4" fill="#164e63"/>'
                           f'<rect x="75" y="{y-4}" width="0" height="8" rx="4" fill="{col}"><animate attributeName="width" from="0" to="{w:.1f}" dur="1.2s" begin="{0.6+i*0.2:.1f}s" fill="freeze"/></rect>'
                           f'<text x="232" y="{y+4}" font-family="{SANS}" font-size="11" fill="#f1f5f9" font-weight="700">{val if lc else "—"}</text>'))
    b.append(f'<text x="280" y="68" font-family="{SANS}" font-size="12" fill="#2ec866" font-weight="700">HackerRank · @{E(CFG["hackerrank_user"])}</text>')
    x, y = 280, 92
    for i, s in enumerate(CFGH):
        w = len(s)*6.8+22
        if x + w > 480: x, y = 280, y+32
        b.append(fade(i+1, f'<rect x="{x}" y="{y}" width="{w:.1f}" height="24" rx="12" fill="#2ec866" fill-opacity=".14" stroke="#2ec866" stroke-opacity=".6"/>'
                           f'<text x="{x+w/2:.1f}" y="{y+16}" font-family="{SANS}" font-size="11" fill="#86efac" text-anchor="middle">{E(s)}</text>', 8))
        x += w + 8
    return frame(495, 215, "".join(b))

if __name__ == "__main__":
    demo = "--demo" in sys.argv
    gh = dict(repos=18, stars=12, followers=9, contribs=640, langs=[("Python",8),("Jupyter Notebook",5),("JavaScript",4),("HTML",1)]) if demo else github_data()
    lc = dict(total=210, easy=110, medium=85, hard=15) if demo else leetcode_data()
    out = os.path.join(ROOT, "assets"); os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "github-stats.svg"), "w").write(github_card(gh))
    open(os.path.join(out, "coding-profiles.svg"), "w").write(coding_card(lc))
    print("written", "(demo data)" if demo else "")

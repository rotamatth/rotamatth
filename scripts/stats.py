"""Draw assets/stats-dark.svg and assets/stats-light.svg from the GitHub GraphQL API.

Run by .github/workflows/stats.yml once a day. Needs GITHUB_TOKEN; LOGIN defaults to rotamatth.
Counts public, non-fork repositories you own (the Action's token can't read private ones).
Standard library only.
"""
import json
import os
import urllib.request
from collections import defaultdict
from xml.sax.saxutils import escape as esc

LOGIN = os.environ.get("LOGIN", "rotamatth")
# Languages that only come from bundled third-party files (pdf.js translations in the SA4 frontend).
EXCLUDE = {"Fluent"}
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
THEMES = {
    "dark": dict(surface="#161b22", border="#30363d", text="#e6edf3", muted="#8b949e", faint="#21262d", accent="#58a6ff"),
    "light": dict(surface="#f6f8fa", border="#d0d7de", text="#1f2328", muted="#59636e", faint="#eaeef2", accent="#0969da"),
}
QUERY = """query($login:String!){ user(login:$login){ createdAt
  repositories(ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC, first:100){ totalCount
    nodes{ name languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name color } } } } }
  contributionsCollection{ totalCommitContributions restrictedContributionsCount
    contributionCalendar{ totalContributions weeks{ contributionDays{ contributionCount } } } } } }"""


def fetch():
    req = urllib.request.Request("https://api.github.com/graphql",
                                 data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
                                 headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]["user"]


def render(t, u):
    langs, colors = defaultdict(int), {}
    for repo in u["repositories"]["nodes"]:
        if repo["name"].lower() == LOGIN.lower():
            continue
        for e in repo["languages"]["edges"]:
            if e["node"]["name"] in EXCLUDE:
                continue
            langs[e["node"]["name"]] += e["size"]
            colors[e["node"]["name"]] = e["node"]["color"] or t["muted"]
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:7]
    total = sum(v for _, v in top) or 1
    cc = u["contributionsCollection"]
    weeks = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cc["contributionCalendar"]["weeks"]]
    w, h = 900, 210
    b = [f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="14" fill="{t["surface"]}" stroke="{t["border"]}"/>',
         f'<text x="28" y="40" font-family="{SANS}" font-size="13" font-weight="700" fill="{t["text"]}">Languages in my public repos</text>']
    x = 28
    b.append(f'<clipPath id="bar"><rect x="28" y="56" width="400" height="12" rx="6"/></clipPath><g clip-path="url(#bar)">')
    for name, v in top:
        bw = 400 * v / total
        b.append(f'<rect x="{x:.1f}" y="56" width="{bw:.1f}" height="12" fill="{colors[name]}"/>')
        x += bw
    b.append("</g>")
    for i, (name, v) in enumerate(top):
        cx, cy = 28 + (i % 2) * 205, 96 + (i // 2) * 26
        b.append(f'<circle cx="{cx+5}" cy="{cy-4}" r="5" fill="{colors[name]}"/>'
                 f'<text x="{cx+16}" y="{cy}" font-family="{SANS}" font-size="12.5" fill="{t["text"]}">{esc(name)}'
                 f'<tspan fill="{t["muted"]}"> {100*v/total:.1f}%</tspan></text>')
    kpis = [(f'{cc["contributionCalendar"]["totalContributions"]:,}', "contributions, last 12 months"),
            (f'{cc["totalCommitContributions"] + cc["restrictedContributionsCount"]:,}', "commits incl. private repos"),
            (str(u["repositories"]["totalCount"]), "public repositories")]
    for i, (num, label) in enumerate(kpis):
        kx = 480 + i * 140
        b.append(f'<text x="{kx}" y="48" font-family="{SANS}" font-size="24" font-weight="700" fill="{t["accent"]}">{num}</text>'
                 f'<text x="{kx}" y="66" font-family="{SANS}" font-size="10.5" fill="{t["muted"]}">{esc(label)}</text>')
    if weeks:
        mx = max(weeks) or 1
        bw = 392 / len(weeks)
        for i, v in enumerate(weeks):
            bh = 90 * v / mx
            b.append(f'<rect x="{480 + i*bw:.1f}" y="{180-bh:.1f}" width="{max(bw-1.5, 1):.1f}" height="{max(bh, 1.5):.1f}" rx="1" '
                     f'fill="{t["accent"]}" opacity="{0.35 + 0.65 * v / mx:.2f}"/>')
        b.append(f'<text x="480" y="198" font-family="{SANS}" font-size="10.5" fill="{t["muted"]}">contributions per week, last 12 months</text>')
    label = "GitHub stats: " + ", ".join(f"{n} {100*v/total:.0f}%" for n, v in top) + "; " + "; ".join(f"{n} {l}" for n, l in kpis)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{esc(label)}"><title>{esc(label)}</title>{"".join(b)}</svg>\n')


if __name__ == "__main__":
    user = fetch()
    here = os.path.dirname(os.path.abspath(__file__))
    for theme, t in THEMES.items():
        with open(os.path.join(here, "..", "assets", f"stats-{theme}.svg"), "w") as f:
            f.write(render(t, user))
    print("stats updated")

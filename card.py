#!/usr/bin/env python3
"""Builds dark_mode.svg and light_mode.svg: ASCII art on the left (art.txt), a neofetch-style
card on the right (profile.toml), and live GitHub stats. Needs GITHUB_TOKEN (or `gh auth token`)."""
import datetime as dt, json, os, subprocess, tomllib, urllib.request
from xml.sax.saxutils import escape

USER = "PierreLessard"
WIDTH = 70          # characters in each right-hand row
LINE = 20           # px between rows
THEMES = {
    "dark":  dict(bg="#161b22", text="#c9d1d9", key="#ffa657", value="#a5d6ff", dots="#616e7f"),
    "light": dict(bg="#f6f8fa", text="#24292f", key="#953800", value="#0a3069", dots="#c2cfde"),
}

def gql(query, **variables):
    token = os.environ.get("GITHUB_TOKEN") or subprocess.run(
        ["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}"})
    out = json.load(urllib.request.urlopen(req))
    if "errors" in out:
        raise SystemExit(out["errors"])
    return out["data"]["user"]

def stats():
    u = gql("""query($login: String!) { user(login: $login) {
        createdAt followers { totalCount }
        repositories(ownerAffiliations: OWNER, privacy: PUBLIC, first: 100) {
          totalCount nodes { stargazerCount } }
        repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, REPOSITORY]) { totalCount } } }""",
        login=USER)
    created = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    contributions = 0
    for year in range(created.year, dt.date.today().year + 1):
        c = gql("""query($login: String!, $from: DateTime!, $to: DateTime!) { user(login: $login) {
            contributionsCollection(from: $from, to: $to) { contributionCalendar { totalContributions } } } }""",
            login=USER, **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"})
        contributions += c["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    return dict(
        created=created.date(),
        repos=u["repositories"]["totalCount"],
        stars=sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        contributed=u["repositoriesContributedTo"]["totalCount"],
        followers=u["followers"]["totalCount"],
        contributions=contributions,
    )

def uptime(start, today=None):
    today = today or dt.date.today()
    months = (today.year - start.year) * 12 + today.month - start.month
    if today.day < start.day:
        months -= 1
    anchor_y, anchor_m = divmod(start.month - 1 + months, 12)
    anchor = dt.date(start.year + anchor_y, anchor_m + 1, min(start.day, 28))
    days = (today - anchor).days
    y, m = divmod(months, 12)
    plural = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"
    return f"{plural(y, 'year')}, {plural(m, 'month')}, {plural(days, 'day')}"

def row(key, value):
    """'. Key: ....... value' padded to WIDTH, as spans."""
    parts = key.split(".")
    keytext = ".".join(parts)
    dots = WIDTH - len(". ") - len(keytext) - len(": ") - len(value) - 1
    dots = " " + "." * max(dots, 1) + " "
    keyspans = '<tspan class="dots">.</tspan>'.join(f'<tspan class="key">{escape(p)}</tspan>' for p in parts)
    return (f'<tspan class="dots">. </tspan>{keyspans}:<tspan class="dots">{dots}</tspan>'
            f'<tspan class="value">{escape(value)}</tspan>')

def header(text):
    return f"{escape(text)} " + "-" * (WIDTH - len(text) - 1)

def lines(profile, s):
    out = [header(profile["title"])]
    for i, sec in enumerate(profile["section"]):
        if sec.get("header"):
            out.append(None)
            out.append(header("- " + sec["header"]))
        elif i:
            out.append('<tspan class="dots">.</tspan>')
        for k, v in sec["rows"]:
            out.append(row(k, uptime(s["created"]) if v == "auto" else v))
    out.append(None)
    out.append(header("- GitHub Stats"))
    contributed = f" {{Contributed: {s['contributed']}}}" if s["contributed"] else ""
    out.append(row("Repos", f"{s['repos']}{contributed}"))
    out.append(row("Stars", str(s["stars"])))
    out.append(row("Followers", str(s["followers"])))
    out.append(row("Contributions", f"{s['contributions']:,}"))
    return out

def svg(theme, art, info):
    c = THEMES[theme]
    art_w = max(map(len, art)) * 9.7 + 45
    rows = max(len(art), len(info))
    w, h = int(art_w + WIDTH * 9.7 + 20), rows * LINE + 25
    body = [f'<tspan x="15" y="{30 + i * LINE}">{escape(l)}</tspan>' for i, l in enumerate(art)]
    right = [f'<tspan x="{art_w:.0f}" y="{30 + i * LINE}">{l}</tspan>' for i, l in enumerate(info) if l is not None]
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xml:space="preserve" font-family="Consolas,'DejaVu Sans Mono',Menlo,monospace" width="{w}px" height="{h}px" font-size="16px">
<style>
.key {{fill: {c['key']};}}
.value {{fill: {c['value']};}}
.dots {{fill: {c['dots']};}}
text, tspan {{white-space: pre;}}
</style>
<rect width="{w}px" height="{h}px" fill="{c['bg']}" rx="15"/>
<text fill="{c['text']}">
{chr(10).join(body)}
</text>
<text fill="{c['text']}">
{chr(10).join(right)}
</text>
</svg>
"""

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "profile.toml"), "rb") as f:
        profile = tomllib.load(f)
    art = open(os.path.join(here, "art.txt")).read().rstrip("\n").split("\n")
    info = lines(profile, stats())
    for theme in THEMES:
        with open(os.path.join(here, f"{theme}_mode.svg"), "w") as f:
            f.write(svg(theme, art, info))

if __name__ == "__main__":
    main()

"""Draws the SVG figures in the README, once for a light page and once for a dark one, from docs/evidence.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
evidence = json.loads((ROOT / "docs" / "evidence.json").read_text(encoding="utf8"))
SANS, SERIF = "Segoe UI,Helvetica,Arial,sans-serif", "Georgia,serif"
THEMES = {"dark": dict(card="#1d0a13", line="#4b2836", ink="#f8f0ea", muted="#c3aeb4", gold="#f0d9b5", rose="#e39aab", low="#6d4352"),
          "light": dict(card="#fbf5f1", line="#e2cfca", ink="#2a0f1b", muted="#735560", gold="#8a5a1c", rose="#a63c57", low="#d3b7ba")}


def text(x, y, words, size, color, anchor="start", family=SANS):
    return f'<text x="{x:.0f}" y="{y:.0f}" font-family="{family}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{words}</text>'


def save(name, theme, height, label, body):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img" '
           f'aria-label="{label}">{body}</svg>\n')
    (ROOT / "assets" / f"{name}-{theme}.svg").write_text(svg, encoding="utf8", newline="\n")


drop = evidence["demo"]["steps"][1]
old = next(g for g in drop["groups"] if g["label"].startswith("75"))
sim, new = evidence["simulation"], evidence["novelty"]
cards = [(f"{old['rate']:.0%}", f"of the oldest lost where {old['rest']:.0%} of others were", "gold"),
         (f"{max(r['rate'] for r in sim['mcar']):.1%}", "false alarms in the worst setting", "rose"),
         (f"{sim['same_as_mlinspect']['whosgone']} of 40", "harmless data sets rang a bell", "gold"),
         (f"{evidence['cost'][0]['on'] - evidence['cost'][0]['off']:.0f} ms", "added to dropna on a million rows", "rose")]
for name, t in THEMES.items():
    body = ""
    for i, (value, label, color) in enumerate(cards):
        x = 6 + i * 299
        body += (f'<rect x="{x}" y="8" width="291" height="164" rx="14" fill="{t["card"]}" stroke="{t["line"]}"/>'
                 f'<path d="M{x + 131} 40v-6a14 14 0 0 1 28 0v6" fill="none" stroke="{t[color]}" stroke-width="2"/>'
                 + text(x + 145, 100, value, 50, t[color], "middle", SERIF) + text(x + 145, 142, label, 15.5, t["muted"], "middle"))
    save("stats", name, 180, "; ".join(f"{v} {w}" for v, w, _ in cards), body)

    most = max(c["on"] for c in evidence["cost"])
    body = f'<rect x="1" y="1" width="1198" height="438" rx="14" fill="{t["card"]}" stroke="{t["line"]}"/>'
    for x, color, words in ((330, t["low"], "pandas alone"), (520, t["gold"], "pandas, watched")):
        body += f'<rect x="{x}" y="36" width="14" height="14" rx="3" fill="{color}"/>' + text(x + 24, 49, words, 18, t["muted"])
    for i, c in enumerate(evidence["cost"]):
        y = 80 + i * 70
        body += text(50, y + 28, c["name"], 20, t["ink"])
        for k, (key, color) in enumerate((("off", t["low"]), ("on", t["gold"]))):
            w = max(3, c[key] / most * 740)
            body += f'<rect x="330" y="{y + k * 23}" width="{w:.0f}" height="18" rx="3" fill="{color}"/>' + text(342 + w, y + 15 + k * 23, f"{c[key]:.0f} ms", 17, t["ink"])
    save("cost", name, 440, "Time per operation on a million rows with and without a watcher", body)

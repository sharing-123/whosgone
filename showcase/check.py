"""Fails if a number in the README differs from docs/evidence.json."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
readme = " ".join((ROOT / "README.md").read_text(encoding="utf8").split())
e = json.loads((ROOT / "docs" / "evidence.json").read_text(encoding="utf8"))
demo, real, sim = e["demo"], e["nhanes"], e["simulation"]
enrol, drop = demo["steps"]
old = next(g for g in drop["groups"] if g["label"] == "75 and over")
last = real["steps"][-1]
school = next(g for g in last["groups"] if g["label"] == "below 9th grade")
caught = {(r["n"], r["extra"]): r["caught"] for r in sim["mar"] if r["group"] == "4% group"}
worst = max(r["rate"] for r in sim["mcar"])
extra = [c["on"] - c["off"] for c in e["cost"][:4]]
expected = [
    f"removes {drop['lost'] / drop['in']:.0%} of the rows sounds", f"removes {old['rate']:.0%} of the people aged 75 or over and {old['rest']:.0%} of",
    f"from {demo['fell_before']:.1%} to {demo['fell_after']:.1%}", f"{drop['lost']} of {drop['in']:,} rows lost",
    f"make up {old['lost']} of the {drop['lost']}", f"one of the {demo['rows']:,} people",
    f"{enrol['lost']} not enrolled, {drop['lost']} without a walking test, {drop['out']:,} remaining",
    f"the {real['rows']:,} adults", f"cost {last['lost'] / last['in']:.0%} of the rows", f"took {school['rate']:.0%} of the adults",
    f"and {school['rest']:.0%} of the others", f"empty in {real['culprit']['missing']} of the {last['lost']:,} lost rows",
    f"at most {worst:.1%} of {sim['reps']:,} simulated", f"raised {e['novelty']['SimilarRemovalProbabilitiesFor']} alarms on 40",
    f"where whosgone raised {sim['same_as_mlinspect']['whosgone']}.", f"15 points was caught {caught[300, .15]:.0%} of the time",
    f"With 5,000 rows it was {caught[5000, .15]:.0%}", f"slipped by {abs(sim['mnar'][0]['bias_sd']):.2f} standard deviations",
]
wrong = [x for x in expected if x not in readme]
if not all(r["rate"] < .01 for r in sim["mcar"] if r["n"] == 5000):
    wrong.append("fewer than 1% with 5,000 rows")
if sim["mnar"][0]["caught"] or len({round(r["bias_sd"], 2) for r in sim["mnar"]}) != 1:
    wrong.append("no loss was ever reported")
if not all(120 < x < 280 for x in extra):
    wrong.append(f"a fifth of a second, measured {extra}")
for line in (x.strip() for x in demo["report"].splitlines()[3:5]):
    if line not in readme:
        wrong.append(line)
print("\n".join(wrong) or f"{len(expected) + 5} statements agree")
sys.exit(bool(wrong))

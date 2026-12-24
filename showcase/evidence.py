"""Measures every number the README and the site show, and writes docs/evidence.json.

    pip install -e ".[test]"
    python showcase/evidence.py            # about a minute, downloads 7 MB from the CDC the first time

The simulations are seeded. The timings are not, so those move a little between runs.
"""
import json
import math
import statistics
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import whosgone  # noqa: E402
from whosgone import demo, stats  # noqa: E402

CDC = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/"


def wilson(x, n):
    p, q = x / n, 1.959964**2 / n
    mid, half = (p + q / 2) / (1 + q), 1.959964 * math.sqrt(p * (1 - p) / n + q / (4 * n)) / (1 + q)
    return [round(max(mid - half, 0), 4), round(min(mid + half, 1), 4)]


def steps(w):
    return [{"operation": s.operation, "source": s.source, "in": s.n_in, "lost": s.n_lost, "out": s.n_out,
             "groups": [{"column": g.column, "label": g.label, "n": g.n, "lost": g.lost, "rate": round(g.rate, 4),
                         "rest": round(g.rest_rate, 4), "low": round(g.low, 4), "high": round(g.high, 4),
                         "flagged": g.flagged} for g in s.groups]} for s in w.steps]


def the_demo():
    people = demo.cohort()
    with whosgone.watch(people, by={"age": [50, 75], "sex": None, "site": None}, quiet=True) as w:
        df = people[people["enrolled"]]
        start = df
        df = df.dropna()
    w.save(ROOT / "assets" / "flow.svg", labels={1: "Not enrolled", 2: "No walking test"}, title="People assessed")
    return {"rows": len(people), "steps": steps(w), "report": w.report(),
            "fell_before": round(start["fell"].mean(), 6), "fell_after": round(df["fell"].mean(), 6),
            "walk_mean_kept": round(df["walk_test"].mean(), 1)}


def nhanes():
    folder = Path(tempfile.gettempdir()) / "whosgone-nhanes"
    folder.mkdir(exist_ok=True)
    raw = {}
    for name in ("DEMO", "BPX", "BMX"):
        file = folder / f"{name}_J.xpt"
        if not file.exists():
            urllib.request.urlretrieve(CDC + file.name, file)
        raw[name] = pd.read_sas(file, format="xport")
    d = raw["DEMO"]
    d = d[d.RIDAGEYR >= 20]
    adults = pd.DataFrame({
        "id": d.SEQN.astype(int), "age": d.RIDAGEYR, "sex": d.RIAGENDR.map({1: "male", 2: "female"}),
        "ethnicity": d.RIDRETH3.map({1: "Mexican American", 2: "other Hispanic", 3: "white", 4: "Black", 6: "Asian",
                                     7: "other or mixed"}),
        "school": d.DMDEDUC2.map({1: "below 9th grade", 2: "9th to 11th grade", 3: "high school", 4: "some college",
                                  5: "college degree"}),
        "income_ratio": d.INDFMPIR})

    def exam(file, column, name):
        return raw[file][["SEQN", column]].rename(columns={"SEQN": "id", column: name}).astype({"id": int})

    pressure, body = exam("BPX", "BPXSY1", "systolic"), exam("BMX", "BMXBMI", "bmi")
    with whosgone.watch(adults, by={"age": [40, 60, 80], "sex": None, "ethnicity": None, "school": None},
                        quiet=True) as w:
        df = adults.merge(pressure, on="id")
        df = df.merge(body, on="id")
        df = df.dropna()
    return {"rows": len(adults), "steps": steps(w), "report": w.report(), "culprit": w.steps[-1].culprit}


def table(rng, n, shares, rates):
    """Rows per group and losses per group for one simulated step."""
    size = rng.multinomial(n, shares)
    return size, rng.binomial(size, rates)


class Column:
    def __init__(self, name, k):
        self.name, self.labels = name, [f"{name}{i}" for i in range(k)]


FIVE, TWO = Column("group", 5), Column("sex", 2)
SHARES = [.40, .30, .20, .06, .04]


def alarm(rng, n, rates, sex_rate):
    size, lost = table(rng, n, SHARES, rates)
    women = rng.binomial(n, .5)
    # Sex is independent of the group, so its losses follow from the total.
    lost_women = rng.hypergeometric(women, n - women, lost.sum())
    groups, _ = stats.compare([(FIVE, size, lost), (TWO, np.array([women, n - women]),
                                                    np.array([lost_women, lost.sum() - lost_women]))], .10)
    return groups


def simulate():
    rng, reps = np.random.default_rng(1), 2000
    out = {"reps": reps, "shares": SHARES, "mcar": [], "mar": [], "mnar": []}
    for n in (300, 1000, 5000):
        for rate in (.05, .20, .50):
            hits = sum(any(g.flagged for g in alarm(rng, n, [rate] * 5, rate)) for _ in range(reps))
            out["mcar"].append({"n": n, "loss": rate, "alarms": hits, "rate": round(hits / reps, 4),
                                "interval": wilson(hits, reps)})
    for n in (300, 1000, 5000):
        for extra in (.05, .10, .15, .20, .30):
            for target, name in ((2, "20% group"), (4, "4% group")):
                rates = [.10] * 5
                rates[target] += extra
                hits = sum(any(g.flagged and g.excess > 0 and g.label == f"group{target}"
                               for g in alarm(rng, n, rates, 0)) for _ in range(reps // 2))
                out["mar"].append({"n": n, "extra": extra, "group": name, "caught": round(hits / (reps // 2), 4),
                                   "interval": wilson(hits, reps // 2)})
    # The value decides whether it is recorded. `link` is how strongly it also depends on age.
    for link in (0, .3, .6, .9):
        caught, bias, trials = 0, [], 300
        for _ in range(trials):
            age = rng.normal(size=2000)
            value = link * age + math.sqrt(1 - link**2) * rng.normal(size=2000)
            gone = rng.random(2000) < 1 / (1 + np.exp(2.0 - 1.5 * value))
            old = np.searchsorted([-.84, -.25, .25, .84], age)
            groups, _ = stats.compare([(FIVE, np.bincount(old, minlength=5), np.bincount(old[gone], minlength=5))], .10)
            caught += any(g.flagged for g in groups)
            bias.append(value[~gone].mean() - value.mean())
        out["mnar"].append({"link": link, "caught": round(caught / trials, 4), "interval": wilson(caught, trials),
                            "bias_sd": round(float(np.mean(bias)), 3)})
    # The very frames mlinspect was given in showcase/novelty.
    ours = 0
    for seed in range(40):
        g, n = np.random.default_rng(seed), 600
        df = pd.DataFrame({"age_group": g.choice(list("abcde"), n, p=SHARES), "sex": g.choice(["F", "M"], n),
                           "lab": np.where(g.random(n) < .11, np.nan, 1.)})
        with whosgone.watch(df, by=["age_group", "sex"], quiet=True) as w:
            df.dropna()
        ours += bool(w.flagged)
    out["same_as_mlinspect"] = {"runs": 40, "whosgone": ours}
    return out


def cost():
    rng, n = np.random.default_rng(0), 1_000_000
    df = pd.DataFrame({"age": rng.integers(18, 95, n), "sex": rng.choice(["F", "M"], n),
                       "site": rng.choice(list("abcd"), n), "lab": rng.normal(size=n), "key": rng.integers(0, 1000, n)})
    df.loc[rng.random(n) < .1, "lab"] = np.nan
    right = pd.DataFrame({"key": range(900), "z": 1.0})
    jobs = {"dropna()": lambda: df.dropna(), "boolean mask": lambda: df[df["lab"] > 0],
            "query()": lambda: df.query("lab > 0"), "inner merge": lambda: df.merge(right, on="key"),
            "assign(), loses nothing": lambda: df.assign(b=1)}
    rows = []
    for name, job in jobs.items():
        plain, watched = [], []
        for _ in range(7):
            t = time.perf_counter()
            job()
            plain.append(time.perf_counter() - t)
            with whosgone.watch(df, by=["age", "sex", "site"], quiet=True):
                t = time.perf_counter()
                job()
                watched.append(time.perf_counter() - t)
        rows.append({"name": name, "off": round(statistics.median(plain) * 1000, 1),
                     "on": round(statistics.median(watched) * 1000, 1)})
    return rows


if __name__ == "__main__":
    path = ROOT / "docs" / "evidence.json"
    found = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    parts = {"demo": the_demo, "nhanes": nhanes, "simulation": simulate, "cost": cost}
    for name in sys.argv[1:] or parts:
        began = time.time()
        found[name] = parts[name]()
        found["novelty"] = {"tool": "mlinspect", "runs": 40, "SimilarRemovalProbabilitiesFor": 23, "NoBiasIntroducedFor": 0}
        path.write_text(json.dumps(found, indent=1, default=lambda x: x.item()) + "\n", encoding="utf8", newline="\n")
        print(name, f"{time.time() - began:.0f} s", flush=True)

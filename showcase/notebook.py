"""Writes examples/whosgone.ipynb. Run it, then execute the notebook so that its outputs are real.

    python showcase/notebook.py
    jupyter nbconvert --to notebook --execute --inplace examples/whosgone.ipynb
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = "https://raw.githubusercontent.com/sharing-123/whosgone/main/assets"
SITE, REPO = "https://sharing-123.github.io/whosgone/", "https://github.com/sharing-123/whosgone"
INSTALL = "whosgone" if "--pypi" in sys.argv else "git+" + REPO
cells = []


def clip(name, alt):
    return f'<p align="center"><img src="{RAW}/{name}.webp" width="100%" alt="{alt}"></p>'


def text(source):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": source.strip().splitlines(keepends=True)})


def code(source, **metadata):
    cells.append({"cell_type": "code", "execution_count": None, "metadata": metadata, "outputs": [],
                  "source": source.strip().splitlines(keepends=True)})


text(f"""
{clip("banner", "whosgone")}

<p align="center"><a href="{SITE}"><b>Open the live 3D site</b></a> · <a href="{REPO}"><b>GitHub</b></a></p>

{clip("journey", "One camera move through all seven scenes")}
""")
text("""
# Using whosgone, step by step

pandas drops rows without comment. whosgone tells you who was in them. This notebook starts with one line of code and ends with your own file. Choose **Runtime, Run all** and read along. Nothing you load here is sent anywhere by whosgone.
""")
code(f'''
#@title The live 3D site. Scroll inside the frame
from IPython.display import HTML
HTML('<iframe src="{SITE}" width="100%" height="640" style="border:1px solid #b98a5e;border-radius:14px;background:#12060c" allow="fullscreen"></iframe>')
''', cellView="form")
text("## 1. Install")
code(f"%pip install -q {INSTALL}")
text("""
## 2. A cohort to practise on

2,000 made-up patients. One in eight is 75 or older, and many of those never had the blood test because they could not travel to the clinic.
""")
code('''
import numpy as np
import pandas as pd
import whosgone

rng = np.random.default_rng(4)
n = 2000
age = rng.normal(56, 16, n).clip(18, 95).round()
patients = pd.DataFrame({
    "patient": range(n),
    "age": age,
    "sex": rng.choice(["female", "male"], n),
    "clinic": rng.choice(["north", "south", "harbour"], n, p=[.5, .3, .2]),
    "consent": rng.random(n) < .95,
    "blood_test": np.where(rng.random(n) < np.where(age >= 75, .40, .05), np.nan, rng.normal(5, 1, n)),
    "event": rng.random(n) < 1 / (1 + np.exp(-(age - 78) / 12)),
})
patients.head()
''')
text("""
## 3. One line around your cleaning code

Put the cleaning inside a `with` block and name the columns that describe who people are. The code in the block does exactly what it did before. The report appears when the block ends.
""")
code('''
with whosgone.watch(patients, by=["age", "sex", "clinic"]) as w:
    df = patients[patients["consent"]]
    df = df.dropna()
''')
text("""
### How to read it

The first line says how many steps changed the mix of people. Below it comes the line of code, the rows it cost, and each group that was lost much more often than everyone else. The points are a difference in percentages, and the interval says how sure we can be given the number of rows. The last line names the column behind the loss. Where it says "tested", the check was run again without that column.

A step that takes from every group alike is counted and not described. The consent filter is one of those.
""")
code('''
before, after = patients.loc[patients["consent"], "event"].mean(), df["event"].mean()
print(f"event rate before dropna {before:.1%}, after {after:.1%}")
''')
text(f"""
{clip("stairs", "Figures climb two flights of stairs and some stay behind at each door")}

## 4. Choose your own age groups

Numbers are cut into fifths by default. Give cut points when your field has its own, and use `None` for columns that are already groups.
""")
code('''
groups = {"age": [50, 75], "sex": None, "clinic": None}

with whosgone.watch(patients, by=groups) as w:
    df = patients[patients["consent"]]
    df = df.dropna()
''')
text("## 5. See the numbers behind one step\n\n`w.table(2)` compares kept with excluded for step 2. SMD is the standardised mean difference, one value per column.")
code("w.table(2)")
code('''
import matplotlib.pyplot as plt

shown = [g for g in w.steps[1].groups]
fig, ax = plt.subplots(figsize=(8.5, 3.8), dpi=130)
for row, g in enumerate(shown):
    color = "#a63c57" if g.flagged and g.excess > 0 else "#b9a3a8"
    ax.plot([100 * g.low, 100 * g.high], [row, row], color=color, lw=2.5, solid_capstyle="round")
    ax.plot(100 * g.excess, row, "o", color=color, ms=7)
ax.axvline(0, color="#2a0f1b", lw=1)
ax.set_yticks(range(len(shown)), [f"{g.column} {g.label}" for g in shown])
ax.invert_yaxis()
ax.set_xlabel("Lost more often than everyone else (percentage points)")
ax.spines[["top", "right", "left"]].set_visible(False)
ax.tick_params(axis="y", length=0)
plt.tight_layout()
plt.show()
''')
text(f"""
{clip("ages", "The oldest block loses a third of its figures")}

## 6. The flow diagram for your paper

`w.flow()` draws it here and `w.save()` writes an SVG file. Give each step the reason you would print. The number is the number of the step.
""")
code('''
reasons = {1: "No consent", 2: "No blood test"}
w.save("flow.svg", labels=reasons, title="Patients assessed")
w.flow(labels=reasons, title="Patients assessed")
''')
text("""
## 7. When it stays quiet

Two cases. Losing rows evenly is not worth a report, and a filter you wrote on a watched column is taken as intended.
""")
code('''
with whosgone.watch(patients, by=groups):
    evenly = patients.sample(frac=.8, random_state=1)

with whosgone.watch(patients, by=groups):
    adults_over_50 = patients[patients["age"] >= 50]
''')
text("""
## 8. Merges lose people too

An inner merge drops every row without a partner. Here the harbour clinic sent only part of its file.
""")
code('''
arrived = np.where(patients["clinic"] == "harbour", rng.random(n) < .45, rng.random(n) < .97)
visits = pd.DataFrame({"patient": patients.loc[arrived, "patient"], "visits": 1})

with whosgone.watch(patients, by=groups):
    merged = patients.merge(visits, on="patient")
''')
text("""
## 9. Small losses that add up

No single step below is large enough to report. Together they are.
""")
code('''
frail = patients.drop(columns="blood_test")
for column in ["weight", "height", "grip"]:
    frail[column] = np.where(rng.random(n) < np.where(age >= 75, .10, .02), np.nan, 1.0)

with whosgone.watch(frail, by=groups):
    d = frail.dropna(subset=["weight"])
    d = d.dropna(subset=["height"])
    d = d.dropna(subset=["grip"])
''')
text("""
## 10. Cleaning that spans several cells

A `with` block cannot cross cells. Start and stop the watch yourself.
""")
code("w = whosgone.watch(patients, by=groups).start()")
code('d = patients.query("consent")')
code("d = d.dropna()\nw.stop();")
text("""
## 11. Use it as a check

`w.flagged` lists the steps where a group stood out, so a scheduled job can stop on it. `quiet=True` turns the printed report off, and `w.to_dict()` gives plain data for a log. `w.path(d)` raises an error if `d` did not come from the frame you watched.
""")
code('''
import json

with whosgone.watch(patients, by=groups, quiet=True) as w:
    d = patients.dropna()

print("steps that led to d:", [s.source for s in w.path(d)])
print("steps to look at:   ", [s.where for s in w.flagged])
print(json.dumps(w.to_dict()["steps"][0]["groups"][2], indent=1))
''')
text("""
## 12. Small counts are hidden

Three people in a village are easy to recognise. Counts below 5 are hidden in every table and report, and a second group is hidden with them so that nobody can subtract. Change the limit with `min_cell`.
""")
code('''
village = pd.DataFrame({"village": ["Alder"] * 6 + ["Birch"] * 60 + ["Cedar"] * 900,
                        "result": [None] * 4 + [1.0] * 2 + [None] * 7 + [1.0] * 953})
with whosgone.watch(village, by="village") as w:
    village.dropna()
w.table(1)
''')
text(f"""
## 13. Real people

NHANES is a public health survey by the CDC. These are the adults examined in 2017 and 2018, read straight from the source.

{clip("library", "One book per adult, on five shelves by schooling")}
""")
code('''
source = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/"
people = pd.read_sas(source + "DEMO_J.xpt", format="xport")
pressure = pd.read_sas(source + "BPX_J.xpt", format="xport")[["SEQN", "BPXSY1"]]
body = pd.read_sas(source + "BMX_J.xpt", format="xport")[["SEQN", "BMXBMI"]]

school = {1: "below 9th grade", 2: "9th to 11th grade", 3: "high school", 4: "some college", 5: "college degree"}
adults = people[people["RIDAGEYR"] >= 20]
adults = pd.DataFrame({"SEQN": adults["SEQN"], "age": adults["RIDAGEYR"],
                       "sex": adults["RIAGENDR"].map({1: "male", 2: "female"}),
                       "school": adults["DMDEDUC2"].map(school), "income_ratio": adults["INDFMPIR"]})

with whosgone.watch(adults, by={"age": [40, 60, 80], "sex": None, "school": None}) as w:
    study = adults.merge(pressure, on="SEQN")
    study = study.merge(body, on="SEQN")
    study = study.dropna()
''')
code('w.flow(labels={1: "No blood pressure record", 2: "No body measures", 3: "Incomplete answers"}, title="Adults interviewed")')
text(f"""
## 14. What it cannot see

If a value is missing because of the value itself, and that value has nothing to do with the columns you watch, the report stays quiet while the estimate moves. Below, high readings go missing more often.
""")
code('''
reading = rng.normal(size=n)
hidden = patients[["age", "sex", "clinic"]].assign(reading=np.where(rng.random(n) < 1 / (1 + np.exp(2 - 1.5 * reading)), np.nan, reading))

with whosgone.watch(hidden, by=groups):
    seen = hidden.dropna()

print(f"true mean {reading.mean():.2f}, mean of what is left {seen['reading'].mean():.2f}")
''')
text(f"""
{clip("lamps", "The first lamp stays dark although the bias is the same")}

A quiet report means no watched group was hit much harder than the rest. It does not mean that nothing is wrong. It works the other way too, since a changed mix of people is a reason to look and not proof of bias.

## 15. Your own file

Tick the box, run the cell, and pick a CSV. Without `by`, every column that splits into groups is used.
""")
code('''
#@title Try it on a CSV of yours
use_my_file = False #@param {type:"boolean"}

if use_my_file:
    from google.colab import files
    mine = pd.read_csv(next(iter(files.upload())))
    with whosgone.watch(mine):
        clean = mine.dropna()
''', cellView="form")
text(f"""
## On one page

| You want to | Write |
|---|---|
| watch a block of code | `with whosgone.watch(df, by=["age", "sex"]) as w:` |
| watch across cells | `w = whosgone.watch(df).start()` and later `w.stop()` |
| use your own cut points | `by={{"age": [50, 75], "sex": None}}` |
| report only larger gaps | `threshold=0.20` |
| read the report again | `print(w.report())` |
| compare kept with excluded | `w.table(2)` |
| draw the flow diagram | `w.flow(labels={{1: "No consent"}})` |
| save it | `w.save("flow.svg")` |
| fail a job | `assert not w.flagged` |

The list of pandas methods it follows, the error rates and the related tools are in the [README]({REPO}#readme). If a report is right but annoying, please [open an issue]({REPO}/issues).
""")

for i, cell in enumerate(cells):
    cell["id"] = f"cell-{i:02d}"
notebook = {"cells": cells, "metadata": {"colab": {"provenance": [], "toc_visible": True},
                                         "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                         "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
(ROOT / "examples").mkdir(exist_ok=True)
(ROOT / "examples" / "whosgone.ipynb").write_text(json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
print(len(cells), "cells")

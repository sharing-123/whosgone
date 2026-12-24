<p align="center"><img src="assets/banner.webp" width="100%" alt="whosgone. Tells you who disappears each time pandas drops rows."></p>

<h1 align="center">whosgone</h1>

<p align="center">Tells you who disappears each time pandas drops rows.</p>

<p align="center">
  <a href=".github/workflows/ci.yml"><img src="https://img.shields.io/badge/tests-Linux_·_Windows_·_macOS-8d3f55?style=flat-square&labelColor=1d0a13" alt="Tested on Linux, Windows and macOS"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Python-3.11_to_3.14-b98a5e?style=flat-square&labelColor=1d0a13" alt="Python 3.11 to 3.14"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/pandas-2.2_to_3-8d3f55?style=flat-square&labelColor=1d0a13" alt="pandas 2.2 to 3"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-b98a5e?style=flat-square&labelColor=1d0a13" alt="MIT license"></a>
  <a href="https://colab.research.google.com/github/sharing-123/whosgone/blob/main/examples/whosgone.ipynb"><img src="https://colab.research.google.com/assets/colab-badge.svg" alt="Open in Colab"></a>
</p>

<p align="center"><a href="#try-it">Try it</a> · <a href="#using-it">Using it</a> · <a href="#on-real-people">On real people</a> · <a href="#how-far-to-trust-it">How far to trust it</a> · <a href="#what-it-follows">What it follows</a> · <a href="docs/novelty.md">Related tools</a></p>

<picture>
  <source media="(prefers-color-scheme: light)" srcset="assets/stats-light.svg">
  <img src="assets/stats-dark.svg" width="100%" alt="34% of the oldest lost where 5% of others were. 4.9% false alarms in the worst setting. 1 of 40 harmless data sets rang a bell.">
</picture>

<a href="https://sharing-123.github.io/whosgone/"><img src="assets/journey.webp" width="100%" alt="One camera move through all seven scenes"></a>

The clip above is a recording. The [live version](https://sharing-123.github.io/whosgone/) follows your scroll.

A `dropna()` that removes 9% of the rows sounds harmless. In the synthetic cohort above it removes 34% of the people aged 75 or over and 5% of everyone else, because the oldest could not come in for a walking test. The share of people who had a fall drops from 19.3% to 18.3% and no warning is printed. whosgone watches the DataFrame, compares the rows that stayed with the rows that went, and speaks up when one group was hit much harder than the rest.

## Try it

It needs Python 3.11 or newer and pandas 2.2 or newer.

```bash
pip install whosgone
whosgone
```

The second command runs the demo. On your own data it is one extra line.

```python
import whosgone

with whosgone.watch(df, by=["age", "sex", "site"]):
    df = df[df["enrolled"]]
    df = df.dropna()
```

When the block ends, this goes to stderr.

```
whosgone: 1 of 2 steps changed who is in the data

  demo.py:32  df.dropna()
    480 of 5,573 rows lost (9%)
    age 75 and over lost 34%, everyone else 5%, +29 points (95% interval +24 to +34, adjusted for 7 comparisons)
    Fix: 'walk_test' is empty in 480 of the rows that went. Leaving 'walk_test' out of the check loses 0 rows
    instead of 480 and no group stands out (tested). Drop the column from the check, impute it, or report the loss.
```

The word "tested" is literal. The check was repeated on your data without that column before the sentence was printed.

<img src="assets/stairs.webp" width="100%" alt="6,000 small crystal figures climb two flights of stairs and some are left on a ledge at each door">

Each figure is one of the 6,000 people. Champagne marks those of 75 or over, who make up 218 of the 480 left on the upper ledge.

<img src="assets/ages.webp" width="100%" alt="Three blocks of figures by age. A third of the oldest block turns pale and lifts away">

## Using it

The [notebook](https://colab.research.google.com/github/sharing-123/whosgone/blob/main/examples/whosgone.ipynb) walks through all of this with output, from a first cohort to a CSV of your own, and needs nothing installed.

| You want to | Write |
|---|---|
| watch a block of code | `with whosgone.watch(df, by=["age", "sex"]) as w:` |
| watch across notebook cells | `w = whosgone.watch(df).start()` and later `w.stop()` |
| set your own cut points | `by={"age": [50, 75], "sex": None}` |
| report only larger gaps | `threshold=0.20` |
| hide more or fewer small counts | `min_cell=11` |
| print nothing | `quiet=True` |
| read the report again | `print(w.report())` |
| compare kept with excluded at step 2 | `w.table(2)` |
| draw or save the flow diagram | `w.flow()` or `w.save("flow.svg")` |
| get plain data for a log | `w.to_dict()` |
| stop a job when a group stands out | `assert not w.flagged` |
| check that a result was followed | `w.path(result)` |

Leave out `by` and it uses every column that splits into groups. Numbers are cut into fifths unless you give cut points, as in `by={"age": [50, 75], "sex": None}`. A filter written on a watched column, such as `df[df["age"] >= 18]`, is taken as intended and never flagged for that column.

## The figure for the paper

```python
w.save("flow.svg", labels={1: "Not enrolled", 2: "No walking test"}, title="People assessed")
```

<p align="center"><img src="assets/flow.svg" width="82%" alt="Flow diagram. 6,000 assessed, 427 not enrolled, 480 without a walking test, 5,093 remaining"></p>

<img src="assets/flow.webp" width="100%" alt="The same flow diagram as plates of glass joined by gold rods">

The layout follows the CONSORT and STROBE habit of a main column with exclusions to the side. Any count from 1 to 4 is hidden in the group results, together with a second group so that it cannot be worked out by subtraction. Change the limit with `min_cell`. The total for each step is always shown, and so is the code of the step unless you give it a label. Check for names or identifiers in there before you share a report.

## On real people

NHANES is a public health survey run by the CDC. We took the 5,569 adults in the 2017 to 2018 round, joined blood pressure and body measurements, and dropped incomplete rows.

<img src="assets/library.webp" width="100%" alt="Five bookcases by education. Books slide out where a row was dropped, most often from the shortest case">

The `dropna()` cost 24% of the rows. It took 37% of the adults who left school before 9th grade and 22% of the others. The column mostly responsible is the income ratio, empty in 697 of the 1,252 lost rows. Taken from start to finish, people of 80 or over were also lost 11 points more often than the rest, which no single step showed. These are unweighted counts of participants and say nothing about the population of the United States.

## How far to trust it

A group is reported when it was lost at least 10 points more often than everyone else and the interval for that difference excludes zero. The interval is Newcombe's, widened for every group compared in the step. We simulated both kinds of error.

<img src="assets/bells.webp" width="100%" alt="Two racks of forty bells. 23 ring on the left and 1 rings on the right">

With values missing purely at random, it raised a false alarm in at most 4.9% of 2,000 simulated data sets per setting, and in fewer than 1% of those with 5,000 rows. mlinspect, the closest existing tool, has a check on removal ratios that raised 23 alarms on 40 harmless data sets where whosgone raised 1. Its other check raised none on those, and also missed the elderly in our cohort at its default setting. [Related tools](docs/novelty.md) has the details.

<img src="assets/columns.webp" width="100%" alt="Fifteen glass columns showing how often a gap is caught for a group of 4% of the data">

Small groups in small data go unnoticed. With 300 rows and a group of 4%, a gap of 15 points was caught 25% of the time. With 5,000 rows it was 94%. A quiet report on a small table is weak evidence.

<img src="assets/lamps.webp" width="100%" alt="Four lanterns. The first stays dark although the bias is the same as in the others">

It also cannot see a value that goes missing because of the value itself. In 300 simulations per lamp the mean slipped by 0.22 standard deviations every time. When the value had nothing to do with age, no loss was ever reported. No tool that sees only the observed data can fix that. The reverse holds as well, since a change in who is present is not proof that your estimate is biased.

## What it follows

It tracks `dropna`, `drop_duplicates`, `query`, `drop`, boolean masks, `loc`, `iloc`, `head`, `tail`, `sample`, `nlargest`, `nsmallest`, `merge`, `join` and `groupby().filter()`. Methods that keep every row, such as `assign` or `sort_values`, are followed without being logged. Stacking frames with `concat`, aggregating, and writing to a file and back all break the trail. So does `from pandas import merge` when it ran before the watch began. `w.path(result)` raises an error if `result` was not followed, which makes a good last line. Polars is not supported yet.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#2a0f1b", "primaryTextColor": "#f8f0ea", "primaryBorderColor": "#b98a5e", "lineColor": "#b7808d", "edgeLabelBackground": "#2a0f1b", "tertiaryTextColor": "#f8f0ea"}}}%%
flowchart LR
  A["your line of code"] --> B["pandas runs as usual"]
  B --> C["result goes back untouched"]
  B --> D["which rows survived"]
  D --> E["loss per group against the rest"]
  E --> F{"10 points and beyond chance"}
  F -->|yes| G["report, with line and column"]
  F -->|no| H["counted, not mentioned"]
```

pandas always runs first with your own arguments. If the bookkeeping fails, your code continues and the failure is listed at the end of the report. The tests run 33 operations on up to six kinds of index with and without a watcher, compare the results, and check the lost rows against a hidden row number. Nothing leaves your machine.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="assets/cost-light.svg">
  <img src="assets/cost-dark.svg" width="100%" alt="Time per operation on a million rows, with and without a watcher">
</picture>

Each step that loses rows costs roughly a fifth of a second per million rows with three columns watched. That is several times slower than a bare mask, so keep the block around the cleaning and not around a loop.

<p align="center"><img src="assets/phone.webp" width="38%" alt="The showcase on a phone"></p>

## Running the evidence again

```bash
pip install -e ".[test]" playwright pillow
python showcase/evidence.py     # every number above, into docs/evidence.json
python showcase/figures.py      # the charts
python showcase/check.py        # fails if this page and the evidence disagree
python showcase/record.py       # the animations, from the WebGL page in docs/
```

The NHANES files are in the public domain and are downloaded from the CDC. [CONTRIBUTING](CONTRIBUTING.md) explains how to add a pandas method. MIT licensed.

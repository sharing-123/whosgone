"""The formulas against other people's implementations."""
import numpy as np
import pandas as pd
import pytest
from statsmodels.stats.proportion import confint_proportions_2indep

from whosgone import stats


@pytest.mark.parametrize("a, n, b, m", [(56, 70, 48, 80), (9, 10, 3, 10), (0, 20, 5, 200), (30, 30, 1, 400)])
def test_newcombe_against_statsmodels(a, n, b, m):
    ours = stats.newcombe(a, n, b, m, 1.959963984540054)
    assert ours == pytest.approx(confint_proportions_2indep(a, n, b, m, method="newcomb"), abs=1e-9)


def test_smd_against_tableone():
    from tableone import TableOne
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"gone": rng.random(500) < .3, "x": rng.normal(size=500), "c": rng.choice(list("abc"), 500)})
    df.loc[df.gone, "x"] += .5
    df.loc[df.gone & (rng.random(500) < .4), "c"] = "a"
    table = TableOne(df, columns=["x", "c"], categorical=["c"], groupby="gone", smd=True, pval=False).tableone
    column = [c for c in table.columns if "SMD" in c[1]][0]
    theirs = [abs(float(v)) for v in table[column] if v not in ("", None)]
    x = stats.smd_numeric(df.x[df.gone].to_numpy(), df.x[~df.gone].to_numpy())
    counts = [np.array([((df.c == k) & (df.gone == v)).sum() for k in "abc"]) for v in (True, False)]
    assert abs(x[0]) == pytest.approx(theirs[0], abs=6e-4)
    assert stats.smd_categorical(*counts) == pytest.approx(theirs[1], abs=6e-4)
    assert x[1] < x[0] < x[2]

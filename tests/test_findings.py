"""One case that must be reported and one that must stay quiet, for every judgement the tool makes."""
import json
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
import pytest

import whosgone


def make(n=2000, old=.4, young=.05, seed=0):
    rng = np.random.default_rng(seed)
    group = rng.choice(["old", "young"], n, p=[.15, .85])
    lab = np.where(rng.random(n) < np.where(group == "old", old, young), np.nan, 1.0)
    return pd.DataFrame({"group": group, "site": rng.choice(list("abc"), n), "lab": lab, "x": rng.normal(size=n)})


def run(df, action, **options):
    with whosgone.watch(df, **{"by": ["group", "site"], "quiet": True, **options}) as w:
        result = action(df)
    assert w.failures == []
    return w


def test_dropna_loud():
    df = make()
    w = run(df, lambda d: d.dropna())
    [step] = w.flagged
    assert [(g.column, g.label) for g in w._worth_saying(step.flagged)] == [("group", "old")]
    text = w.report()
    assert "group old lost 38%, everyone else 5%" in text and "d.dropna()" in text and "test_findings.py:" in text
    assert step.culprit["column"] == "lab" and step.culprit["lost_without"] == 0
    assert "no group stands out (tested)" in text


def test_dropna_quiet():
    w = run(make(old=.1, young=.1), lambda d: d.dropna())
    assert w.steps and not w.flagged and "no group was lost" in w.report() and "\n" not in w.report()


def test_missing_group_itself_is_not_news():
    df = make(old=.05)
    df.loc[df.index % 5 == 0, "site"] = None
    w = run(df, lambda d: d.dropna(subset=["site"]))
    assert not w.flagged
    w = run(df.assign(lab=df.lab.where(df.site.notna())), lambda d: d.dropna(subset=["lab"]))
    assert [g.label for g in w._worth_saying(w.flagged[0].flagged)] == ["(missing)"]


def test_missing_group_is_not_news_overall_either():
    df = make(old=.05)
    df.loc[df.index % 5 == 0, "site"] = None
    w = run(df, lambda d: d[d.x > -1].dropna())
    assert len(w.steps) == 2 and not w.flagged and "\n" not in w.report()


@pytest.mark.parametrize("action", [
    lambda d: d[d.group == "old"], lambda d: d.loc[d["group"] == "old"], lambda d: d.query("group == 'old'"),
    lambda d: d[(d.group == "old") & (d.x < 9)], lambda d: d.loc[(d["group"] == "old"), ["x", "group"]]])
def test_deliberate_selection_quiet(action):
    w = run(make(), action)
    assert not w.flagged and w.steps[0].selected_on == ("group",)


def test_selection_on_something_else_loud():
    assert run(make(), lambda d: d[d.lab.notna()]).flagged
    assert run(make(), lambda d: d[d.lab.notna()][["group", "x"]]).flagged
    assert run(make(), lambda d: d.query("lab == lab")).flagged


def test_merge_loud_and_quiet():
    rng = np.random.default_rng(3)
    df = make().assign(id=range(2000))
    even = df.loc[rng.random(2000) < .8, ["id"]].assign(v=1)
    skewed = df.loc[rng.random(2000) < np.where(df.group == "old", .4, .9), ["id"]].assign(v=1)
    assert not run(df, lambda d: d.merge(even)).flagged
    w = run(df, lambda d: d.merge(skewed))
    assert w.flagged and "how='left'" in w.report()
    assert not run(df, lambda d: d.merge(skewed, how="left")).steps


def test_small_losses_that_add_up():
    df = make(old=0, young=0)
    rng = np.random.default_rng(5)
    for c in "pqr":
        df[c] = np.where(rng.random(2000) < np.where(df.group == "old", .10, .02), np.nan, 1)

    def action(d):
        d = d.dropna(subset=["p"])
        d = d.dropna(subset=["q"])
        return d.dropna(subset=["r"])

    w = run(df, action)
    assert not w.flagged and "From start to finish" in w.report() and "group old" in w.report()
    for c in "pqr":
        df[c] = np.where(rng.random(2000) < .06, np.nan, 1)
    assert "From start to finish" not in run(df, action).report()


def test_a_loop_speaks_once():
    w = run(make(), lambda d: [d.dropna() for _ in range(5)])
    assert len(w.flagged) == 5 and w.report().count("d.dropna()") == 1 and "5 times" in w.report()


def test_threshold():
    df = make(old=.2, young=.05)
    assert run(df, lambda d: d.dropna()).flagged
    assert not run(df, lambda d: d.dropna(), threshold=.3).flagged


def test_small_counts_never_shown():
    df = pd.DataFrame({"g": ["rare"] * 6 + ["mid"] * 60 + ["big"] * 900,
                       "lab": [None] * 4 + [1.0] * 2 + [None] * 7 + [1.0] * 953})
    w = run(df, lambda d: d.dropna(), by="g")
    assert w.flagged and "counts too small to show" in w.report()
    table = w.table(1)
    assert table.loc[("g", "rare"), "excluded"] == "hidden" == table.loc[("g", "mid"), "excluded"]
    assert table.loc[("g", "big"), "excluded"] == 0
    groups = {g["label"] if "label" in g else g["group"]: g for g in w.to_dict()["steps"][0]["groups"]}
    assert groups["rare"].get("hidden") and "lost" not in groups["rare"] and groups["mid"].get("hidden")
    assert "67%" not in w.report() + w.flow()
    assert "67%" in run(df, lambda d: d.dropna(), by="g", min_cell=1).report()


def test_json_and_svg():
    df = make().rename(columns={"lab": "a<b&c"})
    w = run(df, lambda d: d[d["a<b&c"] < 2])
    json.dumps(w.to_dict(), allow_nan=False)
    svg = w.flow()
    ET.fromstring(svg)
    assert svg._repr_svg_() == svg and "a&lt;b&amp;c" in svg
    assert "No sample" in w.flow(labels={1: "No sample"})


def odd_frames():
    n = 60
    base = pd.DataFrame({"g": ["a", "b"] * 30, "v": [1.0, None, 3.0] * 20})
    yield "empty", base.iloc[:0]
    yield "one row", base.iloc[:1]
    yield "all missing", base.assign(g=None, v=np.nan)
    yield "category", base.assign(g=base.g.astype("category"))
    yield "dates", base.assign(g=pd.date_range("2024-01-01", periods=n))
    yield "dates with zone", base.assign(g=pd.date_range("2024-01-01", periods=n, tz="Asia/Jakarta"))
    yield "mixed", base.assign(g=[1, "x", None, (1, 2)] * 15)
    yield "booleans", base.assign(g=[True, False] * 30)
    yield "nullable", base.assign(g=pd.array([1, None, 3] * 20, dtype="Int64"))
    yield "text type", base.assign(g=pd.array(["é", None, "日本"] * 20, dtype="string"))
    yield "infinite", base.assign(g=[np.inf, -np.inf, *range(58)])
    yield "two level columns", base.set_axis(pd.MultiIndex.from_tuples([("p", "g"), ("p", "v")]), axis=1)
    yield "repeated names", pd.concat([base, base[["v"]]], axis=1)


@pytest.mark.parametrize("name, df", list(odd_frames()), ids=lambda x: x if isinstance(x, str) else "")
def test_odd_frames(name, df):
    by = [("p", "g")] if name == "two level columns" else ["g"]
    plain = df.dropna()
    with whosgone.watch(df, by=by, quiet=True) as w:
        got = df.dropna()
        half = df[(df.iloc[:, 1] > 2).to_numpy()]
    pd.testing.assert_frame_equal(got, plain)
    assert w.failures == []
    w.report(), w.flow(), json.dumps(w.to_dict(), allow_nan=False)
    for s in w.steps:
        w.table(s)
        assert s.n_lost == len(df) - s.n_out


def test_bad_arguments():
    df = make()
    with pytest.raises(TypeError, match="pandas DataFrame"):
        whosgone.watch([1])
    with pytest.raises(KeyError, match="nope"):
        whosgone.watch(df, by="nope")
    with pytest.raises(ValueError, match="too many"):
        whosgone.watch(df.assign(id=[f"p{i}" for i in range(2000)]), by="id")
    with pytest.raises(ValueError, match="empty"):
        whosgone.watch(df, by=[])
    with pytest.raises(ValueError, match="not numeric"):
        whosgone.watch(df, by={"site": [1]})
    with pytest.raises(ValueError, match="between 0 and 1"):
        whosgone.watch(df, threshold=10)
    with pytest.raises(ValueError, match="share the name"):
        whosgone.watch(pd.concat([df, df], axis=1), by="site")


def test_columns_chosen_when_none_are_named():
    df = make().assign(id=range(2000), note=[f"n{i}" for i in range(2000)], same=1)
    assert [g.name for g in whosgone.watch(df).groupings] == ["group", "site", "lab", "x"]


def test_cut_points():
    df = pd.DataFrame({"age": range(100)})
    g = whosgone.watch(df, by={"age": [50, 75]}).groupings[0]
    assert g.labels[:3] == ["under 50", "50 to under 75", "75 and over"]
    assert np.bincount(g.codes(df.age)).tolist() == [50, 25, 25]

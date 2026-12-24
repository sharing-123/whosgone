"""Each operation loses the rows we know it loses, and pandas behaves as if nobody watched."""
import numpy as np
import pandas as pd
import pytest

import whosgone

N = 400


def people(index=None):
    rng = np.random.default_rng(1)
    df = pd.DataFrame({"sex": rng.choice(["F", "M"], N), "age": rng.integers(18, 95, N),
                       "lab": rng.normal(size=N), "key": rng.integers(0, 20, N)})
    df.loc[rng.random(N) < .2, "lab"] = np.nan
    if index is not None:
        df.index = index
    return df


LIMIT = 40
OPERATIONS = {
    "dropna": lambda d: d.dropna(),
    "dropna_subset": lambda d: d.dropna(subset=["lab"]),
    "dropna_name": lambda d: d.dropna(subset="lab"),
    "dropna_renumber": lambda d: d.dropna(ignore_index=True),
    "drop_duplicates": lambda d: d.drop_duplicates(["sex", "age"]),
    "mask": lambda d: d[d.age > LIMIT],
    "mask_array": lambda d: d[(d.age > LIMIT).to_numpy()],
    "mask_list": lambda d: d[(d.age > LIMIT).tolist()],
    "mask_nullable": lambda d: d[d.age.astype("Int64") > LIMIT],
    "slice": lambda d: d[10:50],
    "query": lambda d: d.query("age > 40 and lab < 1"),
    "query_local": lambda d: (lambda bound: d.query("age > @bound"))(LIMIT),
    "loc_mask": lambda d: d.loc[d.age > LIMIT],
    "loc_mask_columns": lambda d: d.loc[d.age > LIMIT, ["sex", "lab"]],
    "loc_callable": lambda d: d.loc[lambda x: x.age > LIMIT],
    "iloc_slice": lambda d: d.iloc[5:90],
    "iloc_list": lambda d: d.iloc[[3, 1, 2]],
    "iloc_both": lambda d: d.iloc[5:90, [0, 1]],
    "head": lambda d: d.head(30),
    "tail": lambda d: d.tail(30),
    "merge": lambda d: d.merge(pd.DataFrame({"key": range(10), "z": 1}), on="key"),
    "merge_repeats": lambda d: d.merge(pd.DataFrame({"key": [1, 1, 2], "z": 1}), on="key"),
    "merge_function": lambda d: pd.merge(d, pd.DataFrame({"key": range(10), "z": 1})),
    "merge_as_right": lambda d: pd.DataFrame({"key": range(10), "z": 1}).merge(d, on="key"),
    "merge_other_names": lambda d: d.merge(pd.DataFrame({"k": range(10)}), left_on="key", right_on="k"),
    "merge_index": lambda d: d.merge(pd.DataFrame({"z": 1}, index=range(10)), left_on="key", right_index=True),
    "join_on": lambda d: d.join(pd.DataFrame({"z": 1}, index=range(10)), on="key", how="inner"),
}
UNIQUE_ONLY = {
    "sample": lambda d: d.sample(50, random_state=1),
    "sample_unseeded": lambda d: d.sample(50),
    "nlargest": lambda d: d.nlargest(20, "age"),
    "drop_rows": lambda d: d.drop(index=d.index[:25]),
    "group_filter": lambda d: d.groupby("key").filter(lambda g: len(g) > 20),
    "loc_labels": lambda d: d.loc[d.index[:7]],
}
INDEXES = {
    "range": None,
    "text": [f"p{i}" for i in range(N)],
    "shuffled": np.random.default_rng(2).permutation(N),
    "dates": pd.date_range("2020-01-01", periods=N),
    "repeats": np.repeat(np.arange(N // 4), 4),
    "two levels": pd.MultiIndex.from_product([range(N // 4), list("abcd")]),
}
CASES = [(o, i) for o in OPERATIONS for i in INDEXES] + [(o, i) for o in UNIQUE_ONLY for i in INDEXES if i != "repeats"]


@pytest.mark.parametrize("operation, index", CASES)
def test_result_untouched_and_loss_exact(operation, index):
    run = {**OPERATIONS, **UNIQUE_ONLY}[operation]
    df = people(INDEXES[index])
    copy = df.copy()
    # A hidden row number tells the truth about who survived.
    truth = run(df.assign(row=np.arange(N)))if operation not in ("dropna", "loc_mask_columns", "iloc_both", "sample_unseeded") else None
    np.random.seed(3)
    plain = run(df)
    np.random.seed(3)
    with whosgone.watch(df, by=["sex", "age"], quiet=True) as w:
        watched = run(df)
        kept_alive = watched
    pd.testing.assert_frame_equal(watched, plain)
    pd.testing.assert_frame_equal(df, copy)
    assert not df.attrs and not watched.attrs
    assert w.failures == []
    step = w._log[-1]
    assert step.n_in == N and step.n_out == len(plain)
    if truth is not None:
        lost = np.setdiff1d(np.arange(N), truth["row"])
        assert step.n_lost == len(lost)
        for g in step.groups:
            if g.column == "sex":
                assert g.lost == (copy["sex"].to_numpy()[lost] == g.label).sum()
    assert step.file == __file__


def test_pandas_is_put_back():
    before = (pd.DataFrame.dropna, pd.DataFrame.__getitem__, pd.merge, pd.DataFrame.__finalize__)
    with whosgone.watch(people(), quiet=True):
        assert pd.DataFrame.dropna is not before[0]
        with whosgone.watch(people(), quiet=True):
            pass
        assert pd.DataFrame.dropna is not before[0]
    assert (pd.DataFrame.dropna, pd.DataFrame.__getitem__, pd.merge, pd.DataFrame.__finalize__) == before
    with pytest.raises(ZeroDivisionError):
        with whosgone.watch(people(), quiet=True):
            1 / 0
    assert pd.DataFrame.dropna is before[0]


def test_user_errors_pass_through():
    df = people()
    with whosgone.watch(df, quiet=True) as w:
        with pytest.raises(KeyError):
            df.dropna(subset=["nope"])
        with pytest.raises(KeyError):
            df["nope"]
        with pytest.raises(KeyError):
            df.merge(df, on="nope")
        with pytest.raises(pd.errors.UndefinedVariableError):
            df.query("nope > 1")
        assert len(df.dropna()) < N
    assert len(w.steps) == 1


def test_inplace():
    df = people()
    n = int(df.lab.notna().sum())
    with whosgone.watch(df, by="sex", quiet=True) as w:
        assert df.dropna(inplace=True) is None
        df.query("age > 40", inplace=True)
        df.drop(index=df.index[:5], inplace=True)
    assert [s.operation for s in w.steps] == ["dropna", "query", "drop"]
    assert w.steps[0].n_out == n and w.steps[1].n_in == n and w.path()[-1].n_out == len(df)


def test_other_frames_are_ignored():
    df, other = people(), people()
    with whosgone.watch(df, quiet=True) as w:
        other.dropna()
        other[other.age > 50]
        df.groupby("sex").mean().dropna()
        df.describe().loc[["mean"]]
    assert w.steps == []


def test_followed_through_ordinary_methods():
    df = people()
    with whosgone.watch(df, by=["sex", "age"], quiet=True) as w:
        d = df.copy().assign(x=1).rename(columns={"lab": "l"}).sort_values("age").reset_index(drop=True)
        d["y"] = 2
        d = d.astype({"x": float}).set_index("key")
        d = d.dropna()
    assert len(w.steps) == 1 and w.steps[0].n_lost == int(df.lab.isna().sum())


def test_followed_through_added_columns():
    df = people()
    with whosgone.watch(df, by=["sex"], quiet=True) as w:
        d = df.join(pd.DataFrame({"z": range(N)}))
        d = pd.concat([d, d[["age"]].add_suffix("_2")], axis=1)
        d = pd.concat((x for x in [d, d[["key"]].add_suffix("_2")]), axis=1)
        d = pd.get_dummies(d, columns=["sex"])
        d = d.dropna()
    assert len(w.steps) == 1 and w.steps[0].n_lost == int(df.lab.isna().sum()) and not w.steps[0].unmeasured
    with whosgone.watch(df.set_axis([f"p{i}" for i in range(N)]), by=["sex"], quiet=True) as w:
        d = w._root.join(pd.DataFrame({"z": 1}, index=[f"p{i}" for i in range(50)]), how="inner")
    assert w.steps[0].n_lost == N - 50 and not w.failures


def test_columns_dropped_early_are_still_compared():
    df = people()
    with whosgone.watch(df, by=["sex"], quiet=True) as w:
        d = df[["lab", "age"]]
        d = d[d.age > 40]
        d = d.dropna()
    first, second = w.steps
    old = df[df.age > 40]
    assert {g.label: (g.n, g.lost) for g in second.groups} == {
        s: (int((old.sex == s).sum()), int(old.lab[old.sex == s].isna().sum())) for s in "FM"}
    with whosgone.watch(df, by=["sex"], quiet=True) as w:
        d = df[["lab"]].sort_values("lab").dropna()   # the order changed, so the link is gone
    assert w.steps[0].unmeasured == ("sex",) and "'sex'" in w.report()


def test_branches_and_path():
    df = people()
    with whosgone.watch(df, by="sex", quiet=True) as w:
        a = df.dropna()
        women = a[a.sex == "F"]
        b = a.query("age > 40")
    assert [s.number for s in w.path(women)] == [1, 2]
    assert [s.number for s in w.path(b)] == [1, 3] == [s.number for s in w.path()]
    with pytest.raises(ValueError):
        w.path(people())


def test_a_peek_is_not_a_step():
    df = people()
    with whosgone.watch(df, by="sex", quiet=True) as w:
        df.head()
        d = df.dropna()
        d.tail(3)
    assert [s.operation for s in w.steps] == ["dropna"]


def test_start_and_stop(capsys):
    df = people()
    w = whosgone.watch(df, by="sex").start()
    df = df.dropna()
    w.stop()
    w.stop()
    assert capsys.readouterr().err.count("whosgone:") == 1

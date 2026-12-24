"""Follows a DataFrame through pandas and records which rows each step lost.

pandas always runs first, with the caller's own arguments, and its result is
returned untouched. If the bookkeeping fails the error is kept in
`Watch.failures` and the caller's code carries on.
"""
import ast
import functools
import linecache
import os
import re
import sys
import threading
import weakref
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from pandas.core.generic import NDFrame
from pandas.core.groupby.generic import DataFrameGroupBy
from pandas.core.indexing import _iLocIndexer, _LocIndexer

from . import stats
from .report import Output

_LIBRARIES = {"pandas", "numpy", "whosgone"}
_active = []      # watches that are switched on
_patches = []     # (owner, name, original)
_lock = threading.RLock()
_local = threading.local()


@dataclass(eq=False)
class Step:
    """One operation that changed the number of rows."""
    number: int
    parent: "Step | None"
    operation: str
    source: str
    file: str
    line: int
    n_in: int
    n_lost: int
    n_out: int
    groups: list = field(default_factory=list)
    comparisons: int = 0
    smd: dict = field(default_factory=dict)
    selected_on: tuple = ()
    checked: tuple = ()            # watched columns a dropna() looked at
    unmeasured: tuple = ()
    culprit: dict | None = None
    counts: dict = field(default_factory=dict)    # column -> rows per group after the step

    @property
    def flagged(self):
        """The groups that stand out, worst first."""
        return sorted((g for g in self.groups if g.flagged), key=lambda g: -g.excess)

    @property
    def where(self):
        notebook = "ipykernel" in self.file or "ipython-input" in self.file     # Jupyter, Colab
        return f"{'notebook cell' if notebook else os.path.basename(self.file)}:{self.line}"


class _Track:
    """What is known about one live DataFrame that descends from the watched one."""
    __slots__ = ("ref", "step", "side", "index")

    def __init__(self, ref, step, side, index):
        self.ref, self.step, self.side, self.index = ref, step, side, index


class Watch(Output):
    """Use it as `with whosgone.watch(df):` or call `start()` and `stop()` in a notebook."""

    def __init__(self, df, by=None, threshold=0.10, min_cell=5, quiet=False):
        if not isinstance(df, pd.DataFrame):
            raise TypeError(f"whosgone watches a pandas DataFrame, not {type(df).__module__}.{type(df).__name__}")
        if not 0 < threshold < 1:
            raise ValueError("threshold is a difference of proportions, so it lies between 0 and 1")
        self.threshold, self.min_cell, self.quiet = threshold, min_cell, quiet
        self.groupings = _groupings(df, by)
        self.n_start = len(df)
        self._log, self.failures = [], []
        self._start_counts = {g.name: self._count(g, df[g.name]) for g in self.groupings}
        self._tracks = {}
        self._root = df
        self._track(df, None, {})

    # ------------------------------------------------------------- lifecycle

    def start(self):
        with _lock:
            if self not in _active:
                if not _active:
                    _patch_pandas()
                _active.append(self)
        return self

    def stop(self):
        """Put pandas back and print the report."""
        with _lock:
            if self not in _active:
                return self
            _active.remove(self)
            if not _active:
                _unpatch_pandas()
        if not self.quiet:
            print(self.report(), file=sys.stderr)
        return self

    __enter__ = start

    def __exit__(self, *_):
        self.stop()

    # -------------------------------------------------------------- tracking

    def _find(self, frame):
        track = self._tracks.get(id(frame))
        return track if track and track.ref() is frame else None

    def _track(self, frame, step, side):
        key, tracks = id(frame), self._tracks

        def forget(ref):
            if key in tracks and tracks[key].ref is ref:
                del tracks[key]

        self._tracks[key] = _Track(weakref.ref(frame, forget), step, side, frame.index)

    def _column(self, frame, track, name):
        """A watched column, even if the caller has since dropped it from the frame."""
        if name in frame.columns:
            column = frame[name]
            return column if isinstance(column, pd.Series) else None
        return track.side.get(name) if frame.index.is_(track.index) else None

    def _derive(self, child, parent, aligned=False):
        """A row-preserving method made `child` out of `parent`. `aligned` means in the same row order."""
        track = self._find(parent)
        if track is None or child is parent or len(child) != len(parent) or self._find(child) and not aligned:
            return
        side = {}
        if aligned or child.index.is_(parent.index):
            for g in self.groupings:
                if g.name not in child.columns:
                    column = self._column(parent, track, g.name)
                    if column is not None:
                        side[g.name] = column
        self._track(child, track.step, side)

    @staticmethod
    def _count(grouping, series):
        return np.bincount(grouping.codes(series), minlength=grouping.size + 2)

    def _record(self, before, track, result, kept, operation, site, selected_on, checked, culprit):
        """Log a step, unless every row came through once."""
        n = len(before)
        lost = n - int(kept.sum())
        if not lost and len(result) == n:
            self._track(result, track.step, self._side_after(before, track, result, kept))
            return
        tables, smd, unmeasured, base_kept = [], {}, [], kept
        for g in self.groupings if lost else ():
            column = self._column(before, track, g.name)
            if column is None:
                unmeasured.append(g.name)
                continue
            codes, kept = g.codes(column), base_kept
            if g.name in checked:       # the step removes these by definition
                present = codes != g.size
                codes, kept, column = codes[present], kept[present], column[present]
            total = np.bincount(codes, minlength=g.size + 2)
            gone = np.bincount(codes[~kept], minlength=g.size + 2)
            tables.append((g, total, gone))
            if g.numeric:
                values = g.values(column)
                effect = stats.smd_numeric(values[~kept], values[kept])
            else:
                effect = stats.smd_categorical(gone, total - gone)
            smd[g.name] = effect
        names = {g.name for g in self.groupings}
        selected_on = tuple(sorted(names & set(selected_on), key=str))
        groups, comparisons = stats.compare(tables, self.threshold, skip=selected_on)
        file, line, source = site
        step = Step(len(self._log) + 1, track.step, operation, source, file, line, n, lost, len(result),
                    groups, comparisons, smd, selected_on, tuple(sorted(names & set(checked), key=str)), tuple(unmeasured))
        left = {g.name: total - gone for g, total, gone in tables}
        for g in self.groupings:
            if g.name in result.columns and isinstance(result[g.name], pd.Series):
                if len(result) == int(base_kept.sum()) and g.name in left:
                    step.counts[g.name] = left[g.name]
                else:                   # a merge repeated some rows, and this counts the repeats too
                    step.counts[g.name] = self._count(g, result[g.name])
        if step.flagged and culprit:
            step.culprit = culprit(self, step)
        self._log.append(step)
        self._track(result, step, self._side_after(before, track, result, base_kept))

    def _side_after(self, before, track, result, kept):
        """Carry dropped columns past a step that kept the row order."""
        side = {}
        if len(result) == int(kept.sum()):
            for g in self.groupings:
                if g.name not in result.columns:
                    column = self._column(before, track, g.name)
                    if column is not None:
                        side[g.name] = column[kept]
        return side

    def _fail(self, operation, error):
        text = f"{operation}: {type(error).__name__}: {error}"
        if text not in self.failures:
            self.failures.append(text)

    # ---------------------------------------------------------------- results

    @property
    def steps(self):
        """Every step that lost or gained rows, except a head() or tail() that was only looked at."""
        used = {id(t.step) for t in self._tracks.values()} | {id(s.parent) for s in self._log}
        return [s for s in self._log if s.operation not in ("head", "tail") or id(s) in used]

    def path(self, frame=None):
        """The steps that led to `frame`. By default, to the newest DataFrame still in use."""
        steps = self.steps
        alive = {id(t.step) for t in self._tracks.values() if t.step}
        step = next((s for s in reversed(steps) if id(s) in alive), steps[-1] if steps else None)
        if frame is not None:
            track = self._find(frame)
            if track is None:
                raise ValueError("this DataFrame was not followed from the watched one")
            step = track.step
        steps = []
        while step:
            steps.append(step)
            step = step.parent
        return steps[::-1]

    @property
    def flagged(self):
        """Steps after which a group stands out. Empty means nothing to say."""
        return [s for s in self.steps if s.flagged]


def watch(df, by=None, *, threshold=0.10, min_cell=5, quiet=False):
    """Watch `df` and everything pandas derives from it.

    by         columns that describe who is in the data. A dict maps a numeric
               column to its cut points, as in {"age": [50, 75], "sex": None}.
               Left out, every column that can be split into groups is used.
    threshold  how much more often a group must be lost than everyone else,
               as a difference of proportions, before it is reported.
    min_cell   counts from 1 up to this number are hidden in all output.
    quiet      print nothing when the block ends.
    """
    return Watch(df, by, threshold, min_cell, quiet)


def _groupings(df, by):
    if by is None:
        found = []
        for name in df.columns:
            column = df[name]
            if not isinstance(column, pd.Series):
                continue
            try:
                distinct = column.nunique()
                if distinct + column.hasnans < 2:
                    continue
                if pd.api.types.is_integer_dtype(column) and distinct == len(df) and distinct > 10:
                    continue            # a row number or an identifier
                found.append(stats.Grouping(column, name))
            except (TypeError, ValueError):
                continue                # free text, nested objects, identifiers
        if not found and len(df):
            raise ValueError("no column can be split into groups, so name some with by=[...]")
        return found
    if isinstance(by, str) or isinstance(by, tuple) and by in df.columns:
        by = [by]
    cuts = by if isinstance(by, dict) else dict.fromkeys(by)
    if not cuts:
        raise ValueError("by is empty, so there is nothing to compare")
    absent = [name for name in cuts if name not in df.columns]
    if absent:
        raise KeyError(f"not in the DataFrame: {', '.join(map(repr, absent))}")
    double = [name for name in cuts if not isinstance(df[name], pd.Series)]
    if double:
        raise ValueError(f"several columns share the name {double[0]!r}")
    return [stats.Grouping(df[name], name, c) for name, c in cuts.items()]


# -------------------------------------------------------------------- call sites

def _call_site():
    """(file, line, source text, frame) if user code made the call directly, else None."""
    frame = sys._getframe(1)
    while frame and frame.f_globals.get("__name__", "").split(".")[0] == "whosgone" \
            and os.path.dirname(frame.f_code.co_filename) == os.path.dirname(__file__) \
            and os.path.basename(frame.f_code.co_filename) == "watch.py":
        frame = frame.f_back
    if frame is None or frame.f_globals.get("__name__", "").split(".")[0] in _LIBRARIES - {"whosgone"}:
        return None
    folders = os.path.normcase(frame.f_code.co_filename).replace("\\", "/").split("/")
    if ("site-packages" in folders or "dist-packages" in folders) and "whosgone" not in folders:
        return None
    return frame.f_code.co_filename, frame.f_lineno, *_source(frame)


def _source(frame):
    """The exact expression being evaluated, on one line, and its syntax tree."""
    file, line = frame.f_code.co_filename, frame.f_lineno
    whole = linecache.getline(file, line, frame.f_globals).strip()
    try:
        first, last, start, end = list(frame.f_code.co_positions())[frame.f_lasti // 2]
        lines = [linecache.getline(file, i, frame.f_globals).encode() for i in range(first, last + 1)]
        lines[-1] = lines[-1][:end]
        lines[0] = lines[0][start:]
        text = b"".join(lines).decode()
        tree = ast.parse(f"({text})", mode="eval").body
        return " ".join(text.split()), tree
    except (SyntaxError, TypeError, IndexError, ValueError):
        return whole, None


def _names(node):
    """Every column-like word in an expression."""
    found = set()
    for part in ast.walk(node) if node else ():
        if isinstance(part, ast.Attribute):
            found.add(part.attr)
        elif isinstance(part, ast.Constant) and isinstance(part.value, str):
            found.add(part.value)
    return found


# -------------------------------------------------------------- which rows survive

def _argument(args, kwargs, position, name, default=None):
    return kwargs[name] if name in kwargs else args[position] if len(args) > position else default


def _by_label(before, result):
    """Rows whose index label is still there. Exact when labels are unique."""
    if before.index.is_unique:
        kept = np.zeros(len(before), bool)
        index = before.index
        if isinstance(index, pd.RangeIndex) and index.step == 1 and result.index.dtype == index.dtype:
            found = result.index.to_numpy() - index.start       # the usual case, and it needs no lookup
            found = np.where(found < len(before), found, -1)
        else:
            found = index.get_indexer(result.index)
        if (found < 0).any():
            raise LookupError("the result has row labels that were not in the input")
        kept[found] = True
        return kept
    return None


def _by_position(before, select):
    """Replay a positional selection on row numbers."""
    kept = np.zeros(len(before), bool)
    kept[np.asarray(select(pd.Series(np.arange(len(before))))).ravel()] = True
    return kept


def _numbered(before):
    copy = before.copy(deep=False)
    copy.index = pd.RangeIndex(len(copy))
    return copy


def _by_mask(before, key):
    if isinstance(key, tuple) and len(key):
        key = key[0]
    if callable(key):
        key = key(before)
    if isinstance(key, pd.Series):
        key = key.array
    array = pd.array(key) if isinstance(key, list) else key
    if pd.api.types.is_bool_dtype(getattr(array, "dtype", None)) and len(array) == len(before):
        return np.asarray(pd.Series(array).fillna(False), dtype=bool)
    return np.asarray(before.index.isin(pd.Index(np.atleast_1d(np.asarray(key, dtype=object)))))


def _dropna_kept(original, before, args, kwargs, result, _):
    kwargs = {k: v for k, v in kwargs.items() if k != "inplace"}
    if not kwargs.get("ignore_index"):
        kept = _by_label(before, result)
        if kept is not None:
            return kept
    numbered = _numbered(before)
    return _by_label(numbered, original(numbered, *args, **{**kwargs, "ignore_index": False}))


def _query_kept(original, before, args, kwargs, result, _):
    kept = _by_label(before, result)
    return kept if kept is not None else _by_mask(before, _local.mask)


def _drop_kept(original, before, args, kwargs, result, _):
    return np.asarray(before.index.isin(result.index))


def _key_kept(original, before, args, kwargs, result, indexer):
    key = args[0]
    kept = _by_label(before, result) if indexer != "iloc" or before.index.is_unique else None
    if kept is not None:
        return kept
    if indexer == "iloc":
        return _by_position(before, lambda rows: rows.iloc[key[0] if isinstance(key, tuple) else key])
    if isinstance(key, slice) or isinstance(key, tuple) and isinstance(key[0], slice):
        return _by_position(before, lambda rows: rows.set_axis(before.index)[key] if indexer == "getitem"
                            else rows.set_axis(before.index).loc[key[0] if isinstance(key, tuple) else key])
    return _by_mask(before, key)


def _ends_kept(name):
    return lambda original, before, args, kwargs, result, _: _by_position(
        before, lambda rows: getattr(rows, name)(*args, **kwargs))


def _label_kept(original, before, args, kwargs, result, _):
    if kwargs.get("ignore_index"):
        raise LookupError("ignore_index=True renumbered the rows, so the lost ones cannot be named")
    kept = _by_label(before, result)
    if kept is None:
        raise LookupError("row labels repeat, so the lost rows cannot be told apart")
    return kept


def _merge_kept(left, right, args, kwargs, side):
    """Rows of one side that found a partner, decided by pandas itself on the keys alone."""
    how = _argument(args, kwargs, 2, "how", "inner")
    frame = (left, right)[side]
    if how in ("outer", "cross", ("left", "right")[side]):
        return np.ones(len(frame), bool)
    on = _argument(args, kwargs, 3, "on")
    left_on, right_on = _argument(args, kwargs, 4, "left_on"), _argument(args, kwargs, 5, "right_on")
    by_index = _argument(args, kwargs, 6, "left_index", False), _argument(args, kwargs, 7, "right_index", False)
    if on is None and left_on is None and right_on is None and not any(by_index):
        on = [c for c in left.columns if c in right.columns]
    keys = []
    for table, side_on, use_index in ((left, left_on, by_index[0]), (right, right_on, by_index[1])):
        wanted = on if on is not None else side_on
        if use_index:
            part = table.index.to_frame(index=False)
        else:
            wanted = wanted if isinstance(wanted, list) else [wanted]
            part = pd.concat([_key(table, k) for k in wanted], axis=1)
        keys.append(part.set_axis(range(part.shape[1]), axis=1))
    mine, other = keys[side], keys[1 - side].drop_duplicates()
    columns = list(mine.columns)
    if how in ("left_anti", "right_anti"):
        matched = mine.assign(row=np.arange(len(mine))).merge(other, on=columns)["row"]
        kept = np.full(len(mine), ("left_anti", "right_anti")[side] == how)
        kept[matched] = False
        return kept
    kept = np.zeros(len(mine), bool)
    kept[mine.assign(row=np.arange(len(mine))).merge(other, on=columns)["row"]] = True
    return kept


def _key(table, key):
    if isinstance(key, (pd.Series, np.ndarray, pd.Index)):
        return pd.Series(np.asarray(key))
    if key in table.columns:
        return table[key].reset_index(drop=True)
    return pd.Series(table.index.get_level_values(key))


# ------------------------------------------------------- what is behind a flagged loss

def _dropna_culprit(before, args, kwargs, kept):
    """Which checked column empties most of the lost rows, and what happens without it."""
    if kwargs.get("how", "any") != "any" or isinstance(kwargs.get("thresh"), int):
        return None

    def explain(watch, step):
        checked = _checked(before, kwargs)
        missing = {c: before[c].isna().to_numpy() for c in checked}
        gone = ~kept
        name = max(missing, key=lambda c: int(missing[c].sum()))
        rest = [c for c in checked if c != name]
        without = np.logical_or.reduce([missing[c] for c in rest]) if rest else np.zeros(len(before), bool)
        track = watch._find(before)
        tables = []
        for g in watch.groupings:
            column = watch._column(before, track, g.name) if track else None
            if column is not None:
                codes, lost = g.codes(column), without
                if g.name in rest:
                    present = codes != g.size
                    codes, lost = codes[present], lost[present]
                tables.append((g, np.bincount(codes, minlength=g.size + 2),
                               np.bincount(codes[lost], minlength=g.size + 2)))
        groups, _ = stats.compare(tables, watch.threshold)
        return {"column": name, "missing": int(missing[name].sum()), "lost": int(gone.sum()),
                "lost_without": int(without.sum()), "flagged_without": sum(g.flagged for g in groups)}

    return explain


def _checked(before, kwargs):
    subset = kwargs.get("subset")
    if subset is None:
        return [c for c in dict.fromkeys(before.columns) if isinstance(before[c], pd.Series)]
    return list(subset) if pd.api.types.is_list_like(subset) and not isinstance(subset, tuple) else [subset]


# --------------------------------------------------------------------- patching

def _ready():
    return _active and not getattr(_local, "busy", False)


def _wrap_method(owner, name, kept_rows, indexer=None, frame_of=lambda self: self):
    """Wrap a method that returns some of the rows of its DataFrame."""
    original = getattr(owner, name)

    @functools.wraps(original)
    def wrapper(self, *args, **kwargs):
        if name == "query":      # pandas finds @variables by counting stack frames, and this is one more
            kwargs["level"] = kwargs.get("level", 0) + 1
        if getattr(_local, "busy", False):
            if indexer == "loc":
                _local.mask = args[0]
            return original(self, *args, **kwargs)
        frame = frame_of(self)
        if not _active or not isinstance(frame, pd.DataFrame) or not any(w._find(frame) for w in _active):
            return original(self, *args, **kwargs)
        inplace = kwargs.get("inplace") is True
        before = frame
        if inplace:
            before = frame.copy(deep=False)
            for w in list(_active):
                track = w._find(frame)
                if track:
                    w._track(before, track.step, track.side if frame.index.is_(track.index) else {})
        _local.busy, _local.mask = True, None
        try:
            result = original(self, *args, **kwargs)
        finally:
            _local.busy = False
        after = frame if inplace else result
        if isinstance(after, pd.DataFrame) and (after is not frame or inplace):
            _observe(name if indexer is None else indexer, original, before, after, args, kwargs, kept_rows, indexer)
        return result

    _patch(owner, name, original, wrapper)


def _observe(operation, original, before, after, args, kwargs, kept_rows, indexer):
    tracks = [(w, w._find(before)) for w in list(_active)]
    _local.busy = True
    try:
        site = _call_site()
        if site is None:
            return
        *site, tree = site
        kept = kept_rows(original, before, args, kwargs, after, indexer)
        selected, checked, culprit = set(), (), None
        if operation == "dropna":
            checked = _checked(before, kwargs)
            culprit = _dropna_culprit(before, args, kwargs, kept)
        elif operation == "query" and args and isinstance(args[0], str):
            selected = {c for c in before.columns if re.search(rf"(?<!\w){re.escape(str(c))}(?!\w)", args[0])}
        elif indexer in ("getitem", "loc"):
            key = args[0][0] if isinstance(args[0], tuple) and args[0] else args[0]
            if isinstance(key, pd.Series):
                selected = {key.name}
            if isinstance(tree, ast.Subscript):
                rows = tree.slice
                if indexer == "loc" and isinstance(rows, ast.Tuple) and rows.elts:
                    rows = rows.elts[0]
                selected |= _names(rows)
        for w, track in tracks:
            if track:
                w._record(before, track, after, kept, operation, site, selected, checked, culprit)
    except Exception as error:
        for w, track in tracks:
            if track:
                w._fail(operation, error)
    finally:
        _local.busy = False


def _wrap_merge(owner, name):
    original = getattr(owner, name)

    @functools.wraps(original)
    def wrapper(*args, **kwargs):
        if not _ready():
            return original(*args, **kwargs)
        left = args[0] if args else kwargs.get("left")
        right = args[1] if len(args) > 1 else kwargs.get("right")
        _local.busy = True
        try:
            result = original(*args, **kwargs)
            site = _call_site()
            if site is None or not isinstance(result, pd.DataFrame):
                return result
            for w in list(_active):
                side = 0 if isinstance(left, pd.DataFrame) and w._find(left) else 1
                frame = (left, right)[side]
                track = w._find(frame) if isinstance(frame, pd.DataFrame) else None
                if not track:
                    continue
                try:
                    other = (right, left)[side]
                    if isinstance(other, pd.Series):
                        other = other.to_frame()
                    pair = (frame, other) if side == 0 else (other, frame)
                    kept = _merge_kept(*pair, args, kwargs, side)
                    w._record(frame, track, result, kept, "merge", site[:3], (), (), None)
                except Exception as error:
                    w._fail("merge", error)
            return result
        finally:
            _local.busy = False

    _patch(owner, name, original, wrapper)


def _join_kept(original, before, args, kwargs, result, _):
    """join() is a merge on the other table's index."""
    other = _argument(args, kwargs, 0, "other")
    on, how = _argument(args, kwargs, 1, "on"), _argument(args, kwargs, 2, "how", "left")
    if how in ("left", "outer"):
        return np.ones(len(before), bool)
    if not isinstance(other, (pd.DataFrame, pd.Series)):
        raise LookupError("joining several tables at once is not followed")
    other = other.to_frame() if isinstance(other, pd.Series) else other
    return _merge_kept(before, other, (), {"how": how, "left_on": on, "left_index": on is None,
                                           "right_index": True}, 0)


def _wrap_widen(name):
    """concat(axis=1) and get_dummies add columns to the same rows without calling __finalize__."""
    original = getattr(pd, name)

    @functools.wraps(original)
    def wrapper(objs, *args, **kwargs):
        ready = _ready()
        if ready and not isinstance(objs, (pd.DataFrame, pd.Series, dict, list, tuple)):
            objs = list(objs) if name == "concat" else objs     # a generator can be read only once
        result = original(objs, *args, **kwargs)
        if ready and isinstance(result, pd.DataFrame):
            sources = [objs] if isinstance(objs, pd.DataFrame) else \
                list(objs.values()) if isinstance(objs, dict) else objs
            for w in list(_active):
                try:
                    source = next((x for x in sources if isinstance(x, pd.DataFrame) and w._find(x)), None)
                    if source is not None and len(source) == len(result) and source.index.equals(result.index):
                        w._derive(result, source, aligned=True)
                except Exception as error:
                    w._fail(name, error)
        return result

    _patch(pd, name, original, wrapper)


def _wrap_finalize():
    """pandas calls __finalize__ on almost everything it derives from a DataFrame."""
    original = NDFrame.__finalize__

    @functools.wraps(original)
    def wrapper(self, other, *args, **kwargs):
        result = original(self, other, *args, **kwargs)
        if isinstance(other, pd.DataFrame) and isinstance(result, pd.DataFrame):
            for w in _active:
                if w._find(other):
                    try:
                        w._derive(result, other)
                    except Exception as error:
                        w._fail("follow", error)
        return result

    _patch(NDFrame, "__finalize__", original, wrapper)


def _patch(owner, name, original, wrapper):
    _patches.append((owner, name, original, name in vars(owner)))
    setattr(owner, name, wrapper)


def _patch_pandas():
    frame = pd.DataFrame
    _wrap_finalize()
    _wrap_method(frame, "dropna", _dropna_kept)
    _wrap_method(frame, "drop_duplicates", _dropna_kept)
    _wrap_method(frame, "query", _query_kept)
    _wrap_method(frame, "drop", _drop_kept)
    _wrap_method(frame, "__getitem__", _key_kept, "getitem")
    _wrap_method(_LocIndexer, "__getitem__", _key_kept, "loc", lambda self: self.obj)
    _wrap_method(_iLocIndexer, "__getitem__", _key_kept, "iloc", lambda self: self.obj)
    _wrap_method(frame, "join", _join_kept)
    _wrap_widen("concat")
    _wrap_widen("get_dummies")
    _wrap_method(DataFrameGroupBy, "filter", _label_kept, None, lambda self: self.obj)
    for name in ("head", "tail"):
        _wrap_method(frame, name, _ends_kept(name))
    for name in ("sample", "nlargest", "nsmallest"):
        _wrap_method(frame, name, _label_kept)
    _wrap_merge(frame, "merge")
    _wrap_merge(pd, "merge")


def _unpatch_pandas():
    while _patches:
        owner, name, original, own = _patches.pop()
        if own:
            setattr(owner, name, original)
        else:
            delattr(owner, name)

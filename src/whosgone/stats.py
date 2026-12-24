"""Groups, loss rates and effect sizes. No tracking happens here."""
import math
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np
import pandas as pd
from pandas.api import types

MISSING, OTHER = "(missing)", "(other)"
MAX_LEVELS = 50


class Grouping:
    """How one column is split into groups.

    The split is fixed on the starting data, so a group means the same thing at
    every step. Numbers with more than ten distinct values are cut into fifths
    unless the caller gives cut points.
    """

    def __init__(self, series, name, cuts=None):
        self.name = name
        self.numeric = types.is_numeric_dtype(series) and not types.is_bool_dtype(series)
        self.dates = types.is_datetime64_any_dtype(series)
        if types.is_complex_dtype(series) or types.is_timedelta64_dtype(series):
            raise ValueError(f"column {name!r} has type {series.dtype}, which cannot be split into groups")
        if cuts is not None:
            if not self.numeric:
                raise ValueError(f"cut points were given for {name!r}, which is not numeric")
            self.edges = np.unique(np.asarray(list(cuts), dtype=float))
            if not len(self.edges) or not np.isfinite(self.edges).all():
                raise ValueError(f"cut points for {name!r} must be a non-empty list of finite numbers")
        else:
            self.edges = None
            distinct = series.dropna().unique()
            if (self.numeric or self.dates) and len(distinct) > 10:
                values = self.values(series)
                values = values[np.isfinite(values)]
                if len(values):
                    # Without the smallest value, or the lowest group would be empty.
                    edges = np.unique(np.quantile(values, [.2, .4, .6, .8], method="higher"))
                    self.edges = edges[edges > values.min()]
        if self.edges is not None:
            e = [self._show(x) for x in self.edges]
            self.labels = [f"under {e[0]}", *(f"{a} to under {b}" for a, b in zip(e, e[1:])), f"{e[-1]} and over"]
        else:
            if len(distinct) > MAX_LEVELS:
                raise ValueError(f"column {name!r} has {len(distinct):,} distinct values, too many to compare as "
                                 f"groups (the limit is {MAX_LEVELS}). Group it into a coarser column first")
            try:
                distinct = sorted(distinct)
            except TypeError:
                distinct = sorted(distinct, key=str)
            self.categories = pd.Index(distinct, dtype=object)
            self.labels = [str(x) for x in distinct]
        self.size = len(self.labels)          # real groups, before the two extra ones
        self.labels += [MISSING, OTHER]

    def _show(self, x):
        return str(pd.Timestamp(int(x)).date()) if self.dates else f"{x:g}"

    def values(self, series):
        """Floats, with missing as nan. Dates become nanoseconds."""
        if self.dates:
            if getattr(series.dtype, "tz", None) is not None:
                series = series.dt.tz_convert("UTC").dt.tz_localize(None)
            stamps = series.to_numpy("datetime64[ns]")
            return np.where(np.isnat(stamps), np.nan, stamps.astype("int64").astype(float))
        return series.to_numpy(dtype=float, na_value=np.nan)

    def codes(self, series):
        """The group number of each row."""
        if self.edges is not None:
            values = self.values(series)
            codes = np.zeros(len(values), np.int64)
            for edge in self.edges:         # quicker than searchsorted for a handful of edges
                codes += values >= edge
            codes[np.isnan(values)] = self.size
            return codes
        codes = np.array(self.categories.get_indexer(series.astype(object)), np.int64)
        unknown = np.flatnonzero(codes < 0)
        if len(unknown):
            codes[unknown] = np.where(series.iloc[unknown].isna(), self.size, self.size + 1)
        return codes


def newcombe(x1, n1, x2, n2, z):
    """Interval for x1/n1 - x2/n2 built from two Wilson intervals (Newcombe 1998, method 10)."""
    def wilson(x, n):
        p, q = x / n, z * z / n
        mid, half = p + q / 2, z * math.sqrt(p * (1 - p) / n + q / (4 * n))
        return p, (mid - half) / (1 + q), (mid + half) / (1 + q)
    p1, l1, u1 = wilson(x1, n1)
    p2, l2, u2 = wilson(x2, n2)
    d = p1 - p2
    return d - math.hypot(p1 - l1, u2 - p2), d + math.hypot(u1 - p1, p2 - l2)


@dataclass(frozen=True)
class Group:
    """What one step did to one group."""
    column: object
    label: str
    n: int             # rows of this group before the step
    lost: int
    rest_n: int
    rest_lost: int
    low: float         # interval for `excess`, adjusted for every group compared in the step
    high: float
    flagged: bool

    @property
    def rate(self):
        return self.lost / self.n

    @property
    def rest_rate(self):
        return self.rest_lost / self.rest_n if self.rest_n else math.nan

    @property
    def excess(self):
        """How much more often this group was lost than everyone else, as a difference of proportions."""
        return self.rate - self.rest_rate


def compare(tables, threshold, level=0.95, skip=()):
    """Compare each group with everyone else.

    `tables` holds (grouping, rows per group, lost rows per group). Columns in
    `skip` are measured but never flagged.
    """
    cells = []
    comparisons = 0
    for grouping, n, lost in tables:
        present = [i for i in range(len(n)) if n[i]]
        cells += [(grouping, i, int(n[i]), int(lost[i]), int(n.sum()), int(lost.sum())) for i in present]
        comparisons += 1 if len(present) == 2 else len(present) if len(present) > 2 else 0
    z = NormalDist().inv_cdf(1 - (1 - level) / 2 / max(comparisons, 1))
    groups = []
    for grouping, i, n, lost, total, total_lost in cells:
        rest_n, rest_lost = total - n, total_lost - lost
        low = high = math.nan
        flagged = False
        if rest_n:
            low, high = newcombe(lost, n, rest_lost, rest_n, z)
            excess = lost / n - rest_lost / rest_n
            flagged = grouping.name not in skip and abs(excess) >= threshold and (low > 0 or high < 0)
        groups.append(Group(grouping.name, grouping.labels[i], n, lost, rest_n, rest_lost, low, high, flagged))
    return groups, comparisons


def smd_numeric(lost, kept):
    """Standardised mean difference, lost minus kept, with a 95% interval (Hedges and Olkin)."""
    lost, kept = lost[np.isfinite(lost)], kept[np.isfinite(kept)]
    a, b = len(lost), len(kept)
    if a < 2 or b < 2:
        return None
    spread = math.sqrt((lost.var(ddof=1) + kept.var(ddof=1)) / 2)
    if not spread:
        return None
    d = float((lost.mean() - kept.mean()) / spread)
    half = 1.959964 * math.sqrt((a + b) / (a * b) + d * d / (2 * (a + b)))
    return d, d - half, d + half


def smd_categorical(lost, kept):
    """One standardised difference for a whole categorical column (Yang and Dalton 2012)."""
    used = (lost + kept) > 0
    lost, kept = lost[used].astype(float), kept[used].astype(float)
    if not lost.sum() or not kept.sum() or len(lost) < 2:
        return None
    p, q = lost / lost.sum(), kept / kept.sum()
    spread = ((np.diag(p) - np.outer(p, p)) + (np.diag(q) - np.outer(q, q))) / 2
    d = (p - q)[1:]
    return float(math.sqrt(max(d @ np.linalg.pinv(spread[1:, 1:]) @ d, 0)))

"""What a Watch says: text, a table, a dictionary and a flow diagram."""
import html
import math

import pandas as pd

from . import stats


def _points(x):
    return f"{x * 100:+.0f}"


def _percent(x):
    """A share that never rounds a real loss to 0% or a partial one to 100%."""
    if 0 < x < 0.005:
        return "<1%"
    if 0.995 <= x < 1:
        return ">99%"
    return f"{x * 100:.0f}%"


class Output:
    """Mixed into Watch. Nothing here looks at the user's data again."""

    # ------------------------------------------------------------ small cells

    def _hidden(self, groups):
        """Groups whose counts would point at a handful of people.

        A single hidden group could be worked out from the total, so the next
        smallest one in the same column is hidden with it.
        """
        small = lambda n: 0 < n < self.min_cell
        hidden = set()
        for column in dict.fromkeys(g.column for g in groups):
            mine = [g for g in groups if g.column == column]
            risky = [g for g in mine if small(g.n) or small(g.lost) or small(g.n - g.lost)]
            if len(risky) == 1:
                others = [g for g in mine if g is not risky[0]]
                if others:
                    risky.append(min(others, key=lambda g: g.n))
            hidden |= {id(g) for g in risky}
        return hidden

    # ------------------------------------------------------- start to finish

    def overall(self, frame=None):
        """Start against finish, for losses too small to notice at any single step.

        It is worked out from counts per group, so columns that a step selected
        on, repeated through a merge or recoded on the way are left out.
        """
        path = self.path(frame)
        lossy = [s for s in path if s.n_lost]
        if len(lossy) < 2 or any(s.n_out > s.n_in - s.n_lost for s in path):
            return []
        tables = []
        for g in self.groupings:
            end = path[-1].counts.get(g.name)
            start = self._start_counts[g.name]
            if end is None or (end > start).any() or any(g.name in s.selected_on for s in path):
                continue
            if any(g.name in s.checked for s in path):      # its empty rows went by definition
                start, end = start.copy(), end.copy()
                start[g.size] = end[g.size] = 0
            tables.append((g, start, start - end))
        return stats.compare(tables, self.threshold)[0]

    def _crept(self):
        """Groups that stand out overall but at no single step."""
        known = {(g.column, g.label) for s in self.path() for g in s.flagged}
        return [g for g in self.overall() if g.flagged and g.excess > 0 and (g.column, g.label) not in known]

    # ------------------------------------------------------------------ text

    def _sentence(self, group, hidden, comparisons=None):
        name = f"{group.column} {group.label}"
        more = group.excess > 0
        if id(group) in hidden:
            return f"{name} was lost far {'more' if more else 'less'} often than everyone else (counts too small to show)"
        text = (f"{name} lost {_percent(group.rate)}, everyone else {_percent(group.rest_rate)}, "
                f"{_points(group.excess)} points (95% interval {_points(group.low)} to {_points(group.high)}")
        return text + (f", adjusted for {comparisons} comparisons)" if comparisons and comparisons > 1 else ")")

    @staticmethod
    def _worth_saying(groups):
        """Losers if there are any. In a two-way column the other half says nothing new."""
        losers = [g for g in groups if g.excess > 0]
        columns = {g.column for g in losers}
        return losers + [g for g in groups if g.excess <= 0 and g.column not in columns]

    def _advice(self, step):
        c = step.culprit
        if c and c["lost_without"] < c["lost"]:
            left = f"Leaving {c['column']!r} out of the check loses {c['lost_without']:,} rows instead of {c['lost']:,}"
            effect = ("and no group stands out" if not c["flagged_without"]
                      else f"and {c['flagged_without']} group{'s' * (c['flagged_without'] > 1)} still stand"
                           f"{'s' * (c['flagged_without'] == 1)} out")
            return (f"{c['column']!r} is empty in {c['missing']:,} of the rows that went. "
                    f"{left} {effect} (tested). Drop the column from the check, impute it, or report the loss.")
        if step.operation == "merge":
            return "These rows found no partner. Use how='left' to keep them, or find out why the keys are absent."
        if step.operation == "dropna":
            return "Impute, or report who was excluded. Dropping them changes the population the result describes."
        return "If this is intended, say so where the result is reported. Otherwise look at the condition."

    def report(self):
        """The findings as text. Quiet steps are only counted."""
        steps, flagged = self.steps, self.flagged
        crept = self._crept()
        lines = []
        if not steps:
            lines.append(f"whosgone: no rows were lost ({self.n_start:,} watched)")
        elif not flagged and not crept:
            many = "1 step" if len(steps) == 1 else f"{len(steps)} steps"
            lines.append(f"whosgone: {many} changed the row count, and no group was lost "
                         f"{self.threshold * 100:.0f} points more often than the rest")
        else:
            lines.append(f"whosgone: {len(flagged)} of {len(steps)} step{'s' * (len(steps) > 1)} "
                         f"changed who is in the data")
        by_line = {}
        for step in flagged:
            by_line.setdefault((step.file, step.line, step.source), []).append(step)
        for same in by_line.values():
            # A line inside a loop speaks once, through the run that lost the most.
            step = max(same, key=lambda s: s.n_lost / s.n_in)
            again = f", the worst of {len(same)} times this line stood out" if len(same) > 1 else ""
            hidden = self._hidden(step.groups)
            lines += ["", f"  {step.where}  {step.source}",
                      f"    {step.n_lost:,} of {step.n_in:,} rows lost ({_percent(step.n_lost / step.n_in)}){again}"]
            said = self._worth_saying(step.flagged)
            lines += [f"    {self._sentence(g, hidden, step.comparisons)}" for g in said[:4]]
            if len(said) > 4:
                lines.append(f"    and {len(said) - 4} more in .table({step.number})")
            lines.append(f"    Fix: {self._advice(step)}")
        if crept:
            hidden = self._hidden(self.overall())
            lines += ["", "  From start to finish, though no single step shows it"]
            lines += [f"    {self._sentence(g, hidden)}" for g in crept[:4]]
        unseen = [(s, c) for s in steps for c in s.unmeasured]
        if unseen:
            step, _ = unseen[0]
            names = ", ".join(repr(c) for c in dict.fromkeys(c for _, c in unseen))
            lines += ["", f"  Not compared from {step.where} on, because the column had gone: {names}"]
        if self.failures:
            lines += ["", f"  Could not follow {len(self.failures)} operation{'s' * (len(self.failures) > 1)}: "
                          + "; ".join(self.failures)]
        return "\n".join(lines)

    # ----------------------------------------------------------------- table

    def table(self, step):
        """Kept against excluded for one step, as a DataFrame. Small counts are hidden."""
        if isinstance(step, int):
            match = [s for s in self._log if s.number == step]
            if not match:
                raise KeyError(f"there is no step {step}")
            step = match[0]
        hidden = self._hidden(step.groups)
        rows = []
        for g in step.groups:
            hide = id(g) in hidden
            small = f"<{self.min_cell}" if g.n < self.min_cell else "hidden"
            effect = step.smd.get(g.column)
            rows.append({
                "column": g.column, "group": g.label,
                "before": small if hide else g.n,
                "kept": "hidden" if hide else g.n - g.lost,
                "excluded": "hidden" if hide else g.lost,
                "excluded %": None if hide else round(g.rate * 100, 1),
                "others %": None if hide or math.isnan(g.rest_rate) else round(g.rest_rate * 100, 1),
                "SMD": None if effect is None else round(effect[0] if isinstance(effect, tuple) else effect, 3),
                "flagged": g.flagged,
            })
        return pd.DataFrame(rows, columns=["column", "group", "before", "kept", "excluded", "excluded %",
                                           "others %", "SMD", "flagged"]).set_index(["column", "group"])

    def to_dict(self):
        """Plain data for json.dumps, with the same counts hidden as in the text."""
        def group(g, hidden):
            out = {"column": str(g.column), "group": g.label, "flagged": g.flagged}
            if id(g) in hidden:
                return {**out, "hidden": True}
            clean = lambda x: None if math.isnan(x) else round(x, 6)
            return {**out, "n": g.n, "lost": g.lost, "rate": clean(g.rate), "rest_rate": clean(g.rest_rate),
                    "low": clean(g.low), "high": clean(g.high)}

        steps = []
        for s in self.steps:
            hidden = self._hidden(s.groups)
            steps.append({
                "number": s.number, "parent": s.parent and s.parent.number, "operation": s.operation,
                "source": s.source, "file": s.file, "line": s.line,
                "n_in": s.n_in, "n_lost": s.n_lost, "n_out": s.n_out,
                "selected_on": [str(c) for c in s.selected_on], "unmeasured": [str(c) for c in s.unmeasured],
                "groups": [group(g, hidden) for g in s.groups]})
        overall = self.overall()
        return {"rows": self.n_start, "threshold": self.threshold, "steps": steps,
                "overall": [group(g, self._hidden(overall)) for g in overall], "failures": list(self.failures)}

    # --------------------------------------------------------------- diagram

    def flow(self, frame=None, labels=None, title="Rows at the start"):
        """A CONSORT style flow diagram as SVG text. It shows itself in a notebook.

        labels  the reasons to print, by step number, as in {1: "No baseline sample"}.
                Without one, the code of the step is printed.
        """
        return Flow(_draw(self, self.path(frame), labels or {}, title))

    def save(self, path, frame=None, labels=None, title="Rows at the start"):
        """Write the flow diagram to an SVG file."""
        with open(path, "w", encoding="utf-8") as file:
            file.write(self.flow(frame, labels, title))


class Flow(str):
    def _repr_svg_(self):
        return str(self)


def _wrap(text, width):
    lines, line = [], ""
    for word in str(text).split():
        while len(word) > width:
            if line:
                lines.append(line)
                line = ""
            lines.append(word[:width])
            word = word[width:]
        if len(line) + len(word) + 1 > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return [x for x in [*lines, line] if x] or [""]


def _draw(watch, path, labels, title):
    left, right, wide, gap, row = 20, 400, 300, 36, 18
    parts, y = [], 20

    def box(x, y, lines, kind):
        height = 20 + row * len(lines)
        parts.append(f'<rect x="{x}" y="{y}" width="{wide}" height="{height}" class="{kind}"/>')
        for i, (text, style) in enumerate(lines):
            parts.append(f'<text x="{x + 14}" y="{y + 24 + i * row}" class="{style}">{html.escape(text)}</text>')
        return height

    def arrow(x1, y1, x2, y2):
        parts.append(f'<path d="M{x1} {y1}L{x2} {y2}" class="line" marker-end="url(#tip)"/>')

    height = box(left, y, [(title, "name"), (f"n = {watch.n_start:,}", "n")], "main")
    middle, bottom = left + wide // 2, y + height
    for step in path:
        lines = [(f"Excluded (n = {step.n_lost:,})", "name")] if step.n_lost else []
        lines += [(t, "code" if step.number not in labels else "why")
                  for t in _wrap(labels.get(step.number, step.source), 36)]
        hidden = watch._hidden(step.groups)
        for g in watch._worth_saying(step.flagged)[:3]:
            text = (f"{g.column} {g.label}, counts too small to show" if id(g) in hidden else
                    f"{g.column} {g.label} lost {_percent(g.rate)}, others {_percent(g.rest_rate)}")
            lines += [(t, "flag") for t in _wrap(text, 38)]
        extra = step.n_out - (step.n_in - step.n_lost)
        if extra > 0:
            lines.append((f"{extra:,} rows added by repeated matches", "why"))
        side = bottom + gap // 2
        height = box(right, side, lines, "side flagged" if step.flagged else "side")
        next_top = side + height + gap // 2
        arrow(middle, bottom, middle, next_top - 2)
        arrow(middle, side + height // 2, right - 2, side + height // 2)
        bottom = next_top + box(left, next_top, [("Remaining", "name"), (f"n = {step.n_out:,}", "n")], "main")
    total_w, total_h = right + wide + 20, bottom + 20
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total_w} {total_h}" width="{total_w}" '
            f'height="{total_h}" role="img" aria-label="Flow of rows through each step"><style>'
            'rect{fill:#fff;stroke:#222;stroke-width:1}.flagged{stroke:#9c2f4b;stroke-width:2}'
            'text{font:13px Helvetica,Arial,sans-serif;fill:#222}.name{font-weight:600}'
            '.code{font:12px Consolas,Menlo,monospace;fill:#444}.flag{fill:#9c2f4b}'
            '.line{stroke:#222;fill:none}</style><defs><marker id="tip" viewBox="0 0 8 8" refX="7" refY="4" '
            'markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L8 4L0 8z" fill="#222"/></marker></defs>'
            f'<rect width="{total_w}" height="{total_h}" style="stroke:none"/>{"".join(parts)}</svg>')

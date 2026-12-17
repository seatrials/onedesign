"""Checks of a built boat against its sources.

Each check compares a number measured on the model with a reference figure and says how the reference was
used: `check` (independent: the model was not tuned to it), `fitted` (the model was tuned to meet it: it proves
the fit converged, not that the model is right), `construction` (the model is built from it: it proves the
transcription) or `info` (no reference; reported for the record).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np


@dataclass
class Check:
    id: str
    what: str
    model: float
    reference: float | list | None
    unit: str
    role: str                 # check | fitted | construction | info
    source: str = ""
    tol: float = 0.05         # relative (or, with a [low, high] reference, ignored)
    note: str = ""

    @property
    def diff(self):
        if self.reference is None or isinstance(self.reference, (list, tuple)):
            return None
        return self.model - self.reference

    @property
    def ok(self):
        if self.reference is None:
            return None
        if isinstance(self.reference, (list, tuple)):
            lo, hi = self.reference
            return bool((lo is None or self.model >= lo - 1e-9) and (hi is None or self.model <= hi + 1e-9))
        if self.reference == 0:
            return bool(abs(self.model) <= self.tol)
        return bool(abs(self.model / self.reference - 1) <= self.tol)

    def row(self):
        d = {k: (float(v) if isinstance(v, np.floating) else v) for k, v in asdict(self).items()}
        d["diff"] = self.diff
        d["ok"] = self.ok
        return d


def fmt_ref(c: Check):
    r = c.reference
    if r is None:
        return "-"
    if isinstance(r, (list, tuple)):
        lo, hi = r
        if lo is None:
            return f"at most {hi:g}"
        if hi is None:
            return f"at least {lo:g}"
        return f"{lo:g}-{hi:g}"
    return f"{r:.4g}"


def summary(checks: list[Check]) -> dict:
    by = {}
    for c in checks:
        if c.ok is None:
            continue
        by.setdefault(c.role, [0, 0])
        by[c.role][0] += bool(c.ok)
        by[c.role][1] += 1
    return by


def markdown(checks: list[Check]) -> str:
    out = ["| id | quantity | model | reference | unit | role | source | result |", "|---|---|---|---|---|---|---|---|"]
    for c in checks:
        res = "-" if c.ok is None else ("✓" if c.ok else "✗")
        if c.diff is not None and c.reference:
            res += f" {100 * (c.model / c.reference - 1):+.1f} %"
        note = f" ({c.note})" if c.note else ""
        out.append(f"| `{c.id}` | {c.what}{note} | {c.model:.4g} | {fmt_ref(c)} | {c.unit} | {c.role} | {c.source} | {res} |")
    return "\n".join(out)


def as_rows(checks):
    return [c.row() for c in checks]


def jsonable(x):
    if isinstance(x, dict):
        return {k: jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, (np.floating, np.integer, np.bool_)):
        return x.item()
    if isinstance(x, np.ndarray):
        return x.tolist()
    return x

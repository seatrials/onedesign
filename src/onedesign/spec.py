"""Load a class's sourced data (class.yaml) and traced lines (lines.yaml).

Every number the geometry uses comes through here, so that each one has a unit, a kind and a source.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

import numpy as np
import yaml

KINDS = ("published", "rule", "certificate", "offsets", "drawing", "estimate")


@dataclass
class Quantity:
    name: str
    value: Any
    unit: str
    kind: str
    source: str | None = None
    note: str = ""
    alternatives: list = field(default_factory=list)


@dataclass
class ClassSpec:
    id: str
    name: str
    raw: dict
    lines_raw: dict
    quantities: dict[str, Quantity]

    def q(self, name: str):
        """The value of a quantity."""
        return self.quantities[name].value

    def __getitem__(self, name: str) -> Quantity:
        return self.quantities[name]

    @property
    def sources(self) -> dict:
        return self.raw.get("sources", {})

    @property
    def configurations(self) -> dict:
        return self.raw.get("configurations", {})


def data_dir(class_id: str) -> Path:
    return Path(str(resources.files("onedesign") / "data" / class_id))


def available() -> list[str]:
    root = Path(str(resources.files("onedesign") / "data"))
    return sorted(p.name for p in root.iterdir() if (p / "class.yaml").exists())


def load(class_id: str) -> ClassSpec:
    d = data_dir(class_id)
    raw = yaml.safe_load((d / "class.yaml").read_text())
    lines = yaml.safe_load((d / "lines.yaml").read_text()) if (d / "lines.yaml").exists() else {}
    qs = {}
    for name, q in raw.get("quantities", {}).items():
        kind = q.get("kind")
        if kind not in KINDS:
            raise ValueError(f"{class_id}: {name}: kind {kind!r} not one of {KINDS}")
        if kind != "estimate" and not q.get("source"):
            raise ValueError(f"{class_id}: {name}: a {kind} quantity needs a source")
        if q.get("source") and q["source"] not in raw.get("sources", {}):
            raise ValueError(f"{class_id}: {name}: unknown source {q['source']!r}")
        qs[name] = Quantity(name, q["value"], q.get("unit", ""), kind, q.get("source"), q.get("note", ""),
                            q.get("alternatives", []))
    return ClassSpec(raw["id"], raw["name"], raw, lines, qs)


class Drawing:
    """Converts traced pixels of one drawing to the class frame (metres)."""

    def __init__(self, spec: ClassSpec, view: str, z_px_dwl: float | None = None):
        self.spec = spec
        self.view = view
        self.cal = spec.lines_raw[view]["calibration"]
        self.length = spec.q(self.cal["length"]) if "length" in self.cal else spec.q("hull.loa")
        self.x0 = self.cal["x_stern_px"]
        self.px_per_m = (self.cal["x_bow_px"] - self.x0) / self.length
        self.z_px_dwl = z_px_dwl

    def x(self, px):
        return (np.asarray(px, float) - self.x0) / self.px_per_m

    def z(self, py):
        return (self.z_px_dwl - np.asarray(py, float)) / self.px_per_m

    def xz(self, pts):
        pts = np.asarray(pts, float)
        return np.column_stack([self.x(pts[:, 0]), self.z(pts[:, 1])])

    def px(self, x):
        return np.asarray(x, float) * self.px_per_m + self.x0

    def py(self, z):
        return self.z_px_dwl - np.asarray(z, float) * self.px_per_m

"""A boat's shape may not change without a new version, and the public figures may not show a private drawing.

After a deliberate change of shape: raise the version (src/onedesign/__init__.py), describe it in CHANGELOG.md, then
    python tests/test_version.py
"""
import json
import re
from pathlib import Path

import numpy as np

import onedesign
from onedesign import export, figures
from onedesign.boats import f50, hobie16, ilca7, j105, outrage280

REPO = Path(__file__).resolve().parents[1]
RECORD = Path(__file__).with_name("shapes.json")
BOATS = {"j105": (j105, ("upwind", "downwind_a2")), "ilca7": (ilca7, ("upwind", "downwind")),
         "f50": (f50, ("foiling_upwind", "foiling_downwind", "hullborne")),
         "outrage280": (outrage280, ("underway",)), "hobie16": (hobie16, ("upwind", "downwind"))}


def shapes():
    """Volume and extent of every solid, and extent of every sail, for each boat and configuration."""
    out = {}
    for cid, (mod, cfgs) in BOATS.items():
        for cfg in cfgs:
            b = mod.build(cfg, crew=False)
            parts = {n: [float(m.volume), *m.bounds.ravel().tolist()] for n, m in b.solids.items()}
            parts |= {f"sail_{n}": [*s.reshape(-1, 3).min(0).tolist(), *s.reshape(-1, 3).max(0).tolist()] for n, s in b.sails.items()}
            out[f"{cid}/{cfg}"] = {n: np.round(v, 4).tolist() for n, v in parts.items()}
    return out


def changed(old, new, tol=2e-3):
    out = [f"{k}: parts" for k in old.keys() | new.keys() if old.get(k, {}).keys() != new.get(k, {}).keys()]
    return out + [f"{k} {n}" for k in old.keys() & new.keys() for n in old[k].keys() & new[k].keys()
                  if not np.allclose(old[k][n], new[k][n], atol=tol, rtol=0)]


def test_shapes_have_not_changed_within_a_version():
    assert changed(json.loads(RECORD.read_text())["shapes"], shapes()) == [], __doc__


def test_changelog_leads_with_this_version():
    v = re.findall(r"^## (\d+\.\d+\.\d+), \d{4}-\d\d-\d\d$", (REPO / "CHANGELOG.md").read_text(), flags=re.M)
    assert v[0] == onedesign.__version__ and v == sorted(v, key=lambda s: tuple(map(int, s.split("."))), reverse=True)
    assert f"@v{onedesign.__version__}" in (REPO / "README.md").read_text()


def test_committed_models_carry_a_version():
    files = sorted((REPO / "docs" / "models").glob("*.stl"))
    assert len(files) == 10
    made_with = json.loads(RECORD.read_text())["version"]            # the last version to change a shape
    for p in files:
        name, v, cid, _ = export.version_of(p).split()
        assert name == "onedesign" and cid == p.name.split("_")[0]
        assert tuple(map(int, v.split("."))) >= tuple(map(int, made_with.split(".")))


def test_public_overlays_do_not_open_the_drawings(tmp_path, monkeypatch):
    b = j105.build("upwind", crew=False)

    def no(*a, **k):
        raise AssertionError("a drawing that may not be redistributed was opened for a public figure")
    monkeypatch.setattr(figures.Image, "open", no)
    figures.profile_overlay(b, tmp_path / "profile.png")
    figures.plan_overlay(b, tmp_path / "plan.png")


if __name__ == "__main__":
    new = shapes()
    if RECORD.exists():
        old = json.loads(RECORD.read_text())
        diff = changed(old["shapes"], new)
        if diff and old["version"] == onedesign.__version__:
            raise SystemExit(f"these changed, but the version is still {onedesign.__version__}: raise it first\n  " + "\n  ".join(diff))
        print("changed:", diff or "nothing")
        if not diff:
            raise SystemExit
    RECORD.write_text(json.dumps(dict(version=onedesign.__version__, shapes=new), indent=1))
    print("recorded", RECORD)

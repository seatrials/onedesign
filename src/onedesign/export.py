"""Exports of a built boat for each use.

    cfd/      closed STL solids, one per part, sails thickened; the whole boat; the boat above and below the DWL
    sim/      boat.glb (named parts, sails as open surfaces, crew as their own nodes) for simulators and renderers
    print/    one watertight, scaled STL for a printer (sails and spars thickened to a printable wall), and the crew
              as a second file at the same scale and in place, to glue on or leave off
    crew      cfd/crew/<role>.stl, crew.stl and crew.json (masses, centres): never merged into boat.stl
    physics.json   hydrostatics, sail areas and centres, reference points, for simulators and VPPs
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import trimesh

from . import __version__
from .checks import jsonable
from .geometry import sails as sl
from .geometry.crew import summary as crew_summary
from .geometry.mesh import thicken, union


def stamp(path: Path, boat):
    """Write the version, class and configuration into a binary STL's 80-byte header, which readers ignore, so that a
    file copied elsewhere still says what it is: head -c 80 boat.stl"""
    label = f"onedesign {__version__} {boat.spec.id} {boat.configuration}".encode("ascii")[:80]
    with open(path, "r+b") as f:
        f.write(label.ljust(80, b"\0"))


def version_of(path: Path) -> str:
    """The label stamp() wrote."""
    with open(path, "rb") as f:
        return f.read(80).rstrip(b"\0").decode("ascii", "replace")


def _put(mesh: trimesh.Trimesh, path: Path, boat):
    path.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(path)
    stamp(path, boat)


def cfd(boat, out: Path, sail_thickness: float = 0.01):
    """STL solids in metres, in the class frame."""
    out = Path(out)
    parts = {}
    for name, m in boat.solids.items():
        parts[name] = m
    for name in boat.sails:
        parts[f"sail_{name}"] = boat.sail_mesh(name, sail_thickness)
    for name, m in parts.items():
        _put(m, out / f"{name}.stl", boat)
    whole = union(list(parts.values()))
    _put(whole, out / "boat.stl", boat)
    if getattr(boat, "rigging", None):
        import json
        rig = {n: dict(kind=r.get("kind", ""), diameter_m=r["d"], path_m=np.round(np.asarray(r["path"], float), 4).tolist(),
                       length_m=round(float(np.sum(np.linalg.norm(np.diff(np.asarray(r["path"], float), axis=0), axis=1))), 3),
                       basis=r.get("basis", "")) for n, r in boat.rigging.items()}
        (out / "rigging.json").write_text(json.dumps(rig, indent=1))
        _put(union(list(boat.rigging_meshes().values())), out / "rigging.stl", boat)
    if getattr(boat, "crew", None):
        for n, c in boat.crew.items():
            _put(c.mesh, out / "crew" / f"{n}.stl", boat)
        _put(union(list(boat.crew_meshes().values())), out / "crew.stl", boat)
        (out / "crew.json").write_text(json.dumps(jsonable(crew_summary(boat.crew)), indent=1))
    above = whole.slice_plane([0, 0, 0], [0, 0, 1], cap=True)
    below = boat.hull.slice_plane([0, 0, 0], [0, 0, -1], cap=True)
    _put(above, out / "boat_above_dwl.stl", boat)
    _put(below, out / "hull_below_dwl.stl", boat)
    return dict(parts=sorted(parts), whole_watertight=bool(whole.is_watertight), sail_thickness=sail_thickness,
                crew=sorted(getattr(boat, "crew", {}) or {}))


def sim(boat, out: Path):
    """A glTF binary with one named node per part (sails as open, two-sided surfaces)."""
    out = Path(out)
    scene = trimesh.Scene(metadata=dict(onedesign=__version__, class_id=boat.spec.id, configuration=boat.configuration))
    colours = dict(hull=[235, 235, 230, 255], mast=[60, 60, 65, 255], boom=[60, 60, 65, 255], bowsprit=[30, 30, 30, 255])
    for name, m in boat.solids.items():
        mm = m.copy()
        mm.visual.face_colors = colours.get(name, [200, 200, 200, 255])
        scene.add_geometry(mm, node_name=name, geom_name=name)
    for name in boat.sails:
        mm = boat.sail_mesh(name)
        mm.visual.face_colors = [250, 250, 245, 255] if name != "spinnaker" else [230, 60, 50, 255]
        scene.add_geometry(mm, node_name=f"sail_{name}", geom_name=f"sail_{name}")
    for name, mm in boat.rigging_meshes().items():
        mm.visual.face_colors = [120, 120, 125, 255]
        scene.add_geometry(mm, node_name=f"rig_{name}", geom_name=f"rig_{name}")
    for name, mm in boat.crew_meshes().items():
        mm = mm.copy()
        mm.visual.face_colors = [25, 30, 45, 255]
        scene.add_geometry(mm, node_name=f"crew_{name}", geom_name=f"crew_{name}")
    out.mkdir(parents=True, exist_ok=True)
    scene.export(out / "boat.glb")
    return dict(file="boat.glb", frame="class frame, metres (x forward, y port, z up from the DWL)")


def printable(boat, out: Path, scale: float = 50.0, min_wall_mm: float = 1.2, min_spar_mm: float = 2.5,
              base: bool = True):
    """A watertight model at 1:scale, in millimetres, sitting on its waterline plane if `base` (the part below the
    DWL removed, for a tunnel floor), else the whole boat. Sails and spars are thickened so that no wall is
    thinner than the printer can lay down."""
    out = Path(out)
    k = 1000.0 / scale  # metres full size -> millimetres at scale
    parts = []
    for name, m in boat.solids.items():
        mm = m.copy()
        if name != "hull":
            # spars: grow about their own axis so that the smallest dimension is printable
            ext = np.sort(mm.extents)[0] * k
            if ext < min_spar_mm:
                c = mm.centroid
                f = min_spar_mm / ext
                T = np.eye(4)
                T[:3, :3] = np.diag([f if mm.extents[i] * k < min_spar_mm * 1.5 else 1.0 for i in range(3)])
                mm.apply_translation(-c)
                mm.apply_transform(T)
                mm.apply_translation(c)
        parts.append(mm)
    for name in boat.sails:
        parts.append(thicken(boat.sails[name], min_wall_mm / k))
    whole = union(parts)
    if base:
        whole = whole.slice_plane([0, 0, 0], [0, 0, 1], cap=True)
    whole.apply_scale(k)
    path = out / f"{boat.spec.id}_{boat.configuration}_1to{int(scale)}{'_on_dwl' if base else ''}.stl"
    _put(whole, path, boat)
    info = dict(onedesign=__version__, file=path.name, scale=f"1:{scale:g}", units="mm", watertight=bool(whole.is_watertight),
                extents_mm=[round(float(e), 1) for e in whole.extents], min_wall_mm=min_wall_mm, min_spar_mm=min_spar_mm)
    if getattr(boat, "crew", None):
        # the crew print on their own, at the same scale and in place, so they can be glued on or left off
        crew = union(list(boat.crew_meshes().values()))
        if base:
            crew = crew.slice_plane([0, 0, 0], [0, 0, 1], cap=True)
        crew.apply_scale(k)
        cpath = out / f"{boat.spec.id}_{boat.configuration}_1to{int(scale)}_crew.stl"
        _put(crew, cpath, boat)
        info["crew_file"] = cpath.name
        info["crew_watertight"] = bool(crew.is_watertight)
    return info


def physics(boat, stats: dict, out: Path):
    """Numbers a simulator needs, each with how it was obtained."""
    spec = boat.spec
    s = {}
    for name, pts in boat.sails.items():
        area = sl.surface_area(pts)
        a = pts[:-1, :-1]; b = pts[1:, :-1]; c = pts[1:, 1:]
        tri_c = (a + b + c) / 3
        tri_a = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=2)
        ce = (tri_c * tri_a[..., None]).sum(axis=(0, 1)) / tri_a.sum()
        plan = getattr(boat, "plans", {}).get(name)
        s[name] = dict(surface_area=area, flat_area=getattr(plan, "area", None), centre_of_effort=ce,
                       edges=sl.edge_lengths(pts))
    data = dict(
        onedesign=__version__, class_id=spec.id, name=spec.name, configuration=boat.configuration,
        frame=spec.raw["frame"],
        hydrostatics=dict(design=stats.get("dwl"), lightship_orc=stats.get("lightship")),
        sails=s, points=boat.points, derived=boat.derived,
        crew=crew_summary(getattr(boat, "crew", {}) or {}),
        masses=dict(design=spec.q("hull.displacement_design"), lightship=spec.q("hull.displacement_lightship"),
                    crew_max=spec.q("crew.max_weight"), ballast=spec.q("hull.ballast")),
    )
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"physics_{boat.configuration}.json").write_text(json.dumps(jsonable(data), indent=1))
    return data

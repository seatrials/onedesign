"""A built boat: named parts (closed solids and sail surfaces) plus the reference points and numbers the build
derived, so that checks, exporters and figures all read the same thing."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import trimesh

from .spec import ClassSpec


@dataclass
class Boat:
    spec: ClassSpec
    configuration: str
    solids: dict[str, trimesh.Trimesh]           # closed parts: hull (with keel, rudder, coachroof), spars
    sails: dict[str, np.ndarray]                  # sail surfaces, (ns, nchord, 3) point grids
    points: dict[str, np.ndarray] = field(default_factory=dict)   # named reference points (frame metres)
    derived: dict[str, dict] = field(default_factory=dict)        # numbers the build computed, with how
    heel: float = 0.0
    # standing and running rigging, deck hardware: name -> dict(path=(k, 3) polyline, d=diameter m, kind=...).
    # Kept apart from the solids: thin enough to break a print and usually left out of a CFD mesh; exported on
    # their own (rigging.json) for windage, and drawn in renders and the sim model.
    rigging: dict[str, dict] = field(default_factory=dict)
    # crew: name -> geometry.crew.Member (a watertight body cut clear of the solids, its mass and centre). Separate
    # objects: left out of boat.stl and the print, exported on their own (crew/, crew.json, a separate print file).
    crew: dict = field(default_factory=dict)

    def crew_meshes(self) -> dict[str, trimesh.Trimesh]:
        return {n: c.mesh for n, c in self.crew.items()}

    def rigging_meshes(self, min_d: float = 0.0) -> dict[str, trimesh.Trimesh]:
        from .geometry.mesh import tube
        out = {}
        for n, r in self.rigging.items():
            path = np.asarray(r["path"], float)
            out[n] = tube(path, max(r["d"], min_d) / 2, n=8)
        return out

    @property
    def hull(self) -> trimesh.Trimesh:
        return self.solids["hull"]

    def sail_mesh(self, name: str, thickness: float | None = None) -> trimesh.Trimesh:
        from .geometry.mesh import grid, thicken
        pts = self.sails[name]
        return thicken(pts, thickness) if thickness else grid(pts)

    def meshes(self, sail_thickness: float | None = None) -> dict[str, trimesh.Trimesh]:
        out = dict(self.solids)
        for name in self.sails:
            out[f"sail_{name}"] = self.sail_mesh(name, sail_thickness)
        return out

    def heeled(self, heel_deg: float, sink: float = 0.0, trim_deg: float = 0.0) -> "Boat":
        """The boat heeled to starboard-down for positive heel... (rotation about x through the origin), then
        trimmed bow down by trim_deg (about y) and sunk by `sink` metres. Hydrostatic balance is not solved here."""
        R = trimesh.transformations.rotation_matrix(np.radians(-heel_deg), [1, 0, 0])
        R = trimesh.transformations.rotation_matrix(np.radians(trim_deg), [0, 1, 0]) @ R
        R[2, 3] -= sink
        solids = {k: m.copy().apply_transform(R) for k, m in self.solids.items()}
        sails = {k: trimesh.transform_points(v.reshape(-1, 3), R).reshape(v.shape) for k, v in self.sails.items()}
        points = {k: trimesh.transform_points(np.atleast_2d(v), R)[0] for k, v in self.points.items()}
        rig = {k: dict(v, path=trimesh.transform_points(np.asarray(v["path"], float), R)) for k, v in self.rigging.items()}
        from .geometry.crew import transform
        crew = {k: transform(v, R) for k, v in self.crew.items()}
        return Boat(self.spec, self.configuration, solids, sails, points, dict(self.derived), heel_deg, rig, crew)

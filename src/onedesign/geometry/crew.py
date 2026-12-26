"""Crew: simple articulated sailors (capsule limbs, a slab torso, an ellipsoid head), posed for the job each does
and sized so that each body's volume matches its mass.

Segment lengths are fractions of stature from Drillis & Contini (1966), as tabulated by Winter, "Biomechanics and
Motor Control of Human Movement" (4th ed., 2009, fig. 4.1). Limb girths are a starting guess that is scaled, all
together, until the body's volume is mass / BODY_DENSITY. Lifejackets, helmets and clothing are left out.

Crew are kept apart from the boat's solids (Boat.crew), so that a print or a bare-hull CFD case can leave them out;
each body is cut by the boat's solids, so that sitting on a deck or standing in a pod never overlaps the boat.

Pose angles are in the body frame (x the way the sailor faces, y to their left, z up): each segment's direction is
given by `theta`, its angle from straight up in the sagittal plane (0 up, 90 forward, 180 down, negative leaning
back), and optionally `splay`, its angle out to its own side.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import trimesh

BODY_DENSITY = 1000.0   # kg/m3: whole body with normal lung volume (Winter 2009, table 4.1: 1.01-1.06 by segment)

# Drillis & Contini segment lengths, fractions of stature H
SEG = dict(
    pelvis_to_hip=0.05, hip_half_width=0.096, shoulder_half_width=0.129, hip_to_shoulder=0.288,
    neck=0.052, head=0.130, upper_arm=0.186, forearm=0.146, hand=0.108, thigh=0.245, shank=0.246,
    foot=0.152, ankle_height=0.039,
)
# radii (fractions of H) before the volume fit: [start, end] of each capsule
GIRTH = dict(
    upper_arm=(0.026, 0.021), forearm=(0.021, 0.016), hand=(0.014, 0.012), thigh=(0.044, 0.030),
    shank=(0.030, 0.019), foot=(0.016, 0.014), neck=(0.026, 0.026),
    torso_hip=0.055, torso_shoulder=0.050, head=(0.054, 0.046, 0.064),   # head: half depth, half width, half height
)

POSES = {
    # sitting upright on a seat, feet on the floor in front
    "sit": dict(torso=0, head=0, upper_arm=(165, 8), forearm=(100, 0), thigh=(90, 6), shank=(175, 0)),
    # sitting on a deck edge facing outboard, legs over the side, leaning out (keelboat rail)
    "rail": dict(torso=18, head=5, upper_arm=(150, 10), forearm=(110, 5), thigh=(98, 8), shank=(178, 2)),
    # hiking a dinghy from the side deck, feet under the strap, body leaning out back over the water
    "hike": dict(torso=-62, head=-35, upper_arm=(120, 12), forearm=(75, 0), thigh=(92, 4), shank=(150, 0),
                 right=dict(upper_arm=(95, 25), forearm=(60, 10))),
    # out on a trapeze: feet on the boat's edge, body nearly straight, hanging from the hips; hands at the sheet or tiller
    "trapeze": dict(torso=-66, head=-40, upper_arm=(118, 14), forearm=(78, 0), thigh=(100, 5), shank=(108, 0), foot=22),
    # sitting on a low frame (a catamaran's side bar), legs out along the trampoline
    "sit_low": dict(torso=-6, head=0, upper_arm=(145, 14), forearm=(85, 0), thigh=(74, 10), shank=(116, 0), foot=40),
    # helming a keelboat from the side deck, tiller in the aft hand, mainsheet in the other
    "helm": dict(torso=-8, head=0, upper_arm=(150, 15), forearm=(95, 0), thigh=(88, 10), shank=(170, 0)),
    # crouched in a pod: squatting, upper body forward
    "crouch": dict(torso=40, head=60, upper_arm=(150, 8), forearm=(110, 0), thigh=(115, 10), shank=(205, 0)),
    # grinding at a pedestal: standing, bent forward from the hips, hands on the handles
    "grind": dict(torso=55, head=70, upper_arm=(120, 10), forearm=(90, 5), thigh=(172, 6), shank=(182, 0)),
    "stand": dict(torso=0, head=0, upper_arm=(178, 6), forearm=(178, 0), thigh=(180, 4), shank=(180, 0)),
}


def _dir(theta, splay=0.0, side=1.0):
    t, s = math.radians(theta), math.radians(splay)
    return np.array([math.sin(t) * math.cos(s), side * math.sin(s), math.cos(t) * math.cos(s)])


def _ang(v):
    return v if isinstance(v, (tuple, list)) else (v, 0.0)


def skeleton(pose: dict, H: float) -> dict:
    """Joint positions in the body frame, origin at the seat point (under the pelvis, between the hips)."""
    J = {}
    hip_c = np.array([0, 0, SEG["pelvis_to_hip"] * H])
    t = _dir(pose["torso"])
    sh_c = hip_c + t * SEG["hip_to_shoulder"] * H
    J["hip_c"], J["shoulder_c"] = hip_c, sh_c
    J["neck_top"] = sh_c + t * SEG["neck"] * H
    J["head_dir"] = _dir(pose.get("head", pose["torso"]))
    for side, nm in ((1, "left"), (-1, "right")):
        p = {**pose, **pose.get(nm, {})}
        y = np.array([0, side, 0])
        hip = hip_c + y * SEG["hip_half_width"] * H
        sh = sh_c + y * SEG["shoulder_half_width"] * H
        th, sp = _ang(p["thigh"]); knee = hip + _dir(th, sp, side) * SEG["thigh"] * H
        th, sp = _ang(p["shank"]); ankle = knee + _dir(th, sp, side) * SEG["shank"] * H
        toe = ankle + _dir(p.get("foot", 95), 0, side) * SEG["foot"] * H * 0.75
        th, sp = _ang(p["upper_arm"]); elbow = sh + _dir(th, sp, side) * SEG["upper_arm"] * H
        th, sp = _ang(p["forearm"]); wrist = elbow + _dir(th, sp, side) * SEG["forearm"] * H
        hand = wrist + (wrist - elbow) / np.linalg.norm(wrist - elbow) * SEG["hand"] * H * 0.6
        J.update({f"hip_{nm}": hip, f"shoulder_{nm}": sh, f"knee_{nm}": knee, f"ankle_{nm}": ankle, f"toe_{nm}": toe,
                  f"elbow_{nm}": elbow, f"wrist_{nm}": wrist, f"hand_{nm}": hand})
    return J


def _sphere(c, r, sub=2):
    s = trimesh.creation.icosphere(subdivisions=sub, radius=r)
    s.apply_translation(c)
    return s


def _capsule(a, b, ra, rb):
    return trimesh.convex.convex_hull(np.vstack([_sphere(a, ra).vertices, _sphere(b, rb).vertices]))


def _body(J, H, k):
    g = {n: (np.asarray(v) * H * k if isinstance(v, tuple) else v * H * k) for n, v in GIRTH.items()}
    parts = []
    torso_pts = []
    for nm in ("left", "right"):
        torso_pts += [_sphere(J[f"hip_{nm}"] * [1, 0.75, 1], g["torso_hip"]).vertices,
                      _sphere(J[f"shoulder_{nm}"] * [1, 0.85, 1] - (J["shoulder_c"] - J["hip_c"]) * 0.06, g["torso_shoulder"]).vertices]
    parts.append(trimesh.convex.convex_hull(np.vstack(torso_pts)))
    parts.append(_capsule(J["shoulder_c"], J["neck_top"], *g["neck"]))
    hd = J["head_dir"]
    head = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
    head.vertices *= np.array([g["head"][0], g["head"][1], g["head"][2]])
    R = trimesh.geometry.align_vectors([0, 0, 1], hd)
    head.apply_transform(R)
    head.apply_translation(J["neck_top"] + hd * g["head"][2] * 0.8)
    parts.append(head)
    for nm in ("left", "right"):
        for a, b, seg in (("shoulder", "elbow", "upper_arm"), ("elbow", "wrist", "forearm"), ("wrist", "hand", "hand"),
                          ("hip", "knee", "thigh"), ("knee", "ankle", "shank"), ("ankle", "toe", "foot")):
            parts.append(_capsule(J[f"{a}_{nm}"], J[f"{b}_{nm}"], *g[seg]))
    return trimesh.boolean.union(parts, engine="manifold")


def sailor(pose: str | dict, mass: float, stature: float = 1.80) -> tuple[trimesh.Trimesh, dict]:
    """A watertight body in the body frame, with volume mass / BODY_DENSITY; returns (mesh, joints)."""
    P = POSES[pose] if isinstance(pose, str) else pose
    J = skeleton(P, stature)
    target = mass / BODY_DENSITY
    k = 1.0
    for _ in range(6):          # volume ~ k^2 (radii scale, lengths do not), with the overlaps: a few secant steps
        v = _body(J, stature, k).volume
        k *= math.sqrt(target / v)
    m = _body(J, stature, k)
    return m, dict(J, girth_scale=k)


@dataclass
class Member:
    """One crew member placed on a boat (Boat.crew)."""
    role: str
    pose: str
    mass: float
    mesh: trimesh.Trimesh
    centre: np.ndarray            # centre of volume (= of mass, uniform density), frame metres
    basis: str = ""
    joints: dict = field(default_factory=dict)


def place(role, pose, mass, at, facing, anchor="seat", stature=1.80, basis="") -> Member:
    """A sailor with its seat point (anchor "seat") or the soles of its feet (anchor "feet", `at` z is the floor)
    or its ankles (anchor "ankles") at `at`, facing `facing` (deg from +x towards +y, in the boat's frame)."""
    m, J = sailor(pose, mass, stature)
    a = math.radians(facing)
    T = np.eye(4)
    T[:3, :3] = [[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]
    m.apply_transform(T)
    off = np.asarray(at, float).copy()
    if anchor == "feet":
        off[2] -= m.bounds[0, 2]
    elif anchor == "ankles":
        off -= T[:3, :3] @ (J["ankle_left"] + J["ankle_right"]) / 2
    m.apply_translation(off)
    joints = {n: (T[:3, :3] @ v + off) if isinstance(v, np.ndarray) and v.shape == (3,) and n != "head_dir" else v
              for n, v in J.items()}
    return Member(role, pose if isinstance(pose, str) else "custom", float(mass), m, np.asarray(m.center_mass), basis, joints)


def cut(member: Member, boat_solid: trimesh.Trimesh, one_piece: bool = False) -> Member:
    """The member less whatever of the boat's solids (one union) it overlaps (a seat in the deck, legs in a pod).
    one_piece: keep the largest piece only, for legs inside a narrow hull whose knees would graze its skin."""
    m = trimesh.boolean.difference([member.mesh, boat_solid], engine="manifold")
    if one_piece and len(m.faces):
        m = max(m.split(only_watertight=False), key=lambda p: abs(p.volume))
    if len(m.faces) and m.is_watertight:
        member.mesh = m
    return member


def transform(member: Member, T) -> Member:
    m = member.mesh.copy().apply_transform(T)
    j = {n: (trimesh.transform_points(v[None], T)[0] if isinstance(v, np.ndarray) and v.shape == (3,) and n != "head_dir" else v)
         for n, v in member.joints.items()}
    return Member(member.role, member.pose, member.mass, m, trimesh.transform_points(member.centre[None], T)[0], member.basis, j)


def summary(crew: dict) -> dict:
    """Total mass, centre of mass and the members, for physics.json."""
    if not crew:
        return {}
    M = sum(c.mass for c in crew.values())
    cg = sum(c.mass * c.centre for c in crew.values()) / M
    return dict(total_mass=M, centre_of_mass=cg,
                members={n: dict(role=c.role, pose=c.pose, mass=c.mass, centre=c.centre, basis=c.basis,
                                 volume=float(c.mesh.volume)) for n, c in crew.items()})


def layout(entries: list, top, half_breadth, solids, centre_y: float = 0.0, stature: float = 1.80,
           one_piece: bool = False) -> dict:
    """Crew from a configuration's `crew` list (class.yaml), starboard tack (windward = -y).

    Each entry: role, pose, mass, x (m from the stern), side (windward | leeward | centre), then where across:
    `inboard` (m in from the hull's side at x; negative is outboard of it) or `off_centre` (m out from the hull's
    centreline, towards `side`); height: `z` (m above the sheer at x, default 0) for the seat point, or `feet` (m
    above the sheer, usually negative, for a floor in a pod or cockpit); or instead of all these `seat` or `ankles`,
    [y, z] in the boat's frame (a trapeze sailor's ankles are at the boat's edge); facing (deg: 0 forward, 90 inboard, -90
    outboard, 180 aft). centre_y: the centreline of the hull the crew are on (a catamaran's windward hull).
    one_piece: see cut()."""
    from .mesh import union
    boat_solid = union([m for m in solids if m is not None])
    out = {}
    for i, e in enumerate(entries):
        s = {"windward": -1.0, "leeward": 1.0, "centre": 0.0}[e.get("side", "windward")]
        x = float(e["x"])
        hull_c = s * centre_y if s else 0.0
        if "inboard" in e:
            y = hull_c + s * (float(half_breadth(x)) - float(e["inboard"]))
        else:
            y = hull_c + (s or 1.0) * float(e.get("off_centre", 0.0))
        zt = float(top(x))
        anchor, z = ("feet", zt + float(e["feet"])) if "feet" in e else ("seat", zt + float(e.get("z", 0.0)))
        for k in ("seat", "ankles"):          # placed outright: [y, z] in the boat's frame
            if k in e:
                anchor, (y, z) = k, e[k]
        facing = float(e.get("facing", 0.0)) * (-s if s else 1.0)
        name = e.get("name") or f"{e['role']}"
        if name in out:
            name = f"{name}_{i}"
        m = place(e["role"], e["pose"], float(e["mass"]), [x, y, z], facing, anchor, e.get("stature", stature),
                  e.get("basis", "estimate"))
        out[name] = cut(m, boat_solid, one_piece)
    return out

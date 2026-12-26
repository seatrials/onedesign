# Changelog

Each version is a git tag (`v0.5.0`). Pin one, and quote it with any result made from these boats.

- **Second number (0.2 to 0.3):** a boat's shape, or a number it is built from, changed. Results made with the older version may not compare.
- **Third number (0.2.0 to 0.2.1):** documents, pictures, tools or tests only. The boats are the same.

Every STL carries its version, boat and configuration in its header (`head -c 80 boat.stl`), and `physics_*.json` and
`boat.glb` carry them too. Files without one were made with 0.1.0, or with an unreleased copy between 0.1.0 and 0.2.0.

## 0.5.0, 2026-12-23

The J/105, ILCA 7, F50 and Whaler are unchanged: results made with 0.4.0 or 0.4.1 still compare.

- New: Hobie 16 (`hobie16`), configurations `upwind` (both crew on the trapeze) and `downwind`. Side view, rig and sails come
  from the builder's own vector drawing; the hulls' breadths and section from the 1971 brochure, a small scan.
- Not fitted, and agreeing: she draws 0.253 m at the class's lightest racing weight (0.254 m published), and her hull's edges lie
  within 8 mm rms of a photographed boat's.
- Her jib has 4.06 m², not the 5.12 m² published: no set of edges found, taped or drawn, gives the published area.
- Her section away from amidships, sail cambers, sheeting angles and crew places are estimates
  (`src/onedesign/data/hobie16/NOTES.md`).
- Two new crew poses, `trapeze` and `sit_low`.

## 0.4.1, 2026-12-22

No boat changes shape: results made with 0.4.0 still compare.

- New number for the ILCA 7: `crew.hiking_reach_max`, 0.95 m, how far from the centreline a fully hiked sailor's centre of
  mass gets (Day 2017, checked against force-plate measurements by Schutz et al. 2011). The drawn sailor's 0.85 m is a
  posture, not the limit: a simulator should use this number for the limit.

## 0.4.0, 2026-12-22

The F50 changed shape. Redo anything made with its hulls. The J/105, ILCA 7 and Whaler are the same as in 0.3.0.

### F50
- Each hull is 0.60 m wide, was 0.90 m, a guess. Measured on two photos of one boat, one from each side; 0.5 to 0.7 m all
  fit about as well.
- The transom is 0.42 m wide, was 0.72 m.
- The hulls' centrelines are 7.87 m apart, was 7.57 m, which keeps the published 8.47 m beam. Boards, rudders and crew
  move out with them.
- Hull-borne draft 0.332 m, was 0.257 m: the narrower hulls sit deeper under the same weight.
- The crew face fore and aft, the two grinders each other: there is no room to crouch across a 0.60 m hull.

## 0.3.0, 2026-12-22

The J/105, ILCA 7 and F50 are unchanged: results made with 0.2.0 still compare.

- New: Boston Whaler 280 Outrage (`outrage280`), a powered boat, for the navigation sim (pelorus) and for sailrl:
  particulars, speed against rpm, handling, weights and balance, and its shape (hull, console, hardtop, seats, outboards,
  a helmsman). The outline is traced from the builder's plan view and the heights are read from the builder's photograph;
  the bottom is a deep V at the published deadrise, and its chine is an estimate.
- `helm.eye_height` of the Whaler is 2.0 m, read from that photograph (an unreleased copy had 2.2, an estimate). Its side
  areas for wind and leeway are now measured on the shape: 11.0 m2 above the water (was a guess of 14), 4.3 below.

## 0.2.0, 2026-12-21

All three boats changed shape. Redo anything made with 0.1.0.

### J/105
- Mast rake 3.4°, was 2.0°: the wrong line of the drawing had been taken for the mast's aft face.
- Bowsprit end 1.15 m above the waterline, was 1.31 m. Its tube leaves the starboard topsides, not the deck.

### ILCA 7
- Rudder and daggerboard have the class chords, and the rudder follows the drawn leading edge.
- Most of the sail's extra width moved from the leech to the luff, as on the class diagram.
- Upwind trim holds the boom level.

### F50
- The wing's flap is in four parts, was three. `trim.flap` takes two angles (foot, tip) or five, one for each control arm.
- Boards and rudders placed by mid-chord and the boards canted; rudders 0.62 m forward of the transom.
- Bowsprit joined to the platform. Hull-borne draft 0.257 m.

### Everything else
- Every source file and number is indexed with its origin, licence and checksum (`docs/PROVENANCE.md`), and the readings
  taken from drawings and photos are kept as scripts (`sources/measurements/`).
- Renders show the sails' seams and battens. Overlays on the class drawings are in `docs/drawings/`.
- Exports carry their version. `onedesign --version` prints it.
- `onedesign.photomatch` and `onedesign.drawings` run without the documents that may not be redistributed.

## 0.1.0, 2026-12-16

First public models of the J/105, ILCA 7 and F50, with rigging, separate crew, photo comparisons, and exports for CFD,
sims and 3D printing.

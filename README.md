# onedesign

One sourced definition of each one-design boat. Every Seatrials project takes its geometry from here:

- CFD (fleet-wind-shadow);
- racing and navigation sims (sailrl);
- wind-tunnel models printed in 3D;
- design challenges.

Every number has a unit, a kind and a source. The kinds are published, class rule, certificate, official offsets, measured on a drawing, or estimate. Every build is checked against the sources it was not tuned to.

**Version 0.5.0** (2026-12-23). The boats still change as better sources turn up, so pin a version and quote it with your results: [Versions](#versions).

| J/105 | ILCA 7 (Laser) | SailGP F50 |
|:---:|:---:|:---:|
| ![J/105 turning, upwind with five crew](docs/gallery/j105_turntable.gif) | ![ILCA 7 turning, upwind, hiking](docs/gallery/ilca7_turntable.gif) | ![F50 turning, foiling upwind](docs/gallery/f50_turntable.gif) |
| 10.5 m keelboat, five crew | 4.2 m singlehander | 15 m foiling catamaran, six crew |
| [rotate the boat in 3D](docs/models/j105_boat.stl) · [its crew](docs/models/j105_crew.stl) | [rotate the boat in 3D](docs/models/ilca7_boat.stl) · [its sailor](docs/models/ilca7_crew.stl) | [rotate the boat in 3D](docs/models/f50_boat.stl) · [its crew](docs/models/f50_crew.stl) |

The **Hobie 16** (`hobie16`), a 5 m beach catamaran with two crew on the trapeze:

| turning, upwind | with its crew lifted off | over the builder's side view |
|:---:|:---:|:---:|
| ![Hobie 16 turning, upwind](docs/gallery/hobie16_turntable.gif) | ![Hobie 16 crew lifted off](docs/gallery/hobie16_parts.png) | ![Hobie 16 over the lines of the builder's drawing](docs/drawings/hobie16_1.png) |
| [rotate the boat in 3D](docs/models/hobie16_boat.stl) · [its crew](docs/models/hobie16_crew.stl) | [still render](docs/gallery/hobie16_sailing.png) | [plan view](docs/drawings/hobie16_2.png) |

- **Sources:** the side view, rig and sails are the builder's own vector drawing; the hulls' breadths and section are a 1971 brochure's.
- **Checked:** nothing is fitted to her draft, which comes to 0.253 m against 0.254 m published. Her hull's edges lie within 8 mm rms of
  those in a photograph.
- **Not settled:** her jib has 4.06 m² against 5.12 m² published, the hull's section is known only amidships, and sail cambers and sheeting
  angles are estimates. See [her notes](src/onedesign/data/hobie16/NOTES.md).

And a powered boat, the **Boston Whaler 280 Outrage** (`outrage280`), an 8.5 m centre console with twin outboards, for the
navigation sim (pelorus) and sailrl's engine-driven test boat. It has speed against rpm and handling as well as a shape.

| Boston Whaler 280 Outrage | with its helmsman lifted out |
|:---:|:---:|
| ![280 Outrage afloat](docs/gallery/outrage280_sailing.png) | ![helmsman lifted out](docs/gallery/outrage280_parts.png) |
| [rotate the boat in 3D](docs/models/outrage280_boat.stl) · [its helmsman](docs/models/outrage280_crew.stl) | the camera of the builder's photograph, solved from 15 deck fittings (2 px rms), gives the sheer, stem and hardtop; the outline is the builder's plan view; the chine is an estimate |

All images are physically based renders (Mitsuba 3) of the exported geometry, not illustrations. The panel seams, battens and draft stripes are drawn on the sails for the renders only: the ILCA's layout is traced from the class diagram, the J/105's judged from a photo, the F50's partly estimated. They are not in the STLs. The 3D links open GitHub's model viewer: drag to rotate, scroll to zoom. The boat and its crew are separate files, as they are in every export.

<details><summary>Still renders</summary>

| J/105 | ILCA 7 | F50 |
|:---:|:---:|:---:|
| ![J/105 upwind with five crew](docs/gallery/j105_sailing.png) | ![ILCA 7 upwind, hiking](docs/gallery/ilca7_sailing.png) | ![F50 foiling upwind](docs/gallery/f50_sailing.png) |

</details>

## Checked against photographs

For each photo, the camera is solved from landmarks picked in it: masthead, stem, transom corners and gooseneck. The camera fit also solves for the boat's heel. In two of the photos, the J/105 and the ILCA from leeward, it also solves for the vang, using the direction of the photo's boom. The model is then rendered from that camera and its outline drawn over the photo (magenta). The fit is the rms distance between the model's landmarks and the photo's.

| | photo · model · overlay | camera fit |
|---|---|---|
| **J/105** reaching under the A2 | ![](docs/renders/j105_spin.jpg) | 6.7 px (1.2 % of width) |
| **ILCA 7** close-hauled, beam on | ![](docs/renders/ilca7_beam.jpg) | 8.4 px (0.7 %) |
| **ILCA 7** close-hauled, from leeward | ![](docs/renders/ilca7_upwind.jpg) | 6.2 px (0.8 %) |
| **F50** GBR, San Francisco 2023 | ![](docs/renders/f50_sf2023.jpg) | 12.8 px (0.5 %) |
| **F50** CAN, Halifax 2024 | ![](docs/renders/f50_halifax.jpg) | 5.9 px (0.4 %) |

Photos, all from Wikimedia Commons:
- J/105: Jeff Johnstone (J/Boats), 1995, copyrighted free use;
- ILCA beam-on: Ahunt, 2020, CC0;
- ILCA from leeward: User:Etnoy, CC BY-SA 3.0;
- F50 San Francisco: Gregory Varnum, 2023, CC BY-SA 4.0;
- F50 Halifax: Jenhallcanada, 2024, CC BY-SA 4.0.

Links are in [docs/renders/photos.yaml](docs/renders/photos.yaml).

The sails are trimmed as in each photo, with sheet, vang, cunningham and outhaul set:
- **Vang:** it bends the mast and twists the head.
- **Cunningham:** it pulls the draft forward and flattens the sail.
- **Vang setting:** in those two photos it is fitted so that the model's boom lies along the photo's. The boom's length is left as a check.

## Checked against drawings

Each model over the drawings of its class. Where a drawing may not be redistributed, the lines traced from it stand in for it. `python -m onedesign.drawings` rebuilds these, and a local page with part-by-part offsets.

| J/105 | ILCA 7 | F50 |
|:---:|:---:|:---:|
| ![J/105 profile over the traced J/Boats drawing](docs/drawings/j105_1.png) | ![ILCA 7 profile over the Commons drawing](docs/drawings/ilca7_1.png) | ![F50 side view over the Commons drawing](docs/drawings/f50_1.png) |
| ![J/105 plan](docs/drawings/j105_2.png) | ![ILCA 7 plan](docs/drawings/ilca7_2.png) | ![F50 wing at the rig's scale](docs/drawings/f50_2.png) |

## Crew are separate objects

Each sailor is a simple articulated body, posed for the job:
- J/105: hiking on the rail, helming, trimming;
- ILCA: hiking from the side deck;
- F50: crouched or grinding in a pod;
- Hobie 16: on the trapeze, or sitting on the side bar.

Each body is watertight and weighs what the class says, at 1000 kg/m³:
- J/105: 500 kg in five;
- ILCA: 80 kg;
- F50: 483 kg in six;
- Hobie 16: 129.3 kg in two, the class minimum.

Each body is also cut clear of the hull, so nothing overlaps.

Crew are never merged into the boat's own files:
- `cfd/crew/<role>.stl`, `crew.stl` and `crew.json`: masses, centres of mass and roles;
- a second print file at the same scale, to glue on or leave off;
- separate nodes in `sim/boat.glb`.

| J/105 | ILCA 7 | F50 |
|:---:|:---:|:---:|
| ![J/105 crew lifted off](docs/gallery/j105_parts.png) | ![ILCA crew lifted off](docs/gallery/ilca7_parts.png) | ![F50 crew lifted off](docs/gallery/f50_parts.png) |

Where the crew sit is measured on photographs, using the camera solved for each photo:
- **J/105 upwind:** the rail crew are bunched 0.4–1.6 m aft of the mast, legs over the side, and the trimmer and helm sit 3.6 and 4.6 m aft of it;
- **J/105 downwind:** the crew are at 2.1–5.5 m from the stern, as in the spinnaker photo;
- **F50:** heads are at 3.9–8.2 m from the transoms and 0.5–0.8 m above the deck, which puts the pod floors about 0.6 m down. They face fore and aft, as the hull is only 0.6 m wide.

How far across the boat each sailor sits, and their poses, are estimates. Each photo can set its own crew in `photos.yaml`.

## What is sourced, and what is not

| | J/105 | ILCA 7 | F50 |
|---|---|---|---|
| hull | J/Boats drawings, sheer set to ORC's measured freeboards; displacement and GM fitted to the ORC certificate | class diagrams and a Wikimedia side view; volume from two published hull studies | photos and published dimensions (no drawings are public) |
| rig and sails | ORC certificate (I, J, P, E, sail areas and girths); mast rake from the drawings; bowsprit height from photos of three boats and a drawing | class rules (luff, leech, foot, widths) | published wing sizes (18, 24, 27.5 m); four flaps from a published paper, their joints from photos; jib measured on photos |
| rigging | estimates (spreaders, wire sizes) | estimates (vang, sheet, traveller) | estimates (forestay to the hounds seen in photos) |
| known gap | waterplane 5.5 % smaller than ORC's: ORC's offsets would settle it | the class sail diagram is not to scale, so how the sail's curve splits between luff and leech is good to a few cm; the cloth comes to 8.2 m² against the 7.06 m² quoted; two photos disagree on how far the mast bends for a given boom angle | most of the boat is estimated; the hull's width (0.6 m, within about 0.1 m) is measured on two photos, and nothing shows it between the transom and the bow third |

The per-class report checks the J/105 on 17 independent checks. It passes 16; the only miss is the waterplane: [docs/j105/REPORT.md](docs/j105/REPORT.md).

A side-by-side comparison of the three classes with every source is in `docs/comparison/index.html`. Open it in a browser.

Every number, with its source, and every source file, with its origin, licence and checksum, is listed in
[docs/PROVENANCE.md](docs/PROVENANCE.md). The points picked on drawings and photographs are kept as scripts in
[sources/measurements](sources/measurements/README.md). `python -m onedesign.provenance` checks that nothing is missing.
Documents that may not be redistributed are listed there but not included.

## Feedback wanted

- Do the boats look right to someone who sails them? Check the hull shape, rig proportions, sail shapes and trim.
- Are the crew positions and poses plausible for each boat and point of sail?
- Which matters more next: J/105 hull offsets from ORC, an F50 photo from directly above or astern, measured mast bend, or real rigging sizes?
- Anything you would need from the exports (CFD, print, sim) that isn't there?

## Use

```bash
python3.12 -m venv .venv && .venv/bin/pip install -e '.[figures,render,test]'
.venv/bin/onedesign list
.venv/bin/onedesign check j105              # the checks table
.venv/bin/onedesign build j105 --scale 50   # exports to out/j105/, figures and docs/j105/REPORT.md
.venv/bin/python -m onedesign.photomatch    # re-solve and re-render the photo comparisons (Mitsuba)
.venv/bin/python -m onedesign.gallery       # the renders above
.venv/bin/python -m onedesign.drawings      # the overlays on the class drawings
.venv/bin/python -m onedesign.compare       # the side-by-side comparison
.venv/bin/python -m pytest -q
```

`onedesign build` and `check` cover the J/105 only so far. The ILCA 7, F50, Hobie 16 and 280 Outrage are built in Python, as below; their STLs are in [docs/models](docs/models).

Some sources may not be redistributed and are not in the repository. Where one is missing, the overlays use the lines traced from it, and a photo comparison that needs it is skipped.

From another project, pin a version and build in code:

```python
# pip install "onedesign @ git+https://github.com/seatrials/onedesign@v0.5.0"
from onedesign.boats import j105, ilca7, f50, outrage280, hobie16
boat = j105.build("upwind")            # or "downwind_a2"; ilca7: "upwind", "downwind"; f50: "foiling_upwind", "foiling_downwind", "hullborne"; outrage280: "underway"; hobie16: "upwind", "downwind"
boat.hull                              # closed trimesh: canoe body, coachroof, keel, bulb, rudder
boat.sails["main"]                     # (n_luff, n_chord, 3) surface points
boat.rigging["forestay"]               # polyline + diameter
boat.crew["helm"].mesh, boat.crew["helm"].mass
boat.points["masthead"]                # named reference points
heeled = boat.heeled(20)               # rotated about the x axis (crew and rigging too)
bare = j105.build("upwind", crew=False)
```

## Versions

- **What changed:** [CHANGELOG.md](CHANGELOG.md), boat by boat.
- **What a number means:** the second number goes up when a boat's shape or data changes, so older results may not compare. The third goes up for documents, pictures and tools only.
- **Get a version:** `git checkout v0.5.0`, or pin it with pip as above. `main` may be ahead of the last version.
- **Which version made a file:** every STL has it in its header (`head -c 80 boat.stl`), as do `physics_*.json` and `boat.glb`. `onedesign --version` gives the installed one.
- **Kept honest by a test:** `tests/test_version.py` fails if a boat's shape changes without a new version.
- **Checked on GitHub:** every pull request, and every push to `main` or of a version tag, runs the tests on Python 3.10 and 3.12, builds each boat from a clean install, and on a tag checks that it names the version ([ci.yml](.github/workflows/ci.yml)).

## What `onedesign build j105` writes, per configuration

- `cfd/`:
  - closed STL solids in metres, one per part, with the sails thickened;
  - the whole boat;
  - the boat above the DWL, for air-only CFD over a flat sea;
  - the hull below it, for hydrodynamics;
  - `rigging.json` and `rigging.stl`, for windage;
  - `crew/`, `crew.stl` and `crew.json`.
- `sim/boat.glb`: named parts, with the sails as open surfaces and rigging and crew as their own nodes.
- `print/`: one watertight STL in millimetres at the chosen scale.
  - Sails and spars are thickened to printable walls.
  - The model is cut at the DWL, to sit on a tunnel floor.
  - The crew are a second STL.
- `physics_<configuration>.json`: hydrostatics, sail areas and centres of effort, reference points, and crew masses and centre of mass.

## Layout

```
src/onedesign/data/<class>/   class.yaml (sourced numbers, configurations, crew), lines.yaml (traced drawings)
sources/<class>/              the sources themselves: PDFs, drawings, transcribed pages, photos
sources/index.yaml            every source file: origin, licence, date, checksum
sources/measurements/         the readings taken from drawings and photos, as scripts
src/onedesign/geometry/       hull lines, foils, sails (with sail controls), rigging, crew, mesh helpers
src/onedesign/boats/          one builder per class (and checks for the J/105)
src/onedesign/hydrostatics.py volumes, waterplanes, wetted area, GM
src/onedesign/render.py       Mitsuba scenes, cameras solved from photo landmarks
src/onedesign/photomatch.py   the photo comparisons (docs/renders/photos.yaml)
src/onedesign/drawings.py     the models over the class drawings (docs/drawings/)
src/onedesign/compare.py      the side-by-side page (docs/comparison/)
src/onedesign/gallery.py      the renders, turntables and STLs above
src/onedesign/sailstructure.py seams, battens and wing joints, for the renders only
src/onedesign/provenance.py   checks that every source and number is accounted for (docs/PROVENANCE.md)
src/onedesign/export.py       the CFD, sim and print files
src/onedesign/frames.py       conversions to fleet-wind-shadow's and sailrl's frames
docs/SCHEMA.md                the data schema and the frame
CHANGELOG.md                  what each version changed
```

Frame (all classes):
- x: metres forward of the aftmost point of the hull;
- y: to port;
- z: up from the design waterline.

Sails are drawn on starboard tack, so leeward is +y and the crew sit at −y.

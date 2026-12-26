# Readings taken from drawings and photographs

Each script holds the points that were picked, and prints the result that went into the model or into a decision about it.
Run them from the repository root with `python sources/measurements/<name>`. Those that read a file that may not be
redistributed (see `../index.yaml`) need your own copy of it.

| script | read from | result | used for |
|---|---|---|---|
| `j105_drawing_rake.py` | J/Boats' larger drawing | rake 3.43 deg, J 4.11 m, headstay pin to stem 12.96 m | confirms `rig.mast_rake` 3.4 |
| `j105_rake_from_stockholm_photo.py` | photo with a known 95 mm lens | 12 to 13 px at any rake from 2.0 to 4.5 deg: a photo cannot settle it | showed the bowsprit's tip about 0.2 m off (since corrected) |
| `ilca7_sail_diagram_rounds.py` | class sail diagrams, pp. 35 and 36 | MKII luff round 0.155 / 0.217 / 0.160 m, leech round 0.081 / 0.136 / 0.141 m | `sails.main_shape` |
| `ilca7_leech_against_photos.py` | two photos | how far the model's leech lies outside the real one | moving the sail's width into the luff |
| `ilca7_mast_bend_from_adler_photo.py` | photo with a known 136 mm lens | bend about 0.75 m (0.67 to 0.90), boom 7.9 deg down | checks the bend curve; see the next row |
| `ilca7_bend_from_laser_1_photo.py` | photo with a known 19 mm lens, cropped | bend 0.82 to 0.95 m, boom 5.4 deg down (weak) | disagrees with the row above: the model's bend is left as it is |
| `j105_bowsprit_from_two_photos.py` | two photos with a known 95 mm lens | tip x 12.32, z 1.04 m, 0.14 m to port; leaves the hull 0.15 m to starboard | `rig.bowsprit_axis` exit; its height is refined in the next row |
| `j105_bowsprit_height.py` | four photos, tip on the centreline, against each boat's stem head | 1.09, 1.21 and about 1.14 m; larger drawing 1.19 m | `rig.bowsprit_axis` tip, 1.15 m |
| `f50_hull_width.py` | two end-on photos of one boat, from either side, with known lenses (and a third for comparison) | hull 0.62 m wide at its bow band (within about 0.1 m), 0.42 m at the transom, with the published beam | `hull.width`, `hull.half_breadth` |
| `f50_wing_joints.py` | two photos of the 24 m wing | joints 6.9, 12.7 and 18.4 m above the foot: four flaps | `wing.flap_segments`, `wing.flap_joints` |
| `f50_rudder_and_draft.py` | San Francisco photo; the model's hydrostatics | rudders 0.60 and 0.61 m; draft 0.332 m | `rudder.x`, `hull.draft_hullborne` |
| `outrage280_from_spec_sheet.py` | the builder's plan view and photograph | outline; sheer 1.03 to 1.17 m, stem, hardtop; eye 2.0 m; fit 2 px rms | `outrage280/lines.yaml` |
| `hobie16_from_drawings.py` | Hobie Cat Europe's vector side view (2015); the 1971 brochure's plan and front view | hull, frame, rig and sails; mast within 1 % of the published length, main 13.70 m² against 13.77, battens within 0.1 m of taped ones | `hobie16/lines.yaml`, `class.yaml` |
| `hobie16_hull_against_1971_photo.py` | the 1971 brochure's cover photograph | the hull's edges, 8 mm rms from the model's; nothing was changed for it | a check only |
| `tracing/ilca7_svg_hull.py`, `ilca7_svg_lines.py` | Commons side view | keel line, sheer, deck, foils | `ilca7/lines.yaml` |
| `tracing/ilca7_deck_plan.py` | class hull diagram, p. 33 | half breadths | `ilca7/lines.yaml` |
| `tracing/photo_to_model.py` | solved cameras | places on deck | crew positions |

The points for the photo comparisons are in `docs/renders/photos.yaml`, and the traced outlines in each boat's `lines.yaml`.

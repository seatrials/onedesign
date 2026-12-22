# F50 research notes (2026-12-16)

## What was looked for

1. SailGP's own specifications: LOA, beam, weight, wing heights and areas, jibs, foils, rudders, crew.
2. The AC50 class rule (the "AC Class Rule", 35th America's Cup, V1.0 2015 to V1.11 2017), which fixed the
   platform the F50 still uses: hull shape (one-design, from IGES files), cross structure, wing geometry, weights.
3. Foil (L, then T) and rudder/elevator dimensions; wing element count and flap layout.
4. Hull drawings, a three-view, offsets; ride heights and speeds.
5. To-scale drawings or beam-on photos to trace.

## What was found

| item | source | what it gives |
|---|---|---|
| SailGP "The F50" page (archived 2021, 2023) | sailgp.com | wing heights 18/24/29 m, J1/J2 jibs per wing, light-air and high-speed boards and rudders, wind ranges, foil description |
| SailGP launch list (2018, via ROCKWOOL and Sailweb) | | LOA 15 m, beam 8.8 m incl. foils, crew 5, crew weight 438 kg, 53 kn |
| Rolex F50 page (archived) | rolex.com | 2,400 kg |
| SailGP 2021 wing article | sailgp.com | light-air foils "have a 2.9m wing" |
| SailGP 2025 T-foils release | sailgp.com | T-foils replace L-foils from January 2025; titanium and carbon; no dimensions |
| ROCKWOOL articles (Denmark team) | rockwool.com (archived) | ride height 1.1-1.24 m; at 1.25 m, 0.65 m of foil and 0.40 m of rudder immersed; take-off about 30 km/h |
| AC35 Noticeboard rule change log | acracemgt.com (archived) | AC50 sailing weight 2300-2400 kg; LCG 6.1-6.4 m forward of the stern plane; wing rotation point on the cross structure; bowsprit defined |
| Seahorse, March 2017 | | AC50 wing 23.9 m, 106.5 m2, jib 36 m2, wing min 445 kg, wing VCG >= 9.15 m, slot <= 60 mm, three flap elements |
| Wikipedia AC50 / boatnews / Sail-World | | AC50 beam 8.47 (8.48) m, draft 2.40 m, mast 23.60 m, hull weight 2332-2432 kg |
| Commons "F50 Catamaran.png" | commons | the only side-view drawing; traced in lines.yaml |
| Commons photos (Sassnitz 2025 beam-on, SF 2023) | commons | checks: hull depth, board, rudder, wing and jib tack positions, wing heights |

## What could not be obtained (gaps only the user can fill)

- **The AC Class Rule text (any version)**. The AC35 Noticeboard's PDFs were Google Sites attachments; the Internet
  Archive kept the index page but not the files. Copies of V1.8 and V1.9 are on Scribd (login/download wall:
  https://www.scribd.com/document/594371151/AC-Class-Rule-V1-8, https://www.scribd.com/document/594373886/AC-Class-Rule-V1-9).
  If the user has a Scribd account, or a copy from an AC35 team or America's Cup Race Management, the rule would give
  hull centreplane spacing (6.7), the wing planform and layout (App E), the jib track (App D), rudder/board limits and
  the measurement condition, and would replace most estimates here. Its hull and wing IGES files were "only available
  to authorized people".
- The AC50 measurement certificates (front pages posted daily May-June 2017) were not archived.
- **SailGP's F50 class/technical documents** (one-design specification, wing and foil drawings) are not public.
  SailGP's media hub / photoshelter (rights-free images) may hold a clean beam-on or plan photo.
- No F50 or AC50 plan view, sections or offsets: the hull's width (0.60 m) comes from two photos, its plan shape
  and sections are estimates.

## What is still an estimate, and what would replace it

| quantity | value | replace with |
|---|---|---|
| hull.width, half_breadth, sections | 0.60 m (two photos; 0.5 to 0.7 fit), tables | AC Class Rule hull IGES / a plan or stern-on dock photo with a known scale |
| hull.draft_hullborne | 0.332 m | rule MN3 load waterline, or a dock photo |
| platform beams, bowsprit | x 7.6 / 1.5 / 13.6 m | a plan photo (drone shot) |
| wing.step_x, foot height | 7.6 m, 0.5 m | rule App E / wing rotation point drawing |
| wing.area_24 | 106.5 m2 (the AC50's) | SailGP wing area; 18/29 m areas from a plug assumption |
| wing.plug position | 4-10 m above foot | SailGP description of the modular wing |
| jib (24 m) | 29.2 m2 traced; AC50 36 m2 | SailGP J1/J2 dimensions |
| rudder.x | 0.62 m (two photos) | builder drawing or rule |
| rudder.elevator_span | 1.5 m | SailGP |
| board T-foil span | (2.9 m light-air L-foil only) | SailGP / Armstrong Foils |
| trims, heel, pitch in configurations | | telemetry (SailGP publishes race data; the app shows ride height, not trims) |

## The Commons drawing

"F50 Catamaran.png" (2019, user Mozzie) is the only side view. Its hull and rig are not at one scale: scaled by LOA
(24.03 px/m) the wing is 19.5 m from foot to tip; scaled by a 24 m wing the hull is 18.6 m long. The rig is
self-consistent at its own scale (jib 29 m2, wing 112.5 m2 against the AC50's 106.5 m2, and its wing outline agrees
with the photos' element split 0.47-0.48), and the hull at LOA scale agrees with the Sassnitz photo (depth 1.25 vs
1.26 m; board at 7.9 m forward of the transom in both). So lines.yaml calibrates the hull and the rig separately, and
the rig's place on the hull comes from class quantities. The drawing's own description says it shows "the full size
28 m wing"; the Wikipedia caption says 24 m. With the hull scale it would be neither; fleet-wind-shadow read it as the
18 m wing (details.py f50_hull docstring), which the proportions do not support.

## Disagreements with fleet-wind-shadow (windshadow/classes.py F50, solvers/openfoam/details.py f50_hull/f50_foils)

sailrl (sailrl/boats/cfd_geometry.py F50_CFD, sailrl/cinema/f50.py) copies these numbers (seatrials/fleet-wind-shadow@761d3a5).

| fleet-wind-shadow (file: value) | here | basis |
|---|---|---|
| classes.py `ride=1.5 / L_F50` (hull bottoms 1.5 m above water) | 1.10-1.24 m (`flight.ride_height`) | Denmark flight controller, published |
| classes.py `freeboard=1.5 / L_F50`; details.py hulls "1.5 m deep" | 1.25 m midships, 0.96 m at the transom | drawing; photo 1.26 m |
| classes.py `mast_frac=6.0 / L_F50` (wing 6.0 m aft of the bows, x = 9.0 m) | wing leading edge at x 7.6 m (7.4 m aft of the bows) | drawing 7.47 m, photo 7.8 m |
| classes.py `bowsprit=1.5 / L_F50` (jib tack 1.5 m ahead of the bows) | tack about 1.4 m aft of the bows (x 13.6) | Sassnitz photo |
| classes.py `main_foot=5.8, main_head=2.5` ("24 m x mean 4.15 m = 100 m2 (the AC50 wing area)") | root 5.10, tip 2.04 m; 106.5 m2 is the AC50 area | Seahorse; traced planform |
| classes.py jib "about 30 m2", `hoist=0.72` (sailrl: jib luff 18.20 m, 30.48 m2) | luff 12.1 m, head 11.0 m above the wing foot, 29.2 m2 (AC50 36 m2) | drawing; photos give the head 7.5-8.4 m above the wing foot |
| classes.py `hull_spacing=7.6` (AC50 beam less one 0.9 m hull) | 7.87 m (8.47 less one 0.60 m hull) | the hull's width, from two photos |
| classes.py `beam=0.90 / L_F50` (hull width) | 0.60 m | two photos, one from each side (`sources/measurements/f50_hull_width.py`) |
| classes.py `beams=((0.38, 0.6), (0.80, 0.5))` (front beam 5.7 m aft of the bows, aft beam 12.0 m aft) | front beam x 7.6 (7.4 m aft of the bows), aft beam x 1.5 (13.5 m aft) | estimates tied to the wing step |
| details.py f50_foils `x = 15.0 * 0.38` (boards 5.7 m aft of the bows) | 7.1 m aft of the bows (x 7.9) | drawing and photo agree |
| details.py f50_foils leeward strut bottom `lo = -2.6` (2.6 m below the sea) | board 1.90 m below the hull bottom, so about 0.7-0.8 m below the sea when foiling | published (0.65 m immersed at 1.25 m) |
| details.py f50_foils foil arm 2.3 m | 2.9 m light-air L-foil wing (2021); T-foils since 2025, span unknown | SailGP |
| details.py rudder at `xr = 15.0 * 0.97` (0.45 m forward of the stern), tip at -2.0 m | 0.62 m forward of the transom (photos); elevator 1.65 m below the hull bottom (0.4 m immersed at 1.25 m) | photo; published |
| details.py docstring: Commons drawing's wing "about 19.6 m above the hull, the 18 m wing" | the drawing's rig is at a different scale; its wing is the 24 m (caption) or 28 m (description) | see above |
| classes.py comment "beam 8.8 m including foils (F50); AC50 beam 8.47 m, wing area 100 m2, mast height 23.6 m" | AC50 wing 106.5 m2 (Seahorse); Wikipedia's infobox gives 100 m2 without a rule citation | Seahorse quotes the rule figures |
| sailrl cinema `crew: 5` | 6 since 2023 (Wikipedia), 5 at launch | |

Things fleet-wind-shadow did not model that the sources add: wing main element / flap split at 0.48 chord with four
flap segments; slot <= 60 mm; modular wing heights; sailing weight 2400 kg and LCG 6.1-6.4 m forward of the transom.

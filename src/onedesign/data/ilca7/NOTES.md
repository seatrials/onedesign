# ILCA 7 research notes (2026-12-16)

Raw sources are in `sources/ilca7/` (index: `sources/ilca7/README.md`).

## What was looked for and found

| looked for | found | where |
|---|---|---|
| Class rules and measurement diagrams | 2024 Handbook (rules and diagrams valid from 2023-08-21) and the 2020 rules filed with World Sailing | `ilca_handbook_2024.pdf`, diagrams rendered to PNG |
| Hull measurement data | Deck fitting diagram (positions as MIN/MAX windows, "only as a guide"); Measurement ByLaw: rocker string 125 mm / 85 mm at 3430 mm, 2 mm tolerance; hull template. **No hull dimensions, offsets or minimum weight in the rules** (hulls are builder-controlled, not measured) | handbook pp. 33, 40-41 |
| Foils | Centreboard chord 341, span 680 + 135 below the keel line, t 33 max, R 60; rudder chord 203, trailing edge 527 max, t 20 max, 78 deg max angle | handbook p. 34 |
| Spars | Bottom section 2865 max, top section 3600 max with a 305 +/- 5 overlap, gooseneck 945 +/- 5 and vang tang 445 min from the heel, boom 2740 max; tube radii from Magnander & Larsson Table 2 | handbook pp. 34-36; `magnander_larsson_2023_jst.pdf` |
| Sail | MKII and MKI maxima (luff, leech, foot, half foot, three widths, battens); MKII agrees with Magnander & Larsson Table 1; area 7.06 m2 published | handbook pp. 12, 35-36 |
| Published figures | LOA 4.23, LWL 3.81, beam 1.37, 58 kg nominal, 158.7 kg flotation (class); builder Ovington 4.2 / 1.39 / 57 kg / mast 6.46; Wikipedia 58.97 kg, draft 0.787 (uncited), LWL 3.96 in its body text | class handbook, web transcripts |
| Hydrostatics | 3D-scanned hull at 150/160/170 kg: volume, mid draft, waterplane, LWL (Chalmers MSc 2014). Form coefficients at the same weights (Day 2017, from Day & Nixon 2014's optically measured hull). Measured rigged weight 79.5 kg and its CG (Day 2017) | `lindstrand_peter_2014_chalmers_msc.pdf`, `day_2017_oe_dinghy_performance.pdf` |
| Side view | Wikimedia "Laser dinghy.svg": vector paths read directly (no pixel tracing needed) | `wikimedia_laser_dinghy.svg` |
| Plan view | Only the class deck fitting diagram, which is not drawn to one scale (see below) | `ilca_rules_diagram_hull_p33.png` |
| Sheet angles | Magnander & Larsson: best downwind boom angle 90 deg in light wind (AWA 150-190), 80 deg dead downwind in strong wind | JST paper |

## Design waterline

DWL = level trim at 160 kg: rigged boat 80 kg (Day measured 79.5 kg without sail; Chalmers uses 80 kg) + an 80 kg
sailor. 80 kg is the nominal sailor of both hull studies, Goodison's 78-83 kg optimum (cited by Day) and inside the
published ideal ranges (Davidson 80-84 kg; Ovington 70-90 kg). This choice puts the DWL exactly where both measured
hulls publish hydrostatics: volume 0.160 m3 (fresh water), draft at mid-Lpp 0.1022 m, waterplane 2.878 m2,
LWL 3.747 m, Cp 0.552, Cm 0.757, LCB 0.532 Lwl aft of the forward perpendicular, transom just touching the water.

## Still estimates, and what would replace them

| quantity | estimate | replace with |
|---|---|---|
| hull offsets / sections (`hull.section_fullness`) | a fullness curve scaled to the displacement | the Chalmers scan (ask the authors or SSPA/RISE), Day & Nixon (2014) RINA IJSCT 156 B1 (paywalled), or a scan of a boat |
| wetted area 2.89 m2 | Delft regression on Day's coefficients | the same papers |
| underwater profile aft | the SVG's bottom is too flat aft (see below) | as above |
| mast step depth 0.36 m | owners' "14 in" reports; the SVG implies 0.39-0.40 | a builder drawing of the mast tube |
| masthead z 6.08 m, gooseneck z 0.87 m | from the step depth | as above |
| daggerboard sweep 17 deg (depth 0.78 m below the keel) | between the not-to-scale diagram (18.4) and the SVG (15.4-19.6) | a builder foil drawing |
| boom diameter 0.050 m | guess | builder spar specification |
| sail camber 10 % at 40 % | guess | Magnander's CAD sail or a sail scan |
| upwind trim 9/19 deg | geometry of the traveller | photos or a coach's figure |
| CG placement in our frame | Day's "12 cm above deck at the forward end of the cockpit" placed on the deck diagram | none needed beyond a better plan view |

## Known problems with the drawings

- **SVG side view.** Isotropic and close to the class on the rig (sail luff, leech and foot within 0.5-2 % of the MKI
  maxima; masthead and gooseneck heights within 0.03-0.04 m of what the rules and the step depth give). But its
  bottom is too flat aft: placed at the measured 0.1022 m draft, its transom would be 0.025 m immersed and its
  waterline 3.92 m long (sources: dry transom, 3.747 m). The waterline just touching its transom gives LWL 3.80 m
  and a draft of only 0.077 m. Its daggerboard is drawn 0.61 m deep against the rule's 0.815 m along the trailing
  edge. Use it for the sheer, stem, deck crown, mast, boom, rudder position; not for the depth of the canoe body.
- **Class deck diagram.** Drawn about 14 % wider than its length scale; lengthwise its fittings lie up to 0.1 m
  off their own printed windows and the cockpit side is drawn 1.17 m against "MIN 965". lines.yaml calibrates the
  two axes separately (LOA lengthwise, beam athwartships); the athwartship scale is confirmed by the traveller eyes.
- **Mast position disagrees between the two drawings:** 1.206 m aft of the bow on the SVG (used; a quarter photo
  agrees it is at least 1.2 m) and 1.047 m on the class deck diagram. A tape measure on a real boat settles it.
- "MIN 965 / MAX 1067" at the transom on the deck diagram is the window for the traveller eyes, not the transom
  width (the transom deck width is about 0.98-1.03 m).
- **Board draft.** Wikipedia's "Draft 0.787 m" is uncited; the rule gives about 0.78 m of board below the hull and
  about 0.88 m total.

## Disagreements with fleet-wind-shadow (and sailrl, which copied it)

| fleet-wind-shadow | value there | here | comment |
|---|---|---|---|
| `windshadow/classes.py` ILCA7 comment, `docs/paper/literature.md` | mast 6.46 m | assembled mast 6.160 m max | 6.46 = 2.865 + 3.600, the 0.305 m overlap not deducted |
| `classes.py` `boom=0.98 / L_ILCA` over `freeboard=0.30`; sailrl `ILCA7_CFD tack_z=1.28` | gooseneck 1.28 m above the water | about 0.87 m (0.585 m above the deck) | rule: gooseneck 945 mm above the mast heel, heel about 0.36 m below the deck. The whole sail sits about 0.4 m too high |
| sailrl `ILCA7_CFD head_z=6.40, mast_top=6.40` | masthead 6.40 m | about 6.08 m | same cause |
| `solvers/openfoam/details.py` `laser_hull` `zk = -0.16` | canoe body 0.16 m deep | 0.1022 m (Chalmers), 0.093 m (Day) | the FWS hull is about 60 % too deep; its run aft rises only to -0.05 m at the transom, which sources say is dry |
| `classes.py` sheets at AWA 35 | boom 15, head 25 deg | 9, 19 deg (estimate) | both estimates; ours from the traveller geometry |
| `classes.py` sheets at AWA 150-175 | 80-88 deg boom | 90 deg (80 in strong wind) | ours measured by Magnander & Larsson; close |
| `classes.py` `rig=5.12, main_foot=2.75, main_head=0.01, roach=0.0` | a triangle with a 90 deg tack | luff 5.120, leech 5.555, foot 2.750: tack angle 84 deg; widths 2.345 / 1.760 / 0.990 at the leech quarter points; foot round about 0.18 m | the FWS clew is 0.26 m too far from the head (leech 5.81 m) and the luff and leech rounds are missing (about 0.2 m and 0.1 m on the class diagram); its 7.04 m2 match of the 7.06 m2 area is a coincidence of the 90 deg tack |
| `classes.py` `mast_frac=1.20/L_ILCA` | mast 1.20 m aft of the bow | 1.206 m (SVG), 1.047 m (class diagram) | agrees with the SVG it came from; the class diagram disagrees (unresolved) |
| `details.py` `laser_hull` transom half-breadth 0.53 (1.06 m); sailrl `transom_width=1.06` | 1.06 m | about 0.98-1.03 m | perhaps the traveller-eye window (max 1.067) read as the transom width |
| `details.py` `laser_hull` gunwale 0.25 / 0.18 / 0.14 m (bow, mid, transom) | | 0.24 / 0.18 / 0.14 m (SVG at the measured draft) | agrees |
| `literature.md` | hull 59 kg | 58 kg nominal (class); 56.7-58.97 elsewhere | minor |
| `classes.py` `mast_frac`, `details.py` daggerboard head at 1.98-2.30 m aft of the bow | | slot 1.82-2.13 m aft of the bow (2.10-2.41 m forward of the transom) on the class diagram | about 0.15 m too far aft |
| sailrl `ILCA7_CFD bow_x=2.20` (CG 52 % LOA aft of the bow) | | rigged boat CG about 2.23 m aft of the bow (Day) | agrees within the plan's accuracy |
| sailrl `mast_radius=0.032` | | bottom 0.03175, top 0.0256 m | top section thinner |

## Gaps only the user can fill

- Paywalled: Day & Nixon (2014) RINA IJSCT (optically measured hull, resistance), Pennanen et al. (2016) Procedia
  Engineering 147 (ScienceDirect returned 403 to the fetcher), Lindstrand Levin & Larsson (2017) Ocean Eng. A library
  login would give the wetted area and possibly body plans.
- The hull offsets themselves: the Chalmers scan, or the builders' (PSA / Ovington) moulds; a measured boat
  (mast position from the bow, mast-tube depth, deck heights, board and rudder outlines) would settle every
  remaining drawing estimate.
- The ILCA's own current rules page (laserinternational.org) was not fetched; the 2024 Handbook mirror was used.

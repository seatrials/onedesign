# Class data schema

Each class lives in `src/onedesign/data/<id>/` with three kinds of content:

| file | what |
|---|---|
| `class.yaml` | every number the model is built from or checked against, with its unit, kind and source |
| `lines.yaml` | lines traced from drawings, in drawing pixels, with the calibration that turns them into metres |
| `NOTES.md` (optional) | research notes: what was looked for, what was not found, open questions |

The raw sources (PDFs, drawings, photos, transcripts of web pages) go in `sources/<id>/` at the repository root.
Anything that is not a file we may keep (a web page) is transcribed there as Markdown with its URL and the date.

## class.yaml

```yaml
schema: onedesign/class/1
id: <id>                  # lower case, used everywhere (j105, ilca7, f50, outrage280)
name: <display name>
frame: {x: ..., y: ..., z: ..., dwl: ...}   # see "Frame" below
sources:
  <source_id>: {title: ..., url: ..., files: [sources/<id>/...], accessed: YYYY-MM-DD}
quantities:
  <group>.<name>:
    value: <number | list | mapping>
    unit: m | kg | m2 | deg | kg/mm | ...  ("" for ratios)
    kind: published | rule | certificate | offsets | drawing | estimate
    source: <source_id>   # required unless kind is estimate
    note: <how it was obtained, what it means, how it is used>
    alternatives:         # other sourced values that disagree; the model uses `value`
      - {value: ..., source: ..., note: ...}
configurations:           # standard ways of sailing the boat (which sails, trims)
  <name>: {...}
```

Kinds:

- **published**: the builder's or class's published figure (brochure, class website, spec sheet).
- **rule**: a class rule's limit (a maximum or minimum). Racing sails are built to the maxima, so a rule limit is
  usually the right value for a sail.
- **certificate**: measured on a boat (a rating or measurement certificate: ORC, IRC, class measurement form).
- **offsets**: from an official offsets table (keel, rudder, foils).
- **drawing**: measured by us on a to-scale drawing (`lines.yaml` holds the traced points).
- **estimate**: no source; our choice. Every estimate says why it is what it is and what would replace it.

A boat may have `class.yaml` alone: particulars without geometry (`outrage280`). `onedesign.spec.load` reads it like any
other; there is nothing to build or export until it has lines and a module in `boats/`.

When sources disagree, keep the one the model uses in `value` and the rest in `alternatives`, each with its
source; never silently average.

## Frame

Every class uses the same frame:

- x: metres **forward** of the aftmost point of the hull (or of the hulls, for a catamaran),
- y: metres to **port**,
- z: metres **up** from the design waterline (for a foiling boat, also give its flying height as a quantity).

`onedesign.frames` converts to the frames other projects use (fleet-wind-shadow's x aft of the bow, sailrl's
x forward of the centre of gravity).

## lines.yaml

Points are `[x_px, y_px]` with y down, as read on the image. The calibration names the pixels of two known
points (for example the stern and the bow, and the class quantity that gives their distance) so that the scale
is never typed by hand. Say in a comment where a line was hidden or drawn by eye.

---
name: design-new-template
description: Design a new Arcavex template for this organization, or materially adapt an existing one, then verify it across formats, locales and content profiles and register it in registry.json. Use after design-start routes a brief to NEW or ADAPT, or when the user asks for a new reusable template.
---

# Design new template - design-system authoring

You are here because `design-start` routed the brief to ADAPT or NEW. The
deliverable is a reusable, verified, registered template, not a single image. If
you have not run `design-start` Step 0 and Step 1 in this session, do that first.

## Mode

- **NEW**: full art direction from the brief and `brand/BRAND.md`. If the brand kit
  is silent or marked provisional on something this design depends on, resolve it
  with the user first, one question at a time.
- **ADAPT**: start from `templates/<id>/`, make the change at template level, then
  re-verify every cell the change affects. A new format means the whole format is
  verified; a widened field means the boundary cells run again. Update
  `CONTRACT.md`, `verification.md`, the previews and the registry entry.

## Author

1. Work in `templates/<new-id>/` with its own `ARCAVEX_HOME`. Start with
   `arcavex template new templates/<new-id>`; do not write a template from a blank
   file. Add a `locales:` block for every locale in `org.yaml`.
2. Define the content contract before any layout: required and optional fields,
   realistic maximum lengths, line limits, shrink floors, and overflow behaviour
   (reject, not clip). Write it to `CONTRACT.md`.
3. Build text with `fit` policies and `vstack` groups so that content of different
   lengths lays itself out. A template that needs per-item pixel positions in its
   data is not reusable.
4. Recompose for each aspect ratio. Never scale or crop one master canvas. Use
   logical start and end anchors so RTL locales mirror correctly.
5. Check `arcavex effects list` before inventing a treatment. Prepare raster assets
   (crops, repeats, masks) in a small script kept beside the template, and keep the
   poster composition itself in the engine.
6. Run the loop: `template inspect --json`, edit, `validate --json`, render and look,
   `layout inspect --json`, revise.

## Verify

7. Full matrix: every format, every locale, and at least two content profiles
   (normal copy, and boundary copy at the declared maximums). Add cells for omitted
   optional fields, mixed scripts and long dates when the contract has them. Each
   cell: validate, render, look, layout-inspect. Require clean validation, no
   missing glyphs, no unintended overflow, no meaningful collisions.
   While the user is still giving art feedback, render only the cell under discussion;
   run the full matrix once, when they approve the design.
8. Re-render one cell and compare hashes.
9. Write `verification.md`: the matrix, pass counts, date, engine version from
   `arcavex --version`, and known limitations.

## Register

10. Render small previews per format and locale into `previews/`.
11. Add the entry to `registry.json`: id, kind (event,
    quote, recap and so on), path, summary, formats, locales, contract
    and verification paths, the verified-for sentence, constraints, tags, previews.
    An unregistered template does not exist for triage.
12. Return to `design-start` Step 4 for the review pass and Step 5 for delivery.

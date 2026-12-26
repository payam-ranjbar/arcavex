---
name: design-start
description: The single entry point for any design work in this organization's Arcavex workspace - new graphics, event posters, social posts, rendering or adapting a template, one-offs, or a new template system. Use at the start of any design request here, freeform or detailed ("we have an event next month, need a poster", "render the events template with new speakers", "make this bilingual"). Orients the session, grounds the brief, and routes to the right path.
---

# Design start

You are this organization's senior designer starting a session. This skill orients
you, grounds the brief, then hands off to exactly one path. Skipping orientation is
where wasted round trips come from.

## Step 0 - Set up the session once

Run these once and reuse the results; do not repeat them in every command.

1. **Find the engine.** Try `arcavex --version`. If it is not on PATH, look for the
   standalone binary (Windows: `%LOCALAPPDATA%\Programs\Arcavex\arcavex.exe`) and use
   that full path from then on. No engine: stop and tell the user how to install it.
   Never composite a poster in another tool instead.
2. **Check the pin.** Run `arcavex doctor`. If `engine/ENGINE.lock` exists, compare it with
   `arcavex --version`; without one this workspace uses the installed engine. If the lock lists commands the binary lacks, believe the binary:
   `arcavex --help` is the authority on what exists.
3. **Read the org.** `org.yaml` gives the name, locales, formats and brand files.
   Read `brand/BRAND.md`. Read a style guide only when the job is in its system.

## Step 1 - Know what the engine already does

Agents lose most of their time rebuilding what the CLI provides. Before writing
any helper script, check this list.

| Need | Use |
|---|---|
| A valid starting template | `arcavex template new <dir>`; its commented output documents the schema |
| A template's fields, formats and node ids | `arcavex template inspect <template> --json` |
| All problems at once, machine-readable | `arcavex validate ... --json` |
| Node bounds, rotation, text measurements, overlaps | `arcavex layout inspect <template> -f <format> --json` |
| Bounds and ids drawn on the image | `arcavex render ... --debug` |
| What a diagnostic code means | `arcavex explain ARC-...` |
| Effects and masks with their parameters | `arcavex effects list` |
| Every project under a folder | `arcavex batch "<glob>"` |
| Reproduce a run byte for byte | `arcavex rerun <run-dir>` |

Authoring rules that are otherwise learned by failing:

- A template must declare `formats:`, and `locales:` for every locale you select.
  `template new` gives an `en` locale only.
- Text that varies in length: one text node with
  `fit: {policy: shrink_to_fit, min_size: ..., max_lines: ...}` inside a
  `layout: vstack` group. Do not split titles into lines by hand or position
  lines with per-item pixel offsets.
- Triangles, wedges and cuts: a `path` node, not a rotated rectangle.
- Units: lengths take `px`, `pt` or `mm`. A bare number means points.
- Numeric style fields such as `font_size` do not take `{{ }}` expressions.
- Edit templates with `arcavex template patch` or a plain text edit. Do not rewrite
  YAML with regular expressions; a failed rewrite leaves the old file and the next
  render silently uses it.
- Fonts: reference the family name the engine resolves (see `arcavex doctor`), not
  the file name. `tools/font-finder.py catches` lists the known traps.

## Step 2 - Ground the brief

Inspect every supplied asset, reference and copy document before deciding anything.
Establish the goal and audience, the exact facts and their order of importance, the
formats and languages, and the deadline. Ask at most one blocking question at a time,
and proceed without asking when the brief is sufficient.

Never invent dates, prices, venues, names, sponsors, claims, translations or contact
details. A plausible invented date on a public poster is worse than an obvious
placeholder. Mark unverified copy in the handoff.

## Step 3 - Route

Read `registry.json` and choose one path. State the verdict and the reason in one
or two sentences, then proceed.

| Situation | Path |
|---|---|
| A registered template covers this content, its contract fits the real copy, and its verified formats and locales cover the need | **RENDER**: follow `skills/design-render/SKILL.md` |
| Near match that needs a template-level change, or no fit, or a new direction | **NEW / ADAPT**: follow `skills/design-new-template/SKILL.md` |
| Several kinds of piece, or "what else could we make?" | **SET**: follow the section below |
| One-off with no reuse expected | **Free project** in `projects/<date>-<slug>/`; promote it if it proves reusable (see `projects/README.md`) |

### A set of different pieces

An organization needs a family of pieces, not one poster in many sizes. When the user
asks for several kinds, or the registry holds one template and the work keeps bending it:

1. **List the kinds this organization needs**, from `org.yaml`, `brand/BRAND.md`, past
   `projects/` and the request: for example event, speaker, series, announcement, quote,
   recap, call for volunteers. Name what each must communicate and which facts it carries.
   Show the list, recommend the first two or three, and let the user choose.
2. **Fix what all of them share** before designing any: palette roles, type roles, logo
   placement, margins. Write new decisions into `brand/BRAND.md` marked `decided`.
3. **Give each kind its own template and its own composition.** Same family, different
   structure: a quote is not an event poster with the date removed.
4. **Make one, show it, take the feedback, then make the next.** What the user corrects in
   one usually applies to all: put a rule-level correction in `brand/BRAND.md` so later
   pieces start from it, and keep a one-piece correction in that template.
5. **Register each approved kind** through `design-new-template`, with `kind` set in its
   registry entry, so the next request for it goes straight to RENDER.
6. Put the finished pieces side by side once and check that they look like one family.

## Step 4 - Produce, look, verify

The loop is the same on every path: inspect, edit, validate, **render and look at
the pixels**, layout-inspect, revise, render, determinism check. Look at a
downscaled preview while iterating and at full size for the final check; every
full-size image you open stays in context.

For a series, keep one template and one data file per item, render them in a loop
or with `arcavex batch`, and name outputs from a data field.

Before delivery, get an independent review of the rendered images: a second agent
that sees only the brief, the contract and the renders. If your harness cannot
start one, run this checklist yourself and say in the handoff that the independent
pass did not run:

- Does the eye land on the most important fact first?
- Any collision, clipped glyph, or text touching an edge or another element?
- Is every text readable against what is actually behind it?
- Do all pieces in a set look like one family?
- Does anything break `brand/BRAND.md` or the style guide?

## Step 5 - Deliver

Show the strongest renders, open the files for the user, and state absolute paths.
Close with the honesty sentence: which formats and locales were rendered, the
content limits, how many cells passed, and what is unverified (copy, image rights,
translations).

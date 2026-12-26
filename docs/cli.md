# CLI reference

Every Arcavex capability is a subcommand of the `arcavex` executable. This page is the
command-by-command reference; the synopses and flags below are taken from the real
`arcavex … --help` output. For the authoring vocabulary the commands operate on (nodes,
constraints, expressions, locales, patches) see [template-schema.md](template-schema.md); for the
diagnostic codes any command can emit see [diagnostics.md](diagnostics.md).

```console
$ arcavex --version
arcavex 0.1.0 (commit 6a1c0f2…, channel source)
```

The identity names the exact build: the package version, the source commit (or `unknown`), and
the build channel — `release` for a tagged engine release, `dev` for any other wheel or frozen
executable, and `source` for an editable install or checkout. Compare it with the skill's header
before following any command instructions.

## Conventions

- **Global flags.** Every command accepts `--json` (machine-readable, versioned output — the human
  table/line is never printed alongside it), `--no-color`, and `--quiet` (suppress the human
  diagnostics/line only). `--json` output always carries a `response_version` integer.
- **Exit codes.** `0` success (warnings included), `1` validation/authoring error, `2` invalid CLI
  usage, `3` missing template/asset/font, `4` resource budget exceeded, `5` internal failure
  (`ARC-INT-999`). Pass `--strict` to `render` or `validate` to promote every warning to an error,
  so the command exits `1` (for `render`, the output file is still written). See
  [diagnostics.md](diagnostics.md#exit-codes).
- **Direct mode vs project mode.** `render`, `validate`, and `preview` take an optional `TEMPLATE`
  argument. With it, they operate on that file (direct mode). Without it, they discover the current
  project by walking upward for a `project.yaml` (project mode); `--project PATH` overrides
  discovery. There is no persistent "open project" state.
- **Format selection on output.** `render -o OUT` picks the exporter from the extension:
  `.png`, `.jpg`/`.jpeg`, `.webp`, or `.pdf`. With no `-o`, a deterministic default name
  `<template-stem>.<format>[.<locale>].png` is written in the current directory and reported first.

## Command index

| Command | One line |
|---|---|
| [`render`](#render) | Render a template (or the project) to an image or PDF. |
| [`validate`](#validate) | Validate without rendering. |
| [`preview`](#preview) | Render to a stable preview path; `--watch` re-renders on save. |
| [`doctor`](#doctor) | Check the environment and report the engine version. |
| [`explain`](#explain) | Explain a diagnostic code and its typical fix. |
| [`status`](#status) | Show the current project's manifest and recorded-run count. |
| [`list-runs`](#list-runs) | List recorded runs, newest first. |
| [`rerun`](#rerun) | Reproduce a recorded run into a new run directory. |
| [`diff`](#diff) | Diff two recorded runs (pixels + provenance). |
| [`batch`](#batch) | Render every matched project in parallel jobs. |
| [`template …`](#template) | Authoring: new/check/inspect/split/patch/publish/detach. |
| [`layout inspect`](#layout-inspect) | Report resolved geometry, anchors, overlaps. |
| [`style …`](#style) | List/inspect installed style packs. |
| [`effects …`](#effects) | List/inspect the registered effects. |
| [`shapes …`](#shapes) | List/inspect the registered shape generators. |
| [`font …`](#font) | List the available font families; install or remove a typeface. |
| [`project …`](#project) | Project lifecycle: new/clone/set-status/upgrade. |
| [`data …`](#data) | Project data authoring: set/import. |
| [`asset …`](#asset) | Asset ingest/annotation. |
| [`mcp …`](#mcp) | MCP authoring server: serve/tools; `install` registers it with an AI host. |
| [`ext …`](#ext) | Trusted local extension lifecycle. |
| [`editor …`](#editor) | Semantic project editing: apply a transaction, undo, redo, history. |
| [`skill install`](#skill) | Install the bundled design and workspace skills into an AI assistant. |
| [`desktop handshake`](#desktop) | What Arcavex Desktop checks before it trusts an engine. |

---

## render

Render a template to an image or PDF, or (no template) the current project's runs.

```
arcavex render [TEMPLATE] [OPTIONS]
```

| Flag | Meaning |
|---|---|
| `-d, --data PATH` | Data YAML file. |
| `-f, --format TEXT` | Format name (required if the template declares more than one). |
| `-l, --locale TEXT` | Apply a declared locale (direction, digits, fonts, data overlay, patch). |
| `--style TEXT` | Style pack (`name@version` or `./file.yaml`); overrides the template's `style:`. |
| `-o, --output PATH` | Output path; the extension selects the format. |
| `--project PATH` | Project directory (project mode); overrides discovery. |
| `--record` | Write a recorded-run manifest (direct mode; always on in project mode). |
| `--dpi INTEGER` | Override render DPI (highest-precedence layer, §6.3). |
| `--quality 1..100` | Lossy encoder quality (JPEG, lossy WebP; default 90). Ignored for PNG/PDF. |
| `--lossless` | Encode WebP losslessly (ignored for other formats). |
| `--strict` | Treat warnings as errors (exit non-zero); the output file is still written. |
| `--debug` | Overlay node bounds, ids, baselines, and the safe-area margin. |

```console
$ arcavex render examples/hello-poster/template.yaml \
    --data examples/hello-poster/data.yaml --format square -o hello.png
Rendered hello.png
```

With no `-o`, the default name is reported before rendering (on failure too):

```console
$ arcavex render examples/hello-poster/template.yaml \
    --data examples/hello-poster/data.yaml --format square
inferred: output=hello-poster.square.png
Rendered hello-poster.square.png
```

## validate

Validate a template, or (with no template) the current project, without rendering.

```
arcavex validate [TEMPLATE] [OPTIONS]
```

Accepts `-d/--data`, `-f/--format`, `-l/--locale`, `--style`, `--project`, `--strict`. Exit `0` on
success (including warnings), `1` on a validation error or on a warning promoted by `--strict`.

## preview

Preview a template to a stable path (with `--watch`, keep re-rendering), or the project.

```
arcavex preview [TEMPLATE] [OPTIONS]
```

Adds `--watch` (re-render on every dependent-file save) and `--debug` to the render/validate flag
set. Writes to a stable preview path under `$ARCAVEX_HOME/cache/preview` so an external viewer can
watch one file. The path is keyed on the template plus every input that changes the pixels
(`--data`, `--locale`, `--dpi`, `--style`): the same command always lands on the same file, and two
variants previewed side by side get two files rather than taking turns overwriting one. The path is
printed first, whole, on its own line; the compile and render timings follow.

## doctor

Check the environment (Python, Skia, ICU, fonts, exporters, cache, temp dir, paths, config) and
report the engine version.

```console
$ arcavex doctor
Arcavex engine 0.1.0
┌───────────┬────────┬────────────────────────────────────────────────────────┐
│ check     │ status │ detail                                                 │
├───────────┼────────┼────────────────────────────────────────────────────────┤
│ python    │ ok     │ Python 3.12.13                                         │
│ skia      │ ok     │ skia-python 144.0.post2                                │
│ icu       │ ok     │ ICU available (skia.Unicode built)                     │
│ fonts     │ ok     │ 4 bundled families: Estedad, Inter, Lalezar, Vazirmatn │
│ exporters │ ok     │ png, jpeg, webp, pdf all available                     │
│ cache     │ ok     │ derived cache=…\.arcavex\cache\derived;                │
│           │        │ budget=256000000 bytes (disposable)                    │
│ temp_dir  │ ok     │ Writable temp dir: …\AppData\Local\Temp                │
│ paths     │ ok     │ home=…\.arcavex [default (~/.arcavex)];                 │
│           │        │ preview cache=…\.arcavex\cache\preview                  │
│ config    │ ok     │ config.toml absent (…\.arcavex\config.toml);           │
│           │        │ default dpi=per-format [default]                       │
└───────────┴────────┴────────────────────────────────────────────────────────┘
```

`doctor --json` emits the same report as versioned JSON, with top-level `build_commit` and
`build_channel` fields alongside `engine_version`. See [install.md](install.md#doctor) for
what each row proves and the ICU remediation path.

## explain

Explain a diagnostic code: what it means and the typical fix.

```console
$ arcavex explain ARC-TPL-014
ARC-TPL-014 — Required or referenced variable is missing
A variable is required but not provided, or an expression references a variable
that is neither declared nor supplied.
fix: Add the value to your data file, give the variable a default, or guard the
reference with '| default(...)'.
```

An unknown code exits `1`. The full catalog is [diagnostics.md](diagnostics.md).

## status

Show the current project's manifest and recorded-run count. Accepts `--project`.

## list-runs

List recorded runs (the project's, or with `--path` a direct-mode `outputs/` directory),
newest first. With no project and no `--path`, falls back to `./outputs`.

## rerun

```
arcavex rerun RUN_DIR
```

Reproduce a recorded run into a new run directory. On the same engine version and platform the
output is byte-identical; if a recorded input drifted on disk, `rerun` renders from the current
inputs and names the drift (`ARC-RUN-002`) rather than silently differing.

## diff

```
arcavex diff RUN_A RUN_B
```

Per-output pixel/perceptual diff plus separate template/data/asset/font/engine/option/override
change attribution.

## batch

```
arcavex batch PATTERNS... [-j/--jobs N] [--dpi N]
```

Render every project matched by the glob(s) across `N` parallel jobs; the output is byte-identical
to a serial run.

---

## template

Template authoring commands.

| Subcommand | Purpose |
|---|---|
| `new DIR [--format P …]` | Scaffold a minimal renderable template (`template.yaml` + `data.yaml` + README). `--format` (repeatable) picks the canvases from the preset table: `square`, `story`, `portrait`, `landscape` (px at 96 dpi) and `a4`, `a3`, `a2`, `letter`, `tabloid` (mm at 300 dpi, 3 mm bleed); the default is square + story. An unknown preset is `ARC-TPL-072`. |
| `check PATH [-f -l --style]` | Validate a template without data (schema + structure + `preview_data`). |
| `inspect PATH [--json] [--resolved -f -l]` | Report the authored contract; `--resolved` shows the resolved direction/digits and each applied patch with its originating layer. |
| `split PATH` | Convert a one-file template into a split directory, losslessly. |
| `patch PATH …` | Apply path-addressed `set`/`remove`/`insert_before`/`insert_after` ops to a template on disk (comment-preserving). The AI-mutation contract, also on the CLI. `[--format F] [--locale L] [--unset]` scope the op to a format/locale patch list. |
| `publish DIR --name N --version V [--no-default]` | Publish a template into the library as an immutable `N@V`. |
| `detach [--project P]` | Copy the project's library template into the project (disables version upgrades). |

```console
$ arcavex template new ./mytpl
Created ./mytpl (formats: square, story; render with --format square)
$ arcavex template new ./poster --format a3 --format square
Created ./poster (formats: a3, square; render with --format a3)
```

```console
$ arcavex template inspect examples/hello-poster/template.yaml
variables (2):
  title: string (required) Main headline
  subtitle: string (optional) Supporting line under the title
formats: square, story
nodes:
  root: group
  background: shape
  accent: shape
  title: text
  subtitle: text
functions:
  contrast_color(color: string) -> string
  …
```

`template patch` takes one of `--set P --value V`, `--remove P`, `--insert-before P --node J`,
`--insert-after P --node J`, or `--ops-file F`, with an optional `--base-sha256 H` guard that
refuses the write if the file changed on disk since it was read (`ARC-TPL-110`). Paths address a
node (`nodes.<id>[.<field>…]`) or, at this top level only, a template section: `formats.<name>`,
`variables.<name>`, `preview_data.<key>`, `locales.<name>` (each with an optional field path) and
`style` — see [Patches](template-schema.md#patches). The patched template is compiled for every
declared format before the change is kept; an op that introduces an error is rolled back and
refused with the located diagnostic.

```console
$ arcavex template patch ./mytpl --set formats.a3 \
    --value '{"canvas": {"width": "297mm", "height": "420mm", "dpi": 300, "bleed": "3mm"}}'
Patched mytpl/template.yaml (1 op(s), sha256 …)
$ arcavex render ./mytpl --format a3 -o poster-a3.pdf
```

`--format F` and/or `--locale L` do not touch the root AST: the op is upserted into the matching
patch list the compiler already applies at render time — `formats.<F>.patch`, `locales.<L>.patch`,
or, with both flags, the narrowest `locales.<L>.formats.<F>.patch`. A second `--set` on the same
path replaces the value rather than appending a duplicate; `--unset --set P` deletes the op
addressing `P`. Locale font overrides use `--locale L --set fonts.<Family> --value <stack>`,
which writes `locales.<L>.fonts.<Family>`. An unknown format/locale is a located `ARC-TPL-092` and
nothing is written. For a split template the write goes to the sidecar that owns the section
(`formats.yaml`/`locales.yaml`), and `--base-sha256`/`sha256` cover that file.

## layout inspect

```
arcavex layout inspect TEMPLATE [-d -f -l] [--text-only] [--overflow-only] [--cross-group] [--json]
```

Report resolved geometry: per-node bounds (pt + px), the anchor derivation for each axis, overflow,
and sibling overlaps — geometry a compile-clean `validate` cannot see.

Every node prints **two** boxes. `bounds` is the layout box the solver resolved. `paint` is that
box grown by the node's rotation and by the bounds expansion its effects declare, so the renderer
can allocate room for a blur or a tear. The two are equal unless the node is rotated or carries an
expanding effect.

```console
$ arcavex layout inspect examples/hello-poster/template.yaml \
    --data examples/hello-poster/data.yaml --format square
canvas 810x810pt (1080x1080px @ 96dpi) format=square locale=-
root group bounds (0.0, 0.0, 810.0, 810.0)pt
  paint (0.0, 0.0, 810.0, 810.0)pt
  v: top = parent.top → 0.0pt
  h: left = parent.left → 0.0pt
  accent shape bounds (105.3, 226.8, 599.4, 356.4)pt
    paint (105.3, 226.8, 599.4, 356.4)pt
    h: center_x = parent.center_x → 405.0pt
  …
coverage: 100% of canvas
```

Nothing is listed under `overlaps`, although `title` and `subtitle` both sit inside `accent`: the
accent panel is a filled shape painted beneath them, which `layout inspect` treats as a plate —
structure, not a collision (the rules are under *Overlap kinds* below). `layout inspect` reports
geometry; where a pair does get reported, deciding whether it is by design is still the author's
call.

### Overlap kinds

Every overlap carries a `kind` naming what actually collided:

| `kind` | Condition | What to do |
|---|---|---|
| `content` | The nodes' collision boxes intersect by more than a graze. | A genuine collision. `rect_pt` is the colliding area itself, so its width or height is the correction to apply. |
| `touch` | The collision boxes intersect, but by no more than 1pt on the short side, or by under 2% of the smaller box's area. | A graze or a corner nick — a nudge at most, usually intended. `rect_pt` is the same content intersection. |
| `halo` | Only the effect-grown `paint` boxes intersect. | Effect spill: one node's shadow, glow or torn-paper amplitude reaches over its neighbour. Usually the intended look. |

A node's collision box is its layout `bounds` (the post-rotation AABB, without effect growth).
For an unrotated text node it is narrowed to the shaped text's width, placed by the paragraph
alignment — the solver already measured that width, so a short centred word does not collide with
whatever sits under the empty ends of its box. The height is not narrowed: nothing measures glyph
ink vertically, so a font's leading still counts (Lalezar's line box is about 1.57× its size), and
two lines set with negative leading are reported as `content` even where their glyphs clear.

Human output lists `content` overlaps first and demotes `touch` and `halo` ones into dimmed
subsections. For a poster whose `strip` casts a drop-shadow across a 10pt gap to `tag`, where
`venue-2` genuinely bites 4pt into `venue-1`, and two swatches graze by 1pt:

```
overlaps: 1 content, 1 touch, 1 effect spill
  venue-1 ∩ venue-2 at (20.0, 236.0, 100.5, 4.0)pt
  touch (≤1pt deep, or under 2% of the smaller box — usually intended):
    nick-1 ∩ nick-2 at (20.0, 339.0, 100.0, 1.0)pt
  effect spill (paint bounds only — usually intended):
    strip ∩ tag at (130.0, 20.0, 50.0, 40.0)pt
```

The venue collision is 100.5pt wide, not the 200pt of the boxes: the rect is the intersection of
the two lines' shaped widths, so it is the real collision, not the boxes'.

`--json` and the `arcavex_layout_inspect` MCP tool carry `kind` on every overlap, so an agent
filters on it directly rather than re-deriving the distinction from geometry:

```console
$ arcavex layout inspect examples/hello-poster/template.yaml --format square --json \
  | jq '[.overlaps[] | select(.kind == "content")]'
```

A rotated node contributes its axis-aligned bounding box, not its rotated outline. Two rotated
nodes that visually clear each other can therefore still report a `content` overlap; the per-node
`paint` box is what makes that arithmetic checkable by hand.

**Containment by structure is not reported.** A node fully inside a sibling that is a group, a
backdrop covering ≥90% of the parent region, a stroke-only frame (its fill absent, `none`,
`transparent` or alpha 0 — the outline is drawn *around* the node), or a filled plate painted
beneath it (a card under its label; paint order is document order broken by `z`) is layering, not
a collision, and the pair is left out. A filled shape painted *over* a sibling it fully covers
hides that sibling and is still reported as `content`; a frame that only partially overlaps a
neighbour runs its outline through it and is reported too. A node's shadow cannot buy it the
backdrop exemption: the 90% threshold is measured on the layout box, not the paint box.
Containment is judged on boxes, so a circle or generator outline that reaches inside its own box
is not modelled — the same limitation as a rotated node's AABB.

### Inspection filters

Three opt-in flags narrow what `layout inspect` reports, on both human and `--json` output:

| Flag | Effect |
|---|---|
| `--text-only` | Keep only text nodes (and the groups needed to reach them), and drop overlaps where neither endpoint is a text node. |
| `--overflow-only` | Keep only nodes whose text overflow outcome is not `none` — `clipped`, `truncated`, `shrunk`, or `overflowing`. |
| `--cross-group` | Add the whole-canvas collision check below, reported separately in `cross_group_overlaps`. |

`--overflow-only` deliberately includes `shrunk`: text that shrank to its floor is a warning sign
even when it fits. Both tree filters keep an ancestor group only when a kept descendant needs it,
so the remaining nodes keep the anchor context that locates them.

**Sibling `overlaps` are enumerated within each group.** Two nodes in different groups are never
compared there, so an empty `overlaps` list means no sibling collisions, not that nothing on the
canvas collides — on the reference poster, 20-22 intersecting cross-group pairs go unreported per
format. Pass `--cross-group` for an opt-in whole-canvas check: it compares every visible leaf pair
with different parents and reports the collisions in a separate `cross_group_overlaps` field (and a
*cross-group overlaps* section in human output), leaving `overlaps` unchanged. A leaf that fully
contains a later leaf and is painted below it is a backdrop — containment plus paint order — so a
full-bleed background is suppressed without the 90% area heuristic. The reasoning and the measured
trade-off are in
[known-limitations.md](known-limitations.md#overlap-reporting-is-per-group).

### Shrink outcomes

A text node's `overflow` line names the fit outcome and, for `shrunk`, the sizes it moved between:

```
name-a text bounds (48.6, 62.0, 712.8, 209.0)pt
  overflow: shrunk 150.0pt → 133.5pt (-11.0%) into 712.8x209.0pt
```

The box extents alone read as a width delta of a point or two — the fit search always lands the
text just inside its box — which said nothing about how much smaller the type became. A shrink is
flagged only when the size moved by at least the larger of 1pt and 2% of the authored size; a
smaller move is a search artefact, and the node reports `kind: none` with `base_size_pt` and
`resolved_size_pt` in `--json` still carrying the exact sizes.

## style

| Subcommand | Purpose |
|---|---|
| `list [--json]` | List installed style packs (palettes, presets, roles). |
| `inspect NAME [--json]` | Show a pack's palettes, fonts, effect presets, and role defaults. |

```console
$ arcavex style list
pop-art@0.1.0 palettes=5 presets=4 roles=3
```

## effects

| Subcommand | Purpose |
|---|---|
| `list [--json]` | List registered effects, their category, and each param's type/default/range. |
| `inspect NAME [--json]` | Show one effect's category and full parameter schema. |

```console
$ arcavex effects list
blur raster
  radius: length (default=4.0) [>=0]
drop-shadow composite
  dx: length (default=6.0)
  dy: length (default=8.0)
  blur: length (default=4.0) [>=0]
  color: colour (default=[0.0, 0.0, 0.0, 0.45])
  …
```

The full effect list and its usage notes are in
[template-schema.md](template-schema.md#effects).

## shapes

| Subcommand | Purpose |
|---|---|
| `list [--json]` | List the registered shape generators (`generator:` on a shape node) and each param's type/default/range. |
| `inspect NAME [--json]` | Show one generator's description and full parameter schema. |

```console
$ arcavex shapes list
starburst A star/burst polygon inscribed in the node bounds.
  points: integer (default=12) [>=3, <=120]
  inner_ratio: number (default=0.5) [>0, <1]
speech_bubble A speech-bubble path: rounded body plus a tail on one side.
  corner: length (default=16.0) [>=0]
  …
qr_code A QR-code path (one filled square per dark module), scaled square within bounds.
  data: string (required)
  quiet_zone: integer (default=2) [>=0, <=8]
```

The same listing is the `arcavex_shape_list` MCP tool, and an `ARC-FX-912` refusal quotes the
offending generator's parameters in its hint. Units and notes are in
[template-schema.md](template-schema.md#shape-generator-parameters).

## font

Font install/inspect commands (spec §4.3). Rendering is confined to the families listed here —
system fonts are **never** consulted, because determinism requires it — so any typeface beyond the
four bundled families must be installed before a template may name it.

| Subcommand | Purpose |
|---|---|
| `list [--json]` | List every resolvable family, its files, and whether it is bundled or installed; names the install directory. |
| `metrics FAMILY SIZE [--sample TEXT] [--weight N] [--italic] [--dpi N] [--json]` | Report line height, cap/x-height, and a sample's advance without rendering. |
| `add PATH [--license PATH]` | Install a `.ttf` into `$ARCAVEX_HOME/fonts` and report the family name templates must use. |
| `remove FAMILY [--json]` | Remove an installed family. A family bundled with the engine is refused (`ARC-RND-032`). |

```console
$ arcavex font list
Estedad bundled (3 file(s))
  Estedad-Black.ttf
  Estedad-Bold.ttf
  Estedad-Regular.ttf
Inter bundled (5 file(s))
  Inter-Black.ttf
  …
Lalezar bundled (1 file(s))
  Lalezar-Regular.ttf
Vazirmatn bundled (5 file(s))
  …
install fonts into: C:\Users\you\.arcavex\fonts
add one with: arcavex font add <path/to/font.ttf>
```

`metrics` measures one family at an authored size without rendering, so a `fit_content` box can be
sized from the engine's own numbers instead of a second metrics library. The line height is exactly
what a one-line text node occupies at that size; `cap height` and `x-height` come from the font's
tables; `advance` is the shaped width of the sample. A size takes a unit (`40pt`, `54px`) or is a
bare number of pixels, exactly like a template's `font_size`, so a value copied from a template
measures what it renders. A `px` size resolves at `--dpi` (default 96), which the report states:

```console
$ arcavex font metrics Inter 40pt
Inter 40pt = 40.000 pt = 53.333 px (dpi 96)
┌─────────────┬────────┐
│ metric      │     pt │
├─────────────┼────────┤
│ ascent      │ 38.750 │
│ descent     │  9.250 │
│ line height │ 48.000 │
│ cap height  │ 29.102 │
│ x-height    │ 21.836 │
└─────────────┴────────┘
advance of 'Hamburgefonstiv': 325.234 pt
```

Use `--sample TEXT` to measure a different string, `--weight N` / `--italic` to choose a face, and
`--json` for the machine-readable report. A family that is not available measures the fallback
family but reports [`ARC-RND-010`](diagnostics/ARC-RND-010.md) and exits 3, so a wrong name is
never mistaken for real metrics.

`add` reports the family name **as the engine resolves it**, read from the file itself. A file stem
and its internal family name routinely differ, and `style.font` must name the *family*, so this is
the name to write — never the filename:

```console
$ arcavex font add ~/Downloads/MyFace.ttf
Installed Lalezar into C:\Users\you\.arcavex\fonts
  use it in a template as: style: {font: Lalezar}
```

A family that ships with the engine cannot be removed — it backs the default font stacks, and the
files would return on the next reinstall:

```console
$ arcavex font remove Inter
ERROR ARC-RND-032 Font family 'Inter' is bundled with the engine and cannot be removed
  hint: Bundled families ship with Arcavex; only families added with 'arcavex font add' can be removed.
```

`--license PATH` copies a licence file alongside the font as `LICENSE-<family>-<name>`, the
convention the bundled OFL licences follow; `remove` deletes it with the family. Naming a family
that is not available is [`ARC-RND-010`](diagnostics/ARC-RND-010.md), whose hint lists the nearest
available families and points at `arcavex font add`.

## project

Project lifecycle commands (spec §5).

| Subcommand | Purpose |
|---|---|
| `new DIR --template REF [--name N] [--style S] [-f F …] [-l L …]` | Scaffold a project pinning a template (`name@version` or a path). |
| `clone DIR [--name N] [--project P]` | Clone a project into a new directory, reset to draft, dropping recorded runs. |
| `set-status STATUS [--project P]` | Set the status (`draft`/`review`/`approved`/`published`). |
| `upgrade --to V [--yes] [--project P]` | Preview a template-version upgrade (structural stale paths + perceptual diff); `--yes` updates the pin. |

## data

Project data authoring commands (spec §3.7).

| Subcommand | Purpose |
|---|---|
| `set KEYPATH VALUE [--project P]` | Set a single value (VALUE parsed as JSON, else a string), then revalidate. |
| `import [FILE] [-l L] [--project P]` | Merge a YAML data document (or stdin) under overlay semantics. |

A key matching no declared variable warns with `ARC-TPL-112`. The report reflects compile-time data
validation, not the layout pass (see [known-limitations.md](known-limitations.md)).

## asset

Asset ingest/annotation commands (spec §4.7).

| Subcommand | Purpose |
|---|---|
| `add SOURCE [--project P]` | Ingest an image into the content-addressed store and report its reference. |
| `annotate SHA256 [--set k=v … \| --annotations J]` | Write sidecar annotations (facing/focal_point/tags). |

## mcp

MCP authoring server (spec §6.2).

| Subcommand | Purpose |
|---|---|
| `serve` | Start the stdio MCP authoring server (blocks until the client disconnects). |
| `tools [--json]` | Print the tool catalog (names, descriptions, input/output schemas). |
| `install [--target T …] [--list] [--print] [--force] [--command PATH]` | Register the server with every AI host present on this machine, or the named ones: `claude-code`, `claude-desktop`, `codex` (`desktop` and `chatgpt` are aliases). `--list` shows each host's state without writing; `--print` shows the snippet to paste by hand; `--force` replaces an existing `arcavex` entry; `--command` registers another executable. |

Tool arguments are checked before dispatch. An unknown key, a missing required key, or a value of
the wrong type is refused with the same coded envelope every other refusal uses — `ok: false` and a
`diagnostics` list carrying `ARC-MCP-010` (unknown argument), `ARC-MCP-011` (missing argument), or
`ARC-MCP-012` (invalid value), each with a hint naming the tool's accepted arguments — never a
silent pass and never raw validator text. Every parameter in the catalog's `inputSchema` carries a
description (units, accepted values, what a path is relative to), and every schema sets
`additionalProperties: false` so a well-behaved client refuses an unknown key locally.
`arcavex_project_render` takes `dpi` as one integer or as a `{"<format>": dpi}` table; the CLI's
`--dpi` remains a single integer.

Every MCP tool is a thin wrapper over one facade method and returns the same versioned pydantic
result as the CLI's `--json`. See [architecture.md](architecture.md#mcp-parity) and the
[MCP section of the README](../README.md#mcp-authoring-surface-62).

### Connecting a host

`mcp install` registers the server with the assistants on this machine, so nobody has to find a
config file and type an absolute path into it. It knows three hosts. Claude Code is registered
through `claude mcp add` at user scope — the scope that works in every project without an approval
prompt — and its own file is never edited. Claude Desktop has no CLI, so its
`claude_desktop_config.json` is edited in place: every other key is kept, the file's indentation
too, the write is atomic, and the previous content stays beside it as `.bak`. Codex goes through
`codex mcp add` when the CLI is on PATH and otherwise gets a `[mcp_servers.arcavex]` table in
`~/.codex/config.toml`, appended (or, with `--force`, swapped) by text so nothing else in the file
is reformatted. A host that is not installed is skipped with a notice; with no `--target`, `ok`
means every host that is here has been registered.

```console
$ arcavex mcp install --list
target          location                                                        state
Claude Code     claude mcp (user scope)                                         registered
Claude Desktop  C:\Users\you\AppData\Roaming\Claude\claude_desktop_config.json  not registered
Codex CLI       C:\Users\you\.codex\config.toml                                host not found
command: C:\Users\you\arcavex\.venv\Scripts\arcavex.exe mcp serve
```

The command registered is the engine that ran `mcp install`: the frozen executable, or the
`arcavex` console script beside the running interpreter, or `python -m arcavex` — always as
absolute paths, and always printed so you can see exactly what a host will run. `--command PATH`
registers that executable instead (as `PATH mcp serve`).

`--print` writes nothing and prints, per host, exactly what a person would paste to do it by hand.
The same snippet is in the hint when a host named with `--target` is not installed
(`ARC-MCP-002`).

```console
$ arcavex mcp install --print
Claude Code  claude mcp (user scope)
Registered for every project; 'claude mcp list' shows it under user scope.
claude mcp add -s user arcavex -- C:\Users\you\arcavex\.venv\Scripts\arcavex.exe mcp serve

Claude Desktop  C:\Users\you\AppData\Roaming\Claude\claude_desktop_config.json
Quit and reopen Claude Desktop after registering; it reads the file at start.
{
  "mcpServers": {
    "arcavex": {
      "command": "C:\\Users\\you\\arcavex\\.venv\\Scripts\\arcavex.exe",
      "args": [
        "mcp",
        "serve"
      ]
    }
  }
}

Codex CLI  C:\Users\you\.codex\config.toml
The ChatGPT desktop app cannot run a local MCP server; Codex is the OpenAI host that can.
[mcp_servers.arcavex]
command = "C:\\Users\\you\\arcavex\\.venv\\Scripts\\arcavex.exe"
args = ["mcp", "serve"]

command: C:\Users\you\arcavex\.venv\Scripts\arcavex.exe mcp serve
```

An existing `arcavex` entry is refused with `ARC-MCP-003`; `--force` replaces it. Each host reads
its configuration when it starts: open a new Claude Code session, quit and reopen Claude Desktop,
start a new Codex session. The plain-language walkthrough for someone setting up an assistant is
[connect-your-assistant.md](connect-your-assistant.md).

## editor

Semantic project editing: the same transactions Arcavex Desktop submits, from the command line.
A transaction names the project revision it was composed against and is applied atomically; a
conflict or a refused command writes nothing and reports why. The model, the command kinds, and
every refusal are in [desktop/editor.md](desktop/editor.md).

| Subcommand | Purpose |
|---|---|
| `apply FILE [--project P]` | Execute one semantic transaction (JSON); a refusal reports conflicts or diagnostics. |
| `undo [--project P]` | Restore the project state before its newest applied history entry. |
| `redo [--project P]` | Re-apply the oldest undone history entry. |
| `history [--project P]` | Show the undo/redo timeline and whether an external edit branched it. |

## skill

Install the bundled skills: `arcavex-workspace`, which creates and finds the folder each
organization or project works in, and the design skill — the document that teaches an AI assistant this engine's
authoring loop, art direction, multi-format and locale work, and verification — into the
assistant's own skill directory.

| Subcommand | Purpose |
|---|---|
| `install [--target T …] [--path DIR] [--project] [--force] [--list]` | Copy the skill to every known harness, or the named ones (`claude-code`, `agents`; `codex` and `chatgpt` alias `agents`), or an explicit `--path`. `--project` installs into the current directory so the skill travels with a repository. `--list` shows every destination without writing. |

```console
$ arcavex skill install --list
target                           path                                              state
Claude Code                      C:\Users\you\.claude\skills\arcavex-design-studio  not installed
Codex / ChatGPT (Agent Skills    C:\Users\you\.agents\skills\arcavex-design-studio  not installed
standard)
```

A host reads its skills when it starts, so restart the assistant (or open a new session) after
installing. The same document is also served by the MCP server as the resource
`skill://arcavex-design-studio/SKILL.md`, for clients that connect over MCP rather than a shell.

## desktop

Commands Arcavex Desktop uses to check the engine it launches; not part of the authoring loop.

| Subcommand | Purpose |
|---|---|
| `handshake [--json]` | Report engine identity, compatibility versions, paths, capabilities, and health. |

## ext

Trusted local extension commands (spec §7). Full walkthrough in
[extension-guide.md](extension-guide.md).

| Subcommand | Purpose |
|---|---|
| `scaffold KIND DIR` | Scaffold a new, immediately-valid extension of the given kind. |
| `validate DIR` | Validate manifest, compatibility, imports, determinism, and schemas. |
| `test DIR` | Run the extension's golden fixtures in a crash-contained subprocess. |
| `add DIR` | Validate and add a local extension to the Arcavex home, recorded disabled. |
| `enable NAME` | Enable an added extension (its components register on the next run). |
| `disable NAME` | Disable an added extension (deregistered on the next run). |
| `remove NAME [--force]` | Remove an added extension: its stored copy and its state entry. An enabled one is refused (`ARC-EXT-041`) unless `--force`; disable it first. |
| `list` | List every added extension, its enabled state, and its components. |

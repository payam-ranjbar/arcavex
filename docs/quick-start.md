# Quick start

Ten minutes from a first render to exports, a locale, and provenance. Every command below is a real
Arcavex command run against the shipped examples; the output shown is what it actually prints. If
`arcavex` is not on your path yet, see [install.md](install.md); from a source checkout the binary is
`.venv/Scripts/arcavex.exe` (Windows) or `.venv/bin/arcavex` (POSIX).

Confirm the engine is healthy first:

```console
$ arcavex doctor
Arcavex engine 0.1.0
… every row: ok
```

## 1. Render the hello poster

```console
$ arcavex render examples/hello-poster/template.yaml \
    --data examples/hello-poster/data.yaml --format square -o hello.png
Rendered hello.png
```

The `-o` extension chooses the exporter. With no `-o`, Arcavex writes a deterministic default name
and reports it first (on failure too, so you always learn what would have been written):

```console
$ arcavex render examples/hello-poster/template.yaml \
    --data examples/hello-poster/data.yaml --format square
inferred: output=hello-poster.square.png
Rendered hello-poster.square.png
```

## 2. Change the data

Content is separate from the template — edit data, not the node tree. Copy the data file, change the
headline, and re-render:

```console
$ cp examples/hello-poster/data.yaml mydata.yaml
# edit mydata.yaml:  title: "My Event"
$ arcavex render examples/hello-poster/template.yaml \
    --data mydata.yaml --format square -o mine.png
Rendered mine.png
```

To see the contract a template expects before you edit — its variables, formats, node ids, and
functions — ask it:

```console
$ arcavex template inspect examples/hello-poster/template.yaml
variables (2):
  title: string (required) Main headline
  subtitle: string (optional) Supporting line under the title
formats: square, story
nodes:
  root: group
  …
```

## 3. Render a different format

The hello poster declares two canvases. Switch with `--format`:

```console
$ arcavex render examples/hello-poster/template.yaml \
    --data examples/hello-poster/data.yaml --format story -o hello-story.png
Rendered hello-story.png
```

## 4. Apply a locale

The bilingual Future Archive example declares `en` and `fa`, and ships a data file for each. Its
photo treatment is an effect that ships *with the example* rather than with the engine, so add and
enable that extension once before rendering it (without this the render refuses with
`ARC-FX-910`):

```console
$ arcavex ext add examples/future-archive-poster/extensions/archive-print
Added archive-print (enable it next)
$ arcavex ext enable archive-print
Enabled archive-print (active on the next run)
```

Requesting `--locale fa` with the Farsi data applies the locale's direction (RTL), digit policy
(Persian digits), font stack, and its layout patch:

```console
$ arcavex render examples/future-archive-poster/template.yaml \
    --data examples/future-archive-poster/data/fa.yaml --format square --locale fa -o fa-square.png
WARNING ARC-LAY-058 Text node 'title-primary' in format 'square' was shrunk by 'shrink_to_fit' …
Rendered fa-square.png
```

The `ARC-LAY-058` warnings name every headline and label that had to be set smaller than the template
declares to fit its box. This template allows that by design; `--strict` turns it into a failure.

A locale is rules, not translation. Render the *English* data under `--locale fa` and the engine
warns that none of the copy is in the locale's script — the words stay English, set right-to-left
with Persian digits — rather than pretending that was a Farsi poster:

```console
$ arcavex render examples/future-archive-poster/template.yaml \
    --data examples/future-archive-poster/data/en.yaml --format square --locale fa -o odd.png
WARNING ARC-TPL-102 Locale 'fa' was applied but none of the copy is in its script …
Rendered odd.png
```

Requesting a locale the template does not declare is a located error, never a silent ignore:

```console
$ arcavex render examples/hello-poster/template.yaml … --locale zz …
ERROR ARC-TPL-100 Template does not declare locale 'zz'
  hint: Declare it under 'locales:', or use one of: (none).
```

## 5. Export to every format

The exporter is chosen by the output extension — `.png`, `.jpg`/`.jpeg`, `.webp`, `.pdf`. `--quality`
sets lossy quality (JPEG, lossy WebP; default 90); `--lossless` selects lossless WebP; PDF is
raster-embedded RGB at the target DPI with correct physical page size and trim/bleed boxes.

```console
$ arcavex render examples/hello-poster/template.yaml -d examples/hello-poster/data.yaml \
    -f square -o out.jpg --quality 85
Rendered out.jpg

$ arcavex render examples/hello-poster/template.yaml -d examples/hello-poster/data.yaml \
    -f square -o out.webp --lossless
Rendered out.webp

$ arcavex render examples/future-archive-poster/template.yaml -d examples/future-archive-poster/data/fa.yaml \
    -f portrait --locale fa -o poster.pdf
WARNING ARC-LAY-058 Text node 'title-primary' in format 'portrait' was shrunk by 'shrink_to_fit' …
Rendered poster.pdf
```

Every format is deterministic: identical inputs produce byte-identical files, with no embedded
timestamps or run ids.

## 6. Watch it change

`preview` renders to a stable path under the Arcavex home instead of a file you name, and with
`--watch` it keeps re-rendering there on every save of the template or its data. Open the printed
path in a viewer that reloads when a file changes (most image viewers and browsers do), then edit:
the picture follows about a second after each save. This is the loop to use while someone else, or
an AI assistant, is editing the files.

```console
$ arcavex preview examples/hello-poster/template.yaml --data mydata.yaml --format square --watch
```

The command runs until you stop it (Ctrl-C). Without `--watch` it renders once and prints the same
stable path; `--json` carries it as `output_path`.

## 7. Use a font that is not bundled

Four families ship with the engine, and they are the only fonts a template may name until you
install more — system fonts are never used, because determinism requires it. `font list` shows
what is available and where new fonts go:

```console
$ arcavex font list
Estedad bundled (3 file(s))
  …
Inter bundled (5 file(s))
  …
install fonts into: C:\Users\you\.arcavex\fonts
add one with: arcavex font add <path/to/font.ttf>
```

Installing one reports the family name to write in `style.font` — read from the file itself,
because the filename and the internal family name are often different:

```console
$ arcavex font add ~/Downloads/Lateef-Regular.ttf --license ~/Downloads/OFL.txt
Installed Lateef into C:\Users\you\.arcavex\fonts
  use it in a template as: style: {font: Lateef}
```

That family now resolves in any template (`style: {font: Lateef}`). Naming one that is not
installed is `ARC-RND-010`, and the hint lists the nearest available families:

```console
$ arcavex render mytpl.yaml -f square -o out.png
ERROR ARC-RND-010 Node 'title' requests font family 'Intr', which is not in the
bundled font database (mytpl.yaml, line 11, at root.children[0].style.font)
  hint: Closest installed families: Inter. Available families: Estedad, Inter,
Lalezar, Vazirmatn. Install another with 'arcavex font add <path/to/font.ttf>'.
```

`arcavex font remove FAMILY` removes one you installed; a bundled family is refused.

## 8. Ask where a value came from, and what an error means

`template inspect --resolved` reports the resolved direction/digits and each applied patch with its
originating layer — the answer to "why is this value what it is?":

```console
$ arcavex template inspect examples/future-archive-poster/template.yaml \
    --resolved --format portrait --locale fa
resolved format=portrait locale=fa direction=rtl digits=fa style=future-archive@0.1.0
  nodes.photo-field.constraints.size.w = 540px <- format:portrait (set)
  nodes.main-photo.constraints.size.w = 540px <- format:portrait (set)
  nodes.title-primary.style.font_size = 126px <- format:portrait (set)
  …
```

Any diagnostic code the engine emits can be explained on the spot:

```console
$ arcavex explain ARC-TPL-014
ARC-TPL-014 — Required or referenced variable is missing
A variable is required but not provided, or an expression references a variable
that is neither declared nor supplied.
fix: Add the value to your data file, give the variable a default, or guard the
reference with '| default(...)'.
```

## Where to go next

- **Author your own template** → [tutorials/building-a-template.md](tutorials/building-a-template.md)
  (start from `arcavex template new`).
- **Go bilingual** → the `examples/future-archive-poster/` system, which renders four ratios in
  two writing directions from one node tree, as a worked example.
- **The full authoring vocabulary** → [template-schema.md](template-schema.md).
- **Every command and flag** → [cli.md](cli.md).
- **The flagship example** → the [reference poster](../examples/future-archive-poster/README.md),
  four formats × two locales from one node tree.

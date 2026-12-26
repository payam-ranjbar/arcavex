# {{ORG_NAME}} Graphics

Agent-driven design workspace for {{ORG_NAME}}, built on the Arcavex rendering engine.
Created {{DATE}} by the `arcavex-workspace` skill.

## How it works

```
freeform brief ("we have a workshop next month, need graphics")
        |
        v
  design-start   (orient the session, ground the brief, read the map)
        |  triages against registry.json
        |-- RENDER -> design-render         (fill the contract, render, verify)
        |-- ADAPT / NEW -> design-new-template  (author or patch a template, verify, register)
        `-- one-off -> free project in projects/ (promote it if it proves reusable)
        |
        v
  review pass (an independent look at the rendered pixels)
        |
        v
  delivery + the honesty sentence (formats, locales, limits, cells passed)
```

Open an agent session in this directory and describe what you need. `AGENTS.md`
sends every harness to `skills/design-start/SKILL.md` first.

## Layout

| Path | Purpose |
|---|---|
| `org.yaml` | Organization facts the skills read: name, locales, formats, brand files |
| `brand/BRAND.md` | Identity kit: logo, palette, type, voice, non-negotiables, each with its source |
| `registry.json` | Template catalog and triage index, with verified-for metadata |
| `templates/<id>/` | Reusable Arcavex templates with `CONTRACT.md` and `verification.md` |
| `assets/` | Shared library: logos, images, motifs, fonts. Copied per project, never mutated |
| `projects/<date>-<slug>/` | Production jobs with a task-local `ARCAVEX_HOME` |
| `engine/` | `ENGINE.lock` and, when pinned, the engine source |
| `tools/` | `font-finder.py` |
| `skills/` | The three workflow skills (source of truth; harness folders hold copies) |
| `SETUP.md`, `setup/` | The setup tracker and the visual-round pages from onboarding |

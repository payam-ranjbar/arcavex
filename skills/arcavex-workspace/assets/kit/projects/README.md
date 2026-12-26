# Projects

One directory per production job (event, campaign, one-off graphic). **A project is the
primary artifact** — it may render from a registered template, or be created free-form by
the agent when no template fits and reuse isn't expected. Any project that proves reusable
can later be **promoted to a template** (see below).

```
projects/<YYYY-MM-DD>-<slug>/
  brief.md               # grounded brief: goal, audience, facts, formats, languages
  data/                  # the real copy for this job
  assets/                # COPIES of needed shared assets (+ project-only assets), provenance.yaml
  outputs/               # final renders
  .arcavex-home/         # task-local ARCAVEX_HOME (fonts, extension state)
```

## Asset flow

Shared library (`assets/`) → **copied** into the project's `assets/` → ingested
(`arcavex_asset_add` for images; fonts into project-local `ARCAVEX_HOME/fonts/`).
Projects never reference, move, or mutate shared files. Record what was copied and from
where in the project's own `assets/provenance.yaml`.

## Promotion: project → template

When a project's structure turns out reusable:

1. Generalize: real copy → example/stress data files; job-specifics → template variables
   and a `CONTRACT.md` (fields, max lengths, overflow policy).
2. Re-verify the full matrix (formats × locales × normal + boundary copy) under the
   pinned engine; write `verification.md` and render `previews/`.
3. Register in `registry.json`.
4. The project stays as the historical first use of the template.

## Non-negotiable

Projects never mutate templates or the shared asset library. A contract gap found during
production goes back through template adaptation + re-verification, not a silent local patch.

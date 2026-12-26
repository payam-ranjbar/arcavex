# Shared Asset Library

One shared library of materials for all {{ORG_NAME}} work: fonts, images, textures, logos,
masks, style packs. Projects **copy** from here into their own `assets/` — they never
reference, move, or mutate shared files.

```
assets/
  fonts/           # font files, with their license file alongside each family
  images/          # sourced/owned photography and artwork
  logos/           # identity marks (canonical, brand-approved versions only)
  textures/
  provenance.yaml  # one entry per asset: source, license, date added, added-by
```

## Rules

1. **Copy, don't reference.** A project ingests what it needs (`arcavex_asset_add`,
   fonts into the project-local `ARCAVEX_HOME/fonts/`). Shared library stays pristine.
2. **No provenance, no use.** Every asset gets a `provenance.yaml` entry at add time:
   where it came from, what license governs it (checked on the source page, not assumed),
   when, by whom. Supplied materials are recorded as owned/supplied.
3. **Logos are canonical here.** Transformations of identity marks are governed by
   `brand/BRAND.md` — do not edit files under `logos/`; add variants as new entries.
4. **Project assets are disposable.** The shared library is the durable copy; a project's
   `assets/` can be deleted and rebuilt from here plus its `brief.md`.

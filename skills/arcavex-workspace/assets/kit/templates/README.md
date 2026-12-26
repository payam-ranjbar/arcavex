# Templates

One directory per reusable Arcavex template. Each template directory is a complete,
self-contained design system:

```
templates/<template-id>/
  template.yaml          # (or split: template.yaml + formats.yaml + locales.yaml)
  CONTRACT.md            # the content contract: fields, max lengths, overflow policy
  data/                  # example + stress data (en.yaml, fa.yaml, stress-*.yaml)
  assets/                # fonts, images, provenance.yaml
  verification.md        # the verification matrix: cells passed, date, notes
  previews/              # small reference renders of each format/locale
```

A template only exists as far as it is verified. When you create or materially change a
template, run the full verification matrix (see `design-new-template` skill), write
`verification.md`, and add/update its entry in `../registry.json`.

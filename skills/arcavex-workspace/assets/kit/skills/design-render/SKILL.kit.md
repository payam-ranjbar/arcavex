---
name: design-render
description: Render a registered Arcavex template for a concrete production job in this organization's workspace - load the template's content contract, fill real copy, render every required format and locale, verify, and deliver. Use after design-start routes a brief to RENDER, or when the user names a template to render.
---

# Design render - production from an existing template

You are here because `design-start` routed the brief to an existing template, or
the user named one. If you have not run `design-start` Step 0 and Step 1 in this
session, do that first; the engine path, the pin check and the CLI cheat sheet
live there.

## Setup

1. Read the template's `CONTRACT.md` and `verification.md` under `templates/<id>/`.
   The contract is law: fields, maximum lengths, overflow policy, optional fields.
   If the real copy does not fit, stop and go back to triage. Do not clip or squeeze.
   If the registry entry names a style guide, read it; it overrides general taste.
2. Create `projects/<YYYY-MM-DD>-<slug>/` with `brief.md` (grounded facts only),
   `data/`, `assets/` with its own `provenance.yaml`, and `outputs/`.
3. Give the project its own engine home so fonts and caches never touch the user's
   global engine: set `ARCAVEX_HOME` to `<project>/.arcavex-home` once for the session.
4. Copy what the job needs from the shared `assets/` library into the project's
   `assets/` and record each copy in the project's `provenance.yaml`. Never
   reference or change shared files in place. Anything marked rights-unverified
   needs clearing before publication.
5. Copy the template into the project so production is isolated from later template
   changes.
6. Check fonts: every family the template names must appear in `arcavex doctor`.
   Use `tools/font-finder.py` to find and install a missing family into the project
   home. Never silently substitute a display face; fit limits were verified against
   the named one.

## Fill and verify

7. Write the real copy into data files, one per locale or per item. A right-to-left
   language is a real RTL composition with a capable font and an explicit digit
   policy, not right-aligned English.
8. For every required format and locale: `arcavex validate ... --json`, render, look
   at the image, then `arcavex layout inspect ... --json`. Run layout inspect on the
   longest copy, not only the comfortable case.
9. Revise within the contract. If you keep fighting the template, that is a triage
   finding: report it and take the adapt path. Do not patch around it in the project.

## Ship

10. Render finals into `outputs/`. Re-render one representative cell (or use
    `arcavex rerun`) and compare hashes; a mismatch means something real changed.
11. Run the review pass from `design-start` Step 4.
12. Deliver: the strongest renders, the files opened for the user, absolute paths,
    and the honesty sentence (what was rendered, which cells were verified, what
    copy or rights are unverified).

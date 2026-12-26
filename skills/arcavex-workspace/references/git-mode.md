# Git mode

Optional. Use it when the organization's workspace will be shared: several
people, several machines, or a client handover. It does two things: makes the
workspace a git repository, and pins the engine so everyone renders with the
same source.

## 1. Make it a repository

```bash
python SKILL_DIR/scripts/scaffold.py --dir ORG --git
```

On an existing workspace this only adds `.gitignore` and `.gitattributes` and
runs `git init -b main`; it does not commit. The ignore rules keep renders
(`outputs/`, `review/`), engine caches and `setup/intake/` out of the repository.
Fonts installed into a project's `.arcavex-home/fonts/` are kept, because a
collaborator needs them to reproduce a render.

Intake material is ignored on purpose: it often contains files nobody has
cleared. What the organization actually uses lives in `assets/` with a
provenance entry.

## 2. Fetch and pin the engine

```bash
python SKILL_DIR/scripts/engine_pin.py pin --dir ORG
```

This asks the original repository (`https://github.com/payam-ranjbar/arcavex`)
for its newest release tag, `engine-vX.Y.Z`. If no release tag exists it pins
the head commit of the default branch and says so in the lock. The source is
placed at `ORG/engine/arcavex` as a git submodule, so the pin is part of the
shared repository and a collaborator gets the same commit with:

```bash
git clone <repo-url> && cd <repo> && git submodule update --init
```

It writes `engine/ENGINE.lock` (for people) and `engine/engine-lock.json` (for
tools). Use `--repo` for a fork and `--ref` for a specific tag or commit.

## 3. Read the binary warning

The pin is source. Rendering uses the engine binary installed on each machine,
and the two drift apart. `pin` compares them and warns when the local binary
lacks command groups that the pinned source defines. When that happens:

- tell the user, in plain words, that their installed engine is older than the pin;
- treat `arcavex --help` as the authority on what can be run today;
- note it in the handover. Installing a build made from the pinned commit is the
  fix, and that is the user's decision.

```bash
python SKILL_DIR/scripts/engine_pin.py check --dir ORG
```

`check` is safe to run any time. It reports the pin, the newest upstream ref and
the local binary.

## 4. First commit

Show the user what will be committed (`git status --short`) and ask before
committing. Then:

```bash
git -C ORG add -A
git -C ORG commit -m "Set up <Org Name> graphics workspace"
```

Do not add a remote or push unless the user asks and gives the destination.
Pushing publishes the organization's assets; check with them that the remote is
private if any asset is marked rights-unverified.

## Updating the engine later

```bash
python SKILL_DIR/scripts/engine_pin.py update --dir ORG          # shows the move
python SKILL_DIR/scripts/engine_pin.py update --dir ORG --yes    # makes it
```

An engine bump invalidates every template's verification record. After
updating, re-render one cell of each registered template, compare, re-verify
what changed, and commit the new lock together with the updated records.

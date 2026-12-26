---
name: arcavex-workspace
description: Create, find, open or set up an Arcavex workspace - the folder that holds one organization, client or project's brand, templates, assets and poster jobs. Use when someone asks to start or create a workspace ("make me a workspace for X"), wants posters or social graphics for an organization or project that has no workspace yet, asks which workspaces exist or to work in one by name, wants a brand kit for graphics, or wants to resume an unfinished SETUP.md. Offers a one-step quick start and a full brand onboarding with visual options.
license: MIT
compatibility: Needs a shell, Python 3.9+, and a way for the user to open a local HTML file. Rendering needs the Arcavex engine; git mode needs git.
---

# Arcavex workspaces

The engine renders; a workspace is one organization, client or project that uses it. Each
has its own brand kit, templates, assets and jobs, and workspaces live together in one
folder, separate from the engine. `SKILL_DIR` below means the directory containing this file.

## Which path

```bash
python SKILL_DIR/scripts/workspace.py list
```

| The user | Do |
|---|---|
| Names a workspace that exists, or a job for it | Open it (below) |
| Wants a new one, or graphics for something with no workspace | **Quick start** |
| Wants a proper brand kit, is onboarding a client, or asks for the full setup | **Full onboarding** |
| Has a workspace whose setup is unfinished | Resume it: `checklist.py status` |

Do not ask which path they want. Take the quick start unless they asked for more.

`workspace.py root` prints the folder new workspaces go in; `root --set DIR` changes it.

## Open a workspace

Read its `AGENTS.md`, then follow its `skills/design-start/SKILL.md` for the job. Run
commands from the workspace folder, and use absolute paths if the session started elsewhere.

## Quick start

1. **Take what the message already says.** Name, what it is, first piece, colours, fonts,
   attached logos and photos, languages. The name is the only thing you must have; ask for
   it only if it is missing. Do not run the interview.
2. **Create it:**

   ```bash
   python SKILL_DIR/scripts/workspace.py new --name "Riverside Makers" \
       --about "community workshop" --job "open-day poster" --locales en,fa \
       --color "#0D3B25=dark field" --font "Archivo Black=headlines" --logo ~/logo.png
   ```

   Pass only what the user gave you. Everything else is recorded as an open question, not
   guessed. `--formats` defaults to square, portrait and story. Add `--git` if they want a
   repository.
3. **Make the first piece straight away**, following `skills/design-start/SKILL.md` in the new
   workspace. Where the brand is silent, choose a direction, write it into `brand/BRAND.md`
   marked `decided`, and say in one line what you chose. With no first piece named, propose
   three kinds that suit this organization and make the one you recommend.
4. **Show the render and take the feedback.** Facts you were not given stay obvious
   placeholders (`DATE`, `VENUE`).
5. **Offer the next kinds of piece.** "A set of different pieces" in `design-start` covers
   building a family of poster types for one organization.
6. Once a first piece is approved, close the tracker:

   ```bash
   python SKILL_DIR/scripts/checklist.py phase --dir ORG starter --done
   python SKILL_DIR/scripts/checklist.py phase --dir ORG handover --done
   ```

To deepen a quick-started workspace later, reopen the skipped phases with
`checklist.py phase --dir ORG context --start` and continue below.

## Full onboarding

Take an organization from "we need graphics" to a working Arcavex workspace: a
grounded brand kit, a shared asset library with provenance, workflow skills, and
one verified starter render. The result has the same shape as a hand-built
workspace such as IPEN Graphics, without copying anything from another org.

The setup is long and iterative, so the tracker is what keeps it on course. It
is a file, not your memory: any agent in any harness can pick the work up from it.
Everything from here on is the full onboarding.

## The tracker comes first, every turn

`ORG` is the organization's directory.

```bash
python SKILL_DIR/scripts/checklist.py status --dir ORG
```

Run this at the start of every turn and after any pause. It prints the active
phase, the next open item, and any visual round waiting for feedback. Do what it
says is next. Record every answer the moment you get it; an answer that lives
only in the conversation is lost when the context is compacted or another agent
takes over. `ORG/SETUP.md` is the same information for the user to read.

If `ORG/setup/state.json` already exists when you are invoked, this is a resume:
run `status`, tell the user in two sentences where things stand, and continue.
Do not restart the interview.

## Phases

| Phase | What happens | Reference |
|---|---|---|
| `orient` | Find out what this session can do; create the org directory and tracker | below |
| `context` | Five questions that produce the org profile; read it back; confirm | [interview.md](references/interview.md) |
| `collect` | Take in everything the organization already has and pre-fill from it | [interview.md](references/interview.md) |
| `interview` | Ask about the gaps only, one question at a time | [interview.md](references/interview.md) |
| `visual-rounds` | Work out unsure items with option pages and pasted feedback | [visual-rounds.md](references/visual-rounds.md) |
| `scaffold` | Create the workspace from the kit | below |
| `brand` | Write `brand/BRAND.md` and the provenance entries | below |
| `starter` | One starter template, rendered and verified | below |
| `git` | Optional: shared repo and engine pin | [git-mode.md](references/git-mode.md) |
| `handover` | A short note of what exists and what is unconfirmed | below |

Mark each phase with `checklist.py phase --dir ORG <phase> --start` and `--done`.
A phase that does not apply is closed with `--skip --note "<reason>"`.

Read a reference file when you enter its phase, not before.

## Orient

1. **Shell and Python.** This skill needs both. Without them, say so and stop.
2. **Engine.** Try `arcavex --version`; if it is not on PATH, look for a standalone
   binary (Windows: `%LOCALAPPDATA%\Programs\Arcavex\arcavex.exe`) and use its full
   path from then on. Run `arcavex doctor`. With no engine you can still run the
   interview and scaffold; visual rounds fall back to HTML-drawn options and the
   starter render is deferred. Say which case you are in.
3. **Git.** `git --version`. Needed only for git mode.
4. **Org directory.** Ask for the organization's name. The workspace goes in the folder
   `workspace.py root` prints unless the user wants it elsewhere. Then:

```bash
python SKILL_DIR/scripts/checklist.py init --dir ORG --name "Organization Name"
python SKILL_DIR/scripts/checklist.py mode --dir ORG shell=yes engine=0.1.0 git=yes
```

Tell the user plainly what this session can and cannot do before the first question.

## Interview rules

The full question set, the adaptive rules and the "unsure" tests are in
[interview.md](references/interview.md). The rules that matter most:

- **Context before materials.** The org profile decides which later questions are
  worth asking. Read the profile back to the user and get a yes before moving on.
- **Collect first, ask second.** Ask for everything they already have (logo files,
  past posters, a website, any guide) and read it before asking anything it answers.
- **One question per message.** Offer choices where you can; people answer faster.
- **Four ways an item can end:** `supplied` (they gave it), `described` (they said
  it in words), `unsure` (goes to a visual round), or `na` / `skipped` with the reason.
- **Label the source.** `supplied`, `observed` (you read it off their work) or
  `decided` (chosen during setup). The brand kit carries these labels so nobody
  later mistakes your inference for the organization's rule.
- **Never invent.** No made-up taglines, founding dates, addresses or translations.

```bash
python SKILL_DIR/scripts/checklist.py set --dir ORG m4 --status supplied --source supplied \
    --value "Primary mark, transparent PNG; keep proportions and colours" --file assets/logos/logo.png
python SKILL_DIR/scripts/checklist.py set --dir ORG m12 --status na --note "product company; no ornament in use"
python SKILL_DIR/scripts/checklist.py set --dir ORG m8 --status unsure --note "knows the green, nothing else"
```

## Visual rounds

When the user cannot answer in words, show options and let them react. Each
round is one self-contained HTML page with two to four options, a verdict and a
text field per option, and a **Copy feedback** button. The user pastes the copied
block into the chat; that block is plain text, so this works in any harness.

```bash
python SKILL_DIR/scripts/feedback_page.py --spec ORG/setup/rounds/m8-round-1.json \
    --out ORG/setup/rounds/m8-round-1.html --open
python SKILL_DIR/scripts/checklist.py round --dir ORG open m8 --topic "Colour roles" \
    --page setup/rounds/m8-round-1.html
```

Then stop and wait. When the feedback block comes back:

```bash
python SKILL_DIR/scripts/checklist.py round --dir ORG close m8 \
    --feedback "choice B; darker green; drop the orange" --outcome decided
```

How to build good options, what to show for each item, and when to stop are in
[visual-rounds.md](references/visual-rounds.md). The tracker allows three rounds
per item; after that, record a decision or defer the item with the open question.

## Scaffold

Once the context and material phases are closed:

```bash
python SKILL_DIR/scripts/scaffold.py --dir ORG --locales en,fa \
    --formats square:1080x1080,portrait:1080x1350,story:1080x1920
```

Name and slug come from the tracker. Locales come from item `m3` and formats from
`m6`. The script never overwrites an existing file; it lists what it kept. Add
`--git` only if the user chose git mode.

Then move the collected material into place: logos to `assets/logos/`, photos to
`assets/images/`, patterns to `assets/motifs/`, fonts to `assets/fonts/` with
their licence files. Leave identity files unmodified; a cleaned or cropped
version is a new file next to the original.

## Brand kit and provenance

```bash
python SKILL_DIR/scripts/checklist.py brand --dir ORG
```

This writes a draft `brand/BRAND.md` from the tracker. Rewrite the notes into
rules a designer can apply: palette as a table of token, hex and role; type roles
per script; what may and may not be done to the logo. Keep every source label and
keep the open questions section honest.

Add one entry per file to `assets/provenance.yaml`: where it came from, who owns
it or what licence governs it, and what you changed. Anything the user could not
vouch for is recorded as `PUBLICATION RIGHTS UNVERIFIED - review use only`.

## Starter render

The setup is not finished until the brand has been through the engine once. Build
one small template for the first job named in the profile (item `c4`):

1. `arcavex template new ORG/templates/<slug>-starter-v1` and work from its output.
   It declares only an `en` locale; add a `locales:` entry for every locale in
   `org.yaml`.
2. Apply the decided palette, type and logo. Use real copy from the user where you
   have it and obvious placeholders (`EVENT TITLE`, `DATE`) where you do not.
3. Follow `ORG/skills/design-new-template/SKILL.md` from there: contract, validate,
   render, look at the pixels, layout-inspect, verify, register.
4. Show the user the render. This is the last check on the brand decisions; if it
   exposes a wrong decision, reopen that item instead of patching the template.

If there is no engine in this session, skip this phase with a note and put it at
the top of the handover.

## Git mode (optional)

Ask once, during item `m18`: will this workspace be shared through git? If yes,
follow [git-mode.md](references/git-mode.md): it initialises the repository,
fetches the newest engine from the original Arcavex repo, pins it, and prepares
the first commit for the user to approve. Do not push anywhere without being asked.

## Handover

Close with a short note in the chat and in `ORG/setup/HANDOVER.md`:

- what was created, with the path to the workspace and the starter render
- which brand entries are `supplied` and which are provisional (`observed`, `decided`)
- every `deferred` item, as a question someone still has to answer
- assets whose rights are unverified
- the engine version used, and whether a pin exists
- how to start work: open an agent in `ORG` and describe a job

Then mark `handover` done. `status` should show no pending phase.

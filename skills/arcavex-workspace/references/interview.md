# The interview

Three stages: context, collect, materials. Item ids (`c1`..`c5`, `m1`..`m18`) match
the tracker. Ask one question per message, and record each answer with
`checklist.py set` before asking the next.

## Contents

- Stage 1: context and the org profile
- Stage 2: collect what exists
- Stage 3: materials, gaps only
- How the profile changes the questions
- When an answer counts as "unsure"
- Recording answers

## Stage 1: context and the org profile

Always asked, always first. These decide which later questions are worth asking
and what the sample content in visual rounds looks like.

| Id | Ask | Offer as choices |
|---|---|---|
| `c1` | What kind of organization is this? | community or cultural group; non-profit; company; school or university unit; venue; agency working for clients; individual creator |
| `c2` | What are these graphics for? | announcing events; promoting a product or service; recruiting or fundraising; publishing content; internal communication |
| `c3` | Who sees them, and where? | members; general public; customers; students; donors - on social feeds, in print, on screens |
| `c4` | What are the first one or two things you need to make? | open answer; get the concrete job that prompted this |
| `c5` | How often are graphics made, and who makes them today? | a designer; a volunteer; nobody yet - weekly, monthly, a few times a year |

Then write the profile and read it back:

```bash
python SKILL_DIR/scripts/checklist.py profile --dir ORG \
  type="community and professional network" \
  purpose="event announcements" \
  audience="members and the local public, on social feeds" \
  first_jobs="panel poster with three guests; weekly social post" \
  cadence="two or three a month, made by volunteers" \
  summary="Bilingual community network announcing events to members and the local public."
```

Say the summary to the user in two or three sentences and ask if it is right.
Only after a yes: `checklist.py profile --dir ORG --confirm`. Any later change to
the profile clears the confirmation, on purpose: a changed profile means the
question plan has to be looked at again.

## Stage 2: collect what exists

Ask once: "Send me everything you already have: logo files, past posters or
posts, your website, any brand or style guide, fonts you have licensed." Copy
what arrives into `ORG/setup/intake/`.

Read all of it before asking anything else. From existing work you can usually
observe the palette, the typefaces, the recurring formats, the content fields
and the languages. Record those as `--status described --source observed`, and
confirm the important ones with the user in one message ("From your last three
posters I read these four colours and this headline face. Are those the rules,
or just what was used?"). An observation the user confirms becomes
`--source supplied`.

Existing work answers questions more reliably than asking does. A user who says
"we don't really have brand colours" often has six posters that all use the same
two.

## Stage 3: materials, gaps only

Skip any item the collected material already settled. Ask the rest in this
order: facts first, taste last, because the taste questions depend on the facts.

| Id | Topic | What to establish | May go visual |
|---|---|---|---|
| `m1` | Identity | Full name, short name, how the name is written on graphics, what stays fixed | no |
| `m2` | Place | Whether a city, region or venue is part of the identity, and any imagery of it | no |
| `m3` | Languages | Languages, script direction, digit style, time format, and what is never translated (names, addresses) | no |
| `m4` | Logo | Files, a transparent version, light and dark variants, what may be changed | no |
| `m5` | What they make | The recurring pieces, most frequent first | no |
| `m6` | Channels and sizes | Platforms, ratios, print or screen | no |
| `m7` | Typical content | For the top piece: the facts it carries and how many people appear | no |
| `m8` | Colour roles | Each colour's job: dark field, light field, accents, text | yes |
| `m9` | Colour mood | Bright or muted; how much accent | yes |
| `m10` | Typography | Display and supporting faces per script, casing, licences | yes |
| `m11` | Photography | Kinds of photo, how people are shown, any treatment | yes |
| `m12` | Motifs | Pattern or ornament, source files, how prominent | yes |
| `m13` | Signature device | The recurring shape or structure that makes the work recognisable | yes |
| `m14` | Character | Three words for the feel; what it must never look like | yes |
| `m15` | Partners | Whether they post other organizations' artwork, with or without their own logo | no |
| `m16` | Rights | Who owns each supplied file; anything not cleared for publication | no |
| `m17` | References | Work they like and dislike, their own or others' | no |
| `m18` | Working setup | Who approves; shared through git or local only | no |

Notes on the less obvious ones:

- **`m3`** is where bilingual work goes wrong. Ask about digits and time format
  explicitly, and ask what stays in the original language. A right-to-left
  language is a mirrored composition, so it also affects `m13`.
- **`m7`** becomes the content contract of the first template. Get numbers: how
  many lines a title usually runs, how many speakers, whether there is always a
  venue.
- **`m8`** is about roles, not a list of hex values. Two brand colours are not a
  palette until something is the dark field, something is the light field, and
  the text colours are known. Check contrast before recording an accent as usable
  for text.
- **`m13`** is the one almost nobody can answer. Expect it to go visual.
- **`m16`** applies to every file from stage 2. Unknown ownership is recorded as
  unverified, not assumed fine.
- **`m17`** is cheap and makes every visual round better. Ask for dislikes too.

## How the profile changes the questions

The profile is a starting assumption. Use it to skip, add and reorder; record
every skip with its reason so a later session can reopen it.

| Profile says | Material interview | Visual rounds |
|---|---|---|
| Community or cultural group | Ask `m2` and `m12` in depth; ask about cultural motifs and their source files | Options include ornament and pattern treatments |
| More than one language | `m3` in depth; `m10` per script | Every option shows both scripts |
| Company promoting a product | `m2` and `m12` usually `na`; add product imagery under `m11`; ask about offer and legal lines under `m7` | Cleaner, product-led layouts |
| Event-driven work | `m7`: speakers, sponsors, recurring series, venue detail; `m11`: portraits | The sample in every round is an event poster |
| Content or announcements with no people | Skip portrait questions in `m11` and guest fields in `m7` | The sample is a text-led post |
| Agency working for clients | `m1`: confirm this workspace is one client's brand; `m18`: who approves | Add the approver to the page intro |
| Print involved | `m6`: sizes, bleed, colour expectations | Check options in grayscale too |
| Made by a volunteer, infrequently | Prefer fewer templates with tighter contracts | Three options, not four; simpler devices |

If an answer contradicts the profile (a product company that turns out to run
monthly events), update the profile, read the change back, confirm again, and
look over the skipped items.

## When an answer counts as "unsure"

Send an item to a visual round when:

- the user says they do not know, or do not have one;
- the answer is an adjective with no rule in it ("modern", "clean", "professional");
- the answer contradicts their existing work and they cannot say which is right;
- they give several incompatible answers.

Do not send an item to a visual round because it is easier for you than asking.
Facts (`m1` to `m7`, `m15` to `m18`) are asked, not shown.

## Recording answers

```bash
# supplied: they gave it
python SKILL_DIR/scripts/checklist.py set --dir ORG m8 --status supplied --source supplied \
    --value "Forest #0D3B25 dark field; Mist #E8EEE9 light field; Red #E0313F accent, lines only"

# described: read off existing work, to be confirmed
python SKILL_DIR/scripts/checklist.py set --dir ORG m10 --status described --source observed \
    --value "Headlines in Archivo Black, all caps, on the last four posters"

# unsure: goes to a visual round
python SKILL_DIR/scripts/checklist.py set --dir ORG m13 --status unsure --note "no recurring device yet"

# not applicable, with the reason
python SKILL_DIR/scripts/checklist.py set --dir ORG m15 --status na --note "never posts partner artwork"
```

Close the `interview` phase when `status` shows no `pending` items. Items that
are `unsure` carry over to the visual-rounds phase.

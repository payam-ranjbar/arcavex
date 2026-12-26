# Visual rounds

A visual round turns "I don't know" into a decision. Show two to four real
options, let the user react in the page, and read their pasted feedback.

## Contents

- The loop
- Order of items
- Building options that can be compared
- What to show for each item
- The spec file
- Reading the feedback
- When to stop

## The loop

1. Write the spec: `ORG/setup/rounds/<item>-round-<n>.json`.
2. Build the page with `feedback_page.py --spec ... --out ... --open`.
3. Record it: `checklist.py round --dir ORG open <item> --topic "..." --page <path>`.
4. Tell the user where the page is, in one or two sentences, and stop. Do not
   continue with other items while a round is open; the user's answer usually
   changes what comes next.
5. The user pastes a block that starts `=== ARCAVEX SETUP FEEDBACK ===`.
6. Close the round with that feedback and an outcome: `decided`, `another` (one
   more round), or `deferred`.
7. On `decided`, record the decision in the item's value with `--source decided`.

If the page did not open, give the user the full path. If your harness can
publish HTML to a shareable link, do that as well; the local file is the
baseline that always works.

## Order of items

Later items are built from earlier decisions, so go in this order and skip any
that are already settled:

1. `m14` character, when the user has no references at all
2. `m8` colour roles, then `m9` colour mood
3. `m10` typography
4. `m12` motifs and `m11` photography treatment
5. `m13` signature device, last, using the colours and type already decided

Combine two items in one round only when they cannot be judged apart (`m8` and
`m9` often can be combined).

## Building options that can be compared

- **Change one thing per round.** In a colour round every option uses the same
  layout, the same type and the same copy. If two things differ, the feedback
  cannot tell you which one the user liked.
- **Show it on their real first job.** Use the content from profile item `c4`: an
  event poster for an events group, a text-led post for a content publisher.
  Isolated swatches and alphabets get vague reactions; a poster gets specific ones.
- **Make the options genuinely different.** Three shades of one idea teach
  nothing. Span the range the brief allows, and say in each option's note what
  it is betting on.
- **Three options is the default, four the limit.** Use two when the question is
  a real either-or.
- **Start from what they have.** If they supplied one colour or a logo, every
  option keeps it. Do not offer a direction that discards a supplied asset.
- **Round two narrows.** Take the chosen option, apply the comments, and vary
  only what is still open.

## What to show for each item

With the engine available, render each option with Arcavex and pass the PNG as
`image`. The user then approves what the engine really produces. Keep a small
round template under `ORG/setup/rounds/_template/` and render it once per option
with different data or patches; downscale to about 800 px wide so the page stays light.

Without the engine, draw the options in the page with `swatches`, `specimens`
and `html`, and say in the intro that these are sketches, not engine output.

| Item | With the engine | Without the engine |
|---|---|---|
| `m14` character | The same poster in three distinct directions | Three short `html` mock layouts |
| `m8` colour roles | One layout rendered in each palette, plus `swatches` naming each role | `swatches` with roles |
| `m9` colour mood | The chosen palette at bright, balanced and muted strengths | `swatches` |
| `m10` typography | One layout per type pairing, in every script in use | `specimens` (falls back to system fonts if the face is not installed; say so) |
| `m11` photography | One supplied photo under each treatment | Describe in `html`; mark as provisional |
| `m12` motifs | The pattern at three prominences on the real layout | Describe in `html`; mark as provisional |
| `m13` signature device | The same content in three structures (angled cut, framed panel, band, plain grid) | `html` block diagrams |

For any text option, check contrast yourself before showing it. Do not offer an
option you would have to withdraw.

## The spec file

```json
{
  "org": "Riverside Makers",
  "item": "m8",
  "round": 1,
  "topic": "Colour roles",
  "intro": "Same poster, three palettes built around your existing green. Pick the closest and say what to change.",
  "options": [
    {"id": "A", "title": "Deep and calm",
     "note": "Green as the dark field; warm off-white for the light field; one accent.",
     "image": "renders/m8-a.png",
     "swatches": [{"hex": "#0D3B25", "role": "dark field"},
                  {"hex": "#EFEDE6", "role": "light field"},
                  {"hex": "#C8472F", "role": "accent"}]},
    {"id": "B", "title": "Light and open",
     "note": "White field, green for headings only.",
     "image": "renders/m8-b.png",
     "swatches": [{"hex": "#FFFFFF", "role": "field"}, {"hex": "#0D3B25", "role": "headings"}]}
  ],
  "questions": ["Should the red from your old flyer stay as an accent?"]
}
```

Every swatch is editable in the page: the user can click a colour to change it,
add colours to an option, and add colours of their own in a separate block. That
block appears whenever an option has `swatches`; set `"palette_input": true` to
show it on a round without swatches (for example a character round where a
brand colour may come up).

Image paths are relative to the spec file and are embedded into the page, so the
HTML is one portable file. Use `questions` for two or three specific things you
need answered; the page already has a comment box per option and one overall.

## Reading the feedback

The pasted block looks like this:

```
=== ARCAVEX SETUP FEEDBACK ===
org: Riverside Makers
item: m8
round: 1
topic: Colour roles
choice: A
A [yes]: darker green, the accent is too orange
A colours: dark field #0d3b25 -> #0a2f1e | + highlight #ffd166
B [no]: too plain
Q1 Should the red from your old flyer stay as an accent? -> yes but smaller
own colours: + navy from our sign #223344
overall: like A's calm but want B's white space
=== END ===
```

- `choice` is the direction. The comments are the corrections.
- `<id> colours:` lists exact edits to that option's palette: `role old -> new` is a
  changed colour, `+ name hex` is one the user added. `own colours:` are colours
  added outside any option. These are the user's actual values: use them as given,
  record them with `--source supplied`, and still check contrast before giving a
  new colour a text role. An added colour with no stated job needs one question:
  what is it for?
- `[maybe]` on a rejected option usually names one part worth carrying over.
- `choice: none` with comments means the range was wrong: run one more round that
  starts from the comments, not from your options.
- An empty block or a one-word reply: ask one follow-up question in chat before
  spending a round.
- Check that `item` and `round` match the open round before closing it. If the
  user pasted an older block, say so.

State back what you understood in one sentence before recording a decision.

## When to stop

A round ends in `decided` when the user picked an option and the corrections are
small enough to apply without showing them again. Apply them, record the result,
move on. The starter render at the end is a second chance to catch anything.

The tracker allows three rounds per item. If the third does not converge, the
question is probably not the real one: record the closest decision as
provisional, or set the item to `deferred` with the open question in its note, so
it reaches the handover.

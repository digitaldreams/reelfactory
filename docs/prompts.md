# The prompts of a profile

A profile holds five prompt files in `profiles/<page>/prompts/`. They carry the taste of a page: how its
pictures look, what a good picture is, what a good video is. The engine has no taste of its own. It reads these
files and adds only the few lines it needs to read the answer back.

All five must exist. A missing file is a profile error that names its path. A page that does not use one of
them (the demo supplies its own pictures) still needs the file; a short note in it is enough.

Write every file in the page's language. The headings below are the one exception: they are fixed format
words, like `## Scene 1` in a brief, and stay in English.

A change to a prompt makes the work made from it out of date. The next `reel make` redoes only that work.

| File | Read by | Fixed headings | Placeholders |
|---|---|---|---|
| `picture-style.md` | Pictures station, sent to the painter | none | none |
| `picture-check.md` | Pictures station, sent to the vision model | `## Check questions`, `## Fact questions` | none |
| `picture-rank.md` | Pictures station, sent to the vision model | none | none |
| `picture-change.md` | Changes station: the text goes to the picture changer, the questions to the vision model | `## Check questions` | `{change}`, in both |
| `video-check.md` | Check station, sent to the vision model | `## Scene questions`, `## Hook questions`, `## Whole video questions` | none |
| `review.md` | Review station, sent to the art reviewer | none | `{parts}`, `{scenes}`, `{sheet_seconds}`, and `{style}` if wanted |

`guide.md`, next to `prompts/`, is not a prompt. The engine never sends it anywhere. It is for the studio: the
coding agent that writes briefs reads it.

## picture-style.md

On a page with a `[pictures] style` setting, this file holds only the page's own rules (framing, places, no people, no
text), and the look comes from `styles/` (next section). Other pages keep the whole look here.

The look of every painted picture, as one block of text. The painter receives this text, then a space, then the
scene's picture description. It is the same for every scene, so the pictures belong together.

- Write the look, not the subject: the technique, the palette, the light, the framing.
- Say what must not happen in the same words, for example "no letters, words or logos". The painter gets no
  separate "avoid" text, because the model ignores it at the guidance the page uses (decision 73).
- Name no kinds of place here (a kitchen, a village): this text goes with every picture, so they turn up in every picture, also in a wild
  forest. The place and the time belong in the brief's `Picture` line (decision 136).
- Used only for scenes with a `Picture` line. A scene with an `Image` line never uses it.

The engine adds nothing.

## A picture style: styles/<name>.md

One small file is one look, and every page with a `[pictures] style` setting can use it (decision 119):

```markdown
+++
motion = "realistic handmade clay miniature scene, soft studio light"
review = "realistic handmade clay miniature"
+++
Handmade clay miniature scene, stop-motion film set, sculpted clay objects with faint fingerprints...
```

- The text under the front matter is the look: technique, palette, light. It goes to the painter before the
  page's `picture-style.md`. Say nothing about places, people or framing: those are the page's.
- `motion`: the look in a few words, for a scene with a Motion line. That scene is filmed from words alone, so the
  whole look above follows it (decision 124).
- `review`: the look in a few words, put where the page's `review.md` says `{style}`.
- `filmed` (optional): `true` when the motion tool was seen to match this look. Without it `reel check` refuses a Motion line.
  No style says it now, because there is no motion tool (decision 125).
- `paper_colour` (optional): the colour of bare paper, when the style can leave paper showing at an edge.

To add a style: write the file, copy `videos/painted/brief.md` to a new folder in `videos/`, change its `id`, set `profile`
to `style-lab`, add a `style` line, and run `uv run reel make` on it. It is local and free. A wrong name is refused by `reel check`, which lists the styles.

## picture-check.md

Questions that every painted picture is asked, and the prompt that tells the vision model how to judge.

- **Everything outside the two lists** is the judging prompt. It is sent with every question. Say how strict to
  be and what matters to a viewer. The painted page says: judge as a viewer sees it on a phone, small slips are fine.
- **`## Check questions`**: one question per line, each line starting with `- `. "Yes" is the good
  answer unless the line says otherwise (below). The brief's own `Must show` questions come first, then these.
- **`## Fact questions`**: the same, for facts that must be true to life. They are asked in a second call, and
  that call also gets the picture's description.
- A picture passes only when every answer is the good one.
- **`(good answer: no)`** at the end of a line turns it round:
  `- Can you read any words in the picture? (good answer: no)`. A small model answers that far better than
  "Is the picture free of words?".
- **`If yes to "...": `** at the start asks one question before another:
  `- If yes to "Is a hand visible?": Does the hand look natural?`. When the first answer is no, the second is not
  asked and counts as good. Use it instead of "answer yes when none is shown", which a small model gets wrong.
- A page may leave out a heading. It then asks no questions of that kind.

Rules the engine checks when it loads the file: each heading at most once, and every line under a heading starts
with `- ` and says something. Any other `## ` heading belongs to the judging prompt.

What the engine adds depends on the checker. Molmo is asked one question at a time: the judging prompt, for a fact
question the description, the question, and `Answer with one word: yes or no.` Strata gets one call with:

1. the judging prompt;
2. for the fact call only: `The picture was made from this description: ` and the description;
3. the questions, numbered from 1;
4. the format line: `Reply with ONLY one JSON object: {"answers": [true, ...]}`.

Keep each question short, about one thing. Write questions the model can see at a glance. Ask for what a painting can show, not for counts, camera effects
or fine shapes (the `question_words` check warns about these in a brief's `Must show` lines; nothing checks the questions in this file, so keep them plain yourself).

## picture-rank.md

The art director's brief for choosing among the options of the hook, the first scene. The hook paints every option
and the vision model ranks those that passed their checks. Other scenes take the first option that passes, so
they are never ranked. With `rank_hook = false` in `[pictures]` the hook does the same and this file is not used; Molmo
needs that, because it cannot rank.

- Write what makes a good first shot for this page, in a sentence or two.
- No headings, no placeholders.

What the engine adds: a line saying the pictures follow, numbered from 0 ("picture 0", "picture 1", ...), the
pictures themselves, and the format line `Reply with ONLY one JSON object: {"order": [best_index, ...]}`.

## picture-change.md

What the picture changer is asked, for a scene with a `Change` line (decision 134). `{change}` stands for the text of that line and must be in the
file. The rest says that nothing else may differ.

Under `## Check questions` come the questions about the changed picture. `Is this true of the picture: "{change}"?` answered 13 of 14 right in the
test (T15.1); `Does the picture show this: ...` answered 12. The questions go to the vision model with the judging prompt of `picture-check.md`.

A page without a picture changer still needs the file; it is not used.

## video-check.md

Questions about the finished video, asked by the Check station. A "no", or no answer, becomes a flag in the
report. It never stops the build.

- **Everything outside the three lists** is the judging prompt, sent with every question.
- **`## Scene questions`**: asked about a frame near the end of each scene, when all its labels are on screen.
- **`## Hook questions`**: asked about the first frame (is the title readable?).
- **`## Whole video questions`**: asked about the contact sheet, a sheet of small frames from the whole video
  (does it look like one video?).
- Questions are lines starting with `- `, written so that "yes" means good. A heading may be left out.

What the engine adds to each call: the questions, numbered from 1, and the same format line as in
`picture-check.md`. The picture's description is not sent.

## review.md

The art director's prompt for the review at the end. The reviewer sees two sheets of frames, the new video's and
the reference video's, and scores the new one.

The engine fills three placeholders in the text, written in curly braces:

| Placeholder | Becomes |
|---|---|
| `{parts}` | one line per part named in the profile's `[review.parts]`: `- name: what it means` |
| `{scenes}` | one line per scene: `#1  0.0-6.2 s: the scene's spoken line` |
| `{sheet_seconds}` | the seconds between two frames on a sheet, for example `1.5` |

Any other braces stay as written. This is what lets the file show the answer's shape.

The engine adds one thing in front of the file, in English, because it is an instruction to the tool and not a
matter of taste. It tells the reviewer to look at the two pictures and gives their paths:

```
Use the Read tool to look at these two pictures:
1. the new video's sheet: <path>
2. the reference video's sheet: <path>
```

The engine does not add a format line here. The file itself must say how to answer. The engine reads one JSON
object out of the answer, and every part named in `[review.parts]` needs a score from 1 to 10:

```
{"scores": {"<part>": n}, "overall": n, "best": "...", "fixes": [{"time": "12.0 s", "scene": 3, "problem": "...", "lesson": "L02", "fix": "..."}], "new_lesson": "..."}
```

`scores` and `overall` are required. `best`, `fixes` and `new_lesson` are optional. Tell the reviewer not to use
the `"` character inside the text, as the painted page does («quote words like this»), or the JSON breaks.

If the answer cannot be read, the engine asks once more. If that fails too, the build has no review and the
report says so (decision 101).

The rest is yours: the house lessons, what "as good as the reference" means, how strict to be. The painted page
keeps its lessons as a numbered list in this file.

## Writing the prompts for a new page

1. Copy the files, not the large reference video:

   ```sh
   mkdir -p profiles/mypage
   cp -R profiles/painted/settings.toml profiles/painted/guide.md profiles/painted/prompts profiles/mypage/
   ```

2. In `settings.toml`, set the language, the font, and the `[review]` parts and reference. Put the approved
   reference video where `reference` points (for the painted page that is
   `profiles/painted/theme/reference/painted-reference.mp4`), or the review stops and names the path. Set the
   `use` lines of the tools (see `profiles/painted/settings.toml`; the `demo` and `sample` pages use fakes).
3. Choose a `[pictures] style`, or remove that setting and write the whole look in `picture-style.md`. Do this first. Make a one-scene brief on the new page, run `uv run reel make` on it and look in
   `videos/<id>/pictures/`. Change the words until the look is right.
4. Write the questions in `picture-check.md` from the mistakes you see. Add a question only for a mistake that
   happened. Keep it short: each question adds time to every picture.
5. Write `picture-rank.md` and `video-check.md` the same way.
6. Write `review.md`. Keep the three placeholders and the JSON shape. Put the page's own lessons in the list.
7. Point a brief at the page (`profile = "mypage"` in its front matter) and run:

   ```sh
   uv run reel check videos/<id>/brief.md
   ```

   It reports every missing file, wrong setting, repeated heading and badly written question line at once.

A page with no generated pictures (the `demo` page) can keep one-line notes in the three picture prompts. A page
with fakes for the vision model and the reviewer (`sample`) can keep short placeholders in `picture-rank.md`
and `review.md`, but keep the three placeholders in `review.md` so it reads like a real one.

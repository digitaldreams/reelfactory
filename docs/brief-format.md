# The brief format

The brief is the full script of one video, and the only thing the studio hands to the engine.
It describes **this video**. How the page looks and sounds belongs to the profile.

## Parts

### Whole video (front matter)

The front matter is TOML between two `+++` lines, read with Python's built-in TOML reader.
Text values are in quotes. Everything below it is Markdown, read by a small strict reader.

| Field | Required | Meaning |
|---|---|---|
| `schema` | yes | version of this format |
| `id` | yes | the name of the video's folder |
| `profile` | yes | which page this is for |
| `title` | yes | shown as the opening headline |
| `style` | no | the picture style: the name of a file in `styles/`, for example `clay-miniature`. Left out, the page's own (decision 119) |

### Each scene

| Field | Required | Meaning |
|---|---|---|
| Line | yes | what the voice says. Write numbers normally; the engine speaks them as words |
| Mood | no | how the line is said, for example: curious. The voice uses the nearest mood it has |
| Picture **or** Image | yes, one of them | a description to generate, or a file from the video or the shared folder |
| Backup | no | a simpler description, if the first one fails |
| Must show | no | a yes/no question the picture must pass; repeat the line for more (the profile sets how many) |
| Camera | no | a camera move the profile names, for example: slow push in, pan left, tilt up; left out, the profile's default (decision 50). A move says something about its line (decision 128) |
| Motion | no | not usable now: there is no motion tool, so `reel check` refuses it in every picture style (decision 125). When there is one: what moves, for example: mist drifts over the hill without stopping. The scene is then filmed as video from its Motion and Picture words and the style, never from the painting (decision 124), so only in a style whose file says `filmed = true`. A moving scene takes a Picture, not an Image, no camera move, no timing cue on its Text or Sound lines, and no people (the profile's `[motion] people_words`); `reel check` rejects one that breaks this (decision 90) |
| Text | no | a label, year or stamp on screen, with an optional cue; repeat the line for more labels, shown in order |
| Sound | no | a sound effect, for example: birds, with an optional cue; repeat the line for more. It plays `sounds/birds.wav`, found in the video, the page theme or `shared/`; `reel check` rejects a sound that is nowhere (decision 50). It ends with its scene, faded out (decision 132). With the same cue as an arriving object, it is heard as the object lands (decision 133) |
| Traveller | no | a small see-through picture file that travels over the scene's picture, for example: travellers/cup.png, found like an Image. The camera holds still, and the scene has no Motion (decision 131) |
| Stop | with a Traveller, two or more | a place it travels to: a name, a point in pixels of the finished frame, and a cue. See below |
| Effect | no | something small that happens in the picture: light, steam, rain or an arriving object; repeat the line for more (decision 132). See below |
| Change | no | the scene's next held picture: what is different from the scene's first picture, and the cue where it appears; repeat the line for one more. The camera holds still, and the scene has no Traveller, Effect or Motion (decision 134). See below |
| Transition | no | `dissolve` for a soft dissolve into this scene; left out, the scene comes in with a hard cut |

Anything left out comes from the profile's defaults.

### Timing cues

A Text or Sound line may end with a cue that says when it starts:

- `- Text: Mostly imported @ abroad`: when the voice says "abroad" (the first time the line says it)
- `- Text: 1880 @ 0.2s`: 0.2 seconds into the scene
- no cue: when the scene starts

A Stop line has a place as well, and its cue says when the traveller is there:

- `- Stop: Egypt (420, 1000) @ Egypt`: 420 pixels from the left and 1000 from the top; the traveller stands on that point
- only the first stop may have no cue (it is there when the scene starts); the cues of one scene are all words or all seconds, each later than the one before

The name of a stop shows just below its point, from its cue to the end of the scene, and counts as one of the scene's labels.

An Effect line is one of these four. Points are pixels of the finished frame when the picture just fills it; the camera moves picture and effect together:

- `- Effect: light (300, 500) (800, 500) @ word`: the picture is dark, and on the word the lamps at these points light it. It needs a cue
- `- Effect: arrives travellers/cup.png (540, 900, 160) @ word`: a small see-through picture, 160 pixels wide, lands with its foot on the point. It needs a cue
- `- Effect: steam (540, 900, 160)`: steam 160 pixels wide rises from the point
- `- Effect: rain (0, 0) (500, 0) (500, 900) (0, 900)`: rain inside this area, its corners in order

`steam` and `rain` may have a cue too; without one they are there from the start of the scene.

The brackets may be left out while the painting does not exist yet: `- Effect: steam`, `- Effect: light @ word`,
`- Effect: arrives travellers/cup.png @ word`. The engine then paints and builds without the effect, and the check `effects_without_places` names it (decision 133). `reel make <brief> --pictures-only` paints first and stops, and its last lines name each scene that needs places and the picture to look at, so the places can be written before the one build (decision 141).

A Change line says how the next picture differs from the scene's first one (`Picture` or `Image`):

- `- Change: The glass mug is half full of brown coffee @ pour`: on "pour" the scene cuts to the same picture with a half full mug
- write what is seen when it is done, in one plain sentence; it is always about the first picture, never about the change before it
- every change needs a cue; the cues of one scene are all words or all seconds, each later than the one before

A cue word must be in the scene's line, or the brief is rejected. A cue on a number is written as the line
writes it (`@ 350`); the engine matches it to the spoken words after numbers become words (decision 41).
In English a four-digit number from 1100 to 2099 without a comma is read as a year (`1885`); write a count
with a comma (`1,500`); with a unit or a currency, as a sign or a word, it is always an amount (`1500 km`, `1850 taka`) (decision 43). A number the engine cannot say stops `reel make` as a wrong brief (decision 42).
In Bangla a four-digit number from 1100 to 1999 is a year (`১৯৭১` «উনিশশো একাত্তর») unless it has a comma, a unit word, a percent, a sign, a count suffix (`টা`, `টি`, `জন`, `গুলো` ...) or is a half (`১৫০০` «দেড় হাজার»); any other suffix keeps a year (`১৯৭১-এর`, said «উনিশশো একাত্তরের»: a hyphen suffix `-এ`, `-এর`, `-তে` is joined the way it is spoken, decision 109); a year word after it (`সালে`, `খ্রিস্টাব্দে`) makes it a year whatever else (decision 106).
A range is one number for a cue: write the whole range (`@ 10-20`), not one end of it.
A cue that looks like seconds but is also a word of the line (`@ 1990s` with "the 1990s" in the line) is rejected
as ambiguous: cue a neighbouring word instead, or write a time such as `@ 2s`.

### Facts and sources

Each factual claim, its link, and how sure it is. A profile can switch this off, for fiction.

## Example

```markdown
+++
schema = 1
id = "11-hill-coffee"
profile = "coffee-bd"
title = "Coffee in our own hills"
+++

## Scene 1
- Line: Did you know it is coffee picking season in the hills?
- Mood: curious
- Picture: A coffee branch heavy with red cherries, a misty valley behind
- Backup: Red coffee cherries on one branch, plain green background
- Must show: Is there a branch with red cherries?
- Sound: leaves

## Scene 2
- Line: Most of the coffee we drink still comes from abroad.
- Image: input/ship.jpg
- Camera: slow push in
- Text: Mostly imported @ abroad
- Transition: dissolve

## Facts and sources
| Claim | Source | Sure? |
|---|---|---|
| Most coffee is imported | https://example.org/report | yes |
```

`leaves` and `input/ship.jpg` stand for files you supply: `sounds/leaves.wav` in the video's folder, the page theme or `shared/`, and
`input/ship.jpg` in the video's folder. Without them `reel check` refuses the example.

## The post text: `post.toml`

The text that goes with a finished reel on YouTube and Facebook is `videos/<id>/post.toml`, beside the brief (decisions 150 and 153). The studio writes it, and you can change it without a rebuild. It is TOML, read with Python's built-in TOML reader, and strict: a name that is not in the table below is an error, not a note that is ignored. `reel check` checks a `post.toml` that is there, and `reel export` checks it again before anything is sent. A missing `post.toml` is no fault of a brief; only `reel export` needs it. This is the one place the format is described.

| Name | Where | Meaning |
|---|---|---|
| `reminders` | top | a list of texts: the "Before posting" lines, shown when the export ends (optional) |
| `first_comment` | top | one text to paste and pin by hand (optional) |
| `text` | `[facebook]` | the whole Facebook post |
| `title`, `description` | `[youtube]` | the video's title (one line) and description |
| `tags` | `[youtube]` | a list of texts, one tag each |

Each place needs only its own table: a Facebook export ignores `[youtube]`, and the other way round. A table that is there is checked whole by `reel check`.

```toml
reminders = ["Turn on the AI label.", "Pin the first comment."]
first_comment = "আপনার প্রিয় কফি কোনটা?"

[facebook]
text = """
পাহাড়ের কফি, আমাদের নিজের।

#কফি #বাংলাদেশ
"""

[youtube]
title = "Coffee in our own hills"
description = """
Coffee grows in our hills too. This is its story.

#coffee #bangladesh
"""
tags = ["coffee", "bangladesh", "hill coffee"]
```

- **YouTube's limits** are checked: the title at most 100 characters, on one line; the description at most 5,000; the tags together at most 500. YouTube counts a tag's length, 2 more for a tag with a space in it, and 1 for each comma between tags. The title and the description may not hold `<` or `>`. We count characters as Python does (code points); how YouTube counts a Bangla title is not proven.
- **A tag never holds a comma.** It is a list, so write two tags, not one with a comma inside; the engine refuses a comma, because YouTube would split it. A tag with only spaces, or an empty list, is refused as well.
- **Blank lines** at the start and end of a text are dropped; the inside stays exactly as written, in any language. A line that starts with `#` is text, as hashtags are.
- **A backslash starts an escape** in a `"..."` or `"""..."""` text (`\n` is a new line, `\"` a quote). A text that needs a real backslash goes in `'''...'''` (three single quotes), which takes everything as it is.
- **The old form** was `post.md`. The engine no longer reads it; when only a `post.md` is there, `reel export` says so and names `post.toml`.

## What validation rejects

- a missing required field, or an unknown field (so typos are caught)
- a scene with both a picture and an image, or with neither
- a field with an empty value
- a cue word that is not in the scene's line, or a cue that is neither a word nor seconds
- a cue that could be read both as seconds and as a word of the line
- a Transition other than `dissolve`
- a Motion line in a picture style whose file does not say `filmed = true`; no style says it now, because there is no motion tool (decision 125)
- a Traveller with fewer than two stops, a stop outside the frame or out of order, or a page with no `[journey]` table
- an Effect that is not one of the four, lacks a part, or has a point outside the frame, or a page with no `[effects]` table
- a Change without a cue or out of order, with a camera move, or beside a Traveller, Effect or Motion, or a page with no `[adapters.picture_changer]`
- an image, traveller or effect file that is not in the video's folder, the page theme or `shared/`
- a profile that does not exist
- no facts, when the profile requires them

## What validation warns about

Taste and lessons learned: a line that is too long to say, too much text on screen, a weak opening,
one picture held too long, characters the font cannot draw. Each warning is a named check in the engine;
the profile turns it on and sets its limit. Rules a script cannot judge go into the studio guide.

## Open points

- Whether the end card is written in the brief or always comes from the profile. Proposal: profile, with an override.
- Field names stay in English, while their values can be in any language.

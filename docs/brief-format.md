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

### Each scene

| Field | Required | Meaning |
|---|---|---|
| Line | yes | what the voice says. Write numbers normally; the engine speaks them as words |
| Mood | no | how the line is said, for example: curious. The voice uses the nearest mood it has |
| Picture **or** Image | yes, one of them | a description to generate, or a file from the video or the shared folder |
| Backup | no | a simpler description, if the first one fails |
| Must show | no | up to 3 yes/no questions the picture must pass |
| Camera | no | for example: slow push in |
| Motion | no | what moves, for example: mist drifts |
| Text | no | label, year or stamp on screen |
| Sound | no | for example: birds |

Anything left out comes from the profile's defaults.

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
- Camera: slow push in
- Motion: mist drifts
- Sound: leaves

## Scene 2
- Line: Most of the coffee we drink still comes from abroad.
- Image: input/ship.jpg
- Text: Mostly imported

## Facts and sources
| Claim | Source | Sure? |
|---|---|---|
| Most coffee is imported | https://example.org/report | yes |
```

## What validation rejects

- a missing required field, or an unknown field (so typos are caught)
- a scene with both a picture and an image, or with neither
- an image file that is not in the video's folder, the page theme or `shared/`
- a profile that does not exist
- no facts, when the profile requires them

## What validation warns about

Taste and lessons learned: a line that is too long to say, too much text on screen, a weak opening,
one picture held too long, characters the font cannot draw. Each warning is a named check in the engine;
the profile turns it on and sets its limit. Rules a script cannot judge go into the studio guide.

## Open points

- Whether the end card is written in the brief or always comes from the profile. Proposal: profile, with an override.
- Field names stay in English, while their values can be in any language.

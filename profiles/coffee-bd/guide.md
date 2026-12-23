# Studio guide: the coffee-bd page

Read all of this before you write. It holds every rule. What to make next, and the facts to make it from, are in
`marketing/` beside this file: read `marketing/README.md` first.

## 1. The page

Coffee Beans Bangladesh: short vertical videos (1080 x 1920) about coffee for people in Bangladesh. The viewer
watches on a phone, in Bangla, for about a minute. The look is one picture style per
video (below), in warm, cosy Bangladeshi places (a home kitchen, a tea stall, a hillside farm, a courtyard). There is no music,
no captions, and no host on screen. A lively voice speaks to the buyer and still tells one small story, and short labels help it.

You write the whole script. The engine makes no creative choices: what you write is what the viewer gets.

**Picture style.** Each style is a file in `styles/`; `ls styles` shows them all. Name one in the front matter,
`style = "clay-miniature"`. Left out, the video is `flat-lantern`, the page's look (README 126). Use another style only
when the user asks for it or agrees to it. Never describe the look in a Picture line: the style adds it.

| Style | Look | Take care |
|---|---|---|
| `flat-lantern` | flat storybook shapes in warm lantern light | the default. It likes to add people with faces: name objects, places and animals, and say what fills the scene |
| `gouache` | hand-painted picture book | the look of the older videos |
| `clay-miniature` | a handmade miniature, almost like a photo | name real materials (glass cup, metal kettle) and everything that must be seen, also the coffee in the dripper. Hands may need several tries; a Backup without hands must not show a kettle pouring by itself |
| `realistic-photo` | a real, everyday photo | best for facts, brewing and farm stories. Say the colour of every liquid: "clear, colourless water" from the kettle, "dark brown coffee" in the cup, or the water may look like coffee. It can pass for real footage, so remind the user to turn on the platform's AI label when posting |

## 2. How to work

1. Pick the video's `id`, for example `12-coffee-and-rain`. Make the folder `videos/<id>/`.
2. Write `videos/<id>/brief.md` in the format of section 6. The folder name must equal the brief's `id`.
3. Run `uv run reel check videos/<id>/brief.md`.
4. Fix every error, and every warning you sensibly can. Run it again. Repeat until it passes.
5. Stop and show the user the brief. Never run `uv run reel make` unless the user asks for it.
6. Never change engine code, a profile or a prompt for one video (README decision 103). Change only the
   files in `videos/<id>/`. If a rule here seems wrong, say so to the user instead.
7. The one exception is the verdict table at the end of this guide (section 7). When the user gives a verdict
   on a video, you add the row. Change nothing else in this file.

An error stops everything: fix it first. A warning is a taste problem: the engine tells you the scene and
the limit. A warning you keep needs a reason that you give the user.

`reel check` tests only some limits (section 5). The others are tested during `reel make`, so you count them
yourself before you stop.

## 3. House rules

Each rule has its lesson number (the table of where each came from is in `lessons.md`).

### One idea per video
- One idea or one hero per video, not a montage (L30).
- Every scene stays on the video's own topic. No general coffee-botany detour to fill the time (L52).
  When the story needs the idea, fold it into a few words of a story line.
- If you have too few facts on the topic, make the video shorter. A 40 second video is fine (L52).

### Facts
- Every fact in the Facts table has a source link. A fact needs a source, not 100% certainty (L52).
- A line must not claim more than its source says: not a different season, place or amount. If the source
  says "about 200", the line says "প্রায় ২০০".
- Word a less sure fact softly in the line ("many people say"). Never make a health claim.

### A picture for each shot
- A new painted picture for every shot. Do not use one picture for most of the video (L01).
- Paint the subject into its scene, with one light and real shadows. Never a thing pasted on a table (L02).
- The subject is big: about a third of the frame or more. Vary the angle like a film: wide, medium, close,
  top (L03).
- Keep one look in the whole video, and never ask for a "simple drawing", an icon, a diagram or a flat page (L81).
  Lantern's shapes are flat, its scenes are not: every shot is a full place with depth and light.
- Lived-in sets: a table sits in a real room, with a few small things around it (spice jars, a plant, a cloth,
  a kettle far behind, a window) that never compete with the subject (L09).
- Say that the picture fills the frame to every edge. Never ask for a "blank" or "empty" top; write "the wall
  and ceiling continue to the very top" (L06).
- People: as few as possible. A person only when the topic needs one: hands only, from behind or far away,
  never a face (L17). Animals in natural colour and adult proportions (L18).
- Print: avoid printed things (open newspapers, books, ad pages). Paint them closed, face down, edge-on or with
  grey wavy lines for words (L80). Never put text, letters or a logo in a picture (L07).
- An object that returns in two or more shots (a jebena, a grinder) is described once, in fixed words, and
  those same words are copied into each picture description. You may add words around them for the shot, but
  not inside them (L85).
- Never write "coffee tree". Coffee grows on a shrub with several slender stems and long side branches with
  cherries along them (L76).
- Show exactly what the line says. If the line says instant granules, write "fine dark instant granules, no
  whole beans" in the picture and add a Must show question for it (L64).
- Do not build a shot on a fine difference of texture or size (coarse, medium and fine grounds). Let a label
  carry that idea (L63).
- A thing that grows or changes is several scenes with matching pictures, each cut or dissolved into the next
  (L12).
- A mechanism topic (how a lock works, a graph) cannot be painted. Only the user supplies such a picture, as an
  `Image` file in `videos/<id>/`. Do not make one up (L11).

### Every shot has life
- Every scene must change: the camera moves (it pushes in by default). A scene with `Camera: still` is held still, so keep it short (L04).
- Split a long line in two scenes so the picture changes halfway. One picture held over 7 seconds is dull. A
  label change is not a picture change (L82).
- Write no `Motion` line: there is no motion tool now, and `reel check` refuses it (README 125). Where the voice tells
  of boiling, pouring or mist, paint the moment itself and let the camera move. A street or a shopfront gets a slow
  camera push (L65).
- Camera moves are slow and gentle (more under Camera moves). Dissolve only between calm, different places. Use a hard cut (leave out
  Transition) between the two halves of a split line, and between two views of the same thing (L05).

### Camera moves
- The line decides the move. If you cannot say why the camera goes that way, leave `Camera` out (L14).
- A reel has 3 or 4 special moves, at most 1 of them a `crane`. Every other scene pushes in or is still.
- One move in a scene. The important thing stays in view the whole time, away from the title and the labels.
- The Picture text must suit the move: for `tilt up`, something worth seeing at the bottom and at the top; for a
  pan, at the left and at the right.
- The last scene, the follow call, stays `still`.

| `Camera` | Use it when the line | Example |
|---|---|---|
| `slow push in` | says "look closer", or holds a secret or a feeling | one bean, a worried face |
| `pull back` | surprises by how big or how lonely something is | one cup, then the whole empty table |
| `pan left`, `pan right` | tells of a journey, a row, or before and after | a ship crossing, a line of baskets |
| `tilt up` | is about height, growth, pride or hope | from the roots to the top of the coffee shrub |
| `tilt down` | is about falling or pouring, or finds the cause | from the steam down to the cup |
| `crane` (rises while pulling back) | opens a place, or ends a story | the hill garden at dawn |
| `still` | is short, or is the follow call | the lantern |

What a move cannot do:

| Limit | What it means for the brief |
|---|---|
| A painting is flat | The camera slides over it. Near and far things do not move apart. Do not ask for depth |
| A slide zooms in first | A tilt shows more change than a pan |
| A pan zooms in first too | A row as wide as the picture is cut at the frame's edge (07-camera-test, scene 4). Give a pan a row narrower than the picture |
| The first second moves less | A soft, plain painting may move little in the first second (measured in T13.4) |

### Picture questions (Must show)
- A question is short, about one thing, and says exactly what it means (L68): "Is it a shrub with several slender
  stems?" (L69). The checker reads a long question badly: two things need two questions.
- Never ask for a count (L69), a camera effect such as blur (L61), a fine shape such as oval (L73), or empty
  space (L83). The checker is a small model that judges like a viewer for five seconds.
- Ask only about what must be there. Two questions are usually enough.

### The hook (scene 1)
- The viewer sees and hears scene 1 first. The picture is complete on the first frame: the subject fills about
  40% of the frame, and its calm area for the title is at most the top quarter (L83, L16).
- Something moves in the first second: the default push-in is enough.
- The title already shows at the start. Scene 1 is best with no label (L16, L83). If you add one, make it
  one short label: it shows together with the title. The engine does not check that they fit together, so
  look at the preview if the user asks for a build.
- The title is five words or fewer, in a colour that contrasts with its calm area (L16, L20).
- The voice starts at once. Never use a library picture for scene 1 (L77).

### Labels and text on screen
- A label is short. Cue it early: never on the last words of a line (L32). It must show long enough to read.
- A label sits on calm space. A year or a stamp must not cover the thing it is about (L82).
- A label shown with a soft dissolve into a short scene is hidden. A scene under 3 seconds comes in with a
  hard cut (L33).
- Use only characters the font draws. `reel check` warns about any character of the title or a label that the
  font cannot draw (B05, L75), so you can try one and read the warning. Verified with the real renderer on this
  page's font: Bangla digits, ASCII digits, `. , ! ? - : ; ( ) %`, the danda `।`, the en dash, the em dash,
  the taka sign `৳`, quotes, `/ + &` and `…` are drawn. An arrow and an emoji are not.
- `reel check` also warns when one word of the title or a label is too wide for the screen and would run off
  its line.

### Sound
- No music, ever (L31). Sound effects are quiet.
- `Sound` needs a file named `sounds/<name>.wav`. This page has none yet, so leave `Sound` out.

### Library pictures
- Reuse a library picture first when one fits, but at most 3 in a video, and never in scene 1 (L77).
- The page and `shared/` hold no library pictures yet, so write `Picture` for every scene.
  Use `Image` only for a file the user has put in `videos/<id>/`.

## 4. Spoken Bangla

- Voice lines, the title and the labels are Bangla, as people talk, not as they write (L53, L54).
- Write the everyday spoken standard of Bangladesh: active verbs that name who acts, not "…করা হয়". Use
  Bangladesh forms, not Kolkata or old ones (বিনসহ not বিনসুদ্ধ, পানি not জল).
- Everyday English words are fine in Bangla letters (গ্রাইন্ডার, ব্লেন্ডার). Deliberate repetition for
  emphasis is good.
- No bookish words (সংগ্রহ করা হয় → খুঁজে তোলা হয়). No word repeated within about 10 seconds. No chain of
  তারপর / এরপর. No line that says one idea twice.
- Moods this page offers: excited, curious, warm, thoughtful, calm, serious, worried, playful.
  Eight words make only four deliveries (playful sounds like excited, calm like warm, serious and worried like thoughtful), so vary the delivery, not just the word.
- The first line is energetic (excited or curious). Few lines are calm or thoughtful: the voice sells, it does
  not narrate. Vary the Mood. Never the same mood four times in a row.
- Pace: about 100 to 110 voice words make 55 to 60 seconds (L34), so about 1.8 words a second with the
  pauses. That is the old coffee voice; the new voice is measured only at `reel make`. So 7 seconds is about
  12 words and 4.5 seconds is about 8. Aim at 8 to 12 words a line. The engine allows up to 22, but a longer
  line is a long held picture: split it into two scenes.
- The engine does not count the whole video's words. Count them yourself: the total is about 100 to 110 (L34).
- Numbers: write them normally, in Bangla digits (২০২৮, ৩৫০ টাকা). The engine turns them into spoken words.
  Never spell a number out yourself. Give the real number when the facts allow it, softly ("প্রায়").
- A cue is a whole word of the line, written as the line writes it. A number with a suffix is one word:
  for `২০০টা` cue `@ ২০০টা`, never `@ ২০০`. A number alone is `@ ৩৫০`. When in doubt, cue a plain
  neighbouring word. `reel check` rejects a cue that is not a word of the line.
- Text on screen (labels, years, the title) keeps its digits.
- English: picture descriptions, Backup, Must show and Motion are written in English, because the painter and
  the checker read English and the word lists below are English. Field names stay English too.

## 5. The limits the engine checks

Write inside these first time. They come from `settings.toml`.

**`reel check` shows these.** It warns when you cross one:

| What | Limit |
|---|---|
| Words in one voice line | 8 to 22 (aim at 8 to 12, section 4) |
| Words in the title | at most 5 |
| Scenes (shots) in the video | 10 to 12 |
| Labels in one scene | at most 3 (none is fine) |
| Must show questions in one scene | at most 3 |
| Scenes with a Motion line | none |
| Scenes with a special move (pull back, pan, tilt, crane) | at most 4 |
| Scenes with a crane | at most 1 |
| A pan or tilt straight after its opposite (pan left, pan right; tilt up, tilt down) | warned |
| Library pictures (`Image` from theme or shared) | at most 3, never scene 1 |
| Every painted picture | needs a Backup |
| Label text colour against its pill | already good: do not worry |

**Checked only during `reel make`: count these yourself before you stop.** `reel check` does not show them:

| What | Limit | How to keep it |
|---|---|---|
| Scenes whose camera moves (zoom or slide) | at most 11 | The default camera pushes in. A `Camera: still` scene does not move. Count the others |
| One picture held over scenes | at most 7 seconds | Lines of 8 to 12 words (section 4); split a longer one |
| Nothing changing (no camera move, no Motion) | at most 4.5 seconds | A `Camera: still` scene needs a line of about 8 words or fewer. Better: let it move |
| Same picture file in a video | at most 3 times, and 2 scenes in a row | Every `Picture` is a new painting, so this only matters for a repeated `Image` |
| A label on screen | at least 2 seconds, and it starts at least 0.5 seconds before the line's last word ends | Cue it on an early word of the line, or leave the cue out |
| A scene under 3 seconds | comes in with a cut, not a dissolve | Lines of 8 words or more are longer than that |
| Sound effects in one scene / loudest | at most 3 / level 0.6 | Leave `Sound` out |
| The video's length | at most 80 seconds | 100 to 110 voice words |

Words the engine flags. Each word list is English, and each is searched only in the fields named here:

- Flagged words (`coffee tree`): in `Picture` and `Backup`, also inside longer words. A warning.
- Printed words (`text`, `logo`, `letters`, `newspaper`, `book`, `sign`): in `Picture` and `Backup`, also inside
  longer words, so "design", "context" and "textured" are caught. Describe the look in other words. A warning.
- Question words (`how many`, `blur`, `oval`, `empty`): in `Must show`, also inside longer words. A warning.
- People words (`person`, `people`, `man`, `woman`, `hand`, `face`, `child`): in `Picture` and `Backup`, only
  of a scene with a `Motion` line, and a word that starts with one is caught ("many", "manual", "handful",
  "faces", "childhood"). This is an error, not a warning. The `Motion` line itself is not searched.

The engine also checks the finished video (hook, frozen pictures, black frames, empty frames). You cannot
check those from a brief. A full first frame, big subject, no blank area and something moving prevent them.

## 6. The brief

A brief is Markdown with TOML front matter. Copy the template, keep the field names exactly (an unknown or
misspelled field is an error), and fill in the values. Every scene needs a Line, and one of Picture or Image.

| Field | Write |
|---|---|
| `Line` | what the voice says, in spoken Bangla, 8 to 22 words |
| `Mood` | one word from the list in section 4, for how it is said (excited, curious, warm). Optional |
| `Picture` | an English description for the painter. Subject big, setting named, light named. Do not repeat the style: the page adds it. Optional if `Image` |
| `Image` | a file in `videos/<id>/`, instead of Picture. Optional |
| `Backup` | a simpler English description. Needed for every Picture |
| `Must show` | an English yes/no question the picture must pass. Repeat the line for more. Optional |
| `Camera` | `slow push in`, `still`, `pull back`, `pan left`, `pan right`, `tilt up`, `tilt down` or `crane`. Left out, the scene pushes in. See Camera moves |
| `Motion` | Leave it out: there is no motion tool (README 125) |
| `Text` | a Bangla label, with an optional cue (`@ word` or `@ 0.2s`). Repeat the line for more |
| `Sound` | not used on this page yet |
| `Transition` | `dissolve`. Left out, a hard cut |

The Facts table lists each claim, its link and how sure it is. The `Sure?` column is words such as `yes`,
`mostly` or `not sure`. The example links are only the format: use real links.

<!-- brief-template:start -->
```markdown
+++
schema = 1
id = "12-hill-coffee"
profile = "coffee-bd"
title = "আমাদের পাহাড়ের কফি"
+++

## Scene 1
- Line: পাহাড়ের কোলে এখন কফি পাকার সময়, আর সকালের কুয়াশা এখনো নামেনি।
- Mood: excited
- Picture: A coffee branch heavy with ripe red cherries, big in front, misty green hills behind, soft morning light
- Backup: Red coffee cherries on one green branch, soft green background
- Must show: Is there a coffee branch with red cherries in front?
- Text: কফির মৌসুম

## Scene 2
- Line: আমরা যে কফি খাই, তার প্রায় সবটাই আসে বিদেশ থেকে।
- Mood: curious
- Picture: A cosy Bangladeshi tea stall counter, a steaming cup of coffee in the foreground, a window behind
- Backup: One steaming cup of coffee on a wooden table, a warm window behind
- Must show: Is there a steaming cup of coffee in front?
- Camera: slow push in
- Text: প্রায় সবই আমদানি @ সবটাই
- Transition: dissolve

## Scene 3
- Line: সবুজ ঝোপের ডালে ডালে সারি সারি লাল ফল, এক ডালেই প্রায় ২০০টা।
- Mood: warm
- Picture: Close view of a coffee shrub branch with clusters of red cherries along it, green leaves, morning light
- Backup: One coffee branch with a few red cherries, plain green background
- Must show: Is there a coffee branch with cherries along it?
- Must show: Are the cherries red?
- Text: ডালে ২০০টা ফল

## Facts and sources
| Claim | Source | Sure? |
|---|---|---|
| Most coffee drunk in Bangladesh is imported | https://example.org/imports | mostly |
| A branch can carry about 200 cherries | https://example.org/branch | not sure |
```
<!-- brief-template:end -->

This template has three scenes to show the format. Yours has 10 to 12, each with its own Picture, Backup and
Must show. About 100 to 110 voice words in all.

## 7. Verdicts

When the user gives a verdict on a video, you add one row. This table is the only part of this guide, and of
the profile, that you may change. Write the date, the video, what the user said in their own words, and
what the next brief does differently because of it. Read this table before you write the next brief (L51). The
engine never reads it.

| Date | Video | Owner's verdict | What the next brief does differently |
|---|---|---|---|
| 2026-12-05 | instant-step v1 | "its much more lower quality than our test reels … Graphics, cinematography is really poor" | a picture made for each shot, the subject big and painted into its scene (L01, L02, L03) |
| 2026-12-05 | caffeine-painted-sample | "flat looks better than this" | mechanism topics use an `Image` the user supplies (L11) |
| 2026-12-05 | instant-step | "Much better" | the bar to keep: one painting per shot, lived-in rooms |
| 2026-12-05 | elephant-coffee | "Much improved. But why show 'coffee is a fruit, two seeds, the seed is the bean'? It's not relevant; use a relevant elephant fact instead" | every scene stays on the topic; no general botany to fill length (L52) |
| 2026-12-05 | 02-elephant-coffee | "Liked the video but the Bangla script needs improvement" | spoken Bangla, as people talk, not as they write (L53, L54) |
| 2026-12-06 | 11-hill-coffee (v1) | "I am really impressed the level of details in the picture" · "The visual and story telling is good as well as camera movement. This a perfect example of a quality reels." | keep: a full painted shot per line, long literal descriptions, slow camera moves |
| 2026-12-06 | 11-hill-coffee (v2, kept as the approved reference) | "I want to keep it. It does not need to be pixel perfect. We can not afford that in such as small machine." | good enough is good enough: do not chase tiny flaws a viewer would not see |
| 2026-12-18 | gate5-fresh-beans (build 1) | "Bangla voice is perfect for BBC podcast or some kind of story telling not marketing." | open with energy and speak to the buyer; use livelier moods (excited, curious, playful), few calm or thoughtful lines |
| 2026-12-19 | gate5-fresh-beans (build 2, Liam) | "Yes it looks great" | keep: an excited opening and a mix of moods, one painted style, no people |
| 2026-12-20 | 01-bitter-coffee (build 1, `realistic-photo`) | "It works" | keep: real materials named, "clear, colourless water", one hand at most. Use a hard cut when a label must not show over the picture before it; an empty jug until the coffee is brewed |
| 2026-12-22 | gate5-fresh-beans (build 4, Rahat) | "Sounds great. Next" | keep: one Rahat take per reel, hard cuts between scenes, two labels cued early on the same word |
| 2026-12-22 | 11-hill-coffee (build 1, `flat-lantern`, Rahat) | "Great liked it." | keep: the lantern look, one person's story in the middle, a warm last line before the follow. Cue a last label earlier: two showed under 2 s |
| 2026-12-22 | 01-instant-step (build 1, `flat-lantern`, Rahat) | "Good next please"; of the script: "Thats much better" | keep: a reel that asks people to switch is built on one fact they can check themselves, shown as one plain picture |
| 2026-12-23 | 07-camera-test (build 1, beside 07-coffee-height-myth) | "Camera test 1 looks better" | keep: 3 or 4 special moves, each with a reason in its line (tilt up for growth, tilt down to find the cause, a pan along a row, a crane to end the story); every other scene pushes in; the follow call still |

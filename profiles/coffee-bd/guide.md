# Studio guide: the coffee-bd page

Read all of this before you write. It holds every rule. What to make next, and the facts to make it from, are in
`marketing/` beside this file: read `marketing/README.md` first.

## 1. The page

Coffee Beans Bangladesh: short vertical videos (1080 x 1920) about coffee for people in Bangladesh. The viewer
watches on a phone, in Bangla, for about a minute. The look is one picture style per
video (below), in warm light, set wherever and whenever its story happens (a Dhaka kitchen, an Istanbul coffeehouse, a forest before there were people). There is no music,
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
- Keep one look in the whole video, and never ask the painter for a "simple drawing", an icon, a diagram or a flat page (L81).
  Lantern's shapes are flat, its scenes are not: every shot is a full place with depth and light.
- **First decide where and when each line happens: the place, the era, the culture. Then write it in the `Picture` line** (README 136). The page's prompt
  adds no place, country or culture of its own: what you do not write, the painter guesses. The viewers are in Bangladesh, but not every reel is set there
  (the owner, 25 Dec): the story decides. When a scene is in Bangladesh, say so: "a Bangladeshi home kitchen". Name what fills the background too: "giant tree ferns and mossy old trees behind,
  to the very top" for a forest 6 lakh years ago, "a Dhaka kitchen with a steel sink and a gas stove behind" for today. Things from another time or
  place never appear. Say it in the picture, do not add a `Must show` question for it.
- Lived-in sets (only where people live): a table sits in a real room, with a few small things around it (spice jars, a plant, a cloth,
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
- A mechanism topic (how a lock works, a graph) cannot be painted. It needs a supplied `Image` file in `videos/<id>/input/`,
  from the user or made by an agent from a trusted source (next section). Do not make one up (L11).

### Which kind of picture
The line decides the kind of picture. First ask: can one painted moment show this line? If yes, paint it. If not, read down the
table and take the first row that fits (README 130).

| Kind | Use it when the line | Not when | How |
|---|---|---|---|
| inside view | tells what is hidden inside a thing | the outside already explains it | one real thing cut open, very big. Try one painting; if it comes out wrong, an `Image` |
| travel drawing | follows one thing on its way from place to place | a place is only named: paint the place | old paper with one big thing for each stop, and a small cup that travels between them: `Traveller` and 2 or 3 `Stop` lines (section 6). Not a real map |
| steps | tells an order, or "this causes that" | the order does not matter | one scene for each step, or a row of 3 or 4 things |
| comparison | sets two things, or two times, against each other | the difference is too fine to see on a phone (L63) | two big things, both whole in the frame. Before and after: two matching scenes |
| amount | has a number that surprises | the number is a small detail: a label is enough | real things showing the size, the digits in a label. An exact count is an `Image` |
| painted scene | does anything else | | the default. Close-ups, old objects and metaphors are painted scenes |

- A special picture must show something the voice does not already say. If it only repeats the line, paint the scene.
- No real-geography maps. One was tried and refused: "It does not add any value", "Its not a geography lession" (section 7). For a journey, use a travel drawing, or paint the thing that travels.
- Use 0 to 2 special pictures in a reel. There is no minimum: a reel of painted scenes is good.
- Every kind keeps the reel's look: the same colours, warm light and depth.
- Never bend a line, or invent a fact, to fit a picture.
- If a wrong picture would teach something false (an inside view, an exact count), supply it from a trusted source and put that source in the
  Facts table. The engine does not check an `Image`: look at it before you hand over the brief.
- Tell the user each special picture and its reason in one line. Do not ask about it.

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
- A reel has 1 to 4 special moves, each only with a reason in its line, at most 1 of them a `crane`. Every other scene pushes in or is still.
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

### Effects
In a few scenes one small thing happens inside the picture, just as the voice says it (README 132). The line decides: no reason, no effect.

| Effect | Use it when the line | How |
|---|---|---|
| `light` | reveals a place, or something begins | the picture is dark, then its lamps light it. One point for each lamp in the painting, and the word that wakes them |
| `arrives` | gathers people or things, counts a few, or names the thing the line has waited for | `travellers/small-cup.png` lands on its word. The painting must leave the place empty |
| `steam` | shows something hot, close up | a point and a width, and a word when it starts at a moment (`steam @ ফুটলে`). Ask the painter for "no steam", or there are two |
| `rain` | is set on a rainy day | the corners of the window or the sky, in order |
| a travelling cup | follows a journey | `Traveller` and `Stop` (section 6) |

- At most 5 scenes of a reel, and one kind in a scene. Never on the first or the last scene only to decorate.
- **Before the painting exists, plan it without points**: `- Effect: steam`, `- Effect: light @ word`. Let the `Picture` line leave room for it: "no steam",
  "the tray completely bare", lamps that are big enough to see.
- **After the pictures are painted, set the points.** The user paints first with `uv run reel make videos/<id>/brief.md --pictures-only` (README 141; an agent never runs it unasked): it needs no voice take, and its last lines name each scene whose effects need places and the picture file to look at. A full `reel make` that was run before names them too. Open the scene's painting in `videos/<id>/pictures/`. When a scene has several (`scene-N-1`, `scene-N-2`), the video uses
  the one that the scene's `pictures` record in `job.json` names as `result`. Find the lamp, cup or window, and multiply its x and y by 1.2
  (the painting is 896 wide, the frame 1080). Steam starts at the coffee's surface, never at a lid; an arriving cup's point is its foot; a cup is about as wide as the
  painted cups near it, or a third of a pot; its width is the whole file's, handle included. Then make the voice take, and run `reel make` once: after `--pictures-only` it paints nothing again; after an earlier full build only the video is drawn again.
- **Steam:** as wide as a third of a pot or most of a cup; it rises about 2.6 times its width. It is pale cream, so put it where something darker is behind it.
- **The camera zooms, the labels do not.** Points are on the frame before the zoom; on screen a thing sits up to 1.25 times further from the middle. Leave
  room for that below a label and at the edges.
- `small-cup.png` has its own still steam: never add `steam` to it.
- **Then look at the frames** (`videos/<id>/work/frames/`, 30 a second): is each effect on its thing, clear of the labels?
- The painting itself is never bent or stretched: "Current video effect is useless" (6 Dec).

### A scene that changes in steps (README 134)
A scene may hold two or three pictures one after another: the place stays the same and one thing in it changes, as the voice tells it.

- **The owner's rule: do not overuse it** ("Do not overuse", "this is the rule", 25 Dec). Most scenes are one picture. A reel with none is normal: never add one to fill a
  number. One is enough ("A simple improvement is better.", 25 Dec); at most 2 in a reel, never two in a row.
- Only when the line itself tells of the change: beans darken, grounds sink, a pot fills and boils, leaves fall.
- **The camera holds still** ("no camera movement", 25 Dec): leave `Camera` out, or write `still`. No Effect or Traveller in it.
- `Picture` is the **first** state, and its `Must show` questions are about that state. Each `Change` is one plain English sentence of what is seen when it is done,
  measured from the first picture: `- Change: The glass mug is full of brown coffee @ ঢালুন`. Once or twice in a scene.
- The change must be big enough to see on a phone: a colour, an amount, something there or gone. Tiny things (buds that open) fail, clear water in a steel pot cannot be seen, and a vague word fails too: write
  "a black layer of grounds in the lowest quarter of the bowl", not "the grounds sink" (and "a thick layer" filled most of the bowl).
- Do not move a thing to another place: the painter gets its size and place wrong.
- Each picture shows for at least 1 second. The voice says about two words a second: leave two or three words before the first cue, between two cues and after the last one.
- A worked example, from `14-dark-roast-caffeine` (every change passed at the first try). The first picture is simple and close, seen a little from above, and shows nothing of what comes later:

  ```markdown
  - Line: বিন শুরুতে থাকে সবুজ, রোস্টের আগুনে হয় বাদামি, তারপর কালো।
  - Picture: A wide round black iron pan full to the rim with pale green raw coffee beans, seen a little from above, very big in the lower half of the frame, ... no steam, no smoke, no people
  - Must show: Are there green beans in a pan?
  - Change: All the coffee beans in the pan are light brown, not green @ আগুনে
  - Change: All the coffee beans in the pan are nearly black and shiny, and a little thin smoke rises from them @ তারপর
  ```

- In a brief that exists already: rewrite `Picture`, `Backup` and `Must show` to the first state, and take `Camera`, `Effect` and `Traveller` out of the scene. The `Line` stays, so a voice take stays good.
- When the report names a scene under "changes", no try passed and the closest one is in the video. Say the change bigger and plainer, or take that `Change` out. Do not run the same words again.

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
- The page has six common ones: `pour`, `rain`, `cup`, `page`, `fire`, `birds`, and for roasting beans the cracks `ogl-pop8` and `ogl-fire-crackle` (`theme/sounds/SOURCES.md`). Use one only when the picture shows that thing and the scene needs it;
  most scenes have none. The owner: "We does not need a lot of sound effect just few common one" (24 Dec).
- A sound ends with its scene. Cue it on the word, or on the moment the thing is seen: give a landing cup's sound the same word as the cup,
  and it is heard as the cup lands.
- About 2 to 4 scenes of a reel have a sound. When the line itself says the action ("pour slowly"), change the `Picture` so it shows it, then add the sound.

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
| Scenes with a `Change` / in a row / changes in one scene | at most 2 / 1 / 2 (none is normal) |
| A reel with no `Effect`, `Traveller`, `Change` or `Sound` at all | a reminder: does any line ask for one? If none does, keep the reel calm and say so. Never add one to silence it |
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
| Sound effects in one scene / loudest | at most 3 / level 0.6 | Few, and quiet |
| Scenes with an effect or a Traveller / kinds in one scene | at most 5 / 1 | See Effects |
| Each picture of a scene with a `Change` | at least 1 second | Leave 3 words or more between two cues, and after the last one |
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
| `Sound` | `pour`, `rain`, `cup`, `page`, `fire`, `birds`, or for roasting beans `ogl-pop8` or `ogl-fire-crackle`, with an optional cue. Only when the scene needs it |
| `Effect` | `light (x, y) (x, y) @ word`, `arrives travellers/small-cup.png (x, y, width) @ word`, `steam (x, y, width)` or `rain (x, y) (x, y) (x, y)`. Repeat the line for more of the same kind |
| `Traveller` | a small see-through picture that travels over the scene's picture: `travellers/cup.png` is in the page theme. The camera then holds still. Optional |
| `Stop` | with a Traveller, 2 or 3 of these: a Bangla name, the point it stands on in pixels of the 1080x1920 frame, and the word that brings it there: `মিশর (420, 1000) @ মিশর`. The name shows just below the point; it counts as a label. Look at the painted picture first, then set the points on its empty paper |
| `Change` | rarely: what is different in the scene's next picture, in English, and the word where it appears. See A scene that changes in steps |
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
| 2026-12-24 | coffeehouse-map-test (build 1, a route map in scene 2, beside coffeehouse) | "The map is terribly failed" · "It does not add any value" · "Its not a geography lession" · "Some kind of other drawing like on the very fast coffee house" | no real-geography maps. A special picture must show something the voice does not already say; else a painted scene |
| 2026-12-24 | coffeehouse-map-test (build 4, a cup travels over old paper in scene 2) | "That moving cup is much better" | keep: for a journey, one thing to follow, a big picture for each stop with its name under it, no real map |
| 2026-12-24 | coffeehouse-effects-test (build 3: a travelling cup, pouring with steam, landing cups, lanterns that light, rain, quiet sounds) | "I liked the improvement" | the direction is right: small effects tied to the line. No single effect or sound judged yet, so they stay on trial |
| 2026-12-24 | 16-effects-test (build 2, beside 16-coffee-without-machine: fire, steam on "boil", pouring, one cup landing; planned and placed by `coffee-director`) | "I liked it." | keep: 2 to 5 scenes with an effect or a sound, each asked for by its line. Effects are no longer on trial |
| 2026-12-25 | 16-changes-test (build 2, beside 16-coffee-without-machine: grounds sink in 3 held pictures, a pot boils in 2, the camera still) | "yes" (asked if it stays); of the idea: "That much better and realistic to produce" | a scene may change in steps, but "Do not overuse": at most 2 in a reel, none is normal, no camera movement in it |
| 2026-12-25 | 14-dark-roast-caffeine (build 2, scene 2 only: a pan of beans turns green, brown, black in 3 held pictures; built by the owner) | "Looks good for me. A simple improvement is better." | keep: one changing scene in a reel is enough, one plain thing that changes, everything else as it was |
| 2026-12-25 | 18-arabica-parents (build 1; then the new pictures of build 2, seen before the video was finished) | Build 1: "6 lac years ago where no human there so how come scenes has coffee house or house at all". The new pictures: "much more better and on topic" | decide the place, era and culture of each line first and write them in `Picture`, the background too; the page's prompt no longer names a kitchen, stall or courtyard (README 136) |
| 2026-12-25 | 18-arabica-parents (build 2, the finished video: every picture repainted, no effect, sound or changing scene) | "Looks great" | keep: the right place and era in every picture; a calm reel can be a good one, so the reminder of README 135 may be left unanswered |

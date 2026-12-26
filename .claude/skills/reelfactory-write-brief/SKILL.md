---
name: reelfactory-write-brief
description: Write the brief for a new reel and prove it passes `reel check`. Use when the user asks for a new video, reel or brief for a page, for example the coffee-bd page.
---

# Writing a brief for a new reel

The page's own rules are in `profiles/<page>/guide.md` (for the Bangla coffee page: `profiles/coffee-bd/guide.md`).
Read all of it first. It holds the house rules, the limits the engine checks, the language rules, the brief
template and the verdict table. Do not rely on memory of another page.

1. Pick the `id` (for example `12-hill-coffee`) and make `videos/<id>/`. The folder name equals the brief's `id`.
2. Write `videos/<id>/brief.md` from the template in the guide. Facts need real source links.
3. Run `uv run reel check videos/<id>/brief.md`. Fix every error and every warning you sensibly can, and run it
   again until it passes. Tell the user about any warning you keep, and why.
   `no_effect_change_or_sound` is only a reminder: read the lines once more, and if none asks for an effect, a change or a sound, keep it and say so.
4. Stop and show the user the brief, with one line for each special picture and why its line needs it (the guide's "Which kind of picture"). When the page has a `[voice_take]` table (coffee-bd), tell them the next step is the
   voice: `uv run reel script videos/<id>/brief.md | pbcopy`, one take on the website, saved as `videos/<id>/input/voice.mp3`. The page's pictures can be painted before the take with `uv run reel make videos/<id>/brief.md --pictures-only` (README 141). Run `uv run reel make`, with or without that option, only when the user asks for it.
5. Effects and sounds (only a page with an `[effects]` table; the guide's "Effects" and "Sound"): plan them in step 2, without points. After the user's
   `reel make --pictures-only` (the page has a voice take, so painting first is possible) its last lines name each scene whose effects have no places yet, with the picture file; after a full
   `reel make` the report names them. Look at that scene's painting, write the points in the brief, run `reel check`, and then the user's `reel make` builds once: nothing is painted again. Then look at a few frames of each effect and correct a point that is off.
6. A scene that changes in steps (`Change`, only a page with `[adapters.picture_changer]`; the guide has the rules): do not overuse it. Most reels need none, one is enough. Use it
   only when the line itself tells of the change, and tell the user which scene and why. Write it like the guide's worked example: `Picture` is the first state, the camera is still.
   To add one to a brief that exists, change only that scene and keep its `Line`: a voice take stays good. If the video was built before, copy the old `brief.md` and the
   scene's painting to `videos/<id>/before-change/` first. After `reel make`, a scene the report names under "changes" needs plainer words or loses that `Change`.

Never change engine code, a profile or a prompt for one reel (README decision 103). Work through our commands
only; call no tool by hand. The one profile file you may change is the verdict table at the end of the guide:
when the user gives a verdict on a video, add the row (date, video, the verdict in their words, what the next
brief does differently). Change nothing else in the guide.

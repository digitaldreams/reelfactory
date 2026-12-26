# coffee-bd: what to make, and from which facts

Copied from the old coffee project on 22 Dec 2026 (README decision 126). This is the living copy: change it here.

| File | What it is |
|---|---|
| `reels-100-plan.md` | the plan. §0 is the line-up and the posting order; 71 reels planned, 29 slots open on purpose |
| `campaigns/` | the briefs written for positions 1 to 12, and the practice reels |
| `research/fact-bank.md` | every fact, with its number (F001 to F1835), source and status |
| `research/fact-bank-index.md` | the same facts in short form, to choose from |
| `research/facts-to-check.md` | the open questions of each planned reel |
| `taste.md` | what the owner likes, in the owner's own words, and how well the coffee-director guesses it |
| `business.md` | what the owner confirmed about the business |
| `calendar.md`, `reels-100-check.md` | the old status list, and why each reel was kept or cut |

## Production order (22 Dec 2026)

Pilot: position 11, hill coffee (its harvest line is true only until January). Then positions 1 to 10, then 12.
Positions 3 (caffeine myth) and 10 (three enemies) are done: the owner counts the old videos in `archive/coffee-reels/` (23 Dec 2026). Do not make them again.
The other written briefs are in `videos/`. `uv run reel status` shows which reels are built; a "not started" one waits for its voice take (not 03, see above). Positions 22, 30, 35 and 37 are open: the owner picks the topics.
On 25 Dec 2026 the owner agreed to cut 10 briefs down to one idea each: 35 and 37 were dropped, 30 was joined into 31, and 23, 40, 41, 42, 43 and 49 were rewritten.
The old briefs are in `archive/briefs-before-rewrite/`. Left free for a reel of their own: the coffee-fuel pickup (old 40), Germany's fake coffee (old 43), cherry-husk tea (old 49), Vietnam's farming story (old 42).
Position 28 leaves out Charles II (plan ID 101), to keep one idea in the reel; he is free for a reel of his own.
Plan ID 28 (Ramadan headache) goes out just before Ramadan, about 8 February 2027. Two reels a week.
After 12 posts, compare the series on 3-second views, shares and follows, then fill 5 open slots.

## Facts

- Before a brief is written, open the source of every fact it uses. No source that opens, no fact in the script.
- Write the result in the fact's own row in `fact-bank.md`: fix the text, link or status, and add
  `checked <date>` to its Note. When the fact, number or status changes, change its line in `fact-bank-index.md` too.
- Never renumber: the plan and the briefs point to the F numbers. A new fact gets the next free number.
- Only ✅ is said as plain fact. 🟡 is «একটি গবেষণায় দেখা গেছে…», 📜 is «বলা হয়…». ⚠️ needs a check first. ❌ is never used.

## Out of date in the old files

The guide (`../guide.md`) wins wherever they differ.

- Looks: every reel is `flat-lantern` now. "Flat" and "painted" no longer mean anything.
- Moving scenes and moving paintings: there is no motion tool. Use the camera and hard cuts.
- Tools and agents (`plan_reel.py`, `produce.py`, `merge.py`, coffee-expert, coffee-reels) and the local voice: they stayed in the old project.
- "Built" in `calendar.md` means an old video in `archive/coffee-reels/`, not a reel made here.

# Research → 100 Reels: plan

Goal (owner, 4 Dec 2026): a deep, trustworthy research base that can carry the next 100 Reels.
Rule: only valid, authentic sources; every fact traceable to a link.

## Step 1. Research (done 4 Dec; the 4 thin files had a Haiku second pass the same day)

| # | File in `marketing/research/` | Status |
|---|---|---|
| 1 | `reports/Coffee magazine articles study.md` (+ 7 notes files in `research_notes/`): magazines, science and health, storytelling, Asia and Bangladesh, culture, economics, workers and trade | done, 20 Reel ideas |
| 2 | `coffee-machines-and-ingredients.md` | done |
| 3 | `expensive-coffees.md` (elephant coffee, kopi luwak, Geisha record) | done |
| 4 | `strange-but-true-coffee.md` | done |
| 5 | `how-instant-coffee-is-made.md` | done |
| 6 | `milk-and-sugar-in-coffee.md` | done on Haiku: all 9 sections, 8 Reel ideas, 🟢/🟡/🔴 ratings. Several numbers snippet-only (USDA, WHO wording, sachet sugar), and some studies have industry funding; see its facts-to-check list |
| 7 | `coffee-and-prosperity.md` | done on Haiku, thin: search rate-limited. Costa Rica, Brazil, Colombia, Vietnam, Rwanda, Ethiopia, Thailand and Bangladesh covered; [gap] items (Colombia levy spending, Uganda, Kenya, Nepal, India jobs, UK/Asia café markets, Dhaka cafés, 2001/2018 crashes) need a second pass |
| 8 | `life-of-coffee-workers.md` | done |
| 9 | `coffee-cultivation-bangladesh.md` | done |
| 10 | `body-and-mind.md` (gastric myths, caffeine, sleep, study, exercise, genes) | done |
| 11 | `bengal-culture.md` (tea nation, Kolkata Coffee House adda, Sufis and Ramadan, cold coffee) | done on Haiku, thin: search quota ran out after ~14 searches. Re-run a second pass in a new session for Smithsonian, Aramco World, Atlas Obscura, Scroll.in, Anandabazar, BBC Bengali, Telegraph India, The Hindu, Bengali films and books |
| 12 | `bean-to-roast-science.md` (processing, roasting chemistry, cupping, flavour) | done on Haiku, thin: mostly snippet-only. Washed/natural/honey steps unsourced; first-crack temperature and weight loss unconfirmed. Second pass needed (SCA, Coffee ad Astra, WCR) |
| 13 | `coffee-at-home.md` (bag label, humid storage, brewing basics, grinders, cost per cup) | done on Haiku, thin: search rate-limited after 6 queries. 16 Reel ideas, recipes, cost-per-cup template (owner fills prices). No Bangladesh humidity source; valve bags and nitrogen not researched. Second pass needed |
| 14 | `planet-and-future.md` (waste, nature, future of coffee, Bangladesh's hills) | done on Haiku: 15 Reel ideas, 27 facts to check. No global by-product tonnage; no suitability study for the Chittagong Hill Tracts |

## Step 2. Fact bank → `fact-bank.md`: BUILT 4 Dec

**Second pass (4 Dec, Haiku, ≤12 searches each):** bengal-culture, bean-to-roast-science, coffee-at-home and
coffee-and-prosperity were edited in place; each now opens with a "Second pass (4 Dec 2026)" section listing what was
confirmed, corrected, added and still missing. Notable corrections: Bandarban is 850 ha (UNB/DAE, Mar 2025), and the
"41 t on 436 ha" figure is not in that source; Dhaka café growth "56%" is a ten-year average; the 196 °C first-crack
figure has no valid source. Gaps still open: a Bangladesh home-storage source, an independent burr-vs-blade test,
first- and second-crack temperatures, Colombia levy spending, and Dhaka café counts.

**Fact bank:** 12 Haiku agents pulled facts into `fact-bank-parts/A…S.md` (format and status rules in
`fact-bank-parts/SPEC.md`); `uv run python marketing/research/fact-bank-parts/merge.py` merges them into `fact-bank.md` and the short `fact-bank-index.md`
(IDs F001…F1791, grouped by pillar, Part column traces each row back). Result: **1,791 facts: ✅ 587 ·
🟡 88 · 📜 15 · ⚠️ 1,072 · ❌ 29.** 344 rows carry a "same as Fxxx?" flag (same link and number): treat them as one
fact. IDs change if merge.py is re-run, so rerun it only before the 100-Reel plan cites IDs.

**Checking (proposed):** 1,072 ⚠️ facts are too many to check one by one. The coffee-expert checks a ⚠️ fact
**when the 100-Reel plan picks it**, plus the report's ~35 list up front. Thin pillars: *home* has only 18 ✅ of 137,
*strange* only 37 facts (most of the 27 strange stories were filed under history or science).

Original spec:

One table of every usable fact from all files: ID (F001…), the fact in one line, number and year, source link,
and a status: ✅ verified · 🟡 "a study found" only · 📜 legend ("লোককথা আছে…") · ⚠️ check first · ❌ don't use.
The **coffee-expert** agent checks every ⚠️ fact (about 35 already listed in the report) before it can go in a script.

## Step 3. 100-Reel plan → `marketing/reels-100-plan.md` (coffee-strategy agent)

**Handover written 4 Dec: `HANDOVER-coffee-strategy.md`** (reading order, how to use the fact bank and
`fact-bank-index.md`, rules, don't-repeat list, seasons, open questions). Start the agent with it.

**Status 4 Dec (latest): Reels 1–50 approved (in `calendar.md` as "idea"), then restructured on the owner's request:
home Reels merged 3–4 into one tip-list Reel (home 22 → 8), strange-but-true raised to 30, every Reel 50–80 s
(one-fact topics merged or flagged, plan §7a). Mix for 100: home 8 · myth 20 · strange 32 · Bangladesh 14 ·
journey/science 16 · behind the cup 10 (Bangladesh reviewed 4 Dec: repeats merged, 2 drinking-culture Reels added,
2 slots to strange). Reels 51–70 approved (in `calendar.md`). **All 100 now planned: Reels
71–100 drafted (plan §8), waiting for a yes**; backups in plan §9; checks for all 100 in `facts-to-check.md` (part 5 =
71–100). Next: briefs for Reels 1–10. **Beyond 100 (owner, 4 Dec): 100 is a milestone, not a cap.** New topics go one by
one: 101 Charles II's coffeehouse ban and 102 Hanoi egg coffee approved (plan §10, checks Part 6), the Mocha name
rejected; queue and notes in `new-topics-queue.md` (next: canned coffee). The journey now ends at episode 7 (Reel 45); badge «কফির বিজ্ঞান» from Reel 35.** First draft: `marketing/reels-100-plan.md` has the tuned pillars
(home 22 · myth 20 · strange 18 · Bangladesh 15 · journey 15 · behind the cup 10), six series with badges, the first
10 Reels and a topic pool for 11–100. `research/facts-to-check.md` lists the checks for Reels 1–10. After the yes:
fill rows 11–100, write briefs for 1–10, add checks for 11–20, add Reels 1–10 to `calendar.md` as "idea".

- **Pillars and mix** (first draft, to be tuned):

  | Pillar | Share |
  |---|---|
  | Coffee at home (brew, store, buy) | ~25% |
  | Myth or fact / body and mind | ~20% |
  | Bangladesh's coffee and Bengali culture | ~15% |
  | Strange but true / world stories | ~15% |
  | Bean journey and science (farm → roast → cup) | ~15% |
  | People, trade and planet | ~10% |
- **Series** with a fixed title style, so viewers follow along (e.g. «মিথ না সত্যি?», «বিনের যাত্রা», «বাংলাদেশের কফি», «অদ্ভুত কিন্তু সত্যি», «ঘরেই ভালো কফি»).
- **Each Reel gets one row:** number, series, Bangla title (≤ 5 words), hook line (≤ 12 words), the one idea, fact IDs from the fact bank, look (flat or painted), how it ties back to fresh beans, and priority.
- **Order:** quick wins and trust-builders first. Seasonal slots for winter (gur coffee), Ramadan, monsoon storage and summer cold coffee.
- **Calendar:** 3 Reels a week ≈ 8 months for 100 (to be confirmed by the owner).
- **Repeats:** none of the existing Reels (origin, coffeehouse, coffee-break, arabica-robusta, roasting, bean-journey-1/2) is repeated; follow-ons are marked.

## Step 4. Owner check

- About an hour in 2–3 Bangladeshi Facebook coffee groups, noting real beginner questions → reorder the top 20.
- Approve the first 10; then coffee-reels → reel-json → `produce.py` as usual.

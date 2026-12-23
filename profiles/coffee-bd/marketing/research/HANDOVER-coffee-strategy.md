# Handover to the coffee-strategy agent: the 100-Reel plan

Written 4 Dec 2026. You (coffee-strategy) are taking over at **PLAN.md step 3**. The research and the fact bank are done.
Your job is to turn them into a plan for the **next 100 Reels**. You plan; coffee-reels builds; coffee-expert checks facts.

## 1. The task

Write **`marketing/reels-100-plan.md`**: 100 Reels, one row each, grouped into named series, in posting order. Also
write **`marketing/research/facts-to-check.md`**, the list of ⚠️ facts your first 20 Reels depend on, for the
coffee-expert. **Propose the pillars, series and first 10 Reels to the owner before you fill all 100 rows** (your
agent rules: propose first, get a yes).

## 2. Read in this order

| # | File | Why | How |
|---|---|---|---|
| 1 | `CLAUDE.md`, `marketing/business.md`, `marketing/calendar.md` | House rules, what the owner has confirmed, the Reels that already exist | whole |
| 2 | `marketing/research/PLAN.md` | Master plan; step 3 is your brief (pillars, series, row format) | whole |
| 3 | `marketing/research/reports/Coffee magazine articles study.md` | Main report: what works, the 20 ranked Reel ideas, the beginner gap | whole (~8k words) |
| 4 | `marketing/research/more-topics.md` | The 20 extra topics in 5 groups | whole |
| 5 | `marketing/research/fact-bank-index.md` | **Every fact in one line**: ID, status, fact, number. Your main source | one pillar at a time (line numbers below) |
| 6 | `marketing/research/fact-bank.md` | Full rows: source link, file, notes. 590 KB, **don't read it whole** | `Grep` for the IDs you pick |
| 7 | Topic files (`coffee-at-home.md`, `strange-but-true-coffee.md`, …) | Their **Reel ideas** sections hold story shapes and hooks | Grep `Reel idea` or read that section |

Index sections (`fact-bank-index.md`, 1,820 lines): home 7 · body 147 · bangladesh 371 · strange 638 · science 678 ·
people 1010 · planet 1530 · history 1628. Read with `offset`/`limit`.

## 3. How to use the fact bank

**1,791 facts: ✅ 587 · 🟡 88 · 📜 15 · ⚠️ 1,072 · ❌ 29.**

| Status | What it means for a script |
|---|---|
| ✅ verified | Can be said as plain fact |
| 🟡 a study found | Only as «একটি গবেষণায় দেখা গেছে…»; never as a general truth |
| 📜 legend | Only as «লোককথা আছে…» |
| ⚠️ check first | Usable only after the coffee-expert confirms it. List it in `facts-to-check.md` |
| ❌ don't use | Never. Some are useful as "what people get wrong" if a ✅ fact gives the true version |

- **Cite fact IDs (F001…) in every Reel row.** Prefer Reels that stand on ✅ facts, especially in the first 20.
- `≈F123` in the index = possible duplicate of F123 (same link and number). Treat them as one fact.
- **IDs are only stable while `merge.py` isn't re-run.** Don't run it. If facts must be added, add rows to a new
  part file and tell the owner so IDs can be re-issued *before* the plan is final.
- Don't web-search to "fix" ⚠️ facts yourself; that's the coffee-expert's job. If you must research, the owner's
  rule is **research subagents on Haiku** and about 200 searches per session in total. Little or none should be needed.

## 4. Pillars, series and row format (owner's first draft: tune, don't throw away)

| Pillar | Share | Facts / ✅ in bank | Note |
|---|---|---|---|
| Coffee at home (brew, store, buy) | ~25% | 137 / 18 | **Thinnest proof for the biggest pillar.** Lean on the ⚠️-check route, plus `coffee-at-home.md` second-pass facts (degassing, vacuum and nitrogen storage, humidity) |
| Myth or fact / body and mind | ~20% | 221 / 65 | **No disease names** in any Reel or ad, even when the fact names one |
| Bangladesh and Bengali culture | ~15% | 264 / 117 | Data traps below |
| Strange but true / world stories | ~15% | 37 / 12 (+ many under history and science) | Owner's favourite kind of story, verified only. See `strange-but-true-coffee.md` (27 checked stories) and `expensive-coffees.md` |
| Bean journey and science | ~15% | 329 / 120 | Continue the «একটা বিনের যাত্রা» series (1 and 2 exist) |
| People, trade and planet | ~10% | 612 / 190 | Workers and forced labour only with care; no guilt-tripping the viewer |

**Series** with a fixed title style, so viewers follow along: «মিথ না সত্যি?», «একটা বিনের যাত্রা», «বাংলাদেশের কফি»,
«অদ্ভুত কিন্তু সত্যি», «ঘরেই ভালো কফি». Rename or add series if you have a better reason.

**One row per Reel:**

| # | Series | Bangla title (≤ 5 words) | Hook line (≤ 12 words) | The one idea | Fact IDs | Look (flat/painted) | Tie to fresh beans | Priority | Season |
|---|---|---|---|---|---|---|---|---|---|

Then, for the **first 10 only**, a short coffee-reels brief each (topic, hook, 6–10 scene lines, labels, end-card
CTA), in the format of `marketing/campaigns/<yyyy-mm>-<slug>/brief.md`. Don't write JSON.

## 5. Rules every Reel must meet (decided, don't reopen)

- **Pre-launch business.** No orders, prices, payment or delivery yet → CTA is «ফলো করুন», never "order". No prices,
  origins or stock in any piece. The owner **does not roast himself** and the roast-to-customer days are unknown, so
  "fresh beans" payoffs stay general («টাটকা রোস্ট করা বিন») and never promise *our* roast date.
- **Hook rule:** first 3 s stop the scroll. Big title ≤ 5 words, full picture from frame 0, motion in the first second,
  short hook line. Brief it as hook line + opening picture + headline.
- **Golden rule:** as few people and faces as possible. The coffee tells the story; hands, from behind or far away if a
  person is truly needed. Animals (e.g. the elephant) are fine.
- Bangla, no music, no captions (short labels), subtle sound, up to 80 s, **one idea per Reel**, 2–3 camera moves max.
- Two looks: flat or painted; painted Reels may have 1–2 moving-painting scenes in the first half.
- **Data traps** (always ⚠️): Bangladesh imports "1,745 t" (possibly a 2022 figure reused); import duty (59/89/95%);
  Bandarban tonnes (cherry vs green; the second pass found 850 ha per UNB/DAE Mar 2025, no tonnage); any taka
  conversion (check the rate on the day); first-crack temperature (196 °C has no valid source); caffeine mg per cup.
- Kopi luwak only as "the sad secret", never as something to want.

## 6. Don't repeat

Existing Reels: কফির জন্মকথা (origin), coffeehouse, coffee-break, arabica-robusta, roasting, bean-journey-1 and -2,
fresh-roast-smell. Follow-ons are fine; mark them. Ideas already in `marketing/calendar.md` (বিনের যাত্রা ৩, মেশিন নেই?
সমস্যা নেই!, the Rényi coffee-theorems line) can be slotted in.
**Owner said "not interested"** (27 Nov): Runge 1819, Cambridge webcam 1991, coffee ring 1997, Melitta 1908, Baba Budan.
Also dropped: a Reel with several stories in one ("three stories, not one").

## 7. Order and seasons

- **Quick wins and trust-builders first:** practical home tips and myth-busts on ✅ facts; save heavy trade topics for
  later.
- Seasonal slots (dates approximate, check them): **winter** Dec–Feb (gur/khejur coffee, hot drinks), **Ramadan 2027**
  ≈ 8 Feb–9 Mar (sehri/iftar, caffeine timing; Eid ≈ 10 Mar), **Pohela Boishakh** 14 Apr, **summer** Apr–Jun
  (cold coffee), **monsoon** Jun–Sep (humid storage), **International Coffee Day** 1 Oct, university exam seasons.
- **Cadence is not confirmed.** Assume 3 Reels a week (≈ 34 weeks) but number the Reels, not dates, so a different
  cadence only changes the calendar. Nothing has a posting date until launch (`marketing/calendar.md`).

## 8. Open questions for the owner (ask, don't assume)

1. Reels per week (assumed 3).
2. OK to have the coffee-expert check ⚠️ facts only when a Reel uses them (proposed), not all 1,072?
3. Will they spend about an hour in 2–3 Bangladeshi Facebook coffee groups noting real beginner questions? Use them to
   reorder the top 20.

## 9. When you're done

Report: files written, the 3–5 key decisions, the open questions above, and the next step (owner approves the first 10
→ coffee-expert checks `facts-to-check.md` → coffee-reels → reel-json → `produce.py`). Update the status in
`marketing/research/PLAN.md` step 3 and add rows to `marketing/calendar.md` for the first 10 as "idea".

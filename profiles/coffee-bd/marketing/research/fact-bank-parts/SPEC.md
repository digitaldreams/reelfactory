# Fact extraction spec (for the fact bank)

You are pulling every usable fact for coffee Reels out of research files. Do NOT search the web. Do NOT invent
anything: every link you write must be copied exactly from the file you are reading. Facts must come only from the files.

## Output
Write ONE markdown file (path given in your task). Start with `# Part <PREFIX>: <files>`, then one table:

| ID | Fact (one line, English) | Number / year | Source | Status | Topic | From | Note |
|---|---|---|---|---|---|---|---|

- **ID**: your prefix + 3 digits (e.g. B001, B002…), in order.
- **Fact**: one claim per row, plain English, ≤ 30 words, self-contained (name the country/company/study).
- **Number / year**: the key number(s) with units and the year of the figure or study; `-` if none.
- **Source**: markdown link(s) copied from the file, `[Outlet](url)`. Max 2 links. If the file gives no link for this
  fact write `none`. If the file says the fact was snippet-only/unopened, add ` (snippet)`.
- **Status**, exactly one of:
  - `✅` the file gives a reputable source (journal, government, university, major outlet, SCA, ICO, FAO, USDA…)
    and does not flag doubts.
  - `🟡` "a study found": single study, observational, small sample, or industry-funded research. Say which in Note.
  - `📜` legend or folklore (Kaldi, Baba Budan, origin myths), usable only as "the story goes…".
  - `⚠️` check first: no link, snippet-only, sources disagree, company's own claim, the file lists it under
    facts-to-check, or it matches a known trap below.
  - `❌` don't use: the file says it is false, outdated, unprovable or harmful (a busted myth is NOT ❌. Write the
    true version as the fact, e.g. "Dark roast does not have more caffeine than light roast").
- **Topic**, one of: `home` (brewing, storage, buying, grinders, cost) · `body` (health, caffeine, myths) ·
  `bangladesh` (Bangladesh/Bengal coffee, culture, market) · `strange` (strange but true, records, animals) ·
  `science` (plant, processing, roasting, chemistry, flavour) · `people` (workers, trade, prices, economy) ·
  `planet` (climate, waste, future) · `history` (world history and culture).
- **From**: file name and section, e.g. `expensive-coffees.md §1`.
- **Note**: short, optional: conflicting figures, funding, "health: no disease names in ads", "kopi luwak: welfare
  angle only", etc.

## Known traps (always ⚠️, with a Note)
- Bangladesh coffee imports "1,745 t" (2022 figure possibly reused as 2025).
- Bangladesh import duty (sources say 59%, 89% or 95%).
- Bandarban / Bangladesh tonnes (cherry vs green weight mixed).
- Any taka conversion (assumes ~Tk 120/US$).
- Any health claim that names a disease: keep it, Note `health: no disease names in ads`.
- Kopi luwak and forced labour stories: Note `sensitive`.

## Rules
- Be thorough: every distinct fact, number, date, name and finding that could go in a Reel. Skip pure opinions,
  Reel ideas and scripts, but DO keep facts that appear inside Reel ideas.
- Merge exact duplicates inside your files into one row (list both sections in From).
- Pipe characters `|` inside cells break the table: replace them with `/`.
- Keep Bangla text only if the fact is about Bangla words; otherwise English.
- At the end add `## Count` with the number of rows per status, and `## Gaps` (≤ 5 bullets) naming facts the
  files hint at but don't source.
- When done, reply with only: the output path, the row count and the counts per status.

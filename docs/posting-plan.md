# Plan: post finished videos to Facebook and YouTube on a schedule

Goal: you approve a finished video once; it then goes out on both channels at the next free time. Step 20 built the small first part (below). It changed README decision 1 ("posting stays manual"): decision 150 says `reel export` uploads a draft or a scheduled reel, and a reel is never public at once: a draft stays private until you post it, and a scheduled reel goes public by itself at its time (before then you can change or delete it in YouTube Studio or Meta Business Suite). The rest of this file is still a plan.

## What is built (step 20, README 150)
- `uv run reel export <id> --youtube`, `--facebook` or both uploads the finished video with its text from `videos/<id>/post.toml` (format: `docs/brief-format.md`). It is a draft, or scheduled with `--at "2027-01-05 19:00"` (this Mac's time). No flag publishes at once.
- `uv run reel connect --youtube` and `--facebook` log in once and save the login in the project's `.env`.
- The page's `[export]` settings say which channel and Page, the AI label and made for kids. `exports.json` in the video's folder records each upload, so the same build is not sent twice by mistake.
- Both places get the thumbnail: the first scene's picture with the reel's number on it (like `#6`, from the folder's name, in the top right corner), or your own `input/thumbnail.png` exactly as it is (README 151, 154). YouTube also gets the video language, and each link opens in the browser at the end (README 151).
- Each place fails alone. A reel spoken by the draft voice is refused.
- Setup, click by click: `docs/setup.md` section 4d.
- **Not proven yet (gate 20, by hand):** where a Facebook draft shows, what a Meta app in Development mode may show to the public, the 8-day check of a Google login in Personal mode, stereo against our mono sound, how YouTube counts Bangla characters, Facebook's `publishing_phase` and `processing_phase` values, and whether `is_ai_generated` and `containsSyntheticMedia` work as documented (full list: README 150).

## What is built (step 21, README 153)
- `uv run reel insights` and `uv run reel insights <id>` show how the exported reels do on YouTube and Facebook: views, average watch time, likes, comments, shares and new followers, one row per place. It asks only about the ids that `exports.json` recorded, so a reel not made here is never seen. It only reads and costs nothing. The numbers are kept in `videos/<id>/insights.json`.
- The post text is now `videos/<id>/post.toml`, a strict file that `reel check` checks (`post.md` was the old form).
- `reel connect` asks for the new permissions: YouTube's `yt-analytics.readonly`, and Facebook's `read_insights` and `pages_manage_engagement`. An older login still exports; `reel insights` then says to connect again.
- **Not proven yet (gate 21, by hand):** what each place answers for a draft, whether a Facebook draft keeps its id once published, and whether every Facebook number still answers (full list: README 153).

## What is built (step 25, README 156)
- The queue's first part, with no database: `uv run reel sync` reads the page's YouTube playlist and Facebook Page and matches their videos to our reels (the match is kept in `exports.json` as found); `uv run reel list` shows every reel by number with its status (published, scheduled, draft, or what it needs next), date and numbers, and names the next reel; `reel list --sync` syncs first. What the places said is cached in `videos/channels.json`.
- `uv run reel export next --youtube --facebook [--at "..."]` syncs, then sends one reel, the next one by number, never jumping over a reel that is not ready; `--show` only says which reel it would be. It is one reel per command.
- **Seen on the first real sync (2 Jan 2027):** all 14 videos of the playlist matched their reels, and 6 of the 7 reels of the Facebook Page (a Facebook text comes back as posted). A reel sent to Facebook as a draft keeps its id after it is published (#6), but its date in the list is the moment of the upload, not the moment it went public: Facebook's `created_time` of #6 is a minute before our record of the sent draft.
- **Not proven yet (gate 25, by hand):** whether Facebook's list holds drafts and scheduled reels, its paging on a Page with many reels, and what the playlist shows for a private or scheduled video.

## What stays a plan
Everything below: the approval list, more than one reel in a command, posting days and weekly slots, one database, `reel approve`, `reel publish`, `reel queue` and automatic daily runs. Today you choose each time yourself (or take the next reel by number), one reel at a time.

## Design (a plan)
- **Publisher:** a separate part, outside the factory line. One adapter per channel; the page's settings name its channels and weekly slots.
- **Ready means approved:** you approve one exact build. The art review score only advises.
- **SQLite:** one file for approvals and posts (video, build, channel, time, state, link, error). Build state stays in `job.json`. Git ignores it, so it needs a backup.
- **Post text:** the studio writes `post.toml` beside the brief (step 21, README 153; it was `post.md`): title, description, tags and the Facebook text. You can change it without a rebuild.
- **Schedule:** upload early and let each platform release the video. The Mac is awake only for the upload.
- **No double posts:** record each upload before it starts (`reel export` records after each success, and refuses a build already sent unless `--again`); after a break, ask the platform what arrived before retrying. Each channel fails alone.
- **Commands:** `reel approve`, `reel publish` (upload what is due, confirm earlier posts went live), `reel queue` (waiting, scheduled, live, failed). `reel list` and `reel export next` (step 25) do the reading and choosing part of `reel queue` and `reel publish` for one reel.

## Facebook rules
- **Access:** an app used only by people with a role on it needs no App Review or business verification ([access levels](https://developers.facebook.com/docs/graph-api/overview/access-levels)).
- **Limits:** 9:16, 3 to 90 seconds, 30 API Reels a day, scheduled 10 minutes to 29 days ahead ([Reels guide](https://developers.facebook.com/documentation/video-api/guides/reels-publishing)).
- **Login:** a Page token made from a long-lived login has no expiry date, but can be cancelled. A permission unused for 90 days must be granted again.
- **Not settled:** test posts from a Development mode app are seen only by its role holders, so we probably need Live mode. Meta's terms ask for a public privacy policy page.

## YouTube rules
- **Public uploads:** allowed without an audit since 2 November 2026 ([change log](https://developers.google.com/youtube/v3/revision_history)). The default limit is 100 uploads a day.
- **Login:** Google's new "Personal" project mode needs no verification and has no 7-day login expiry. It must be a new project, and the choice is permanent ([Google help](https://support.google.com/cloud/answer/13464323)). Service accounts appear not to work for uploads.
- **Schedule:** upload as private with a publish time. A time in the past publishes at once, so we check it first.
- **Consent:** you must control the title, description, privacy and "made for kids" setting, and agree to each upload. `reel approve` shows all of these, then asks. Automatic approval stays out until we read that policy in full.
- **Privacy policy:** their terms ask every app for one. One simple page can serve both platforms.

## Content rules
- **AI label:** YouTube requires it for realistic AI scenes, so `realistic-photo` videos need it; clearly painted ones do not ([YouTube help](https://support.google.com/youtube/answer/14328491)). Facebook has its own AI setting. Proposal: always on for both; YouTube says it does not limit reach.
- **Mass production:** YouTube acts against many near-identical AI videos. Two varied, approved videos a week should be safe; avoid repeating the same music and pictures.
- **Voice:** ElevenLabs lists a commercial licence from its Starter plan, not on Free. Whether upgrading covers sound already made is unknown: ask them, or speak the lines again. Our notes say Liam expires on 31 December 2026.

## Steps
Step 20 did a small part of 2 and 4 without the database: both platforms by hand, as drafts or scheduled. Its gate 20 is the owner's test of both places. Step 25 then did the list of reels and the next one for step 3, still with no database. Steps 1 and 5 are still to do, and step 3 apart from that.
1. You create the accounts, the privacy page and the paid voice plan; I write the setup guide.
2. Test each platform with one harmless scheduled video, then check it while logged out. **Gate:** both are public.
3. Build the database, `reel approve` and `reel queue`, with pretend channels and no network.
4. Add Facebook, then YouTube. **Gate:** one real video on each, at the right time, with the AI label.
5. Add the daily macOS run, failure notifications and the database backup.

## Not in this plan
Automatic video making, topic ideas, comments, Instagram and TikTok. View statistics are no longer outside: `reel insights` (step 21, above) reads them for the reels we exported.

## Your decisions
1. Approve every video yourself? (I recommend yes.)
2. Which days and times? (I suggest two a week, the same on both channels.)
3. Which do you already have: Facebook Page, YouTube channel, Meta app, Google project?
4. Where can the privacy policy page live: your coffee site?

# Plan: post finished videos to Facebook and YouTube on a schedule

Goal: you approve a finished video once; it then goes out on both channels at the next free time. This replaces README decision 1 ("posting stays manual").

## Design
- **Publisher:** a separate part, outside the factory line. One adapter per channel; the page's settings name its channels and weekly slots.
- **Ready means approved:** you approve one exact build. The art review score only advises.
- **SQLite:** one file for approvals and posts (video, build, channel, time, state, link, error). Build state stays in `job.json`. Git ignores it, so it needs a backup.
- **Post text:** the studio writes `post.md` beside the brief: title, description, hashtags. You can change it without a rebuild.
- **Schedule:** upload early and let each platform release the video. The Mac is awake only for the upload.
- **No double posts:** record each upload before it starts; after a break, ask the platform what arrived before retrying. Each channel fails alone.
- **Commands:** `reel approve`, `reel publish` (upload what is due, confirm earlier posts went live), `reel queue` (waiting, scheduled, live, failed).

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
1. You create the accounts, the privacy page and the paid voice plan; I write the setup guide.
2. Test each platform with one harmless scheduled video, then check it while logged out. **Gate:** both are public.
3. Build the database, `reel approve` and `reel queue`, with pretend channels and no network.
4. Add Facebook, then YouTube. **Gate:** one real video on each, at the right time, with the AI label.
5. Add the daily macOS run, failure notifications and the database backup.

## Not in this plan
Automatic video making, topic ideas, comments, view statistics, Instagram and TikTok.

## Your decisions
1. Approve every video yourself? (I recommend yes.)
2. Which days and times? (I suggest two a week, the same on both channels.)
3. Which do you already have: Facebook Page, YouTube channel, Meta app, Google project?
4. Where can the privacy policy page live: your coffee site?

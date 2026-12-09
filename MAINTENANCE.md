# Keeping this running (plain English)

## What runs, and when (nothing needs doing)
- **Saturday 02:17 UTC** (second try **10:17 UTC** if GitHub was late): GitHub builds the 25 wallpapers from TMDB's top trending this week
  (only titles with an English logo), puts them inside the Reddit app and installs it on r/WeeklyTVBackdrops.
  The second try stops by itself if the first one worked.
  The same build then publishes the images and `feed.json` to this repo's `feed` branch for the TV (a failure there never stops the Reddit part).
  To check it worked: open the `feed` branch, whose README shows the date of the last update. The TV link is
  `https://raw.githubusercontent.com/JustRileyGit/TV-Wallpaper-Bot/feed/feed.json`. Never rename `feed.json` (the plugin kept answering zero for the name `list.json`).
- **Sunday 05:00 UTC**: the Reddit app posts the 25 wallpapers one by one, then removes last week's posts.
  **06:00 UTC**: a safety check that finishes the job if anything was missed.
- The preview gallery in README.md updates itself. Pictures kept as downloads are deleted after 2 days.

## The Reddit ending (end of 2026)
Projectivy Launcher dropped Reddit as a wallpaper source, so the subreddit is being wound down. The feed carries on unchanged.
- Until the end of the year, every Sunday run pins a notice that the weekly posts end at the end of 2026. Its wording is in
  `trendingtvbackdrops/src/server/messages.ts`.
- **31 December 2026, 10:00 UTC**: the app removes everything it has posted and pins one farewell post (wording also in `messages.ts`)
  with four fixed example pictures kept in `trendingtvbackdrops/assets/farewell/` (Avengers: Doomsday, The Hunger Games: Sunrise on the Reaping,
  Dune: Part Three, How to Rob a Bank). After that the app posts nothing more, even if it is still installed. You get a "Farewell Posted" message.
- On the test subreddit only, two menu buttons try this out: "Test: post the end-of-year farewell" and "Test: undo the farewell"
  (undo switches weekly posting back on; the farewell post stays until the next run clears it). On the real subreddit they do nothing.
- Afterwards the Reddit app code, the Reddit step of the weekly build, the Reddit-only tools and the `DEVVIT_TOKEN` secret are removed,
  and the app is uninstalled from both subreddits.

## Memorials are OFF
Everything memorial-related is switched off in `memorial_settings.json` (`"enabled": false`), the Tuesday GitHub timers are removed
from `memorial-check.yml`, and the Wednesday timers are removed from `trendingtvbackdrops/devvit.json`.
Before switching them back on:
1. Put the two Tuesday `schedule:` lines back in `memorial-check.yml` and the two `memorial-wed-*` timers back in `devvit.json`.
2. Set `"enabled": true`. When a memorial is found, the weekly build makes **24** wallpapers instead of 25 (Projectivy only takes 25 pictures).
3. Decide what happens to the count while an old memorial is still up (it stays 14 days, so the next week would have 25 + 1).
4. Run a full end-to-end test on the test subreddit before trusting it.

## Things that could one day need a human
- **Devvit login token** (`DEVVIT_TOKEN` secret) could expire: the Saturday build would fail at "Update the Reddit app". Make a new token and update the secret.
- **TMDB token** (`TMDB_BEARER_TOKEN` secret) if TMDB ever changes it.
- **Devvit / Reddit changes**: Reddit may ask for a newer Devvit version. Update `devvit` and `@devvit/web` in `trendingtvbackdrops/package.json`, test on the test subreddit, then merge.
- **GitHub Actions**: the repo is public, so Actions minutes are free. Keep the budget at $0.

## Settings
- `STYLE` (repository variable): the look of the automatic Saturday run, `Colour` (default) or `Classic`.
- `TMDB_BEARER_TOKEN` (secret): access to TMDB's trending list.
- `DEVVIT_TOKEN` (secret): lets the workflow upload the Reddit app (until the Reddit part is removed).
- `backdrop_overrides.json`: pins one exact TMDB backdrop for a title instead of the most-voted one (Avengers: Doomsday is set).
- Only titles with an English logo are used; a title without one is skipped and the next one moves up.
- The feed lives on the `feed` branch, rewritten as one commit each week so it never grows (`publish_feed.py`).

## Manual tools (Actions tab, "Run workflow")
- **Show app logs**: reads what the Reddit app has logged (needs a subreddit name and how far back).
- **Install on test subreddit**: puts the newest version on r/trendingtvbackdro_dev only, never the real one. Then tap "Post this week's backdrops now" there.
- **Weekly backdrops**: a manual build. The DEBUG option publishes nothing.

## Known limitation (decided to leave as is)
When a show starts a new season, TMDB keeps showing the show's old top-voted backdrop for a while, so the picture can feature the previous season's cast.
TMDB has no season-level backdrops (only season posters and episode stills). fanart.tv does have season-tagged 1920x1080 backgrounds
(this is what Jellyfin reads), so it could be added later as a first choice with TMDB as the fallback. It needs a free fanart.tv API key in a `FANART_API_KEY` secret.

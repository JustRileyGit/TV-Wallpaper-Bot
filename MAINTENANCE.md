# Keeping this running (plain English)

## What runs, and when (nothing needs doing)
- **Saturday 02:17 UTC** (second try **10:17 UTC** if GitHub was late): GitHub builds the 25 wallpapers from TMDB's top trending this week
  and publishes them with `feed.json` to this repo's `feed` branch. The second try stops by itself if the first one worked.
  To check it worked: open the `feed` branch, whose README shows the date of the last update. The TV link is
  `https://raw.githubusercontent.com/JustRileyGit/TV-Wallpaper-Bot/feed/feed.json`. Never rename `feed.json` (the plugin kept answering zero for the name `list.json`).
- The preview gallery in README.md updates itself. Pictures kept as downloads are deleted after 2 days.

## Memorials are OFF
Everything memorial-related is switched off in `memorial_settings.json` (`"enabled": false`) and the Tuesday GitHub timers are removed
from `memorial-check.yml`. Memorials were built to be posted by the old app, which is gone, so `memorial-check.yml` and the memorial step of the
weekly build cannot deliver a memorial anywhere until they are reworked (for example, into the feed). Decide that before switching them back on.

## Things that could one day need a human
- **TMDB token** (`TMDB_BEARER_TOKEN` secret) if TMDB ever changes it.
- **GitHub Actions**: the repo is public, so Actions minutes are free. Keep the budget at $0.

## Settings
- `STYLE` (repository variable): the look of the automatic Saturday run, `Colour` (default) or `Classic`.
- `TMDB_BEARER_TOKEN` (secret): access to TMDB's trending list.
- `backdrop_overrides.json`: pins one exact TMDB backdrop for a title instead of the most-voted one (Avengers: Doomsday is set).
- Only titles with an English logo are used; a title without one is skipped and the next one moves up.
- The feed lives on the `feed` branch, rewritten as one commit each week so it never grows (`publish_feed.py`).

## Manual tools (Actions tab, "Run workflow")
- **Weekly backdrops**: a manual build. The DEBUG option publishes nothing.

## Known limitation (decided to leave as is)
When a show starts a new season, TMDB keeps showing the show's old top-voted backdrop for a while, so the picture can feature the previous season's cast.
TMDB has no season-level backdrops (only season posters and episode stills). fanart.tv does have season-tagged 1920x1080 backgrounds
(this is what Jellyfin reads), so it could be added later as a first choice with TMDB as the fallback. It needs a free fanart.tv API key in a `FANART_API_KEY` secret.

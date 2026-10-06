# TV Wallpaper Bot

Makes a fresh set of 25 trending movie and TV wallpapers every week and posts them to
[r/WeeklyTVBackdrops](https://www.reddit.com/r/WeeklyTVBackdrops) through a small Reddit app.
Launcher apps that can read a subreddit, such as Projectivy on Android TV, use them as backgrounds.

## How it works

1. **Sunday 04:00 UTC.** A GitHub workflow builds the images from TMDB's weekly trending list.
2. It writes them into the Reddit app in [`trendingtvbackdrops/`](trendingtvbackdrops), uploads the new version to Reddit and installs it.
3. **Sunday 08:00 UTC.** The app posts the 25 images, one every two minutes, then deletes last week's posts.

## Settings

- **Style:** the repository variable `STYLE` sets the look for the automatic Sunday run: `Colour` (default) or `Classic`.
- **Manual run:** Actions, Weekly backdrops, Run workflow. `DEBUG` makes sample images only and publishes nothing.
- **Secrets:** `TMDB_BEARER_TOKEN` and `DEVVIT_TOKEN`.

## Credits

This product uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB.
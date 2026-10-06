<p align="center">
  <img src="assets/icon.png" width="120" alt="Trending TV Backdrops icon">
</p>

<h1 align="center">Trending TV Backdrops</h1>

<p align="center">
  A small Reddit app that posts a fresh set of trending movie and TV wallpapers every week.
</p>

---

## What it does

Every Sunday the app posts 25 backdrop images to **r/WeeklyTVBackdrops**, one every two minutes,
then deletes the previous week's posts. Launcher apps that can read a subreddit, such as Projectivy
on Android TV, pick the images up as wallpapers.

## How it works

| When (UTC) | What happens |
| --- | --- |
| Sunday 04:00 | GitHub makes the week's images, publishes them, writes them into the app, uploads the new app version to Reddit and installs it on the subreddit |
| Sunday 08:00 | The app posts the 25 images, then removes last week's posts |

The images live **inside the app** (`src/server/bundle.ts`), so the app never has to fetch anything
from outside Reddit.

## Project layout

| Path | Purpose |
| --- | --- |
| `src/server/server.ts` | Posting, scheduling and clean-up logic |
| `src/server/index.ts` | Server entry point |
| `src/server/bundle.ts` | The week's images (generated, not committed) |
| `make_bundle.py` | Turns the generated images into `bundle.ts` |
| `devvit.json` | App settings: permissions, menu item, schedule, icon |
| `assets/icon.png` | App profile picture |

## Useful commands

Run these from this folder.

```sh
npm run build                 # build the app
npx devvit upload             # upload a new version to Reddit
npx devvit install r/<sub> trendingtvbackdrops@<version>   # install or upgrade on a subreddit
npx devvit logs r/<sub>       # watch the app's logs
```

A moderator can also post straight away from the subreddit menu:
**Post this week's backdrops now**.

## Secrets

The automatic weekly run needs these GitHub repository secrets:

- `TMDB_BEARER_TOKEN` for the movie and TV data
- `PAGES_PUSH_TOKEN` for publishing the image site
- `DEVVIT_TOKEN` for uploading the app to Reddit

## Credits

This product uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB.
<p align="center">
  <img src="trendingtvbackdrops/assets/banner.png" alt="TV Wallpaper Bot">
</p>

<p align="center">
  Posted every week to <a href="https://www.reddit.com/r/WeeklyTVBackdrops">r/WeeklyTVBackdrops</a>
</p>

---

## What it does

Launcher apps that can read a subreddit, such as Projectivy on Android TV, use the posts as
backgrounds. Everything runs on GitHub and Reddit. Nothing runs on a personal computer.

## How it works

| When (UTC) | What happens |
| --- | --- |
| **Sunday 04:00** | A GitHub workflow builds the images from TMDB's weekly trending list, writes them into the Reddit app in [`trendingtvbackdrops/`](trendingtvbackdrops), uploads the new version to Reddit and installs it |
| **Sunday 08:00** | The app posts the 25 images, one every two minutes, then deletes last week's posts |

## Settings

| Setting | Where | What it does |
| --- | --- | --- |
| `STYLE` | Repository variable | Look for the automatic Sunday run: `Colour` (default) or `Classic` |
| Run workflow | Actions, Weekly backdrops | Manual run. `DEBUG` makes sample images only and publishes nothing |
| `TMDB_BEARER_TOKEN` | Secret | Access to TMDB's trending list |
| `DEVVIT_TOKEN` | Secret | Lets the workflow upload the app to Reddit |

## Credits

This product uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB.

<!-- GALLERY:START -->
## This week's backdrops

Week of 2026-10-13. Small previews; the full-size images are posted on Reddit.

<p align="center"><img src="gallery/reel.jpg" width="100%" alt="This week's backdrops"></p>
<!-- GALLERY:END -->

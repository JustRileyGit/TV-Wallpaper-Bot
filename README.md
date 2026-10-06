<p align="center">
  <img src="trendingtvbackdrops/assets/icon.png" width="120" alt="Trending TV Backdrops icon">
</p>

<h1 align="center">TV Wallpaper Bot</h1>

<p align="center">
  A fresh set of 25 trending movie and TV wallpapers, every week, posted to
  <a href="https://www.reddit.com/r/WeeklyTVBackdrops">r/WeeklyTVBackdrops</a>.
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

Week of 2026-10-06. Small previews; the full-size images are posted on Reddit.

<p align="center"><img src="gallery/reel.jpg" width="100%" alt="This week's backdrops"></p>

<details><summary>Titles as text</summary>

1. Spider-Man: Brand New Day
2. Fall 2: Deadpoint
3. Insidious: Out of the Further
4. Digger
5. Lanterns
6. Onslaught
7. Resident Evil
8. The Uprising
9. Verity
10. East of Eden
11. Runner
12. The Fix
13. Obsession
14. Avengers: Doomsday
15. One Piece
16. The Apothecary Diaries
17. MobLand
18. Coven Academy
19. UNABOMBER
20. Against the Current
21. Doing Life
22. Street Fighter
23. Coyote vs. Acme
24. Soulm8te
25. Kill Jackie

</details>
<!-- GALLERY:END -->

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

<!-- GALLERY:START -->
## This week's backdrops

Week of 2026-10-06 (small previews; the full-size images are posted on Reddit).

<table>
<tr><td width="20%" valign="top"><img src="gallery/01_Spider-Man__Brand_New_Day.jpg" width="100%"><br><sub>1. Spider-Man: Brand New Day</sub></td><td width="20%" valign="top"><img src="gallery/02_Fall_2__Deadpoint.jpg" width="100%"><br><sub>2. Fall 2: Deadpoint</sub></td><td width="20%" valign="top"><img src="gallery/03_Insidious__Out_of_the_Further.jpg" width="100%"><br><sub>3. Insidious: Out of the Further</sub></td><td width="20%" valign="top"><img src="gallery/04_Digger.jpg" width="100%"><br><sub>4. Digger</sub></td><td width="20%" valign="top"><img src="gallery/05_Lanterns.jpg" width="100%"><br><sub>5. Lanterns</sub></td></tr>
<tr><td width="20%" valign="top"><img src="gallery/06_Onslaught.jpg" width="100%"><br><sub>6. Onslaught</sub></td><td width="20%" valign="top"><img src="gallery/07_Resident_Evil.jpg" width="100%"><br><sub>7. Resident Evil</sub></td><td width="20%" valign="top"><img src="gallery/08_The_Uprising.jpg" width="100%"><br><sub>8. The Uprising</sub></td><td width="20%" valign="top"><img src="gallery/09_Verity.jpg" width="100%"><br><sub>9. Verity</sub></td><td width="20%" valign="top"><img src="gallery/10_East_of_Eden.jpg" width="100%"><br><sub>10. East of Eden</sub></td></tr>
<tr><td width="20%" valign="top"><img src="gallery/11_Runner.jpg" width="100%"><br><sub>11. Runner</sub></td><td width="20%" valign="top"><img src="gallery/12_The_Fix.jpg" width="100%"><br><sub>12. The Fix</sub></td><td width="20%" valign="top"><img src="gallery/13_Obsession.jpg" width="100%"><br><sub>13. Obsession</sub></td><td width="20%" valign="top"><img src="gallery/14_Avengers__Doomsday.jpg" width="100%"><br><sub>14. Avengers: Doomsday</sub></td><td width="20%" valign="top"><img src="gallery/15_One_Piece.jpg" width="100%"><br><sub>15. One Piece</sub></td></tr>
<tr><td width="20%" valign="top"><img src="gallery/16_The_Apothecary_Diaries.jpg" width="100%"><br><sub>16. The Apothecary Diaries</sub></td><td width="20%" valign="top"><img src="gallery/17_MobLand.jpg" width="100%"><br><sub>17. MobLand</sub></td><td width="20%" valign="top"><img src="gallery/18_Coven_Academy.jpg" width="100%"><br><sub>18. Coven Academy</sub></td><td width="20%" valign="top"><img src="gallery/19_UNABOMBER.jpg" width="100%"><br><sub>19. UNABOMBER</sub></td><td width="20%" valign="top"><img src="gallery/20_Against_the_Current.jpg" width="100%"><br><sub>20. Against the Current</sub></td></tr>
<tr><td width="20%" valign="top"><img src="gallery/21_Doing_Life.jpg" width="100%"><br><sub>21. Doing Life</sub></td><td width="20%" valign="top"><img src="gallery/22_Street_Fighter.jpg" width="100%"><br><sub>22. Street Fighter</sub></td><td width="20%" valign="top"><img src="gallery/23_Coyote_vs._Acme.jpg" width="100%"><br><sub>23. Coyote vs. Acme</sub></td><td width="20%" valign="top"><img src="gallery/24_Soulm8te.jpg" width="100%"><br><sub>24. Soulm8te</sub></td><td width="20%" valign="top"><img src="gallery/25_Kill_Jackie.jpg" width="100%"><br><sub>25. Kill Jackie</sub></td></tr>
</table>
<!-- GALLERY:END -->

# Trending TV Backdrops

A small Reddit app that posts a fresh set of trending movie and TV wallpapers every week to r/WeeklyTVBackdrops.

## What it does

- Every Sunday the app posts 25 backdrop images, one every two minutes.
- It then deletes the previous week's posts, so the subreddit always shows the current week.
- Projectivy Launcher no longer reads subreddits, so the weekly posts end with 2026. The same images carry on as a feed from the main project.

## How it works

- Saturday 02:17 UTC (second try 10:17): GitHub makes the week's images, writes them into the app, uploads the new version to Reddit and installs it.
- Sunday 05:00 UTC: the app posts the 25 images, then removes last week's posts.
- 31 December 2026, 10:00 UTC: the app removes everything it posted and pins one farewell post with four fixed example pictures
  (assets/farewell). After that it posts nothing more.
- The images are stored inside the app, so it does not fetch anything from outside Reddit.

## Project layout

- src/server/server.ts: posting, scheduling and clean-up logic
- src/server/index.ts: server entry point
- src/server/bundle.ts: the week's images (generated, not committed)
- make_bundle.py: turns the generated images into bundle.ts
- devvit.json: app settings (permissions, menu items, schedule, icon)
- assets/farewell: the four fixed example pictures for the farewell post
- assets/icon.png: the app's profile picture

## Commands

- npm run build: build the app
- npx devvit upload: upload a new version to Reddit
- npx devvit logs r/SUBREDDIT: watch the app's logs

A moderator can also post straight away from the subreddit menu with "Post this week's backdrops now".

## Credits

This product uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB.
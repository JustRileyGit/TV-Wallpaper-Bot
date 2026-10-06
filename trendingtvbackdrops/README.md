# Trending TV Backdrops

A small Reddit app that posts a fresh set of trending movie and TV wallpapers every week to r/WeeklyTVBackdrops.

## What it does

- Every Sunday the app posts 25 backdrop images, one every two minutes.
- It then deletes the previous week's posts, so the subreddit always shows the current week.
- Launcher apps that can read a subreddit, such as Projectivy on Android TV, use the images as wallpapers.

## How it works

- Sunday 04:00 UTC: GitHub makes the week's images, writes them into the app and uploads the new version to Reddit.
- Sunday 08:00 UTC: the app posts the 25 images, then removes last week's posts.
- The images are stored inside the app, so it does not fetch anything from outside Reddit.

## Project layout

- src/server/server.ts: posting, scheduling and clean-up logic
- src/server/index.ts: server entry point
- src/server/bundle.ts: the week's images (generated, not committed)
- make_bundle.py: turns the generated images into bundle.ts
- devvit.json: app settings (permissions, menu item, schedule, icon)
- assets/icon.png: the app's profile picture

## Commands

- npm run build: build the app
- npx devvit upload: upload a new version to Reddit
- npx devvit logs r/SUBREDDIT: watch the app's logs

A moderator can also post straight away from the subreddit menu with "Post this week's backdrops now".

## Credits

This product uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB.
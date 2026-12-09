"""Publishes this week's images to the "feed" branch, for the Overflight plugin.

Reads site/manifest.json and the jpgs built by make_wallpapers.py, then replaces the whole
feed branch with a single fresh commit (so it never grows): a dated folder of 01.jpg..NN.jpg
plus feed.json, which is the file the TV reads. Never rename feed.json.

Needs FEED_TOKEN (the workflow passes its own GitHub token). With no token it only
builds the files in a temp folder and says what it would do (a dry run).
Optional: FEED_REPO (default: this repository), FEED_BRANCH (default feed).
"""
import json, os, shutil, subprocess, sys, tempfile

REPO = os.environ.get("FEED_REPO") or os.environ.get("GITHUB_REPOSITORY") or "JustRileyGit/TV-Wallpaper-Bot"
BRANCH = os.environ.get("FEED_BRANCH", "feed")
TOKEN = os.environ.get("FEED_TOKEN", "")
SITE = sys.argv[1] if len(sys.argv) > 1 else "site"

with open(os.path.join(SITE, "manifest.json"), encoding="utf-8") as f:
    manifest = json.load(f)
items = manifest["items"]
if not items:
    sys.exit("No images in the manifest; leaving the feed as it is.")
day = manifest["generated"]
base = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/{day}/"

out = tempfile.mkdtemp(prefix="feed-")
os.makedirs(os.path.join(out, day))
entries = []
for i, it in enumerate(items, 1):
    src = os.path.join(SITE, os.path.basename(it["image"]))
    name = f"{i:02d}.jpg"
    shutil.copy(src, os.path.join(out, day, name))
    entries.append({"location": "Weekly backdrops", "title": it["title"], "author": "JustRiley",
                    "url_img": base + name})
with open(os.path.join(out, "feed.json"), "w", encoding="utf-8") as f:
    json.dump(entries, f, indent=2, ensure_ascii=False)
from datetime import date as _date
nice_day = _date.fromisoformat(day).strftime("%-d %B %Y")
feed_url = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/feed.json"
README = f"""# Weekly TV Backdrops

The top 25 trending titles on TMDB each week, as 4K backdrops with the title's logo, updated every Saturday.
A feed for the **Overflight** plugin for Projectivy Launcher on Android TV.

**Last updated: {nice_day}** ({len(entries)} backdrops)

## Use it on your TV

1. Install **Overflight (Projectivy Plugin)** on your TV. It needs Projectivy Premium.
2. In Projectivy, open Settings, then Appearance, then Wallpaper, and choose **Overflight**.
3. Open the Overflight settings and set **Media source** to this link:

```
{feed_url}
```

4. Set **Media source cache duration** to `24` hours.
5. Tick **Fallback to lower quality if not available**. The 4K and HDR options are for videos only, so as long as Fallback is ticked it will work.
6. Check that **Found wallpapers count** shows 25.

This product uses the TMDB API but is not endorsed or certified by TMDB. Show images and logos belong to their owners.
"""
with open(os.path.join(out, "README.md"), "w", encoding="utf-8") as f:
    f.write(README)

print(f"Feed built: {len(entries)} images in {day}/ plus feed.json")
if not TOKEN:
    print(f"Dry run (no FEED_TOKEN). Files are in {out}")
    sys.exit(0)


def git(*args):
    subprocess.run(["git", "-C", out, *args], check=True, stdout=subprocess.DEVNULL)


git("init", "-q", "-b", BRANCH)
git("config", "user.name", "JustRileyGit")
git("config", "user.email", "316824196+JustRileyGit@users.noreply.github.com")
git("config", "commit.gpgsign", "false")
git("add", "-A")
git("commit", "-q", "-m", f"Feed {day}")
url = f"https://x-access-token:{TOKEN}@github.com/{REPO}.git"
for attempt in (1, 2, 3):
    try:
        git("push", "--force", url, f"HEAD:{BRANCH}")
        break
    except subprocess.CalledProcessError:
        if attempt == 3:
            sys.exit("Could not publish the feed after 3 tries.")
        print("Push failed, trying again...")
print(f"Feed published to {REPO}@{BRANCH}. List: {base.rsplit(day + '/', 1)[0]}feed.json")

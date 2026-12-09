"""Weekly TMDB backdrop builder.

Usage: python make_wallpapers.py [color|normal|debug]

Takes the original generator (TMDB_color.py or TMDB.py), swaps its
"5 movies + 5 shows" logic for "top 25 trending this week, movies and shows
mixed", runs it, and writes a ready-to-publish folder called `site/`
(the images plus manifest.json).
"""
import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone

import requests

# TMDB sometimes answers "busy" or hiccups. Without a retry the original script silently
# falls back to plain text titles (no logo). Retry a few times before giving up.
_orig_get = requests.get


def _retry_get(url, *args, **kwargs):
    kwargs.setdefault("timeout", 30)
    last = None
    for attempt in range(5):
        try:
            r = _orig_get(url, *args, **kwargs)
            if r.status_code not in (429, 500, 502, 503, 504):
                return r
            last = r
            wait = float(r.headers.get("Retry-After", 0) or 0) or 1.5 * (attempt + 1)
        except requests.RequestException as exc:
            print(f"Request problem, retrying: {exc}")
            last, wait = None, 1.5 * (attempt + 1)
        time.sleep(min(wait, 10))
    if last is None:
        return _orig_get(url, *args, **kwargs)
    return last


requests.get = _retry_get

STYLE = sys.argv[1] if len(sys.argv) > 1 else "color"
SCRIPTS = {"color": "TMDB_color.py", "normal": "TMDB.py"}
LABELS = {"color": "colour", "normal": "classic"}
if STYLE not in SCRIPTS and STYLE != "debug":
    sys.exit(f"Unknown style {STYLE!r}; use color, normal or debug")

HOST = "https://justrileygit.github.io/TV-Backdrops"
TOTAL = int(os.environ.get("WALLPAPER_COUNT", "25"))  # 24 when a memorial takes the 25th slot
MIN_OK = 20  # refuse to publish a thin week

# TMDB TV genre ids to skip: Soap, Reality, Talk, News
SKIP_TV_GENRES = {10766, 10764, 10767, 10763}

os.environ.setdefault("TMDB_BASE_URL", "https://api.themoviedb.org/3")
os.environ.setdefault("TMDB_LANGUAGE", "en-GB")
if not os.environ.get("TMDB_BEARER_TOKEN"):
    sys.exit("TMDB_BEARER_TOKEN is not set")



def cut(text, start_marker, end_marker, replacement):
    """Replace text from start_marker up to (not including) end_marker."""
    assert text.count(start_marker) == 1, f"marker not found once: {start_marker!r}"
    a = text.index(start_marker)
    b = len(text) if end_marker is None else text.index(end_marker, a)
    return text[:a] + replacement + text[b:]


NEW_FETCH = '''# --- patched: top trending this week, movies and shows mixed ---
trending_items = []
_seen = set()
for _page in (1, 2, 3, 4, 5):
    _r = requests.get(f"{TMDB_BASE_URL}/trending/all/week?language={LANGUAGE}&page={_page}", headers=headers)
    _r.raise_for_status()
    for _it in _r.json().get("results", []):
        if _it.get("media_type") not in ("movie", "tv") or _it.get("adult") or not _it.get("backdrop_path"):
            continue
        _key = (_it["media_type"], _it.get("id"))
        if _key in _seen:  # the trending list can shift between pages, repeating a title
            continue
        _seen.add(_key)
        if _it["media_type"] == "tv" and SKIP_TV_GENRES & set(_it.get("genre_ids", [])):
            continue
        if _it["media_type"] == "movie" and should_exclude_movie(_it):
            continue
        if _it["media_type"] == "tv" and should_exclude_tvshow(_it):
            continue
        trending_items.append(_it)
    if len(trending_items) >= TOTAL + 40:
        break
# keep spares: titles without an English logo are skipped later and the next one moves up
trending_items = trending_items[:TOTAL + 40]
print(f"Selected {len(trending_items)} trending items")

'''

NEW_LOOP = '''# --- patched: one mixed loop in trending order ---
# Chosen backdrops: backdrop_overrides.json can pin one exact TMDB backdrop for a title,
# instead of TMDB's default (most voted) one. A choice is only used if TMDB confirms the
# picture belongs to that title; otherwise the default is used and the log says why.
import json as _json
try:
    with open("backdrop_overrides.json", encoding="utf-8") as _f:
        _overrides = _json.load(_f).get("overrides", [])
except FileNotFoundError:
    _overrides = []
except Exception as _exc:
    print(f"[backdrop] could not read backdrop_overrides.json ({_exc}); using TMDB's default backdrops")
    _overrides = []


def _chosen_backdrop(item):
    name = (item.get("title") or item.get("name") or "").strip().lower()
    for o in _overrides:
        if o.get("media_type") != item.get("media_type"):
            continue
        if not (o.get("id") == item.get("id") or str(o.get("title", "")).strip().lower() == name):
            continue
        path = "/" + str(o.get("backdrop", "")).rsplit("/", 1)[-1]
        try:
            r = requests.get(f"{TMDB_BASE_URL}/{item['media_type']}/{item['id']}/images", headers=headers)
            known = {b.get("file_path") for b in r.json().get("backdrops", [])} if r.status_code == 200 else None
        except Exception:
            known = None
        if known is not None and path not in known:
            print(f"[backdrop] {name}: chosen backdrop {path} is not one of this title's backdrops on TMDB; using the default")
            return item["backdrop_path"]
        print(f"[backdrop] {name}: using the chosen backdrop {path}")
        return path
    return item["backdrop_path"]


rank_prefix = ""
manifest_items = []
custom_text = "Now Trending on"
_built = 0
for _rank, _it in enumerate(trending_items, 1):
    if _built >= TOTAL:
        break
    # only titles that have an English logo; otherwise skip and let the next one in the list move up
    try:
        _has_logo = get_logo(_it["media_type"], _it["id"], language="en")
    except Exception:
        _has_logo = None
    if not _has_logo:
        print(f"Skipped #{_rank} {_it.get('title') or _it.get('name')}: no English logo, next title moves up")
        continue
    rank_prefix = f"{_built + 1:02d}_"
    try:
        if _it["media_type"] == "movie":
            movie = _it
            title = movie["title"]
            overview = movie.get("overview", "")
            year = movie.get("release_date") or ""
            rating = round(movie.get("vote_average", 0), 1)
            genre = ", ".join(movie_genres.get(g, "") for g in movie.get("genre_ids", []) if g in movie_genres)
            _mins = get_movie_details(movie["id"]).get("runtime", 0)
            duration = f"{_mins // 60}h{_mins % 60}min" if _mins else "N/A"
            image_url = f"https://image.tmdb.org/t/p/original{_chosen_backdrop(movie)}"
            process_image(image_url, title, is_movie=True, genre=genre, year=year, rating=rating, duration=duration)
            plain = title
        else:
            tvshow = _it
            plain = tvshow["name"]
            title = truncate_overview(plain, 38)
            overview = tvshow.get("overview", "")
            year = tvshow.get("first_air_date") or ""
            rating = round(tvshow.get("vote_average", 0), 1)
            genre = ", ".join(tv_genres.get(g, "") for g in tvshow.get("genre_ids", []) if g in tv_genres)
            seasons = get_tv_show_details(tvshow["id"]).get("number_of_seasons", 0)
            image_url = f"https://image.tmdb.org/t/p/original{_chosen_backdrop(tvshow)}"
            process_image(image_url, title, is_movie=False, genre=genre, year=year, rating=rating, seasons=seasons)
    except Exception as exc:
        print(f"Skipped #{_rank}: {exc}")
        continue
    _file = f"{rank_prefix}{clean_filename(title)}.jpg"
    if os.path.exists(os.path.join(background_dir, _file)):
        _label = plain
        manifest_items.append({"file": _file, "title": _label[:300]})
        _built += 1
'''


LOGO_FALLBACK = '''
def get_logo(media_type, media_id, language):
    # English logos only, never SVG (the image library cannot draw those), best rated first.
    # TMDB sometimes hides an English logo when asked for "en" alone but returns it when asked for
    # a wide list of languages, so ask the narrow way first and the wide way second.
    asks = ["en", "en,null,xx,fr,de,es,it,pt,ja,ko,zh,ru"]
    usable, total, svgs = [], 0, 0
    for ask in asks:
        try:
            r = requests.get(f"{TMDB_BASE_URL}/{media_type}/{media_id}/images?include_image_language={ask}", headers=headers)
            if r.status_code != 200:
                print(f"[logo] {media_type} {media_id}: TMDB answered HTTP {r.status_code}; trying again or using the text title")
                continue
            logos = r.json().get("logos", [])
        except Exception as exc:
            print(f"[logo] {media_type} {media_id}: lookup failed ({exc}); trying again or using the text title")
            continue
        total = len(logos)
        svgs = sum(1 for l in logos if str(l.get("file_path", "")).lower().endswith(".svg"))
        usable = [l for l in logos if l.get("iso_639_1") == "en" and not str(l.get("file_path", "")).lower().endswith(".svg")]
        if usable:
            break
    if not usable:
        print(f"[logo] {media_type} {media_id}: no usable English logo ({total} logos found, {svgs} of them SVG); using the text title")
        return None
    best = sorted(usable, key=lambda l: (l.get("vote_average", 0), l.get("width", 0)), reverse=True)[0]
    return best["file_path"]
'''


def build(style, total):
    """Run the patched original script; returns the list of built images."""
    script = os.path.abspath(SCRIPTS[style])
    src = open(script, encoding="utf-8").read()
    if style == "normal":
        for needed in ("bckg.png", "overlay.png"):
            if not os.path.exists(os.path.join(os.path.dirname(script), needed)):
                sys.exit(f"The normal look needs {needed} in the repo (copy it from the original project)")
    # 1. fetch section
    src = cut(src, "# Endpoint for trending shows", "# Create a directory to save the backgrounds", NEW_FETCH)
    # 2. processing loops (to end of file)
    src = cut(src, "# Process each trending movie", None, NEW_LOOP)
    # 2c. logo lookup: keep the original, then fall back to the English-only logo and log why a logo is missing
    dg = "def get_logo(media_type, media_id, language):\n"
    assert src.count(dg) == 1, "get_logo changed upstream"
    src = src.replace(dg, LOGO_FALLBACK + "\n\ndef _orig_get_logo(media_type, media_id, language):\n")
    # 3. rank prefix in file names
    old = 'f"{clean_filename(title)}.jpg"'
    assert src.count(old) == 1, "filename pattern changed upstream"
    src = src.replace(old, 'f"{rank_prefix}{clean_filename(title)}.jpg"')
    # 4. no age filter (it is a trending list; we want the top 25 regardless)
    assert src.count("timedelta(days=90)") == 1, "age filter changed upstream"
    src = src.replace("timedelta(days=90)", "timedelta(days=36500)")
    # 5. skip pointless keyword lookups (the list is placeholders)
    import re
    src, n = re.subn(r"(?m)^excluded_keywords = \[.*?\]", "excluded_keywords = []", src, count=1)
    assert n == 1, "keyword list changed upstream"

    g = {"__name__": "__main__", "__file__": script, "TOTAL": total, "SKIP_TV_GENRES": SKIP_TV_GENRES}
    os.chdir(os.path.dirname(script))
    exec(compile(src, script + " (patched)", "exec"), g)
    return g["manifest_items"]



if STYLE == "debug":
    shutil.rmtree("debug", ignore_errors=True)
    os.makedirs("debug")
    for st in ("color", "normal"):
        built = build(st, 5)
        for it in built:
            shutil.copy(os.path.join("tmdb_backgrounds", it["file"]), os.path.join("debug", f"{LABELS[st]}_{it['file']}"))
        print(f"{st}: {len(built)} images")
    print("debug/ ready (nothing published)")
    sys.exit(0)

items = build(STYLE, TOTAL)
print(f"Built {len(items)} images")
if len(items) < MIN_OK:
    sys.exit(f"Only {len(items)} images were built (need {MIN_OK}); not publishing")

site = "site"
shutil.rmtree(site, ignore_errors=True)
os.makedirs(site)
for it in items:
    shutil.copy(os.path.join("tmdb_backgrounds", it["file"]), site)
manifest = {
    "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    "items": [{"title": it["title"], "image": f"{HOST}/{it['file']}"} for it in items],
}
with open(os.path.join(site, "manifest.json"), "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2, ensure_ascii=False)
open(os.path.join(site, ".nojekyll"), "w").close()
with open(os.path.join(site, "README.md"), "w") as f:
    f.write("Automatically generated weekly TMDB trending backdrops. Do not edit.\n"
            "This product uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB.\n")

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:42rem;margin:2rem auto;padding:0 1rem;line-height:1.6}}</style>
</head><body><h1>{title}</h1>{body}</body></html>"""

TERMS = """<p>TrendingTVBackdrops is a small hobby app that posts a weekly set of trending movie and TV
backdrop images to the subreddit r/WeeklyTVBackdrops. It is run by the moderators of that subreddit.</p>
<h2>Use</h2>
<p>The app is provided as is, with no guarantees of availability or accuracy. It posts images only to the
subreddit it is installed on and deletes its own posts from the previous week.</p>
<h2>Content</h2>
<p>Images and film and TV information come from TMDB. This product uses TMDB and the TMDB APIs but is not endorsed,
certified, or otherwise approved by TMDB. All artwork belongs to its respective owners.</p>
<h2>Removal requests</h2>
<p>If you own rights to any image and want it removed, contact us using the details below and it will be taken down promptly.</p>
<h2>Contact</h2><p>Send a message to the moderators of <a href="https://www.reddit.com/message/compose?to=/r/WeeklyTVBackdrops">r/WeeklyTVBackdrops</a> (modmail).</p>"""

PRIVACY = """<p>TrendingTVBackdrops does not collect, store or share any personal data about Reddit users.</p>
<ul><li>It does not read users' posts, comments or messages.</li>
<li>It does not use cookies, analytics or tracking.</li>
<li>It stores only technical state (which images it has already posted and the ids of its own posts) so it can
delete last week's posts.</li>
<li>It only reads one public file (a list of image links) from this website.</li></ul>
<p>Questions: send a message to the moderators of <a href="https://www.reddit.com/message/compose?to=/r/WeeklyTVBackdrops">r/WeeklyTVBackdrops</a> (modmail).</p>"""

for name, title, body in (("terms.html", "Terms and Conditions", TERMS), ("privacy.html", "Privacy Policy", PRIVACY)):
    with open(os.path.join(site, name), "w", encoding="utf-8") as f:
        f.write(PAGE.format(title=title, body=body))
print("site/ ready")
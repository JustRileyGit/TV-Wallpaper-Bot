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
from datetime import datetime, timezone

STYLE = sys.argv[1] if len(sys.argv) > 1 else "color"
SCRIPTS = {"color": "TMDB_color.py", "normal": "TMDB.py"}
LABELS = {"color": "colour", "normal": "classic"}
if STYLE not in SCRIPTS and STYLE != "debug":
    sys.exit(f"Unknown style {STYLE!r}; use color, normal or debug")

HOST = "https://justrileygit.github.io/TV-Backdrops"
TOTAL = 25
MIN_OK = 20  # refuse to publish a thin week

# TMDB TV genre ids to skip: Soap, Reality, Talk, News
SKIP_TV_GENRES = {10766, 10764, 10767, 10763}

# --- "Now streaming on ..." line (UK availability, data from TMDB / JustWatch) ---
import re
import requests
from datetime import timedelta

REGION = os.environ.get("STREAM_REGION", "GB")
STATUS = {"credit": False, "rating_logo": False, "logo": None}


def _api(path):
    base = os.environ["TMDB_BASE_URL"]
    hdrs = {"Authorization": f"Bearer {os.environ['TMDB_BEARER_TOKEN']}", "accept": "application/json"}
    r = requests.get(f"{base}{path}", headers=hdrs, timeout=30)
    r.raise_for_status()
    return r.json()


def _norm(name):
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("+", "plus"))


def _pick_provider(providers, networks):
    """Prefer the service the show was made for (its network), else the top-ranked one."""
    ranked = sorted(providers, key=lambda p: p.get("display_priority", 999))
    for n in networks:
        nn = _norm(n)
        if len(nn) < 3:
            continue
        for p in ranked:
            pn = _norm(p["provider_name"])
            if nn in pn or pn in nn:
                return p
    return ranked[0]


def _with_logo(prefix, prov):
    """Text before the service logo; falls back to the plain name if the logo can't be fetched."""
    from io import BytesIO
    from PIL import Image
    path = prov.get("logo_path")
    if path:
        try:
            r = requests.get(f"https://image.tmdb.org/t/p/w154{path}", timeout=30)
            r.raise_for_status()
            STATUS["logo"] = Image.open(BytesIO(r.content)).convert("RGBA")
            return prefix
        except Exception as exc:
            print(f"No logo for {prov.get('provider_name')}: {exc}")
    return f"{prefix} {prov['provider_name']}"


def _fmt_day(d):
    return f"{d.day} {d.strftime('%b')}"


def _availability(item):
    """Returns the text for the status line and records whether to show the JustWatch credit."""
    STATUS["credit"] = False
    STATUS["rating_logo"] = False
    STATUS["logo"] = None
    kind, tid = item["media_type"], item["id"]
    try:
        prov = _api(f"/{kind}/{tid}/watch/providers").get("results", {}).get(REGION, {})
        flat = [p for p in prov.get("flatrate", []) if "with ads" not in p["provider_name"].lower()]
        if flat:
            networks = []
            if kind == "tv":
                networks = [n.get("name", "") for n in _api(f"/tv/{tid}").get("networks", [])]
            STATUS.update(credit=True, rating_logo=True)
            return _with_logo("Now streaming on", _pick_provider(flat, networks))
        free = prov.get("free", []) + prov.get("ads", [])
        if free:
            STATUS.update(credit=True, rating_logo=True)
            return _with_logo("Free on", _pick_provider(free, []))
        has_rent, has_buy = bool(prov.get("rent")), bool(prov.get("buy"))
        if kind == "movie" and not (has_rent or has_buy):
            dates = []
            for entry in _api(f"/movie/{tid}/release_dates").get("results", []):
                if entry.get("iso_3166_1") == REGION:
                    for rd in entry.get("release_dates", []):
                        if rd.get("type") in (2, 3) and rd.get("release_date"):
                            dates.append(datetime.fromisoformat(rd["release_date"].replace("Z", "+00:00")).date())
            if dates:
                first = min(dates)
                today = datetime.now(timezone.utc).date()
                if first > today or (today - first).days <= 100:
                    STATUS["rating_logo"] = True
                    return "In cinemas"
        if has_rent or has_buy:
            STATUS.update(credit=True, rating_logo=True)
            return "Available to rent or buy" if (has_rent and has_buy) else ("Available to buy" if has_buy else "Available to rent")
    except Exception as exc:
        print(f"No availability info for {kind} {tid}: {exc}")
    return ""


def availability(item):
    text = _availability(item)
    print(f"[status] {item['media_type']} {item['id']}: {text}")
    return text


def STATUS_DRAW(bckg, draw, pos, font, tmdblogo, logo_xy, text):
    """The status line is just text now (blank when there is no data). The credit is added for JustWatch data."""
    from PIL import ImageFont, Image, ImageDraw, ImageChops
    if STATUS["logo"] is not None and text:
        bb = draw.textbbox((0, 0), "Ag", font=font)
        h = int((bb[3] - bb[1]) * 1.6)
        logo = STATUS["logo"].resize((h, h))
        mask = Image.new("L", (h, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, h - 1, h - 1), radius=h // 5, fill=255)
        alpha = ImageChops.multiply(logo.getchannel("A"), mask)
        x = int(pos[0] + draw.textlength(text + " ", font=font))
        y = int(pos[1] + bb[1] + ((bb[3] - bb[1]) - h) // 2)
        bckg.paste(logo.convert("RGB"), (x, y), alpha)



def INFO_DRAW(draw, bckg, pos, font, shadow_offset, shadow_color, color, info_text, rating_text, tmdblogo):
    """Info line. Normal: 'Genre - Year - Length - TMDB: 7.4'. With availability data: the TMDB logo replaces 'TMDB:'."""
    if not STATUS["rating_logo"]:
        draw.text((pos[0] + shadow_offset, pos[1] + shadow_offset), info_text, font=font, fill=shadow_color)
        draw.text(pos, info_text, font=font, fill=color)
        return
    num = rating_text.replace("TMDB: ", "")
    prefix = info_text[: len(info_text) - len(rating_text)]
    x = pos[0] + draw.textlength(prefix, font=font)
    bbox = draw.textbbox((0, 0), "Ag", font=font)
    h = int((bbox[3] - bbox[1]) * 0.8)
    logo = tmdblogo.convert("RGBA")
    logo = logo.resize((max(1, int(logo.width * h / logo.height)), h))
    ly = pos[1] + bbox[1] + ((bbox[3] - bbox[1]) - h) // 2
    draw.text((pos[0] + shadow_offset, pos[1] + shadow_offset), prefix, font=font, fill=shadow_color)
    draw.text(pos, prefix, font=font, fill=color)
    bckg.paste(logo, (int(x), int(ly)), logo)
    nx = x + logo.width + 14
    draw.text((nx + shadow_offset, pos[1] + shadow_offset), num, font=font, fill=shadow_color)
    draw.text((nx, pos[1]), num, font=font, fill=color)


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
for _page in (1, 2, 3):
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
    if len(trending_items) >= TOTAL:
        break
trending_items = trending_items[:TOTAL]
print(f"Selected {len(trending_items)} trending items")

'''

NEW_LOOP = '''# --- patched: one mixed loop in trending order ---
rank_prefix = ""
manifest_items = []
custom_text = "Now Trending on"
for _rank, _it in enumerate(trending_items, 1):
    rank_prefix = f"{_rank:02d}_"
    custom_text = availability(_it)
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
            image_url = f"https://image.tmdb.org/t/p/original{movie['backdrop_path']}"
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
            image_url = f"https://image.tmdb.org/t/p/original{tvshow['backdrop_path']}"
            process_image(image_url, title, is_movie=False, genre=genre, year=year, rating=rating, seasons=seasons)
    except Exception as exc:
        print(f"Skipped #{_rank}: {exc}")
        continue
    _file = f"{rank_prefix}{clean_filename(title)}.jpg"
    if os.path.exists(os.path.join(background_dir, _file)):
        _label = plain
        manifest_items.append({"file": _file, "title": _label[:300]})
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
    # 2b. status line: replace the fixed "Now Trending on" logo with the availability logic
    if style == "color":
        a = "        bckg.paste(tmdblogo, (680, custom_position[1] + 20), tmdblogo)\n"
        assert src.count(a) == 1, "colour logo line changed upstream"
        src = src.replace(a, "        STATUS_DRAW(bckg, draw, custom_position, font_custom, tmdblogo, (680, custom_position[1] + 20), custom_text)\n")
    else:
        a = "        bckg.paste(tmdblogo, (680, 890), tmdblogo)\n"
        b = "        draw.text(custom_position, custom_text, font=font_custom, fill=metadata_color)\n"
        assert src.count(a) == 1 and src.count(b) == 1, "classic logo lines changed upstream"
        src = src.replace(a, "        pass\n")
        src = src.replace(b, b + "        STATUS_DRAW(bckg, draw, custom_position, font_custom, tmdblogo, (680, 890), custom_text)\n")
    import re as _re
    pat = _re.compile(r"( +)draw\.text\(\(info_position\[0\] \+ shadow_offset, info_position\[1\] \+ shadow_offset\),\s*info_text, font=font_overview, fill=shadow_color\)\n +draw\.text\(info_position, info_text, font=font_overview, fill=overview_color\)\n")
    assert len(pat.findall(src)) == 1, "info line changed upstream"
    src = pat.sub(lambda m: m.group(1) + "INFO_DRAW(draw, bckg, info_position, font_overview, shadow_offset, shadow_color, overview_color, info_text, rating_text, tmdblogo)\n", src)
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

    g = {"__name__": "__main__", "__file__": script, "TOTAL": total, "SKIP_TV_GENRES": SKIP_TV_GENRES,
         "availability": availability, "STATUS_DRAW": STATUS_DRAW, "INFO_DRAW": INFO_DRAW}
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
"""Memorial check: has a very famous person died recently?

Usage:
    python memorial.py              dry run (default): prints what it found, makes the pictures, publishes nothing
    python memorial.py --mock FILE  use made-up data from a JSON file instead of the internet (for testing)

How it decides (all of these must be true before it makes a memorial):
  1. The person is among TMDB's most popular people (top PAGES x 20).
  2. TMDB lists a date of death within the last WINDOW_DAYS days.
  3. Wikidata (a separate source) lists a date of death within 1 day of TMDB's,
     and the same date of birth. If the two disagree, nothing is made and the reason is printed.

Output: memorial/ folder with one .jpg per person plus memorial.json (nothing is posted from here).
"""
import ast
import json
import os
import re
import sys
import textwrap
from datetime import date, datetime, timedelta, timezone
from io import BytesIO

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PAGES = int(os.environ.get("MEMORIAL_PAGES", "15"))  # 15 pages x 20 people = the top 300
WINDOW_DAYS = int(os.environ.get("MEMORIAL_WINDOW_DAYS", "10"))
OUT = "memorial"
W, H = 3840, 2160
TMDB = os.environ.get("TMDB_BASE_URL", "https://api.themoviedb.org/3")
UA = {"User-Agent": "TV-Wallpaper-Bot/1.0 (hobby project; memorial check)"}


# ---------------------------------------------------------------- data sources
class Live:
    """Real TMDB + Wikidata."""

    def __init__(self):
        import requests

        self.requests = requests
        token = os.environ.get("TMDB_BEARER_TOKEN")
        if not token:
            sys.exit("TMDB_BEARER_TOKEN is not set")
        self.auth = {"Authorization": f"Bearer {token}", "accept": "application/json"}

    def _get(self, url, headers, params=None):
        for attempt in range(4):
            r = self.requests.get(url, headers=headers, params=params, timeout=30)
            if r.status_code in (429, 500, 502, 503, 504):
                import time

                time.sleep(2 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        r.raise_for_status()

    def popular(self, page):
        return self._get(f"{TMDB}/person/popular", self.auth, {"page": page, "language": "en-GB"}).json()["results"]

    def person(self, pid):
        return self._get(f"{TMDB}/person/{pid}", self.auth, {"language": "en-GB"}).json()

    def external_ids(self, pid):
        return self._get(f"{TMDB}/person/{pid}/external_ids", self.auth).json()

    def search(self, name):
        return self._get(f"{TMDB}/search/person", self.auth, {"query": name, "language": "en-GB"}).json()["results"]

    def wikidata(self, qid):
        r = self._get(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json", UA)
        return r.json()["entities"][qid]

    def credits(self, pid):
        """Their best-known work: titles, and the backdrop of the best-known one."""
        data = self._get(f"{TMDB}/person/{pid}/combined_credits", self.auth, {"language": "en-GB"}).json()
        skip_genres = {10766, 10764, 10767, 10763}  # soap, reality, talk, news
        rows = []
        for c in data.get("cast", []):
            if skip_genres & set(c.get("genre_ids", [])):
                continue
            if "self" in (c.get("character") or "").lower():
                continue
            rows.append(c)
        rows.sort(key=lambda c: c.get("vote_count", 0), reverse=True)
        works, seen, roles = [], set(), []
        for c in rows:
            t = c.get("title") or c.get("name")
            if t and t not in seen:
                seen.add(t)
                works.append(t)
            ch = re.sub(r"\(.*?\)|\bvoice\b|\buncredited\b", "", c.get("character") or "", flags=re.I)
            ch = ch.split("/")[0].strip(" ,-")
            if ch and ch.lower() not in {r.lower() for r in roles} and len(ch) <= 30:
                roles.append(ch)
        back = next((c["backdrop_path"] for c in rows if c.get("backdrop_path")), None)
        return works[:3], back, roles[:2]

    def backdrop(self, path):
        r = self._get(f"https://image.tmdb.org/t/p/original{path}", UA)
        return Image.open(BytesIO(r.content)).convert("RGB")


class Mock:
    """Made-up data from a JSON file, so the logic can be tested without the internet."""

    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            self.d = json.load(f)

    def popular(self, page):
        return self.d["popular"] if page == 1 else []

    def person(self, pid):
        return self.d["person"][str(pid)]

    def external_ids(self, pid):
        return self.d["external_ids"][str(pid)]

    def wikidata(self, qid):
        if qid not in self.d["wikidata"]:
            raise KeyError(qid)
        return self.d["wikidata"][qid]

    def credits(self, pid):
        c = self.d.get("credits", {}).get(str(pid), {})
        return c.get("works", []), c.get("backdrop"), c.get("roles", [])

    def backdrop(self, path):
        # use a supplied picture if there is one (--backdrop FILE), else a plain stand-in
        if os.environ.get("MEMORIAL_BACKDROP"):
            return Image.open(os.environ["MEMORIAL_BACKDROP"]).convert("RGB")
        im = Image.new("RGB", (1920, 1080), (20, 30, 52))
        d = ImageDraw.Draw(im)
        for i in range(0, 1920, 6):
            d.line((i, 0, i - 500, 1080), fill=(20 + i // 40, 34 + i // 30, 62 + i // 20), width=6)
        return im.filter(ImageFilter.GaussianBlur(3))


# ---------------------------------------------------------------- the decision
def wd_date(entity, prop):
    """Return a date from a Wikidata claim, only if it is precise to the day."""
    try:
        v = entity["claims"][prop][0]["mainsnak"]["datavalue"]["value"]
        if v.get("precision", 0) < 11:
            return None
        return datetime.strptime(v["time"][1:11], "%Y-%m-%d").date()
    except (KeyError, IndexError, ValueError):
        return None


def parse_date(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def find_memorials(src, today):
    found, notes = [], []
    seen = 0
    for page in range(1, PAGES + 1):
        batch = src.popular(page)
        if not batch:
            break
        for p in batch:
            seen += 1
            info = src.person(p["id"])
            died = parse_date(info.get("deathday"))
            if not died:
                continue
            age_days = (today - died).days
            name = info.get("name") or p.get("name")
            if age_days < 0 or age_days > WINDOW_DAYS:
                notes.append(f"SKIP {name}: died {died}, outside the {WINDOW_DAYS}-day window")
                continue
            born = parse_date(info.get("birthday"))
            qid = src.external_ids(p["id"]).get("wikidata_id")
            if not qid:
                notes.append(f"BLOCKED {name}: TMDB says died {died}, but there is no Wikidata entry to confirm it")
                continue
            try:
                ent = src.wikidata(qid)
            except Exception as exc:  # network or missing entry
                notes.append(f"BLOCKED {name}: could not read Wikidata ({exc})")
                continue
            wd_died, wd_born = wd_date(ent, "P570"), wd_date(ent, "P569")
            if not wd_died:
                notes.append(f"BLOCKED {name}: TMDB says died {died}, Wikidata has no exact death date yet")
                continue
            if abs((wd_died - died).days) > 1:
                notes.append(f"BLOCKED {name}: TMDB says died {died}, Wikidata says {wd_died} (disagree)")
                continue
            if born and wd_born and born != wd_born:
                notes.append(f"BLOCKED {name}: birth dates differ (TMDB {born}, Wikidata {wd_born})")
                continue
            found.append(
                {
                    "tmdb_id": p["id"],
                    "name": name,
                    "born": str(born or wd_born or ""),
                    "died": str(died),
                    "wikidata_id": qid,
                    "description": (ent.get("descriptions", {}).get("en", {}) or {}).get("value", ""),
                    "place": info.get("place_of_birth") or "",
                    "department": info.get("known_for_department", "Actor").replace("Acting", "Actor"),
                    "popularity": p.get("popularity"),
                }
            )
            notes.append(f"CONFIRMED {name}: died {died} (TMDB) / {wd_died} (Wikidata)")
    notes.append(f"Looked at {seen} popular people.")
    return found, notes


# ---------------------------------------------------------------- the picture
# The weekly wallpapers are drawn by TMDB_color.py. To keep the memorial identical in layout
# (so the apps row on the TV never covers anything), we reuse that file's own drawing
# functions instead of copying them: they are read out of the file here, not run.
HERE = os.path.dirname(os.path.abspath(__file__))
_WANTED = {"vignette_side", "create_blurry_background", "generate_background_fast", "resize_logo"}


def load_house_style():
    src = open(os.path.join(HERE, "TMDB_color.py"), encoding="utf-8").read()
    funcs = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in _WANTED]
    ns = {"np": np, "Image": Image, "ImageFilter": ImageFilter, "ImageDraw": ImageDraw, "ImageFont": ImageFont}
    exec(compile(ast.Module(body=funcs, type_ignores=[]), "TMDB_color.py", "exec"), ns)
    return ns


def load_font(size):
    for path in (os.path.join(HERE, "Roboto-Light.ttf"), "Roboto-Light.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


TRIBUTE = os.environ.get("MEMORIAL_TRIBUTE", "Forever in our hearts. Thank you for the memories.")


MONTHS_FULL = ["January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December"]


def load_notes():
    """Optional hand-written lines about a person, kept in memorial_notes.json: {"<tmdb id>": "text"}."""
    try:
        with open(os.path.join(HERE, "memorial_notes.json"), encoding="utf-8") as f:
            return {k: v for k, v in json.load(f).items() if not k.startswith("_")}
    except (OSError, ValueError):
        return {}


def short_bio(person):
    """About the person, not their work. A hand-written note wins if there is one;
    otherwise a gentle line built only from plain facts (never copied sentences)."""
    note = load_notes().get(str(person.get("tmdb_id")), "").strip()
    if note:
        return note
    parts = []
    born = parse_date(person.get("born"))
    place = (person.get("place") or "").strip()
    if len(place) > 45 and "," in place:  # "Town, County, Region, Country" -> "Town, Country"
        bits = [x.strip() for x in place.split(",")]
        place = f"{bits[0]}, {bits[-1]}"
    if born and place and len(place) <= 45:
        parts.append(f"Born in {place} on {born.day} {MONTHS_FULL[born.month - 1]} {born.year}.")
    elif born:
        parts.append(f"Born on {born.day} {MONTHS_FULL[born.month - 1]} {born.year}.")
    parts.append("Loved by millions around the world.")
    return " ".join(parts)


def make_image(person, backdrop):
    """Same canvas, backdrop position, text positions and fonts as the weekly colour wallpapers."""
    style = load_house_style()
    img = style["generate_background_fast"](backdrop, target_width=3000)
    d = ImageDraw.Draw(img)
    shadow, white, off = "black", "white", 2

    # name (where the title/logo normally goes), shrunk if very long
    name = person["name"]
    size = 190
    while size > 100 and d.textlength(name, font=load_font(size)) > 2300:
        size -= 10
    f_title = load_font(size)
    d.text((200 + off, 420 + off), name, font=f_title, fill=shadow)
    d.text((200, 420), name, font=f_title, fill=white)

    # info line (where genre . year . seasons . rating normally goes)
    f50 = load_font(50)
    born_y, died_y = (person.get("born") or "")[:4], person["died"][:4]
    bits = [f"{born_y} \u2013 {died_y}" if born_y else died_y]
    if person.get("age"):
        bits.append(f"Age {person['age']}")
    info = "  \u2022  ".join(bits)
    d.text((210 + off, 650 + off), info, font=f50, fill=shadow)
    d.text((210, 650), info, font=f50, fill=white)

    # short biography (where the overview normally goes)
    bio = short_bio(person)
    text = "\n".join(textwrap.wrap(bio, width=65, max_lines=3, placeholder=" ...")) if bio else ""
    if text:
        d.text((210 + off, 730 + off), text, font=f50, fill=shadow)
        d.text((210, 730), text, font=f50, fill=white)
    lh = f50.getbbox("A")[3] - f50.getbbox("A")[1]
    lines = len(text.split("\n")) if text else 0
    cy = 730 + lh * lines + 100

    # tribute + "In Loving Memory" (where "Now Trending on" normally sits; no TMDB logo)
    f60 = load_font(60)
    for i, line in enumerate((TRIBUTE, "In Loving Memory")):
        y = cy + i * 90
        d.text((210 + off, y + off), line, font=f60, fill=shadow)
        d.text((210, y), line, font=f60, fill=white)
    return img.convert("RGB")


def who(src, name):
    """Diagnostic: show what TMDB and Wikidata currently say about one named person."""
    print(f"LOOKUP {name}")
    for r in src.search(name)[:3]:
        info = src.person(r["id"])
        qid = src.external_ids(r["id"]).get("wikidata_id")
        wd = ""
        if qid:
            try:
                ent = src.wikidata(qid)
                wd = f"Wikidata {qid}: born {wd_date(ent, 'P569')}, died {wd_date(ent, 'P570')}"
            except Exception as exc:
                wd = f"Wikidata {qid}: unreadable ({exc})"
        print(f"  TMDB id {r['id']} {info.get('name')}: popularity {r.get('popularity')}, "
              f"born {info.get('birthday')}, died {info.get('deathday')}; {wd or 'no Wikidata id'}")


def main():
    if "--who" in sys.argv:
        who(Live(), sys.argv[sys.argv.index("--who") + 1])
        return
    mock = None
    if "--mock" in sys.argv:
        mock = sys.argv[sys.argv.index("--mock") + 1]
    src = Mock(mock) if mock else Live()
    today = datetime.now(timezone.utc).date()
    if mock and "today" in src.d:
        today = parse_date(src.d["today"])

    found, notes = find_memorials(src, today)
    print("DRY RUN: nothing is posted from this script.")
    for n in notes:
        print(" ", n)

    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        os.remove(os.path.join(OUT, f))
    items = []
    for p in found:
        try:
            works, back, roles = src.credits(p["tmdb_id"])
            if not back and not mock:
                raise ValueError("none of their work has a backdrop on TMDB")
            p["works"] = works
            p["roles"] = roles
            born = parse_date(p.get("born"))
            died = parse_date(p["died"])
            if born and died:
                p["age"] = died.year - born.year - ((died.month, died.day) < (born.month, born.day))
            img = make_image(p, src.backdrop(back))
        except Exception as exc:
            print(f"  BLOCKED {p['name']}: could not build the picture ({exc})")
            continue
        fname = f"memorial_{p['tmdb_id']}.jpg"
        img.save(os.path.join(OUT, fname), quality=90)
        yrs = f" ({p['born'][:4]}–{p['died'][:4]})" if p.get("born") else f" ({p['died'][:4]})"
        items.append(
            {"title": f"In memory of {p['name']}{yrs}", "file": fname, "tmdb_id": p["tmdb_id"],
             "died": p["died"], "wikidata_id": p["wikidata_id"]}
        )
    with open(os.path.join(OUT, "memorial.json"), "w", encoding="utf-8") as f:
        json.dump({"generated": str(today), "items": items}, f, indent=2, ensure_ascii=False)
    print(f"Memorials made: {len(items)}")


if __name__ == "__main__":
    main()

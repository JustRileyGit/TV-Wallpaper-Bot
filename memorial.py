"""Memorial check: has a very famous person died recently?

Usage:
    python memorial.py              dry run (default): prints what it found, makes the pictures, publishes nothing
    python memorial.py --mock FILE  use made-up data from a JSON file instead of the internet (for testing)

How it decides (all of these must be true before it makes a memorial):
  1. Wikidata lists them as dying within the last WINDOW_DAYS days and they have a Wikipedia page in
     at least MIN_LANGS languages (the measure of being famous worldwide, whatever their job).
  2. They are on TMDB, TMDB lists a date of death within 1 day of Wikidata's, and the same birth date.
  3. At least MIN_OUTLETS different news outlets have a headline saying they died.
  If anything is missing or disagrees, nothing is made and the reason is printed.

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

WINDOW_DAYS = int(os.environ.get("MEMORIAL_WINDOW_DAYS", "5"))
MIN_LANGS = int(os.environ.get("MEMORIAL_MIN_LANGUAGES", "50"))  # Wikipedia language editions = worldwide fame
MIN_OUTLETS = int(os.environ.get("MEMORIAL_MIN_OUTLETS", "2"))  # different news outlets that must report it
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
        import time

        r = None
        for attempt in range(4):
            try:
                r = self.requests.get(url, headers=headers, params=params, timeout=60)
            except (self.requests.Timeout, self.requests.ConnectionError):
                if attempt == 3:
                    raise
                time.sleep(3 * (attempt + 1))
                continue
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(3 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        r.raise_for_status()

    def popular(self, page):
        return self._get(f"{TMDB}/person/popular", self.auth, {"page": page, "language": "en-GB"}).json()["results"]

    def person(self, pid):
        return self._get(f"{TMDB}/person/{pid}", self.auth, {"language": "en-GB"}).json()

    def recent_deaths(self, start, end):
        """Wikidata: people who died between two dates, with how many Wikipedia languages cover them."""
        q = f"""SELECT ?p ?pLabel ?dod ?links WHERE {{
          ?p wdt:P31 wd:Q5; wdt:P570 ?dod; wikibase:sitelinks ?links.
          FILTER(?dod >= "{start}T00:00:00Z"^^xsd:dateTime && ?dod < "{end + timedelta(days=1)}T00:00:00Z"^^xsd:dateTime)
          FILTER(?links >= 20)
          SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
        }} ORDER BY DESC(?links) LIMIT 150"""
        r = self._get("https://query.wikidata.org/sparql", {**UA, "Accept": "application/sparql-results+json"}, {"query": q})
        out = []
        for b in r.json()["results"]["bindings"]:
            out.append({"qid": b["p"]["value"].rsplit("/", 1)[-1], "name": b["pLabel"]["value"],
                        "links": int(b["links"]["value"])})
        return out

    def tmdb_id(self, qid):
        res = self._get(f"{TMDB}/find/{qid}", self.auth, {"external_source": "wikidata_id"}).json().get("person_results", [])
        return res[0]["id"] if res else None

    def news(self, name):
        """Different news outlets with a headline saying this person died (last 7 days, Google News)."""
        import xml.etree.ElementTree as ET
        from urllib.parse import quote

        q = quote(f'"{name}" (dies OR died OR death OR dead) when:7d')
        r = self._get(f"https://news.google.com/rss/search?q={q}&hl=en-GB&gl=GB&ceid=GB:en", UA)
        last = name.split()[-1].lower()
        word = re.compile(r"\b(dies|died|dead|death|passes away|passed away|obituary|rip|mourn\w*|tribute\w*)\b", re.I)
        outlets, heads = set(), []
        for it in ET.fromstring(r.content).iter("item"):
            title = it.findtext("title") or ""
            src = (it.findtext("source") or "").strip() or title.rsplit(" - ", 1)[-1]
            if last in title.lower() and word.search(title):
                outlets.add(src)
                heads.append(title)
        return len(outlets), heads[:3]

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

    def commons_candidates(self, qid):
        """Landscape photos from the person's own Wikimedia Commons category, only ones with a licence that
        allows reuse with credit. Returns [("landscape", url, label, credit_text)], biggest first."""
        ent = self.wikidata(qid)
        cat = ent["claims"]["P373"][0]["mainsnak"]["datavalue"]["value"]
        api = "https://commons.wikimedia.org/w/api.php"
        cats = [cat]
        try:  # their category usually holds only a few files; the rest sit in sub-categories
            sub = self._get(api, UA, {"action": "query", "format": "json", "list": "categorymembers",
                                      "cmtitle": f"Category:{cat}", "cmtype": "subcat", "cmlimit": 40}).json()
            cats += [m["title"].split(":", 1)[1] for m in sub.get("query", {}).get("categorymembers", [])]
        except Exception:
            pass
        pages = {}
        for c in cats[:25]:
            j = self._get(
                api, UA,
                {"action": "query", "format": "json", "generator": "categorymembers", "gcmtitle": f"Category:{c}",
                 "gcmtype": "file", "gcmlimit": 60, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
                 "iiurlwidth": 2560},
            ).json()
            pages.update(j.get("query", {}).get("pages", {}) or {})
        rows = []
        stats = {"files": 0, "big landscape": 0, "licence ok": 0}
        lic_seen = {}
        for pg in pages.values():
            stats["files"] += 1
            ii = (pg.get("imageinfo") or [{}])[0]
            w, h, md = ii.get("width", 0), ii.get("height", 0), ii.get("extmetadata", {})
            lic = (md.get("LicenseShortName", {}).get("value") or "").strip()
            low = lic.lower()
            ok_lic = low.startswith(("cc by", "cc0", "public domain", "pd")) and " nc" not in low and " nd" not in low
            if ii.get("mime") not in ("image/jpeg", "image/png") or w < 2000 or not 1.4 <= w / max(h, 1) <= 2.2:
                continue
            stats["big landscape"] += 1
            lic_seen[lic or "none"] = lic_seen.get(lic or "none", 0) + 1
            if not ok_lic or md.get("NonFree", {}).get("value", "").lower() == "true":
                continue
            stats["licence ok"] += 1
            artist = re.sub(r"<[^>]+>", "", md.get("Artist", {}).get("value") or "").strip() or "Unknown author"
            artist = re.sub(r"\s+", " ", artist)[:60]
            credit = f"Photo: {artist} / {lic}, via Wikimedia Commons"
            rows.append((w, ii.get("thumburl") or ii["url"], f"Commons photo {pg.get('title', '')}", credit))
        rows.sort(key=lambda r: -r[0])
        print(f"    Commons category '{cat}' (+{len(cats) - 1} sub-categories): {stats}; licences seen on big landscape files: {lic_seen}")
        return [("landscape", u, lab, cr) for _, u, lab, cr in rows[:10]]

    def _download(self, path, size="original"):
        r = self._get(f"https://image.tmdb.org/t/p/{size}{path}", UA)
        return Image.open(BytesIO(r.content)).convert("RGB")

    # ---- face tools (OpenCV's YuNet finds faces, SFace tells people apart; model files are fetched by the workflow)
    def _faces(self, img):
        """All clear faces in a picture: [{"box": (x, y, w, h) as fractions, "score", "feat"}]."""
        import cv2

        if not hasattr(self, "_fd"):
            for f in ("yunet.onnx", "sface.onnx"):
                if not os.path.exists(os.path.join(HERE, f)) and not os.path.exists(f):
                    raise RuntimeError(f"face model {f} is missing")
            p = lambda f: os.path.join(HERE, f) if os.path.exists(os.path.join(HERE, f)) else f
            self._fd = cv2.FaceDetectorYN.create(p("yunet.onnx"), "", (320, 320), 0.6, 0.3, 20)
            self._fr = cv2.FaceRecognizerSF.create(p("sface.onnx"), "")
        a = np.array(img.convert("RGB"))[:, :, ::-1].copy()
        h, w = a.shape[:2]
        k = min(1.0, 1280 / max(w, h))
        if k < 1:
            a = cv2.resize(a, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA)
        h, w = a.shape[:2]
        self._fd.setInputSize((w, h))
        _, rows = self._fd.detect(a)
        out = []
        for r in (rows if rows is not None else []):
            x, y, fw, fh = [float(v) for v in r[:4]]
            ix, iy, iw, ih = max(0, int(x)), max(0, int(y)), int(fw), int(fh)
            crop = cv2.cvtColor(a[iy:iy + ih, ix:ix + iw], cv2.COLOR_BGR2GRAY) if iw > 8 and ih > 8 else None
            sharp = float(cv2.Laplacian(cv2.resize(crop, (96, 96), interpolation=cv2.INTER_AREA), cv2.CV_64F).var()) if crop is not None else 0.0
            feat = self._fr.feature(self._fr.alignCrop(a, r))
            out.append({"box": (x / w, y / h, fw / w, fh / h), "score": float(r[-1]), "feat": feat, "sharp": sharp})
        return out

    def _same(self, feat, refs):
        import cv2

        return max(float(self._fr.match(feat, r, cv2.FaceRecognizerSF_FR_COSINE)) for r in refs)

    def _reference_faces(self, pid):
        """What this person looks like, from their own TMDB profile photos (needs at least 2 clear ones)."""
        profiles = self._get(f"{TMDB}/person/{pid}/images", self.auth).json().get("profiles", [])
        profiles = [p for p in profiles if p.get("width", 0) >= 500]
        profiles.sort(key=lambda p: (p.get("vote_average", 0), p.get("vote_count", 0)), reverse=True)
        refs, notes = [], []
        for p in profiles[:14]:
            try:
                fs = self._faces(self._download(p["file_path"], "w780"))
            except Exception as exc:
                notes.append(f"error {exc}")
                continue
            fs.sort(key=lambda f: -f["box"][2] * f["box"][3])
            if not fs or fs[0]["score"] < 0.8:
                notes.append(f"no clear face ({len(fs)} found)")
            elif len(fs) > 1 and fs[1]["box"][2] * fs[1]["box"][3] > 0.25 * fs[0]["box"][2] * fs[0]["box"][3]:
                notes.append("more than one face")
            else:
                refs.append(fs[0]["feat"])
        print(f"    reference photos: {len(refs)} usable of {min(len(profiles), 14)} ({notes[:6]})")
        if len(refs) < 2:
            raise ValueError(f"only {len(refs)} clear reference photo(s) of them on TMDB, cannot confirm who is in a still")
        return refs

    def _stills(self, pid):
        """Landscape stills (no text on them) from their work, newest work first: [(path, label)]."""
        data = self._get(f"{TMDB}/person/{pid}/combined_credits", self.auth, {"language": "en-GB"}).json()
        skip_genres = {10766, 10764, 10767, 10763}  # soap, reality, talk, news
        rows = []
        for c in data.get("cast", []):
            if skip_genres & set(c.get("genre_ids", [])) or "self" in (c.get("character") or "").lower():
                continue
            if not (c.get("release_date") or c.get("first_air_date")):
                continue
            rows.append(c)
        rows.sort(key=lambda c: c.get("release_date") or c.get("first_air_date"), reverse=True)
        seen, out = set(), []
        for c in rows:
            key = (c["media_type"], c["id"])
            if key in seen:
                continue
            seen.add(key)
            if len(seen) > 30:
                break
            try:
                imgs = self._get(f"{TMDB}/{c['media_type']}/{c['id']}/images", self.auth,
                                 {"include_image_language": "null"}).json().get("backdrops", [])
            except Exception:
                continue
            imgs = [i for i in imgs if i.get("iso_639_1") in (None, "") and i.get("width", 0) >= 1920
                    and 1.7 <= i.get("aspect_ratio", 0) <= 1.8]
            imgs.sort(key=lambda i: (i.get("vote_average", 0), i.get("vote_count", 0)), reverse=True)
            title = c.get("title") or c.get("name")
            yr = (c.get("release_date") or c.get("first_air_date"))[:4]
            for i in imgs[:6]:
                out.append((i["file_path"], f"{title} ({yr})"))
        return out

    def photo(self, pid, qid=None):
        """Find a landscape still where this person is alone and clearly recognisable, or refuse.
        Looks through their work newest to oldest. A still is used only if: exactly one face, big and sharp
        enough, on the right-hand side (text sits on the left), and that face matches the person's own
        TMDB profile photos. If nothing passes, raise, and no memorial is made."""
        self.photo_kind, self.photo_note, self.photo_credit = "landscape", "", ""
        refs = self._reference_faces(pid)
        cands = []
        try:  # pictures TMDB itself has tagged with this person come first
            for t in self._get(f"{TMDB}/person/{pid}/tagged_images", self.auth).json().get("results", []):
                if t.get("image_type") == "backdrop" and 1.7 <= t.get("aspect_ratio", 0) <= 1.8 and t.get("width", 0) >= 1920:
                    m = t.get("media") or {}
                    cands.append((t["file_path"], f"tagged picture from {m.get('title') or m.get('name') or '?'}"))
        except Exception:
            pass
        cands += self._stills(pid)
        print(f"    {len(refs)} reference photos, {len(cands)} candidate stills to look through")
        tally = {}
        for path, label in cands[:90]:
            try:
                fs = self._faces(self._download(path, "w1280"))
            except Exception as exc:
                tally["error"] = tally.get("error", 0) + 1
                continue
            real = [f for f in fs if f["score"] >= 0.6]
            if len(real) != 1 or real[0]["score"] < 0.9:
                tally["not exactly one face"] = tally.get("not exactly one face", 0) + 1
                continue
            f = real[0]
            x, y, fw, fh = f["box"]
            cx = x + fw / 2
            if not 0.08 <= fw <= 0.40:
                why = "face too small or too big"
            elif not 0.45 <= cx <= 0.92:
                why = "face not on the right side"
            elif y < 0.02 or y + fh > 0.80:
                why = "face too near the top or bottom"
            elif f["sharp"] < 30:
                why = "face too blurry"
            else:
                sim = self._same(f["feat"], refs)
                if sim < 0.38:
                    why = f"not recognised as them (match {sim:.2f})"
                else:
                    self.photo_note = f"{label}, {path} (match {sim:.2f}, face {fw:.0%} wide, sharpness {f['sharp']:.0f})"
                    print(f"    looked at {sum(tally.values()) + 1} stills; rejected: {tally}")
                    return self._download(path)
            tally[why.split(" (")[0]] = tally.get(why.split(" (")[0], 0) + 1
        raise ValueError(f"no still passed the checks (looked at {min(len(cands), 90)}): {tally}")


class Mock:
    """Made-up data from a JSON file, so the logic can be tested without the internet."""

    photo_kind, photo_note = "portrait", ""

    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            self.d = json.load(f)

    def popular(self, page):
        return self.d["popular"] if page == 1 else []

    def person(self, pid):
        return self.d["person"][str(pid)]

    def recent_deaths(self, start, end):
        out = []
        for p in self.d["popular"]:
            q = self.d["external_ids"].get(str(p["id"]), {}).get("wikidata_id") or f"NOQID{p['id']}"
            out.append({"qid": q, "name": p["name"], "links": p.get("links", 100)})
        return sorted(out, key=lambda c: -c["links"])

    def tmdb_id(self, qid):
        for pid, e in self.d["external_ids"].items():
            if e.get("wikidata_id") == qid:
                return int(pid)
        if qid.startswith("NOQID"):
            return int(qid[5:])
        return None

    def news(self, name):
        for p in self.d["popular"]:
            if p["name"] == name:
                return p.get("news", 3), ["Mock headline: " + name + " dies"]
        return 0, []

    def external_ids(self, pid):
        return self.d["external_ids"][str(pid)]

    def wikidata(self, qid):
        if qid not in self.d["wikidata"]:
            raise KeyError(qid)
        return self.d["wikidata"][qid]

    def credits(self, pid):
        c = self.d.get("credits", {}).get(str(pid), {})
        return c.get("works", []), c.get("backdrop"), c.get("roles", [])

    photo_credit = ""

    def photo(self, pid, qid=None):
        # use a supplied picture if there is one (MEMORIAL_BACKDROP=FILE), else a plain stand-in portrait
        if os.environ.get("MEMORIAL_BACKDROP"):
            return Image.open(os.environ["MEMORIAL_BACKDROP"]).convert("RGB")
        im = Image.new("RGB", (1000, 1500), (20, 30, 52))
        d = ImageDraw.Draw(im)
        for i in range(0, 1500, 6):
            d.line((0, i, 1000, i - 300), fill=(40 + i // 20, 60 + i // 30, 90 + i // 25), width=6)
        d.ellipse((300, 250, 700, 650), fill=(200, 170, 150))
        d.rectangle((250, 650, 750, 1500), fill=(60, 60, 80))
        return im.filter(ImageFilter.GaussianBlur(2))


# ---------------------------------------------------------------- choosing a good photo
def check_photo(img, landscape):
    """Is this a good picture for a tribute? Needs exactly one clear, sharp face of a sensible size,
    not cut off, and (for landscape) on the right half so the text on the left never covers it.
    Returns (ok, reason, face) where face = (x, y, w, h) as fractions of the picture."""
    import cv2

    full = np.array(img.convert("L"))
    h, w = full.shape
    k = min(1.0, 1000 / max(w, h))
    gray = cv2.resize(full, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA) if k < 1 else full
    sh, sw = gray.shape
    casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml")
    faces = casc.detectMultiScale(gray, 1.1, 6, minSize=(int(sw * 0.05), int(sw * 0.05)))
    if len(faces) != 1:
        return False, f"{len(faces)} faces found (needs exactly 1)", None
    x, y, fw, fh = [int(v) for v in faces[0]]
    fr, cx, cy = fw / sw, (x + fw / 2) / sw, (y + fh / 2) / sh
    face = (x / sw, y / sh, fw / sw, fh / sh)
    X, Y, FW, FH = [int(v / k) for v in (x, y, fw, fh)]  # the same face, at full resolution
    crop = cv2.resize(full[Y:Y + FH, X:X + FW], (160, 160), interpolation=cv2.INTER_AREA)
    sharp = float(cv2.Laplacian(crop, cv2.CV_64F).var())
    if sharp < 40:
        return False, f"face too blurry (sharpness {sharp:.0f}, needs 40+)", face
    if landscape:
        if not 0.06 <= fr <= 0.45:
            return False, f"face size {fr:.0%} of width is not in 6-45%", face
        if not 0.40 <= cx <= 0.92:
            return False, f"face is at {cx:.0%} across, needs to be 40-92% (right side)", face
    else:
        if not 0.18 <= fr <= 0.7:
            return False, f"face size {fr:.0%} of width is not in 18-70%", face
        shown = (y + fh) / sh * (880 * sh / sw)  # how far down the frame the chin lands (frame is 1080 high)
        if shown > 960:
            return False, "chin would be cut off by the bottom of the frame", face
    return True, f"face {fr:.0%} wide, sharpness {sharp:.0f}", face


def crop_16_9(img, face):
    """Crop a landscape picture to exactly 16:9, keeping the face where it is as far as possible."""
    w, h = img.size
    fx, fy = (face[0] + face[2] / 2) * w, (face[1] + face[3] / 2) * h
    if w / h > 16 / 9:
        cw = int(h * 16 / 9)
        left = int(max(0, min(fx - cw * 0.65, w - cw)))
        return img.crop((left, 0, left + cw, h))
    ch = int(w * 9 / 16)
    top = int(max(0, min(fy - ch * 0.4, h - ch)))
    return img.crop((0, top, w, top + ch))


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
    start = today - timedelta(days=WINDOW_DAYS)
    cands = src.recent_deaths(start, today)
    notes.append(f"Wikidata lists {len(cands)} people (20+ languages) who died {start} to {today}.")
    for c in cands:
        name, qid, links = c["name"], c["qid"], c["links"]
        if links < MIN_LANGS:
            notes.append(f"SKIP {name}: only {links} languages (needs {MIN_LANGS}+ to count as top-tier famous)")
            continue
        pid = src.tmdb_id(qid)
        if not pid:
            notes.append(f"SKIP {name} ({links} languages): not on TMDB, so no photo/page for the wallpaper")
            continue
        info = src.person(pid)
        name = info.get("name") or name  # Wikidata's label can lag and show only the Q-number
        died = parse_date(info.get("deathday"))
        if not died:
            notes.append(f"BLOCKED {name} ({links} languages): Wikidata says died, TMDB has no death date yet")
            continue
        if (today - died).days < 0 or (today - died).days > WINDOW_DAYS:
            notes.append(f"SKIP {name}: TMDB death date {died} is outside the {WINDOW_DAYS}-day window")
            continue
        born = parse_date(info.get("birthday"))
        try:
            ent = src.wikidata(qid)
        except Exception as exc:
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
        try:
            outlets, heads = src.news(name)
        except Exception as exc:
            notes.append(f"BLOCKED {name}: could not check the news ({exc})")
            continue
        if outlets < MIN_OUTLETS:
            notes.append(f"BLOCKED {name}: both sources agree, but only {outlets} news outlet(s) report it (needs {MIN_OUTLETS})")
            continue
        found.append(
            {
                "tmdb_id": pid,
                "name": info.get("name") or name,
                "born": str(born or wd_born or ""),
                "died": str(died),
                "wikidata_id": qid,
                "languages": links,
                "news_outlets": outlets,
                "description": (ent.get("descriptions", {}).get("en", {}) or {}).get("value", ""),
                "place": info.get("place_of_birth") or "",
            }
        )
        notes.append(f"CONFIRMED {name} ({links} languages): died {died} (TMDB) / {wd_died} (Wikidata); "
                     f"{outlets} outlets, e.g. \"{heads[0] if heads else ''}\"")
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


# Wordings the system chooses from. The choice is fixed per person (so re-running gives the same words),
# but different people get different ones. Add more lines here any time.
TRIBUTES = [
    "You will be missed, and always remembered.",
    "Forever remembered, and dearly missed.",
]
LOVED_BY = [
    "Loved by millions around the world.",
    "A name the whole world knew and loved.",
    "Loved by so many, remembered by all.",
]


def load_lines():
    """Fixed wordings for particular people, in memorial_lines.json:
    {"<tmdb id>": {"loved_by": "...", "tribute": "..."}}. Either part may be left out."""
    try:
        with open(os.path.join(HERE, "memorial_lines.json"), encoding="utf-8") as f:
            return {k: v for k, v in json.load(f).items() if not k.startswith("_")}
    except (OSError, ValueError):
        return {}


def pick(options, key, salt):
    """Always the same choice for the same person, different people get different ones."""
    import hashlib

    return options[int(hashlib.sha256(f"{key}:{salt}".encode()).hexdigest(), 16) % len(options)]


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
    fixed = load_lines().get(str(person.get("tmdb_id")), {}).get("loved_by")
    parts.append(fixed or pick(LOVED_BY, person.get("tmdb_id", person.get("name")), "loved"))
    return " ".join(parts)


def landscape_from_portrait(photo):
    """Fill a 16:9 frame from the person's photo without cutting their face off: a soft, dark blur of the
    same photo fills the frame, and the whole photo sits on the right, flush to the edge, with its left
    edge melted into the blur (so there is no hard border). Same drawing code as the normal backdrops."""
    fw, fh = 1920, 1080
    # soft background from the photo itself
    bg = photo.resize((fw, int(photo.height * fw / photo.width)), Image.LANCZOS)
    top = max(0, (bg.height - fh) // 4)
    bg = bg.crop((0, top, fw, top + fh)).filter(ImageFilter.GaussianBlur(60))
    bg = Image.eval(bg, lambda v: int(v * 0.55))
    # the photo itself, a little taller than the frame (the bottom fades out later anyway)
    pw = 880
    ph = int(photo.height * pw / photo.width)
    p = photo.resize((pw, ph), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (pw, ph), 255)
    ramp = np.linspace(0, 255, 260, dtype=np.float32) ** 1.0
    arr = np.array(mask, dtype=np.float32)
    arr[:, :260] = np.minimum(arr[:, :260], ramp[None, :])
    p.putalpha(Image.fromarray(arr.astype(np.uint8)))
    out = bg.convert("RGBA")
    out.alpha_composite(p.crop((0, 0, pw, min(ph, fh))), (fw - pw, 0))
    return out.convert("RGB")


def make_image(person, backdrop):
    """Same canvas, backdrop position, text positions and fonts as the weekly colour wallpapers."""
    style = load_house_style()
    mode = person.get("style", "colour")  # colour = tinted blurred background (default); black = plain black; mono = black + black-and-white photo
    if mode == "colour":
        img = style["generate_background_fast"](backdrop, target_width=3000)
    else:
        bd = backdrop.convert("L").convert("RGB") if mode == "mono" else backdrop
        canvas = Image.new("RGBA", (3840, 2160), (0, 0, 0, 255))
        r = bd.resize((3000, int(bd.height * 3000 / bd.width)), Image.LANCZOS).convert("RGBA")
        mask = style["vignette_side"](r.height, r.width, fade_ratio=0.3, fade_power=2.5, position="bottom-left",
                                      offset_left=0, offset_bottom=150).filter(ImageFilter.GaussianBlur(radius=60))
        r.putalpha(mask)
        canvas.paste(r, (3840 - r.width, 0), r)
        img = canvas.convert("RGB")
    # a soft dark wash on the left so the writing stays easy to read whatever the picture is
    arr = np.array(img).astype(np.float32)
    ramp = np.clip(1 - np.arange(arr.shape[1]) / 2300, 0, 1) ** 1.5 * 0.55
    img = Image.fromarray((arr * (1 - ramp)[None, :, None]).clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    if person.get("test"):
        d.text((210, 150), "TEST PICTURE - not a real memorial", font=load_font(50), fill=(255, 120, 120))
    shadow, white, off = "black", "white", 2

    # name (where the title/logo normally goes), shrunk if very long
    name = person["name"]
    size = 190
    while size > 100 and d.textlength(name, font=load_font(size)) > 1700:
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
    tribute = os.environ.get("MEMORIAL_TRIBUTE") or load_lines().get(str(person.get("tmdb_id")), {}).get("tribute") or pick(TRIBUTES, person.get("tmdb_id", person.get("name")), "tribute")
    d.text((210 + off, cy + off), tribute, font=f60, fill=shadow)
    d.text((210, cy), tribute, font=f60, fill=white)

    # "IN LOVING MEMORY" as a small spaced-out heading above the name, like a memorial card
    f46 = load_font(46)
    x = 210
    for ch in "IN LOVING MEMORY":
        d.text((x + off, 322 + off), ch, font=f46, fill=shadow)
        d.text((x, 322), ch, font=f46, fill=(235, 215, 180))
        x += d.textlength(ch, font=f46) + 14
    if person.get("credit"):  # small photo credit, as the photo's licence requires
        f36 = load_font(36)
        d.text((210 + off, 1960 + off), person["credit"], font=f36, fill=shadow)
        d.text((210, 1960), person["credit"], font=f36, fill=(210, 210, 210))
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
        try:
            n_out, heads = src.news(info.get("name") or name)
            wd += f" | news outlets: {n_out} {heads[:1]}"
        except Exception as exc:
            wd += f" | news check failed ({exc})"
        print(f"  TMDB id {r['id']} {info.get('name')}: popularity {r.get('popularity')}, "
              f"born {info.get('birthday')}, died {info.get('deathday')}; {wd or 'no Wikidata id'}")


CUSTOM_DIR = "memorial_custom"


def custom_image(pid):
    """A picture Riley uploaded himself, memorial_custom/<tmdb id>.jpg (or .jpeg/.png/.webp). Trusted as is."""
    for ext in ("jpg", "jpeg", "png", "webp"):
        path = os.path.join(CUSTOM_DIR, f"{pid}.{ext}")
        if os.path.exists(path):
            return Image.open(path).convert("RGB")
    return None


def try_people(src, names):
    """Test mode: make a sample picture for any named people (alive or not) to see how the picture search does.
    The pictures are labelled TEST and nothing else happens."""
    os.makedirs(OUT, exist_ok=True)
    for name in [n.strip() for n in names.split(",") if n.strip()]:
        res = src.search(name)
        if not res:
            print(f"TRY {name}: not found on TMDB")
            continue
        info = src.person(res[0]["id"])
        p = {"tmdb_id": res[0]["id"], "name": info.get("name") or name, "born": info.get("birthday") or "",
             "died": str(datetime.now(timezone.utc).date()), "place": info.get("place_of_birth") or "", "test": True}
        try:
            photo = src.photo(p["tmdb_id"])
            for mode in ("colour", "black", "mono"):
                make_image({**p, "style": mode}, photo).save(os.path.join(OUT, f"try_{p['tmdb_id']}_{mode}.jpg"), quality=90)
            print(f"TRY {p['name']}: PICTURE FOUND, {src.photo_note}")
        except Exception as exc:
            print(f"TRY {p['name']}: NO PICTURE ({exc})")


def main():
    if "--who" in sys.argv:
        who(Live(), sys.argv[sys.argv.index("--who") + 1])
        return
    if "--try" in sys.argv:
        try_people(Live(), sys.argv[sys.argv.index("--try") + 1])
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
    items, failures = [], []
    for p in found:
        try:
            if os.environ.get("MEMORIAL_PRETEND_FAIL") == "1":
                raise ValueError("PRETEND FAILURE: this is only a test of the alert, nothing is actually wrong")
            photo = custom_image(p["tmdb_id"])
            if photo is not None:
                src.photo_kind = "landscape" if photo.width / photo.height >= 1.6 else "portrait"
                src.photo_note, src.photo_credit = "picture supplied by Riley (memorial_custom folder)", ""
            else:
                photo = src.photo(p["tmdb_id"], p.get("wikidata_id"))
            born = parse_date(p.get("born"))
            died = parse_date(p["died"])
            if born and died:
                p["age"] = died.year - born.year - ((died.month, died.day) < (born.month, born.day))
            back = photo if getattr(src, "photo_kind", "portrait") == "landscape" else landscape_from_portrait(photo)
            img = make_image(p, back)
            p["credit"] = getattr(src, "photo_credit", "")
            note = getattr(src, "photo_note", "")
            if note:
                print(f"  PICTURE {p['name']}: {note}")
        except Exception as exc:
            print(f"  NEEDS PICTURE {p['name']}: no good picture found ({exc})")
            failures.append({"name": p["name"], "tmdb_id": p["tmdb_id"], "died": p["died"],
                             "file": f"{CUSTOM_DIR}/{p['tmdb_id']}.jpg", "reason": str(exc)[:400],
                             "test": os.environ.get("MEMORIAL_PRETEND_FAIL") == "1"})
            continue
        fname = f"memorial_{p['tmdb_id']}.jpg"
        img.save(os.path.join(OUT, fname), quality=90)
        yrs = f" ({p['born'][:4]}–{p['died'][:4]})" if p.get("born") else f" ({p['died'][:4]})"
        items.append(
            {"title": f"In memory of {p['name']}{yrs}", "file": fname, "tmdb_id": p["tmdb_id"],
             "died": p["died"], "wikidata_id": p["wikidata_id"], "credit": p.get("credit", "")}
        )
    with open(os.path.join(OUT, "memorial.json"), "w", encoding="utf-8") as f:
        json.dump({"generated": str(today), "items": items}, f, indent=2, ensure_ascii=False)
    with open(os.path.join(OUT, "needs_picture.json"), "w", encoding="utf-8") as f:
        json.dump(failures, f, indent=2, ensure_ascii=False)
    print(f"Memorials made: {len(items)}; need a picture from Riley: {len(failures)}")


if __name__ == "__main__":
    main()

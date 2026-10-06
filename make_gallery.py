"""Draws this week's backdrops as a film reel (gallery/reel.jpg) and puts it at the bottom of README.md.

Run from the repo root after make_wallpapers.py has built site/.
"""
import html, json, os, shutil
from PIL import Image, ImageDraw, ImageFont

COLS = 5
W = 2000
FRAME_W, GAP = 380, 12
FRAME_H = FRAME_W * 9 // 16
EDGE, CAPTION, ROW_GAP = 46, 58, 14
START, END = "<!-- GALLERY:START -->", "<!-- GALLERY:END -->"
FILM, HOLE, TEXT, NUM = (12, 12, 16), (36, 36, 44), (232, 230, 245), (150, 140, 200)


def font(size, bold=False):
    names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", "Roboto-Light.ttf"]
    dirs = ["/usr/share/fonts/truetype/dejavu", "."]
    for d in dirs:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def fit(draw, text, f, max_w):
    if draw.textlength(text, font=f) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=f) > max_w:
        text = text[:-1]
    return text.rstrip() + "…"


with open(os.path.join("site", "manifest.json"), encoding="utf-8") as fh:
    manifest = json.load(fh)
items = manifest["items"]

rows = [items[i:i + COLS] for i in range(0, len(items), COLS)]
row_h = EDGE + FRAME_H + CAPTION + EDGE
H = len(rows) * row_h + (len(rows) - 1) * ROW_GAP
img = Image.new("RGB", (W, H), (30, 28, 40))
d = ImageDraw.Draw(img)
f_title, f_num = font(27), font(27, True)
margin = (W - (COLS * FRAME_W + (COLS - 1) * GAP)) // 2

rank = 0
for r, row in enumerate(rows):
    y0 = r * (row_h + ROW_GAP)
    d.rectangle((0, y0, W, y0 + row_h), fill=FILM)
    # perforation holes along the top and bottom edges
    for x in range(14, W - 30, 38):
        d.rounded_rectangle((x, y0 + 12, x + 20, y0 + 32), radius=5, fill=HOLE)
        d.rounded_rectangle((x, y0 + row_h - 32, x + 20, y0 + row_h - 12), radius=5, fill=HOLE)
    for c, it in enumerate(row):
        rank += 1
        x = margin + c * (FRAME_W + GAP)
        name = it["image"].split("/")[-1]
        fr = Image.open(os.path.join("site", name)).convert("RGB").resize((FRAME_W, FRAME_H), Image.LANCZOS)
        img.paste(fr, (x, y0 + EDGE))
        ty = y0 + EDGE + FRAME_H + 14
        num = f"{rank}"
        d.text((x, ty), num, font=f_num, fill=NUM)
        nx = x + d.textlength(num, font=f_num) + 14
        d.text((nx, ty), fit(d, it["title"], f_title, FRAME_W - (nx - x)), font=f_title, fill=TEXT)

shutil.rmtree("gallery", ignore_errors=True)
os.makedirs("gallery")
img.save(os.path.join("gallery", "reel.jpg"), quality=88, optimize=True)

names = "\n".join(f"{i}. {html.escape(it['title'])}" for i, it in enumerate(items, 1))
block = (
    f"{START}\n## This week's backdrops\n\n"
    f"Week of {manifest['generated']}. Small previews; the full-size images are posted on Reddit.\n\n"
    f'<p align="center"><img src="gallery/reel.jpg" width="100%" alt="This week\'s backdrops"></p>\n\n'
    f"<details><summary>Titles as text</summary>\n\n{names}\n\n</details>\n{END}"
)

readme = open("README.md", encoding="utf-8").read() if os.path.exists("README.md") else "# TV Wallpaper Bot\n"
if START in readme and END in readme:
    a, b = readme.index(START), readme.index(END) + len(END)
    readme = readme[:a] + block + readme[b:]
else:
    readme = readme.rstrip() + "\n\n" + block + "\n"
open("README.md", "w", encoding="utf-8").write(readme)
print(f"Reel: {len(items)} frames, {os.path.getsize(os.path.join('gallery', 'reel.jpg')) / 1e6:.1f} MB")
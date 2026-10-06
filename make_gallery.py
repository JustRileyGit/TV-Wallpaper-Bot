"""Makes small preview images in gallery/ and a 5-per-row grid at the bottom of README.md.

Run from the repo root after make_wallpapers.py has built site/.
"""
import html, json, os, shutil
from urllib.parse import quote
from PIL import Image

COLS = 5
THUMB_W = 640
START, END = "<!-- GALLERY:START -->", "<!-- GALLERY:END -->"

with open(os.path.join("site", "manifest.json"), encoding="utf-8") as f:
    manifest = json.load(f)

shutil.rmtree("gallery", ignore_errors=True)
os.makedirs("gallery")
cells = []
for rank, it in enumerate(manifest["items"], 1):
    name = it["image"].split("/")[-1]
    im = Image.open(os.path.join("site", name)).convert("RGB")
    im.thumbnail((THUMB_W, THUMB_W * 9 // 16 + 1), Image.LANCZOS)
    im.save(os.path.join("gallery", name), quality=80, optimize=True)
    cells.append(
        f'<td width="{100 // COLS}%" valign="top"><img src="gallery/{quote(name)}" width="100%"><br>'
        f"<sub>{rank}. {html.escape(it['title'])}</sub></td>"
    )
while len(cells) % COLS:  # keep every row the same width
    cells.append(f'<td width="{100 // COLS}%"></td>')
rows = ["<tr>" + "".join(cells[i:i + COLS]) + "</tr>" for i in range(0, len(cells), COLS)]
block = (
    f"{START}\n## This week's backdrops\n\n"
    f"Week of {manifest['generated']} (small previews; the full-size images are posted on Reddit).\n\n"
    f"<table>\n" + "\n".join(rows) + f"\n</table>\n{END}"
)

readme = open("README.md", encoding="utf-8").read() if os.path.exists("README.md") else "# TV Wallpaper Bot\n"
if START in readme and END in readme:
    a, b = readme.index(START), readme.index(END) + len(END)
    readme = readme[:a] + block + readme[b:]
else:
    readme = readme.rstrip() + "\n\n" + block + "\n"
open("README.md", "w", encoding="utf-8").write(readme)
print(f"Gallery: {len(manifest['items'])} previews, {sum(os.path.getsize(os.path.join('gallery', n)) for n in os.listdir('gallery')) / 1e6:.1f} MB")
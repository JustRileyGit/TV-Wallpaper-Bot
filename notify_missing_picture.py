"""Opens a GitHub issue (GitHub then emails Riley) for each person who died but has no picture yet.
Reads memorial/needs_picture.json (written by memorial.py). Needs the gh tool and GH_TOKEN."""
import json
import subprocess

try:
    need = json.load(open("memorial/needs_picture.json", encoding="utf-8"))
except Exception:
    need = []
for n in need:
    title = ("[TEST] " if n.get("test") else "") + f"Memorial picture needed: {n['name']}"
    have = subprocess.run(["gh", "issue", "list", "--state", "open", "--search", f'"{title}" in:title',
                           "--json", "title", "--jq", ".[].title"], capture_output=True, text=True).stdout
    if title in have:
        continue
    body = (
        ("**THIS IS ONLY A TEST of the alert. Nothing is wrong. You can close this.**\n\n" if n.get("test") else "")
        + f"{n['name']} died on {n['died']} and the memorial check confirmed it, but no good picture was found "
        f"automatically, so no memorial has been made.\n\n"
        f"**To supply your own picture:** in this repository, open the folder `memorial_custom` "
        f"(create it if it is not there), choose Add file > Upload files, and upload a landscape picture "
        f"named exactly `{n['tmdb_id']}.jpg`. The next check will use it.\n\n"
        f"Why it failed: {n['reason']}"
    )
    subprocess.run(["gh", "issue", "create", "--title", title, "--body", body])

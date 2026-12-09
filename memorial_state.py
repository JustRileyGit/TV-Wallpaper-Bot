"""Small helper for the memorial workflows.

    python memorial_state.py enabled   prints true/false from memorial_settings.json
    python memorial_state.py new       prints true if memorial/memorial.json holds anyone not yet in memorial_posted.json
    python memorial_state.py count     prints 24 when a memorial is part of this week's set, otherwise 25
    python memorial_state.py record    adds everyone in memorial/memorial.json to memorial_posted.json
"""
import json
import os
import sys
from datetime import datetime, timezone

# Always look for the files next to this script, whatever folder it is run from.
HERE = os.path.dirname(os.path.abspath(__file__))


def load(path, default):
    try:
        with open(os.path.join(HERE, path), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def ids_found():
    return [str(i["tmdb_id"]) for i in load("memorial/memorial.json", {}).get("items", [])]


cmd = sys.argv[1] if len(sys.argv) > 1 else ""
if cmd == "enabled":
    print("true" if load("memorial_settings.json", {}).get("enabled") is True else "false")
elif cmd == "new":
    posted = load("memorial_posted.json", {})
    print("true" if any(i not in posted for i in ids_found()) else "false")
elif cmd == "record":
    posted = load("memorial_posted.json", {})
    for i in ids_found():
        posted.setdefault(i, datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    with open(os.path.join(HERE, "memorial_posted.json"), "w", encoding="utf-8") as f:
        json.dump(posted, f, indent=2)
        f.write("\n")
elif cmd == "count":
    # Projectivy only takes 25 pictures: with a memorial in the set, make 24 wallpapers, otherwise 25.
    on = load("memorial_settings.json", {}).get("enabled") is True
    print(24 if on and ids_found() else 25)
else:
    sys.exit("usage: memorial_state.py enabled|new|record|count")

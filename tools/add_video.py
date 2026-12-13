"""Add Internet Archive videos to videos.json.

Usage:
    python tools/add_video.py <archive-id> [<archive-id> ...]

The archive id is the part after /details/ in an archive.org link.
Example: https://archive.org/details/ElephantsDream -> ElephantsDream

The script reads the item's metadata, picks the smallest MP4 file
(light for a Chromebook), and adds one entry to videos.json.
It refuses items that have no free license, because only
public-domain and Creative Commons videos belong on this site.
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

VIDEOS = Path(__file__).resolve().parent.parent / "videos.json"
FREE_LICENSES = ("creativecommons.org", "publicdomain")


def fetch_metadata(archive_id):
    url = "https://archive.org/metadata/" + urllib.parse.quote(archive_id)
    req = urllib.request.Request(url, headers={"User-Agent": "lite-tube-add-video"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def first(value):
    """Archive fields can be a string or a list of strings."""
    if isinstance(value, list):
        return value[0] if value else ""
    return value or ""


def build_entry(archive_id):
    data = fetch_metadata(archive_id)
    meta = data.get("metadata")
    if not meta:
        raise ValueError("no item with this id")

    license_url = first(meta.get("licenseurl"))
    if not any(mark in license_url for mark in FREE_LICENSES):
        raise ValueError(
            "no free license on this item (licenseurl=%r). "
            "Add only public-domain or Creative Commons videos." % license_url
        )

    mp4s = [f for f in data.get("files", []) if f["name"].lower().endswith(".mp4")]
    if not mp4s:
        raise ValueError("no MP4 file in this item")
    video = min(mp4s, key=lambda f: int(f.get("size") or 0))

    seconds = float(video.get("length") or 0)
    tags = meta.get("subject") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(";") if t.strip()]

    return {
        "id": archive_id,
        "title": first(meta.get("title")) or archive_id,
        "creator": first(meta.get("creator")),
        "year": str(first(meta.get("year")) or first(meta.get("date")))[:4],
        "seconds": round(seconds),
        "license": license_url,
        "tags": tags[:8],
        "src": "https://archive.org/download/%s/%s"
        % (urllib.parse.quote(archive_id), urllib.parse.quote(video["name"])),
    }


def main(ids):
    if not ids:
        print(__doc__)
        return 1
    videos = json.loads(VIDEOS.read_text(encoding="utf-8")) if VIDEOS.exists() else []
    known = {v["id"] for v in videos}
    failed = 0
    for archive_id in ids:
        if archive_id in known:
            print("skip  %s (already in videos.json)" % archive_id)
            continue
        try:
            entry = build_entry(archive_id)
        except Exception as exc:  # report and continue with the next id
            print("FAIL  %s: %s" % (archive_id, exc))
            failed += 1
            continue
        videos.append(entry)
        known.add(archive_id)
        print("added %s: %s" % (archive_id, entry["title"]))
    VIDEOS.write_text(json.dumps(videos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

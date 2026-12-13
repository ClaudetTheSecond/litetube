"""Build the local LiteTube video library from free-license archive.org videos.

Steps (each step can run again; finished work is kept):
    python tools/build_library.py select   # pick videos -> tools/selection.json
    python tools/build_library.py more     # add NASA videos and more archive.org gaming, science, nature, animation
    python tools/build_library.py build    # download, shrink to 480p, thumbnails, library.js
    python tools/build_library.py packs    # put new videos into new packs (max 1.9 GB) in dist/

Needs Python 3.9+ and ffmpeg/ffprobe on PATH. No extra packages.
Downloads go to the folder in LITETUBE_WORK (default: <system temp>/litetube-build).
"""
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SELECTION = ROOT / "tools" / "selection.json"
STATE = ROOT / "tools" / "build_state.json"
VIDEOS = ROOT / "videos"
THUMBS = ROOT / "thumbs"
LIBRARY_JS = ROOT / "library.js"
DIST = ROOT / "dist"
WORK = Path(os.environ.get("LITETUBE_WORK", Path(tempfile.gettempdir()) / "litetube-build"))

BUDGET_BYTES = int(10.1 * 1000 ** 3)  # about 10 GB of finished video in total
PACK_BYTES = int(1.9 * 1000 ** 3)     # GitHub Release assets must stay under 2 GiB
UA = {"User-Agent": "litetube-builder"}

BLENDER = [
    "BigBuckBunny_124", "ElephantsDream", "Sintel", "Tears-of-Steel", "CosmosLaundromatFirstCycle",
    "Caminandes1LlamaDrama", "Caminandes2GranDillama", "CaminandesLlamigos", "spring_blenderopenmovie",
    "agent327operationbarbershop", "sprite-fright", "coffee-run", "hero_20260106", "charge_202601",
]

FREE = re.compile(r"creativecommons\.org|publicdomain")
ADULT = re.compile(r"\b(sex|sexy|nude|nudity|naked|stag|erotic|fetish|porn|xxx|burlesque|striptease)\b", re.I)
# Wartime and racist cartoons that are public domain but not wanted in the library.
UNWANTED = re.compile(
    r"\bjap(s|anese)?\b|japoteurs|nips\b|tokio jokio|coal black|uncle tom|jungle jitters|"
    r"all this and rabbit stew|scrub me mama|sunday go to meetin|hittin' the trail|angel puss|"
    r"goldilocks and the jivin|clean pastures|tin pan alley cats|you're a sap|seein' red, white|"
    r"herr meets hare|der fuehrer|education for death|bugs bunny nips|commando duck|"
    r"blitz wolf|daffy - the commando|plane daffy|ducktators|russian rhapsody|mighty mouse.*japan|"
    r"\btojo\b|tokyo woes|bosko|congo jazz|eleventh hour|scrap the japs|slap the jap|"
    r"sound cartoon\s*#|"   # numbered Harman-Ising shorts are Bosko cartoons
    r"^super mario bros \(1989\)",   # the 1989 TV show, uploaded with a false license
    re.I,
)


def get_json(url, tries=4):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(2 * (attempt + 1))


def first(v):
    return (v[0] if v else "") if isinstance(v, list) else (v or "")


def search(q, rows=500, page=1):
    params = [("q", q), ("rows", rows), ("page", page), ("output", "json"), ("sort[]", "downloads desc")]
    for f in ("identifier", "title", "year", "downloads"):
        params.append(("fl[]", f))
    return get_json("https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(params))["response"]["docs"]


def pick_source(files, category="cartoons"):
    """Return the MP4 to download, or None. A cartoon item must hold exactly one video."""
    mp4 = [f for f in files if f["name"].lower().endswith(".mp4")]
    if category == "blender":
        # Blender items keep several versions of one movie: take the best one under 400 MB.
        fit = [f for f in mp4 if 0 < int(f.get("size") or 0) <= 400 * 1000 ** 2]
        return max(fit, key=lambda f: int(f["size"])) if fit else None
    originals = {f.get("original") if f.get("source") == "derivative" else f["name"] for f in mp4}
    if len(originals) != 1:
        return None
    rank = {"h.264": 0, "h.264 HD": 1, "512Kb MPEG4": 2}
    mp4.sort(key=lambda f: (rank.get(f.get("format"), 3), int(f.get("size") or 0)))
    return mp4[0]


SERIES = re.compile(r"^(superman|popeye( the sailor)?|betty boop|merrie melodies|looney tunes|"
                    r"tom and jerry|felix( the cat)?|casper|baby huey|out of the inkwell|"
                    r"color classics?|fleischer|famous studios)\b[\s:-]*")
JUNK = re.compile(r"\b(19\d\d|colou?ri[sz]ed|laserdisc|ai upscaled|upscaled|60 ?fps|hd|4k|restored|"
                  r"remastered|hugh harman|rudolf ising|cartoon|full)\b")


def norm_title(t):
    t = re.sub(r"\(.*?\)|\[.*?\]", " ", t.lower())
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    t = SERIES.sub("", " ".join(t.split()))
    return " ".join(JUNK.sub(" ", t).split())


def describe(archive_id, category):
    data = get_json("https://archive.org/metadata/" + urllib.parse.quote(archive_id))
    meta = data.get("metadata") or {}
    lic = first(meta.get("licenseurl"))
    title = first(meta.get("title")) or archive_id
    if not FREE.search(lic) or ADULT.search(title) or UNWANTED.search(title):
        return None
    src = pick_source(data.get("files", []), category)
    if not src:
        return None
    seconds = float(src.get("length") or 0)
    if category != "blender" and not (120 <= seconds <= 25 * 60):
        return None
    year = re.sub(r"\D", "", str(first(meta.get("year")) or first(meta.get("date"))))[:4]
    creator = first(meta.get("creator"))
    if category == "blender" and not creator:
        creator = "Blender Foundation"
    return {
        "id": archive_id,
        "title": title.strip(),
        "creator": creator.strip(),
        "year": year,
        "category": category,
        "license": lic,
        "seconds": round(seconds),
        "source_file": src["name"],
        "source_size": int(src.get("size") or 0),
    }


def cmd_select():
    picked, titles = [], set()
    with cf.ThreadPoolExecutor(8) as pool:
        for item in pool.map(lambda i: safe_describe(i, "blender"), BLENDER):
            if item:
                picked.append(item)
                titles.add(norm_title(item["title"]))
        print("blender movies:", len(picked))

        q = ("mediatype:movies AND collection:(classic_cartoons OR animationandcartoons) "
             "AND licenseurl:(*creativecommons.org* OR *publicdomain*) "
             'AND format:(h.264 OR "512Kb MPEG4" OR MPEG4) AND year:[1900 TO 1970]')
        docs = search(q, rows=1000)
        docs = [d for d in docs if d["identifier"] not in BLENDER]
        cartoons = 0
        for item in pool.map(lambda d: safe_describe(d["identifier"], "cartoons"), docs):
            if not item:
                continue
            key = norm_title(item["title"])
            if key in titles:
                continue
            titles.add(key)
            picked.append(item)
            cartoons += 1
        print("cartoons:", cartoons)
    SELECTION.write_text(json.dumps(picked, indent=1, ensure_ascii=False), encoding="utf-8")
    minutes = sum(p["seconds"] for p in picked) / 60
    print("selected %d videos, %.1f hours -> %s" % (len(picked), minutes / 60, SELECTION))


def safe_describe(archive_id, category):
    try:
        return describe(archive_id, category)
    except Exception as exc:
        print("  skip %s: %s" % (archive_id, exc))
        return None


def download(url, dest):
    tmp = dest.with_suffix(".part")
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    tmp.replace(dest)


def probe_seconds(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def safe_name(archive_id):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", archive_id)


def encode(src, out):
    tmp = out.with_name(out.stem + ".tmp.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src),
           "-map", "0:v:0", "-map", "0:a:0?",
           "-vf", "scale=-2:'min(480,ih)':flags=bicubic,format=yuv420p",
           "-c:v", "libx264", "-preset", "medium", "-crf", "26", "-profile:v", "high", "-level", "4.0",
           "-maxrate", "1200k", "-bufsize", "2400k",
           "-c:a", "aac", "-b:a", "96k", "-ac", "2",
           "-movflags", "+faststart", str(tmp)]
    subprocess.run(cmd, check=True)
    tmp.replace(out)


def thumbnail(video, out, seconds):
    at = max(1.0, seconds * 0.2)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "%.1f" % at, "-i", str(video), "-frames:v", "1",
                    "-vf", "scale=320:180:force_original_aspect_ratio=increase,crop=320:180",
                    "-q:v", "6", str(out)], check=True)


def pack_numbers():
    """Map each video file name to the number of the pack that holds it."""
    numbers = {}
    for z in DIST.glob("litetube-videos-*.zip"):
        n = int(re.findall(r"\d+", z.stem)[-1])
        with zipfile.ZipFile(z) as zf:
            for name in zf.namelist():
                numbers[Path(name).name] = n
    return numbers


def write_library(done):
    packs = pack_numbers()
    entries = []
    for item in done:
        e = {k: item[k] for k in ("id", "title", "creator", "year", "category", "license", "seconds", "file", "thumb")}
        if Path(item["file"]).name in packs:
            e["pack"] = packs[Path(item["file"]).name]
        entries.append(e)
    text = ("// Generated by tools/build_library.py. Lists the local videos.\n"
            "window.LIBRARY = " + json.dumps(entries, indent=0, ensure_ascii=False) + ";\n")
    LIBRARY_JS.write_text(text, encoding="utf-8")


# ---------- more sources: NASA and more archive.org ----------
NASA_QUERIES = ["mars rover", "space station tour", "hubble", "webb telescope", "earth from space", "moon landing",
                "artemis", "rocket launch", "solar eclipse", "nasa science", "astronaut", "jupiter", "saturn",
                "black hole", "sun", "spacewalk", "apollo", "hurricane from space", "aurora", "asteroid"]
NASA_LICENSE = "https://creativecommons.org/publicdomain/mark/1.0/"   # NASA media is not copyrighted
def nasa_candidates(limit=130):
    items, seen = [], set()
    for q in NASA_QUERIES:
        url = "https://images-api.nasa.gov/search?" + urllib.parse.urlencode({"q": q, "media_type": "video", "page_size": 30})
        try:
            data = get_json(url)
        except Exception:
            continue
        for it in data["collection"]["items"]:
            m = it["data"][0]
            if m["nasa_id"] not in seen:
                seen.add(m["nasa_id"])
                items.append(m)
    picked = []
    with cf.ThreadPoolExecutor(6) as pool:
        for item in pool.map(describe_nasa, items):
            if item:
                picked.append(item)
            if len(picked) >= limit:
                break
    return picked


def describe_nasa(m):
    try:
        assets = get_json("https://images-api.nasa.gov/asset/" + urllib.parse.quote(m["nasa_id"]))
    except Exception:
        return None
    hrefs = [a["href"] for a in assets["collection"]["items"]]
    pick = next((h for k in ("~medium.mp4", "~mobile.mp4", "~small.mp4") for h in hrefs if h.endswith(k)), None)
    if not pick:
        return None
    pick = pick.replace("http://", "https://").replace(" ", "%20")
    seconds = probe_seconds(pick)
    if not 60 <= seconds <= 20 * 60:
        return None
    return {
        "id": "nasa-" + m["nasa_id"], "source": "nasa", "url": pick,
        "title": m.get("title", m["nasa_id"]).strip(), "creator": "NASA",
        "year": (m.get("date_created") or "")[:4], "category": "science",
        "license": NASA_LICENSE, "seconds": round(seconds), "source_file": "", "source_size": 0,
    }


# Famous brands in community uploads are almost always re-uploads with a false license.
REUPLOAD = re.compile(r"popeye|betty boop|superman|looney|disney|mickey|pixar|dreamworks|shrek|tmnt|ninja turtles|"
                      r"simpsons|spongebob|pokemon|marvel|spider-man|batman|star wars|maroon 5|music video|official video", re.I)


def archive_more(category, query, limit, rows=300):
    q = ("mediatype:movies AND licenseurl:(*creativecommons.org* OR *publicdomain*) "
         'AND format:(h.264 OR "512Kb MPEG4" OR MPEG4) AND ' + query)
    docs = [d for d in search(q, rows=rows) if not REUPLOAD.search(str(d.get("title", "")))]
    picked = []
    with cf.ThreadPoolExecutor(8) as pool:
        for item in pool.map(lambda d: safe_describe(d["identifier"], category), docs):
            if item:
                picked.append(item)
            if len(picked) >= limit:
                break
    return picked


def cmd_more():
    picked = json.loads(SELECTION.read_text(encoding="utf-8"))
    known = {p["id"] for p in picked}
    titles = {norm_title(p["title"]) for p in picked}
    groups = [
        nasa_candidates(),
        # Curated game collections: speedruns, replays and long plays.
        archive_more("gaming", "collection:(speed_runs OR game_replays OR worldoflongplays)", 130, rows=1500),
        # Prelinger: curated public-domain educational films.
        archive_more("science", "collection:prelinger AND (subject:(nature OR animals OR science OR space OR weather OR biology OR physics "
                     "OR chemistry OR astronomy OR geology OR ocean) OR title:(science OR atom OR energy OR space OR rocket OR weather "
                     "OR electricity OR chemistry OR sun OR planet OR magnet OR light OR sound))", 90),
        archive_more("animation", "collection:animationandcartoons AND year:[1990 TO 2026]", 80),
    ]
    for name, g in zip(["nasa", "gaming", "science films", "animation"], groups):
        print("%s: %d" % (name, len(g)), flush=True)
    # Take one from each group in turn, so the size limit cuts every kind evenly.
    added, per_series = 0, {}
    for row in range(max(len(g) for g in groups)):
        for g in groups:
            if row < len(g):
                it = g[row]
                key = norm_title(it["title"])
                series = re.sub(r"\b(part|episode|ep|vol|volume|chapter)\b|\d+", " ", key).split()
                series = " ".join(series[:4])
                if it["id"] in known or key in titles or UNWANTED.search(it["title"]) or per_series.get(series, 0) >= 2:
                    continue   # at most 2 parts of one series, for variety
                per_series[series] = per_series.get(series, 0) + 1
                known.add(it["id"]); titles.add(key)
                picked.append(it)
                added += 1
    SELECTION.write_text(json.dumps(picked, indent=1, ensure_ascii=False), encoding="utf-8")
    print("added %d videos to the selection" % added)


def build_one(item):
    """Download, shrink and thumbnail one video. Returns the finished entry.

    Nothing is deleted: each worker thread reuses one temporary download file,
    and encode() renames its output only when ffmpeg succeeds.
    """
    name = safe_name(item["id"])
    out = VIDEOS / (name + ".mp4")
    thumb = THUMBS / (name + ".jpg")
    if not out.exists():
        worker = threading.current_thread().name
        source = item.get("source", "archive")
        src = WORK / (worker + ".src.mp4")
        if source == "nasa":
            url = item["url"]
        else:
            url = "https://archive.org/download/%s/%s" % (
                urllib.parse.quote(item["id"]), "/".join(urllib.parse.quote(p) for p in item["source_file"].split("/")))
        download(url, src)
        encode(src, out)
    seconds = probe_seconds(out) or item["seconds"]
    thumbnail(out, thumb, seconds)
    return dict(item, seconds=round(seconds), bytes=out.stat().st_size,
                file="videos/" + out.name, thumb="thumbs/" + thumb.name)


def write_ordered_library(state=None, picked=None):
    state = state if state is not None else json.loads(STATE.read_text(encoding="utf-8"))
    picked = picked if picked is not None else json.loads(SELECTION.read_text(encoding="utf-8"))
    order = {p["id"]: i for i, p in enumerate(picked)}
    keep = [v for v in state.values() if not UNWANTED.search(v["title"])]
    write_library(sorted(keep, key=lambda v: order.get(v["id"], 1 << 30)))


def cmd_build(workers=3):
    picked = json.loads(SELECTION.read_text(encoding="utf-8"))
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    for d in (VIDEOS, THUMBS, WORK):
        d.mkdir(parents=True, exist_ok=True)
    todo = [p for p in picked if p["id"] not in state]
    used = sum(v["bytes"] for v in state.values())
    with cf.ThreadPoolExecutor(workers, thread_name_prefix="worker") as pool:
        running = {}
        while todo or running:
            # Keep the pool full while the budget allows.
            while todo and len(running) < workers and used < BUDGET_BYTES:
                item = todo.pop(0)
                running[pool.submit(build_one, item)] = item
            if not running:
                print("budget reached")
                break
            done, _ = cf.wait(running, return_when=cf.FIRST_COMPLETED)
            for fut in done:
                item = running.pop(fut)
                try:
                    entry = fut.result()
                except Exception as exc:
                    print("FAIL %s: %s" % (item["id"], exc), flush=True)
                    continue
                state[item["id"]] = entry
                used += entry["bytes"]
                STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False), encoding="utf-8")
                print("[%d done] %.0f MB total  %s (%.1f MB)" % (len(state), used / 1e6, entry["title"], entry["bytes"] / 1e6), flush=True)
    write_ordered_library(state, picked)
    print("done: %d videos, %.2f GB, %.1f hours" % (
        len(state), used / 1e9, sum(v["seconds"] for v in state.values()) / 3600))


def cmd_packs():
    """Put videos that are in no pack yet into new packs. Old packs never change,
    so people keep the packs they already downloaded."""
    DIST.mkdir(exist_ok=True)
    old = sorted(DIST.glob("litetube-videos-*.zip"), key=lambda f: int(re.findall(r"\d+", f.stem)[-1]))
    packed = set()
    for z in old:
        with zipfile.ZipFile(z) as zf:
            packed.update(Path(n).name for n in zf.namelist())
    state = json.loads(STATE.read_text(encoding="utf-8"))
    approved = {Path(v["file"]).name for v in state.values() if not UNWANTED.search(v["title"])}
    files = [f for f in sorted(VIDEOS.glob("*.mp4")) if f.name in approved and f.name not in packed]
    if not files:
        print("no new videos")
        return
    number = len(old)
    pack, size, packs = [], 0, []
    for f in files:
        s = f.stat().st_size
        if pack and size + s > PACK_BYTES:
            packs.append(pack)
            pack, size = [], 0
        pack.append(f)
        size += s
    if pack:
        packs.append(pack)
    for group in packs:
        number += 1
        dest = DIST / ("litetube-videos-%d.zip" % number)
        # MP4 is already compressed: store it, do not deflate. Stored entries can play from inside the ZIP.
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_STORED) as z:
            for f in group:
                z.write(f, "videos/" + f.name)
        print("%s: %d videos, %.2f GB" % (dest.name, len(group), dest.stat().st_size / 1e9))
    write_ordered_library()   # library.js now says which pack holds each video


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # titles can hold any language
    steps = {"select": cmd_select, "more": cmd_more, "build": cmd_build, "packs": cmd_packs}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        print(__doc__)
        sys.exit(1)
    steps[sys.argv[1]]()

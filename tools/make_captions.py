"""Make English captions for the LiteTube videos with faster-whisper.

    python tools/make_captions.py            # every video in library.js that has no caption yet
    python tools/make_captions.py <name>...  # only these videos (file names without .mp4)

Needs an NVIDIA GPU. If cublas64_12.dll is "not found", set LT_CUDA_DLLS to the folders that hold
the CUDA 12 cuBLAS and cuDNN 9 DLLs.

Writes captions/<name>.js and captions/list.js (the names that have captions). Each file calls window.LT_CAPTIONS(id, cues), because a page
opened from a file cannot fetch .vtt files, but it can load a script.
Videos with no speech (music only) get no caption file.
"""
import json
import os
import re
import sys
from pathlib import Path

# Folders with the CUDA 12 cuBLAS and cuDNN 9 DLLs, if they are not on PATH (separate with ;).
for _d in filter(None, os.environ.get("LT_CUDA_DLLS", "").split(os.pathsep)):
    os.add_dll_directory(_d)
    os.environ["PATH"] = _d + os.pathsep + os.environ["PATH"]

from faster_whisper import BatchedInferencePipeline, WhisperModel  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
VIDEOS = ROOT / "videos"
CAPTIONS = ROOT / "captions"
DONE = ROOT / "tools" / "captions_state.json"   # names already checked, also those with no speech

# Lines Whisper often invents in silence or music.
JUNK = re.compile(r"^\W*(thanks? (you )?for watching|please subscribe|subtitles? by|transcri(bed|ption) by|"
                  r"amara\.org|you|bye\.?|\.+|music|applause)\W*$", re.I)


def library():
    t = (ROOT / "library.js").read_text(encoding="utf-8")
    return json.loads(t[t.index("["):t.rindex("]") + 1])


def cues_for(pipe, path):
    segments, info = pipe.transcribe(str(path), task="transcribe", batch_size=16, vad_filter=True,
                                     condition_on_previous_text=False, beam_size=5)
    segments = list(segments)
    if segments and info.language != "en" and info.language_probability > 0.5:
        # Not English: translate. Batched mode does not translate well, so use one pass.
        segments, info = pipe.model.transcribe(str(path), task="translate", vad_filter=True,
                                               condition_on_previous_text=False, beam_size=5)
    cues, last = [], ""
    for s in segments:
        text = " ".join(s.text.split())
        if not text or JUNK.match(text) or s.no_speech_prob > 0.6 or s.avg_logprob < -1.0 or text == last:
            continue
        last = text
        cues.append([round(s.start, 2), round(s.end, 2), text])
    words = sum(len(c[2].split()) for c in cues)
    return cues if words >= 15 else []   # a few stray words in a music cartoon are noise, not speech


def write_safely(path, text):
    """Write to a temporary file, then rename: a stopped run never leaves a half-written file."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_list():
    """captions/list.js names the videos that have captions, so the page never asks for a missing file."""
    names = sorted(f.stem for f in CAPTIONS.glob("*.js") if f.name != "list.js")
    write_safely(CAPTIONS / "list.js", "window.LT_CC = " + json.dumps(names) + ";\n")


def main(names):
    CAPTIONS.mkdir(exist_ok=True)
    done = json.loads(DONE.read_text(encoding="utf-8")) if DONE.exists() else {}
    items = [v for v in library() if not names or Path(v["file"]).stem in names]
    todo = [v for v in items if names or Path(v["file"]).stem not in done]
    print("%d videos to caption" % len(todo), flush=True)
    model = WhisperModel("large-v3", device="cuda", compute_type="float16")
    pipe = BatchedInferencePipeline(model)
    for n, v in enumerate(todo, 1):
        name = Path(v["file"]).stem
        try:
            cues = cues_for(pipe, VIDEOS / (name + ".mp4"))
        except Exception as e:   # keep going; the next run tries this video again
            print("[%d/%d] FAIL %s: %s" % (n, len(todo), name, e), flush=True)
            continue
        if cues:
            write_safely(CAPTIONS / (name + ".js"),
                         "LT_CAPTIONS(%s,%s);\n" % (json.dumps(v["id"]), json.dumps(cues, ensure_ascii=False, separators=(",", ":"))))
        done[name] = len(cues)
        write_safely(DONE, json.dumps(done, indent=0))
        print("[%d/%d] %s: %d cues" % (n, len(todo), v["title"][:60], len(cues)), flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main(sys.argv[1:])
    write_list()

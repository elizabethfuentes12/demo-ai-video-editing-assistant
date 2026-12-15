"""Harder tasks, same take, toolbox and builder, one model. Code checks only. Usage: hard.py <toolbox|builder> <model> <run>"""
import json, logging, os, pathlib, re, shutil, subprocess, sys, time
logging.getLogger("asyncio").setLevel(logging.CRITICAL)
REPO = pathlib.Path(os.environ["DEMO_REPO"]) / "harness-two-ways"
ARM, MODEL, RUN = sys.argv[1], "openai/" + sys.argv[2], sys.argv[3]
RECHECK = len(sys.argv) > 4 and sys.argv[4] == "recheck"
RUNDIR = pathlib.Path(os.environ["BENCH"]) / pathlib.Path(f"hard/{ARM}-{sys.argv[2].split('-')[-1]}-{RUN}")
if not RECHECK: shutil.rmtree(RUNDIR, ignore_errors=True); RUNDIR.mkdir(parents=True)
os.chdir(RUNDIR)
VIDEO = REPO / "media" / "talk.mp4"
VOCABULARY = "Strands Agents, Strands Decider, AWS, OpenAI Decision API"
INSTRUCTIONS = "You are a video editor."
OUT = RUNDIR / "out"; OUT.mkdir(exist_ok=True)

# --- the notebook's helpers, unchanged ---
def pauses(path, min_pause=0.4):
    peak = float(re.search(r"max_volume: (-?[\d.]+)", subprocess.run(["ffmpeg", "-nostdin", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr)[1])
    log = subprocess.run(["ffmpeg", "-nostdin", "-i", str(path), "-af", f"silencedetect=noise={peak - 28}dB:d={min_pause}", "-f", "null", "-"], capture_output=True, text=True).stderr
    starts = [float(s) for s in re.findall(r"silence_start: (-?[\d.]+)", log)]; ends = [float(e) for e in re.findall(r"silence_end: ([\d.]+)", log)]
    return [(max(s, 0), e) for s, e in zip(starts, ends)]
def transcribe(path):
    from openai import OpenAI
    audio = RUNDIR / "audio-check.mp3"
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(audio)], check=True)
    r = OpenAI().audio.transcriptions.create(model="whisper-1", file=open(audio, "rb"), response_format="verbose_json", timestamp_granularities=["word", "segment"], prompt=VOCABULARY)
    return [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in r.segments]
def measure(path):
    log = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    size = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", log); dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    return {"width": int(size[1]) if size else 0, "height": int(size[2]) if size else 0, "seconds": round(int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3]), 1) if dur else 0, "audio": "Audio:" in log}

from strands import tool
from strands_harness import create_harness
def render(video, chunks, name, vertical):
    pick = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in chunks)
    crop = ",crop=ih*9/16:ih,scale=1080:1920" if vertical else ""
    target = OUT / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", video, "-vf", f"select='{pick}',setpts=N/FRAME_RATE/TB{crop}", "-af", f"aselect='{pick}',asetpts=N/SR/TB", "-c:v", "libx264", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", str(target)], check=True)
    return measure(target)
@tool
def transcript(video: str) -> list:
    """What is said in a video, sentence by sentence, as {start, end, text} in seconds."""
    return transcribe(video)
@tool
def keep(video: str, parts: list, name: str, vertical: bool) -> dict:
    """Keep only the given [start, end] parts of a video, in order, and cut the pauses inside them. Writes out/<name>.mp4.
    vertical: True for 9:16 (1080x1920: Reels, Shorts, TikTok), False to keep the original frame.
    When the request does not say, use the format the creator prefers."""
    gaps, chunks = pauses(video), []
    for a, b in parts:
        inner = [(s, e) for s, e in gaps if a < s and e < b]
        edges = [a] + [x for p in inner for x in p] + [b]
        chunks += [(max(x - 0.08, a), min(y + 0.15, b)) for x, y in zip(edges[::2], edges[1::2]) if y - x > 0.2]
    return render(video, chunks, name, vertical)

import time
from mem0 import MemoryClient
from mem0_strands import Mem0MemoryStore
CREATOR = f"diag-{int(time.time())}"
mem0 = {"stores": [Mem0MemoryStore(user_id=CREATOR, writable=True, extraction=True)]}
mk = lambda **o: create_harness(model=MODEL, instructions=INSTRUCTIONS, tools=[transcript, keep], builtin_tools=[], builtin_plugins=["environment"], background_tasks=False, **o)
mk(memory=mem0)(f"Make a clean cut of {VIDEO}. Name it m1. From now on, I publish all my videos vertical.")
seen = None
for _ in range(45):
    mems = [m["memory"] for m in MemoryClient().get_all(filters={"user_id": CREATOR})["results"]]
    if mems and mems == seen: break
    seen = mems; time.sleep(2)
print("STORED:", [m for m in mems if "vertical" in m.lower() and "user" in m.lower()], flush=True)
a = mk(memory=mem0)
sent = []
orig = a.model.stream
def spy(messages, *args, **kw):
    sent.append(json.dumps(messages, default=str)); return orig(messages, *args, **kw)
a.model.stream = spy
a(f"Make a clean cut of {VIDEO}. Name it m2.")
first = sent[0] if sent else ""
blk = re.search(r"<memory.*?</memory>", first, re.S)
print("CALLS TO MODEL:", len(sent), "| MEMORY IN 1st CALL:", bool(blk), flush=True)
if blk: print("BLOCK:", blk.group(0)[:600].replace("\\n", " "), flush=True)
print("TOOLS SEEN BY AGENT:", sorted(a.tool_names), flush=True)
calls = [c for m in a.messages for c in m.get("content", []) if isinstance(c, dict) and "toolUse" in c]
print("TOOL CALLS:", [(c["toolUse"]["name"], c["toolUse"]["input"].get("vertical")) for c in calls], flush=True)
print("m2:", measure(OUT / "m2.mp4"), flush=True)

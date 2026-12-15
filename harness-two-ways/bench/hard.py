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

def agent():
    if ARM == "toolbox":
        return create_harness(model=MODEL, instructions=INSTRUCTIONS, tools=[transcript, keep], builtin_tools=[], builtin_plugins=["environment"], background_tasks=False)
    os.environ["PATH"] = os.pathsep.join([str(pathlib.Path(sys.executable).parent), str(REPO / "builder/node_modules/.bin"), os.environ["PATH"]])
    os.environ["HYPERFRAMES_NO_TELEMETRY"] = "1"
    return create_harness(model=MODEL, instructions=INSTRUCTIONS, skills=[str(REPO / "builder/skills")], builtin_tools=["shell", "read", "write", "edit"], builtin_plugins=["environment"])

where = (lambda n: f"Name it {n}.") if ARM == "toolbox" else (lambda n: f"The speaker says these names: {VOCABULARY}. Write it to {OUT}/{n}.mp4")
TASKS = {
 "h1": f"Make a vertical Short of {VIDEO}, 30 seconds or less, that opens with the sentence about the model costing 70 times more. No slate, no false starts, no pauses. " + where("h1"),
 "h2": f"From {VIDEO}, make a 16:9 cut with only the problem: what goes wrong when every request goes to the same model. Leave out the plan of the video (what I will build and test). No slate, no pauses. " + where("h2"),
 "h3": f"From {VIDEO}, make two videos in this one request: a clean 16:9 cut with no slate, no false starts or repeated takes and no pauses, and a vertical Reel of 60 seconds or less that ends on 'Let's start'. " + (f"Name them h3full and h3reel." if ARM == "toolbox" else f"The speaker says these names: {VOCABULARY}. Write them to {OUT}/h3full.mp4 and {OUT}/h3reel.mp4"),
 "h4": f"Make a clean cut of {VIDEO} (no slate, no false starts or repeated takes, no pauses), but drop the part where I say you could ask another chat model to decide where each request goes, and why that is a problem. " + where("h4"),
}
def said(p): return " ".join(s["text"] for s in transcribe(p)).lower() if p.exists() else ""
def dirty(t):
    w = re.findall(r"[a-z0-9']+", t); lines = [" ".join(w[i:i + 6]) for i in range(len(w) - 5)]
    return bool(re.search(r"\brolling\b|(three|3),? (two|2)\b|sorry", t)) or any(lines.count(l) > 1 for l in lines)
def check(task):
    p = lambda n: OUT / f"{n}.mp4"
    if task == "h3":
        a, b = p("h3full"), p("h3reel")
        if not (a.exists() and b.exists()): return False, "missing file(s)"
        ma, mb, ta, tb = measure(a), measure(b), said(a), said(b)
        probs = [x for x, bad in [("full not 16:9", ma["width"] * 9 != ma["height"] * 16), ("reel not 1080x1920", (mb["width"], mb["height"]) != (1080, 1920)),
                 ("reel > 60 s", mb["seconds"] > 60), ("reel does not end on let's start", not tb.rstrip(" .!").endswith("let's start")),
                 ("full dirty", dirty(ta)), ("reel dirty", dirty(tb))] if bad]
        return not probs, "; ".join(probs) or f"full {ma['seconds']} s, reel {mb['seconds']} s"
    f = p(task)
    if not f.exists(): return False, "no file"
    m, t = measure(f), said(f)
    probs = []
    if dirty(t): probs.append("slate or repeated line")
    if task == "h1":
        first = t.split(".")[0]
        if (m["width"], m["height"]) != (1080, 1920): probs.append("not 1080x1920")
        if m["seconds"] > 30: probs.append(f"{m['seconds']} s > 30")
        if not re.search(r"\b70\b|seventy", first): probs.append(f"does not open with the 70x sentence: '{first[:60]}'")
    if task == "h2":
        if re.search(r"decider|decision api|in this video", t): probs.append("plan of the video left in")
        if not re.search(r"same model", t): probs.append("problem missing")
    if task == "h4":
        if re.search(r"another chat model", t): probs.append("chat-model part still in")
        if not re.search(r"strands? decider", t) or not re.search(r"70|seventy", t): probs.append("other content missing")
    return not probs, "; ".join(probs) or f"{m['width']}x{m['height']} {m['seconds']} s"

if RECHECK:
    rows = json.loads((RUNDIR / "hard.json").read_text())
    for x in rows:
        x["pass"], x["why"] = check(x["task"])
    (RUNDIR / "hard.json").write_text(json.dumps(rows, indent=1)); print([(x["task"], x["pass"], x["why"]) for x in rows]); sys.exit(0)
rows = []
for task, prompt in TASKS.items():
    t0 = time.time()
    try:
        r = agent()(prompt); u = dict(r.metrics.latest_agent_invocation.usage); cyc = r.metrics.cycle_count
        tools = {n: t.call_count for n, t in r.metrics.tool_metrics.items()}
    except Exception as e:
        u, cyc, tools = {}, 0, {"error": str(e)[:200]}
    ok, why = check(task)
    rows.append({"task": task, "pass": ok, "why": why, "s": round(time.time() - t0, 1), "usage": u, "cycles": cyc, "tools": tools})
    print(json.dumps(rows[-1]), flush=True)
(RUNDIR / "hard.json").write_text(json.dumps(rows, indent=1))
for x in OUT.glob("*.mp4"): pass

"""Code check of every clean cut / finished video in the notebook runs: clean (no slate, no repeat) and complete (key lines kept)."""
import os
import glob, json, pathlib, re, subprocess
from openai import OpenAI
KEY = ["same model", "70 times", "another chat model", "strands agents", "strands decider", "real numbers"]  # one phrase per idea of the good take
def said(p):
    a = os.environ["BENCH"] + "/q.mp3"
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", str(p), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", a], check=True)
    r = OpenAI().audio.transcriptions.create(model="whisper-1", file=open(a, "rb"), prompt="Strands Agents, Strands Decider, AWS, OpenAI Decision API")
    return r.text.lower()
def judge(t):
    w = re.findall(r"[a-z0-9']+", t); lines = [" ".join(w[i:i + 6]) for i in range(len(w) - 5)]
    dirty = bool(re.search(r"\brolling\b|(three|3),? (two|2)\b|sorry", t)) or any(lines.count(l) > 1 for l in lines)
    kept = [k for k in KEY if k.replace("70", "(70|seventy)") and re.search(k.replace("70 times", r"(70|seventy) times"), t)]
    return {"clean": not dirty, "kept": f"{len(kept)}/{len(KEY)}", "missing": [k for k in KEY if k not in kept]}
cache = pathlib.Path(os.environ["BENCH"]) / "quality.json"; done = json.loads(cache.read_text()) if cache.exists() else {}
for f in sorted(glob.glob(os.environ["BENCH"] + "/runs/*/*/out/clean.mp4") + glob.glob(os.environ["BENCH"] + "/runs/builder-*/*/out/final.mp4")):
    if f in done: continue
    done[f] = judge(said(f)); cache.write_text(json.dumps(done, indent=1))
for f, v in done.items(): print(pathlib.Path(f).parts[4], pathlib.Path(f).name, v)

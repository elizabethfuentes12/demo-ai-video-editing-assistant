"""Aggregate the bench runs: median and range over runs, cost in USD (OpenAI Standard, short context)."""
import os
import glob, json, re, statistics as st, pathlib
PRICE = {"sol": (5.00, 0.50, 6.25, 30.00), "luna": (0.20, 0.02, 0.25, 1.20)}  # input, cached read, 30m cache write, output per 1M
def usd(u, m):
    i, r, w, o = PRICE[m]
    inp, read, write, out = u.get("inputTokens", 0), u.get("cacheReadInputTokens", 0), u.get("cacheWriteInputTokens", 0), u.get("outputTokens", 0)
    fresh = max(inp - read - write, 0)  # assumption: inputTokens includes cached reads and writes
    return (fresh * i + read * r + write * w + out * o) / 1e6
def rng(xs, f="{:,.0f}"):
    xs = [x for x in xs if x is not None]
    if not xs: return "-"
    return f"{f.format(st.median(xs))} ({f.format(min(xs))}–{f.format(max(xs))})"
B = pathlib.Path(os.environ["BENCH"])
LABELS = {"toolbox": {"c10": "clean cut", "c17": "Reel + GoalLoop", "c19": "evals (2 cases)", "c21": "memory m1", "c23": "memory m2", "c25": "finished video (no tool)"},
          "builder": {"c12": "pass 1 clean cut", "c19": "pass 2 finished video"}}
print("## Notebooks (3 runs each): median (min–max)\n")
for nb in ("toolbox", "builder"):
    for m in ("luna", "sol"):
        runs = sorted(glob.glob(str(B / f"runs/{nb}-{m}-[123]")))
        if not runs: continue
        per = {}
        files = []
        for r in runs:
            calls = [json.loads(l) for l in open(f"{r}/calls.jsonl")] if pathlib.Path(f"{r}/calls.jsonl").exists() else []
            for c in calls: per.setdefault(c["label"], []).append(c)
            res = json.load(open(f"{r}/result.json")) if pathlib.Path(f"{r}/result.json").exists() else {}
            files.append(res)
        print(f"### {nb} · gpt-5.6-{m} · {len(runs)} runs\n")
        print("| Step | Tokens | USD | Seconds | Cycles |\n|---|---|---|---|---|")
        for lab, cs in per.items():
            n = len(runs)
            # several calls per label per run (evals): sum per run
            byrun = {}
            for c in cs: byrun.setdefault(id(c) if False else None, None)
            print(f"| {LABELS[nb].get(lab, lab)} | {rng([c['usage'].get('totalTokens') for c in cs])} | {rng([usd(c['usage'], m) for c in cs], '${:.3f}')} | {rng([c['s'] for c in cs], '{:.0f}')} | {rng([c['cycles'] for c in cs])} |")
        print()
        for r, res in zip(runs, files):
            f = res.get("files", {})
            short = {k: (f"{v['width']}x{v['height']} {v['seconds']}s" if v else "none") for k, v in f.items() if v or k in ("final.mp4",)}
            print(f"- {pathlib.Path(r).name}: {short} goal={res.get('goal')} evals={res.get('evals','')[:300]}")
        print()
print("## Harder tasks (code checks)\n")
rows = {}
for f in glob.glob(str(B / "hard/*/hard.json")):
    arm, m, run = pathlib.Path(f).parent.name.split("-")
    for x in json.load(open(f)):
        rows.setdefault((x["task"], arm, m), []).append(x)
if rows:
    print("| Task | Harness | Model | Passed | Tokens | USD | Seconds | Why it failed |\n|---|---|---|---|---|---|---|---|")
    for (t, a, m), xs in sorted(rows.items()):
        fails = "; ".join(sorted({x["why"] for x in xs if not x["pass"]}))[:160]
        print(f"| {t} | {a} | {m} | {sum(x['pass'] for x in xs)}/{len(xs)} | {rng([x['usage'].get('totalTokens') for x in xs])} | {rng([usd(x['usage'], m) for x in xs], '${:.3f}')} | {rng([x['s'] for x in xs], '{:.0f}')} | {fails} |")

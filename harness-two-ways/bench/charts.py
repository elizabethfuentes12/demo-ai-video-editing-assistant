import json, glob, os, statistics as st, pathlib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import image as mpimg
OUT = pathlib.Path(os.environ["DEMO_REPO"]) / "docs/images"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 13, "axes.spines.top": False, "axes.spines.right": False})
BLUE, LBLUE, ORANGE, GREY, RED, GREEN = "#1a73e8", "#8ab4f8", "#e8710a", "#5f6368", "#d93025", "#188038"

# 1. raw take timeline
seg = [(0, 10.6, "slate", RED, 4), (10.6, 66.5, "the problem (keep)", GREEN, 38), (66.5, 92.5, "failed take", RED, 80),
       (92.5, 106.2, "restart chatter", RED, 99), (106.2, 142.3, "the retake (keep)", GREEN, 124)]
fig = plt.figure(figsize=(14, 3.6), dpi=160)
ax = fig.add_axes([0.04, 0.14, 0.92, 0.2])
for a, b, lab, c, _ in seg:
    ax.barh(0, b - a, left=a, color=c, alpha=0.85, edgecolor="white", linewidth=2)
    ax.text((a + b) / 2, 0, lab, ha="center", va="center", color="white", fontsize=11 if b - a > 14 else 9, weight="bold")
ax.set_xlim(0, 142.3); ax.set_yticks([]); ax.set_xlabel("seconds of the raw take (142 s)")
for i, (a, b, lab, c, t) in enumerate(seg):
    iax = fig.add_axes([0.04 + i * 0.187, 0.4, 0.17, 0.48]); iax.imshow(mpimg.imread(os.environ["BENCH"] + f"/thumbs/t{t}.png")); iax.axis("off")
    iax.set_title(f"{t} s · {lab}", fontsize=11, color=c)
fig.suptitle("One raw take: what the agent must cut (red) and keep (green)", fontsize=16, weight="bold", x=0.04, y=1.02, ha="left")
fig.savefig(OUT / "raw-take.png", bbox_inches="tight"); plt.close(fig)

# 2. clean cut: tokens and USD, 3 runs, median with min-max
P = {"sol": (5, .5, 6.25, 30), "luna": (.2, .02, .25, 1.2)}
def usd(u, m):
    i, r, w, o = P[m]; inp, rd, wr, out = u.get("inputTokens", 0), u.get("cacheReadInputTokens", 0), u.get("cacheWriteInputTokens", 0), u.get("outputTokens", 0)
    return (max(inp - rd - wr, 0) * i + rd * r + wr * w + out * o) / 1e6
B = pathlib.Path(os.environ["BENCH"] + "/runs")
def clean(nb, m):
    lab = "c10" if nb == "toolbox" else "c12"
    xs = [json.loads(l) for f in glob.glob(str(B / f"{nb}-{m}-[123]/calls.jsonl")) for l in open(f)]
    xs = [x for x in xs if x["label"] == lab]
    return [x["usage"]["totalTokens"] for x in xs], [usd(x["usage"], m) for x in xs]
rows = [("toolbox", "sol"), ("toolbox", "luna"), ("builder", "sol"), ("builder", "luna")]
fig, axs = plt.subplots(1, 2, figsize=(14, 5), dpi=160)
for k, (ax, title, fmt) in enumerate(zip(axs, ["Tokens per clean cut (log scale)", "Dollars per clean cut"], ["{:,.0f}", "${:.3f}"])):
    for j, (nb, m) in enumerate(rows):
        v = clean(nb, m)[k]; med = st.median(v)
        ax.bar(j, med, color=(BLUE if m == "sol" else LBLUE), edgecolor=(GREY if nb == "builder" else "none"), hatch=("//" if nb == "builder" else None))
        ax.errorbar(j, med, yerr=[[med - min(v)], [max(v) - med]], color="black", capsize=6, lw=1.2)
        ax.text(j, max(v) * (1.25 if k == 0 else 1.06), fmt.format(med), ha="center", fontsize=12, weight="bold")
    ax.set_xticks(range(4)); ax.set_xticklabels([f"{nb}\n{m}" for nb, m in rows]); ax.set_title(title, weight="bold")
    if k == 0: ax.set_yscale("log"); ax.set_ylim(4000, 1.5e6)
    else: ax.set_ylim(0, 0.68)
fig.text(0.5, -0.04, "gpt-5.6-sol (dark) and gpt-5.6-luna (light), 3 runs each: bar = median, line = min to max. "
         "Builder is 13x the tokens of the toolbox but 5x the dollars: most of its tokens are cached reads.", ha="center", fontsize=11, color=GREY)
fig.savefig(OUT / "clean-cut-cost.png", bbox_inches="tight"); plt.close(fig)

# 3. harder tasks grid
T = ["h1", "h2", "h3", "h4"]
TL = ["Hook-first Short\n≤ 30 s, vertical", "Problem only\n(drop the plan)", "Two videos in\none request", "Fix a cut\n(drop one part)"]
H = {}
for f in glob.glob(os.environ["BENCH"] + "/hard/*/hard.json"):
    a, m, _ = pathlib.Path(f).parent.name.split("-")
    for x in json.load(open(f)): H.setdefault((a, m, x["task"]), []).append(x)
fig, ax = plt.subplots(figsize=(13, 5), dpi=160)
for j, (a, m) in enumerate(rows):
    for i, t in enumerate(T):
        xs = H[(a, m, t)]; ok = sum(x["pass"] for x in xs); cost = st.median([usd(x["usage"], m) for x in xs])
        tok = st.median([x["usage"].get("totalTokens", 0) for x in xs])
        ax.add_patch(plt.Rectangle((i, 3 - j), 0.96, 0.92, color=(GREEN if ok == 3 else ORANGE if ok == 2 else RED), alpha=0.85))
        ax.text(i + 0.48, 3 - j + 0.58, f"{ok}/3", ha="center", va="center", color="white", fontsize=17, weight="bold")
        ax.text(i + 0.48, 3 - j + 0.25, f"${cost:.3f} · {tok/1000:,.0f}k tokens", ha="center", va="center", color="white", fontsize=10.5)
ax.set_xlim(0, 4); ax.set_ylim(0, 4); ax.set_xticks([i + 0.48 for i in range(4)]); ax.set_xticklabels(TL, fontsize=11)
ax.set_yticks([3 - j + 0.46 for j in range(4)]); ax.set_yticklabels([f"{a} · {m}" for a, m in rows], fontsize=12)
ax.tick_params(length=0); [s.set_visible(False) for s in ax.spines.values()]
ax.set_title("Harder tasks: passes out of 3 runs (checked in code), median cost per task", weight="bold", loc="left")
fig.savefig(OUT / "harder-tasks.png", bbox_inches="tight"); plt.close(fig)

# 4. memory: stored, sent, used
fig, ax = plt.subplots(figsize=(11, 4.2), dpi=160)
steps = ["stored in Mem0", "sent to the model", "used by the model\n(keep(vertical=True))"]
vals = {"sol": [(7, 7), (3, 3), (4, 7)], "luna": [(7, 7), (3, 3), (0, 7)]}
for k, m in enumerate(["sol", "luna"]):
    for i, (a, b) in enumerate(vals[m]):
        x = i + (k - 0.5) * 0.36
        ax.bar(x, a / b, width=0.34, color=(BLUE if m == "sol" else LBLUE))
        ax.text(x, a / b + 0.03, f"{a}/{b}", ha="center", fontsize=12, weight="bold")
ax.set_xticks(range(3)); ax.set_xticklabels(steps); ax.set_ylim(0, 1.18); ax.set_yticks([0, .5, 1]); ax.set_yticklabels(["0 %", "50 %", "100 %"])
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=LBLUE)], labels=["gpt-5.6-sol", "gpt-5.6-luna"], frameon=False, loc="upper right")
ax.set_title("Memory: the agent remembers, the model decides whether to use it", weight="bold", loc="left")
fig.savefig(OUT / "memory.png", bbox_inches="tight"); plt.close(fig)
print("ok")

"""Copy a notebook folder, set MODEL, pin the judge to gpt-5.6-sol, and add measurement cells. Repo untouched."""
import os
import json, pathlib, shutil, sys

REPO = pathlib.Path(os.environ["DEMO_REPO"]) / "harness-two-ways"
BENCH = pathlib.Path(os.environ["BENCH"])
which, model, run = sys.argv[1], sys.argv[2], sys.argv[3]          # toolbox|builder, gpt-5.6-sol|gpt-5.6-luna, 1..3
name = f"{which}-{model.split('-')[-1]}-{run}"
dst = BENCH / "runs" / name / which
if dst.parent.exists(): shutil.rmtree(dst.parent)
dst.parent.mkdir(parents=True)
(dst.parent / "media").symlink_to(REPO / "media")
shutil.copytree(REPO / which, dst, ignore=shutil.ignore_patterns("out", ".agent", "*.ipynb"), symlinks=True)
if which == "builder": (dst / "node_modules").unlink(missing_ok=True) if (dst / "node_modules").is_symlink() else None
if which == "builder" and not (dst / "node_modules").exists(): (dst / "node_modules").symlink_to(REPO / "builder" / "node_modules")

nb = json.load(open(REPO / which / f"{which}.ipynb"))
cells = nb["cells"]
for c in cells:
    if c["cell_type"] != "code": continue
    src = "".join(c["source"])
    src = src.replace('MODEL = "openai/gpt-5.6-sol"', f'MODEL = "openai/{model}"')
    src = src.replace('OpenAIResponsesModel(model_id=MODEL.split("/")[1])', 'OpenAIResponsesModel(model_id="gpt-5.6-sol")')  # same judge for every model
    c["source"] = src
    c["outputs"], c["execution_count"] = [], None

probe = f'''# [bench] log every agent call: label, seconds, usage, cycles, tool calls
import json as _j, time as _t, pathlib as _p
from strands.agent.agent import Agent as _A
_LOG = _p.Path("{BENCH}/runs/{name}/calls.jsonl"); _LOG.write_text("")
_orig = _A.__call__
def _call(self, *a, **k):
    t0 = _t.time(); r = _orig(self, *a, **k)
    u = dict(r.metrics.latest_agent_invocation.usage)
    _LOG.open("a").write(_j.dumps({{"label": globals().get("_LABEL", "?"), "s": round(_t.time() - t0, 1), "usage": u,
        "cycles": r.metrics.cycle_count, "tools": {{n: t.call_count for n, t in r.metrics.tool_metrics.items()}}}}) + "\\n")
    return r
_A.__call__ = _call
'''
def code(s): return {"cell_type": "code", "metadata": {}, "source": s, "outputs": [], "execution_count": None}
out, label_n = [], 0
for i, c in enumerate(cells):
    src = "".join(c["source"]) if c["cell_type"] == "code" else ""
    if c["cell_type"] == "code" and ("pip" in src and "ensurepip" in src):
        continue  # deps already in the venv
    if c["cell_type"] == "code" and "create_harness" in src and "_A.__call__" not in "".join(x["source"] for x in out if x["cell_type"]=="code"):
        out.append(code(probe))
    if c["cell_type"] == "code" and any(k in src for k in ("video_agent()(", "builder(f", "reel_agent(", "video_agent(memory", "run_evaluations_async(edit)")):
        label_n += 1
        out.append(code(f'_LABEL = "c{i}"'))
    out.append(c)
final = '''# [bench] results of this run
import json as _j2
def _m(n):
    p = OUT / n
    return measure(p) if p.exists() else None
res = {"files": {n: _m(n) for n in ["clean.mp4", "final.mp4", "reel.mp4", "m1.mp4", "m2.mp4", "e1.mp4", "e2.mp4"]}}
try: res["goal"] = {"stop": str(goal.last_result(reel_agent).stop_reason), "attempts": len(goal.last_result(reel_agent).attempts)}
except Exception as e: res["goal"] = None
try: res["memories"] = memories
except Exception: pass
try: res["evals"] = repr(report.reasons)[:3000]
except Exception: pass
_p.Path(str(_LOG).replace("calls.jsonl", "result.json")).write_text(_j2.dumps(res, default=str, indent=1))
print(res)
'''
out.append(code(final))
nb["cells"] = out
json.dump(nb, open(dst / f"{which}.ipynb", "w"))
print(dst / f"{which}.ipynb")

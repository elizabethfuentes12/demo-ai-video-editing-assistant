# AGENTS.md (harness-two-ways)

## What this is
A demo for content creators with two Strands harness agents, one folder each, on a raw talking-head take: `builder/` (the harness writes all the code with a shell and the `talking-head-edit` skill: pass 1 transcribes and makes a clean cut, pass 2 builds and renders a HyperFrames composition with punch-ins, captions, keyword chips and a hook title) and `toolbox/` (two `@tool` functions, `transcript` and `keep`: the model decides the takes, a `GoalLoop` validator transcribes the result, Mem0 memory, and it cannot do the finished video). Born from the review of `agent-creator` (in the strands-creator-agent-demo repo), whose factory pre-built agents instead of letting the harness build.

## Structure
```
builder/builder.ipynb                 builder agent: create_harness with shell/file tools + skill; pass 1 clean cut, pass 2 finished video
builder/skills/talking-head-edit/     the skill: whisper-1 words with a vocabulary prompt, take decisions, word-chunk cut, HyperFrames templates
builder/package.json                  pins hyperframes 0.8.216 and gsap 3.14.2 (npm install in the install cell; node_modules/ git-ignored)
builder/requirements.txt              strands-harness, strands-agents[openai], strands-agents-evals
toolbox/toolbox.ipynb                 toolbox agent: @tool transcript + keep (+ plain render); GoalLoop clean_reel; Mem0; the finished-video limit; cloud note
toolbox/requirements.txt              the same + mem0-strands
bench/                                3-run bench: scripts, data, RESULTS.md, charts.py
media/talk.mp4                        the raw take (git-ignored; README has the ffmpeg command that makes it)
```
No .py modules: all code lives in the notebook cells, edit the .ipynb directly. Each notebook writes `out/` and `.agent/` in its own folder (git-ignored).

## Commands
Open a notebook with any Python 3.10+ kernel and run it top to bottom: its first cell installs `requirements.txt` from its folder into that kernel (adds pip first with `ensurepip`, since uv venvs have none). The builder's install cell also runs `npm install` (Node.js 22+). Optional local venv for both:
```sh
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r builder/requirements.txt -r toolbox/requirements.txt ipykernel
.venv/bin/python -m ipykernel install --user --name harness-two-ways --display-name "harness-two-ways (.venv)"
```
Needs: `OPENAI_API_KEY` (model `openai/gpt-5.6-sol`; harness memory extraction uses `gpt-5.6-luna` on the same key), `MEM0_API_KEY` for the toolbox memory cells, ffmpeg on PATH, Node.js 22+ for the builder, `media/talk.mp4`. No AWS. `MEM0_TELEMETRY=false` turns off Mem0's usage events. Pins: strands-harness 0.3.4, strands-agents[openai] 1.64.0, strands-agents-evals 1.11.0, mem0-strands 0.1.1.

## Conventions
- Simplicity first: Strands code visible in the cells. Do not add helper modules or code that neither notebook uses.
- `MODEL`, `VIDEO`, `VOCABULARY`, `INSTRUCTIONS` are variables in the config cell. `VOCABULARY` is the whisper-1 `prompt` (without it, "Strands Agents" came out as "trans agent"). `INSTRUCTIONS` is "You are a video editor." in both: the harness prompt already lists tools and skills and asks to verify, so do not repeat it. It is appended to the harness prompt; do not pass `system_prompt` (replaces the harness contract).
- Pass only options that change a default (no `memory=False`, `session=False`, `skills=None`).
- Toolbox: `builtin_tools=[]`, `builtin_plugins=["environment"]` (no `todo_write`; `todos` is on by default in harness 0.3.4), `background_tasks=False`: ~28% fewer tokens, measured.
- Tool parameters the model must decide have no default (`cut_pauses(vertical: bool)`). With `vertical=False` as default the model ignored the remembered preference 1 run in 3; with no default plus "When the request does not say, use the format the creator prefers" in its docstring: 4 of 4. Keep docstrings neutral otherwise.
- Pauses (toolbox `keep`): silence threshold = the video's peak (volumedetect max_volume) minus 28 dB; a fixed -35 dB marked speech as silence on this quiet take.
- Validation: `GoalLoop` with `clean_reel`: transcribes the result and fails on slate/restart words (`rolling`, `three, two` or `3, 2`, `I'm sorry`) or any 6-word line said twice, plus 1080x1920, <= 90 s, audio. `max_attempts=3`.
- Builder helpers put the kernel's Python and `node_modules/.bin` first on PATH (python3 with openai, the pinned hyperframes) and set HYPERFRAMES_NO_TELEMETRY. The builder also uses `builtin_plugins=["environment"]`: with todos on it made 6 todo_write calls in one pass, and every turn re-sends the context.
- HyperFrames rules that bit: never tween or `set` visibility on a `.clip`; caption groups must end before the next starts; base scale 1.04 hides the source's letterbox line; Inter is bundled.
- Memory: Mem0 (semantic). The default FileMemoryStore matches exact words (docs), so it missed preferences. Mem0 writes are async server-side: use a new `user_id` per run (a late write of an earlier run polluted a reused id) and wait until `get_all` stops changing. Injection verified: the preference arrives as a `<memory>` block. Unused Mem0 options worth knowing: project `custom_instructions` (what to extract), `rerank`, `agent_id`/`run_id` scopes, expiration.
- The OpenAI HTTP client logs a harmless `aclose()` RuntimeError through the `asyncio` logger when a stream closes; the helpers cell sets that logger to CRITICAL so cell outputs stay clean.
- Tokens are `result.metrics.latest_agent_invocation.usage["totalTokens"]` (per call).
- Editors (VS Code) reuse the last Python you picked and ignore the notebook kernelspec; the install cell is what makes any kernel work. Never register a kernel named `python3` at user level.
- README diagrams (requested by Eli): every change updates the README, with explanatory Mermaid diagrams kept in sync with the code. Check that each diagram compiles before committing: `npx -y -p @mermaid-js/mermaid-cli@11 mmdc -i d.mmd -o d.png`.
- Committed notebooks have no outputs. To test a notebook end to end without writing outputs into it: `cd toolbox && env -u PYTHONPATH ../.venv/bin/jupyter-nbconvert --to notebook --execute toolbox.ipynb --output /tmp/toolbox-run.ipynb --ExecutePreprocessor.kernel_name=harness-two-ways --ExecutePreprocessor.timeout=1800` (needs `nbconvert` in the venv; `env -u PYTHONPATH` keeps the pyenv site-packages out of the kernel). It resets that folder's `out/`.
- Observability cells (both, after the first run): `result.metrics` (`cycle_count`, `tool_metrics[name].call_count`), plus a text pointer to OpenTelemetry (`StrandsTelemetry().setup_otlp_exporter()`). No exporter is configured in the notebooks.
- Evals cells: in a notebook use `await Experiment(...).run_evaluations_async(task)`; `run_evaluations()` calls `asyncio.run` and fails inside Jupyter's loop. A task returns `{"output": ..., "trajectory": ...}`. Builder: `SkillInvoked(skill_name="talking-head-edit")` on `builder.messages` (the harness loads skills with the `skills` tool, which the extractor recognizes). Toolbox: `ToolCalled(tool_name="keep")` with the trajectory `list(result.metrics.tool_metrics)`, and `OutputEvaluator` with `OpenAIResponsesModel(model_id="gpt-5.6-sol")`: with `OpenAIModel` (chat completions) the call fails ("Function tools with reasoning_effort are not supported") and strands-evals reports it as score 0 with "Evaluator error" in the reason, so the cell prints `report.reasons`.

## State (2026-12-14: bench, small vs large model)
`bench/` re-runs copies of both notebooks (models swapped, a probe that logs usage per agent call) 3 times with `gpt-5.6-sol` and `gpt-5.6-luna`, plus four harder tasks (`hard.py`) and a memory diagnostic (`memory_check.py`, intercepts what the model receives: memory is injected ephemerally, not in `agent.messages`). Results and how to reproduce: `bench/RESULTS.md`. The README tables use these medians.

## Dependency note (2026-12-17)
`builder/package.json` overrides `undici` to 7.30.5, which clears the `npm audit` high and moderate advisories that `hyperframes` 0.8.216 pulled in at 7.25.0. HyperFrames stays at 0.8.216: 0.10.x is breaking, so bump it only together with a full builder run (pass 2 costs 400,000+ tokens) and update the pins in package.json, the install cell and this file.

## State (2026-12-02: environment block shown)
Both notebooks have a cell right after the agent is created that prints what the `environment` plugin injects before each message (`strands_harness.plugins.environment._render(agent, {})`, a private function: for showing only, never in the agent code) with an approximate token count. Not run yet: needs the notebook's `.venv` and `OPENAI_API_KEY`. `_render` reads from the kernel's working directory, so it shows the AGENTS.md of that folder (builder/ and toolbox/ have none).

## State (2026-11-23: evals and observability added)
Both notebooks run end to end with nbconvert. Toolbox: clean cut 73.7 s, 4 loop cycles (`transcript` 1, `keep` 2); GoalLoop PASS on the first attempt in the last run (2 attempts in the run before: the first Reel kept the slate); Evals `ToolCalled` 2/2, judge e1 1.0 and e2 0.0 (e2 = the GoalLoop request without GoalLoop: 104.9 s, slate and retake left in; the judge's reason names both); the finished-video request: no file. In the run before, the finished-video request DID write `final.mp4` (a vertical draft with no captions) and said so: the model is not deterministic on that cell. Builder: pass 1 79.1 s, 156,131 tokens, 19 loop cycles (shell 11, write 6, read 1, skills 1); `SkillInvoked` 1.0; pass 2 1920x1080 79.1 s, 729,967 tokens (401,058 in the 2026-11-20 run).

## State (2026-11-20)
Redesigned after review of Eli's video-edition project (HyperFrames compositions timed to words). Raw take `media/talk.mp4` (1280x720, 142.3 s, from a 9.4 GB ProRes 4K .mov): slate 0-10 s, failed take 67-94 s, restart chatter 93-107 s, good retake 107.9-140 s. Last full runs (OpenAI gpt-5.6-sol, no AWS): toolbox clean cut 73.5 s, 8,097 tokens; GoalLoop PASS first attempt; Mem0 m2 1080x1920; finished-video request: no tool, no file. Builder pass 1 clean cut 82.5 s, 156,032 tokens (first try was 265,814 with todos on and no one-script rule); pass 2 1920x1080 82.5 s with hook title, 2+ chips, captions and punch-ins, 401,058 tokens, about 4 min 40 s for both passes; transcript of the output has no slate and no repeated line. Known: the hook title wraps one word alone on its line; the builder is expensive in tokens by design.

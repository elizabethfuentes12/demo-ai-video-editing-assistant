# AGENTS.md (demo-ai-video-editing-assistant)

## What this is
Public demo repo (github.com/elizabethfuentes12/demo-ai-video-editing-assistant) for Eli's Strands Agents live demo for creators: an AI agent that edits a raw talking-head take (`harness-two-ways/`) and voice agents that help present it (`stage-crew/`). Both run on OpenAI, no AWS. Created 2026-11-29 by copying both folders from `../strands-creator-agent-demo/` (the originals are still there).

## Structure
```
README.md            public entry point: what each demo does, how they fit, cost comparison, quick start
harness-two-ways/    two notebooks (builder/, toolbox/) on one create_harness agent; own README.md + AGENTS.md
stage-crew/          BidiAgent voice agents (demo_control, qa_assistant, qa_simple, rehearsal_coach) + evals; own README.md + AGENTS.md
LICENSE              MIT-0; CODE_OF_CONDUCT.md, CONTRIBUTING.md: AWS open-source boilerplate
.gitignore           .venv/ .agent/ out/ media/ __pycache__/ .ipynb_checkpoints/ node_modules/
```
Each project keeps its own `.venv` (stage-crew/.venv, harness-two-ways/.venv); there is no root environment.

## Commands
```sh
# harness-two-ways: open a notebook and run top to bottom (first cell installs its requirements); needs media/talk.mp4
# stage-crew:
cd stage-crew && uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
./run_qa_simple.sh                       # 43-line voice Q&A, answers aloud
.venv/bin/python -m evals.core_evals     # code evals (embeddings API for retrieval)
```
Needs `OPENAI_API_KEY` (both), `MEM0_API_KEY` (toolbox memory), ffmpeg, Node.js 22+ (builder), PortAudio + Python 3.12 (stage-crew). Pins are in each folder's requirements and AGENTS.md.

## Conventions
- Each project's own AGENTS.md holds its decisions; this file only covers the repo as a whole.
- Simplicity is the point of the demo (Eli 2026-11-26): every line of code must earn its place, no helper code the demo does not use.
- The qa agents read only `README.md`, `*/README.md` and `*/AGENTS.md`: what they can answer depends on these files. Keep them factual.
- Links to strandsagents.com and aws.amazon.com carry `?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el`.
- Never commit media, outputs, notebook outputs, `.agent/` or keys.
- Diagrams: Mermaid in the READMEs, one per mechanism, rendered and looked at before committing (command in each project's AGENTS.md). Colors: blue = video/model, orange = voice (root), green = code (stage-crew).
- The root README's numbers come from the projects' READMEs: builder finished video is 400,000 to 730,000 tokens (2026-11-20 and 2026-11-23 runs).
- Wake word of the stage agents is "Crew," (renamed from "Copilot," to avoid confusion with GitHub Copilot).

## State (2026-11-29, security and docs review, first push)
Security scan before publishing (detect-secrets, trivy, semgrep, bandit, shellcheck, pip-audit, npm audit): no secrets, personal data, internal URLs or listeners. Known: npm audit flags `undici` (1 high, 1 moderate) through `hyperframes` 0.8.216 in harness-two-ways/builder; the fix is hyperframes 0.10.4, a breaking change that needs a full builder run to verify, so it is not bumped. Docs reviewed for repetition: the root README no longer repeats the harness cost table.

READMEs reviewed for accuracy against the code; diagrams added: root overview (with the fallback link), harness-two-ways GoalLoop retry sequence (and the evals diagram moved under its own heading), stage-crew rewritten with one diagram per mechanism. Fixed: the finished-video token count (was "about 400,000"; the 2026-11-23 run used 729,967). All 10 diagrams compile and were rendered and checked.

## State (2026-11-29)
First version. Changes made while copying: stage-crew `show.json` actions now point at this repo (`open_repo` URL), the toolbox clean cut (`play_fallback_edit` -> `../harness-two-ways/toolbox/out/clean.mp4`) and `run_evals` (stage-crew core evals; it replaced `run_edit_evals`, which ran take-director evals that are not in this repo). The retrieval and qa eval questions now ask about harness-two-ways and stage-crew. Local-only copies of `media/` and `out/` were brought along for running the demo; they are git-ignored.

# AGENTS.md

Strands Agents live demo for creators, two projects on OpenAI (no AWS): `harness-two-ways/` (an agent that edits a raw talking-head take, two notebooks on one `create_harness` agent) and `stage-crew/` (BidiAgent voice agents that help present it). Stack: strands-agents 1.64.0, strands-harness 0.3.4, strands-agents-evals 1.11.0, Python 3.12 for stage-crew, Node.js 22+ for the builder notebook.

Each project has its own AGENTS.md with its decisions; this file covers only the repo as a whole. There is no root environment: each project keeps its own `.venv`.

## Commands

```sh
# stage-crew
cd stage-crew && uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
./run_qa_simple.sh                       # voice Q&A, answers aloud (creates .venv if missing)
.venv/bin/python -m evals.core_evals     # code evals; must pass after changing stage-crew; calls the embeddings API

# harness-two-ways: open builder/builder.ipynb or toolbox/toolbox.ipynb and run top to bottom
# (first cell installs its folder's requirements.txt); needs media/talk.mp4

# README diagrams: check each Mermaid block compiles before committing
npx -y -p @mermaid-js/mermaid-cli@11 mmdc -i d.mmd -o d.png

# regenerate the charts in docs/images/ (needs DEMO_REPO=<repo root> and BENCH=<dir with runs/, thumbs/, hard/>, not in the repo)
python harness-two-ways/bench/charts.py
```

Needs `OPENAI_API_KEY` (both), `MEM0_API_KEY` (toolbox memory cells), ffmpeg, PortAudio (stage-crew).

## Gotchas

- The stage-crew Q&A agents answer only from `README.md`, `*/README.md` and `*/AGENTS.md`. Keep those files factual; what the agents can answer depends on them.
- The wake word of the voice agents is "Penelope," (`WAKE` in `stage-crew/demo_control.py`, prompts, `VOCABULARY` in `stage-crew/common.py`, evals, READMEs). Change all of them together. "Copilot" and "Crew" were dropped because they collide with other products.
- Root README numbers come from `harness-two-ways/bench/RESULTS.md` (3 runs per notebook and model). Update both together.
- GIFs in `docs/images/` are cut from bench outputs with ffmpeg (palette 128 colors, 12 fps).
- `harness-two-ways/builder` pins `hyperframes` 0.8.216 (npm audit flags `undici` through it). The fix is hyperframes 0.10.4, a breaking change; do not bump it without a full builder run.
- `stage-crew/show.json` actions point at this repo (`open_repo` URL) and at `../harness-two-ways/toolbox/out/clean.mp4` (`play_fallback_edit`). `run_evals` runs the stage-crew core evals.
- `LICENSE`, `CODE_OF_CONDUCT.md` and `CONTRIBUTING.md` are AWS open-source boilerplate.

## Conventions

- Simplicity is the point of the demo: every line must earn its place, no helper code the demo does not use.
- Links to strandsagents.com and aws.amazon.com carry `?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el`.
- Diagrams: Mermaid in the READMEs, one per mechanism, kept in sync with the code. Colors: blue = video/model, orange = voice (root), green = code (stage-crew).

## Boundaries

- Always: run the stage-crew evals after changing stage-crew; compile changed Mermaid diagrams.
- Ask first: bumping a pinned version, changing `.github/` or repo settings.
- Never: commit media, outputs, notebook outputs, `.agent/`, API keys or account IDs.

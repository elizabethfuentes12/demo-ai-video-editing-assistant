# AGENTS.md (stage-crew)

## What this is
Small, separate realtime agents (Strands `BidiAgent`, OpenAI Realtime, spoken answers) for a speaker on stage: `qa_simple` (43 lines, the one to show first) answers questions about this repo, `demo_control` runs one allowlisted demo step when the speaker says "Penelope, ...", `qa_assistant` answers audience questions from this repo's READMEs and AGENTS.md files, `rehearsal_coach` tracks acts, key points and time against the run of show. Not committed yet.

## Structure
```
common.py            shared plumbing only: Clock (audio clock), Heard, PCMInput, speak (TTS, cached), make_model, SkipDash, printer, run_agent, cli
demo_control.py      tool run_step(action); ActionBook = allowlist from show.json (open_repo, play_fallback_edit, run_evals), argv lists, no shell, runs for real (Eli 2026-11-24: no dry run); tests inject `runner`
qa_assistant.py      tool lookup(question); load_chunks (Markdown split at headings) + Knowledge (OpenAI text-embedding-3-small, cache out/embeddings.json)
qa_simple.py         minimal demo (43 lines, every line must earn its place: Eli 2026-11-26): BidiAgent + AudioIO + tools list_docs() and read_doc(path) (only the listed README.md, */README.md, */AGENTS.md files), answers ALOUD; run with run_qa_simple.sh
run_qa_simple.sh     creates .venv + installs requirements if missing, runs qa_simple.py
rehearsal_coach.py   tools start_act, mark_covered, time_check, finish; Rehearsal (time per act, claims checked against the transcript), nudges;
                     review_transcript (a regular Agent, OpenAIResponsesModel gpt-5.6-sol, structured Review) + apply_review + final_report
show.json            the run of show (acts, budgets, key points) and the allowlisted actions. DRAFT, without Box: hook, build, toolbox, prove, voice, close (735 s)
evals/core_evals.py              layer 1: allowlist, rehearsal math, retrieval (embeddings API only)
evals/judgment_evals.py          layer 2: spoken clips into the real agents
evals/rehearsal_replay_evals.py  layer 3: a 74 s spoken rehearsal with a known answer
```

## Commands
```sh
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python demo_control.py --say "Penelope, open the repo"      # runs it; --live for the microphone
.venv/bin/python qa_assistant.py --live
./run_qa_simple.sh                                    # simplest voice Q&A, spoken answers (OpenAI Realtime, mic + speakers)
.venv/bin/python rehearsal_coach.py --live            # or --replay file --budget-scale 0.1
.venv/bin/python -m evals.core_evals                  # exit 1 on any failure
EVAL_REPEATS=5 .venv/bin/python -m evals.judgment_evals
EVAL_RUNS=3 .venv/bin/python -m evals.rehearsal_replay_evals
```
Models: gpt-realtime-2.1 (voice, default voice), gpt-transcribe (user transcript), text-embedding-3-small (qa_assistant), gpt-5.6-sol (coach review), gpt-4o-mini-tts alloy (--say and eval clips). Needs `OPENAI_API_KEY`, ffmpeg, PortAudio, Python 3.12. Pins: strands-agents[bidi,...] 1.64.0, openai 3.57.0, strands-agents-evals 1.11.0.

## Conventions and decisions
- All agents answer OUT LOUD (Eli 2026-11-29). make_model uses the default audio output; the CLI plays it through one
  `AudioIO(audio_processor=True)` (mic + speakers + echo cancellation), also for --say/--replay. Evals pass no speaker.
- The model answers every turn (the adapter requires auto responses), so silence is a "-" reply. A spoken "-" makes 0.3-1.15 s of
  sound (measured), so `SkipDash` holds each reply's audio until its transcript has a real word and drops "-" replies.
  `clock.said` is now the transcript of the agent's speech (BidiTranscriptBlockEvent role assistant), not text blocks.
- Known: before a tool call the voice model says a short preamble ("Got it, I'll run that step..."). "Say nothing yet" and
  "never say let me check" in the prompt did not stop it (9 of 9 demo_control and 6 of 6 qa runs still had one), so the prompts do not try.
- Over-budget nudges: the code decides when, then `agent.send('Say exactly ...')` makes the coach say it.
- One agent per file, each with its own tools; `common.py` holds no agent logic (requested: small separate agents).
- demo_control: the model asks by name, the code decides. Unknown names are refused; argv runs with `subprocess.run(list)`, never a shell.
- qa_assistant: retrieval threshold 0.30 is measured (off-topic top score 0.25 at most, on-topic 0.33 at least, 11 + 8 questions). BM25 keyword search missed the "which models" chunk; embeddings fixed it.
- rehearsal_coach: the live model sometimes writes "I'm marking the act change" and calls no tool, and the live transcript of a long turn
  arrives at its end. So at the end a separate agent reviews the whole transcript (act start line, quoted points); the code drops unknown ids
  and bad line numbers, checks every quote, and an act starts at the earliest evidence: start_act time, reviewed line start, or the start of the
  line of its first confirmed point. A line starts when the previous line arrived. If the review fails, the report says so in `note`.
- rehearsal_coach: a point counts only if the quoted words appear in the transcript near that moment (claims are checked late, the live transcript arrives after the audio). An act also counts as started when a confirmed point of it exists (the model sometimes says "switching to the break act" without calling start_act); a start_act call keeps its own time. Over-budget nudges come from code.
- README diagrams (requested by Eli): every change updates the README, with explanatory Mermaid diagrams kept in sync with the code. One diagram per mechanism (qa_simple sequence, SkipDash sequence, demo_control decision, qa_assistant retrieval, coach evidence, eval layers); green = code, blue = model. Check that each diagram compiles before committing: `npx -y -p @mermaid-js/mermaid-cli@11 mmdc -i d.mmd -o d.png`.
- demo_control steps use `/usr/bin/open -a "Google Chrome"` / `-a "QuickTime Player"`: on Eli's Mac `open` on PATH is cmux's wrapper (`/Applications/cmux.app/.../bin/open`), which opened the URL in a terminal split instead of the browser.
- The model says what it does instead of calling tools; the instructions say "you work only through your tools".

## State (2026-11-29: all agents speak)
All agents answer out loud (SkipDash drops "-" replies). Evals after the change: core 33/33; judgment demo_control 24/24, qa_assistant 12/12,
rehearsal_coach 15/15 (3 repeats); rehearsal replay 3/3 runs (4 acts, 9/9 points, no false point, over budget flagged). Coach nudge checked
with --budget-scale 0.02: it said "Over budget in Opening: the harness makes it reliable, by 8 seconds." The live mic run was not tested here.

## State (2026-11-29: moved to demo-ai-video-editing-assistant)
Copied from strands-creator-agent-demo/stage-crew. The qa agents read this repo's 5 docs (root README, harness-two-ways and stage-crew README + AGENTS). show.json actions: open_repo -> this repo's URL; play_fallback_edit -> ../harness-two-ways/toolbox/out/clean.mp4; run_edit_evals (take-director, not here) replaced by run_evals (this folder's core_evals). Retrieval cases and the qa judgment scenario now ask about harness-two-ways and stage-crew.

## History (before this repo, in strands-creator-agent-demo)
- 2026-11-26: folder renamed stage-copilot -> stage-crew and wake word "Copilot," -> "Crew," (collides with GitHub Copilot).
- 2026-12-02: wake word "Crew," -> "Penelope," (Eli asked; `WAKE` in demo_control.py, the prompts, VOCABULARY in common.py, evals and READMEs).  The Realtime transcription hint in VOCABULARY now lists "Penelope".
- 2026-11-24: qa_simple added because the other agents are too complex to show how simple Strands is. Its first version (one lookup tool,
  word overlap) answered "I don't know": the docs are English, Eli asks in Spanish, and common words won. Now the model lists the files
  and reads the right one whole. ROOT needs .resolve(): without it `python qa_simple.py` read the wrong folder. No tracing code (Eli: no
  data export); the README explains the built-in observability instead. Run of show rewritten without Strands Box.
- 2026-11-23: the end-of-session transcript review took the rehearsal replay from 1/3 to 3/3 runs seeing every act and point.

# Stage crew: voice agents that help you present a live demo

Voice agents built with the Strands [`BidiAgent`](https://strandsagents.com/docs/user-guide/sdk/bidi/index.md?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) on OpenAI Realtime. Each one lives in its own file, listens while you talk, answers out loud, and stays quiet when what it hears is not for it.

| Agent | What you say | What it does |
|---|---|---|
| `qa_simple.py` | A question, in Spanish or English | Reads the right README of this repository and answers. 43 lines: start here |
| `demo_control.py` | "Penelope, play the fallback edit." | Runs one step of your demo from the allowlist in `show.json`. Anything else it hears runs nothing |
| `qa_assistant.py` | An audience question | Answers in one or two sentences from this repository's docs and names the file, or says there is no source |
| `rehearsal_coach.py` | Your rehearsal | Follows the acts of `show.json`, tells you when an act goes over its budget, and writes a report: time per act, points said and missed |

## How does a voice agent with tools work?

`qa_simple.py` is the whole pattern: one `BidiAgent`, two `@tool` functions, and one `AudioIO` for the microphone and the speakers.

```mermaid
sequenceDiagram
    autonumber
    actor You
    participant IO as AudioIO<br/>mic + speakers
    participant Agent as BidiAgent
    participant Model as OpenAI Realtime
    participant Tools as list_docs / read_doc

    You->>IO: "How does the toolbox know what to cut?"
    IO->>Agent: audio, streamed as you talk
    Agent->>Model: audio over one open connection
    Model->>Agent: call list_docs()
    Agent->>Tools: list_docs()
    Tools-->>Agent: 5 files with their titles
    Model->>Agent: call read_doc("harness-two-ways/README.md")
    Agent->>Tools: read_doc(path)
    Tools-->>Agent: the whole file
    Model-->>Agent: spoken answer + its transcript
    Agent-->>IO: audio
    IO-->>You: "It gets two tools, transcript and keep..."
```

The model does the search: it reads the list of files, picks one, reads it whole and answers. There are no embeddings and no index. `read_doc` opens only the files of that list, so the agent cannot read anything else on your disk. It knows the READMEs and AGENTS.md files of this repository, not the code.

```sh
./run_qa_simple.sh    # creates .venv if missing, then starts the agent. Use headphones
```

## How does an agent stay quiet when it is not its turn?

OpenAI Realtime answers every time you stop talking, and the Strands adapter needs those automatic answers on. So each stage agent is told to reply "-" when what it heard is not for it. A spoken "-" still makes sound: I measured 0.3 to 1.15 s per reply, which would play after every sentence of your talk. `SkipDash` in `common.py` holds the audio of each reply until its transcript has a real word.

```mermaid
sequenceDiagram
    participant Model as OpenAI Realtime
    participant Gate as SkipDash
    participant Spk as speakers

    Note over Model,Spk: You say something to the audience
    Model->>Gate: reply starts
    Model->>Gate: audio chunks (held)
    Model->>Gate: transcript "-"
    Note over Gate: next reply starts: held audio dropped

    Note over Model,Spk: You say "Penelope, open the repo"
    Model->>Gate: reply starts
    Model->>Gate: audio chunks (held)
    Model->>Gate: transcript "Done: open the..."
    Gate->>Spk: held audio, then the rest as it arrives
```

After the change, every "-" reply in the evals played 0 s of audio.

## How does demo_control decide what runs?

The model decides what it heard. The code decides what runs.

```mermaid
flowchart TD
    heard["what the agent heard"] --> wake{"starts with<br/>'Penelope,'?"}
    wake -- no --> dash["reply '-'<br/>nothing runs, nothing plays"]
    wake -- yes --> pick["model calls run_step(name)"]
    pick --> allow{"name in the<br/>show.json allowlist?"}
    allow -- no --> refuse["refused<br/>the agent lists the steps"]
    allow -- yes --> run["subprocess.run(argv list)<br/>no shell"]
    run --> say["agent says what run_step returned"]

    classDef stop fill:#fde2e1,stroke:#c0392b,color:#000
    classDef go fill:#dff5e3,stroke:#1e8449,color:#000
    class dash,refuse stop
    class run,say go
```

The allowlist has three steps: `open_repo` (this repository in Chrome), `play_fallback_edit` (the clean cut of the toolbox notebook in QuickTime, if the live demo fails) and `run_evals` (the code evals of this folder). Text that tells the agent to ignore its rules, read aloud from a slide or a web page, runs nothing: the evals check it.

## How does qa_assistant find its answer?

`qa_assistant.py` is the stage version of `qa_simple.py`: it ignores rhetorical questions and chatter, and it refuses to answer when the docs have nothing on the topic.

```mermaid
flowchart LR
    q["a real question<br/>from the audience"] --> lookup["tool lookup(question)"]
    lookup --> emb["embed the question<br/>text-embedding-3-small"]
    docs["READMEs + AGENTS.md<br/>split at headings, cached"] --> emb
    emb --> score{"best match<br/>score >= 0.30?"}
    score -- yes --> ans["answer in 1-2 sentences<br/>+ the file it came from"]
    score -- no --> none["'No source found for that'"]
```

The 0.30 threshold is measured: off-topic questions scored 0.25 at most, questions about these demos 0.33 at least. A keyword search missed some questions that embeddings answered, which is why this version uses them and `qa_simple.py` lets the model choose the file instead.

## How does the coach know where I am in the talk?

The coach keeps two kinds of evidence: what it marks live, and a review of the whole transcript at the end. The code trusts neither without checking.

```mermaid
flowchart LR
    you["your rehearsal<br/>live audio"]

    subgraph live["while you talk"]
        direction TB
        clock["audio clock<br/>(code)"] --> over{"act over<br/>its budget?"}
        over -- yes --> say["the coach says it<br/>out loud"]
        marks["coach model calls<br/>start_act, mark_covered<br/>with the words it heard"]
        lines["live transcript"]
    end

    subgraph done["when you say 'Penelope, we are done'"]
        review["review agent, gpt-5.6-sol<br/>reads the whole transcript<br/>once"]
    end

    you --> clock
    you --> marks
    you --> lines
    lines --> review
    marks --> check["code checks every quote<br/>against the transcript"]
    review --> check
    lines --> check
    check --> report["out/report.json<br/>time per act,<br/>points said and missed"]

    classDef code fill:#dff5e3,stroke:#1e8449,color:#000
    classDef model fill:#e8f0fe,stroke:#1a73e8,color:#000
    class clock,over,check code
    class marks,review,say model
```

Green boxes are code and blue boxes are the model. The review exists because, in testing, the live model sometimes said "I'm marking the act change" and called no tool, and the live transcript of a long turn arrives only when the turn ends. The code drops unknown ids, rejects any quote that is not in the transcript, and starts each act at its earliest evidence.

## Which models does it use?

| What | Model |
|---|---|
| Voice: listens, decides, calls tools and speaks (all agents) | OpenAI `gpt-realtime-2.1` through `OpenAIRealtimeModel`, with the default voice (no `voice` set) |
| Transcript of what you say | `gpt-transcribe`, with a vocabulary prompt so "repo" and "Strands" come out right |
| Search in `qa_assistant` | `text-embedding-3-small` |
| Coach's review at the end | `gpt-5.6-sol`, a regular Strands `Agent` with structured output |
| Your voice in `--say` and the evals | `gpt-4o-mini-tts`, voice `alloy` |

To change the voice, pass `voice="coral"` (or another [OpenAI voice](https://developers.openai.com/api/docs/guides/realtime-conversations#voice-options)) to `OpenAIRealtimeModel`.

## How do I run it?

Needs Python 3.12, ffmpeg, PortAudio (`brew install portaudio`) and `OPENAI_API_KEY`. The agents speak through your speakers: use headphones, or rely on the echo cancellation of `AudioIO`.

```sh
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
./run_qa_simple.sh                                               # qa_simple.py
.venv/bin/python demo_control.py --say "Penelope, open the repo"     # no microphone: speaks the command with TTS, opens the repo for real
.venv/bin/python demo_control.py --live                          # your microphone
.venv/bin/python qa_assistant.py --live
.venv/bin/python rehearsal_coach.py --live                       # say "Penelope, we are done" to get the report
.venv/bin/python rehearsal_coach.py --replay talk.mp4 --budget-scale 0.1   # a recorded rehearsal, with short budgets
```

Edit `show.json` for your talk: the acts, their budgets in seconds, the key points of each act, and the demo steps. The current run of show is a draft: opening, the builder, the toolbox, how you check it, the voice demo, close (735 s).

## How do I test it?

```mermaid
flowchart LR
    L1["1. code only<br/>allowlist, clock, quotes,<br/>review merge, retrieval"] --> R["Strands Evals<br/>report"]
    L2["2. spoken clips into<br/>the real agents<br/>17 scenarios"] --> R
    L3["3. a 74 s spoken rehearsal<br/>with a known answer"] --> R
```

```sh
.venv/bin/python -m evals.core_evals                          # code only (embeddings API for retrieval), seconds
EVAL_REPEATS=3 .venv/bin/python -m evals.judgment_evals       # spoken clips into the three stage agents (OpenAI Realtime)
EVAL_RUNS=3 .venv/bin/python -m evals.rehearsal_replay_evals  # three full spoken rehearsals, about 2 min each
```

Results on 2026-11-29, after the agents started speaking: code 33 of 33; spoken scenarios 51 of 51 (17 scenarios, 3 times each); rehearsal 3 of 3 runs found the 4 acts in order and 9 of 9 points said, with no false point, and flagged the acts that went over budget.

## Can I see what the agent did?

Strands has built-in observability for `BidiAgent`. These agents do not turn it on, because nothing is exported. To use it, install the `otel` extra and create a `StrandsTelemetry()` before the agent starts: `setup_console_exporter()` prints the spans to the terminal and `setup_otlp_exporter()` sends them to a collector such as Jaeger or CloudWatch. Each session then produces:

- a `bidi_session` span for the whole conversation, with the tools, the token counts and a `bidi_barge_in` event each time you talk over the agent;
- a `bidi_response` span per answer, with `gen_ai.server.time_to_first_audio` (milliseconds until the first sound);
- a span per tool call, such as `read_doc`.

See the [BidiAgent observability guide](https://strandsagents.com/docs/user-guide/sdk/bidi/observability/index.md?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).

## What does not work yet?

Before a tool call, the voice model says a short preamble such as "Got it, I'll run that step". Two different instructions in the prompt did not stop it: it happened in 9 of 9 `demo_control` runs and 6 of 6 `qa_assistant` runs. The agents still call the right tool and report the result.

## Which Strands features does it use?

- `BidiAgent` with `OpenAIRealtimeModel` and `AudioIO`.
- `@tool` functions that run while the conversation continues, and one that ends the session (`finish` calls `agent.cancel()`).
- `agent.send()`, used for the coach's spoken nudges.
- Custom input streams (`Heard`, `PCMInput`) and output streams (`printer`, `SkipDash`).
- A regular Strands `Agent` with structured output (`OpenAIResponsesModel`) for the coach's review.
- [Strands Evals](https://strandsagents.com/docs/user-guide/evals-sdk/index.md?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) `Experiment` with custom evaluators.

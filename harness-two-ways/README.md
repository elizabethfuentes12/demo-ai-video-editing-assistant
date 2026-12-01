# Strands harness, two ways: let it write the code, or hand it your tools

A demo for creators. Two folders, one notebook each, on the same raw take (142 s, with a slate, a failed take, a retake and pauses).

| | `builder/` | `toolbox/` |
|---|---|---|
| What the harness gets | shell, file tools and one Agent Skill (`skills/talking-head-edit`) | two `@tool` functions you wrote (`transcript`, `keep`), nothing else |
| Who writes the code | the agent, on every run | you, once |
| Clean cut: drop the slate, the failed take, the retake and the pauses | 82.5 s, about 156,000 tokens | 73.5 s, about 8,000 tokens |
| Finished video with HyperFrames: punch-ins at the cuts, word-by-word captions, keyword chips, a hook title | delivered, 1920x1080, 400,000 to 730,000 tokens (two runs) | not possible: no tool for it |
| Validation (`GoalLoop`): transcribes the result, fails on a slate or a repeated line, checks the Reel spec | | passed |
| Memory (Mem0) | | "I publish vertical" carried to a new agent |
| What it did (`result.metrics`, built in) | 19 loop cycles, 11 shell calls, 6 writes, 1 skill load | 4 loop cycles: 1 `transcript`, 2 `keep` |
| Strands Evals | `SkillInvoked`: it loaded `talking-head-edit` (1.0) | `ToolCalled("keep")` 2/2; model judge 1 of 2 (the "pauses removed" request left the slate in) |

Both are one `create_harness(...)` call with OpenAI `gpt-5.6-sol`. Numbers are one run each on 2026-11-20 (the finished video also on 2026-11-23): an order of magnitude, not a benchmark. Each result is checked with ffmpeg (size, duration, audio, pauses left), not taken from the agent's word.

## How does each notebook work?

```mermaid
flowchart LR
    take["media/talk.mp4<br/>raw take, 142 s"]

    subgraph B["builder/: the harness writes the code"]
        direction TB
        b1["create_harness<br/>shell, file tools, skill"] --> b2["loads skill<br/>talking-head-edit"]
        b2 --> b3["writes and runs<br/>whisper-1 + ffmpeg code"]
        b3 --> b4["pass 1: out/clean.mp4"]
        b4 --> b5["pass 2: HyperFrames<br/>out/final.mp4"]
    end

    subgraph T["toolbox/: the harness uses your tools"]
        direction TB
        t1["create_harness<br/>tools: transcript, keep"] --> t2["model picks the takes"]
        t2 --> t3["keep cuts them<br/>out/clean.mp4"]
        t3 --> t4["GoalLoop validator<br/>no slate, no repeat, Reel spec"]
        t4 -- "fails: reason sent back" --> t2
        t4 --> t5["Mem0 memory<br/>'I publish vertical'"]
    end

    subgraph O["after each run, built into Strands"]
        direction TB
        o1["result.metrics<br/>loop cycles, tokens, calls per tool"]
        o2["OpenTelemetry spans<br/>Jaeger, Langfuse, X-Ray"]
        o3["Strands Evals<br/>SkillInvoked, ToolCalled, model judge"]
    end

    take --> B
    take --> T
    B --> O
    T --> O
```

Both notebooks start from the same raw take. The builder gets general tools and a recipe (the skill) and writes new code on every run. The toolbox gets two tools you wrote and only decides what to keep. After a run, both read the same built-in data: `result.metrics` in the notebook, the same calls as OpenTelemetry spans if you send them to a backend, and Strands Evals scores the run.

## How does GoalLoop make the agent fix its own edit?

`GoalLoop` runs a check written in code after each answer. When the check fails, the agent gets the reason back as a new message and tries again, up to three times.

```mermaid
sequenceDiagram
    autonumber
    actor You
    participant Agent as toolbox agent
    participant Tools as transcript / keep
    participant Check as clean_reel (code)

    You->>Agent: "Make an Instagram Reel of talk.mp4"
    Agent->>Tools: transcript(video)
    Tools-->>Agent: sentences with start and end times
    Agent->>Tools: keep(parts, vertical=True)
    Tools-->>Agent: out/reel.mp4
    Agent->>Check: answer done
    Check->>Check: transcribe reel.mp4, measure it
    alt slate left, a line said twice, not 1080x1920, or over 90 s
        Check-->>Agent: fail + the reason, e.g. "the slate is still in it"
        Agent->>Tools: keep(other parts)
        Tools-->>Agent: out/reel.mp4
        Agent->>Check: answer done
    end
    Check-->>Agent: pass
    Agent-->>You: out/reel.mp4, a clean 1080x1920 Reel
```

In the last run the Reel passed on the first attempt. In the run before, the first Reel kept the slate, the check sent that reason back, and the second attempt passed.

## How does Strands Evals score the runs?

Each case is a request that a fresh agent runs. A check in code reads the tools it called, and a model judge reads the transcript of the edited video against a rubric.

```mermaid
flowchart LR
    case["Case<br/>a request"] --> task["task: a fresh agent<br/>runs the request"]
    task --> out["output: transcript<br/>of the edited video"]
    task --> traj["trajectory: tools called<br/>or the agent's messages"]
    traj --> code["check in code<br/>ToolCalled, SkillInvoked"]
    out --> judge["model judge<br/>OutputEvaluator + rubric"]
    code --> report["report: score, pass/fail,<br/>reason per case"]
    judge --> report
```

`GoalLoop` and Strands Evals answer different questions. `GoalLoop` runs inside one request and sends the agent back until the edit passes. Strands Evals runs many requests and tells you how often the agent gets it right. In the toolbox run above, the check in code passed both cases, and the judge caught the one that kept the slate.

## How do I run it?

1. Set your keys in the environment: `OPENAI_API_KEY` (the model, and whisper-1 for the transcripts), and `MEM0_API_KEY` for the memory part of `toolbox/` (create it at app.mem0.ai). No AWS account needed. ffmpeg must be on `PATH`; the builder also needs Node.js 22+ (its install cell runs `npm install` for HyperFrames 0.8.216 and GSAP 3.14.2).
2. Put a raw talking-head video at `media/talk.mp4`, or point `VIDEO` in the config cell at any video. Videos are not in git. A light copy of a large camera file:
   ```sh
   ffmpeg -i <camera-file>.mov -map 0:v:0 -map 0:a:0 -vf "scale=1280:720,fps=30" -c:v libx264 -preset veryfast -crf 26 -pix_fmt yuv420p -c:a aac -b:a 128k -ac 2 media/talk.mp4
   ```
3. Open `builder/builder.ipynb` or `toolbox/toolbox.ipynb` with any Python 3.10+ kernel and run the cells in order. The first one installs that folder's `requirements.txt` into the kernel you picked.

To reuse the harness for another job, edit `MODEL`, `VIDEO`, `VOCABULARY` (names the transcript must spell right) and `INSTRUCTIONS` in the config cell. The helpers cell deletes what an earlier run made (`out/` and `.agent/` in that folder).

## Which Strands features does it use?

- `create_harness`: a full agent in one call, with a tuned system prompt, prompt caching and context management by default.
- Agent Skills with progressive disclosure (builder): the model reads a skill's name and description until it needs the recipe (`talking-head-edit`: transcribe, decide the takes, cut, then a HyperFrames composition).
- `@tool` (toolbox): a Python function and its docstring are all the model needs.
- Lean toolbox: `builtin_tools=[]`, `builtin_plugins=["environment"]` and `background_tasks=False` cut what the model reads per call (about 28% fewer tokens, measured).
- `GoalLoop` (toolbox): a built-in plugin with a validator written in code (see the diagram above).
- Observability (both): every `AgentResult` carries `metrics` (loop cycles, tokens, calls per tool) with no setup, and every model and tool call is an OpenTelemetry span: `StrandsTelemetry().setup_otlp_exporter()` sends them to Jaeger, Langfuse or AWS X-Ray.
- [Strands Evals](https://strandsagents.com/docs/user-guide/evals-sdk/index.md?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) (both): `SkillInvoked` on the builder's run; `ToolCalled` and an `OutputEvaluator` judge on two toolbox cases.
- Memory (toolbox): on by default with local files and keyword search; `memory={"stores": [Mem0MemoryStore(...)]}` swaps in Mem0, which searches by meaning. Any `MemoryStore` plugs in the same way.

## Can it run in the cloud?

Yes. The agent is a plain Strands `Agent`: put it behind an HTTP endpoint in any Linux container (Amazon Bedrock AgentCore Runtime, Amazon ECS, Cloud Run, Modal) and a web page can send it a video and a request. With the memory in Mem0, the creator's preferences follow them from the laptop to the cloud. [sample-strands-harnesses](https://github.com/aws-samples/sample-strands-harnesses) has a working AgentCore Runtime deploy.

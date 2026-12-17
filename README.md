# AI Video Editing Assistant: Agents That Cut Your Raw Take and Help You Present It, Built with Strands Agents

You record a talking-head video, you flub a line, you say "okay, from the top", and now you have 142 seconds of footage with a slate, a failed take and a retake in it. In this repository I build an AI agent that cuts that take into a clean video with [Strands Agents](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el), two ways, and show the checks that tell me I can trust the result. Then I add voice agents that help me present it live: they run demo steps when I ask, answer audience questions and time my rehearsal.

## What is in this repository?

![One raw take, what to cut and what to keep](docs/images/raw-take.png)

| Demo | What it does | What you need |
|---|---|---|
| [`harness-two-ways/`](harness-two-ways/README.md) | The same Strands harness edits a raw take two ways. The **builder** gets a shell and a skill and writes the editing code itself (clean cut, then a finished video with captions and a hook title). The **toolbox** gets two tools I wrote and only decides what to keep, with `GoalLoop` validation and Mem0 memory. One notebook each | `OPENAI_API_KEY`, ffmpeg, Node.js 22+ for the builder, `MEM0_API_KEY` for the toolbox memory |
| [`stage-crew/`](stage-crew/README.md) | Voice agents built with the Strands `BidiAgent` on OpenAI `gpt-realtime-2.1`. All of them answer out loud. `qa_simple.py` (43 lines) answers questions about this repository; the stage agents run an allowlisted demo step when you say "Penelope, ...", answer audience questions, and coach your rehearsal against the run of show | `OPENAI_API_KEY`, macOS, Python 3.12, PortAudio, ffmpeg, a microphone |

No AWS account needed: both demos run on OpenAI.

## Which demo should I open first?

Start with `harness-two-ways/toolbox/toolbox.ipynb` if you want an agent that edits your video: it is the cheapest run and shows the whole loop, from the request to a validated clean cut. Start with `stage-crew/qa_simple.py` if you want to see a voice agent with tools.

## How do the two demos fit together?

```mermaid
flowchart LR
    take["raw take<br/>142 s, slate, failed take, retake"]

    subgraph H["harness-two-ways/: edit the video (notebooks)"]
        direction TB
        b["builder<br/>shell + skill: the agent writes the code"]
        t["toolbox<br/>2 tools you wrote: the agent picks the takes"]
        g["GoalLoop + Strands Evals<br/>check the edit"]
        b --> g
        t --> g
    end

    out["out/clean.mp4<br/>out/final.mp4"]

    subgraph S["stage-crew/: present it live (voice)"]
        direction TB
        dc["demo_control<br/>'Penelope, play the fallback edit'"]
        qa["qa_simple / qa_assistant<br/>answers from these READMEs"]
        rc["rehearsal_coach<br/>acts, key points, time"]
    end

    take --> H --> out
    out -. "fallback if the live demo fails" .-> dc

    classDef video fill:#e8f0fe,stroke:#1a73e8,color:#000
    classDef voice fill:#fef3e0,stroke:#e8710a,color:#000
    class b,t,g video
    class dc,qa,rc voice
```

The video demo is a request-and-answer agent: you give it a file and a request, and it returns a video. The stage demo is a realtime agent: it keeps one connection open, listens while you talk and answers out loud. If the live edit fails on stage, `demo_control` plays the clean cut the toolbox notebook made earlier.

## What does each approach cost?

![Tokens and dollars per clean cut](docs/images/clean-cut-cost.png)

On the same take, the toolbox made the clean cut with about 9,700 tokens (5 cents) and the builder with about 130,000
(32 cents) with `gpt-5.6-sol`: 13x the tokens but 5x the dollars, because most of the builder's tokens are cached
reads. Only the builder can make the finished video with captions and a hook title. With the small `gpt-5.6-luna` the
answer changes: the toolbox left the retake in, and the builder passed every task for 3 to 5 cents.
[`harness-two-ways/README.md`](harness-two-ways/README.md) has the charts and [`bench/RESULTS.md`](harness-two-ways/bench/RESULTS.md) every run.

<p align="center"><img src="docs/images/finished-video-chip.gif" width="70%" alt="The builder's finished video: a keyword chip and captions"></p>

## How do I run it?

```sh
git clone https://github.com/elizabethfuentes12/demo-ai-video-editing-assistant.git
cd demo-ai-video-editing-assistant
export OPENAI_API_KEY=...
```

**Edit a video.** Put a raw talking-head video at `harness-two-ways/media/talk.mp4` (videos are not in git), then open `harness-two-ways/toolbox/toolbox.ipynb` or `harness-two-ways/builder/builder.ipynb` and run the cells in order. The first cell installs what the notebook needs.

**Talk to the voice agent.** Use headphones, then:

```sh
cd stage-crew
./run_qa_simple.sh
```

Ask "How does the toolbox know what to cut?". Each folder's README covers the other agents and the evals.

## Which Strands features does it use?

- `create_harness` (both notebooks): a full agent in one call.
- Agent Skills (builder) and `@tool` functions (toolbox).
- `GoalLoop` (toolbox): runs a validator after each answer and sends the agent back with the reason when the edit fails.
- Memory with Mem0 (toolbox): "I publish vertical" is stored and sent to a new agent; whether the model uses it depends on the model (4 of 7 runs with `gpt-5.6-sol`, 0 of 7 with `gpt-5.6-luna`).
- `BidiAgent` with `OpenAIRealtimeModel` (`gpt-realtime-2.1`) and `AudioIO` (stage-crew): voice in, voice out, tools that run while the conversation continues.
- Built-in metrics and OpenTelemetry traces, and [Strands Evals](https://strandsagents.com/docs/user-guide/evals-sdk/index.md?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) to score many runs.

## What is not in git?

`media/` (input videos), `out/` (results), `.venv/`, `node_modules/` and `.agent/` (harness sessions and memory). Each folder has a `README.md` for people and an `AGENTS.md` for coding agents.

---

## Contributing

Contributions are welcome! See [CONTRIBUTING](CONTRIBUTING.md) for more information.

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). Please do **not** create a public GitHub issue.

## License

The code of this repository is licensed under MIT-0. See the [LICENSE](LICENSE) file.

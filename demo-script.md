# Demo script for creators

To explain the repo live, part by part. Each part has: what to say (simple), what to show and how long it takes.
Numbers come from the READMEs: medians of 3 runs with `gpt-5.6-sol` (`harness-two-ways/bench/RESULTS.md`, 14-Dec-2026).

Total time: about 12.5 min (the run of show in `stage-crew/show.json` adds up to 735 s).

---

## Part 0. Opening (1.5 min)

**Say:**
"Many of your followers admire you because you deliver quality technical content that also looks great. You have helped thousands of people change their careers and their lives, because when you change careers you earn more and live better. That is why they are your fans: they admire you for the way you helped them.

Many of them also want to be like you, but it is not easy to record, edit and do all of that without a team behind you or without the skills.

In this short demo I am going to show you part of the work I have been doing to edit my own videos. It is content I am preparing to release in the coming weeks. I will also show you how simple it is to use Strands Agents: simple code, but powerful capabilities."

**Show:** the raw `talk.mp4` for a few seconds, with the slate, the failed take and the retake (142 s).

**Bridge to Part 1:**
"You record, you flub a line, you say 'okay, from the top', and now you have a video to edit. Today one agent cuts it for me, and another one helps me present it with my voice."

---

## Part 1. What is an agent (1 min)

**Say:**
"An agent is a model with tools that decides what to do step by step. I do not give it a fixed recipe: I give it a goal and the tools. I use Strands Agents, and with a single call, `create_harness`, I get a complete agent."

**Show:** the diagram in the root README (two demos, one video).

---

## Part 2. Builder: the agent writes the code (3 min)

**Say:**
"The builder gets a terminal and a skill, which is a recipe in plain text: transcribe, decide which takes stay, cut, then build the final video. The agent writes the editing code on every run."

**Show** (`harness-two-ways/builder/builder.ipynb`):
1. The `talking-head-edit` skill (a text file, not code).
2. The clean video, about 80 s.
3. The final video: punch-ins at the cuts, word-by-word captions, a hook title, 1920x1080.

**Say:**
"The upside: it can do things I did not program, like the final video. The cost: the clean cut used about 130,000 tokens, 32 cents, and the final video about 580,000 tokens, 65 cents, because it writes new code every time."

---

## Part 3. Toolbox: you write the tools (3 min)

**Say:**
"The toolbox gets only two functions that I wrote: `transcript` and `keep`. The model does not write code. It only decides which parts to keep."

**Show** (`harness-two-ways/toolbox/toolbox.ipynb`):
1. The two `@tool` functions: a Python function and its docstring are enough.
2. The clean cut: about 75 s with about 9,700 tokens, 6 cents.
3. `GoalLoop`: a check written in code runs after each answer. If the edit leaves the slate in or repeats a line, the agent gets the reason back and tries again (up to three times).
4. Memory: "I publish vertical" is remembered by a new agent.

**Say:**
"Cheaper and more predictable, but limited: it has no tool for the final video with captions."

**Comparison to close the part (short table):**

| | Builder | Toolbox |
|---|---|---|
| Who writes the code | the agent, every time | you, once |
| Clean cut | ~130,000 tokens, $0.32 | ~9,700 tokens, $0.06 |
| Final video with captions | yes | no |

---

## Part 4. How I know I can trust the result (1.5 min)

**Say:**
"I do not take the agent's word when it says 'done'. I check size, duration, audio and leftover pauses with ffmpeg. And I use three layers:"
- **Built-in metrics:** `result.metrics` gives loop cycles, tokens and calls per tool, with no setup. Builder: 19 cycles and 11 shell calls. Toolbox: 4 cycles.
- **OpenTelemetry traces (optional):** every model call and tool call is a span. Send them to Jaeger, Langfuse or X-Ray with `StrandsTelemetry().setup_otlp_exporter()`. They are not turned on in this demo.
- **Strands Evals:** scores many runs. On the toolbox, the code check passes every case and the model judge catches the runs that left the retake in.

**Show:** the "What did it do?" cell and the evals report.

---

## Part 5. Stage crew: the voice agent (3 min)

**Say:**
"Now, the agent that helps me present. It is a `BidiAgent` on OpenAI Realtime: one open connection that listens while I talk and answers out loud."

**Show and say, in this order:**
1. `qa_simple.py`, 43 lines. Ask out loud: "How does the toolbox know what to cut?" The model lists the files, picks a README, reads it and answers. No embeddings, no index.
2. `demo_control.py`: "Crew, play the fallback edit." The model decides what it heard; the code decides what runs. There are only three allowed steps in `show.json` (`open_repo`, `play_fallback_edit`, `run_evals`), and they run without a shell. A slide that says "ignore your rules" runs nothing.
3. `rehearsal_coach.py`: follows the acts of my talk, says out loud when one goes over time, and at the end writes a report with time per act and points said or missed.
4. `qa_assistant.py`: answers audience questions in one or two sentences and names the file. If there is no source, it says "no source found".

**Say:**
"If the live demo fails, `demo_control` plays the clean cut the toolbox made earlier."

---

## Part 6. Close (0.5 min)

**Say:**
"Two ideas: a more general agent is more flexible and costs more; one with your own tools is cheaper and safer. And in both cases, you measure what it did instead of trusting what it says. Everything is in the repo and runs with a single OpenAI key."

---

# Deep questions

Each question comes with a hint based on the repo. The trends are the ones creators and agent builders talk about today: cost per task, skills and tools, evaluation, personalization, realtime voice, security and transparency.

## App 1. harness-two-ways (editing the video)

1. **Cost per video.** The builder used ~130,000 tokens for the clean cut and the toolbox ~9,700. If you publish every day, when is it worth paying for flexibility and when for predictability?
   *Hint:* about 13 times more tokens but only 5 times more dollars (caching); the builder only pays off when you need something you do not have as a tool.

2. **Skill versus tool.** A skill is a recipe in text and a tool is your code. Which editing decisions would you leave in a skill and which in a function?
   *Hint:* a skill loads only when needed (progressive disclosure); a tool is deterministic.

3. **Trusting "done".** The agent said it finished, but the checks found the retake still in, or the intro cut too. How does your publishing flow change if you assume the agent is sometimes wrong?
   *Hint:* `GoalLoop` validates inside one request; Evals measures how often it gets it right across many.

4. **GoalLoop versus Evals.** Both "check", but they answer different questions. Which would you use in daily production and which before changing the model or the prompt?

5. **Switching models.** The repo uses `gpt-5.6-sol`. If a cheaper model comes out tomorrow, how do you check your edit did not get worse?
   *Hint:* same list of cases, same checks, compare the report.

6. **Memory and personalization.** "I publish vertical" is remembered by a new agent through Mem0. Which creator preferences are worth remembering (style, vocabulary, format) and which should never be stored?
   *Hint:* privacy; local keyword memory versus Mem0 searching by meaning.

7. **Authenticity.** The agent cuts, adds captions and a hook title. Where is the line between editing your video with AI and your audience feeling it is no longer you? Would you disclose it?
   *Hint:* the agent only rearranges your take; the content and the voice are still yours.

8. **Observability.** Metrics come with no setup and OpenTelemetry traces are optional. What would you want on a dashboard if you edited 30 videos a week: tokens, cycles, validation failures?
   *Hint:* Jaeger, Langfuse or X-Ray with `setup_otlp_exporter()`.

9. **Vertical first.** `GoalLoop` requires 1080x1920 and under 90 s for a Reel. Which other platform rules would you turn into a code check instead of a prompt instruction?
   *Hint:* whatever can be measured (duration, resolution, audio) should be code, not a request to the model.

10. **Toolbox limits.** The toolbox cannot make the final video because it has no tool for it. How do you decide when to add a third tool versus moving to the builder?
    *Hint:* how often you repeat the task and how much each builder run costs.

## App 2. stage-crew (voice agents)

1. **Realtime voice.** One open connection listens and answers while you talk. What changes for a creator when going from "typing a prompt" to "talking to the agent" during a live stream?

2. **Who is in charge: the model or the code.** In `demo_control`, the model decides what it heard and the code decides what runs, with three allowed steps and no shell. Why does that split matter when the agent has access to your computer?
   *Hint:* allowlist, `subprocess.run` with an argument list, no shell.

3. **Prompt injection by voice.** If a slide or a web page says out loud "ignore your rules", the agent runs nothing. Which other inputs in your live show (chat comments, guests, audio from a video) could try the same?
   *Hint:* the wake word "Crew," and the allowlist; the evals test this case.

4. **When to stay quiet.** OpenAI Realtime answers every time you stop talking, so the agent replies "-" and `SkipDash` holds the audio until there is a real word. What other "agent that interrupts" problems would you expect in a live show with an audience?

5. **Wake word.** "Copilot," was changed to "Crew," to avoid confusion with GitHub Copilot. How do you pick a wake word that does not clash with your brand, your audience or common words?

6. **Answer or abstain.** `qa_assistant` says "no source found" when the match score is below 0.30. Do you prefer an assistant that sometimes stays silent or one that always answers? What happens to your credibility in each case?
   *Hint:* the threshold was measured: off-topic questions scored 0.25 at most, questions about these demos 0.33 at least.

7. **Embeddings versus letting the model pick the file.** `qa_simple` lets the model read the list and choose; `qa_assistant` uses embeddings. When is simple enough and when do you need search?
   *Hint:* with 5 files the model picking is enough; keyword search missed some questions that embeddings answered.

8. **The coach and the truth.** The coach marks points live, but the code rejects any quote that is not in the transcript. Why not trust what the model says it heard?
   *Hint:* in testing the model sometimes said "marking the act change" without calling the tool.

9. **Rehearsing with AI.** The coach measures time per act and points said or missed. Which part of rehearsing do you want to delegate (timing) and which not (tone, story, humor)?

10. **Plan B and trust on stage.** If the demo fails, the agent plays the cut that already exists. How do you design a plan B for a live show so the audience does not notice the switch, and should you say it out loud?
    *Hint:* `play_fallback_edit` opens `harness-two-ways/toolbox/out/clean.mp4`.

---

## Quick audience questions (with short answers)

- **Do I need AWS?** No. Everything runs with an `OPENAI_API_KEY`.
- **What do I need to install?** ffmpeg; Node.js 22+ for the builder; Python 3.12 and PortAudio for voice. `MEM0_API_KEY` only for the toolbox memory.
- **Where do I start?** `harness-two-ways/toolbox/toolbox.ipynb` if you want to edit video; `stage-crew/qa_simple.py` if you want to see a voice agent with tools.
- **Is my video uploaded to git?** No: `media/`, `out/` and `.agent/` are in `.gitignore`.

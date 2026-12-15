# Bench: Strands harness two ways, small vs large model, 3 runs (14-Dec-2026)

Source: these notebooks as committed (the bench runs copies; the notebooks are unchanged), raw take
`media/talk.mp4` (142.3 s: slate, problem intro, a failed take, restart chatter, the good retake).
Models: `openai/gpt-5.6-sol` (large) and `openai/gpt-5.6-luna` (small). strands-harness 0.3.4, strands-agents 1.64.0,
strands-agents-evals 1.11.0, mem0-strands 0.1.1. The Strands Evals judge is `gpt-5.6-sol` in every run (same judge for
both models). USD at OpenAI Standard short-context list prices read on 14-Dec-2026 from
https://developers.openai.com/api/docs/pricing (per 1M tokens: sol $5 input, $0.50 cached read, $6.25 cache write,
$30 output; luna $0.20, $0.02, $0.25, $1.20), assuming `inputTokens` includes cached reads and writes.
Total spend of the bench: about $17.80 (sol $17.04, luna $0.76), plus whisper-1 for the checks.

**Every result below was checked in code** (ffmpeg size and duration, whisper-1 transcript): never the agent's word.
Medians, with the min–max of the 3 runs.

## 1. The notebooks as they are

| Step | Harness | Model | Tokens | USD | Seconds | Quality (code check, 3 runs) |
|---|---|---|---|---|---|---|
| Clean cut | toolbox | sol | 9,692 (9,531–10,028) | $0.063 | 43 | clean 3/3, all content kept 3/3 |
| Clean cut | toolbox | luna | 8,727 (6,649–9,411) | $0.004 | 47 | clean 1/3, all content 1/3 (retake left in) |
| Clean cut (pass 1) | builder | sol | 129,896 (111,626–237,957) | $0.324 | 97 | clean 3/3, all content **2/3** (once it cut the whole problem intro) |
| Clean cut (pass 1) | builder | luna | 193,312 (77,270–196,165) | $0.014 | 95 | clean 3/3, all content **1/3** |
| Finished video (pass 2) | builder | sol | 576,610 (271,376–590,647) | $0.653 | 184 | 1920x1080 3/3; same content as its pass 1 |
| Finished video (pass 2) | builder | luna | 699,883 (293,283–1,156,910) | $0.037 | 158 | 1920x1080 3/3; same content as its pass 1 |
| Reel + GoalLoop | toolbox | sol | 20,480 (15,069–21,256) | $0.083 | 109 | passed 3/3, **after 2 attempts in 3/3** (the first Reel failed the check) |
| Reel + GoalLoop | toolbox | luna | 14,696 (10,932–17,920) | $0.004 | 100 | passed 3/3 (2 attempts in 2/3) |
| Memory: "I publish vertical" → new agent | toolbox | sol | 7,057 | $0.037 | 28 | vertical **1/3** |
| Memory | toolbox | luna | 9,221 | $0.004 | 48 | vertical **0/3** |
| "Add captions and chips" (no tool for it) | toolbox | sol / luna | 16,266 / 7,343 | $0.135 / $0.003 | 59 / 29 | wrote a `final.mp4` anyway in **6/6** runs: a plain cut, no captions |

Ratios (sol, clean cut): builder / toolbox = **13x the tokens** (11x to 25x across runs) but **5x the dollars**, because
most builder tokens are cached reads at a tenth of the price.

## 2. Harder tasks (same take, one request each, fresh agent, checks in code)

| Task | Toolbox sol | Toolbox luna | Builder sol | Builder luna |
|---|---|---|---|---|
| H1 hook-first Short: ≤ 30 s, 1080x1920, opens with the "70 times" sentence | 3/3 · $0.037 | 3/3 · $0.002 | 3/3 · $1.00 | 3/3 · $0.047 |
| H2 problem only (no plan of the video) | 3/3 · $0.045 | 3/3 · $0.002 | 3/3 · $0.85 | 3/3 · $0.027 |
| H3 two deliverables in one request (16:9 clean cut + Reel ≤ 60 s ending on "Let's start") | 3/3 · $0.091 | **1/3** · $0.007 | 3/3 · $1.06 | 3/3 · $0.038 |
| H4 fix a cut: drop the "another chat model" part, keep the rest | 3/3 · $0.057 | 3/3 · $0.002 | **2/3** · $0.96 | 3/3 · $0.042 |
| Tokens per task (median) | 7,000 to 14,000 | 7,000 to 19,000 | 525,000 to 830,000 | 500,000 to 850,000 |
| Seconds per task (median) | 32 to 83 | 30 to 95 | 234 to 403 | 203 to 371 |

Failures: toolbox·luna H3 left the retake in the 16:9 cut (and once in the Reel); builder·sol H4 once dropped the whole
problem intro (over-cut, the same failure as its pass 1).

## 3. What this says (for the script and the claim table)

1. **The toolbox with the large model is the only cell that never failed an edit** (clean cut 3/3 complete, all four
   harder tasks 3/3; its memory demo did fail, see 5), at 7,000 to 20,000 tokens and $0.04 to $0.09 per task.
2. **The builder handles the harder tasks with either model** (11 of 12 with sol, 12 of 12 with luna) but uses
   **40 to 120 times more tokens** than the toolbox per task, and minutes instead of seconds.
3. **The small model changes the trade-off.** Builder·luna costs $0.03 to $0.05 per harder task, less than
   toolbox·sol, and passed all twelve. On the toolbox, luna left the retake in (clean cut 1/3, H3 1/3): with narrow
   tools the model's judgement is all that is left, and the small model's judgement was not enough.
4. **"Done" is not done.** The builder's clean cut sounded clean in every run but cut too much in 1/3 (sol) and 2/3
   (luna). The toolbox wrote a `final.mp4` in 6/6 runs when asked for captions it cannot make. GoalLoop caught the
   first Reel in 3/3 sol runs. Only checks in code see these.
5. **Memory: the agent remembers, the model decides whether to use it.** Verified step by step
   (`memory_check.py`, 3 more runs per model, the request sent to the model intercepted):
   - **Stored:** "User publishes all videos in vertical format" landed in Mem0 in every run (12 of 12).
   - **Retrieved and sent:** the harness folds a `<memory>` block with that entry into the user turn of the first
     model call in **6 of 6** runs (ephemeral: it never enters `agent.messages`, so it cannot be seen there).
   - **Used:** the model passed `keep(vertical=True)` in **sol 4 of 7** runs (bench 1/3, diagnostics 3/4) and
     **luna 0 of 7**. The two sol runs that went vertical in the check also called `search_memory` first.
   - So the README's "4 of 4" (Nov 2026) does not repeat. A preference that must hold (the publishing format) goes
     in code: read it and pass it to the tool, or check 1080x1920 with `GoalLoop` like the Reel. Do not show memory
     on camera as something that always works.

These are 3 runs on one take: enough to say what repeats here, not a benchmark. The video should say so.

## Reproduce

```bash
export DEMO_REPO=<path to demo-ai-video-editing-assistant> BENCH=/tmp/h2w-bench OPENAI_API_KEY=... MEM0_API_KEY=...
# venv and kernel as in harness-two-ways/AGENTS.md (+ nbconvert); builder/node_modules installed
mkdir -p $BENCH && cp $DEMO_REPO/harness-two-ways/bench/*.py $DEMO_REPO/harness-two-ways/bench/*.sh $BENCH/ && cd $BENCH
./all.sh          # 12 notebook runs (3 per notebook per model), about 70 minutes
./hard_all.sh     # 48 harder tasks after all.sh, about 2.5 hours
python quality.py && python report.py && python charts.py   # charts.py rewrites docs/images/*.png (needs matplotlib)
```

`data/` holds every run's per-call usage (`*-calls.jsonl`), the files it produced (`*-result.json`) and the harder
tasks (`hard-*.json`); `memory_check.py` is the memory diagnostic (stored → sent → used); `quality.json` is the clean/complete check of every clean cut and finished video.

"""Layer 3 for the rehearsal coach: a spoken rehearsal of about 85 s whose right answer is known, run RUNS times through the real agent.

The rehearsal (TTS) covers the acts hook, build, toolbox and prove, and skips voice and close. It says some key points and leaves
others out on purpose. We compare the coach's report to that ground truth: which acts it saw, which points it confirmed, and
whether it ever confirmed a point that was not said (a false point is worse than a missed one).

    python -m evals.rehearsal_replay_evals          (EVAL_RUNS, default 3; about 85 s per run)
"""

import asyncio
import concurrent.futures
import json
import os
import pathlib
import sys
from types import SimpleNamespace

from strands_evals import Case, Experiment
from strands_evals.evaluators import Evaluator
from strands_evals.types.evaluation import EvaluationData, EvaluationOutput

import rehearsal_coach
from common import RATE, Clock, PCMInput, run_agent, speak

CACHE = pathlib.Path(__file__).parent / "fixtures" / "clips"
TALK = [
    "Welcome everyone. The model is not what makes an agent reliable. The harness around it is.",
    "In this session I build an agent that turns a raw recording into a clean video, and I show the tests that tell me I can trust it.",
    "Let's start with the builder. The agent is built with create harness in a few lines. When I ask for a clean cut, it loads a skill "
    "with the editing recipe. Then it writes its own transcription and ffmpeg code, runs it, checks the file, and fixes what is wrong. "
    "It can make the finished video too, with captions and keyword chips. But it writes new code on every run, and you pay for it in tokens.",
    "Now the second way, the toolbox. You give it your own tools, and it only decides what to keep. "
    "GoalLoop checks the result and sends the agent back when it fails.",
    "So how do you check it? Every result carries metrics: loop cycles, tokens and tool calls. "
    "And Strands Evals scores many runs, with a check in code and a model judge.",
]
# Ground truth of TALK: the acts it covers, in order, and which key points it says. It skips "voice" and "close",
# and on purpose leaves out toolbox-memory and prove-catch, which are in show.json.
TRUTH = {
    "acts": ["hook", "build", "toolbox", "prove"],
    "said": {"hook-reliable", "hook-promise", "build-harness", "build-skill", "build-cost", "toolbox-tools", "toolbox-goalloop",
             "prove-metrics", "prove-evals"},
    "not_said": {"toolbox-memory", "prove-catch", "voice-realtime", "voice-speaks", "close-repo", "close-spanish"},
}


async def one_run() -> dict:
    clock, args = Clock(), SimpleNamespace(budget_scale=0.1)
    agent = rehearsal_coach.build(clock, args)
    pcm = b"\x00\x00" * RATE + b"".join(speak(t, CACHE) + b"\x00\x00" * RATE * 2 for t in TALK)
    src = PCMInput(pcm, tail_s=6)
    await run_agent(agent, clock, "coach", src, seconds=src.seconds + 5, quiet=True)
    return rehearsal_coach.final_report(agent.rehearsal, clock.now(), clock.lines) | {"tools": clock.tools}


def task(case: Case) -> dict:
    with concurrent.futures.ThreadPoolExecutor(1) as ex:
        return {"output": ex.submit(lambda: asyncio.run(one_run())).result()}


class ActsSeen(Evaluator):
    def evaluate(self, case: EvaluationData) -> list[EvaluationOutput]:
        r = case.actual_output
        seen = [a["act"] for a in r["acts"] if a["started"]]
        ok = seen == TRUTH["acts"]
        return [EvaluationOutput(score=1.0 if ok else 0.0, test_pass=ok, reason=f"started {seen}; skipped {r['acts_skipped']}")]


class PointsConfirmed(Evaluator):
    """No false points (precision 1.0) and at least 7 of the 9 points that were said (recall >= 0.78)."""

    def evaluate(self, case: EvaluationData) -> list[EvaluationOutput]:
        r = case.actual_output
        said = {p for a in r["acts"] for p in a["said"]}
        false, got = said & TRUTH["not_said"], said & TRUTH["said"]
        recall = len(got) / len(TRUTH["said"])
        ok = not false and recall >= 0.78
        return [EvaluationOutput(score=recall if not false else 0.0, test_pass=ok,
                                 reason=f"confirmed {len(got)}/{len(TRUTH['said'])}; false points {sorted(false) or 'none'}; not confirmed {sorted(TRUTH['said'] - got)}")]


class OverBudget(Evaluator):
    """At 10% budgets the build part of TALK (about 30 s) is longer than its 18 s budget: the report must show build over budget."""

    def evaluate(self, case: EvaluationData) -> list[EvaluationOutput]:
        over = {a["act"]: a["over_s"] for a in case.actual_output["acts"]}
        ok = over.get("build", 0) > 0
        return [EvaluationOutput(score=1.0 if ok else 0.0, test_pass=ok, reason=f"over_s per act {over}")]


def main() -> int:
    runs = int(os.environ.get("EVAL_RUNS", "3"))
    cases = [Case[str, dict](name=f"rehearsal #{i + 1}", input="rehearsal") for i in range(runs)]
    report = Experiment[str, dict](cases=cases, evaluators=[ActsSeen(), PointsConfirmed(), OverBudget()]).run_evaluations(task)
    report.display()
    for case, ok, why in zip(report.cases, report.test_passes, report.reasons):
        print(f"{'PASS' if ok else 'FAIL'}  {case['name']:<14} {case.get('evaluator', ''):<16} {str(why)[:170]}")
    return 0 if all(report.test_passes) else 1


if __name__ == "__main__":
    sys.exit(main())

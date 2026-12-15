"""Rehearsal coach: rehearse your talk against the run of show in show.json and get a report.

A small BidiAgent that listens while you rehearse and keeps three things:
  - which act you are in (tool start_act),
  - which key points you actually said (tool mark_covered, with the words you said),
  - how long each act took against its budget (measured by the code from the audio clock, not by the model).
It tells you out loud when an act goes over budget (the code decides when, the agent says it). When you say
"Penelope, we are done" it writes out/report.json and prints the report.

    python rehearsal_coach.py --live
    python rehearsal_coach.py --replay rehearsal.m4a --budget-scale 0.1     # play a recording, budgets x0.1

The model decides WHAT you said and WHERE you are; the code checks it: a point only counts if the words the model quotes
are in the transcript near that moment.
"""

import asyncio
import difflib
import json
import re
from dataclasses import dataclass, field

from pydantic import BaseModel

from strands import Agent, ToolContext, tool
from strands.bidi import BidiAgent
from strands.models.openai_responses import OpenAIResponsesModel

from common import HERE, OUT, cli, make_model


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def quote_time(quote: str, lines: list[tuple[float, str]], at: float, before: float = 120.0, after: float = 60.0) -> float | None:
    """The clock of the line that best matches the quote, or None if no line near `at` is close enough."""
    q, best, when = words(quote), 0.0, None
    for t, text in lines:
        if at - before <= t <= at + after and q:
            m = sum(b.size for b in difflib.SequenceMatcher(None, q, words(text), autojunk=False).get_matching_blocks()) / len(q)
            if m > best:
                best, when = m, t
    return when if best >= 0.3 else None


def quote_heard(quote: str, lines: list[tuple[float, str]], at: float, before: float = 120.0, after: float = 60.0, need: float = 0.7) -> bool:
    """True if at least `need` of the quote's words appear, in order, in what the speaker said in [at-before, at+after]."""
    q = words(quote)
    heard = words(" ".join(t for when, t in lines if at - before <= when <= at + after))
    if len(q) < 3 or not heard:
        return False
    matched = sum(b.size for b in difflib.SequenceMatcher(None, q, heard, autojunk=False).get_matching_blocks())
    return matched / len(q) >= need


def line_start(lines: list[tuple[float, str]], when: float) -> float:
    """When the line that arrived at `when` began: the live transcript sends a line when the speaker pauses, so the line began
    roughly when the line before it arrived (0 for the first line)."""
    before = [t for t, _ in lines if t < when]
    return max(before) if before else 0.0


# ---------------------------------------------------------------- the review at the end

REVIEW_MODEL = "gpt-5.6-sol"  # OpenAI Responses API (chat completions rejects the structured-output tool with reasoning)


class ActStart(BaseModel):
    act_id: str
    line: int


class PointSaid(BaseModel):
    point_id: str
    line: int
    quote: str


class Review(BaseModel):
    """Where each act begins and which key points were said, by transcript line number."""
    acts: list[ActStart]
    points: list[PointSaid]


def review_transcript(acts: list[dict], lines: list[tuple[float, str]]) -> Review:
    """A separate, non-realtime agent reads the whole transcript once. The live model sometimes says it will mark a point and
    then calls no tool; this review does not depend on that. Its answer is checked by the code (apply_review)."""
    plan = "\n".join(f'act "{a["id"]}" ({a["title"]}); points: ' + "; ".join(f'{p["id"]} = {p["text"]}' for p in a["points"]) for a in acts)
    numbered = "\n".join(f"[{i}] {t}" for i, (_, t) in enumerate(lines))
    agent = Agent(model=OpenAIResponsesModel(model_id=REVIEW_MODEL), callback_handler=None,
                  system_prompt="You review the transcript of a talk rehearsal against its run of show. Be literal: only report what was said.")
    prompt = (f"Run of show:\n{plan}\n\nTranscript, one line per number:\n{numbered}\n\n"
              "For each act the speaker covered, give the number of the line where it begins. For each key point the speaker said "
              "in their own words, give its line number and the exact words from that line (at least four words). Leave out acts "
              "and points that were not said.")
    return agent(prompt, structured_output_model=Review).structured_output


@dataclass
class Rehearsal:
    acts: list[dict]
    scale: float = 1.0
    starts: list[tuple[str, float]] = field(default_factory=list)  # (act id, clock) in the order they began
    claims: list[dict] = field(default_factory=list)  # what the model said was covered
    reviewed: list[tuple[str, float]] = field(default_factory=list)  # (act id, line start) from the review at the end

    def act(self, act_id: str) -> dict | None:
        return next((a for a in self.acts if a["id"] == act_id), None)

    def point(self, point_id: str) -> tuple[dict, dict] | None:
        return next(((a, p) for a in self.acts for p in a["points"] if p["id"] == point_id), None)

    def budget(self, a: dict) -> float:
        return a["budget_s"] * self.scale

    def start_act(self, act_id: str, now: float) -> str:
        if not self.act(act_id):
            return f"Unknown act '{act_id}'. Acts: {', '.join(a['id'] for a in self.acts)}."
        if not self.starts or self.starts[-1][0] != act_id:
            self.starts.append((act_id, now))
        return self.status(now)

    def mark_covered(self, point_id: str, quote: str, now: float) -> str:
        found = self.point(point_id)
        if not found:
            return f"Unknown point '{point_id}'."
        self.claims.append({"point": point_id, "act": found[0]["id"], "quote": quote, "at": now})
        return "Noted."

    def covered(self, lines: list[tuple[float, str]]) -> dict[str, dict]:
        """Claims that the transcript backs up. Checked late (here), because the live transcript arrives after the audio."""
        ok = {}
        for c in self.claims:
            if c["point"] not in ok and quote_heard(c["quote"], lines, c["at"]):
                when = quote_time(c["quote"], lines, c["at"])
                ok[c["point"]] = {**c, "line_at": line_start(lines, when) if when is not None else c["at"]}
        return ok

    def apply_review(self, review: "Review", lines: list[tuple[float, str]]) -> None:
        """Add the review's findings, checked by code: unknown ids and line numbers are dropped, a point becomes a claim that
        covered() still checks against the transcript, and an act starts when its line began."""
        for x in review.acts:
            if self.act(x.act_id) and 0 <= x.line < len(lines):
                self.reviewed.append((x.act_id, line_start(lines, lines[x.line][0])))
        for x in review.points:
            found = self.point(x.point_id)
            if found and 0 <= x.line < len(lines):
                self.claims.append({"point": x.point_id, "act": found[0]["id"], "quote": x.quote, "at": lines[x.line][0], "by": "review"})

    def effective_starts(self, lines: list[tuple[float, str]] | None = None) -> list[tuple[str, float]]:
        """When each act began: the earliest of the model's start_act call, the review's line, and the first point of that act
        the transcript confirms. The live model often marks an act late (the transcript of a long turn arrives at its end),
        or says "switching to the break act" and never calls start_act."""
        first: dict[str, float] = {}
        for act_id, t in self.starts + self.reviewed:
            first[act_id] = min(first.get(act_id, t), t)
        if lines:
            for c in self.covered(lines).values():
                first[c["act"]] = min(first.get(c["act"], c["line_at"]), c["line_at"])
        return sorted(first.items(), key=lambda x: x[1])

    def spent(self, now: float, lines: list[tuple[float, str]] | None = None) -> dict[str, float]:
        starts, out = self.effective_starts(lines), {}
        for i, (act_id, t) in enumerate(starts):
            end = starts[i + 1][1] if i + 1 < len(starts) else now
            out[act_id] = out.get(act_id, 0.0) + (end - t)
        return out

    def current(self, lines: list[tuple[float, str]] | None = None) -> dict | None:
        starts = self.effective_starts(lines)
        return self.act(starts[-1][0]) if starts else None

    def over_by(self, now: float, lines: list[tuple[float, str]] | None = None) -> float:
        a = self.current(lines)
        return round(self.spent(now, lines).get(a["id"], 0.0) - self.budget(a), 1) if a else 0.0

    def status(self, now: float, lines: list[tuple[float, str]] | None = None) -> str:
        a = self.current(lines)
        if not a:
            return "No act started yet."
        spent, over = self.spent(now, lines)[a["id"]], self.over_by(now, lines)
        left = len(a["points"]) - len({c["point"] for c in self.claims if c["act"] == a["id"]})
        verdict = f"OVER budget by {over:.0f} s" if over > 0 else f"{-over:.0f} s left"
        return f"Act '{a['title']}': {spent:.0f} s of {self.budget(a):.0f} s ({verdict}); {left} point(s) not yet said."

    def report(self, now: float, lines: list[tuple[float, str]]) -> dict:
        ok, spent = self.covered(lines), self.spent(now, lines)
        acts = []
        for a in self.acts:
            s = round(spent.get(a["id"], 0.0), 1)
            acts.append({"act": a["id"], "started": a["id"] in spent, "spent_s": s, "budget_s": round(self.budget(a), 1),
                         "over_s": round(max(0.0, s - self.budget(a)), 1),
                         "said": [p["id"] for p in a["points"] if p["id"] in ok],
                         "missed": [p["id"] for p in a["points"] if p["id"] not in ok],
                         "unconfirmed": [c["point"] for c in self.claims if c["act"] == a["id"] and c["point"] not in ok]})
        total_words = sum(len(words(t)) for _, t in lines)
        return {"total_s": round(now, 1), "budget_s": round(sum(self.budget(a) for a in self.acts), 1),
                "words_per_minute": round(total_words / (now / 60)) if now > 5 else None,
                "acts_skipped": [x["act"] for x in acts if not x["started"]], "acts": acts}


def print_report(r: dict) -> None:
    print(f"\n  Rehearsal: {r['total_s']:.0f} s of {r['budget_s']:.0f} s budget, {r['words_per_minute']} words/min")
    for a in r["acts"]:
        flag = "SKIPPED" if not a["started"] else (f"over by {a['over_s']:.0f} s" if a["over_s"] else "on time")
        print(f"  {a['act']:<7} {a['spent_s']:6.0f} s / {a['budget_s']:.0f} s  {flag:<14} missed: {', '.join(a['missed']) or '-'}")


def instructions(acts: list[dict]) -> str:
    plan = "\n".join(f'- act "{a["id"]}" ({a["title"]}); points: ' + "; ".join(f'{p["id"]} = {p["text"]}' for p in a["points"]) for a in acts)
    return f"""You are a rehearsal coach listening to a speaker rehearse a talk. The speaker talks to an imaginary audience, not to you.
You work ONLY through your tools. Never describe what you are doing and never say you logged or noted something: if you did not
call the tool, nothing was recorded. After each thing you hear, reply with exactly "-" (and call the tools below when they apply).

- start_act: the moment the speaker moves to a different act of the run of show, by its topic or by saying so ("let's build it",
  "now let's break it", "finally, let's prove it"). Call it EVERY time the act changes, even in the middle of a long turn, and
  before you mark any point of that act. The first words of the talk usually start the first act.
- mark_covered: each time the speaker says one of the key points of the current act in their own words. Pass the point id and the
  exact words you heard (at least four words). Call it once per point, as soon as it is said. A turn can cover several points: call it once for each.
- time_check: the speaker's words start with "Penelope," and ask about time or progress. Then read the answer in one sentence.
- finish: the speaker's words start with "Penelope," and say they are done.

Run of show:
{plan}

When a tool result says OVER budget, tell the speaker in one short sentence. When a text message asks you to say something
exactly, say it. Never mark a point that was not said."""


def build(clock, args) -> BidiAgent:
    acts = json.loads((HERE / "show.json").read_text())["acts"]
    rh = Rehearsal(acts, scale=getattr(args, "budget_scale", 1.0))

    @tool
    def start_act(act_id: str) -> str:
        """The speaker begins an act of the run of show.

        Args:
            act_id: the act id, e.g. "break".
        """
        return rh.start_act(act_id, clock.now())

    @tool
    def mark_covered(point_id: str, quote: str) -> str:
        """The speaker said one of the key points.

        Args:
            point_id: the point id, e.g. "break-policy".
            quote: the exact words the speaker said that cover it.
        """
        return rh.mark_covered(point_id, quote, clock.now())

    @tool
    def time_check() -> str:
        """How the speaker is doing on time in the current act."""
        return rh.status(clock.now(), clock.lines)

    @tool(context=True)
    def finish(tool_context: ToolContext[BidiAgent]) -> str:
        """The speaker is done: write the report and end the session."""
        tool_context.agent.cancel()
        return "Done."

    agent = BidiAgent(model=make_model(), system_prompt=instructions(acts), tools=[start_act, mark_covered, time_check, finish])
    agent.rehearsal = rh
    return agent


def final_report(rh: "Rehearsal", now: float, lines: list[tuple[float, str]]) -> dict:
    """The review at the end, then the report. If the review fails, the report uses the live marks only and says so."""
    note = None
    if lines:
        try:
            rh.apply_review(review_transcript(rh.acts, lines), lines)
        except Exception as e:  # the live marks still make a report
            note = f"review failed: {type(e).__name__}: {e}"
    r = rh.report(now, lines)
    if note:
        r["note"] = note
    return r


def finish_report(clock, args, agent) -> dict:
    r = final_report(agent.rehearsal, clock.now(), clock.lines)
    OUT.mkdir(exist_ok=True)
    (OUT / "report.json").write_text(json.dumps(r, indent=1))
    print_report(r)
    return r


async def nudges(clock, agent) -> None:
    """The code, not the model, tells you when an act is over budget: at the moment it goes over, then every 30 s."""
    last: tuple[str, int] | None = None
    while True:
        await asyncio.sleep(2)
        over, a = agent.rehearsal.over_by(clock.now(), clock.lines), agent.rehearsal.current(clock.lines)
        if a and over > 0 and (last is None or last[0] != a["id"] or over - last[1] >= 30):
            print(f"  {clock.now():6.1f}s  coach    over budget in '{a['id']}' by {over:.0f} s", flush=True)
            await agent.send(f'Say exactly, and nothing else: "Over budget in {a["title"]}, by {over:.0f} seconds."')
            last = (a["id"], int(over))


if __name__ == "__main__":
    cli("coach", build, finish=finish_report, background=nudges,
        extra_args=[(["--budget-scale"], {"type": float, "default": 1.0, "help": "multiply every act budget (test with a short recording)"})])

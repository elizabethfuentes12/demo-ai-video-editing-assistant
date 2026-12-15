"""What the three small agents share: the audio clock, the input streams, the spoken output, the CLI.

Each agent (demo_control.py, qa_assistant.py, rehearsal_coach.py) is its own BidiAgent with its own tools. This file holds
only the plumbing.
"""

import argparse
import asyncio
import logging
import pathlib
import subprocess

from strands.bidi import BidiAgent
from strands.bidi.models import OpenAIRealtimeModel
from strands.bidi.types import (AudioDelta, BidiAudioDeltaEvent, BidiBargeInEvent, BidiResponseStartEvent, BidiToolUseBlocksEvent,
                               BidiTranscriptBlockEvent, BidiTranscriptDeltaEvent)

logging.getLogger("asyncio").setLevel(logging.CRITICAL)  # hide a harmless aclose() message the OpenAI HTTP client logs when a stream closes

MODEL = "gpt-realtime-2.1"
RATE = 24000  # OpenAI Realtime takes mono 16-bit PCM at 24 kHz
HERE = pathlib.Path(__file__).parent
OUT = HERE / "out"


class Clock:
    """The talk's clock is the audio the agent has heard, not wall time: the connection opens seconds after the start."""

    def __init__(self):
        self.samples = 0
        self.lines: list[tuple[float, str]] = []  # (clock, what the speaker said), from the live transcript
        self.tools: list[str] = []  # every tool the model called, in order
        self.said: list[str] = []  # everything the agent said (transcript of its speech)

    def now(self) -> float:
        return round(self.samples / RATE, 2)

    def heard(self, last: float = 90.0) -> str:
        return " ".join(t for at, t in self.lines if at >= self.now() - last)


class Heard:
    """Wraps an input stream: counts the audio the agent has heard. Forwards start/stop (AudioIO opens the mic there)."""

    def __init__(self, inner, clock: Clock):
        self.inner, self.clock = inner, clock

    async def start(self, agent: BidiAgent) -> None:
        if hasattr(self.inner, "start"):
            await self.inner.start(agent)

    async def stop(self) -> None:
        if hasattr(self.inner, "stop"):
            await self.inner.stop()

    async def __call__(self):
        item = await self.inner()
        delta = item.get("audio_delta", item) if isinstance(item, dict) else item
        source = delta.get("source") if isinstance(delta, dict) else getattr(delta, "source", None)
        data = source.get("bytes") if isinstance(source, dict) else None
        if data:
            self.clock.samples += len(data) // 2
        return item


class PCMInput:
    """Input stream: plays PCM into the agent at real speed (100 ms per chunk), then silence."""

    def __init__(self, pcm: bytes, tail_s: int = 6):
        self.pcm = pcm + b"\x00\x00" * RATE * tail_s
        self.chunk, self.pos = RATE // 10 * 2, 0
        self.seconds = len(self.pcm) / 2 / RATE

    @classmethod
    def from_file(cls, path: pathlib.Path, **kw) -> "PCMInput":
        pcm = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(RATE),
                              "-f", "s16le", "-"], capture_output=True, check=True).stdout
        return cls(pcm, **kw)

    async def __call__(self):
        await asyncio.sleep(0.1)
        if self.pos >= len(self.pcm):
            await asyncio.sleep(3600)
        piece, self.pos = self.pcm[self.pos:self.pos + self.chunk], self.pos + self.chunk
        return AudioDelta(format="pcm", source={"bytes": piece})


def speak(text: str, cache: pathlib.Path | None = None) -> bytes:
    """Text as 24 kHz PCM speech (OpenAI TTS). With `cache`, the clip is kept on disk."""
    import hashlib
    from openai import OpenAI
    f = cache / (hashlib.sha1(text.encode()).hexdigest()[:12] + ".pcm") if cache else None
    if f and f.exists():
        return f.read_bytes()
    pcm = OpenAI().audio.speech.create(model="gpt-4o-mini-tts", voice="alloy", input=text, response_format="pcm").read()
    if f:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(pcm)
    return pcm


# Words the live transcript must spell right. Without it, "repo" came out as "rappel" and "ripple" (Eli's Mac, 2026-11-24).
VOCABULARY = ("Penelope, repo, repository, fallback edit, evals, Strands Agents, Strands Evals, harness, builder, toolbox, "
              "GoalLoop, create_harness, BidiAgent, Mem0, HyperFrames, QuickTime, Chrome")


def make_model() -> OpenAIRealtimeModel:
    # Speech out (the default) with its transcript. The transcription prompt and language go into the session's
    # audio.input.transcription (merged into the defaults).
    return OpenAIRealtimeModel(model_id=MODEL, transcription_model_id="gpt-transcribe", params={
        "audio": {"input": {"transcription": {"prompt": VOCABULARY, "language": "en"}}},
    })


class SkipDash:
    """Speaker output that stays quiet on "-" replies. The model answers every turn, and "-" (nothing to say) still
    makes about a second of sound, so the audio of a reply waits until its transcript has a real word."""

    def __init__(self, speaker):
        self.speaker, self.held, self.text = speaker, [], ""

    async def start(self, agent: BidiAgent) -> None:
        await self.speaker.start(agent)

    async def stop(self) -> None:
        await self.speaker.stop()

    async def __call__(self, event) -> None:
        if isinstance(event, BidiResponseStartEvent):
            self.held, self.text = [], ""  # a "-" reply ends here: its held audio is dropped
        elif isinstance(event, BidiTranscriptDeltaEvent) and event.role == "assistant":
            self.text += event.delta
        elif isinstance(event, BidiAudioDeltaEvent):
            self.held.append(event)
        elif isinstance(event, BidiBargeInEvent):
            await self.speaker(event)
        if self.text.strip(" -.\n"):
            for e in self.held:
                await self.speaker(e)
            self.held = []


def printer(clock: Clock, name: str, quiet: bool = False):
    """Output stream: what the speaker says, the transcript of what the agent says, the tools it calls."""
    async def show(event) -> None:
        if isinstance(event, BidiTranscriptBlockEvent) and event["transcript"].strip():
            text = event["transcript"].strip()
            if event.role == "user":
                clock.lines.append((clock.now(), text))
                if not quiet:
                    print(f"  {clock.now():6.1f}s  you      {text}", flush=True)
            else:
                clock.said.append(text)
                print(f"  {clock.now():6.1f}s  {name:<8} {text}", flush=True)
        elif isinstance(event, BidiToolUseBlocksEvent):
            clock.tools.extend(u["name"] for u in event.tool_uses)
            if not quiet:
                print(f"  {clock.now():6.1f}s  tool     {', '.join(u['name'] for u in event.tool_uses)}", flush=True)
    return show


async def run_agent(agent: BidiAgent, clock: Clock, name: str, source, seconds: float | None = None, quiet: bool = False,
                    speaker=None) -> None:
    """Run until the agent ends itself, or `seconds` after the input ends (replay, evals). `speaker` plays its voice."""
    outputs = [printer(clock, name, quiet)] + ([SkipDash(speaker)] if speaker else [])
    run = agent.run(inputs=[Heard(source, clock)], outputs=outputs)
    try:
        await asyncio.wait_for(run, timeout=seconds) if seconds else await run
    except (asyncio.TimeoutError, asyncio.CancelledError):
        pass


def cli(name: str, build, finish=None, background=None, extra_args=None) -> None:
    """The same command line for the three agents:  --live | --replay <audio/video file> | --say "text".
    build(clock, args) -> BidiAgent.  finish(clock, args, agent) runs when the session ends (reports).
    background(clock, agent) is a coroutine that runs next to the agent (code-driven nudges)."""
    p = argparse.ArgumentParser(prog=name)
    p.add_argument("--live", action="store_true", help="your microphone")
    p.add_argument("--replay", type=pathlib.Path, help="play a recorded file into the agent at real speed")
    p.add_argument("--say", help="speak this text with TTS and play it into the agent (quick test, no microphone)")
    for a in (extra_args or []):
        p.add_argument(*a[0], **a[1])
    args = p.parse_args()
    if not (args.live or args.replay or args.say):
        p.error("pass --live, --replay <file> or --say \"text\"")
    OUT.mkdir(exist_ok=True)
    clock = Clock()
    agent = build(clock, args)

    async def main() -> None:
        task = asyncio.create_task(background(clock, agent)) if background else None
        try:
            await session()
        finally:
            if task:
                task.cancel()

    async def session() -> None:
        from strands.bidi.io import AudioIO
        audio = AudioIO(audio_processor=True)  # one object: mic in, speakers out, echo cancellation
        if args.live:
            print("  Listening. Ctrl+C to stop.", flush=True)
            await run_agent(agent, clock, name, audio.input(), speaker=audio.output())
        else:
            src = PCMInput.from_file(args.replay) if args.replay else PCMInput(b"\x00\x00" * RATE + speak(args.say) + b"")
            await run_agent(agent, clock, name, src, seconds=src.seconds + 10, speaker=audio.output())

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    if finish:
        finish(clock, args, agent)

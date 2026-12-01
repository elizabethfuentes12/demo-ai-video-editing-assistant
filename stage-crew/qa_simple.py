import asyncio
from pathlib import Path

from strands import tool
from strands.bidi import BidiAgent
from strands.bidi.io import AudioIO
from strands.bidi.models import OpenAIRealtimeModel

ROOT = Path(__file__).resolve().parent.parent
DOCS = {str(f.relative_to(ROOT)): f for f in [*ROOT.glob("README.md"), *ROOT.glob("*/README.md"), *ROOT.glob("*/AGENTS.md")]}


@tool
def list_docs() -> str:
    """List the repository's documentation files with their titles."""
    return "\n".join(f"{name}: {f.read_text().splitlines()[0]}" for name, f in DOCS.items())


@tool
def read_doc(path: str) -> str:
    """Read one documentation file.

    Args:
        path: a file name from list_docs, for example "harness-two-ways/README.md".
    """
    return DOCS[path].read_text()


async def main() -> None:
    agent = BidiAgent(
        model=OpenAIRealtimeModel(model_id="gpt-realtime-2.1", transcription_model_id="gpt-transcribe"),
        tools=[list_docs, read_doc],
        system_prompt=(
            "You answer questions about the projects in this repository, in the user's language. "
            "Find the right file with list_docs, read it with read_doc, and answer in two or three short sentences "
            "using only what you read. Say which file the answer came from."
        ),
    )
    audio = AudioIO(audio_processor=True)
    await agent.run(inputs=[audio.input()], outputs=[audio.output()])


asyncio.run(main())

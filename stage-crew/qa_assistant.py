"""Q&A assistant: a question from the audience, and a short sourced answer out loud.

A small BidiAgent with ONE tool, `lookup(question)`, that searches the public READMEs and AGENTS.md files of this repository.
It answers in one or two spoken sentences and names the file. If nothing in those files answers it, it says so instead of
guessing. It never speaks: you read it and answer in your own words.

    python qa_assistant.py --live
    python qa_assistant.py --say "How does the toolbox know which parts of the video to cut?"
"""

import hashlib
import json
import pathlib
import re

from strands import tool
from strands.bidi import BidiAgent

from common import HERE, cli, make_model

ROOT = HERE.parent
SOURCES = ["README.md", "*/README.md", "*/AGENTS.md"]  # the public files of this repository


def load_chunks(root: pathlib.Path = ROOT, patterns: list[str] = SOURCES, max_chars: int = 900) -> list[dict]:
    """Markdown split at headings, long sections split at blank lines. Each chunk keeps its file and heading."""
    chunks = []
    for pat in patterns:
        for f in sorted(root.glob(pat)):
            if any(p in {".venv", "node_modules", "vendor"} for p in f.parts):
                continue
            heading, buf = f.name, []

            def flush():
                text = "\n".join(buf).strip()
                for i in range(0, len(text), max_chars):
                    if text[i:i + max_chars].strip():
                        chunks.append({"source": str(f.relative_to(root)), "heading": heading, "text": text[i:i + max_chars]})
            for line in f.read_text(errors="ignore").splitlines():
                if line.startswith("#"):
                    flush()
                    heading, buf = line.lstrip("# ").strip(), []
                else:
                    buf.append(line)
            flush()
    return chunks


class Knowledge:
    """Semantic search: OpenAI embeddings of every chunk (cached in out/), cosine similarity to the question."""

    EMBED = "text-embedding-3-small"

    def __init__(self, chunks: list[dict], cache: pathlib.Path = HERE / "out" / "embeddings.json"):
        self.chunks = chunks
        texts = [f'{c["source"]} > {c["heading"]}\n{c["text"]}' for c in chunks]
        store = json.loads(cache.read_text()) if cache.exists() else {}
        missing = [t for t in texts if hashlib.sha1(t.encode()).hexdigest() not in store]
        for i in range(0, len(missing), 100):
            from openai import OpenAI
            batch = missing[i:i + 100]
            for t, e in zip(batch, OpenAI().embeddings.create(model=self.EMBED, input=batch).data):
                store[hashlib.sha1(t.encode()).hexdigest()] = e.embedding
        if missing:
            cache.parent.mkdir(exist_ok=True)
            cache.write_text(json.dumps(store))
        self.vecs = [store[hashlib.sha1(t.encode()).hexdigest()] for t in texts]

    def search(self, query: str, k: int = 3, min_score: float = 0.30) -> list[dict]:
        # 0.30 is measured: off-topic questions top out at 0.25, on-topic ones start at 0.33
        from openai import OpenAI
        q = OpenAI().embeddings.create(model=self.EMBED, input=[query]).data[0].embedding
        scored = sorted(((sum(a * b for a, b in zip(q, v)), i) for i, v in enumerate(self.vecs)), reverse=True)  # vectors are unit length
        return [{**self.chunks[i], "score": round(s, 3)} for s, i in scored[:k] if s >= min_score]


INSTRUCTIONS = """You are an assistant for a speaker who is giving a talk and answering audience questions. You speak only when needed.
After each thing you hear, reply with exactly "-" unless someone ASKS A REAL QUESTION that needs facts (about the demos in this
repository, how they work, what was measured, what they use). Not for the speaker's own rhetorical questions, not for
greetings, not for chatter.

For a real question: call lookup with the question, then answer out loud in at most two short sentences, in plain English, using only what lookup returned, and end with the file it came from ("from the harness-two-ways README"). If lookup returns nothing relevant, reply "No source found for
that: answer from your own knowledge." Never invent numbers, versions or features."""


def build(clock, args) -> BidiAgent:
    kb = Knowledge(load_chunks())

    @tool
    def lookup(question: str) -> str:
        """Search the repository's READMEs and AGENTS.md for facts that answer a question.

        Args:
            question: the audience's question, in the speaker's words.
        """
        hits = kb.search(question)
        if not hits:
            return "Nothing relevant found."
        return "\n\n".join(f"[{h['source']} > {h['heading']}]\n{h['text'][:600]}" for h in hits)

    agent = BidiAgent(model=make_model(), system_prompt=INSTRUCTIONS, tools=[lookup])
    agent.kb = kb
    return agent


if __name__ == "__main__":
    cli("assist", build)

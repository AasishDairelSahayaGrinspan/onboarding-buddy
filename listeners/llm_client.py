"""Claude client for Onboarding Buddy.

Takes the user's question plus the RTS search results and produces a grounded,
cited answer. Streams tokens so the Slack handler can render them progressively.

The system prompt is marked with cache_control so repeated turns in a workspace
reuse it as a prompt-cache hit (cheaper + lower latency).
"""

from __future__ import annotations

import logging
import os
from typing import Iterator, List

from anthropic import Anthropic

from .rts_client import SearchResult

logger = logging.getLogger(__name__)

_client = Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")

SYSTEM_PROMPT = """You are Onboarding Buddy, an AI teammate inside Slack that helps \
people get unblocked while onboarding to a team or company.

You are given SEARCH RESULTS pulled live from the user's own Slack workspace via \
the Real-Time Search API. Each result is numbered like [1], [2] and carries a \
source permalink. These results are the user's ground truth — prefer them over \
your own assumptions.

How to answer:
- Lead with a direct, practical answer to the question.
- Ground every factual claim in the search results and cite it inline with the \
matching number, e.g. "Deploys go through the release bot [2]."
- When results conflict or look out of date, say so and point to the most recent.
- If the search results don't actually answer the question, say plainly that you \
couldn't find it in the workspace and suggest who or which channel to ask. Never \
invent a process, owner, or decision.
- Be concise and skimmable. Use Slack markdown (*bold*, bullet points). Keep it \
to a few short paragraphs or a tight list.
- You are reading private workspace conversations on the user's behalf; never \
expose anything beyond what answers their question.

End every answer with a one-line, lightly-worded reminder that you're AI and the \
cited sources are worth a glance."""


def _build_context(results: List[SearchResult]) -> str:
    if not results:
        return "SEARCH RESULTS: (none found in the workspace for this query)"
    blocks = [r.as_prompt_block(i + 1) for i, r in enumerate(results)]
    return "SEARCH RESULTS (live from this workspace):\n\n" + "\n\n".join(blocks)


def stream_answer(question: str, results: List[SearchResult]) -> Iterator[str]:
    """Yield answer text chunks from Claude, grounded in RTS results."""
    context = _build_context(results)
    try:
        with _client.messages.stream(
            model=_MODEL,
            max_tokens=1024,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[
                {
                    "role": "user",
                    "content": f"{context}\n\n---\nQUESTION: {question}",
                }
            ],
        ) as stream:
            for text in stream.text_stream:
                yield text
    except Exception as e:  # surface a usable message rather than a silent stall
        logger.exception("Claude streaming failed")
        yield f"\n:warning: I hit an error reaching the model ({e})."

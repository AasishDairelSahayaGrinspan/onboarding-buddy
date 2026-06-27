"""Assistant wiring for Onboarding Buddy.

Registers the two handlers that make up the agent's response loop:

  assistant_thread_started  -> greet + offer suggested prompts
  user_message              -> status -> RTS search -> Claude -> streamed answer

The flow deliberately mirrors Slack's recommended agent loop:
  receive input -> set status -> retrieve context -> reason -> stream output.
"""

from __future__ import annotations

import logging
from typing import List, Optional

from slack_bolt import Assistant, BoltContext, Say, SetStatus, SetSuggestedPrompts
from slack_sdk import WebClient

from .llm_client import stream_answer
from .rts_client import SearchResult, search_context

logger = logging.getLogger(__name__)

assistant = Assistant()

SUGGESTED_PROMPTS = [
    {"title": "How do we deploy to prod?", "message": "How do we deploy to production?"},
    {"title": "Who owns this area?", "message": "Who owns billing and how do I reach them?"},
    {"title": "What was recently decided?", "message": "What was recently decided about our roadmap?"},
    {"title": "Where do I find X?", "message": "Where do I find our design system / brand assets?"},
]


@assistant.thread_started
def start_thread(say: Say, set_suggested_prompts: SetSuggestedPrompts, logger: logging.Logger):
    try:
        say(
            "Hi! I'm *Onboarding Buddy* :wave:\n"
            "Ask me how things work here — deploys, owners, decisions, where to find stuff. "
            "I'll search this workspace and answer with linked sources you can verify."
        )
        set_suggested_prompts(prompts=SUGGESTED_PROMPTS, title="Try asking:")
    except Exception as e:
        logger.exception("thread_started failed: %s", e)
        say(f":warning: Something went wrong getting started ({e})")


def _extract_action_token(body: dict, payload: dict) -> Optional[str]:
    """The RTS action_token rides along on the triggering message event.

    Its exact location can vary, so check the known spots defensively.
    """
    for src in (payload, body, body.get("event", {})):
        if isinstance(src, dict) and src.get("action_token"):
            return src["action_token"]
    return None


def _sources_block(results: List[SearchResult]) -> Optional[dict]:
    """A compact context block listing the cited permalinks."""
    if not results:
        return None
    lines = []
    for i, r in enumerate(results[:5], start=1):
        label = f"#{r.channel_name}" if r.channel_name else "source"
        lines.append(f"[{i}] <{r.permalink}|{label} — {r.author_name}>")
    return {
        "type": "context",
        "elements": [{"type": "mrkdwn", "text": "*Sources*\n" + "\n".join(lines)}],
    }


@assistant.user_message
def handle_user_message(
    payload: dict,
    body: dict,
    context: BoltContext,
    client: WebClient,
    say: Say,
    set_status: SetStatus,
    logger: logging.Logger,
    **kwargs,
):
    question = (payload.get("text") or "").strip()
    if not question:
        say("What would you like to know about how things work here?")
        return

    # say_stream is injected by Bolt when streaming is available; fall back to say.
    say_stream = kwargs.get("say_stream")

    try:
        set_status(
            status="Searching the workspace…",
            loading_messages=[
                "Digging through channels you can see…",
                "Finding who said what, and where…",
                "Lining up the receipts…",
            ],
        )

        action_token = _extract_action_token(body, payload)
        results = search_context(
            client,
            query=question,
            action_token=action_token,
            context_channel_id=context.channel_id,
        )

        set_status(status="Reading the results and writing an answer…")

        sources = _sources_block(results)

        if callable(say_stream):
            streamer = say_stream()
            for chunk in stream_answer(question, results):
                streamer.append(markdown_text=chunk)
            streamer.stop(blocks=[sources] if sources else None)
        else:
            # Fallback: accumulate then post once (blocks only attach on a final post).
            answer = "".join(stream_answer(question, results))
            blocks = [
                {"type": "markdown", "text": answer},
            ]
            if sources:
                blocks.append(sources)
            say(text=answer, blocks=blocks)

    except Exception as e:
        logger.exception("user_message failed: %s", e)
        say(
            ":warning: Sorry — I couldn't complete that search. "
            f"This often means I'm missing a scope or the workspace isn't on a plan "
            f"with the Real-Time Search API. ({e})"
        )

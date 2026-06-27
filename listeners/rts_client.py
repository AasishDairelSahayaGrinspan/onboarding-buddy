"""Real-Time Search (RTS) API client.

Thin wrapper around Slack's `assistant.search.context` method. This is the
permission-aware search that powers Onboarding Buddy: it returns only the
messages and files the *asking user* is allowed to see, with permalinks we
can cite.

Privacy note (required by Slack's RTS terms): we never persist any data
returned by this API. Results live only in memory for the duration of one
request, are handed to the LLM as context, and are then discarded.

Docs: https://docs.slack.dev/apis/web-api/real-time-search-api/
Method: https://docs.slack.dev/reference/methods/assistant.search.context
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

logger = logging.getLogger(__name__)

# assistant.search.context caps results at 20 per page.
MAX_LIMIT = 20


@dataclass
class SearchResult:
    """One message hit from RTS, normalized for prompting and citation."""

    author_name: str
    channel_name: str
    channel_id: str
    message_ts: str
    content: str
    permalink: str
    is_author_bot: bool = False
    context_before: List[str] = field(default_factory=list)
    context_after: List[str] = field(default_factory=list)

    def as_prompt_block(self, index: int) -> str:
        """Render this hit as a numbered, citeable context block for the LLM."""
        lines = [f"[{index}] #{self.channel_name} — {self.author_name}"]
        for b in self.context_before:
            lines.append(f"    (prior) {b}")
        lines.append(f"    >>> {self.content}")
        for a in self.context_after:
            lines.append(f"    (after) {a}")
        lines.append(f"    source: {self.permalink}")
        return "\n".join(lines)


def search_context(
    client: WebClient,
    query: str,
    action_token: Optional[str],
    *,
    context_channel_id: Optional[str] = None,
    limit: int = MAX_LIMIT,
) -> List[SearchResult]:
    """Call assistant.search.context and return normalized message hits.

    Args:
        client: a bot-token WebClient.
        query: the user's natural-language question. Phrasing it as a question
            (ends with "?" or starts with what/how/who/where) lets Slack use
            semantic search when AI Search is enabled on the workspace.
        action_token: the short-lived token Slack attaches to the triggering
            message event. REQUIRED for bot-token calls; without it Slack
            returns `invalid_action_token`.
        context_channel_id: optional channel to scope/seed the search around
            (e.g. the channel the assistant pane was opened from).
        limit: max results, capped at 20.
    """
    if not action_token:
        # Bot-token calls require it; fail loud rather than silently empty.
        logger.warning("search_context called without an action_token")

    params = {
        "query": query,
        "action_token": action_token,
        "content_types": ["messages", "files"],
        "channel_types": ["public_channel", "private_channel", "mpim", "im"],
        "include_context_messages": True,
        "include_bots": False,
        "limit": min(limit, MAX_LIMIT),
    }
    if context_channel_id:
        params["context_channel_id"] = context_channel_id

    try:
        resp = client.api_call("assistant.search.context", params=params)
    except SlackApiError as e:
        logger.error("RTS search failed: %s", e.response.get("error"))
        raise

    results_obj = resp.get("results", {}) or {}
    messages = results_obj.get("messages", []) or []

    hits: List[SearchResult] = []
    for m in messages:
        ctx = m.get("context_messages", {}) or {}
        hits.append(
            SearchResult(
                author_name=m.get("author_name") or "someone",
                channel_name=m.get("channel_name") or "unknown",
                channel_id=m.get("channel_id") or "",
                message_ts=m.get("message_ts") or "",
                content=(m.get("content") or "").strip(),
                permalink=m.get("permalink") or "",
                is_author_bot=bool(m.get("is_author_bot")),
                context_before=[
                    (b.get("text") or "").strip()
                    for b in (ctx.get("before") or [])
                    if (b.get("text") or "").strip()
                ],
                context_after=[
                    (a.get("text") or "").strip()
                    for a in (ctx.get("after") or [])
                    if (a.get("text") or "").strip()
                ],
            )
        )

    logger.info("RTS returned %d message hits for query=%r", len(hits), query)
    return hits

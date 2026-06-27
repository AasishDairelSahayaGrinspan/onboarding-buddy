# Onboarding Buddy 🧭

**An AI teammate inside Slack that answers onboarding questions from your real
workspace history — with citations.**

Slack Agent Builder Challenge · Track: **Slack Agent for Good**

Ask things like *"how do we deploy to prod?"*, *"who owns billing?"*, or *"what
was decided about the pricing change?"* Onboarding Buddy securely searches the
channels and files **you already have access to** (via Slack's **Real-Time
Search API**), reasons over the results with **Claude**, and streams back a
clear answer with permalink citations you can verify.

It **never stores your Slack data** — results are retrieved live, used for one
answer, and discarded.

---

## Why this matters (impact)

New hires, interns, and anyone joining a new team spend their first weeks asking
"where do I find X?" and "who owns Y?" — and the answers are already in Slack,
buried in channels they don't yet know exist. That tribal knowledge is unevenly
distributed: confident people ask in public, everyone else stays blocked.

Onboarding Buddy democratizes that knowledge. It turns the entire searchable
history of a workspace into a patient, cited, judgment-free teammate — shortening
ramp time and lowering the social cost of asking. That's a direct lever on
**education and economic opportunity**, the heart of the *Agent for Good* track.

---

## What it uses (eligible technologies)

| Technology | How it's used |
|---|---|
| **Slack AI capabilities** | The *Agents & AI Apps* Assistant container — suggested prompts, `set_status`, and token-by-token streaming via `say_stream`. |
| **Real-Time Search API** | `assistant.search.context` — permission-aware retrieval of messages + files the asking user can see, with permalinks and surrounding context. |
| **Claude (Anthropic)** | Grounds the answer in the search results, cites sources inline, and refuses to invent processes/owners. Streamed, with a prompt-cached system prompt. |

> Uses **all three** of the challenge's featured surfaces (AI capabilities + RTS),
> which also targets *Best Technological Implementation*.

---

## Architecture

```
            ┌──────────────────────────── Slack workspace ────────────────────────────┐
            │                                                                          │
  user ───► │  Assistant pane  ──(message.im + action_token)──►  Onboarding Buddy bot  │
            │        ▲                                                   │             │
            │        │                                                   ▼             │
            │        │                                   assistant.search.context      │
            │        │  set_status / say_stream            (Real-Time Search API)      │
            │        │                                                   │             │
            └────────┼───────────────────────────────────────────────────┼─────────────┘
                     │                                                   ▼
                     │                                   permission-aware messages+files
                     │                                   (+ permalinks, context_messages)
                     │                                                   │
                     │                                                   ▼
                     └──────────  streamed cited answer  ◄──────  Claude (grounded prompt)
```

**Response loop** (mirrors Slack's recommended agent loop):
`receive question → set status → RTS search → reason with Claude → stream cited answer`.

| File | Role |
|---|---|
| `app.py` | Socket Mode entry point. |
| `listeners/assistant.py` | `thread_started` + `user_message` handlers; orchestrates the loop. |
| `listeners/rts_client.py` | Real-Time Search API wrapper; normalizes hits for prompting + citation. |
| `listeners/llm_client.py` | Claude streaming client with a grounded, cite-or-refuse system prompt. |
| `manifest.json` | App manifest: AI features, scopes, events, Socket Mode. |

---

## Setup

### Prerequisites
- A Slack **developer sandbox** (free, via the Slack Developer Program) on a plan
  with the Real-Time Search API. Semantic search additionally needs Slack AI Search.
- Python 3.11+ and an **Anthropic API key**.

### 1. Create the app from the manifest
Easiest via the [Slack CLI](https://docs.slack.dev/tools/slack-cli/):
```bash
curl -fsSL https://downloads.slack-edge.com/slack-cli/install.sh | bash
slack login
# Or create the app at api.slack.com/apps → "From a manifest" and paste manifest.json
```
On the app's settings page, confirm **Agents & AI Apps** is enabled and
**Socket Mode** is on. Generate an **app-level token** with `connections:write`.

### 2. Install + configure
```bash
cd ~/onboarding-buddy
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.sample .env   # then fill in the tokens
```
Fill `.env`:
- `SLACK_BOT_TOKEN` — `xoxb-…` from OAuth & Permissions
- `SLACK_APP_TOKEN` — `xapp-…` app-level token (Socket Mode)
- `ANTHROPIC_API_KEY` — from console.anthropic.com
- `ANTHROPIC_MODEL` — `claude-sonnet-4-6` (fast/cheap demo) or `claude-opus-4-8` (best reasoning)

### 3. Run
```bash
python app.py
```
Open the workspace → click **Onboarding Buddy** in the top bar → ask a question.

---

## Demo script (~3 min)

Seed a sandbox with a few realistic messages first (e.g. in `#eng-decisions`:
*"We deploy via the release bot on merge to main, after a green CI run."*; in
`#billing`: *"Maria owns billing — ping her in #billing-help."*).

1. **The problem (20s).** "A new hire's first week is death by a thousand
   questions. The answers are in Slack — they just don't know where."
2. **Open the agent (15s).** Click Onboarding Buddy; show the welcome + suggested
   prompts.
3. **Ask "How do we deploy to production?" (40s).** Show the live status
   (*"Searching the workspace…"*), then the answer **streaming in**, then the
   **Sources** block — click a permalink to land on the original message.
4. **Ask "Who owns billing?" (30s).** Show it naming the owner *with a citation*.
5. **Ask something not in the workspace (25s).** Show it honestly saying it
   couldn't find it and suggesting where to ask — *no hallucination*.
6. **Close on impact + privacy (30s).** "Permission-aware: it only sees what the
   user can. Nothing is stored. It turns the whole workspace into a cited,
   judgment-free onboarding teammate."

---

## Privacy & trust

- **Permission-aware:** RTS only returns content the *asking user* can already see.
- **No storage:** per Slack's RTS terms, no retrieved data is persisted or used
  for training — it lives in memory for one answer, then is discarded.
- **Grounded, not guessing:** Claude is instructed to cite sources and to say "I
  couldn't find it" rather than invent an answer.
- **AI-transparent:** every answer ends with a reminder that it's AI-generated and
  the cited sources are worth a look.

## Submission checklist

- [ ] Demo video (~3 min) using the script above
- [ ] This README's architecture diagram
- [ ] Sandbox URL shared with `slackhack@salesforce.com` and `testing@devpost.com`
- [ ] Track: **Slack Agent for Good** — impact section above

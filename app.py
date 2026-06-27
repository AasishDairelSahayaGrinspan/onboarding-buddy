"""Onboarding Buddy — a Slack Agent for Good.

Runs in Socket Mode (no public URL needed), so it works straight out of a
developer sandbox. Start it with `python app.py` after filling in .env.
"""

import logging
import os

from dotenv import load_dotenv
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from slack_sdk import WebClient

from listeners import register_listeners

load_dotenv(override=False)
logging.basicConfig(level=logging.INFO)

app = App(
    token=os.environ["SLACK_BOT_TOKEN"],
    client=WebClient(
        base_url=os.environ.get("SLACK_API_URL", "https://slack.com/api"),
        token=os.environ["SLACK_BOT_TOKEN"],
    ),
)

register_listeners(app)


if __name__ == "__main__":
    handler = SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"])
    logging.getLogger(__name__).info("⚡ Onboarding Buddy is running (Socket Mode)")
    handler.start()

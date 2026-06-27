"""Listener registration for Onboarding Buddy."""

from slack_bolt import App

from .assistant import assistant


def register_listeners(app: App) -> None:
    app.use(assistant)

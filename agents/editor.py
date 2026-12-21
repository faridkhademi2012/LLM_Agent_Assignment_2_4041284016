from __future__ import annotations
from agents.base import create_agent


def create_editor(model_client):
    return create_agent("Editor", model_client)
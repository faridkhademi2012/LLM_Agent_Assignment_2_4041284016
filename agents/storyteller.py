from __future__ import annotations
from agents.base import create_agent


def create_storyteller(model_client):
    return create_agent("Storyteller", model_client)
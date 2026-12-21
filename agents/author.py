from __future__ import annotations
from agents.base import create_agent


def create_author(model_client):
    return create_agent("Author", model_client)
"""Pluggable data sources. Each provider is a small module exposing
`list_raw()`, `to_normalized()`, and `fetch_media()` — see `base.py` for the
exact contract new providers must follow.

Registered providers: see `REGISTRY` at the bottom of this file. Only add a
provider here after checking its license permits redistribution (not just
"use in your own app") — see the root README.md's "Sources considered, and
why most were rejected" section before adding another one.
"""
from . import free_exercise_db
from .base import Provider

REGISTRY: dict[str, Provider] = {
    free_exercise_db.PROVIDER.name: free_exercise_db.PROVIDER,
}

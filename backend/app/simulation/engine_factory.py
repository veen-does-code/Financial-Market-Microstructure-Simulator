"""Pick the engine to run on (owner: M2): M1's real engine when its v2 types are present,
otherwise the SandboxEngine stand-in."""
from __future__ import annotations

from .engine_types import USING_REAL_ENGINE


def make_engine():
    if USING_REAL_ENGINE:
        from app.engine import Engine
        return Engine()
    from .sandbox_engine import SandboxEngine
    return SandboxEngine()

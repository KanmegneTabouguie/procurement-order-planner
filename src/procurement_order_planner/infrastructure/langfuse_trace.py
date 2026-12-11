"""Tracing adapters (TracePort): a no-op by default, Langfuse when enabled (keys in the environment).
The import is guarded so the package works without langfuse installed."""

from __future__ import annotations

from typing import Any


class NoopTrace:
    def event(self, name: str, **attrs: object) -> None:
        return None

    def flush(self) -> None:
        return None


class LangfuseTrace:
    def __init__(self, client: Any, trace_id: str) -> None:
        self._client = client
        self._trace_id = trace_id

    def event(self, name: str, **attrs: object) -> None:
        try:
            self._client.create_event(trace_context={"trace_id": self._trace_id}, name=name, metadata=dict(attrs))
        except Exception:
            return None

    def flush(self) -> None:
        try:
            self._client.flush()
        except Exception:
            return None


def build_tracer(enabled: bool) -> NoopTrace | LangfuseTrace:
    if not enabled:
        return NoopTrace()
    try:
        from langfuse import Langfuse

        client = Langfuse()
        return LangfuseTrace(client, client.create_trace_id())
    except Exception:
        return NoopTrace()

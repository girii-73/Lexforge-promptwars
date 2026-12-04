"""Shared base classes, agent execution context, and trace emission helpers."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from app.knowledge.loader import KnowledgeCorpus
from app.knowledge.retrieval import BM25Retriever
from app.llm.base import LLMProvider, TokenBudgetTracker
from app.models.analysis import AgentTraceEvent

TraceSink = Callable[[AgentTraceEvent], Awaitable[None]]


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp."""
    return datetime.now(tz=UTC).isoformat()


@dataclass
class AgentContext:
    """Shared dependencies scoped to a single orchestrator analysis run."""

    corpus: KnowledgeCorpus
    retriever: BM25Retriever
    provider: LLMProvider
    budget: TokenBudgetTracker
    timeout_seconds: float
    trace_sink: TraceSink | None = None

    async def emit_trace(
        self,
        *,
        step: int,
        agent_name: str,
        status: str,
        duration_ms: float,
        message: str,
    ) -> AgentTraceEvent:
        """Create and optionally stream an agent trace event."""
        event = AgentTraceEvent(
            step=step,
            agent_name=agent_name,
            status=status,  # type: ignore[arg-type]
            duration_ms=round(duration_ms, 2),
            message=message,
            timestamp=utc_now_iso(),
        )
        if self.trace_sink is not None:
            await self.trace_sink(event)
        return event

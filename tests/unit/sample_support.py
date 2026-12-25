"""A sample application without a database, a collector or a model."""

import asyncio
import json
import math
from collections.abc import Mapping, Sequence
from typing import Any

import httpx
from driftwatch_core.settings import Settings
from driftwatch_providers import ModelProvider, StubProvider
from driftwatch_sample_rag.app import create_app
from driftwatch_sample_rag.chunking import Chunk
from driftwatch_sample_rag.config import RetrievalConfig
from driftwatch_sample_rag.pipeline import Pipeline
from driftwatch_sample_rag.store import Passage, StoreUnavailable
from driftwatch_sample_rag.telemetry import EventSender, Tracing
from driftwatch_sdk import Client
from fastapi import FastAPI
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter


class MemoryStore:
    def __init__(self) -> None:
        self.indexes: dict[str, list[tuple[Chunk, tuple[float, ...]]]] = {}
        self.down = False
        self.saves = 0

    def _check(self) -> None:
        if self.down:
            raise StoreUnavailable("OperationalError")

    def has_index(self, version: str) -> bool:
        self._check()
        return version in self.indexes

    def save_index(
        self, config: RetrievalConfig, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]
    ) -> None:
        self._check()
        self.saves += 1
        pairs = zip(chunks, map(tuple, vectors), strict=True)
        self.indexes.setdefault(config.index_version, list(pairs))

    def search(
        self, version: str, vector: Sequence[float], top_k: int, min_similarity: float
    ) -> tuple[Passage, ...]:
        self._check()

        def similarity(other: Sequence[float]) -> float:
            dot = sum(a * b for a, b in zip(vector, other, strict=True))
            return dot / (math.hypot(*vector) * math.hypot(*other))

        found = [
            Passage(c.source_id, c.document_id, c.text, similarity(v))
            for c, v in self.indexes[version]
        ]
        found.sort(key=lambda p: (-p.similarity, p.source_id))
        return tuple(p for p in found[:top_k] if p.similarity >= min_similarity)


class Http:
    """Calls the ASGI app in process. A call returns after the background work has finished."""

    def __init__(self, app: FastAPI) -> None:
        self._app = app

    def get(self, path: str) -> httpx.Response:
        return self._send("GET", path)

    def post(self, path: str, **request: Any) -> httpx.Response:
        return self._send("POST", path, **request)

    def _send(self, method: str, path: str, **request: Any) -> httpx.Response:
        async def send() -> httpx.Response:
            transport = httpx.ASGITransport(app=self._app, raise_app_exceptions=False)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                return await client.request(method, path, **request)

        return asyncio.run(send())


class SampleRig:
    """The application, with everything it sends kept for inspection."""

    def __init__(self, provider: ModelProvider | None = None, **settings: Any) -> None:
        self.settings = Settings(**settings)
        self.provider = provider or StubProvider()
        self.store = MemoryStore()
        self.exporter = InMemorySpanExporter()
        self.tracing = Tracing(self.settings, self.exporter)
        self.events: list[dict[str, Any]] = []
        self.api_status = 202
        client = Client(
            "http://api",
            "t" * 32,
            max_attempts=2,
            transport=httpx.MockTransport(self._receive),
            sleep=lambda _: None,
        )
        self.sender = EventSender(self.settings, client)
        self.pipeline = Pipeline(
            self.settings, self.provider, self.store, self.tracing, self.sender
        )
        self.client = Http(create_app(self.pipeline, self.sender))

    def _receive(self, request: httpx.Request) -> httpx.Response:
        if self.api_status != 202:
            return httpx.Response(self.api_status, json={"errors": [{"code": "queue_unavailable"}]})
        lines = request.content.decode("utf-8").split("\n")
        self.events += [json.loads(line) for line in lines]
        results = [{"index": i, "state": "queued"} for i in range(len(lines))]
        return httpx.Response(202, json={"accepted": len(lines), "rejected": 0, "results": results})

    def ask(self, question: str, headers: Mapping[str, str] | None = None) -> httpx.Response:
        return self.client.post("/v1/ask", json={"question": question}, headers=dict(headers or {}))

    def spans(self) -> dict[str, ReadableSpan]:
        self.tracing.flush()
        return {span.name: span for span in self.exporter.get_finished_spans()}

    def event(self, event_type: str) -> dict[str, Any]:
        found = [e for e in self.events if e["event_type"] == event_type]
        assert len(found) == 1
        return found[0]

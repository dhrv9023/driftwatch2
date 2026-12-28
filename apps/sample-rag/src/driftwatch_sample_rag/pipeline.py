"""One question, from text to answer (roadmap Phase 3 B and C).

Spans: request > retrieval > embeddings, then prompt construction, chat and response completion.
Events: one for the request, one for the retrieval and one for the model call, all with the same
request and trace ids.
"""

import threading
import time
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Final

import structlog
from driftwatch_core.settings import Settings
from driftwatch_providers import ModelIdentity, ModelProvider, ProviderError
from opentelemetry.trace import SpanKind

from driftwatch_sample_rag import mapping, prompt
from driftwatch_sample_rag.chunking import split_document
from driftwatch_sample_rag.config import RetrievalConfig
from driftwatch_sample_rag.corpus import load_documents
from driftwatch_sample_rag.store import Passage, Store, StoreUnavailable
from driftwatch_sample_rag.telemetry import EventSender, Step, Tracing, error_kind

log = structlog.get_logger("driftwatch.sample")

ROUTE: Final = "/v1/ask"
NOT_FOUND: Final = "The documents do not contain an answer to this question."
_EMBED_BATCH: Final = 16
_IDENTITY_TTL_S: Final = 60.0

# HTTP status and hint per failure (docs/phase-3/sample-rag.md). Not registry codes (D23).
_STATUS: Final = {
    "timeout": 504,
    "unavailable": 503,
    "model_not_installed": 503,
    "invalid_request": 502,
    "internal": 502,
    "other": 502,
}


@dataclass(frozen=True, slots=True)
class Outcome:
    status: int
    body: dict[str, object]
    # Makes the events. It runs after the answer has been sent.
    events: Callable[[], list[str]]
    request_id: str


@dataclass(slots=True)
class _Run:
    """What one request collects for its events, whether it succeeds or not."""

    question: str
    request_id: str
    retrieval: Step | None = None
    chat: Step | None = None
    passages: tuple[Passage, ...] = ()
    answer: str | None = None
    citations: tuple[str, ...] = field(default_factory=tuple)


class Pipeline:
    def __init__(
        self,
        settings: Settings,
        provider: ModelProvider,
        store: Store,
        tracing: Tracing,
        sender: EventSender,
        *,
        clock: Callable[[], float] = time.monotonic,
        template: prompt.Template = prompt.DEFAULT,
    ) -> None:
        self._template = template
        self._settings = settings
        self._provider = provider
        self._store = store
        self._tracing = tracing
        self._sender = sender
        self._clock = clock
        self._identities: dict[str, tuple[float, ModelIdentity]] = {}
        self._indexed: set[str] = set()
        self._index_lock = threading.Lock()

    # ----- index

    def identity(self, model: str) -> ModelIdentity:
        """Cached for a minute: a tag can be moved to other weights while the service runs."""
        known = self._identities.get(model)
        if known is None or self._clock() - known[0] > _IDENTITY_TTL_S:
            known = (self._clock(), self._provider.identity(model))
            self._identities[model] = known
        return known[1]

    def ensure_index(self) -> RetrievalConfig:
        """The index for the current settings, built when it does not exist yet."""
        config = RetrievalConfig.from_settings(
            self._settings, self.identity(self._provider.embedding_model)
        )
        version = config.index_version
        if version in self._indexed:
            return config
        with self._index_lock:  # Two first questions must not both build it.
            if version not in self._indexed:
                if not self._store.has_index(version):
                    self._build_index(config)
                self._indexed.add(version)
        return config

    def _build_index(self, config: RetrievalConfig) -> None:
        chunks = [
            chunk
            for document in load_documents()
            for chunk in split_document(
                document, config.chunk_max_chars, config.chunk_overlap_chars
            )
        ]
        vectors: list[tuple[float, ...]] = []
        for start in range(0, len(chunks), _EMBED_BATCH):
            texts = [chunk.text for chunk in chunks[start : start + _EMBED_BATCH]]
            vectors += self._provider.embed(texts, "document").vectors
        if len({len(vector) for vector in vectors}) != 1:
            raise ProviderError("other", config.embedding.model, "vectors differ in length")
        self._store.save_index(config, chunks, vectors)
        log.info("index_built", index_version=config.index_version, chunks=len(chunks))

    def check(self) -> dict[str, str]:
        """The state of each dependency, for readiness. Names and kinds only."""
        parts: dict[str, str] = {}
        try:
            chat = self._provider.chat_model
            self.identity(chat)
            parts["model"] = "ok"
        except ProviderError as error:
            parts["model"] = error.kind
        if self._index_lock.locked():  # Do not make every readiness check wait for the build.
            return parts | {"index": "building"}
        try:
            self.ensure_index()
            parts["index"] = "ok"
        except (ProviderError, StoreUnavailable) as error:
            parts["index"] = error_kind(error)
        return parts

    # ----- one question

    def ask(self, question: str, headers: Mapping[str, str] | None = None) -> Outcome:
        run = _Run(question, f"req-{uuid.uuid4().hex}")
        parent = headers if headers and "traceparent" in headers else None
        status = 200
        body: dict[str, object] = {}
        with self._tracing.step(f"POST {ROUTE}", kind=SpanKind.SERVER, parent=parent) as request:
            request.set(mapping.REQUEST_ID, run.request_id)
            request.set(mapping.HTTP_METHOD, "POST")
            request.set(mapping.HTTP_ROUTE, ROUTE)
            ids: dict[str, object] = {"request_id": run.request_id, "trace_id": request.trace_id}
            try:
                body = self._answer(run, request) | ids
            except Exception as error:
                kind = error_kind(error)
                request.fail(kind)
                status = _STATUS[kind] if isinstance(error, ProviderError) else 503
                if not isinstance(error, (ProviderError, StoreUnavailable)):
                    status = 500
                body = {"error": _public_code(error), "message": _message(error)} | ids
                log.warning(
                    "question_failed",
                    request_id=run.request_id,
                    trace_id=request.trace_id,
                    reason_code=kind,
                    error_type=type(error).__name__,
                )
            request.set(mapping.HTTP_STATUS, status)
        return Outcome(status, body, lambda: self._events(run, request), run.request_id)

    def _answer(self, run: _Run, request: Step) -> dict[str, object]:
        config = self._retrieve(run)
        request.set(mapping.RETRIEVAL_CONFIG, config.version)
        request.set(mapping.PROMPT_NAME, self._template.prompt_id)
        request.set(mapping.PROMPT_VERSION, self._template.version)
        model: ModelIdentity | None = None
        if run.passages:
            with self._tracing.step("prompt_construction") as step:
                step.set(mapping.REQUEST_ID, run.request_id)
                step.set(mapping.PROMPT_NAME, self._template.prompt_id)
                step.set(mapping.PROMPT_VERSION, self._template.version)
                text = prompt.build_prompt(run.question, run.passages)
            model, answer, cited = self._generate(run, text)
        else:
            answer, cited = NOT_FOUND, ()
        with self._tracing.step("response_completion") as step:
            step.set(mapping.REQUEST_ID, run.request_id)
            known = {p.source_id: p for p in run.passages}
            run.answer = answer
            run.citations = tuple(source_id for source_id in cited if source_id in known)
            step.set(mapping.UNKNOWN_CITATIONS, len(cited) - len(run.citations))
            return {
                "answer": answer,
                "citations": [
                    {"source_id": source_id, "document_id": known[source_id].document_id}
                    for source_id in run.citations
                ],
                "retrieved": [
                    {"source_id": p.source_id, "similarity": round(p.similarity, 4)}
                    for p in run.passages
                ],
                "model": _identity_body(model),
                "prompt_version": self._template.version,
                "retrieval_config_version": config.version,
            }

    def _retrieve(self, run: _Run) -> RetrievalConfig:
        with self._tracing.step("retrieval") as step:
            run.retrieval = step
            step.set(mapping.REQUEST_ID, run.request_id)
            step.set(mapping.OPERATION, "retrieval")
            step.set(mapping.TOP_K, self._settings.retrieval_top_k)
            step.set(mapping.PROVIDER, self._provider.name)
            step.set(mapping.REQUEST_MODEL, self._provider.embedding_model)
            config = self.ensure_index()
            step.set(mapping.MODEL_DIGEST, config.embedding.digest)
            step.set(mapping.RETRIEVAL_CONFIG, config.version)
            with self._tracing.step(
                f"embeddings {self._provider.embedding_model}", kind=SpanKind.CLIENT
            ) as inner:
                inner.set(mapping.REQUEST_ID, run.request_id)
                inner.set(mapping.OPERATION, "embeddings")
                inner.set(mapping.PROVIDER, self._provider.name)
                inner.set(mapping.REQUEST_MODEL, self._provider.embedding_model)
                inner.set(mapping.MODEL_DIGEST, config.embedding.digest)
                result = self._provider.embed([run.question], "query")
                inner.set(mapping.INPUT_TOKENS, result.usage.input_tokens)
                inner.set(mapping.DIMENSIONS, len(result.vectors[0]))
            step.set(mapping.INPUT_TOKENS, result.usage.input_tokens)
            run.passages = self._store.search(
                config.index_version, result.vectors[0], config.top_k, config.min_similarity
            )
            step.set(mapping.PASSAGES, len(run.passages))
            if run.passages:
                step.set(mapping.BEST_SIMILARITY, round(run.passages[0].similarity, 6))
        return config

    def _generate(self, run: _Run, text: str) -> tuple[ModelIdentity, str, tuple[str, ...]]:
        name = self._provider.chat_model
        with self._tracing.step(f"chat {name}", kind=SpanKind.CLIENT) as step:
            run.chat = step
            step.set(mapping.REQUEST_ID, run.request_id)
            step.set(mapping.OPERATION, "chat")
            step.set(mapping.PROVIDER, self._provider.name)
            step.set(mapping.REQUEST_MODEL, name)
            step.set(mapping.MAX_TOKENS, self._settings.model_max_output_tokens)
            step.set(mapping.OUTPUT_TYPE, "json")
            step.set(mapping.PROMPT_NAME, self._template.prompt_id)
            step.set(mapping.PROMPT_VERSION, self._template.version)
            model = self.identity(name)
            step.set(mapping.MODEL_DIGEST, model.digest)
            result = self._provider.chat(
                self._template.system, text, prompt.answer_schema(run.passages)
            )
            step.set(mapping.INPUT_TOKENS, result.usage.input_tokens)
            step.set(mapping.OUTPUT_TOKENS, result.usage.output_tokens)
            if result.finish_reason:
                step.set(mapping.FINISH_REASONS, [result.finish_reason])
            malformed = False
            answer = ""
            cited: tuple[str, ...] = ()
            try:
                answer, cited = prompt.parse_answer(result.text)
            except prompt.MalformedAnswer:
                malformed = True
            if malformed:  # Raised out here so that no part of the text is chained to it.
                raise ProviderError("other", name, "the answer does not have the required form")
            return model, answer, cited

    # ----- events

    def _events(self, run: _Run, request: Step) -> list[str]:
        passages = [{"source_id": p.source_id, "text": p.text} for p in run.passages]
        retrieved = [p.source_id for p in run.passages]
        events = [
            self._sender.event(
                request,
                event_type="request",
                operation="rag.ask",
                request_id=run.request_id,
                citations=run.citations,
                content={
                    "input_text": run.question,
                    "output_text": run.answer,
                    "retrieved_passages": passages,
                },
            )
        ]
        # The content is in the request event only; it is not stored three times.
        if run.retrieval is not None:
            events.append(
                self._sender.event(
                    run.retrieval,
                    event_type="retrieval",
                    operation="rag.retrieve",
                    request_id=run.request_id,
                    citations=retrieved,
                )
            )
        if run.chat is not None:
            events.append(
                self._sender.event(
                    run.chat,
                    event_type="model_invocation",
                    operation="rag.generate",
                    request_id=run.request_id,
                )
            )
        return events


def _identity_body(model: ModelIdentity | None) -> dict[str, str | None] | None:
    if model is None:
        return None
    return {"provider": model.provider, "model": model.model, "digest": model.digest}


def _public_code(error: Exception) -> str:
    if isinstance(error, ProviderError):
        return f"model_{error.kind}" if error.kind != "model_not_installed" else error.kind
    return "store_unavailable" if isinstance(error, StoreUnavailable) else "internal"


def _message(error: Exception) -> str:
    """Safe text: a ProviderError holds a model name and a fixed reason; others are not shown."""
    if isinstance(error, ProviderError):
        return f"{error.model}: {error.reason}"
    if isinstance(error, StoreUnavailable):
        return "the document store does not answer"
    return "internal error"

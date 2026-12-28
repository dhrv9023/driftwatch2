"""Chunks and vectors in PostgreSQL with pgvector (gate P3-7, ADR-0019 D9, D10).

The tables are in their own schema, ``sample_rag``, and are made by migration 0002. The search is
an exact scan by cosine distance: with about a hundred chunks an approximate index would only add
error. A vector is passed as text and cast, which needs no extra package.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final, Protocol

import psycopg
from driftwatch_core.database_role import is_powerful
from driftwatch_core.settings import Settings, require_secrets
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

from driftwatch_sample_rag.chunking import Chunk
from driftwatch_sample_rag.config import RetrievalConfig

# Any constant will do; it keeps two processes from building the same index at once.
_LOCK: Final = 7_203_001


class StoreUnavailable(Exception):
    """PostgreSQL did not answer or refused. The message never holds a value."""


@dataclass(frozen=True, slots=True)
class Passage:
    source_id: str
    document_id: str
    text: str
    similarity: float


class Store(Protocol):
    def has_index(self, version: str) -> bool: ...

    def save_index(
        self, config: RetrievalConfig, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]
    ) -> None: ...

    def search(
        self, version: str, vector: Sequence[float], top_k: int, min_similarity: float
    ) -> tuple[Passage, ...]: ...


def make_engine(settings: Settings) -> Engine:
    require_secrets(settings, "database_password")
    assert settings.database_password is not None  # noqa: S101 - narrowed for the type checker
    url = URL.create(
        "postgresql+psycopg",
        username=settings.database_user,
        password=settings.database_password.get_secret_value(),
        host=settings.database_host,
        port=settings.database_port,
        database=settings.database_name,
    )
    engine = create_engine(
        url,
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": 2,
            "options": "-c timezone=UTC -c statement_timeout=10000",
        },
    )

    @event.listens_for(engine, "connect")
    def _refuse(connection: Any, _record: Any) -> None:
        """As in driftwatch_ingest.connections, which this application does not depend on."""
        try:
            powerful = is_powerful(connection)
        finally:
            connection.rollback()
        if powerful:
            raise psycopg.OperationalError("the role of the application has too much power")

    return engine


class PgStore:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def has_index(self, version: str) -> bool:
        query = text("SELECT 1 FROM sample_rag.indexes WHERE index_version = :version")
        try:
            with self._engine.connect() as connection:
                return connection.execute(query, {"version": version}).first() is not None
        except SQLAlchemyError as error:
            raise StoreUnavailable(type(error).__name__) from None

    def save_index(
        self, config: RetrievalConfig, chunks: Sequence[Chunk], vectors: Sequence[Sequence[float]]
    ) -> None:
        """All or nothing: a reader never sees half an index. Saving it twice is a no-op."""
        version = config.index_version
        rows = [
            {
                "version": version,
                "source_id": chunk.source_id,
                "document_id": chunk.document_id,
                "position": chunk.position,
                "body": chunk.text,
                "embedding": _literal(vector),
            }
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        try:
            with self._engine.begin() as connection:
                connection.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _LOCK})
                added = connection.execute(
                    text(
                        "INSERT INTO sample_rag.indexes (index_version, embedding_provider,"
                        " embedding_model, embedding_digest, dimensions, chunk_max_chars,"
                        " chunk_overlap_chars) VALUES (:version, :provider, :model, :digest,"
                        " :dimensions, :max_chars, :overlap) ON CONFLICT DO NOTHING"
                    ),
                    {
                        "version": version,
                        "provider": config.embedding.provider,
                        "model": config.embedding.model,
                        "digest": config.embedding.digest,
                        "dimensions": len(vectors[0]),
                        "max_chars": config.chunk_max_chars,
                        "overlap": config.chunk_overlap_chars,
                    },
                )
                if added.rowcount:
                    connection.execute(
                        text(
                            "INSERT INTO sample_rag.chunks (index_version, source_id, document_id,"
                            " position, body, embedding) VALUES (:version, :source_id,"
                            " :document_id, :position, :body, CAST(:embedding AS vector))"
                        ),
                        rows,
                    )
        except SQLAlchemyError as error:
            raise StoreUnavailable(type(error).__name__) from None

    def search(
        self, version: str, vector: Sequence[float], top_k: int, min_similarity: float
    ) -> tuple[Passage, ...]:
        # source_id breaks ties, so that equal distances always come back in the same order.
        query = text(
            "SELECT source_id, document_id, body,"
            " 1 - (embedding <=> CAST(:vector AS vector)) AS similarity"
            " FROM sample_rag.chunks WHERE index_version = :version"
            " ORDER BY embedding <=> CAST(:vector AS vector), source_id LIMIT :top_k"
        )
        values = {"vector": _literal(vector), "version": version, "top_k": top_k}
        try:
            with self._engine.connect() as connection:
                rows = connection.execute(query, values).all()
        except SQLAlchemyError as error:
            raise StoreUnavailable(type(error).__name__) from None
        found = (Passage(row[0], row[1], row[2], float(row[3])) for row in rows)
        return tuple(passage for passage in found if passage.similarity >= min_similarity)


def _literal(vector: Sequence[float]) -> str:
    return "[" + ",".join(repr(float(value)) for value in vector) + "]"

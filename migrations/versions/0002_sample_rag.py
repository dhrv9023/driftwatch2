"""The sample application's chunks and vectors, in their own schema (ADR-0019 D10).

Never edit this file once it has been applied; fix forward with a new migration.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-25
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE SCHEMA sample_rag")
    op.execute(
        """
        CREATE TABLE sample_rag.indexes (
            index_version text CONSTRAINT pk_indexes PRIMARY KEY,
            embedding_provider text NOT NULL,
            embedding_model text NOT NULL,
            embedding_digest text,
            dimensions integer NOT NULL CONSTRAINT ck_indexes_dimensions CHECK (dimensions > 0),
            chunk_max_chars integer NOT NULL,
            chunk_overlap_chars integer NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    # The length of a vector depends on the embedding model, so the column does not fix it. The
    # search is exact (D9), so no vector index is needed, and none would accept this column.
    op.execute(
        """
        CREATE TABLE sample_rag.chunks (
            index_version text NOT NULL
                CONSTRAINT fk_chunks_index_version
                REFERENCES sample_rag.indexes (index_version) ON DELETE CASCADE,
            source_id text NOT NULL,
            document_id text NOT NULL,
            position integer NOT NULL,
            body text NOT NULL,
            embedding vector NOT NULL,
            CONSTRAINT pk_chunks PRIMARY KEY (index_version, source_id)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE sample_rag.chunks")
    op.execute("DROP TABLE sample_rag.indexes")
    op.execute("DROP SCHEMA sample_rag")
    op.execute("DROP EXTENSION vector")

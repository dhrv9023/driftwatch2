"""The read-only queries behind the query API (gates P4-7 and P4-9; ADR-0020 D10 to D19).

Every statement is a constant and every value a bound parameter. Sums use ``numeric``, because two
stored numbers near the limit of their column would otherwise make the whole query fail.
"""

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any, Final
from uuid import UUID

from driftwatch_core.settings import Settings
from sqlalchemy import Engine, create_engine, text

from driftwatch_ingest.connections import CONNECT_TIMEOUT_S, database_url, without_power
from driftwatch_ingest.decisions import read_decision

QUERY_CONNECTIONS: Final = 4
POOL_WAIT_S: Final = 1.0
MAX_GROUPS: Final = 100
MAX_EVENTS: Final = 100
MAX_CONTENT_BYTES: Final = 1_048_576

Row = Mapping[str, Any]

_SUMMARY: Final = text("""
SELECT o.event_type, m.provider_name AS provider, m.model_id AS model,
    count(*) AS events,
    count(*) FILTER (WHERE o.status = 'success') AS success,
    count(*) FILTER (WHERE o.status = 'error') AS error,
    count(*) FILTER (WHERE o.status = 'timeout') AS timeout,
    count(*) FILTER (WHERE o.status = 'cancelled') AS cancelled,
    percentile_disc(ARRAY[0.5, 0.95, 0.99]) WITHIN GROUP (ORDER BY o.duration_ms) AS percentiles,
    max(o.duration_ms) AS max_duration,
    count(o.duration_ms) AS with_duration,
    sum(coalesce(o.input_tokens, o.estimated_input_tokens)) AS input_tokens,
    count(coalesce(o.input_tokens, o.estimated_input_tokens)) AS with_input,
    count(o.input_tokens) AS with_measured_input,
    sum(coalesce(o.output_tokens, o.estimated_output_tokens)) AS output_tokens,
    count(coalesce(o.output_tokens, o.estimated_output_tokens)) AS with_output,
    count(o.output_tokens) AS with_measured_output,
    sum(o.duration_ms::numeric) AS total_duration,
    sum(t.total) AS total_tokens,
    count(t.total) AS with_total,
    count(o.total_tokens) AS with_reported_total,
    count(o.billed_cost_amount) AS billed_events,
    sum(o.billed_cost_amount) AS billed_amount,
    min(o.billed_cost_currency) AS billed_currency,
    count(DISTINCT o.billed_cost_currency) AS billed_currencies,
    sum(t.input) FILTER (WHERE o.billed_cost_amount IS NULL) AS unbilled_input,
    sum(t.output) FILTER (WHERE o.billed_cost_amount IS NULL) AS unbilled_output,
    count(*) FILTER (WHERE o.billed_cost_amount IS NULL AND (t.input IS NULL OR t.output IS NULL))
        AS without_usage
FROM request_observations o
    CROSS JOIN LATERAL (
        SELECT coalesce(o.input_tokens, o.estimated_input_tokens) AS input,
            coalesce(o.output_tokens, o.estimated_output_tokens) AS output,
            coalesce(
                o.total_tokens,
                o.input_tokens::numeric + o.output_tokens,
                o.estimated_total_tokens,
                coalesce(o.input_tokens, o.estimated_input_tokens)::numeric
                    + coalesce(o.output_tokens, o.estimated_output_tokens)
            ) AS total
    ) t
    LEFT JOIN model_versions m ON m.id = o.model_version_id
WHERE o.project_id = :project AND o.occurred_at >= :start AND o.occurred_at < :end
GROUP BY o.event_type, m.provider_name, m.model_id
ORDER BY events DESC, o.event_type, provider NULLS FIRST, model NULLS FIRST
LIMIT :limit
""")

_SERIES: Final = text("""
SELECT date_bin(:step, o.occurred_at, TIMESTAMPTZ '1970-01-01 00:00:00+00') AS bucket,
    count(*) AS events,
    count(*) FILTER (WHERE o.status = 'success') AS success,
    count(*) FILTER (WHERE o.status = 'error') AS error,
    count(*) FILTER (WHERE o.status = 'timeout') AS timeout,
    count(*) FILTER (WHERE o.status = 'cancelled') AS cancelled,
    percentile_disc(ARRAY[0.5, 0.95, 0.99]) WITHIN GROUP (ORDER BY o.duration_ms) AS percentiles,
    max(o.duration_ms) AS max_duration,
    count(o.duration_ms) AS with_duration,
    sum(coalesce(o.input_tokens, o.estimated_input_tokens)) AS input_tokens,
    count(coalesce(o.input_tokens, o.estimated_input_tokens)) AS with_input,
    count(o.input_tokens) AS with_measured_input,
    sum(coalesce(o.output_tokens, o.estimated_output_tokens)) AS output_tokens,
    count(coalesce(o.output_tokens, o.estimated_output_tokens)) AS with_output,
    count(o.output_tokens) AS with_measured_output
FROM request_observations o
WHERE o.project_id = :project AND o.event_type = :event_type
    AND o.occurred_at >= :start AND o.occurred_at < :end
GROUP BY bucket ORDER BY bucket
""")

# The size is checked in the database, so that content over the limit is never sent to the API.
_REQUEST: Final = text("""
WITH chosen AS (
    SELECT * FROM request_observations
    WHERE project_id = :project AND request_id = :request
    ORDER BY occurred_at, id LIMIT :limit
), measured AS (
    SELECT id,
        (content IS NOT NULL AND content <> 'null'::jsonb) OR citations <> '[]'::jsonb AS captured,
        sum(coalesce(octet_length(content::text), 0) + octet_length(citations::text))
            OVER (ORDER BY occurred_at, id) AS size_so_far
    FROM chosen
)
SELECT c.event_id, c.event_type, c.occurred_at, c.received_at, c.environment, c.operation,
    c.status, c.error_type, c.trace_id, c.span_id, c.parent_span_id, m.provider_name AS provider,
    m.model_id AS model, m.model_version, p.prompt_id, p.prompt_version,
    c.retrieval_config_version, c.duration_ms, c.input_tokens, c.output_tokens, c.total_tokens,
    c.estimated_input_tokens, c.estimated_output_tokens, c.estimated_total_tokens,
    c.billed_cost_amount, c.billed_cost_currency,
    c.attributes, s.captured, s.size_so_far <= :max_bytes AS fits,
    CASE WHEN :may_show AND s.size_so_far <= :max_bytes THEN c.content END AS content,
    CASE WHEN :may_show AND s.size_so_far <= :max_bytes THEN c.citations END AS citations
FROM chosen c JOIN measured s ON s.id = c.id
    LEFT JOIN model_versions m ON m.id = c.model_version_id
    LEFT JOIN prompt_versions p ON p.id = c.prompt_version_id
ORDER BY c.occurred_at, c.id
""")

_DATABASE_FIGURES: Final = text("""
SELECT pg_database_size(current_database()) AS size,
    (SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()) AS connections
""")


def make_query_engine(settings: Settings) -> Engine:
    """Connections for queries only: read-only, few, and with a limit on every wait."""
    options = (
        "-c timezone=UTC -c default_transaction_read_only=on"
        f" -c statement_timeout={settings.query_timeout_ms}"
    )
    engine = create_engine(
        database_url(settings),
        pool_size=QUERY_CONNECTIONS,
        max_overflow=0,
        pool_timeout=POOL_WAIT_S,
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": int(CONNECT_TIMEOUT_S),
            "options": options,
            # A server that vanished is noticed after about ten seconds, not after hours.
            "keepalives_idle": 5,
            "keepalives_interval": 2,
            "keepalives_count": 3,
        },
    )
    return without_power(engine)


# ----- evaluation runs (ADR-0021 D16)

MAX_RUNS: Final = 100
MAX_RESULTS: Final = 1000

# One line per run and evaluator that has stored results.
_EVALUATION_FIGURES: Final = """
    SELECT run_id, evaluator, min(evaluator_version) AS version, bool_or(advisory) AS advisory,
        count(*) AS stored,
        count(*) FILTER (WHERE state = 'ok') AS ok,
        count(*) FILTER (WHERE state = 'incomplete') AS incomplete,
        count(*) FILTER (WHERE state = 'extraction_failed') AS extraction_failed,
        count(*) FILTER (WHERE state = 'not_applicable') AS not_applicable,
        coalesce(sum(numerator) FILTER (WHERE state = 'ok'), 0) AS numerator,
        coalesce(sum(denominator), 0) AS denominator,
        coalesce(sum(numerator::float8 / nullif(denominator, 0)) FILTER (WHERE state = 'ok'), 0)
            AS value_sum
    FROM evaluation_results
"""
_RUN_COLUMNS: Final = """
    r.run_id, r.split, r.kind, r.state, r.started_at, r.finished_at, r.repeats,
    r.expected_results, r.target, r.judge, r.evaluators, r.configuration_sha256,
    r.results_sha256, r.dataset_sha256, d.dataset_id, d.version AS dataset_version, d.chunking_id
"""
_EVALUATION_RUNS: Final = text(
    f"""
    WITH chosen AS (
        SELECT * FROM evaluation_runs WHERE project_id = :project
        ORDER BY started_at DESC, run_id LIMIT :limit
    ), figures AS (
        {_EVALUATION_FIGURES} WHERE run_id IN (SELECT run_id FROM chosen) GROUP BY run_id, evaluator
    )
    SELECT {_RUN_COLUMNS},
        coalesce((SELECT jsonb_agg(to_jsonb(f) - 'run_id') FROM figures f
            WHERE f.run_id = r.run_id), '[]'::jsonb) AS figures
    FROM chosen r JOIN evaluation_datasets d ON d.sha256 = r.dataset_sha256
    ORDER BY r.started_at DESC, r.run_id
    """  # noqa: S608 - fixed text only
)
_EVALUATION_RUN: Final = text(
    f"""
    WITH chosen AS (
        SELECT * FROM evaluation_runs WHERE project_id = :project AND run_id = :run
    ), figures AS (
        {_EVALUATION_FIGURES} WHERE run_id IN (SELECT run_id FROM chosen) GROUP BY run_id, evaluator
    ), shown AS (
        SELECT case_id, repeat, evaluator, evaluator_version AS version, state, numerator,
            denominator, advisory, reason, details
        FROM evaluation_results WHERE run_id IN (SELECT run_id FROM chosen)
        ORDER BY repeat, case_id, evaluator LIMIT :limit
    )
    SELECT {_RUN_COLUMNS},
        coalesce((SELECT jsonb_agg(to_jsonb(f) - 'run_id') FROM figures f), '[]'::jsonb) AS figures,
        coalesce((SELECT jsonb_agg(to_jsonb(s) ORDER BY s.repeat, s.case_id, s.evaluator)
            FROM shown s), '[]'::jsonb) AS results
    FROM chosen r JOIN evaluation_datasets d ON d.sha256 = r.dataset_sha256
    """  # noqa: S608 - fixed text only
)


class Reader:
    """Runs one statement per call, so every answer is one consistent state."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def summary(self, project: str, start: datetime, end: datetime) -> Sequence[Row]:
        """At most MAX_GROUPS + 1 rows; the extra one says that there are more."""
        values = {"project": project, "start": start, "end": end, "limit": MAX_GROUPS + 1}
        return self._rows(_SUMMARY, values)

    def series(
        self, project: str, event_type: str, start: datetime, end: datetime, step: timedelta
    ) -> Sequence[Row]:
        """One row per bucket that holds events."""
        values = {"project": project, "event_type": event_type}
        return self._rows(_SERIES, {**values, "start": start, "end": end, "step": step})

    def request(self, project: str, request: str, *, may_show_content: bool) -> Sequence[Row]:
        """At most MAX_EVENTS + 1 events, oldest first."""
        return self._rows(
            _REQUEST,
            {
                "project": project,
                "request": request,
                "may_show": may_show_content,
                "limit": MAX_EVENTS + 1,
                "max_bytes": MAX_CONTENT_BYTES,
            },
        )

    def evaluation_runs(self, project: str) -> Sequence[Row]:
        """At most MAX_RUNS + 1 runs, newest first."""
        return self._rows(_EVALUATION_RUNS, {"project": project, "limit": MAX_RUNS + 1})

    def evaluation_run(self, project: str, run: UUID) -> Row | None:
        """One run with at most MAX_RESULTS + 1 results. None: unknown, or another project's."""
        values = {"project": project, "run": run, "limit": MAX_RESULTS + 1}
        rows = self._rows(_EVALUATION_RUN, values)
        return rows[0] if rows else None

    def release_decision(self, project: str, decision: UUID) -> str | None:
        """The stored artifact as it was written. None: unknown, or another project's."""
        with self._engine.connect() as connection:
            found = read_decision(connection, project, decision)
        return None if found is None else found.artifact

    def database_figures(self) -> tuple[int, int]:
        """The size of the database in bytes, and the connections to it."""
        row = self._rows(_DATABASE_FIGURES, {})[0]
        return int(row["size"]), int(row["connections"])

    def _rows(self, statement: Any, values: dict[str, Any]) -> Sequence[Row]:
        with self._engine.connect() as connection:
            return [dict(row) for row in connection.execute(statement, values).mappings()]

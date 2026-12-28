"""What the detectors read and write (Phase 6A; docs/phase-6a/PLAN.md, A6-D2 to A6-D22).

The runner reads observations here and stores detections, alerts and its heartbeat; the API reads
them back. Records are append only. Each is canonical JSON with a SHA-256 over all of it, which the
database checks when it is written and ``verified`` when it is read, with the columns beside it.
No statement here writes captured content anywhere.
"""

import hashlib
import json
import uuid
from collections.abc import Collection, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final, Literal
from uuid import UUID

import psycopg
from driftwatch_core.settings import Settings
from sqlalchemy import Connection, Engine, event, text

from driftwatch_ingest.connections import make_engine
from driftwatch_ingest.queries import Reader, Row

STATEMENT_TIMEOUT_MS: Final = 10_000
MAX_CONTENT_BYTES: Final = 262_144
MAX_PROJECTS: Final = 100
MAX_ALERTS: Final = 100
MAX_BASELINES: Final = 20  # The newest ones of a project; an older one is not used any more.
MAX_REQUESTS, MAX_TRACES, MAX_VERSIONS = 20, 20, 10
LATE: Final = timedelta(minutes=5)
RECORDS: Final = (
    "configurations",
    "baselines",
    "alerts",
    "detections",
    "evidence_references",
)
# Phase 8 adds types here and in the CHECK of the table (P8-8).
ReferenceType = Literal[
    "request",
    "trace",
    "prompt_version",
    "model_version",
    "retrieval_version",
    "detector_evidence",
]
RUNNER: Final = "detector"
BASELINE_COLUMNS: Final = ("baseline_id", "project_id", "starts_at", "ends_at", "created_at")
_IDS: Final = UUID("6a6a6a6a-0000-4000-8000-000000000000")  # The name space of the ids below.


class RecordConflict(Exception):
    """The same id and version of a detector were used with another configuration."""


class BaselineRefused(Exception):
    """The declared period is not possible. Names the reason, never a value."""


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def stamp(moment: datetime) -> str:
    return moment.isoformat(timespec="microseconds")


def _id(*parts: object) -> UUID:
    return uuid.uuid5(_IDS, canonical([str(part) for part in parts]))


# ----- connections


# True if the current role could change or remove a record of this schema.
_CAN_CHANGE: Final = f"""
SELECT count(*) <> {len(RECORDS)} OR bool_or(
    pg_catalog.has_any_column_privilege(c.oid, 'UPDATE')
    OR pg_catalog.has_table_privilege(c.oid, 'DELETE, TRUNCATE, TRIGGER')
) FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'detection' AND c.relname IN {RECORDS!r}
"""  # noqa: S608 - constants of this file only


def make_detector_engine(settings: Settings) -> Engine:
    """Connections of the runner. One that could change a record is refused like a database that
    is not there, so nothing is stored under such a role."""
    engine = make_engine(settings)

    @event.listens_for(engine, "connect")
    def _prepare(connection: Any, _record: Any) -> None:
        with connection.cursor() as cursor:
            cursor.execute(f"SET statement_timeout = {STATEMENT_TIMEOUT_MS}")
            cursor.execute(_CAN_CHANGE)
            row = cursor.fetchone()
        connection.commit()
        if row is None or row[0] is not False:
            raise psycopg.OperationalError("the role could change stored detections")

    return engine


# ----- reading observations


# The columns are chosen here and nowhere else: a kind of the configuration picks its statement.
_NUMBERS: Final = {
    "latency": ("o.duration_ms", "NULL::bigint"),
    "tokens_input": ("o.input_tokens", "o.estimated_input_tokens"),
    "tokens_output": ("o.output_tokens", "o.estimated_output_tokens"),
}
_IN_PERIOD: Final = """FROM public.request_observations o
    WHERE o.project_id = :project AND o.event_type = :event_type
        AND o.occurred_at >= :start AND o.occurred_at < :end"""
_ORDER: Final = "encode(sha256(convert_to(:seed || ':' || o.event_id::text, 'UTF8')), 'hex')"
_COUNTS: Final = {
    kind: text(f"""
    SELECT o.status, count(*) AS events, count({value}) AS measured,
        count(*) FILTER (WHERE {value} IS NULL AND {estimate} IS NOT NULL) AS estimated,
        count(*) FILTER (WHERE o.received_at - o.occurred_at > :late) AS late
    {_IN_PERIOD} GROUP BY o.status
    """)
    for kind, (value, estimate) in _NUMBERS.items()
}
_POINTS: Final = {
    kind: text(f"""
    SELECT o.event_id::text AS event_id, o.request_id, o.trace_id, o.occurred_at AS at,
        {value}::float8 AS value
    {_IN_PERIOD} AND o.status = ANY(:statuses) AND {value} IS NOT NULL
        AND {_ORDER} COLLATE "C" < :below
    ORDER BY {_ORDER} COLLATE "C" LIMIT :cap
    """)
    for kind, (value, _) in _NUMBERS.items()
}
# Only these two statements touch captured content. The runner sends them only for a project that
# is on the capture allowlist (gate 6A-6).
_CONTENT_COUNTS: Final = text(f"""
    SELECT o.status, count(*) AS events, count(o.content) AS measured, 0 AS estimated,
        count(*) FILTER (WHERE o.received_at - o.occurred_at > :late) AS late
    {_IN_PERIOD} GROUP BY o.status
    """)
_CONTENT: Final = text(f"""
    SELECT o.event_id::text AS event_id, o.request_id, o.trace_id, o.occurred_at AS at,
        CASE WHEN octet_length(o.content::text) <= :max_bytes THEN o.content END AS content,
        CASE WHEN octet_length(o.citations::text) <= :max_bytes THEN o.citations END AS citations
    {_IN_PERIOD} AND o.status = ANY(:statuses) AND o.content IS NOT NULL
        AND {_ORDER} COLLATE "C" < :below
    ORDER BY {_ORDER} COLLATE "C" LIMIT :cap
    """)
_PER_WINDOW: Final = text("""
SELECT date_bin(:step, o.occurred_at, TIMESTAMPTZ '1970-01-01 00:00:00+00') AS window_start,
    count(*) AS events
FROM public.request_observations o
WHERE o.project_id = :project AND o.event_type = :event_type
    AND o.occurred_at >= :start AND o.occurred_at < :end
GROUP BY 1
""")
_VERSIONS: Final = {
    "prompt_version": text("""
    SELECT DISTINCT coalesce(p.prompt_id, '') || '@' || coalesce(p.prompt_version, '') AS value
    FROM public.request_observations o JOIN public.prompt_versions p ON p.id = o.prompt_version_id
    WHERE o.project_id = :project AND o.occurred_at >= :start AND o.occurred_at < :end
        AND coalesce(p.prompt_id, p.prompt_version) IS NOT NULL
    ORDER BY value LIMIT :limit
    """),
    "model_version": text("""
    SELECT DISTINCT coalesce(m.provider_name, '') || '/' || coalesce(m.model_id, '')
        || '@' || coalesce(m.model_version, '') AS value
    FROM public.request_observations o JOIN public.model_versions m ON m.id = o.model_version_id
    WHERE o.project_id = :project AND o.occurred_at >= :start AND o.occurred_at < :end
        AND coalesce(m.provider_name, m.model_id, m.model_version) IS NOT NULL
    ORDER BY value LIMIT :limit
    """),
    "retrieval_version": text("""
    SELECT DISTINCT o.retrieval_config_version AS value FROM public.request_observations o
    WHERE o.project_id = :project AND o.occurred_at >= :start AND o.occurred_at < :end
        AND o.retrieval_config_version <> ''
    ORDER BY value LIMIT :limit
    """),
}


@dataclass(frozen=True, slots=True)
class Period:
    project: str
    event_type: str
    statuses: tuple[str, ...]
    start: datetime
    end: datetime
    seed: str
    below: str  # The rank below which an event is in the sample.
    cap: int


@dataclass(frozen=True, slots=True, repr=False)
class Read:
    """One period: its counts and its sampled rows. No ``repr``: rows can hold content."""

    events: int
    usable: int
    excluded: dict[str, int]
    by_status: dict[str, int]
    late: int
    rows: Sequence[Row]


@dataclass(frozen=True, slots=True)
class Known:
    """The newest detection of a window."""

    revision: int
    state: str
    input_sha256: str


@dataclass(frozen=True, slots=True)
class Declared:
    baseline_id: UUID
    start: datetime
    end: datetime


@dataclass(frozen=True, slots=True)
class Finding:
    """One evaluated window, ready to be stored. ``evidence`` holds numbers and fixed codes."""

    project: str
    detector_id: str
    detector_version: str
    configuration_sha256: str
    direction: str
    window_start: datetime
    window_end: datetime
    revision: int
    state: str
    reason: str
    baseline: Declared | None
    input_sha256: str
    evidence: Mapping[str, Any]
    severity: str | None = None
    message: str | None = None
    requests: Sequence[str] = ()
    traces: Sequence[str] = ()
    versions: Sequence[tuple[ReferenceType, str]] = ()

    @property
    def detection_id(self) -> UUID:
        return _id(
            "detection",
            self.project,
            self.detector_id,
            self.detector_version,
            stamp(self.window_start),
            self.revision,
        )

    @property
    def fingerprint(self) -> str:
        """The same condition gives the same text; another project, detector, version, window
        length, baseline or direction another one (A6-D17)."""
        assert self.baseline is not None  # noqa: S101 - only a detection with one gets here
        return sha256(
            canonical(
                {
                    "project_id": self.project,
                    "detector_id": self.detector_id,
                    "detector_version": self.detector_version,
                    "configuration_sha256": self.configuration_sha256,
                    "window_s": int((self.window_end - self.window_start).total_seconds()),
                    "baseline_id": str(self.baseline.baseline_id),
                    "direction": self.direction,
                }
            )
        )

    @property
    def references(self) -> list[tuple[ReferenceType, str]]:
        kinds: list[tuple[ReferenceType, str]] = [
            ("detector_evidence", f"detection:{self.detection_id}")
        ]
        kinds += [("request", r) for r in list(dict.fromkeys(self.requests))[:MAX_REQUESTS]]
        kinds += [("trace", t) for t in list(dict.fromkeys(self.traces))[:MAX_TRACES]]
        for kind in _VERSIONS:
            kinds += [v for v in self.versions if v[0] == kind][:MAX_VERSIONS]
        return kinds


@dataclass(frozen=True, slots=True)
class Stored:
    detection_id: UUID
    alert_id: UUID | None
    new_alert: bool


class DetectionStore:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    @contextmanager
    def _reading(self) -> Any:
        """Several statements that see the same state."""
        with self._engine.connect().execution_options(isolation_level="REPEATABLE READ") as found:
            yield found

    def now(self) -> datetime:
        with self._engine.connect() as connection:
            found: datetime = connection.execute(text("SELECT now()")).scalar_one()
        return found

    # --- the configuration of a detector, the baseline, the projects

    def register(self, detector_id: str, version: str, content: str) -> None:
        """Keeps the configuration that a version stands for (A6-D15)."""
        values = {"id": detector_id, "version": version, "content": content}
        with self._engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO detection.configurations (detector_id, detector_version, content,"
                    " content_sha256) VALUES (:id, :version, :content, :sha256)"
                    " ON CONFLICT DO NOTHING"
                ),
                values | {"sha256": sha256(content)},
            )
            known = connection.execute(
                text(
                    "SELECT content FROM detection.configurations"
                    " WHERE detector_id = :id AND detector_version = :version"
                ),
                values,
            ).scalar_one()
        if known != content:
            raise RecordConflict(f"{detector_id} {version}: known with another configuration")

    def declare_baseline(
        self, project: str, start: datetime, end: datetime, *, least: timedelta, most: timedelta
    ) -> Declared:
        """The newest declaration counts. The older ones stay."""
        if not least <= end - start <= most:
            raise BaselineRefused("the period is too short or too long")
        with self._engine.begin() as connection:
            now: datetime = connection.execute(text("SELECT clock_timestamp()")).scalar_one()
            if end > now:
                raise BaselineRefused("the period has not ended yet")
            declared = Declared(
                _id("baseline", project, stamp(start), stamp(end), stamp(now)), start, end
            )
            content = canonical(
                {
                    "format": "driftwatch-baseline/1",
                    "baseline_id": str(declared.baseline_id),
                    "project_id": project,
                    "starts_at": stamp(start),
                    "ends_at": stamp(end),
                    "created_at": stamp(now),
                }
            )
            connection.execute(
                text(
                    "INSERT INTO detection.baselines (baseline_id, project_id, starts_at, ends_at,"
                    " created_at, content, content_sha256)"
                    " VALUES (:id, :project, :start, :end, :now, :content, :sha256)"
                ),
                {
                    "id": declared.baseline_id,
                    "project": project,
                    "start": start,
                    "end": end,
                    "now": now,
                    "content": content,
                    "sha256": sha256(content),
                },
            )
        return declared

    def baselines(self, project: str) -> list[Declared]:
        """The newest declarations, newest first. A changed record counts as none."""
        with self._engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT * FROM detection.baselines WHERE project_id = :project"
                    " ORDER BY sequence DESC LIMIT :limit"
                ),
                {"project": project, "limit": MAX_BASELINES},
            )
            return [
                Declared(row["baseline_id"], row["starts_at"], row["ends_at"])
                for row in map(dict, rows.mappings())
                if verified(row, BASELINE_COLUMNS) is not None
            ]

    def projects(self) -> list[str]:
        """Those with a declared baseline."""
        with self._engine.connect() as connection:
            found = connection.execute(
                text(
                    "SELECT DISTINCT project_id FROM detection.baselines"
                    " ORDER BY project_id LIMIT :limit"
                ),
                {"limit": MAX_PROJECTS + 1},
            )
            return list(found.scalars())

    # --- observations

    def events_per_window(
        self, project: str, event_type: str, step: timedelta, start: datetime, end: datetime
    ) -> dict[datetime, int]:
        with self._engine.connect() as connection:
            rows = connection.execute(
                _PER_WINDOW,
                {
                    "project": project,
                    "event_type": event_type,
                    "step": step,
                    "start": start,
                    "end": end,
                },
            )
            return {row.window_start: row.events for row in rows}

    def numbers(self, kind: str, period: Period) -> Read:
        """Durations or token counts. No captured content is touched."""
        return self._read(_COUNTS[kind], _POINTS[kind], period, "unknown")

    def contents(self, period: Period) -> Read:
        """Captured content of the sampled requests. Only for a project that may be captured."""
        return self._read(_CONTENT_COUNTS, _CONTENT, period, "no_content")

    def _read(self, counts: Any, points: Any, period: Period, missing: str) -> Read:
        values = {
            "project": period.project,
            "event_type": period.event_type,
            "start": period.start,
            "end": period.end,
        }
        sample = {"seed": period.seed, "below": period.below, "cap": period.cap}
        limits = {"max_bytes": MAX_CONTENT_BYTES} if missing == "no_content" else {}
        with self._reading() as connection:
            found = connection.execute(counts, values | {"late": LATE}).mappings().all()
            rows = connection.execute(
                points, values | sample | limits | {"statuses": list(period.statuses)}
            )
            sampled = [dict(row) for row in rows.mappings()]
        taken = [row for row in found if row["status"] in period.statuses]
        usable = sum(row["measured"] for row in taken)
        excluded = {
            f"status_{row['status']}": row["events"] for row in found if row not in taken
        } | {
            "estimated": sum(row["estimated"] for row in taken),
            missing: sum(row["events"] - row["measured"] - row["estimated"] for row in taken),
        }
        return Read(
            sum(row["events"] for row in found),
            usable,
            {name: count for name, count in excluded.items() if count},
            {row["status"]: row["events"] for row in sorted(found, key=lambda r: r["status"])},
            sum(row["late"] for row in found),
            sampled,
        )

    def versions(
        self, project: str, start: datetime, end: datetime
    ) -> list[tuple[ReferenceType, str]]:
        """Which versions answered in a window, for the references of an alert."""
        values = {"project": project, "start": start, "end": end, "limit": MAX_VERSIONS}
        found: list[tuple[ReferenceType, str]] = []
        with self._engine.connect() as connection:
            for kind, statement in _VERSIONS.items():
                rows = connection.execute(statement, values).scalars()
                found += [(kind, value) for value in rows]  # type: ignore[misc]
        return found

    # --- detections and alerts

    def known(
        self, project: str, detector_id: str, version: str, start: datetime, end: datetime
    ) -> dict[datetime, Known]:
        """The newest revision of each window from ``start`` on."""
        with self._engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT DISTINCT ON (window_start) window_start, revision, state, input_sha256"
                    " FROM detection.detections WHERE project_id = :project"
                    " AND detector_id = :detector AND detector_version = :version"
                    " AND window_start >= :start AND window_start < :end"
                    " ORDER BY window_start, revision DESC"
                ),
                {
                    "project": project,
                    "detector": detector_id,
                    "version": version,
                    "start": start,
                    "end": end,
                },
            )
            return {r.window_start: Known(r.revision, r.state, r.input_sha256) for r in rows}

    def record(self, finding: Finding) -> Stored | None:
        """The detection, and an alert unless one is open for the same condition: both or neither.

        None: another runner stored this revision first. Runners for the same project and detector
        take turns; the unique keys of the tables stand behind that.
        """
        f = finding
        series = {
            "project": f.project,
            "detector": f.detector_id,
            "version": f.detector_version,
        }
        with self._engine.begin() as connection:
            connection.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 6))"),
                {"key": canonical([f.project, f.detector_id])},
            )
            newest = connection.execute(
                text(
                    "SELECT coalesce(max(revision), 0) FROM detection.detections"
                    " WHERE project_id = :project AND detector_id = :detector"
                    " AND detector_version = :version AND window_start = :start"
                ),
                series | {"start": f.window_start},
            ).scalar_one()
            if newest != f.revision - 1:
                return None
            now: datetime = connection.execute(text("SELECT clock_timestamp()")).scalar_one()
            alert_id, new = None, False
            if f.state == "detected":
                alert_id = _open_alert(connection, f, series)
                if alert_id is None:
                    alert_id, new = _add_alert(connection, f, now), True
            _add_detection(connection, f, now, alert_id)
        return Stored(f.detection_id, alert_id, new)

    def beat(self, *, failures: int, projects: int, left_out: int) -> None:
        """The end of one cycle, by the clock of the database."""
        with self._engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO detection.heartbeats AS h"
                    " (runner, beat_at, cycles, failures, projects, projects_left_out)"
                    " VALUES (:runner, now(), 1, :failures, :projects, :left_out)"
                    " ON CONFLICT (runner) DO UPDATE SET beat_at = excluded.beat_at,"
                    " cycles = h.cycles + 1, failures = excluded.failures,"
                    " projects = excluded.projects,"
                    " projects_left_out = excluded.projects_left_out"
                ),
                {
                    "runner": RUNNER,
                    "failures": failures,
                    "projects": projects,
                    "left_out": left_out,
                },
            )


def _open_alert(connection: Connection, f: Finding, series: dict[str, str]) -> UUID | None:
    """The alert of the same condition that no ``ok`` window lies between (A6-D18)."""
    assert f.baseline is not None  # noqa: S101 - the database asks for it as well
    found: UUID | None = connection.execute(
        text(
            "SELECT a.alert_id FROM detection.alerts a WHERE a.fingerprint = :fingerprint"
            " AND NOT EXISTS (SELECT 1 FROM detection.detections d"
            " WHERE d.project_id = :project AND d.detector_id = :detector"
            " AND d.detector_version = :version AND d.baseline_id = :baseline AND d.state = 'ok'"
            " AND d.window_start > least(a.window_start, :start)"
            " AND d.window_start < greatest(a.window_start, :start))"
            " ORDER BY a.window_start DESC LIMIT 1"
        ),
        series
        | {
            "fingerprint": f.fingerprint,
            "baseline": f.baseline.baseline_id,
            "start": f.window_start,
        },
    ).scalar_one_or_none()
    return found


def _common(f: Finding, now: datetime) -> dict[str, Any]:
    return {
        "project_id": f.project,
        "detector_id": f.detector_id,
        "detector_version": f.detector_version,
        "configuration_sha256": f.configuration_sha256,
        "window_start": stamp(f.window_start),
        "window_end": stamp(f.window_end),
        "baseline_id": None if f.baseline is None else str(f.baseline.baseline_id),
        "baseline_period": None
        if f.baseline is None
        else [stamp(f.baseline.start), stamp(f.baseline.end)],
        "detection_id": str(f.detection_id),
        "created_at": stamp(now),
        "evidence": dict(f.evidence),
    }


def _add_alert(connection: Connection, f: Finding, now: datetime) -> UUID:
    assert f.baseline is not None  # noqa: S101 - the database asks for it as well
    alert_id = _id("alert", f.fingerprint, stamp(f.window_start))
    references = f.references
    content = canonical(
        _common(f, now)
        | {
            "format": "driftwatch-alert/1",
            "alert_id": str(alert_id),
            "severity": f.severity,
            "fingerprint": f.fingerprint,
            "message": f.message,
            "references": [{"type": kind, "value": value} for kind, value in references],
        }
    )
    connection.execute(
        text(
            "INSERT INTO detection.alerts (alert_id, project_id, detector_id, detector_version,"
            " baseline_id, detection_id, fingerprint, severity, window_start, window_end,"
            " created_at, content, content_sha256) VALUES (:alert_id, :project, :detector,"
            " :version, :baseline, :detection, :fingerprint, :severity, :start, :end, :now,"
            " :content, :sha256)"
        ),
        {
            "alert_id": alert_id,
            "project": f.project,
            "detector": f.detector_id,
            "version": f.detector_version,
            "baseline": f.baseline.baseline_id,
            "detection": f.detection_id,
            "fingerprint": f.fingerprint,
            "severity": f.severity,
            "start": f.window_start,
            "end": f.window_end,
            "now": now,
            "content": content,
            "sha256": sha256(content),
        },
    )
    connection.execute(
        text(
            "INSERT INTO detection.evidence_references (alert_id, position, type, value)"
            " VALUES (:alert_id, :position, :type, :value)"
        ),
        [
            {"alert_id": alert_id, "position": number, "type": kind, "value": value}
            for number, (kind, value) in enumerate(references, 1)
        ],
    )
    return alert_id


def _add_detection(
    connection: Connection, f: Finding, now: datetime, alert_id: UUID | None
) -> None:
    content = canonical(
        _common(f, now)
        | {
            "format": "driftwatch-detection/1",
            "revision": f.revision,
            "state": f.state,
            "reason": f.reason,
            "severity": f.severity,
            "alert_id": None if alert_id is None else str(alert_id),
            "input_sha256": f.input_sha256,
        }
    )
    connection.execute(
        text(
            "INSERT INTO detection.detections (detection_id, project_id, detector_id,"
            " detector_version, window_start, window_end, revision, state, reason, baseline_id,"
            " alert_id, input_sha256, created_at, content, content_sha256) VALUES (:id, :project,"
            " :detector, :version, :start, :end, :revision, :state, :reason, :baseline, :alert,"
            " :input, :now, :content, :sha256)"
        ),
        {
            "id": f.detection_id,
            "project": f.project,
            "detector": f.detector_id,
            "version": f.detector_version,
            "start": f.window_start,
            "end": f.window_end,
            "revision": f.revision,
            "state": f.state,
            "reason": f.reason,
            "baseline": None if f.baseline is None else f.baseline.baseline_id,
            "alert": alert_id,
            "input": f.input_sha256,
            "now": now,
            "content": content,
            "sha256": sha256(content),
        },
    )


# ----- reading back


def verified(row: Mapping[str, Any], columns: Collection[str]) -> dict[str, Any] | None:
    """The record, or None if its hash is another one or a column beside it says otherwise."""
    if sha256(row["content"]) != row["content_sha256"]:
        return None
    try:
        record = json.loads(row["content"])
    except ValueError:
        return None
    if not isinstance(record, dict):
        return None
    for name in columns:
        value = row[name]
        shown = (
            stamp(value)
            if isinstance(value, datetime)
            else str(value)
            if isinstance(value, UUID)
            else value
        )
        if name not in record or record[name] != shown:
            return None
    return record


ALERT_COLUMNS: Final = (
    "alert_id",
    "project_id",
    "detector_id",
    "detector_version",
    "baseline_id",
    "detection_id",
    "fingerprint",
    "severity",
    "window_start",
    "window_end",
    "created_at",
)
DETECTION_COLUMNS: Final = (
    "detection_id",
    "project_id",
    "detector_id",
    "detector_version",
    "window_start",
    "window_end",
    "revision",
    "state",
    "reason",
    "baseline_id",
    "alert_id",
    "input_sha256",
    "created_at",
)
_REFERENCES: Final = """coalesce((SELECT jsonb_agg(jsonb_build_object('type', r.type,
    'value', r.value) ORDER BY r.position) FROM detection.evidence_references r
    WHERE r.alert_id = a.alert_id), '[]'::jsonb) AS stored_references"""
_ALERTS: Final = text(f"""
SELECT a.*, {_REFERENCES} FROM detection.alerts a
WHERE a.project_id = :project AND a.created_at >= :start AND a.created_at < :end
    AND (CAST(:detector AS text) IS NULL OR a.detector_id = :detector)
    AND (CAST(:severity AS text) IS NULL OR a.severity = :severity)
    AND (CAST(:after AS uuid) IS NULL OR (a.created_at, a.alert_id) < (
        SELECT b.created_at, b.alert_id FROM detection.alerts b
        WHERE b.alert_id = :after AND b.project_id = :project))
ORDER BY a.created_at DESC, a.alert_id DESC LIMIT :limit
""")  # noqa: S608 - fixed text only
_ALERT: Final = text(f"""
SELECT a.*, {_REFERENCES} FROM detection.alerts a
WHERE a.project_id = :project AND a.alert_id = :alert
""")  # noqa: S608 - fixed text only
# For each detector its newest version and, of this project, the newest window and detection.
_STATUS: Final = text("""
WITH newest AS (
    SELECT DISTINCT ON (detector_id) detector_id, detector_version, content
    FROM detection.configurations ORDER BY detector_id, created_at DESC, detector_version DESC
)
SELECT now() AS now, n.detector_id AS known_id, n.detector_version AS known_version,
    n.content AS configuration, d.*,
    (SELECT max(x.window_end) FROM detection.detections x WHERE x.project_id = :project
        AND x.detector_id = n.detector_id AND x.state = 'detected') AS last_detected
FROM newest n LEFT JOIN LATERAL (
    SELECT * FROM detection.detections x
    WHERE x.project_id = :project AND x.detector_id = n.detector_id
        AND x.detector_version = n.detector_version
    ORDER BY x.window_start DESC, x.revision DESC LIMIT 1
) d ON true ORDER BY n.detector_id LIMIT 50
""")
_HEARTBEAT: Final = text("""
SELECT h.beat_at, h.cycles, h.failures, h.projects_left_out,
    extract(epoch FROM now() - h.beat_at)::float8 AS age_s
FROM detection.heartbeats h WHERE h.runner = :runner
""")


@dataclass(frozen=True, slots=True)
class AlertFilter:
    start: datetime
    end: datetime
    limit: int
    detector: str | None = None
    severity: str | None = None
    after: UUID | None = None


class DetectionReader(Reader):
    """The queries behind the alert endpoints, beside those of the other phases."""

    def alerts(self, project: str, chosen: AlertFilter) -> Sequence[Row]:
        """At most ``limit`` + 1 alerts, newest first; the extra one says that there are more."""
        return self._rows(
            _ALERTS,
            {
                "project": project,
                "start": chosen.start,
                "end": chosen.end,
                "detector": chosen.detector,
                "severity": chosen.severity,
                "after": chosen.after,
                "limit": chosen.limit + 1,
            },
        )

    def alert(self, project: str, alert: UUID) -> Row | None:
        """None: unknown, or another project's."""
        rows = self._rows(_ALERT, {"project": project, "alert": alert})
        return rows[0] if rows else None

    def detector_status(self, project: str) -> Sequence[Row]:
        return self._rows(_STATUS, {"project": project})

    def heartbeat(self) -> Row | None:
        rows = self._rows(_HEARTBEAT, {"runner": RUNNER})
        return rows[0] if rows else None


def verified_alert(row: Row) -> dict[str, Any] | None:
    """The alert as it was written, or None if anything of it was changed since."""
    record = verified(row, ALERT_COLUMNS)
    if record is None or record.get("references") != row["stored_references"]:
        return None
    return record

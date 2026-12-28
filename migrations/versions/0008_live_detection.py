"""Live detectors and the basic alert model: a schema of its own (Phase 6A, A6-D2, A6-D3).

Additive: no existing table, right or row changes. The rights of the application's role in this
schema are given here. ``driftwatch_ingest.roles`` runs right after every migration and looks after
``public`` and ``sample_rag`` only; it also completes the role that is made here if it is missing.
Never edit this file once it has been applied; fix forward with a new migration.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from driftwatch_core.settings import load_settings

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Written once, then never changed or removed by anybody.
RECORDS = ("configurations", "baselines", "alerts", "detections", "evidence_references")
_HASH = "content_sha256 = encode(sha256(convert_to(content, 'UTF8')), 'hex')"
_SIZE = "octet_length(content) <= 131072"

TABLES = (
    f"""CREATE TABLE detection.configurations (
        detector_id text NOT NULL,
        detector_version text NOT NULL,
        content text NOT NULL,
        content_sha256 text NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        CONSTRAINT pk_configurations PRIMARY KEY (detector_id, detector_version),
        CONSTRAINT ck_configurations_size CHECK ({_SIZE}),
        CONSTRAINT ck_configurations_hash CHECK ({_HASH})
    )""",
    f"""CREATE TABLE detection.baselines (
        baseline_id uuid NOT NULL,
        sequence bigint GENERATED ALWAYS AS IDENTITY,
        project_id text NOT NULL,
        starts_at timestamptz NOT NULL,
        ends_at timestamptz NOT NULL,
        created_at timestamptz NOT NULL,
        content text NOT NULL,
        content_sha256 text NOT NULL,
        CONSTRAINT pk_baselines PRIMARY KEY (baseline_id),
        CONSTRAINT ck_baselines_period CHECK (starts_at < ends_at AND ends_at <= created_at),
        CONSTRAINT ck_baselines_size CHECK ({_SIZE}),
        CONSTRAINT ck_baselines_hash CHECK ({_HASH})
    )""",
    "CREATE INDEX ix_baselines_project ON detection.baselines (project_id, sequence)",
    f"""CREATE TABLE detection.alerts (
        alert_id uuid NOT NULL,
        project_id text NOT NULL,
        detector_id text NOT NULL,
        detector_version text NOT NULL,
        baseline_id uuid NOT NULL,
        detection_id uuid NOT NULL,
        fingerprint text NOT NULL,
        severity text NOT NULL,
        window_start timestamptz NOT NULL,
        window_end timestamptz NOT NULL,
        created_at timestamptz NOT NULL,
        content text NOT NULL,
        content_sha256 text NOT NULL,
        CONSTRAINT pk_alerts PRIMARY KEY (alert_id),
        CONSTRAINT uq_alerts_condition UNIQUE (fingerprint, window_start),
        CONSTRAINT fk_alerts_configuration FOREIGN KEY (detector_id, detector_version)
            REFERENCES detection.configurations (detector_id, detector_version),
        CONSTRAINT fk_alerts_baseline FOREIGN KEY (baseline_id)
            REFERENCES detection.baselines (baseline_id),
        CONSTRAINT ck_alerts_severity CHECK (severity IN ('warning', 'critical')),
        CONSTRAINT ck_alerts_fingerprint CHECK (fingerprint ~ '^[0-9a-f]{{64}}$'),
        CONSTRAINT ck_alerts_window CHECK (window_start < window_end),
        CONSTRAINT ck_alerts_size CHECK ({_SIZE}),
        CONSTRAINT ck_alerts_hash CHECK ({_HASH})
    )""",
    "CREATE INDEX ix_alerts_project_time ON detection.alerts"
    " (project_id, created_at DESC, alert_id DESC)",
    f"""CREATE TABLE detection.detections (
        detection_id uuid NOT NULL,
        project_id text NOT NULL,
        detector_id text NOT NULL,
        detector_version text NOT NULL,
        window_start timestamptz NOT NULL,
        window_end timestamptz NOT NULL,
        revision smallint NOT NULL,
        state text NOT NULL,
        reason text NOT NULL,
        baseline_id uuid,
        alert_id uuid,
        input_sha256 text NOT NULL,
        created_at timestamptz NOT NULL,
        content text NOT NULL,
        content_sha256 text NOT NULL,
        CONSTRAINT pk_detections PRIMARY KEY (detection_id),
        CONSTRAINT uq_detections_window
            UNIQUE (project_id, detector_id, detector_version, window_start, revision),
        CONSTRAINT fk_detections_configuration FOREIGN KEY (detector_id, detector_version)
            REFERENCES detection.configurations (detector_id, detector_version),
        CONSTRAINT fk_detections_baseline FOREIGN KEY (baseline_id)
            REFERENCES detection.baselines (baseline_id),
        CONSTRAINT fk_detections_alert FOREIGN KEY (alert_id)
            REFERENCES detection.alerts (alert_id),
        CONSTRAINT ck_detections_state
            CHECK (state IN ('ok', 'detected', 'insufficient_data', 'not_evaluable')),
        CONSTRAINT ck_detections_needs_baseline
            CHECK (state NOT IN ('ok', 'detected') OR baseline_id IS NOT NULL),
        CONSTRAINT ck_detections_alert CHECK ((state = 'detected') = (alert_id IS NOT NULL)),
        CONSTRAINT ck_detections_revision CHECK (revision BETWEEN 1 AND 10),
        CONSTRAINT ck_detections_window CHECK (window_start < window_end),
        CONSTRAINT ck_detections_size CHECK ({_SIZE}),
        CONSTRAINT ck_detections_hash CHECK ({_HASH})
    )""",
    # An alert names the detection that made it; both rows come in one transaction.
    "ALTER TABLE detection.alerts ADD CONSTRAINT fk_alerts_detection FOREIGN KEY (detection_id)"
    " REFERENCES detection.detections (detection_id) DEFERRABLE INITIALLY DEFERRED",
    """CREATE TABLE detection.evidence_references (
        alert_id uuid NOT NULL,
        position smallint NOT NULL,
        type text NOT NULL,
        value text NOT NULL,
        CONSTRAINT pk_evidence_references PRIMARY KEY (alert_id, position),
        CONSTRAINT fk_evidence_references_alert FOREIGN KEY (alert_id)
            REFERENCES detection.alerts (alert_id),
        CONSTRAINT ck_evidence_references_position CHECK (position BETWEEN 1 AND 100),
        CONSTRAINT ck_evidence_references_type CHECK (type IN ('request', 'trace',
            'prompt_version', 'model_version', 'retrieval_version', 'detector_evidence')),
        CONSTRAINT ck_evidence_references_value CHECK (char_length(value) BETWEEN 1 AND 700)
    )""",
    """CREATE TABLE detection.heartbeats (
        runner text NOT NULL,
        beat_at timestamptz NOT NULL,
        cycles bigint NOT NULL,
        failures integer NOT NULL,
        projects integer NOT NULL,
        projects_left_out integer NOT NULL,
        CONSTRAINT pk_heartbeats PRIMARY KEY (runner),
        CONSTRAINT ck_heartbeats_runner CHECK (runner = 'detector')
    )""",
)


def upgrade() -> None:
    settings = load_settings()
    name = settings.database_user  # The settings allow a plain SQL name only.
    role = f'"{name}"'
    connection = op.get_bind()
    # The lock of driftwatch_ingest.roles: two migrations at the same time take turns.
    connection.execute(sa.text("SELECT pg_advisory_xact_lock(7203002)"))
    known = connection.scalar(
        sa.text("SELECT count(*) FROM pg_roles WHERE rolname = :name"), {"name": name}
    )
    if not known:
        op.execute(f"CREATE ROLE {role} NOLOGIN")
    op.execute("CREATE SCHEMA detection")
    for statement in TABLES:
        op.execute(statement)
    for table in RECORDS:
        op.execute(
            f"CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE OR TRUNCATE"
            f" ON detection.{table} FOR EACH STATEMENT EXECUTE FUNCTION public.refuse_change()"
        )
        op.execute(f"ALTER TABLE detection.{table} ENABLE ALWAYS TRIGGER {table}_immutable")
    op.execute(f"REVOKE ALL ON SCHEMA detection FROM PUBLIC, {role}")
    op.execute(f"GRANT USAGE ON SCHEMA detection TO {role}")
    for table in RECORDS:
        op.execute(f"GRANT SELECT, INSERT ON detection.{table} TO {role}")
    op.execute(
        "GRANT SELECT, INSERT, UPDATE (beat_at, cycles, failures, projects, projects_left_out)"
        f" ON detection.heartbeats TO {role}"
    )


def downgrade() -> None:
    """Every detection, alert and declared baseline is lost. Everything else stays."""
    op.execute("DROP SCHEMA detection CASCADE")

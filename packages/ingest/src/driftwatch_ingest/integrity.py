"""Do the registry and the decisions still say what was written? (P6-D30)

``check`` computes every hash again and gives a listing: each version with the hash of its
content, and the head of each project's chain of decisions. The digest over the listing goes to
Git. What this finds and what it cannot find:

- a content that does not fit its own hash, a broken chain, a decision that names a release
  which is not registered: found without anything else;
- a version that the owner of the database wrote anew together with its hash: every hash in the
  database fits again, so it is found only by comparison with a listing that was kept elsewhere.
"""

import hashlib
import json
from collections.abc import Iterator
from typing import Any, Final

from sqlalchemy import Connection, select, text

from driftwatch_ingest.decisions import check_chain
from driftwatch_ingest.store import registry_versions, release_decisions, release_runs

FORMAT: Final = "driftwatch-registry/1"
_PARTS: Final = ("release", "prompt", "model", "retrieval")


def digest(listing: dict[str, Any]) -> str:
    """Over everything in the listing but the digest itself."""
    kept = {name: value for name, value in listing.items() if name != "digest"}
    raw = json.dumps(kept, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def check(connection: Connection) -> tuple[dict[str, Any], list[str]]:
    """The listing, and what is wrong. A message holds names, numbers and ids, never content."""
    connection.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    wrong: list[str] = []
    versions = []
    v = registry_versions.c
    rows = connection.execute(
        select(registry_versions)
        .order_by(v.project_id, v.kind, v.name, v.version)
        .execution_options(yield_per=100)
    )
    for row in rows:
        now = _hash(row.content)
        if now != row.content_sha256:
            wrong.append(
                f"{row.project_id}: {row.kind} {row.name}@{row.version}: does not match its hash"
            )
        versions.append([row.project_id, row.kind, row.name, row.version, now])
    r = release_runs.c
    runs = []
    for row in connection.execute(
        select(release_runs).order_by(r.project_id, r.content_sha256).execution_options(yield_per=5)
    ):
        if _hash(row.content) != row.content_sha256:
            wrong.append(f"{row.project_id}: run {row.run_id}: does not match its hash")
        runs.append([row.project_id, str(row.run_id), row.content_sha256])
    wrong += check_chain(connection)[1]
    stored = {(item[0], item[2]) for item in runs}
    wrong += _references(connection, {tuple(item) for item in versions}, stored)
    d = release_decisions.c
    chains: dict[str, list[Any]] = {}
    for row in connection.execute(
        select(d.project_id, d.sequence, d.chain_sha256).order_by(d.project_id, d.sequence)
    ):
        chains[row.project_id] = [row.project_id, row.sequence, row.chain_sha256]
    listing: dict[str, Any] = {
        "format": FORMAT,
        "versions": versions,
        "runs": runs,
        "chains": list(chains.values()),
    }
    return listing | {"digest": digest(listing)}, wrong


def compare(connection: Connection, listing: dict[str, Any], kept: dict[str, Any]) -> list[str]:
    """What was in the kept listing and is not there now. New rows are no mistake."""
    now = {tuple(item[:4]): item[4] for item in listing["versions"]}
    wrong = []
    for project_id, kind, name, version, sha256 in kept["versions"]:
        found = now.get((project_id, kind, name, version))
        if found != sha256:
            what = "is gone" if found is None else "has other content"
            wrong.append(f"{project_id}: {kind} {name}@{version}: {what} since the listing")
    there = {tuple(item) for item in listing["runs"]}
    wrong += [
        f"{item[0]}: run {item[1]}: is gone or other since the listing"
        for item in kept["runs"]
        if tuple(item) not in there
    ]
    d = release_decisions.c
    for project_id, sequence, sha256 in kept["chains"]:
        found = connection.scalar(
            select(d.chain_sha256).where(d.project_id == project_id, d.sequence == sequence)
        )
        if found != sha256:
            wrong.append(f"{project_id}: decision {sequence}: is gone or other since the listing")
    return wrong


def _references(
    connection: Connection, versions: set[tuple[Any, ...]], runs: set[tuple[str, str]]
) -> Iterator[str]:
    """A decision that is not ``invalid`` compared two releases, so both must be registered. If it
    says that the runner made its run, the run must be stored."""
    d = release_decisions.c
    rows = connection.execute(
        select(d.project_id, d.decision_id, d.artifact)
        .where(d.outcome != "invalid")
        .order_by(d.project_id, d.sequence)
        .execution_options(yield_per=20)
    )
    for row in rows:
        try:
            artifact = json.loads(row.artifact)
            releases = artifact["releases"]
            origin = artifact.get("verified", {}).get("origin")
            run = (row.project_id, artifact["run"]["sha256"])
            named = {
                (row.project_id, kind, part["name"], part["version"], part["content_sha256"])
                for arm in ("baseline", "candidate")
                for kind, part in ((kind, releases[arm][kind]) for kind in _PARTS)
            }
        except ValueError, KeyError, TypeError:
            yield f"decision {row.decision_id}: does not say which releases it compared"
            continue
        if not named <= versions:
            yield f"decision {row.decision_id}: names a release that is not registered"
        if origin == "runner" and run not in runs:
            yield f"decision {row.decision_id}: its run is not in the store"


def _hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()

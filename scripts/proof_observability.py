"""The Phase 4 proof: a workload in, figures out (docs/phase-4/PLAN.md section 8).

    uv run --locked poe proof-observability         # stub provider, no model needed
    uv run --locked poe proof-observability-live    # the real models in Ollama on this computer

It starts a throwaway stack with the ``sample`` and ``observe`` profiles, asks questions in three
rounds, and compares what Grafana, the query API and PostgreSQL say about them. Then it breaks
things on purpose and reconciles after every scenario. The record holds ids, counts, figures and
checks: never a question, an answer or a passage. The stack is removed afterwards; a model is
unloaded only if this script loaded it.
"""

import argparse
import hashlib
import json
import secrets
import statistics
import sys
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

import httpx  # noqa: E402
import proof_rag as phase3  # noqa: E402
from driftwatch_ingest.pricing import CURRENT_CATALOG  # noqa: E402
from driftwatch_sample_rag.corpus import load_questions  # noqa: E402
from driftwatch_sdk import build_event  # noqa: E402
from sample_client import SAMPLE_SERVICES, ask, rows_of, trace_of, until  # noqa: E402
from stack import PROJECT_ID, Stack, free_port  # noqa: E402

OUT = ROOT / "docs" / "evidence" / "phase-4" / "outputs"
SERVICES = (*SAMPLE_SERVICES, "prometheus", "grafana")
OTHER = "other-project"
ROUNDS = 3
PER_ROUND = 5
TOKENS = 'sum(driftwatch_workload_tokens_total{event_type="model_invocation"})'
REQUESTS = 'sum(driftwatch_workload_events_total{event_type="request"})'
QUANTILE = (
    "histogram_quantile({q}, sum by (le) "
    '(rate(driftwatch_workload_duration_seconds_bucket{{event_type="request"}}[5m])))'
)


class Proof(phase3.Proof):
    def __init__(self, stack: Stack, other_token: str) -> None:
        super().__init__()
        self.stack = stack
        self.other = {"Authorization": f"Bearer {other_token}"}
        self.mine = {"Authorization": f"Bearer {stack.token}"}
        self.scenarios: dict[str, Any] = {}

    def get(self, path: str, headers: dict[str, str] | None = None) -> httpx.Response:
        return httpx.get(self.stack.api + path, headers=headers or self.mine, timeout=30)

    def send(self, events: list[str]) -> httpx.Response:
        return httpx.post(
            self.stack.api + "/v1/events/batch",
            content="\n".join(events).encode(),
            headers=self.mine,
            timeout=30,
        )

    def grafana(self, query: str) -> float | None:
        """One figure, through Grafana as an anonymous viewer, as a panel asks for it."""
        source = {"type": "prometheus", "uid": "prometheus"}
        target = {"refId": "A", "datasource": source, "expr": query, "instant": True}
        answer = httpx.post(
            f"http://127.0.0.1:{self.stack.grafana_port}/api/ds/query",
            json={"queries": [target], "from": "now-5m", "to": "now"},
            timeout=30,
        )
        if answer.status_code != 200:
            return None
        frames = answer.json()["results"]["A"].get("frames", [])
        values = frames[0]["data"]["values"] if frames else []
        return values[1][0] if len(values) > 1 and values[1] else None

    def reaches(self, query: str, value: float, timeout: float = 45) -> float | None:
        """Waits for a figure. Prometheus reads every 10 s."""
        try:
            return until(
                lambda: value if self.grafana(query) == value else None, query, timeout=timeout
            )
        except TimeoutError:
            return self.grafana(query)

    def reconcile(self, scenario: str) -> None:
        found = phase3._reconcile(self.stack)
        found["in_flight"] = 0  # _reconcile waits until the stream is empty.
        self.scenarios.setdefault(scenario, {})["reconciliation"] = found
        self.check(f"reconciled after: {scenario}", found["balanced"])

    def scenario(self, name: str, run: Callable[[], dict[str, Any]]) -> None:
        print(f"  {name}", flush=True)
        self.scenarios[name] = run()
        self.reconcile(name)

    # ----- a workload changes the figures (P4-1 to P4-4, P4-7, P4-9)

    def round(self, number: int) -> dict[str, Any]:
        before = self.grafana(REQUESTS) or 0.0, self.grafana(TOKENS) or 0.0
        questions = load_questions()[number * PER_ROUND : (number + 1) * PER_ROUND]
        began = datetime.now(UTC)
        tokens, seconds, ids = 0, [], []
        for question in questions:
            start = time.perf_counter()
            status, body = ask(self.stack, question.question)
            seconds.append(time.perf_counter() - start)
            self.check("every question is answered", status == 200)
            if status != 200:
                continue
            rows = rows_of(self.stack, body["request_id"])
            tokens += rows["model_invocation"]["total_tokens"]
            ids.append(body["request_id"])
        after = (
            self.reaches(REQUESTS, before[0] + len(questions)),
            self.reaches(TOKENS, before[1] + tokens),
        )
        self.check(
            "Grafana shows exactly the requests and tokens that PostgreSQL stored",
            after == (before[0] + len(questions), before[1] + tokens),
        )
        summary = self._summary(began)
        calls = [g for g in summary["groups"] if g["event_type"] == "model_invocation"]
        self.check(
            "the summary has the same tokens, as measured",
            sum(g["input_tokens"]["value"] + g["output_tokens"]["value"] for g in calls) == tokens
            and {g["input_tokens"]["state"] for g in calls} == {"measured"},
        )
        self.check(
            "local calls: provider spend 0, their time beside it, and the catalog version",
            {g["cost"]["amount"] for g in calls} == {"0"}
            and all(g["local_compute_ms"] >= 0 for g in calls)
            and summary["pricing"]["catalog_version"] == CURRENT_CATALOG,
        )
        percentiles = {q: self.grafana(QUANTILE.format(q=q)) for q in ("0.5", "0.95", "0.99")}
        self.check("P50, P95 and P99 have values", None not in percentiles.values())
        return {
            "request_ids": ids,
            "grafana_requests": {"before": before[0], "after": after[0]},
            "grafana_tokens": {"before": before[1], "after": after[1]},
            "postgres_tokens": tokens,
            "answer_s": _spread(seconds),
            "request_seconds_from_histogram": percentiles,
            "local_compute_ms": sum(g["local_compute_ms"] for g in calls),
        }

    def _summary(self, began: datetime) -> dict[str, Any]:
        start = began.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        found: dict[str, Any] = self.get(f"/v1/summary?from={start}").json()
        return found

    def detail(self, request_id: str) -> dict[str, Any]:
        answer = self.get(f"/v1/requests/{request_id}")
        body = answer.json()
        rows = rows_of(self.stack, request_id)
        by_type = {event["event_type"]: event for event in body["events"]}
        call, row = by_type["model_invocation"], rows["model_invocation"]
        self.check(
            "the detail equals the rows",
            (call["model"], call["model_version"], call["prompt_version"])
            == (row["model_id"], row["model_version"], row["prompt_version"])
            and float(body["duration_ms"]) == float(rows["request"]["duration_ms"]),
        )
        self.check(
            "usage and cost of the detail are labelled, and the known part is the stored one",
            body["usage"]["input_tokens"]["state"] == "measured"
            and body["usage"]["output_tokens"]["known"] == row["output_tokens"]
            and body["cost"]["state"] == "estimated",
        )
        trace = body["traces"][0]
        linked = trace["url"].endswith(f"/trace/{trace['trace_id']}")
        spans = len(trace_of(self.stack, trace["trace_id"]))
        self.check("the trace of the link exists in Jaeger", linked and spans > 0)
        shown = [event["content"] for event in body["events"]]
        self.check("capture is off, so no content is shown", shown == [None] * 3)
        return {"request_id": request_id, "usage": body["usage"], "spans": spans}

    # ----- figures that nobody reported, and labels

    def unknown_usage(self) -> dict[str, Any]:
        request_id = f"req-unknown-{secrets.token_hex(4)}"
        fields: dict[str, Any] = {"provider_name": "ollama", "model_id": "m"}
        self.send([_event(request_id, event_type="model_invocation", **fields)])
        body = until(
            lambda: (
                self.get(f"/v1/requests/{request_id}").json().get("events")
                and self.get(f"/v1/requests/{request_id}").json()
            ),
            "the event",
        )
        self.check(
            "missing usage is unknown, not zero",
            {(part["value"], part["state"]) for part in body["usage"].values()}
            == {(None, "unknown")},
        )
        return {"usage": body["usage"], "cost": body["cost"]}

    def label_explosion(self) -> dict[str, Any]:
        """Thousands of distinct names in events, and hundreds of paths."""

        def series() -> int:
            ports = self.stack.api_port, self.stack.worker_metrics_port
            pages = [httpx.get(f"http://127.0.0.1:{p}/metrics", timeout=30).text for p in ports]
            lines = "\n".join(pages).splitlines()
            return sum(not line.startswith("#") and "_created" not in line for line in lines)

        before = series()
        sent = 0
        for _ in range(40):
            names = [secrets.token_hex(6) for _ in range(50)]
            batch = [_event(f"r-{n}", model_id=n, provider_name=n, prompt_id=n) for n in names]
            sent += self.send(batch).json()["accepted"]
            time.sleep(0.11)  # Under the rate limit of 500 events a second.
        for _ in range(200):
            self.get(f"/{secrets.token_hex(6)}")
        phase3._reconcile(self.stack)
        after = series()
        self.check("2,000 distinct names make no new series", (sent, after) == (2000, before))
        listed = self.get("/v1/summary").json()
        self.check(
            "the summary stays at 100 groups and says so",
            len(listed["groups"]) == 100 and listed["truncated"] is True,
        )
        return {"events": sent, "series_before": before, "series_after": after}

    # ----- attempts against the query API

    def other_project(self, request_id: str) -> dict[str, Any]:
        path = f"/v1/requests/{request_id}"
        foreign, unknown = self.get(path, self.other), self.get("/v1/requests/none", self.other)
        self.check(
            "another project's token finds nothing, like for an unknown id",
            (foreign.status_code, foreign.content) == (404, unknown.content),
        )
        named = self.get(f"/v1/summary?project_id={PROJECT_ID}", self.other)
        nobody = httpx.get(self.stack.api + path, timeout=30)
        self.check(
            "a project cannot be named, and no token opens nothing",
            (named.status_code, nobody.status_code) == (422, 401),
        )
        empty = self.get("/v1/summary", self.other).json()
        self.check("the other project's summary is empty", empty["groups"] == [])
        return {"foreign": foreign.status_code, "named": named.status_code}

    def hostile_queries(self) -> dict[str, Any]:
        now = datetime.now(UTC)
        long_ago = (now - timedelta(days=32)).isoformat(timespec="seconds").replace("+00:00", "Z")
        odd = "canary'; DROP TABLE request_observations;--"
        paths = [
            f"/v1/summary?from={long_ago}",
            f"/v1/summary?from={quote(odd)}",
            f"/v1/summary?{quote(odd)}=1",
            "/v1/timeseries?step=1s",
            "/v1/timeseries?step=1m&step=5m",
            f"/v1/timeseries?event_type={quote(odd)}",
            "/v1/timeseries?limit=999999999999999999999",
            "/v1/summary?from=2026-01-02T00:00:00Z&to=2026-01-01T00:00:00Z",
            "/v1/summary?x=" + "a" * 5000,
            f"/v1/requests/{quote(odd)}",
            "/v1/requests/" + "a" * 5000,
            "/v1/summary?from=%00%ff%ed%a0%80",
        ]
        statuses = []
        for path in paths:
            answer = self.get(path)
            statuses.append(answer.status_code)
            self.check("no refusal repeats what was sent", "canary" not in answer.text)
            time.sleep(0.06)
        self.check("every hostile query is refused", set(statuses) <= {404, 422})
        self.check("the table is still there", int(self.stack.psql(_COUNT)) > 0)
        return {"statuses": statuses}

    def slow_query(self) -> dict[str, Any]:
        """The table is locked, so statements wait until their time-out."""
        lock = "BEGIN; LOCK TABLE request_observations; SELECT pg_sleep(8); COMMIT"
        holder = threading.Thread(target=self.stack.psql, args=(lock,))
        holder.start()
        time.sleep(1.5)
        began = time.perf_counter()
        answer = self.get("/v1/summary")
        seconds = time.perf_counter() - began
        accepted = self.send([_event("req-slow")])
        holder.join()
        self.check(
            "a slow query ends after its time-out with 503 query_timeout",
            (answer.status_code, answer.json().get("error")) == (503, "query_timeout")
            and seconds < 6,
        )
        self.check("ingestion goes on during slow queries", accepted.status_code == 202)
        return {"seconds": round(seconds, 2), "error": answer.json().get("error")}

    # ----- outages

    def postgres_down(self) -> dict[str, Any]:
        before = int(self.stack.psql(_COUNT))
        self.stack.compose("stop", "postgres")
        try:
            answers = [self.get(p) for p in ("/v1/summary", "/v1/timeseries", "/v1/requests/x")]
            accepted = self.send([_event("req-outage") for _ in range(20)])
            entries = self.reaches("driftwatch_stream_entries", 20)
        finally:
            self.stack.compose("start", "postgres")
            self.stack.up("postgres")  # Waits until it is healthy.
        self.check(
            "queries answer 503 database_unavailable with Retry-After, never empty data",
            {(a.status_code, a.json().get("error")) for a in answers}
            == {(503, "database_unavailable")}
            and all("retry-after" in a.headers for a in answers),
        )
        self.check("events are still accepted", accepted.json()["accepted"] == 20)
        self.check("Grafana shows the backlog", entries == 20)
        phase3._reconcile(self.stack)
        rows = int(self.stack.psql(_COUNT)) - before
        self.check("all of them are stored afterwards", rows == 20)
        until(lambda: self.get("/v1/summary").status_code == 200 or None, "queries again")
        return {"statuses": [a.status_code for a in answers], "stored_afterwards": rows}

    def redis_down(self) -> dict[str, Any]:
        self.stack.compose("stop", "redis")
        try:
            refused = self.send([_event("req-redis")])
            query = self.get("/v1/summary")
        finally:
            self.stack.compose("start", "redis")
            self.stack.up("redis")
        self.check("events are refused with 503", refused.status_code == 503)
        self.check("queries do not need Redis", query.status_code == 200)
        self.stack.wait_for("/readyz", "ready", timeout=60)
        return {"ingest": refused.status_code, "query": query.status_code}

    def worker_killed(self) -> dict[str, Any]:
        before = int(self.stack.psql(_COUNT))
        sent = 0
        for number in range(10):
            sent += self.send([_event("req-kill") for _ in range(50)]).json()["accepted"]
            if number == 4:
                self.stack.compose("kill", "worker")
            time.sleep(0.11)
        self.stack.compose("start", "worker")
        phase3._reconcile(self.stack)
        stored = int(self.stack.psql(_COUNT)) - before
        self.check("a killed worker loses and doubles nothing", stored == sent == 500)
        return {"accepted": sent, "stored": stored}

    def dead_letter(self) -> dict[str, Any]:
        """A NUL in an attribute passes the contract, and PostgreSQL refuses it."""
        self.send([_event("req-poison", attributes={"note": "a\0b"})])
        query = "driftwatch_dead_letter_entries"
        shown = self.reaches(query, 1, timeout=90)
        self.check("Grafana shows the dead letter", shown == 1)
        return {"dead_letter_entries": shown}


_COUNT = "SELECT count(*) FROM request_observations"


def _event(request_id: str, **fields: Any) -> str:
    return build_event(project_id=PROJECT_ID, request_id=request_id, operation="proof", **fields)


def _spread(values: list[float]) -> dict[str, float]:
    return {
        "min": round(min(values), 2),
        "median": round(statistics.median(values), 2),
        "max": round(max(values), 2),
    }


def _stack(live: bool) -> tuple[Stack, Proof]:
    token, other_token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    tokens = {PROJECT_ID: token, OTHER: other_token}
    hashes = {name: hashlib.sha256(value.encode()).hexdigest() for name, value in tokens.items()}
    jaeger = free_port()
    stack = Stack(
        services=SERVICES,
        token=token,
        jaeger_port=jaeger,
        extra={
            "DW_MODEL_PROVIDER": "ollama" if live else "stub",
            "DRIFTWATCH_PROJECT_TOKEN_HASHES": json.dumps(hashes),
            "DW_TRACE_UI_URL": f"http://127.0.0.1:{jaeger}",
        },
    )
    return stack, Proof(stack, other_token)


def _started(stack: Stack, proof: Proof) -> dict[str, Any]:
    """After one question, whose figures are the first ones in Grafana."""
    phase3._wait_ready(stack)
    until(lambda: proof.grafana(REQUESTS), "the first scrape", timeout=60)
    body: dict[str, Any] = ask(stack)[1]
    proof.reaches(REQUESTS, 1)
    return body


def figures(live: bool, record: dict[str, Any]) -> Proof:
    """Questions, their figures, and attempts to misuse the query API."""
    stack, proof = _stack(live)
    before = phase3._loaded() if live else {}
    models: set[str] = set()
    try:
        with stack:
            body = _started(stack, proof)
            record["model"] = body["model"]
            if live:
                models = {body["model"]["model"], "nomic-embed-text:v1.5"}
                record["gpu_share"] = phase3._loaded()
            record["rounds"] = [proof.round(number) for number in range(ROUNDS)]
            proof.reconcile("three rounds of questions")
            request_id = record["rounds"][0]["request_ids"][0]
            record["detail"] = proof.detail(request_id)
            proof.scenario("usage that nobody reported", proof.unknown_usage)
            if not live:  # These do not depend on a model.
                proof.scenario("another project", lambda: proof.other_project(request_id))
                proof.scenario("hostile queries", proof.hostile_queries)
                proof.scenario("label explosion", proof.label_explosion)
    finally:
        if live:
            phase3._unload(models - set(before))
    return proof


def outages() -> Proof:
    """Failures of every service that the new paths depend on, on a stack of their own."""
    stack, proof = _stack(False)
    with stack:
        _started(stack, proof)
        proof.scenario("slow query", proof.slow_query)
        proof.scenario("worker killed", proof.worker_killed)
        proof.scenario("PostgreSQL down", proof.postgres_down)
        proof.scenario("Redis down", proof.redis_down)
        proof.scenario("poison event", proof.dead_letter)
    return proof


def main() -> int:
    parser = argparse.ArgumentParser(description="Phase 4 proof")
    parser.add_argument("--live", action="store_true", help="use Ollama instead of the stub")
    options = parser.parse_args()
    kind = "live-model" if options.live else "stub"
    began = time.monotonic()
    record: dict[str, Any] = {
        "evidence_kind": kind,
        "machine": "home",
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": phase3._commit(),
    }
    with ThreadPoolExecutor() as pool:  # Two stacks at once, because the two parts are independent.
        parts = [pool.submit(figures, options.live, record)]
        if not options.live:
            parts.append(pool.submit(outages))
        proofs = [part.result() for part in parts]
    record["scenarios"] = {k: v for proof in proofs for k, v in proof.scenarios.items()}
    checks: dict[str, bool] = {}
    for proof in proofs:
        checks |= {k: v and checks.get(k, True) for k, v in proof.checks.items()}
    record |= {"checks": checks, "passed": all(checks.values())}
    record["seconds"] = round(time.monotonic() - began)
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"proof-observability-{kind}.json"
    target.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    print(f"{kind}: {'PASSED' if record['passed'] else 'FAILED'} in {record['seconds']} s")
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

# ruff: noqa: S608 - the statements hold names and times of this file only.
"""The Phase 6A proof: events in, detections and alerts out (docs/phase-6a/PLAN.md section 7).

    uv run --locked poe proof-detection

Evidence kind: stub. A throwaway stack without a model. The traffic is made up from recorded
figures (the noise of the sweep) and sent to the ingestion API with times in the last two hours,
so that the runner finds finished windows. The increase is twice the usual figures and three
quarters of the answers without support: more than the pre-registered targets, because this proof
shows that the parts work together and the sweep shows how much they notice.

The record holds ids, counts, states and checks, never a question, an answer or a passage.
"""

import hashlib
import json
import random
import secrets
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "integration"))

import detector_sweep as recorded  # noqa: E402
import httpx  # noqa: E402
import proof_rag as phase3  # noqa: E402
from detection_support import BAD, GOOD, PASSAGE, ten_minutes  # noqa: E402
from driftwatch_detection.config import load_current  # noqa: E402
from driftwatch_sdk import build_event  # noqa: E402
from sample_client import until  # noqa: E402
from stack import PROJECT_ID, Stack  # noqa: E402

OUT: Final = ROOT / "docs" / "evidence" / "phase-6a" / "outputs" / "proof-detection.json"
SERVICES: Final = ("redis", "postgres", "migrate", "api", "worker", "detector")
OTHER: Final = "other-project"
TEN: Final = timedelta(minutes=10)
HOUR: Final = timedelta(hours=1)
DETECTORS: Final = ("latency", "tokens-input", "tokens-output", "quality")
NUMBERS: Final = DETECTORS[:3]
AGE: Final = "driftwatch_detector_heartbeat_age_seconds"
STALE_WITHIN_S, FRESH_WITHIN_S = 150, 120


class Proof(phase3.Proof):
    def __init__(self, stack: Stack, other_token: str) -> None:
        super().__init__()
        self.stack = stack
        self.tokens = {PROJECT_ID: stack.token, OTHER: other_token}
        self.canary = "canary" + secrets.token_hex(12)
        self.chance = random.Random("driftwatch-6a-proof-1")  # noqa: S311 - test data
        self.noise = {c.detector_id: recorded.noise(recorded.BASELINE_RUN, c) for c in CONFIGS[:3]}
        self.newest = ten_minutes()
        self.answers: list[str] = []  # Every body of the new endpoints, for the search.

    def slot(self, number: int) -> datetime:
        """0 is the oldest of four finished windows of ten minutes."""
        return self.newest - (3 - number) * TEN

    # ----- in: through the ingestion API

    def send(self, project: str, events: list[str]) -> list[int]:
        headers = {"Authorization": f"Bearer {self.tokens[project]}"}
        statuses = []
        for start in range(0, len(events), 50):
            answer = httpx.post(
                self.stack.api + "/v1/events/batch",
                content="\n".join(events[start : start + 50]).encode(),
                headers=headers | {"Content-Type": "application/x-ndjson"},
                timeout=30,
            )
            statuses.append(answer.status_code)
            time.sleep(0.11)  # Under the rate limit of 500 events a second.
        return statuses

    def traffic(
        self, project: str, start: datetime, length: timedelta, count: int, *,
        factor: float = 1.0, bad: float = 0.0, capture: bool = False, failing: bool = False,
    ) -> list[str]:  # fmt: skip
        """Requests with their model calls. The ids are the same in every project."""
        events = []
        for number in range(count):
            at = start + length * number / count
            drawn = {
                name: self.chance.choice(values) * factor for name, values in self.noise.items()
            }
            common: dict[str, Any] = {
                "project_id": project,
                "request_id": f"r-{start:%H%M}-{number}",
                "trace_id": hashlib.sha256(f"{start}{number}".encode()).hexdigest()[:32],
                "occurred_at": at,
                "environment": "test",
                "attributes": {"note": self.canary},  # Accepted with and without capture.
            }
            shown: dict[str, Any] = {}
            if capture and not failing:
                shown = {
                    "capture_allowlist": frozenset({project}),
                    "content": {
                        "citations": [{"source_id": "s1"}],
                        "input_text": f"{self.canary} What is the scrape interval by default?",
                        "output_text": BAD if number < bad * count else GOOD,
                        "retrieved_passages": [{"source_id": "s1", "text": PASSAGE}],
                    },
                }
            state: dict[str, Any] = (
                {"status": "error", "error_type": "unavailable"} if failing else {}
            )
            events.append(
                build_event(
                    **common, **shown, **state, operation="rag.ask", duration_ms=drawn["latency"],
                    retrieval_config_version="retrieval-1",
                )
            )  # fmt: skip
            usage: dict[str, Any] = {
                "input_tokens": round(drawn["tokens-input"]),
                "output_tokens": round(drawn["tokens-output"]),
            }
            events.append(
                build_event(
                    **common, **state, **({} if failing else usage), operation="rag.generate",
                    event_type="model_invocation", provider_name="stub", model_id="model-a",
                    model_version="v1", prompt_id="answer", prompt_version="1",
                )
            )  # fmt: skip
        return events

    def stored(self) -> dict[str, Any]:
        found = phase3._reconcile(self.stack)
        self.check("every accepted event is stored", found["balanced"])
        return found

    def declare(self, project: str) -> int:
        """The command that a person runs."""
        end = self.slot(0)
        start = end - HOUR
        times = [moment.strftime("%Y-%m-%dT%H:%M:%SZ") for moment in (start, end)]
        command = [sys.executable, "-m", "driftwatch_detector.declare", "--project", project]
        command += ["--from", times[0], "--to", times[1]]
        env = {k: v for k, v in self.stack.env.items() if not k.startswith(("DRIFTWATCH_", "DW_"))}
        done = subprocess.run(
            command, cwd=ROOT, env=env | self.stack.settings_env(), capture_output=True, timeout=60
        )
        return done.returncode

    # ----- out: the new endpoints and metrics

    def get(self, path: str, project: str = PROJECT_ID) -> httpx.Response:
        time.sleep(0.06)  # Under the limit of 20 queries a second.
        answer = httpx.get(
            self.stack.api + path,
            headers={"Authorization": f"Bearer {self.tokens[project]}"},
            timeout=30,
        )
        self.answers.append(answer.text)
        return answer

    def alerts(self, project: str = PROJECT_ID) -> list[dict[str, Any]]:
        answer = self.get("/v1/alerts?limit=100", project)
        found: list[dict[str, Any]] = answer.json()["alerts"]
        return found

    def states(self, project: str, start: datetime) -> dict[str, str]:
        rows = self.stack.psql(
            "SELECT DISTINCT ON (detector_id) detector_id || '=' || state || ':' || reason"
            f" FROM detection.detections WHERE project_id = '{project}'"
            f" AND window_start = '{start.isoformat()}' ORDER BY detector_id, revision DESC"
        )
        return dict(row.split("=") for row in rows.splitlines())

    def reach(self, project: str, start: datetime, wanted: dict[str, str]) -> dict[str, str]:
        """Waits for these states; gives what is there in the end."""
        try:
            return until(
                lambda: found if (found := self.states(project, start)) == wanted else None,
                "the states",
                timeout=60,
            )
        except TimeoutError:
            return self.states(project, start)

    def cycles(self, more: int = 2) -> None:
        """Waits until the runner has finished ``more`` whole cycles."""
        query = "SELECT coalesce(max(cycles), 0) FROM detection.heartbeats"
        goal = int(self.stack.psql(query)) + more
        until(lambda: int(self.stack.psql(query)) >= goal or None, "the cycles", timeout=60)

    def age(self) -> float:
        page = httpx.get(self.stack.api + "/metrics", timeout=30).text
        return float(next(x for x in page.splitlines() if x.startswith(f"{AGE} ")).split()[1])

    def content_reads(self) -> int:
        """Statements of the application's role that name the column with the content."""
        log = subprocess.run(
            [_docker(), "logs", self.stack.compose("ps", "-q", "postgres").strip()],
            capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
        )  # fmt: skip
        return (log.stdout + log.stderr).count("o.content")

    # ----- the scenarios

    def clean_start(self) -> dict[str, Any]:
        until(lambda: self.stack.psql("SELECT 1 FROM detection.heartbeats") or None, "a heartbeat")
        found = self.get("/v1/detectors").json()
        self.check("the runner starts with the stack and is fresh", not found["runner"]["stale"])
        log = self.stack.compose("logs", "--no-color", "--no-log-prefix", "detector")
        self.check(
            "the log of the start has no error", '"level":"error"' not in log.replace(" ", "")
        )
        states = {d["state"] for d in found["detectors"]}
        self.check("without any event no detector is ok", "ok" not in states)
        return {"log": log.splitlines()[:5], "states": sorted(map(str, states))}

    def without_capture(self) -> dict[str, Any]:
        """6A-6: a project that nobody may capture, and what PostgreSQL was asked."""
        self.send(OTHER, self.traffic(OTHER, self.slot(0) - HOUR, HOUR, 360))
        self.send(OTHER, self.traffic(OTHER, self.slot(0), TEN, 120))
        self.stored()
        self.check("a baseline is declared", self.declare(OTHER) == 0)
        wanted = dict.fromkeys(NUMBERS, "ok:no_shift") | {"quality": "not_evaluable:capture_off"}
        found = self.reach(OTHER, self.slot(0), wanted)
        self.check(
            "without capture quality is not evaluable, and the others are ok", found == wanted
        )
        reads = self.content_reads()
        self.check("no statement named the content while no project had capture", reads == 0)
        return {"states": found, "statements_with_content": reads}

    def replay(self) -> dict[str, Any]:
        """6A-2 to 6A-4 and 6A-7: the usual traffic again, and then more of everything."""
        self.stack.capture = (PROJECT_ID,)
        self.stack.up("api", "worker", "detector")
        self.send(
            PROJECT_ID, self.traffic(PROJECT_ID, self.slot(0) - HOUR, HOUR, 360, capture=True)
        )
        self.send(PROJECT_ID, self.traffic(PROJECT_ID, self.slot(0), TEN, 120, capture=True))
        more = self.traffic(PROJECT_ID, self.slot(1), TEN, 120, capture=True, factor=2.0, bad=0.75)
        self.send(PROJECT_ID, more)
        self.stored()
        early = set(self.states(PROJECT_ID, self.slot(1)).values())
        self.check("without a baseline nothing is ok", not any(s.startswith("ok") for s in early))
        self.declare(PROJECT_ID)
        quiet = self.reach(PROJECT_ID, self.slot(0), dict.fromkeys(DETECTORS, "ok:no_shift"))
        loud = self.reach(PROJECT_ID, self.slot(1), dict.fromkeys(DETECTORS, "detected:shift"))
        self.check("usual traffic again is ok for every detector", _only(quiet, "ok:no_shift"))
        self.check("the increase is detected by every detector", _only(loud, "detected:shift"))
        self.cycles()
        alerts = self.alerts()
        self.check(
            "one alert for each condition, although it lasted two windows",
            sorted(a["detector_id"] for a in alerts) == sorted(DETECTORS),
        )
        needed = {"request", "trace", "prompt_version", "model_version", "retrieval_version"}
        needed.add("detector_evidence")
        self.check(
            "alerts have verified records, a baseline, a fingerprint and typed references",
            all(
                a["integrity"] == "verified"
                and a["baseline_id"]
                and len(a["fingerprint"]) == 64
                and {r["type"] for r in a["references"]} == needed
                for a in alerts
            ),
        )
        quality = next((a for a in alerts if a["detector_id"] == "quality"), None)
        judge = {} if quality is None else quality["evidence"]["judge"]
        self.check(
            "the judge is advisory and not the basis",
            (judge.get("advisory"), judge.get("basis")) == (True, False),
        )
        self.check("with capture on the content is read", self.content_reads() > 0)
        shown = ("detector_id", "severity", "message", "window_start", "evidence")
        return {
            "usual": quiet,
            "increase": loud,
            "alerts": [{name: a[name] for name in shown} for a in alerts],
        }

    def interfaces(self) -> dict[str, Any]:
        """6A-8: list, get, pages, filters, and another project."""
        alerts = self.alerts()
        one = self.get(f"/v1/alerts/{alerts[0]['alert_id']}")
        self.check("get gives what the list gives", one.json()["alert"] == alerts[0])
        pages, after = [], ""
        while True:
            page = self.get(f"/v1/alerts?limit=1{after}").json()
            pages += page["alerts"]
            if page["next"] is None:
                break
            after = f"&after={page['next']}"
        self.check("the pages together are the list", pages == alerts)
        chosen = self.get("/v1/alerts?detector=quality&severity=critical").json()["alerts"]
        self.check("filters choose", [a["detector_id"] for a in chosen] == ["quality"])
        foreign = self.get(f"/v1/alerts/{alerts[0]['alert_id']}", OTHER)
        unknown = self.get(f"/v1/alerts/{UUID(int=0)}", OTHER)
        self.check(
            "another project's alert is an unknown one, though the request ids are the same",
            (foreign.status_code, foreign.text) == (404, unknown.text)
            and self.alerts(OTHER) == []
            and self.get(f"/v1/alerts?after={alerts[0]['alert_id']}", OTHER).json()["alerts"] == [],
        )
        named = self.get(f"/v1/alerts?project_id={PROJECT_ID}", OTHER)
        nobody = httpx.get(self.stack.api + "/v1/alerts", timeout=30)
        hostile = [
            self.get(path).status_code
            for path in (
                "/v1/alerts?limit=101",
                "/v1/alerts?severity=%27%3BDROP%20TABLE%20x",
                "/v1/alerts?from=2020-01-01T00:00:00Z",
                "/v1/alerts?x=" + "a" * 5000,
                "/v1/alerts/%00",
                "/v1/detectors?x=1",
            )
        ]
        self.check("hostile parameters are refused", set(hostile) == {422})
        self.check(
            "a project cannot be named, and no token opens nothing",
            (named.status_code, nobody.status_code) == (422, 401),
        )
        return {"alerts": len(alerts), "pages": len(pages), "hostile": hostile}

    def restarts(self) -> dict[str, Any]:
        """6A-7: neither a restart nor a kill makes a second alert."""
        before = self.alerts()
        rows = self.stack.psql(_DETECTED)
        for command in (("restart", "detector"), ("kill", "detector"), ("start", "detector")):
            self.stack.compose(*command)
        self.stack.up("detector")
        self.cycles(3)
        after = self.alerts()
        self.check("restart and kill of the runner add no alert", after == before)
        self.check("and no detection", self.stack.psql(_DETECTED) == rows)
        return {"alerts_before": len(before), "alerts_after": len(after)}

    def worker_killed(self) -> dict[str, Any]:
        self.stack.compose("kill", "worker")
        self.send(PROJECT_ID, self.traffic(PROJECT_ID, self.slot(2), TEN, 120, capture=True))
        self.cycles()
        missing = self.states(PROJECT_ID, self.slot(2))
        self.check(
            "worker down: insufficient data, never ok",
            _only(missing, "insufficient_data:no_events"),
        )
        self.stack.compose("start", "worker")
        self.stored()
        found = self.reach(PROJECT_ID, self.slot(2), dict.fromkeys(DETECTORS, "ok:no_shift"))
        self.check("the late events are judged afterwards", _only(found, "ok:no_shift"))
        return {"while_down": missing, "afterwards": found}

    def redis_down(self) -> dict[str, Any]:
        """And afterwards a window in which every request failed, as when Ollama is down."""
        self.stack.compose("stop", "redis")
        events = self.traffic(PROJECT_ID, self.slot(3), TEN, 120, capture=True, failing=True)
        try:
            refused = self.send(PROJECT_ID, events[:50])
            self.cycles()  # The runner needs no Redis.
            missing = self.states(PROJECT_ID, self.slot(3))
        finally:
            self.stack.compose("start", "redis")
            self.stack.up("redis")
        self.check("Redis down: events are refused", refused == [503])
        self.check(
            "Redis down: insufficient data, never ok",
            _only(missing, "insufficient_data:no_events"),
        )
        self.stack.wait_for("/readyz", "ready", timeout=60)
        self.send(PROJECT_ID, events)
        self.stored()
        self.cycles()
        failed = self.states(PROJECT_ID, self.slot(3))
        self.check(
            "a window of failed requests only is never ok",
            len(failed) == 4 and not any(s.startswith("ok") for s in failed.values()),
        )
        return {"while_down": missing, "only_failures": failed}

    def postgres_down(self) -> dict[str, Any]:
        before = self.alerts()
        self.stack.compose("stop", "postgres")
        try:
            answers = [self.get(path) for path in ("/v1/alerts", "/v1/detectors")]
            until(lambda: self.age() != self.age() or None, "a metric without a value", timeout=60)
            until(lambda: _metric(self.stack, 'failures_total{detector="cycle"}') or None, "it")
        finally:
            self.stack.compose("start", "postgres")
            self.stack.up("postgres")
        self.check(
            "PostgreSQL down: 503, not an empty list",
            [(a.status_code, a.json()["error"]) for a in answers]
            == [(503, "database_unavailable")] * 2,
        )
        self.cycles()
        until(lambda: self.get("/v1/alerts").status_code == 200 or None, "the alerts again")
        self.check("the runner recovers by itself and doubles nothing", self.alerts() == before)
        return {"statuses": [a.status_code for a in answers]}

    def silence(self) -> dict[str, Any]:
        """6A-10: a stopped runner becomes visible, in the status and in the metric."""
        before = self.alerts()
        began = time.monotonic()
        self.stack.compose("stop", "detector")
        fresh = self.get("/v1/detectors").json()["runner"]
        until(
            lambda: self.get("/v1/detectors").json()["runner"]["stale"] or None,
            "the status",
            timeout=STALE_WITHIN_S,
        )
        until(lambda: self.age() > 120 or None, "the metric", timeout=15)
        stale_after = time.monotonic() - began
        self.check("a stopped runner is shown as stale in time", stale_after <= STALE_WITHIN_S)
        began = time.monotonic()
        self.stack.up("detector")
        until(
            lambda: self.get("/v1/detectors").json()["runner"]["stale"] is False or None,
            "the status again",
            timeout=FRESH_WITHIN_S,
        )
        fresh_after = time.monotonic() - began
        self.check("started again it is fresh, without a second alert", self.alerts() == before)
        return {
            "stale_at_once": fresh["stale"],
            "stale_after_s": round(stale_after, 1),
            "fresh_after_s": round(fresh_after, 1),
        }

    def isolation_of_content(self) -> dict[str, Any]:
        """The canary was in every event, as an attribute and in the captured content."""
        dump = "exec", "-T", "postgres", "pg_dump", "-U", "driftwatch", "driftwatch"
        ports = {"detector": self.stack.detector_metrics_port, "api": self.stack.api_port}
        channels = {
            "answers of the new endpoints": " ".join(self.answers),
            "tables of the detectors": self.stack.compose(*dump, "--schema=detection"),
            "log of the runner": self.stack.compose("logs", "--no-color", "detector"),
            "log of the API": self.stack.compose("logs", "--no-color", "api"),
        } | {
            f"metrics of the {name}": httpx.get(f"http://127.0.0.1:{port}/metrics").text
            for name, port in ports.items()
        }
        words = (self.canary, GOOD, BAD, PASSAGE, "scrape interval")
        hits = {name: sum(map(text.count, words)) for name, text in channels.items()}
        control = self.stack.compose(*dump, "--schema=public").count(self.canary)
        self.check("the search finds the canary where it belongs", control > 1000)
        self.check("no text of a request is in a channel of the detectors", not any(hits.values()))
        self.check("there was something to search in", all(len(t) > 500 for t in channels.values()))
        return {"hits": hits, "in_the_observations": control}

    def invariant(self) -> dict[str, Any]:
        """Every stored detection of this proof, whatever the scenario."""
        rows = self.stack.psql("SELECT content FROM detection.detections").splitlines()
        records = [json.loads(row) for row in rows]
        least = {c.detector_id: c.minimum_sample.window for c in CONFIGS}
        wrong = [
            r
            for r in records
            if r["state"] in ("ok", "detected")
            and (
                r["evidence"]["window"]["usable"] < least[r["detector_id"]]
                or r["baseline_id"] is None
            )
        ]
        states: dict[str, int] = {}
        for record in records:
            states[record["state"]] = states.get(record["state"], 0) + 1
        self.check("no detection of all of them is ok or detected without its data", not wrong)
        self.check("all four states occurred, and no other", set(states) == STATES)
        return {"detections": len(records), "states": dict(sorted(states.items()))}


CONFIGS: Final = load_current()
STATES: Final = {"ok", "detected", "insufficient_data", "not_evaluable"}
_DETECTED: Final = "SELECT count(*) FROM detection.detections WHERE state = 'detected'"


def _only(found: dict[str, str], wanted: str) -> bool:
    return found == dict.fromkeys(DETECTORS, wanted)


def _metric(stack: Stack, name: str) -> float:
    page = httpx.get(f"http://127.0.0.1:{stack.detector_metrics_port}/metrics", timeout=30).text
    line = next(x for x in page.splitlines() if x.startswith(f"driftwatch_detector_{name} "))
    return float(line.split()[1])


def _docker() -> str:
    import shutil

    found = shutil.which("docker")
    assert found is not None, "docker is not on PATH"  # noqa: S101 - a proof
    return found


def main() -> int:
    began = time.monotonic()
    other = secrets.token_urlsafe(32)
    token = secrets.token_urlsafe(32)
    hashes = {
        name: hashlib.sha256(value.encode()).hexdigest()
        for name, value in ((PROJECT_ID, token), (OTHER, other))
    }
    stack = Stack(
        services=SERVICES,
        token=token,
        extra={
            "DRIFTWATCH_PROJECT_TOKEN_HASHES": json.dumps(hashes),
            "DW_DETECTOR_INTERVAL_S": "2",
        },
    )
    record: dict[str, Any] = {
        "header": "evidence kind: stub; traffic made from recorded figures, no model was called",
        "evidence_kind": "stub",
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": phase3._commit(),
        "settings": {"detector_interval_s": 2, "increase": 2.0, "ungrounded_share": 0.75},
        "scenarios": {},
    }
    proof = Proof(stack, other)
    with stack:
        # From here on PostgreSQL logs every statement of the application's role.
        stack.psql("ALTER ROLE driftwatch_app SET log_statement = 'all'")
        stack.compose("restart", "detector")
        stack.up("detector")
        steps: tuple[Callable[[], dict[str, Any]], ...] = (
            proof.clean_start,
            proof.without_capture,
            proof.replay,
            proof.interfaces,
            proof.restarts,
            proof.worker_killed,
            proof.redis_down,
            proof.postgres_down,
            proof.silence,
            proof.isolation_of_content,
            proof.invariant,
        )
        for step in steps:
            name = step.__name__.replace("_", " ")
            print(f"  {name}", flush=True)
            record["scenarios"][name] = step()
    record |= {"checks": proof.checks, "passed": all(proof.checks.values())}
    record["seconds"] = round(time.monotonic() - began)
    text = json.dumps(record, indent=1) + "\n"
    if proof.canary in text:
        raise SystemExit("the record would hold the canary; nothing is written")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    for name, passed in proof.checks.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    print(f"stub: {'PASSED' if record['passed'] else 'FAILED'} in {record['seconds']} s")
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

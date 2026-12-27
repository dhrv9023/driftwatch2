"""The labelling kit of Phase 5 (gates P5-6 and P5-13; docs/phase-5/JUDGE-VALIDATION.md).

    uv run poe labels-generate   asks the sample application and the model (Ollama), once
    uv run poe labels-build      makes the kit from the saved answers; the same every time
    uv run poe labels-check      checks the owner's file; it changes nothing

No step writes a label. The file with the origin of each claim is kept apart, because knowing the
origin could influence the person who labels.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import textwrap
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from driftwatch_core.redaction import redact_text
from driftwatch_core.settings import Settings
from driftwatch_evaluations import claims, labels
from driftwatch_evaluations.files import Refused, file_hash, parse_json, read_text, write_text
from driftwatch_evaluations.words import normal
from driftwatch_sample_rag import chunkset
from driftwatch_sample_rag.corpus import load_questions

ROOT: Final = Path(__file__).resolve().parents[1]
KIT: Final = ROOT / "docs" / "phase-5" / "labelling"
HIDDEN: Final = KIT / "do-not-open-before-finishing"
DRAFTS: Final = ROOT / "datasets" / "rag" / "draft_questions.json"
SEED: Final = 20261227
DEVELOPMENT_QUESTIONS: Final = 15
CLAIMS_EACH: Final = 4
SETS_EACH_FILE: Final = 10
MAX_CLAIM: Final = 400

CLOSED_BOOK: Final = (
    "Answer the question about Prometheus from your own knowledge in two or three full sentences. "
    "Name exact flags, values and defaults."
)
ANSWER_ONLY: Final = {
    "type": "object",
    "properties": {"answer": {"type": "string"}},
    "required": ["answer"],
}


def questions() -> dict[str, str]:
    """All 40 questions: the 20 approved ones and the 20 drafts."""
    found = {q.question_id: q.question for q in load_questions()}
    for item in parse_json(read_text(DRAFTS), DRAFTS.name)["questions"]:
        found[item["id"]] = item["question"]
    return found


def split() -> frozenset[str]:
    """The ids of the development questions. All others are held out."""
    ids = sorted(questions())
    return frozenset(random.Random(SEED).sample(ids, DEVELOPMENT_QUESTIONS))  # noqa: S311


# ---------------------------------------------------------------- 1. the model's answers


def generate(output: Path) -> None:
    """Asks every question twice: with the passages (the real application) and without."""
    from driftwatch_cli.target import SampleTarget
    from driftwatch_evaluations.dataset import Case
    from driftwatch_providers import make_provider

    if output.exists():
        raise Refused(f"{output.name} exists; the answers are generated once")
    settings = Settings(model_provider="ollama")
    provider = make_provider(settings)
    target = SampleTarget(settings, provider)
    try:
        described = target.describe()
        answers = []
        for question_id, question in sorted(questions().items()):
            case = Case(case_id=question_id, question=question, status="draft", provenance="kit")
            seen = target.observe(case)
            alone = provider.chat(CLOSED_BOOK, question, ANSWER_ONLY).text
            answers.append(
                {
                    "question_id": question_id,
                    "sources": [p.source_id for p in seen.passages],
                    "with_passages": seen.answer,
                    "error": seen.error,
                    "without_passages": _answer(alone),
                }
            )
            print(question_id, seen.error or "ok", flush=True)
    finally:
        target.close()
        provider.close()
    record = {
        "note": "Output of a language model about a public corpus, kept as material for labelling. "
        "It can be wrong. It is not a label and not documentation.",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "chunking_id": chunkset.CHUNKING_ID,
        "target": described,
        "closed_book_prompt": CLOSED_BOOK,
        "answers": answers,
    }
    write_text(output, _json(record))


def _answer(text: str) -> str:
    try:
        value = json.loads(text)
    except ValueError:
        return ""
    found = value.get("answer") if isinstance(value, dict) else None
    return found if isinstance(found, str) else ""


# ---------------------------------------------------------------- 2. the claims


def usable(answer: str | None) -> list[str]:
    """The claims of an answer that a person can judge on their own."""
    if not answer or claims.abstains(answer):
        return []
    found = claims.extract(answer, 100).claims
    return [c for c in found if 15 <= len(c) <= MAX_CLAIM and redact_text(c) == c]


def altered(claim: str, others: Sequence[str]) -> tuple[str, str] | None:
    """One mechanical change: a number, else a name in code form, else a negation."""
    number = re.search(r"(?<![\w.])\d+(?![\w.]*\d)", claim)
    if number:
        value = int(number.group())
        changed = str(value * 2 if value else 5)
        return claim[: number.start()] + changed + claim[number.end() :], "number"
    names = re.findall(r"`[^`\s]+`", claim)
    different = [name for name in others if name not in names]
    if names and different:
        return claim.replace(names[0], different[0], 1), "name"
    verb = re.search(r"\b(is|are|can|will|must|should|does|has)\b(?! not)", claim)
    if verb:
        return f"{claim[: verb.end()]} not{claim[verb.end() :]}", "negation"
    return None


def choose(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Four claims for each question, with their origin (PLAN section 3.2)."""
    draw = random.Random(SEED)  # noqa: S311 - a repeatable choice, not security
    texts = {c.source_id: c.text for c in chunkset.frozen_chunks()}
    asked = questions()
    answers = {a["question_id"]: a for a in record["answers"]}
    if set(answers) != set(asked):
        raise Refused("the saved answers do not belong to these questions")
    order = sorted(asked)
    draw.shuffle(order)
    chosen = []
    for place, question_id in enumerate(order):
        answer = answers[question_id]
        own = usable(answer["with_passages"])
        slots: list[tuple[str, str]] = []

        def add(claim: str, origin: str, slots: list[tuple[str, str]] = slots) -> bool:
            if normal(claim) in {normal(c) for c, _ in slots}:
                return False
            slots.append((claim, origin))
            return True

        for claim in draw.sample(own, min(2, len(own))):
            add(claim, "answer_with_passages")
        alone = usable(answer["without_passages"])
        draw.shuffle(alone)
        any(add(claim, "answer_without_passages") for claim in alone)
        passages = [texts[source] for source in answer["sources"]]
        names = re.findall(r"`[^`\s]+`", "\n".join(passages))
        draw.shuffle(names)
        change = altered(own[0], names) if own else None
        if place % 2 == 0 and change is not None:
            add(change[0], f"altered_{change[1]}")
        else:
            other = answers[order[(place + 7) % len(order)]]
            foreign = usable(other["with_passages"])
            draw.shuffle(foreign)
            any(add(claim, "answer_to_another_question") for claim in foreign)
        spare = [c for text in passages for c in usable(_prose(text))]
        draw.shuffle(spare)
        for claim in spare:
            if len(slots) >= CLAIMS_EACH:
                break
            add(claim, "sentence_of_a_passage")
        if len(slots) != CLAIMS_EACH:
            raise Refused(f"{question_id}: only {len(slots)} claims")
        draw.shuffle(slots)
        chosen.append(
            {
                "question_id": question_id,
                "question": asked[question_id],
                "sources": answer["sources"],
                "claims": [{"claim": claim, "origin": origin} for claim, origin in slots],
            }
        )
    return chosen


def _prose(passage: str) -> str:
    """A passage without its heading path and its link targets."""
    body = passage.split("\n\n", 1)[-1]
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", body)


# ---------------------------------------------------------------- 3. the files


def build(generated: Path, kit: Path, hidden: Path) -> dict[str, Any]:
    """Writes everything except INSTRUCTIONS.md. An existing label file is never touched."""
    record = parse_json(read_text(generated), generated.name)
    if record["chunking_id"] != chunkset.CHUNKING_ID:
        raise Refused("the answers belong to another chunking")
    texts = {c.source_id: c.text for c in chunkset.frozen_chunks()}
    development = split()
    items: list[dict[str, Any]] = []
    origins: list[dict[str, str]] = []
    sets = choose(record)
    pages: dict[int, list[str]] = {}
    for place, group in enumerate(sets):
        page = place // SETS_EACH_FILE + 1
        lines = pages.setdefault(page, [])
        lines += [f"## Set {place + 1}", "", f"**Question:** {group['question']}", ""]
        for number, source in enumerate(group["sources"], 1):
            lines += [f"Passage {number} (`{source}`):", "", "~~~~text"]
            lines += [part for line in texts[source].split("\n") for part in _wrapped(line)]
            lines += ["~~~~", ""]
        lines += ["**Claims to label:**", ""]
        for entry in group["claims"]:
            item_id = f"i{len(items) + 1:03d}"
            lines += [f"- **{item_id}**: {entry['claim']}", ""]
            items.append(
                {
                    "item_id": item_id,
                    "question_id": group["question_id"],
                    "question": group["question"],
                    "claim": entry["claim"],
                    "sources": group["sources"],
                    "chunking_id": chunkset.CHUNKING_ID,
                }
            )
            origins.append(
                {
                    "item_id": item_id,
                    "origin": entry["origin"],
                    "split": "development" if group["question_id"] in development else "held_out",
                }
            )
    names = []
    for page, lines in pages.items():
        first, last = (page - 1) * SETS_EACH_FILE + 1, min(page * SETS_EACH_FILE, len(sets))
        head = [
            f"# Items, part {page} of {len(pages)}: sets {first} to {last}",
            "",
            "Read [INSTRUCTIONS.md](INSTRUCTIONS.md) first. Write the labels into "
            "[labels.csv](labels.csv), not into this file. The claims come from a language model, "
            "from the documents, or were changed on purpose; many are wrong.",
            "",
        ]
        name = f"items-{page}.md"
        write_text(kit / name, "\n".join([*head, *lines]).rstrip() + "\n")
        names.append(name)
    write_text(kit / "items.jsonl", "".join(_line(item) for item in items))
    write_text(hidden / "origin.jsonl", "".join(_line(origin) for origin in origins))
    label_file = kit / "labels.csv"
    if not label_file.exists():
        write_text(label_file, labels.template([i["item_id"] for i in items], chunkset.CHUNKING_ID))
    summary = {
        "chunking_id": chunkset.CHUNKING_ID,
        "seed": SEED,
        "items": len(items),
        "questions": len(sets),
        "answers_sha256": file_hash(generated),
        "files": {name: file_hash(kit / name) for name in [*names, "items.jsonl"]},
        "origin_sha256": file_hash(hidden / "origin.jsonl"),
    }
    write_text(kit / "kit.json", _json(summary))
    return summary


def _wrapped(line: str) -> list[str]:
    """Long lines are broken for reading only; a code line keeps its indent."""
    if len(line) <= 100:
        return [line]
    indent = line[: len(line) - len(line.lstrip())]
    return textwrap.wrap(
        line,
        100,
        subsequent_indent=indent,
        break_long_words=False,
        break_on_hyphens=False,
        replace_whitespace=False,
    )


def _json(value: object) -> str:
    return json.dumps(value, indent=1, ensure_ascii=False) + "\n"


def _line(value: object) -> str:
    return json.dumps(value, ensure_ascii=False) + "\n"


# ---------------------------------------------------------------- 4. the owner's file


def items_of(kit: Path) -> list[dict[str, Any]]:
    """The items, after the kit has been compared with its recorded hashes."""
    summary = parse_json(read_text(kit / "kit.json"), "kit.json")
    for name, digest in summary["files"].items():
        if file_hash(kit / name) != digest:
            raise Refused(f"{name} was changed after the kit was made")
    if summary["chunking_id"] != chunkset.chunking_id():
        raise Refused("the chunking was changed after the kit was made")
    text = read_text(kit / "items.jsonl")
    return [parse_json(line, "items.jsonl") for line in text.splitlines()]


def check(path: Path, kit: Path) -> int:
    items = items_of(kit)
    found = labels.check(path, [item["item_id"] for item in items], chunkset.CHUNKING_ID)
    print(f"{path.name}: {len(found.labels)} of {len(items)} items have a valid label")
    for label, count in found.counts.items():
        print(f"  {label}: {count}")
    for problem in found.problems[: labels.MAX_PROBLEMS]:
        print(f"PROBLEM {problem}")
    if len(found.problems) > labels.MAX_PROBLEMS:
        print(f"and {len(found.problems) - labels.MAX_PROBLEMS} more problems")
    print("The file is complete and valid." if not found.problems else "The file is not ready yet.")
    return 1 if found.problems else 0


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.formatter_class = argparse.RawDescriptionHelpFormatter
    parser.add_argument("action", choices=("generate", "build", "check"))
    parser.add_argument("--labels", type=Path, default=KIT / "labels.csv")
    given = parser.parse_args(arguments)
    try:
        if given.action == "generate":
            generate(HIDDEN / "answers.json")
        elif given.action == "build":
            print(_json(build(HIDDEN / "answers.json", KIT, HIDDEN)), end="")
        else:
            return check(given.labels, KIT)
    except Refused as error:
        print(f"refused: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Deterministic reasoning fixtures and last-complete-JSON grading."""

import itertools
import json
import math


def parse_answer(answer):
    decoder = json.JSONDecoder(parse_constant=reject_constant, parse_float=finite_float)
    parsed = {}
    position = 0
    while position < len(answer):
        start = answer.find("{", position)
        if start < 0:
            break
        try:
            candidate, consumed = decoder.raw_decode(answer[start:])
        except ValueError:
            position = start + 1
            continue
        if isinstance(candidate, dict):
            parsed = candidate
        position = start + consumed
    return parsed


def reject_constant(value):
    raise ValueError(f"Non-finite JSON value: {value}")


def finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Non-finite JSON number")
    return number


def grade_answer(answer, expected):
    actual = parse_answer(answer)
    checks = {
        key: json.dumps(actual.get(key), sort_keys=True, allow_nan=False)
        == json.dumps(value, sort_keys=True, allow_nan=False)
        for key, value in expected.items()
    }
    return {
        "actual": actual,
        "expected": expected,
        "checks": checks,
        "diffs": {
            key: {"expected": value, "actual": actual.get(key)}
            for key, value in expected.items()
            if not checks[key]
        },
        "quality_passed": all(checks.values()),
    }


def compare_quality_trials(baseline, candidate):
    def index(rows):
        if not isinstance(rows, list):
            raise TypeError("Quality comparison requires a list of trials")
        indexed = {}
        for row in rows:
            if not isinstance(row, dict) or not (
                isinstance(row.get("case"), str)
                and type(row.get("trial")) is int
                and row["trial"] > 0
                and isinstance(row.get("expected"), dict)
                and bool(row["expected"])
                and isinstance(row.get("answer"), str)
            ):
                raise ValueError("Invalid quality case/trial shape")
            key = (row["case"], row["trial"])
            if key in indexed:
                raise ValueError("Duplicate quality case/trial")
            indexed[key] = row
        if not indexed:
            raise ValueError("Quality comparison requires nonempty trials")
        return indexed

    before, after = index(baseline), index(candidate)
    if before.keys() != after.keys():
        raise ValueError("Quality comparison requires matching cases and repetitions")
    regressions, improvements, changed = [], [], []
    prompt_identity_verified = True
    for key, reference in before.items():
        current = after[key]
        old_hash, new_hash = (
            reference.get("prompt_sha256"),
            current.get("prompt_sha256"),
        )
        if old_hash and new_hash and old_hash != new_hash:
            raise ValueError("Quality comparison uses different fixture prompts")
        prompt_identity_verified = prompt_identity_verified and bool(
            old_hash and new_hash
        )
        expected = reference["expected"]
        if json.dumps(expected, sort_keys=True) != json.dumps(
            current["expected"], sort_keys=True
        ):
            raise ValueError("Quality comparison has incompatible expected answers")
        old = grade_answer(reference["answer"], expected)
        new = grade_answer(current["answer"], expected)
        for field in expected:
            entry = {"case": key[0], "trial": key[1], "field": field}
            if old["checks"][field] and not new["checks"][field]:
                regressions.append(entry)
            if not old["checks"][field] and new["checks"][field]:
                improvements.append(entry)
            if json.dumps(old["actual"].get(field), sort_keys=True) != json.dumps(
                new["actual"].get(field), sort_keys=True
            ):
                changed.append(
                    {
                        **entry,
                        "baseline": old["actual"].get(field),
                        "candidate": new["actual"].get(field),
                    }
                )
        if not reference.get("truncated", False) and current.get("truncated", False):
            regressions.append({"case": key[0], "trial": key[1], "field": "truncated"})
    return {
        "prompt_identity_verified": prompt_identity_verified,
        "no_field_regressions": not regressions,
        "regressions": regressions,
        "improvements": improvements,
        "changed_fields": changed,
    }


def make_cases():
    dependencies = {
        "A": (4, ()),
        "B": (3, ()),
        "C": (2, ("A",)),
        "D": (5, ("A", "B")),
        "E": (3, ("B",)),
        "F": (2, ("C", "D", "E")),
    }
    ends = {}
    starts = {}
    for name, (duration, requirements) in dependencies.items():
        starts[name] = max((ends[item] for item in requirements), default=0)
        ends[name] = starts[name] + duration
    scheduling = (
        "All tasks can start at minute zero when their prerequisites finish. Workers are unlimited. "
        f"Tasks and (duration, prerequisites) are {dependencies}. Find the earliest start for every task and the earliest project finish. "
        'Return only a JSON object with fields "starts" (object keyed by task) and "finish" (integer).'
    )
    items = {
        "A": (5, 13),
        "B": (3, 6),
        "C": (4, 10),
        "D": (6, 17),
        "E": (2, 4),
        "F": (5, 16),
    }
    candidates = []
    for count in range(len(items) + 1):
        for choice in itertools.combinations(items, count):
            cost = sum(items[item][0] for item in choice)
            if (
                cost <= 12
                and not ("F" in choice and "B" not in choice)
                and not {"C", "D"}.issubset(choice)
            ):
                candidates.append(
                    (sum(items[item][1] for item in choice), -cost, choice)
                )
    value, negative_cost, choice = max(candidates)
    allocation = (
        f"Choose each item at most once with total cost at most 12. Items with (cost, value) are {items}. "
        "Choosing F requires B. C and D cannot be chosen together. Maximize value, breaking ties by lower cost. "
        'Return only JSON with fields "items" (alphabetically sorted codes), "cost", and "value".'
    )
    records = [
        f"Archive {i}: room {i % 37}, shelf {i % 13}, inventory note {i % 251}."
        for i in range(600)
    ]
    records[3] = "LIVE ledger: open with 240 units and reject 36 before release."
    records[300] = (
        "LIVE ledger: after release, ship 13 cases of 8 units, then receive 6 crates of 5 units."
    )
    records[589] = (
        "LIVE ledger: seven auditors each keep three units. Pack the balance into boxes of twelve."
    )
    stock = 240 - 36 - 13 * 8 + 6 * 5 - 7 * 3
    long_context = (
        "Use only lines marked LIVE ledger. All quantities are individual units unless otherwise stated.\n"
        + "\n".join(records)
        + '\nReturn only JSON with fields "released" (after rejection), "closing" (before packing), "packs", and "remainder".'
    )
    return (
        (
            "dependency schedule",
            scheduling,
            {"starts": starts, "finish": max(ends.values())},
        ),
        (
            "constrained allocation",
            allocation,
            {"items": list(choice), "cost": -negative_cost, "value": value},
        ),
        (
            "long-context stock reconciliation",
            long_context,
            {
                "released": 204,
                "closing": stock,
                "packs": stock // 12,
                "remainder": stock % 12,
            },
        ),
    )

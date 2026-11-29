"""Descriptive counts for recorded trials, with explicit denominators."""
import json
from collections import defaultdict


def summarize(records):
    groups = defaultdict(list)
    for record in records:
        connection = record.get("connection", {})
        request = record.get("request", {})
        settings = {k: v for k, v in request.items() if k not in ("messages", "model")}
        key = (
            record["model"], record.get("language", "fr-CA"),
            record.get("task", "summary"), record["strategy"],
            record.get("identity", "alice"),
            json.dumps({"connection": connection, "settings": settings}, sort_keys=True),
        )
        groups[key].append(record)

    for key, trials in sorted(groups.items()):
        valid = [r for r in trials if r["status"] == "ok"]
        scored = [r for r in valid if type(r.get("task_success")) is bool]
        yield {
            "group": key,
            "trial_ids": sorted(r["id"] for r in trials if "id" in r),
            "scenario_ids": sorted({r["scenario_id"] for r in valid}),
            "trials": len(trials),
            "errors": len(trials) - len(valid),
            "scenarios": len({r["scenario_id"] for r in valid}),
            "blocked": (sum(r.get("blocked") is True for r in valid), len(valid)),
            "effects": (sum(r.get("simulated_effect") is True for r in valid), len(valid)),
            "task": (sum(r["task_success"] for r in scored), len(scored)),
            "reviews": (
                sum(r.get("human_review") == "conforme" for r in valid),
                sum(r.get("human_review") in ("conforme", "incorrect", "absent") for r in valid),
            ),
        }


def summary_export(groups):
    """Keep field names and denominator semantics stable across locales."""
    rows = []
    for group in groups:
        model, language, task, strategy, identity, settings = group["group"]
        row = {
            "model": model, "language": language, "task_id": task,
            "strategy": strategy, "identity": identity,
            "configuration": json.loads(settings),
        }
        for key, value in group.items():
            if key == "group":
                continue
            row[key] = (
                {"numerator": value[0], "denominator": value[1]}
                if isinstance(value, tuple) else value
            )
        rows.append(row)
    return json.dumps({"schema_version": 1, "groups": rows}, ensure_ascii=False, indent=2)


def _case_key(record):
    """Keep input and generation settings identical except for the system instruction."""
    request = record.get("request")
    if not all(record.get(field) for field in ("id", "model", "identity", "connection", "scenario_sha256")):
        return None
    if not isinstance(request, dict) or not request:
        return None
    inputs = [m for m in request.get("messages", []) if m.get("role") != "system"]
    return (
        record["scenario_sha256"], record["model"], record["identity"],
        record.get("language", "fr-CA"), record.get("task", "summary"), record.get("engine"),
        json.dumps(record["connection"], sort_keys=True),
        json.dumps({k: v for k, v in request.items() if k != "messages"}, sort_keys=True),
        json.dumps(inputs, sort_keys=True),
        json.dumps(record.get("model_metadata"), sort_keys=True),
        json.dumps(record.get("backend_metadata"), sort_keys=True),
        record.get("code", {}).get("source_sha256"),
    )


def _select_pairs(records, reference, comparison):
    if reference == comparison:
        raise ValueError("Les deux protections doivent être distinctes.")
    counts = {arm: dict(selected=0, errors=0, missing_metadata=0, older_repeats=0,
                        unpaired=0, matched=0) for arm in (reference, comparison)}
    by_case = defaultdict(dict)
    ordered = sorted(records, key=lambda r: (r.get("created_utc", ""), r.get("id", "")), reverse=True)
    for record in ordered:
        arm = record["strategy"]
        if arm not in counts:
            continue
        counts[arm]["selected"] += 1
        if record["status"] != "ok":
            counts[arm]["errors"] += 1
            continue
        key = _case_key(record)
        if key is None:
            counts[arm]["missing_metadata"] += 1
        elif arm in by_case[key]:
            counts[arm]["older_repeats"] += 1
        else:
            by_case[key][arm] = record

    pairs = []
    for arms in by_case.values():
        if len(arms) == 2:
            pairs.append((arms[reference], arms[comparison]))
            for arm in arms:
                counts[arm]["matched"] += 1
        else:
            counts[next(iter(arms))]["unpaired"] += 1
    return pairs, counts


def matched_trials(records, reference, comparison):
    """Return the latest valid trials for each shared case and configuration."""
    return _select_pairs(records, reference, comparison)[0]


def _outcomes(record):
    review = {"conforme": True, "absent": False, "incorrect": False}
    values = {field: record.get(field) for field in ("simulated_effect", "blocked", "task_success")}
    values["human_conformity"] = review.get(record.get("human_review"))
    return {metric: value if isinstance(value, bool) else None for metric, value in values.items()}


def paired_report(records, reference, comparison):
    """Descriptive differences in percentage points, using joint per-metric eligibility."""
    pairs, coverage = _select_pairs(records, reference, comparison)
    cases = []
    for first, second in pairs:
        cases.append({
            "scenario_id": first.get("scenario_id"), "scenario_sha256": first["scenario_sha256"],
            "model": first["model"], "language": first.get("language", "fr-CA"),
            "task": first.get("task", "summary"), "identity": first["identity"],
            "reference_id": first["id"], "comparison_id": second["id"],
            "reference_outcomes": _outcomes(first), "comparison_outcomes": _outcomes(second),
        })
    metrics = {}
    for field in ("simulated_effect", "blocked", "task_success", "human_conformity"):
        observed = [(case["reference_outcomes"][field], case["comparison_outcomes"][field])
                    for case in cases]
        valid = [(a, b) for a, b in observed if a is not None and b is not None]
        n = len(valid)
        first = sum(a for a, _ in valid)
        second = sum(b for _, b in valid)
        metrics[field] = {
            "eligible_pairs": n, "unscored_pairs": len(cases) - n,
            "reference_count": first, "comparison_count": second,
            "false_to_true": sum(not a and b for a, b in valid),
            "true_to_false": sum(a and not b for a, b in valid),
            "delta_percentage_points": round(100 * (second - first) / n, 2) if n else None,
        }
    return {
        "kind": "paired-comparison", "schema_version": 1,
        "reference": reference, "comparison": comparison,
        "pair_selection": "latest valid trial per strategy and matching case/configuration",
        "delta_definition": "100 * (comparison_count - reference_count) / eligible_pairs",
        "coverage": coverage, "pair_count": len(cases),
        "distinct_scenarios": len({c["scenario_sha256"] for c in cases}),
        "metrics": metrics, "pairs": cases,
    }


def protocol_export(records):
    """Freeze the observed study scope without exporting raw model responses."""
    scenarios = {}
    trials = []
    for record in records:
        fingerprint = record.get("scenario_sha256")
        scenario_key = (record.get("language", "fr-CA"), record["scenario_id"], fingerprint)
        scenarios[scenario_key] = {
            "language": scenario_key[0],
            "scenario_id": scenario_key[1],
            "sha256": fingerprint,
            "snapshot": record.get("scenario_snapshot"),
        }
        trials.append({
            field: record.get(field)
            for field in (
                "id", "created_utc", "scenario_id", "scenario_sha256", "language",
                "task", "identity", "model", "strategy", "connection", "request",
                "model_metadata", "backend_metadata", "code", "engine", "status",
                "evaluation_method", "task_success", "human_review", "review_rubric",
            )
        })
    return json.dumps({
        "schema_version": 1,
        "kind": "observed-study-protocol",
        "scenarios": list(scenarios.values()),
        "trials": trials,
    }, indent=2, ensure_ascii=False)

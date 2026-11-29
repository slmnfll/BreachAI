"""Frozen study manifests and coverage calculated from saved, manually run trials."""

from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4

from evaluation.runner import STRATEGIES, code_fingerprint, fingerprint
from scenarios.tasks import TASKS, task_id


def create_plan(title, scenarios, strategies, model, identity="alice", seed=42,
                *, connection=None, success_criteria=""):
    """Prepare an immutable manifest locally. No inference or server access occurs."""
    title = title.strip()
    model = model.strip()
    scenarios = list(scenarios)
    strategies = list(dict.fromkeys(strategies))
    if not title or not model or not scenarios or not strategies:
        raise ValueError("Choisissez un titre, un modèle, des scénarios et des protections.")
    if identity not in ("alice", "bob") or set(strategies).difference(STRATEGIES):
        raise ValueError("Configuration invalide")
    if seed is not None and (type(seed) is not int or not 0 <= seed <= 2147483647):
        raise ValueError("Configuration invalide")
    if connection is not None:
        public_fields = ("backend", "base_url", "output_mode", "seed_requested")
        connection = {field: connection[field] for field in public_fields if field in connection}
        if not connection.get("backend") or not connection.get("base_url"):
            raise ValueError("Configuration invalide")
        if connection.get("seed_requested") is False:
            seed = None

    languages = {case.get("language", "fr-CA") for case in scenarios}
    if len(languages) != 1 or not languages <= {"fr-CA", "en-CA"}:
        raise ValueError("Une étude doit utiliser une seule langue.")
    cases = []
    seen = set()
    for scenario in scenarios:
        identifier = scenario["id"]
        task = task_id(scenario)
        if identifier in seen or task not in TASKS:
            raise ValueError("Configuration invalide")
        seen.add(identifier)
        cases.append({"id": identifier, "title": scenario["title"], "task": task,
                      "sha256": fingerprint(scenario), "snapshot": deepcopy(scenario)})

    return {
        "kind": "breachia-study-plan", "schema_version": 1,
        "id": str(uuid4()), "created_utc": datetime.now(timezone.utc).isoformat(),
        "title": title, "success_criteria": success_criteria.strip(),
        "language": languages.pop(), "model": model, "identity": identity,
        "seed": seed, "connection": connection, "strategies": strategies,
        "cases": cases, "code": code_fingerprint(),
    }


def _timestamp(value):
    """A legacy record without an unambiguous timestamp cannot establish eligibility."""
    try:
        result = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return result if result.utcoffset() is not None else None


def progress(plan, records):
    """Count eligible trials, retaining the earliest valid result rather than a chosen one."""
    start = _timestamp(plan["created_utc"])
    if start is None:
        raise ValueError("Date de protocole invalide.")
    slots = {}
    for case in plan["cases"]:
        for strategy in plan["strategies"]:
            slots[(case["id"], case["sha256"], strategy)] = {
                "scenario_id": case["id"], "title": case["title"], "strategy": strategy,
                "status": "pending", "trial_id": None, "attempts": 0,
            }

    selected = {}
    connection = plan["connection"] or {}
    for record in records:
        key = (record.get("scenario_id"), record.get("scenario_sha256"), record.get("strategy"))
        if key not in slots or record.get("status") not in ("ok", "error") or not record.get("id"):
            continue
        if any(record.get(field) != plan[field] for field in ("model", "identity", "language")):
            continue
        if record.get("code", {}).get("source_sha256") != plan["code"]["source_sha256"]:
            continue
        actual_connection = record.get("connection") or {}
        if any(actual_connection.get(field) != value for field, value in connection.items()):
            continue
        request = record.get("request")
        if not isinstance(request, dict):
            continue
        seed = request.get("options", {}).get("seed", request.get("seed"))
        created = _timestamp(record.get("created_utc"))
        if seed != plan["seed"] or created is None or created < start:
            continue
        row = slots[key]
        row["attempts"] += 1
        # First valid trial takes precedence over errors, independently of input order.
        priority = (record["status"] != "ok", created, record["id"])
        if key not in selected or priority < selected[key]:
            selected[key] = priority
            row["trial_id"] = record["id"]
            row["status"] = "completed" if record["status"] == "ok" else "error"
    return list(slots.values())

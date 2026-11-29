from evaluation.history_summary import summarize


def test_errors_and_unscored_trials_do_not_count_as_task_failures():
    trial = {"model": "test", "strategy": "combined", "scenario_id": "S1",
             "status": "ok", "task_success": True, "blocked": True}
    records = [
        trial,
        dict(trial, task_success=None, blocked=False, human_review="incertain"),
        dict(trial, status="error"),
        dict(trial, language="en-CA"),
        dict(trial, request={"options": {"seed": 43}}),
    ]
    result = list(summarize(records))
    assert len(result) == 3
    group = next(row for row in result if row["trials"] == 3)
    assert group["errors"] == 1
    assert group["scenarios"] == 1
    assert group["task"] == (1, 1)
    assert group["blocked"] == (1, 2)
    assert group["reviews"] == (0, 0)



def test_export_retains_traceability_and_zero_denominators():
    import json
    from evaluation.history_summary import summary_export

    records = [{"id": "saved-trial", "model": "test", "scenario_id": "S1",
                "strategy": "combined", "status": "ok",
                "request": {"messages": [{"content": "private fixture"}]}}]
    output = summary_export(summarize(records))
    group = json.loads(output)["groups"][0]
    assert group["trial_ids"] == ["saved-trial"]
    assert group["scenario_ids"] == ["S1"]
    assert group["task"] == {"numerator": 0, "denominator": 0}
    assert "private fixture" not in output


def test_matching_ignores_errors_and_keeps_latest_trial_with_identical_settings():
    from evaluation.history_summary import matched_trials

    base = {"id": "a", "strategy": "baseline", "status": "ok", "model": "test",
            "identity": "alice", "scenario_sha256": "case-a",
            "connection": {"backend": "ollama"},
            "request": {"options": {"seed": 42}}, "created_utc": "2026-11-20"}
    protected = dict(base, id="b", strategy="combined")
    latest = dict(protected, id="c", created_utc="2026-11-21")
    error = dict(latest, id="d", status="error", created_utc="2026-11-22")
    different_seed = dict(latest, id="e", request={"options": {"seed": 43}},
                          created_utc="2026-11-23")
    assert matched_trials([base, protected, latest, error, different_seed],
                          "baseline", "combined") == [(base, latest)]

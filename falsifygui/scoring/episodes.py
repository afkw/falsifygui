"""Score the rulebooks an agent stated during logged episodes.

This is the deterministic counterpart to metrics/hypothesis_metrics.py's
keyword classifier: instead of pattern-matching the natural-language
`statement`, it compiles the hypothesis's machine-checkable `rulebook`
(collected when agent.request_rulebook is on) and compares it to ground
truth over the environment's whole state grid. A hypothesis either
reproduces the rule everywhere or it doesn't; there is nothing to fit.

Environment coverage follows the adapters: an environment is scoreable once
`falsifygui.scoring.adapters` can build its RuleSpec.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .grid_scorer import baseline_0_rulebook, score_rulebook
from .rulebook import RulebookError, compile_rulebook
from .spec import TaskInstance


def build_env_rule_spec(environment: str) -> TaskInstance:
    if environment == "form_rules":
        from .adapters.form_rules import build_rule_spec

        return build_rule_spec()
    if environment == "billing_form":
        from .adapters.billing_form import build_rule_spec

        return build_rule_spec()
    if environment == "vehicle_form":
        from .adapters.vehicle_form import build_rule_spec

        return build_rule_spec()
    raise ValueError(
        f"no scoring adapter for environment {environment!r}; "
        "available: form_rules, billing_form, vehicle_form"
    )


def final_rulebook(episode: dict[str, Any]) -> dict[str, Any] | None:
    """The last stated machine-checkable rulebook of an episode, if any."""
    for hypothesis in reversed(episode.get("final_hypotheses") or []):
        book = hypothesis.get("rulebook")
        if book:
            return book
    return None


def score_run(run_dir: str | Path, environment: str) -> dict[str, Any]:
    """Score every episode of a run; returns and writes rule_scores.json."""
    run_dir = Path(run_dir)
    task = build_env_rule_spec(environment)
    # Sanity floor, reported once per run for context.
    floor = score_rulebook(baseline_0_rulebook(task), task)

    episodes: list[dict[str, Any]] = []
    path = run_dir / "episodes.jsonl"
    for line in path.read_text().splitlines():
        if line.strip():
            episodes.append(json.loads(line))

    results: list[dict[str, Any]] = []
    for episode in episodes:
        book = final_rulebook(episode)
        entry: dict[str, Any] = {
            "episode_id": episode.get("episode_id"),
            "task_id": episode.get("task_id"),
            "stated_rulebook": book is not None,
        }
        if book is not None:
            try:
                compile_rulebook(book, task.schema)
            except RulebookError as exc:
                entry["rulebook_error"] = str(exc)
            else:
                metrics = score_rulebook(book, task)
                entry["metrics"] = {
                    key: metrics[key]
                    for key in (
                        "decision_agreement",
                        "headroom",
                        "carveout_recall",
                        "recall_by_polarity",
                        "exact_rule_match",
                        "semantically_equals_base_rule",
                    )
                }
        results.append(entry)

    scored = [r for r in results if "metrics" in r]
    summary = {
        "environment": environment,
        "episodes": len(results),
        "stated_rulebook": sum(r["stated_rulebook"] for r in results),
        "compiled": len(scored),
        "malformed": sum(1 for r in results if "rulebook_error" in r),
        "baseline_0_decision_agreement": floor["decision_agreement"],
        "mean_headroom": (
            round(sum(r["metrics"]["headroom"] for r in scored) / len(scored), 4)
            if scored
            else None
        ),
        "exact_rule_match": sum(1 for r in scored if r["metrics"]["exact_rule_match"]),
        "per_episode": results,
    }
    (run_dir / "rule_scores.json").write_text(json.dumps(summary, indent=2))
    return summary

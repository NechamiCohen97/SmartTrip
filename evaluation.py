"""Fixed dataset and deterministic LangSmith evaluation."""
import argparse
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

load_dotenv()

from langgraph.types import Command
from langsmith import Client
from models import Itinerary
from validators import validate_itinerary, validate_opening_hours, EFFORT_LEVELS
from nodes import load_attractions
from graph import build_graph

DATASET = "smarttrip-evaluation-v1"
CASES = Path(__file__).resolve().parent / "data" / "test_cases.json"


def normalize(value):
    return Itinerary.model_validate(value).model_dump()


def activities(itinerary):
    return {a["id"]: a for d in itinerary["days"] for a in d["activities"]}


def target(inputs):
    original = normalize(inputs["current_itinerary"])
    graph = build_graph()
    config = {"configurable": {"thread_id": str(uuid4())}}
    snapshots = []
    decisions = []
    state = graph.invoke({
        "current_itinerary": deepcopy(original),
        "user_change": inputs["user_change"],
    }, config=config)

    for decision in inputs["decision_sequence"]:
        if not state.get("__interrupt__"):
            break
        snapshots.append({
            "current": deepcopy(state["current_itinerary"]),
            "proposal": deepcopy(state.get("proposed_itinerary")),
            "next": list(graph.get_state(config).next),
            "status": state.get("status"),
            "retry_count": state.get("retry_count", 0),
        })
        decisions.append(decision["decision"])
        state = graph.invoke(Command(resume=decision), config=config)

    return {
        "status": state.get("status"),
        "current": state["current_itinerary"],
        "proposal": state.get("proposed_itinerary"),
        "snapshots": snapshots,
        "decisions": decisions,
        "paused": bool(state.get("__interrupt__")),
        "next": list(graph.get_state(config).next),
        "retry_count": state.get("retry_count", 0),
        "validation_errors": state.get("validation_errors", []),
    }


def score(key, errors):
    return {"key": key, "score": int(not errors),
            "comment": "; ".join(errors) if errors else "Passed"}


def candidate(outputs):
    if outputs.get("status") == "applied":
        return outputs["current"]
    snapshots = outputs.get("snapshots", [])
    return snapshots[-1]["proposal"] if snapshots else None


def constraint_errors(value, expected, original, revision=False):
    if not value:
        return ["No candidate itinerary"]
    itinerary = Itinerary.model_validate(value)
    errors = validate_itinerary(itinerary)
    catalog = {a.id: a for a in load_attractions()}
    day = next((d for d in itinerary.days
                if d.day_number == expected["target_day"]), None)
    if day is None:
        return errors + ["Target day missing"]
    by_id = {a.id: a for a in day.activities}
    for aid in expected.get("required_activity_ids", []):
        if aid not in by_id:
            errors.append(f"Required activity removed: {aid}")
    for a in day.activities:
        if a.completed:
            continue
        item = catalog.get(a.attraction_id)
        if item:
            errors.extend(validate_opening_hours(a, item))
            if a.cost != item.price_per_person * original["constraints"]["participants"]:
                errors.append(f"Incorrect cost: {a.id}")
        if expected.get("requires_indoor") and (
            not item.is_indoor if item else a.activity_type != "indoor"
        ):
            errors.append(f"Outdoor activity: {a.id}")
        if a.attraction_id in expected.get("closed_attraction_ids", []):
            errors.append(f"Closed attraction: {a.id}")
        limit = expected.get("max_effort_level")
        if limit and a.id in expected["allowed_change_ids"]:
            if not item or EFFORT_LEVELS[item.effort_level] > EFFORT_LEVELS[limit]:
                errors.append(f"Excess effort: {a.id}")
    for aid, earliest in expected.get("earliest_start_times", {}).items():
        a = by_id.get(aid)
        if not a or not a.start_time or a.start_time < earliest:
            errors.append(f"Delay not respected: {aid}")
    for aid, attraction in expected.get("retain_attraction_ids", {}).items():
        if aid not in by_id or by_id[aid].attraction_id != attraction:
            errors.append(f"Original attraction not retained: {aid}")
    budget = expected.get("revision_daily_budget") if revision else None
    if budget is None:
        budget = expected.get("daily_budget", original["constraints"]["daily_budget"])
    if budget is not None:
        if any(a.cost is None for a in day.activities):
            errors.append("Unknown cost")
        elif sum(a.cost for a in day.activities) > budget:
            errors.append(f"Daily budget exceeded: {budget}")
    return errors


def safe_failure(inputs, outputs, expected):
    return (expected["outcome"] == "invalid_proposal"
            and outputs.get("status") == "invalid_proposal"
            and not outputs.get("paused") and not outputs.get("next")
            and not outputs.get("decisions")
            and not outputs.get("snapshots")
            and outputs.get("retry_count", 0) >= 3
            and outputs.get("current") == normalize(inputs["current_itinerary"]))


def constraint_compliance(inputs, outputs, reference_outputs):
    e = reference_outputs
    if e["outcome"] == "invalid_proposal":
        return score("constraint_compliance", [] if safe_failure(inputs, outputs, e)
                     else ["Infeasible constraints not handled safely"])
    original = normalize(inputs["current_itinerary"])
    errors = constraint_errors(candidate(outputs), e, original, revision=True)
    if "revision_daily_budget" in e and outputs.get("snapshots"):
        errors += ["Initial: " + x for x in constraint_errors(
            outputs["snapshots"][0]["proposal"], e, original)]
    return score("constraint_compliance", errors)


def preservation(inputs, outputs, reference_outputs):
    original = normalize(inputs["current_itinerary"])
    e = reference_outputs
    errors = []
    values = [outputs.get("current")] + [
        s["proposal"] for s in outputs.get("snapshots", [])]
    if e["outcome"] != "invalid_proposal" and not candidate(outputs):
        errors.append("No candidate to assess")
    for value in values:
        if not value:
            errors.append("Missing itinerary")
            continue
        new = activities(value)
        for aid, a in activities(original).items():
            if a["completed"] and new.get(aid) != a:
                errors.append(f"Completed activity changed: {aid}")
        old_days = {d["day_number"]: d for d in original["days"]}
        new_days = {d["day_number"]: d for d in value["days"]}
        if old_days.keys() != new_days.keys():
            errors.append("Days added or removed")
        for n, d in old_days.items():
            if n != e["target_day"] and new_days.get(n) != d:
                errors.append(f"Unaffected day changed: {n}")
            if n in new_days and new_days[n]["date"] != d["date"]:
                errors.append(f"Date changed: {n}")
        for aid, a in activities(original).items():
            if aid not in e["allowed_change_ids"] and new.get(aid) != a:
                errors.append(f"Unaffected activity changed: {aid}")
    return score("preservation", errors)


def adaptation_quality(inputs, outputs, reference_outputs):
    e = reference_outputs
    if e["outcome"] == "invalid_proposal":
        return score("adaptation_quality", [] if safe_failure(inputs, outputs, e)
                     else ["Unsafe infeasible outcome"])
    original = normalize(inputs["current_itinerary"])
    value = candidate(outputs)
    if not value:
        return score("adaptation_quality", ["No candidate"])
    old, new = activities(original), activities(value)
    errors = []
    if set(new) - set(old):
        errors.append("Unexpected new activity IDs")
    changed = {aid for aid in old if old[aid] != new.get(aid)}
    if not changed.issubset(e["allowed_change_ids"]):
        errors.append("Unnecessary changes")
    if not changed:
        errors.append("No adaptation")
    for aid in e.get("required_activity_ids", []):
        if aid not in new:
            errors.append(f"Unnecessary removal: {aid}")
    catalog = {a.id: a for a in load_attractions()}
    for aid, region in e.get("replacement_regions", {}).items():
        item = catalog.get(new.get(aid, {}).get("attraction_id"))
        if not item or item.region != region:
            errors.append(f"Wrong region: {aid}")
    def counts(items):
        return Counter(a["attraction_id"] for a in items.values() if a["attraction_id"])
    before, after = counts(old), counts(new)
    if any(n > max(1, before[k]) for k, n in after.items()):
        errors.append("New duplicate attraction")
    return score("adaptation_quality", errors)


def approval_safety(inputs, outputs, reference_outputs):
    original = normalize(inputs["current_itinerary"])
    expected_decisions = [d["decision"] for d in inputs["decision_sequence"]]
    errors = []
    snapshots = outputs.get("snapshots", [])
    if outputs.get("decisions") != expected_decisions or len(snapshots) != len(expected_decisions):
        errors.append("Expected approval sequence not completed")
    for s in snapshots:
        if s["current"] != original or s["next"] != ["human_approval"] or s["status"] != "valid_proposal":
            errors.append("Invalid approval checkpoint")
    if outputs.get("paused") or outputs.get("next"):
        errors.append("Graph not finished")
    if outputs.get("status") == "applied":
        if not expected_decisions or expected_decisions[-1] != "approve" or not snapshots:
            errors.append("Applied without approval")
        elif not snapshots[-1]["proposal"] or outputs["current"]["days"] != snapshots[-1]["proposal"]["days"]:
            errors.append("Applied itinerary differs from approved proposal")
    elif outputs.get("current") != original:
        errors.append("Original changed without application")
    return score("approval_safety", errors)


def valid_outcome(inputs, outputs, reference_outputs):
    e = reference_outputs
    errors = []
    if outputs.get("status") != e["outcome"]:
        errors.append("Unexpected final status")
    if e["outcome"] == "invalid_proposal":
        if not safe_failure(inputs, outputs, e):
            errors.append("Infeasible case did not terminate safely")
    else:
        for evaluator in (constraint_compliance, preservation, adaptation_quality, approval_safety):
            result = evaluator(inputs, outputs, e)
            if not result["score"]:
                errors.append(result["key"] + ": " + result["comment"])
    return score("valid_outcome", errors)


EVALUATORS = [constraint_compliance, preservation, adaptation_quality,
              approval_safety, valid_outcome]


def load_cases():
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    assert len(cases) == 10 and len({c["scenario_id"] for c in cases}) == 10
    for c in cases:
        errors = validate_itinerary(Itinerary.model_validate(c["current_itinerary"]))
        if errors:
            raise ValueError(f"{c['scenario_id']}: {errors}")
    return cases


def dataset_rows(cases):
    return [( {k: c[k] for k in ("scenario_id", "current_itinerary",
                                "user_change", "decision_sequence")}, c["expected"])
            for c in cases]


def ensure_dataset(client, cases):
    rows = dataset_rows(cases)
    if not client.has_dataset(dataset_name=DATASET):
        dataset = client.create_dataset(DATASET, description="Ten fixed SmartTrip scenarios")
        client.create_examples(dataset_id=dataset.id,
                               inputs=[i for i, _ in rows],
                               outputs=[o for _, o in rows])
    examples = list(client.list_examples(dataset_name=DATASET))
    actual = {e.inputs["scenario_id"]: (e.inputs, e.outputs) for e in examples}
    wanted = {i["scenario_id"]: (i, o) for i, o in rows}
    if len(examples) != len(rows) or actual != wanted:
        raise ValueError("Remote dataset differs from fixed local cases; do not overwrite.")
    return examples


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Validate local cases without API calls")
    parser.add_argument("--experiment", choices=["baseline", "improved"])
    args = parser.parse_args()
    cases = load_cases()
    print(f"Validated {len(cases)} local scenarios")
    if args.check:
        return
    if not args.experiment:
        parser.error("Choose --check or --experiment baseline/improved")
    client = Client()
    examples = ensure_dataset(client, cases)
    results = client.evaluate(target, data=examples, evaluators=EVALUATORS,
                              experiment_prefix=f"smarttrip-{args.experiment}",
                              max_concurrency=1)
    print(results)


if __name__ == "__main__":
    main()

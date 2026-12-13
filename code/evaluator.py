import math
from collections import defaultdict

from performance import calculate_performance
from budget_optimizer import optimize_budget
from bundle_evaluator import evaluate_bundle


class MarketingEvaluator:

    def __init__(self):
        self.results = []

    def evaluate(self, request, result, data):

        issues = []

        performance = calculate_performance(data)
        baseline = optimize_budget(data, performance)

        if baseline.get("booking_type") == "combined_reservation":

            evaluation = evaluate_bundle(
                request,
                result,
                data,
                baseline
            )

            self.results.append(evaluation)

            return evaluation

        budget = float(request["budget_usd"])

        fixed_booking = (
            baseline.get("booking_type")
            == "fixed_reservation"
        )

        metrics = {
            (
                row["ad_variant_id"],
                row["scope"]["scope_id"]
            ): row
            for row in performance
        }

        booking_candidates = {}

        if fixed_booking:

            for candidate in baseline["candidates"]:

                key = (
                    candidate["ad_variant_id"],
                    candidate["scope"]["scope_id"]
                )

                booking_candidates[key] = candidate

        scopes = {
            row["scope_id"]: row
            for row in data["scopes"]
        }

        scope_spending = defaultdict(float)
        ad_spending = defaultdict(float)

        total = 0.0

        if result["case_id"] != request["case_id"]:
            issues.append("Incorrect case ID")

        for allocation in result["allocations_json"]:

            try:

                ad_id = allocation["ad_variant_id"]
                scope_id = allocation["scope"]["scope_id"]
                amount = float(allocation["allocation_usd"])

            except (KeyError, TypeError, ValueError):

                issues.append("Invalid allocation structure")
                continue

            if not math.isfinite(amount) or amount <= 0:

                issues.append(
                    f"Invalid allocation amount: {ad_id}"
                )
                continue

            key = (ad_id, scope_id)

            total += amount
            scope_spending[scope_id] += amount
            ad_spending[key] += amount

            row = metrics.get(key)

            if row is None:

                issues.append(
                    f"Unknown ad/scope combination: {key}"
                )
                continue

            if not row.get("eligible"):

                issues.append(
                    f"Ineligible scope: {scope_id}"
                )

            if row.get("ad_source") != "campaign":

                issues.append(
                    f"Non-campaign advertisement: {ad_id}"
                )

            if fixed_booking:

                candidate = booking_candidates.get(key)

                if candidate is None:

                    issues.append(
                        f"Unsupported signed booking: {key}"
                    )
                    continue

                if not candidate["eligible"]:

                    issues.append(
                        f"Ineligible fixed booking: {key}"
                    )

                if abs(
                    amount - candidate["booking_price_usd"]
                ) > 0.01:

                    issues.append(
                        f"Incorrect full booking price: {key}"
                    )

                if candidate["projected_value"] <= 0:

                    issues.append(
                        f"Non-positive projected value: {key}"
                    )

            else:

                if row["primary"]["status"] != "confirmed":

                    issues.append(
                        f"Unconfirmed primary metric: {key}"
                    )

            secondary = row["secondary"]

            if secondary["status"] != "confirmed":

                issues.append(
                    f"Unconfirmed secondary metric: {key}"
                )

            if secondary.get("meets_limit") is not True:

                issues.append(
                    f"Secondary limit not satisfied: {key}"
                )

        if fixed_booking:

            if len(result["allocations_json"]) > 1:

                issues.append(
                    "Only one complete booking is allowed"
                )

            expected_allocations = {
                (
                    row["ad_variant_id"],
                    row["scope"]["scope_id"]
                ): float(row["allocation_usd"])
                for row in baseline["allocations"]
            }

            if set(ad_spending) != set(expected_allocations):

                issues.append(
                    "Incorrect fixed-booking selection"
                )

            for key, expected in expected_allocations.items():

                actual = ad_spending.get(key, 0)

                if abs(actual - expected) > 0.01:

                    issues.append(
                        f"Incorrect booking allocation: {key}"
                    )

        for scope_id, amount in scope_spending.items():

            scope = scopes.get(scope_id)

            if scope is None:

                issues.append(
                    f"Unknown scope: {scope_id}"
                )
                continue

            limit = scope.get("max_spend_usd")

            if limit not in (None, ""):

                if amount > float(limit) + 0.01:

                    issues.append(
                        f"Scope budget exceeded: {scope_id}"
                    )

        current_limits = {}

        for limit in sorted(
            data.get("ad_limits", []),
            key=lambda row: (
                row["effective_on"],
                row["reported_on"]
            )
        ):

            if limit["effective_on"] > request["as_of"]:
                continue

            if limit["reported_on"] > request["as_of"]:
                continue

            reason = limit.get("reason", "").lower()

            if fixed_booking:

                if "provisional" in reason:
                    continue

                if "not approved" in reason:
                    continue

            key = (
                limit["ad_id"],
                limit["scope_id"]
            )

            current_limits[key] = limit

        for key, limit in current_limits.items():

            amount = ad_spending.get(key, 0)

            maximum = limit.get("max_spend_usd")

            if maximum not in (None, ""):

                if amount > float(maximum) + 0.01:

                    issues.append(
                        f"Ad spending cap exceeded: {key}"
                    )

            capacity = limit.get("remaining_capacity")

            if capacity is not None and amount > 0:

                row = metrics.get(key)

                if row is not None:

                    if fixed_booking:

                        candidate = booking_candidates.get(key)

                        projected = (
                            candidate["projected_outcomes"]
                            if candidate is not None
                            else None
                        )

                    else:

                        spend = row.get("spend_usd")
                        outcomes = row.get("qualifying_outcomes")

                        projected = (
                            amount * outcomes / spend
                            if spend and outcomes is not None
                            else None
                        )

                    if projected is None:

                        issues.append(
                            f"Capacity cannot be verified: {key}"
                        )

                    elif projected > float(capacity) + 0.01:

                        issues.append(
                            f"Remaining capacity exceeded: {key}"
                        )

        if total > budget + 0.01:

            issues.append("Total budget exceeded")

        try:

            remaining = float(
                result["unallocated_budget_usd"]
            )

            if not math.isfinite(remaining) or remaining < 0:

                issues.append("Invalid unallocated budget")

            elif abs(total + remaining - budget) > 0.01:

                issues.append("Budget reconciliation failed")

        except (ValueError, TypeError, KeyError):

            issues.append(
                "Missing or invalid remaining budget"
            )

        seen_metrics = set()

        for decision in result["decision_metrics_json"]:

            key = (
                decision.get("ad_variant_id"),
                decision.get("scope", {}).get("scope_id")
            )

            if key in seen_metrics:

                issues.append(
                    f"Duplicate decision metric: {key}"
                )

            seen_metrics.add(key)

            actual = metrics.get(key)

            if actual is None:

                issues.append(
                    f"Unsupported decision metric: {key}"
                )
                continue

            if fixed_booking:

                candidate = booking_candidates.get(key)

                if candidate is None:

                    issues.append(
                        f"Unsupported booking metric: {key}"
                    )
                    continue

                expected_metrics = {
                    "primary": {
                        "name": request["objective"],
                        "status": "projected",
                        "value": candidate["projected_value"],
                        "unit": (
                            "USD"
                            if request["objective"] == "net_value"
                            else "count"
                        )
                    },
                    "secondary": candidate["secondary"]
                }

                try:

                    reported_spend = float(
                        decision["spend_usd"]
                    )

                    if not math.isfinite(reported_spend):

                        raise ValueError("Invalid spend")

                    if abs(
                        reported_spend
                        - candidate["booking_price_usd"]
                    ) > 0.01:

                        issues.append(
                            f"Incorrect booking spend: {key}"
                        )

                    reported_outcomes = float(
                        decision["qualifying_outcomes"]
                    )

                    if (
                        not math.isfinite(reported_outcomes)
                        or reported_outcomes
                        != candidate["projected_outcomes"]
                    ):

                        issues.append(
                            f"Incorrect projected outcomes: {key}"
                        )

                except (KeyError, ValueError, TypeError):

                    issues.append(
                        f"Invalid booking projection: {key}"
                    )

            else:

                expected_metrics = actual

            for metric_type in ("primary", "secondary"):

                predicted = decision.get(metric_type, {})
                expected = expected_metrics[metric_type]

                if predicted.get("status") != expected.get("status"):

                    issues.append(
                        f"Incorrect {metric_type} status: {key}"
                    )

                expected_value = expected.get("value")
                predicted_value = predicted.get("value")

                if expected_value is None:

                    if predicted_value is not None:

                        issues.append(
                            f"Expected null {metric_type}: {key}"
                        )

                else:

                    try:

                        value = float(predicted_value)

                        if not math.isfinite(value):

                            raise ValueError("Non-finite metric")

                        if abs(
                            value - float(expected_value)
                        ) > 0.05:

                            issues.append(
                                f"Incorrect {metric_type} value: {key}"
                            )

                    except (TypeError, ValueError):

                        issues.append(
                            f"Invalid {metric_type} value: {key}"
                        )

                if metric_type == "secondary":

                    if predicted.get("meets_limit") != expected.get(
                        "meets_limit"
                    ):

                        issues.append(
                            f"Incorrect secondary verdict: {key}"
                        )

        if fixed_booking:

            missing = set(booking_candidates) - seen_metrics

            for key in sorted(missing):

                issues.append(
                    f"Missing booking candidate metrics: {key}"
                )

            evidence_ids = {
                row.get("source_id")
                for row in result.get("evidence_refs_json", [])
            }

            for candidate in booking_candidates.values():

                if candidate["source_id"] not in evidence_ids:

                    issues.append(
                        "Missing signed booking evidence: "
                        + candidate["source_id"]
                    )

            if len(booking_candidates) < 2:

                issues.append(
                    "Insufficient evidence for booking alternatives"
                )

        if not result.get("evidence_refs_json"):

            issues.append("Missing evidence references")

        if not result.get("rationale", "").strip():

            issues.append("Missing rationale")

        comparison_ids = {
            row["comparison_id"]
            for row in data.get("comparisons", [])
        }

        for comparison in result["comparisons_json"]:

            status = comparison.get("status")

            if status == "analyzed":

                if comparison.get("comparison_id") not in comparison_ids:

                    issues.append(
                        "Unknown completed comparison"
                    )

                if len(comparison.get("arms", [])) < 2:

                    issues.append(
                        "Completed comparison requires both arms"
                    )

                if not comparison.get("finding"):

                    issues.append(
                        "Missing comparison finding"
                    )

            elif status == "proposed":

                if len(comparison.get("arms", [])) < 2:

                    issues.append(
                        "Proposed test requires two arms"
                    )

                if not comparison.get("decision_rule"):

                    issues.append(
                        "Missing experiment decision rule"
                    )

            else:

                issues.append(
                    "Invalid comparison status"
                )

        issues = list(dict.fromkeys(issues))

        evaluation = {
            "case_id": request["case_id"],
            "verdict": "PASS" if not issues else "FAIL",
            "score": max(0, 100 - 10 * len(issues)),
            "allocated_budget_usd": round(total, 2),
            "baseline_allocated_budget_usd": baseline[
                "allocated_budget_usd"
            ],
            "issues": issues
        }

        self.results.append(evaluation)

        return evaluation


if __name__ == "__main__":

    import json
    from pathlib import Path

    from data_loader import DataLoader
    from decision_corrector import DecisionCorrector

    root = Path(__file__).resolve().parent.parent

    trace_path = (
        root / "code" / "evaluation" /
        "traces" / "case_59.json"
    )

    with trace_path.open(encoding="utf-8") as file:

        trace = json.load(file)

    request = trace["request"]

    loader = DataLoader()
    data = loader.get_case_data(request)

    corrected = DecisionCorrector().correct(
        request,
        trace["agent_response"],
        data
    )

    evaluator = MarketingEvaluator()

    evaluation = evaluator.evaluate(
        request,
        corrected,
        data
    )

    print(json.dumps(
        evaluation,
        indent=2,
        ensure_ascii=False
    ))

    print("\nEVALUATOR TEST COMPLETED")
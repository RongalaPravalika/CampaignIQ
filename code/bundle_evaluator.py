import math
from collections import defaultdict


def evaluate_bundle(request, result, data, baseline):

    issues = []

    budget = float(request["budget_usd"])

    plan = baseline["selected_plan"]

    market_limit = baseline["market_limit_pct"]
    combined_limit = baseline["combined_limit_pct"]

    def close(actual, expected, tolerance=0.01):

        if expected is None:
            return actual is None

        try:
            actual = float(actual)

            return (
                math.isfinite(actual)
                and abs(actual - expected) <= tolerance
            )

        except (TypeError, ValueError):
            return False

    if result.get("case_id") != request["case_id"]:
        issues.append("Incorrect case ID")

    expected_legs = {
        (
            leg["ad_variant_id"],
            leg["scope"]["scope_id"]
        ): leg
        for leg in plan["legs"]
    }

    scopes = {
        row["scope_id"]: row
        for row in data["scopes"]
    }

    ads = {
        row["ad_id"]: row
        for row in data["ads"]
    }

    actual_allocations = {}

    scope_spending = defaultdict(float)

    total = 0.0

    for allocation in result.get("allocations_json", []):

        try:

            key = (
                allocation["ad_variant_id"],
                allocation["scope"]["scope_id"]
            )

            amount = float(
                allocation["allocation_usd"]
            )

        except (KeyError, TypeError, ValueError):

            issues.append("Invalid allocation structure")
            continue

        if not math.isfinite(amount) or amount <= 0:

            issues.append(
                f"Invalid allocation amount: {key}"
            )
            continue

        if key in actual_allocations:

            issues.append(
                f"Duplicate reservation: {key}"
            )

        actual_allocations[key] = (
            actual_allocations.get(key, 0) + amount
        )

        total += amount

        scope_spending[key[1]] += amount

        scope = scopes.get(key[1])
        ad = ads.get(key[0])

        if (
            scope is None
            or str(scope.get("eligible")).lower()
            not in {"1", "true", "yes", "1.0"}
        ):

            issues.append(
                f"Ineligible scope: {key[1]}"
            )

        if (
            ad is None
            or ad.get("ad_source") != "campaign"
            or ad.get("campaign_id")
            != request["campaign_id"]
        ):

            issues.append(
                f"Invalid campaign advertisement: {key[0]}"
            )

        if key not in expected_legs:

            issues.append(
                f"Unsupported reservation: {key}"
            )

    if set(actual_allocations) != set(expected_legs):

        issues.append(
            "Incorrect booking combination"
        )

    for key, leg in expected_legs.items():

        if not close(
            actual_allocations.get(key),
            leg["price"]
        ):

            issues.append(
                f"Incorrect indivisible booking price: {key}"
            )

    for scope_id, amount in scope_spending.items():

        scope = scopes.get(scope_id, {})

        cap = scope.get("max_spend_usd")

        if cap is not None and amount > float(cap) + 0.01:

            issues.append(
                f"Scope spending cap exceeded: {scope_id}"
            )

    current_limits = {}

    for record in sorted(
        data.get("ad_limits", []),
        key=lambda row: (
            row["effective_on"],
            row["reported_on"]
        )
    ):

        if record["effective_on"] > request["as_of"]:
            continue

        if record["reported_on"] > request["as_of"]:
            continue

        reason = str(
            record.get("reason") or ""
        ).lower()

        if (
            "provisional" in reason
            or "not approved" in reason
        ):
            continue

        key = (
            record["ad_id"],
            record["scope_id"]
        )

        current_limits[key] = record

    for key, amount in actual_allocations.items():

        record = current_limits.get(key)

        if record is None:
            continue

        cap = record.get("max_spend_usd")

        if cap is not None and amount > float(cap) + 0.01:

            issues.append(
                f"Ad spending cap exceeded: {key}"
            )

        capacity = record.get("remaining_capacity")

        leg = expected_legs.get(key)

        if (
            capacity is not None
            and leg is not None
            and leg["orders"] > float(capacity)
        ):

            issues.append(
                f"Remaining capacity exceeded: {key}"
            )

    if total > budget + 0.01:

        issues.append("Total budget exceeded")

    remaining = result.get(
        "unallocated_budget_usd"
    )

    if not close(remaining, budget - total):

        issues.append(
            "Budget reconciliation failed"
        )

    try:

        if float(remaining) < 0:

            issues.append(
                "Negative unallocated budget"
            )

    except (TypeError, ValueError):

        issues.append(
            "Invalid unallocated budget"
        )

    total_installs = 0
    total_uninstalls = 0
    total_orders = 0

    funded_markets = set()

    for key in actual_allocations:

        leg = expected_legs.get(key)

        if leg is None:
            continue

        market = leg["market"].lower()

        if market in funded_markets:

            issues.append(
                f"Overlapping market reservation: {market}"
            )

        funded_markets.add(market)

        total_installs += leg["installs"]
        total_uninstalls += leg["uninstalls"]
        total_orders += leg["orders"]

        if leg["installs"] <= 0:

            issues.append(
                f"Invalid projected installs: {key}"
            )
            continue

        market_rate = (
            100 * leg["uninstalls"]
            / leg["installs"]
        )

        if (
            market_limit is not None
            and market_rate > market_limit + 1e-8
        ):

            issues.append(
                f"Market uninstall cap exceeded: {market}"
            )

    combined_rate = (
        100 * total_uninstalls / total_installs
        if total_installs else None
    )

    if (
        combined_rate is not None
        and combined_rate > combined_limit + 1e-8
    ):

        issues.append(
            "Combined uninstall limit exceeded"
        )

    if total_orders != plan["projected_orders"]:

        issues.append(
            "Incorrect projected rollout outcomes"
        )

    seen_metrics = set()

    for decision in result.get(
        "decision_metrics_json", []
    ):

        key = (
            decision.get("ad_variant_id"),
            decision.get("scope", {}).get("scope_id")
        )

        if key in seen_metrics:

            issues.append(
                f"Duplicate decision metric: {key}"
            )

        seen_metrics.add(key)

        leg = expected_legs.get(key)

        if leg is None:

            issues.append(
                f"Unsupported projected metric: {key}"
            )
            continue

        if not close(
            decision.get("spend_usd"),
            leg["price"]
        ):

            issues.append(
                f"Incorrect projected spend: {key}"
            )

        if not close(
            decision.get("qualifying_outcomes"),
            leg["orders"],
            0
        ):

            issues.append(
                f"Incorrect projected outcomes: {key}"
            )

        primary = decision.get("primary", {})
        secondary = decision.get("secondary", {})

        if primary.get("name") != request["objective"]:

            issues.append(
                f"Incorrect primary metric name: {key}"
            )

        if primary.get("status") != "projected":

            issues.append(
                f"Incorrect primary metric status: {key}"
            )

        if primary.get("unit") != "count":

            issues.append(
                f"Incorrect primary metric unit: {key}"
            )

        if not close(
            primary.get("value"),
            leg["orders"],
            0
        ):

            issues.append(
                f"Incorrect primary metric value: {key}"
            )

        if secondary.get("name") != request["secondary_metric"]:

            issues.append(
                f"Incorrect secondary metric name: {key}"
            )

        if secondary.get("status") != "projected":

            issues.append(
                f"Incorrect secondary metric status: {key}"
            )

        if secondary.get("unit") != "percent":

            issues.append(
                f"Incorrect secondary metric unit: {key}"
            )

        rate = (
            100 * leg["uninstalls"]
            / leg["installs"]
        )

        if not close(
            secondary.get("value"),
            rate,
            0.05
        ):

            issues.append(
                f"Incorrect projected uninstall rate: {key}"
            )

        if not close(
            secondary.get("limit"),
            market_limit
        ):

            issues.append(
                f"Incorrect market limit: {key}"
            )

        if secondary.get("operator") != "<=":

            issues.append(
                f"Incorrect secondary operator: {key}"
            )

        expected_verdict = (
            rate <= market_limit
            if market_limit is not None
            else None
        )

        if secondary.get("meets_limit") is not expected_verdict:

            issues.append(
                f"Incorrect secondary verdict: {key}"
            )

    for key in set(expected_legs) - seen_metrics:

        issues.append(
            f"Missing projected metric: {key}"
        )

    evidence_ids = {
        row.get("source_id")
        for row in result.get("evidence_refs_json", [])
    }

    for evidence in baseline["evidence"]:

        if evidence["source_id"] not in evidence_ids:

            issues.append(
                "Missing booking evidence: "
                + evidence["source_id"]
            )

    if expected_legs and not evidence_ids:

        issues.append("Missing evidence references")

    if not result.get("rationale", "").strip():

        issues.append("Missing rationale")

    if result.get("comparisons_json"):

        issues.append(
            "Unexpected experiment claims in fixed booking analysis"
        )

    issues = list(dict.fromkeys(issues))

    return {
        "case_id": request["case_id"],

        "verdict": "PASS" if not issues else "FAIL",

        "score": max(
            0,
            100 - 10 * len(issues)
        ),

        "allocated_budget_usd": round(total, 2),

        "baseline_allocated_budget_usd":
            baseline["allocated_budget_usd"],

        "issues": issues
    }
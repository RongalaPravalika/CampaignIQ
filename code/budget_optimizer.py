import math

from booking_optimizer import calculate_bookings
from bundle_optimizer import calculate_bundle
from data_loader import DataLoader
from performance import (
    calculate_performance,
    get_qualified_ads,
    number
)


def optimize_budget(data, performance):
    bundle_plan = calculate_bundle(data, performance)

    if bundle_plan is not None:
        return bundle_plan

    booking_plan = calculate_bookings(
        data,
        performance
    )

    if booking_plan is not None:

        booking_plan["scope_remaining"] = {}

        booking_plan["evidence"] = [
            {
                "source_id": candidate["source_id"],
                "detail": (
                    f"Signed booking price: "
                    f"${candidate['booking_price_usd']}; "
                    f"projected outcomes: "
                    f"{candidate['projected_outcomes']}; "
                    f"projected objective value: "
                    f"{candidate['projected_value']}"
                )
            }
            for candidate in booking_plan["candidates"]
        ]

        return booking_plan

    request = data["request"]
    budget = number(request["budget_usd"])
    remaining = budget
    objective = request["objective"]

    scopes = {
        s["scope_id"]: s
        for s in data["scopes"]
    }

    scope_remaining = {}

    for scope_id, scope in scopes.items():

        scope_remaining[scope_id] = (
            max(
                0.0,
                number(
                    scope.get("max_spend_usd"),
                    0.0
                )
            )
            if scope["eligible"] == 1
            else 0
        )

    ad_limits = {}

    for row in sorted(
        data["ad_limits"],
        key=lambda x: (
            x["effective_on"],
            x["reported_on"]
        )
    ):

        key = (
            row["scope_id"],
            row["ad_id"]
        )

        ad_limits[key] = row

    qualified = get_qualified_ads(performance)

    candidates = []

    for row in qualified:

        ad_id = row["ad_variant_id"]
        scope_id = row["scope"]["scope_id"]

        spend = row["spend_usd"]
        outcomes = row["qualifying_outcomes"]

        if not spend or not outcomes:
            continue

        efficiency = outcomes / spend

        if objective == "net_value":

            value = row["primary"]["value"]

            if value is None or value <= 0:
                continue

            score = value / spend

        else:

            score = efficiency

        limit_record = ad_limits.get(
            (scope_id, ad_id),
            {}
        )

        ad_cap = number(
            limit_record.get("max_spend_usd"),
            math.inf
        )

        capacity = limit_record.get(
            "remaining_capacity"
        )

        if capacity is not None:

            capacity = max(
                0,
                number(capacity)
            )

            capacity_budget = (
                capacity / efficiency
            )

            ad_cap = min(
                ad_cap,
                capacity_budget
            )

        candidates.append({
            "ad_id": ad_id,
            "scope_id": scope_id,
            "score": score,
            "ad_cap": max(0, ad_cap),
            "efficiency": efficiency,
            "limit_record": limit_record
        })

    candidates.sort(
        key=lambda x: (
            -x["score"],
            x["scope_id"],
            x["ad_id"]
        )
    )

    allocations = []
    evidence = []

    for candidate in candidates:

        if remaining <= 0:
            break

        ad_id = candidate["ad_id"]
        scope_id = candidate["scope_id"]

        available = min(
            remaining,
            scope_remaining.get(scope_id, 0),
            candidate["ad_cap"]
        )

        amount = math.floor(
            available * 100 + 1e-8
        ) / 100

        if amount <= 0:
            continue

        allocations.append({
            "ad_variant_id": ad_id,
            "scope": {
                "scope_id": scope_id
            },
            "allocation_usd": amount
        })

        remaining = round(
            remaining - amount,
            2
        )

        scope_remaining[scope_id] = round(
            scope_remaining[scope_id] - amount,
            2
        )

        evidence.append({
            "source_id": scope_id,
            "detail": (
                f"Eligible scope with spending cap "
                f"${scopes[scope_id]['max_spend_usd']}"
            )
        })

        limit_record = candidate["limit_record"]

        if limit_record:

            evidence.append({
                "source_id": limit_record["limit_id"],
                "detail": (
                    f"Advertisement spending limit: "
                    f"{limit_record.get('max_spend_usd')}. "
                    f"{limit_record.get('reason', '')}"
                )
            })

    return {
        "allocations": allocations,
        "allocated_budget_usd": round(
            budget - remaining,
            2
        ),
        "unallocated_budget_usd": round(
            remaining,
            2
        ),
        "scope_remaining": scope_remaining,
        "evidence": evidence
    }


if __name__ == "__main__":

    loader = DataLoader()

    request = loader.load_requests(
        sample=True
    )[0]

    data = loader.get_case_data(request)

    performance = calculate_performance(data)

    result = optimize_budget(
        data,
        performance
    )

    print("Case:", request["case_id"])
    print("Total budget:", request["budget_usd"])

    print("\nRecommended allocations:")

    for allocation in result["allocations"]:

        print(
            allocation["ad_variant_id"],
            allocation["scope"]["scope_id"],
            "$",
            allocation["allocation_usd"]
        )

    print(
        "\nAllocated budget:",
        result["allocated_budget_usd"]
    )

    print(
        "\nUnallocated budget:",
        result["unallocated_budget_usd"]
    )

    print("\nBUDGET OPTIMIZER SUCCESSFUL")
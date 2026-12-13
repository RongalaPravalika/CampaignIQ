import re
import math
from decimal import Decimal, ROUND_FLOOR


def is_fixed_booking(request):
    question = request.get("question", "").lower()

    return (
        "reservations are full-budget alternatives" in question
        or "book at most one complete block" in question
    )


def calculate_bookings(data, performance):

    request = data["request"]
    question = request.get("question", "").lower()
    cutoff = request["as_of"]
    budget = float(request["budget_usd"])
    objective = request["objective"]

    incentive = float(
        request.get("incentive_cost_usd") or 0
    )

    if not is_fixed_booking(request):
        return None

    limits = {}

    for record in sorted(
        data.get("ad_limits", []),
        key=lambda r: (
            r["effective_on"],
            r["reported_on"]
        )
    ):

        if record["effective_on"] > cutoff:
            continue

        if record["reported_on"] > cutoff:
            continue

        reason = record.get("reason", "").lower()

        if "not approved" in reason:
            continue

        if "provisional" in reason:
            continue

        if "signed" not in reason:
            continue

        if "booking" not in reason:
            continue

        key = (
            record["ad_id"],
            record["scope_id"]
        )

        limits[key] = record

    scopes = {
        s["scope_id"]: s
        for s in data["scopes"]
    }

    candidates = []

    for row in performance:

        ad_id = row["ad_variant_id"]
        scope_id = row["scope"]["scope_id"]
        key = (ad_id, scope_id)

        if key not in limits:
            continue

        if row.get("ad_source") != "campaign":
            continue

        record = limits[key]

        price = record.get("max_spend_usd")
        spend = row.get("spend_usd")
        outcomes = row.get("qualifying_outcomes")

        if price is None or spend is None:
            continue

        if spend <= 0 or outcomes is None:
            continue

        price = float(price)

        if price <= 0:
            continue

        projected = int(
            (
                Decimal(str(price))
                * Decimal(str(outcomes))
                / Decimal(str(spend))
            ).to_integral_value(
                rounding=ROUND_FLOOR
            )
        )

        contribution = None

        match = re.search(
            r"contribution\s+is\s+\$\s*"
            r"([\d,]+(?:\.\d+)?)",
            record.get("reason", ""),
            re.IGNORECASE
        )

        if match:
            contribution = float(
                match.group(1).replace(",", "")
            )

        if objective == "net_value":

            if contribution is None:
                continue

            if "before the per-order incentive" not in (
                record.get("reason", "").lower()
            ):
                continue

            value = round(
                projected * (
                    contribution - incentive
                ) - price,
                2
            )

        elif objective == "max_confirmed_outcomes":
            value = projected

        else:
            continue

        secondary = row["secondary"]

        scope_cap = scopes[scope_id].get(
            "max_spend_usd"
        )

        fits_scope = (
            scope_cap is None
            or price <= float(scope_cap)
        )

        capacity = record.get(
            "remaining_capacity"
        )

        fits_capacity = (
            capacity is None
            or projected <= float(capacity)
        )

        eligible = (
            row.get("eligible") is True
            and secondary["status"] == "confirmed"
            and secondary.get("meets_limit") is True
            and price <= budget
            and fits_scope
            and fits_capacity
        )

        candidates.append({
            "ad_variant_id": ad_id,
            "scope": {
                "scope_id": scope_id
            },
            "booking_price_usd": price,
            "historical_spend_usd": spend,
            "historical_outcomes": outcomes,
            "projected_outcomes": projected,
            "contribution_per_order": contribution,
            "incentive_per_order": incentive,
            "projected_value": value,
            "eligible": eligible,
            "secondary": secondary,
            "source_id": record["limit_id"]
        })

    qualified = [
        c for c in candidates
        if c["eligible"]
        and c["projected_value"] > 0
    ]

    qualified.sort(
        key=lambda c: (
            -c["projected_value"],
            c["booking_price_usd"],
            c["ad_variant_id"]
        )
    )

    allocations = []

    if qualified:

        best = qualified[0]

        allocations.append({
            "ad_variant_id": best["ad_variant_id"],
            "scope": best["scope"],
            "allocation_usd": best[
                "booking_price_usd"
            ]
        })

    allocated = sum(
        a["allocation_usd"]
        for a in allocations
    )

    return {
        "booking_type": "fixed_reservation",
        "candidates": candidates,
        "allocations": allocations,
        "allocated_budget_usd": round(
            allocated, 2
        ),
        "unallocated_budget_usd": round(
            budget - allocated, 2
        )
    }


if __name__ == "__main__":

    import json

    from data_loader import DataLoader
    from performance import calculate_performance

    loader = DataLoader()

    for request in loader.load_requests():

        if not is_fixed_booking(request):
            continue

        data = loader.get_case_data(request)

        performance = calculate_performance(data)

        result = calculate_bookings(
            data,
            performance
        )

        print("\nCASE:", request["case_id"])

        print(json.dumps(
            result,
            indent=2,
            ensure_ascii=False
        ))

    print("\nBOOKING CALCULATION COMPLETED")
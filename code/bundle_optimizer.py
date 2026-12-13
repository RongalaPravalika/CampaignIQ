import re
from itertools import combinations
from collections import defaultdict


def is_bundle_booking(request):

    question = request.get("question", "").lower()

    return (
        "fixed booking options" in question
        and "two-market bundle" in question
        and "cannot be prorated" in question
    )


def calculate_bundle(data, performance):

    request = data["request"]

    if not is_bundle_booking(request):
        return None

    question = request["question"]
    budget = float(request["budget_usd"])
    cutoff = request["as_of"]
    combined_limit = float(request["secondary_limit_pct"])

    market_match = re.search(
        r"(\d+(?:\.\d+)?)%\s+uninstall cap "
        r"in every funded market",
        question,
        re.IGNORECASE
    )

    market_limit = (
        float(market_match.group(1))
        if market_match else None
    )

    standalone_pattern = (
        r"spend\s+\$(\d+(?:\.\d+)?)"
        r"\s+on\s+(ad_\d+)"
        r"\s+in\s+([A-Za-z ]+?)"
        r"\s+for\s+(\d+)\s+qualifying orders"
        r"\s+from\s+(\d+)\s+installs"
        r"\s+with\s+(\d+)\s+expected uninstalls?"
    )

    standalone_matches = re.findall(
        standalone_pattern,
        question,
        re.IGNORECASE
    )

    bundle_pattern = (
        r"(?:spend\s+|and\s+)\$(\d+(?:\.\d+)?)"
        r"\s+on\s+([A-Za-z ]+?)\s+(ad_\d+)"
        r"\s+for\s+(\d+)"
    )

    bundle_matches = re.findall(
        bundle_pattern,
        question,
        re.IGNORECASE
    )

    count_matches = re.findall(
        r"(\d+)\s*(?:uninstalls?)?\s+from\s+"
        r"(\d+)\s+([A-Za-z ]+?)\s+installs",
        question,
        re.IGNORECASE
    )

    if (
        len(standalone_matches) != 2
        or len(bundle_matches) != 2
        or len(count_matches) != 2
    ):
        raise ValueError(
            f"Unable to parse signed booking terms "
            f"for {request['case_id']}. "
            f"Standalone: {standalone_matches}; "
            f"Bundle: {bundle_matches}; "
            f"Counts: {count_matches}"
        )
    scopes = {
        row["scope_id"]: row
        for row in data["scopes"]
    }

    limits = {}

    for row in sorted(
        data.get("ad_limits", []),
        key=lambda r: (
            r["effective_on"],
            r["reported_on"]
        )
    ):

        if row["effective_on"] > cutoff:
            continue

        if row["reported_on"] > cutoff:
            continue

        reason = str(
            row.get("reason") or ""
        ).lower()

        if "provisional" in reason:
            continue

        if "not approved" in reason:
            continue

        key = (
            row["ad_id"],
            row["scope_id"]
        )

        limits[key] = row

    def create_leg(
        market, ad_id, price,
        orders, installs, uninstalls
    ):

        market = market.strip()

        matches = [
            row for row in performance
            if row["ad_variant_id"] == ad_id
            and row.get("region", "").lower()
            == market.lower()
            and row.get("eligible") is True
            and row.get("ad_source") == "campaign"
        ]

        if len(matches) != 1:

            raise ValueError(
                f"Ambiguous or unavailable scope: "
                f"{market}, {ad_id}"
            )

        scope_id = matches[0]["scope"]["scope_id"]

        price = float(price)
        orders = int(orders)
        installs = int(installs)
        uninstalls = int(uninstalls)

        if (
            price <= 0
            or installs <= 0
            or not 0 <= uninstalls <= installs
            or not 0 <= orders <= installs
        ):
            raise ValueError("Invalid booking counts")

        return {
            "market": market,
            "ad_variant_id": ad_id,
            "scope": {
                "scope_id": scope_id
            },
            "price": price,
            "orders": orders,
            "installs": installs,
            "uninstalls": uninstalls,
            "uninstall_rate": (
                100 * uninstalls / installs
            )
        }

    options = []

    for match in standalone_matches:

        price, ad_id, market, orders, installs, uninstalls = match

        leg = create_leg(
            market,
            ad_id,
            price,
            orders,
            installs,
            uninstalls
        )

        options.append({
            "name": market.strip() + " standalone",
            "legs": [leg]
        })

    bundle_counts = {
        market.strip().lower(): (
            int(installs),
            int(uninstalls)
        )
        for uninstalls, installs, market
        in count_matches
    }

    bundle_legs = []

    for price, market, ad_id, orders in bundle_matches:

        installs, uninstalls = bundle_counts[
            market.strip().lower()
        ]

        bundle_legs.append(
            create_leg(
                market,
                ad_id,
                price,
                orders,
                installs,
                uninstalls
            )
        )

    options.append({
        "name": "Two-market bundle",
        "legs": bundle_legs
    })

    evaluated = []

    for size in range(len(options) + 1):

        for selected in combinations(options, size):

            legs = [
                leg
                for option in selected
                for leg in option["legs"]
            ]

            issues = []

            markets = [
                leg["market"].lower()
                for leg in legs
            ]

            if len(markets) != len(set(markets)):

                issues.append(
                    "Overlapping reservations"
                )

            total_cost = sum(
                leg["price"] for leg in legs
            )

            total_orders = sum(
                leg["orders"] for leg in legs
            )

            total_installs = sum(
                leg["installs"] for leg in legs
            )

            total_uninstalls = sum(
                leg["uninstalls"] for leg in legs
            )

            combined_rate = (
                100 * total_uninstalls / total_installs
                if total_installs else None
            )

            if total_cost > budget:

                issues.append(
                    "Total budget exceeded"
                )

            if (
                combined_rate is not None
                and combined_rate > combined_limit
            ):

                issues.append(
                    "Combined uninstall limit exceeded"
                )

            scope_spend = defaultdict(float)
            ad_spend = defaultdict(float)
            ad_orders = defaultdict(int)

            for leg in legs:

                scope_id = leg["scope"]["scope_id"]
                ad_id = leg["ad_variant_id"]
                key = (ad_id, scope_id)

                scope_spend[scope_id] += leg["price"]
                ad_spend[key] += leg["price"]
                ad_orders[key] += leg["orders"]

                if (
                    market_limit is not None
                    and leg["uninstall_rate"] > market_limit
                ):

                    issues.append(
                        f"Market uninstall cap exceeded: "
                        f"{leg['market']}"
                    )

            for scope_id, amount in scope_spend.items():

                cap = scopes[scope_id].get(
                    "max_spend_usd"
                )

                if cap is not None and amount > float(cap):

                    issues.append(
                        f"Scope cap exceeded: {scope_id}"
                    )

            for key, amount in ad_spend.items():

                record = limits.get(key)

                if record is None:
                    continue

                cap = record.get("max_spend_usd")

                if cap is not None and amount > float(cap):

                    issues.append(
                        f"Ad cap exceeded: {key}"
                    )

                capacity = record.get(
                    "remaining_capacity"
                )

                if (
                    capacity is not None
                    and ad_orders[key] > float(capacity)
                ):

                    issues.append(
                        f"Remaining capacity exceeded: {key}"
                    )

            evaluated.append({
                "options": [
                    option["name"]
                    for option in selected
                ],
                "legs": legs,
                "total_cost": total_cost,
                "projected_orders": total_orders,
                "projected_installs": total_installs,
                "projected_uninstalls": total_uninstalls,
                "combined_uninstall_rate": combined_rate,
                "eligible": not issues,
                "issues": issues
            })

    qualified = [
        row for row in evaluated
        if row["eligible"]
    ]

    qualified.sort(
        key=lambda row: (
            -row["projected_orders"],
            row["total_cost"]
        )
    )

    best = qualified[0]

    allocations = [
        {
            "ad_variant_id": leg["ad_variant_id"],
            "scope": leg["scope"],
            "allocation_usd": leg["price"]
        }
        for leg in best["legs"]
    ]

    evidence = []

    for leg in best["legs"]:

        scope_id = leg["scope"]["scope_id"]
        key = (
            leg["ad_variant_id"],
            scope_id
        )

        evidence.append({
            "source_id": scope_id,
            "detail": (
                f"Eligible {leg['market']} scope; "
                f"scope spending cap: "
                f"{scopes[scope_id].get('max_spend_usd')}"
            )
        })

        if key in limits:

            record = limits[key]

            evidence.append({
                "source_id": record["limit_id"],
                "detail": (
                    f"Current ad spending cap: "
                    f"{record.get('max_spend_usd')}"
                )
            })

    return {
        "booking_type": "combined_reservation",
        "combined_limit_pct": combined_limit,
        "market_limit_pct": market_limit,
        "evaluated_options": evaluated,
        "selected_plan": best,
        "allocations": allocations,
        "allocated_budget_usd": round(
            best["total_cost"], 2
        ),
        "unallocated_budget_usd": round(
            budget - best["total_cost"], 2
        ),
        "scope_remaining": {},
        "evidence": evidence
    }


if __name__ == "__main__":

    import json

    from data_loader import DataLoader
    from performance import calculate_performance

    loader = DataLoader()

    for request in loader.load_requests():

        if not is_bundle_booking(request):
            continue

        data = loader.get_case_data(request)

        performance = calculate_performance(data)

        result = calculate_bundle(
            data,
            performance
        )

        print("\nCASE:", request["case_id"])

        print(json.dumps({
            "selected_plan": result["selected_plan"],
            "allocations": result["allocations"],
            "allocated_budget_usd":
                result["allocated_budget_usd"],
            "unallocated_budget_usd":
                result["unallocated_budget_usd"]
        }, indent=2))

    print("\nBUNDLE OPTIMIZATION COMPLETED")
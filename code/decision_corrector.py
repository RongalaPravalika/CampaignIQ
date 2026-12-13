import math
from copy import deepcopy
from collections import defaultdict

from performance import calculate_performance
from budget_optimizer import optimize_budget
from metric_corrector import correct_metrics
from response_corrector import correct_response


class DecisionCorrector:

    def __init__(self):
        self.corrections = []

    def correct(self, request, result, data):

        corrected = deepcopy(result)

        performance = calculate_performance(data)

        baseline = optimize_budget(
            data,
            performance
        )

        # Combined booking reservations

        if baseline.get("booking_type") == "combined_reservation":

            original_allocations = deepcopy(
                corrected["allocations_json"]
            )

            plan = baseline["selected_plan"]

            corrected["allocations_json"] = deepcopy(
                baseline["allocations"]
            )

            corrected["unallocated_budget_usd"] = (
                baseline["unallocated_budget_usd"]
            )

            metrics = []
            explanations = []

            market_limit = baseline["market_limit_pct"]
            combined_limit = baseline["combined_limit_pct"]

            for leg in plan["legs"]:

                rate = leg["uninstall_rate"]

                metrics.append({
                    "ad_variant_id": leg["ad_variant_id"],
                    "scope": deepcopy(leg["scope"]),
                    "spend_usd": leg["price"],
                    "qualifying_outcomes": leg["orders"],

                    "primary": {
                        "name": request["objective"],
                        "value": leg["orders"],
                        "unit": "count",
                        "status": "projected"
                    },

                    "secondary": {
                        "name": request["secondary_metric"],
                        "value": round(rate, 2),
                        "unit": "percent",
                        "status": "projected",
                        "operator": "<=",
                        "limit": market_limit,
                        "meets_limit": (
                            rate <= market_limit
                            if market_limit is not None
                            else None
                        )
                    }
                })

                explanations.append(
                    f"{leg['market']} "
                    f"{leg['ad_variant_id']}: "
                    f"${leg['price']:.2f}, "
                    f"{leg['orders']} projected orders, "
                    f"{leg['installs']} installs, "
                    f"{leg['uninstalls']} uninstalls, "
                    f"market rate {rate:.2f}%."
                )

            corrected["decision_metrics_json"] = metrics

            corrected["evidence_refs_json"] = deepcopy(
                baseline["evidence"]
            )

            corrected["comparisons_json"] = []

            option_details = []

            for option in baseline["evaluated_options"]:

                if not option["options"]:
                    continue

                names = " + ".join(
                    option["options"]
                )

                rate = option[
                    "combined_uninstall_rate"
                ]

                rate_text = (
                    f"{rate:.2f}%"
                    if rate is not None
                    else "not applicable"
                )

                reason = (
                    "Feasible"
                    if option["eligible"]
                    else "; ".join(option["issues"])
                )

                option_details.append(
                    f"{names}: "
                    f"${option['total_cost']:.2f}, "
                    f"{option['projected_orders']} orders, "
                    f"combined uninstall rate "
                    f"{rate_text}. {reason}."
                )

            combined_rate = plan[
                "combined_uninstall_rate"
            ]

            rate_text = (
                f"{combined_rate:.2f}%"
                if combined_rate is not None
                else "not applicable"
            )

            selected = (
                " + ".join(plan["options"])
                if plan["options"]
                else "No booking"
            )

            market_rule = (
                f"Each funded market must meet "
                f"the {market_limit}% uninstall cap."
                if market_limit is not None
                else "Only the account-wide uninstall "
                     "limit applies."
            )

            corrected["rationale"] = (
                "Signed fixed booking analysis. "
                "No partial or overlapping bookings. "
                + " ".join(option_details)
                + " Final decision: "
                + selected
                + ". "
                + " ".join(explanations)
                + f" Total projected orders: "
                  f"{plan['projected_orders']}. "
                + f"Combined projected uninstalls: "
                  f"{plan['projected_uninstalls']}/"
                  f"{plan['projected_installs']}, "
                  f"rate {rate_text}, "
                  f"account-wide limit "
                  f"{combined_limit}%. "
                + market_rule
                + f" Total allocation: "
                  f"${baseline['allocated_budget_usd']:.2f}. "
                + f"Unallocated budget: "
                  f"${baseline['unallocated_budget_usd']:.2f}."
            )

            self.corrections.append({
                "case_id": request["case_id"],

                "changes": [
                    "Validated fixed booking combinations",
                    "Applied projected rollout guardrails",
                    "Prevented overlapping reservations"
                ],

                "original_allocations":
                    original_allocations,

                "allocated_budget_usd":
                    baseline["allocated_budget_usd"],

                "unallocated_budget_usd":
                    baseline["unallocated_budget_usd"],

                "baseline_allocated_budget_usd":
                    baseline["allocated_budget_usd"]
            })

            return corrected

        # Individual fixed reservations

        if baseline.get("booking_type") == "fixed_reservation":

            original_allocations = deepcopy(
                corrected["allocations_json"]
            )

            corrected["allocations_json"] = deepcopy(
                baseline["allocations"]
            )

            corrected["unallocated_budget_usd"] = (
                baseline["unallocated_budget_usd"]
            )

            projected_metrics = []
            explanations = []

            objective = request["objective"]

            for candidate in baseline["candidates"]:

                projected_metrics.append({
                    "ad_variant_id":
                        candidate["ad_variant_id"],

                    "scope":
                        deepcopy(candidate["scope"]),

                    "spend_usd":
                        candidate["booking_price_usd"],

                    "qualifying_outcomes":
                        candidate["projected_outcomes"],

                    "primary": {
                        "name": objective,

                        "value":
                            candidate["projected_value"],

                        "unit": (
                            "USD"
                            if objective == "net_value"
                            else "count"
                        ),

                        "status": "projected"
                    },

                    "secondary": deepcopy(
                        candidate["secondary"]
                    )
                })

                explanation = (
                    f"{candidate['ad_variant_id']}: "
                    f"booking price "
                    f"${candidate['booking_price_usd']:.2f}, "
                    f"historical spend "
                    f"${candidate['historical_spend_usd']:.2f}, "
                    f"historical outcomes "
                    f"{candidate['historical_outcomes']}, "
                    f"projected outcomes "
                    f"{candidate['projected_outcomes']}, "
                    f"projected objective value "
                    f"{candidate['projected_value']}, "
                    f"eligible: {candidate['eligible']}."
                )

                if (
                    objective == "net_value"
                    and candidate.get(
                        "contribution_per_order"
                    ) is not None
                ):

                    explanation += (
                        f" Net value calculation: "
                        f"{candidate['projected_outcomes']} "
                        f"* (${candidate['contribution_per_order']:.2f} "
                        f"- ${candidate['incentive_per_order']:.2f}) "
                        f"- ${candidate['booking_price_usd']:.2f} "
                        f"= ${candidate['projected_value']:.2f}."
                    )

                secondary = candidate["secondary"]

                explanation += (
                    f" Historical secondary rate: "
                    f"{secondary.get('value')}%, "
                    f"limit: {secondary.get('limit')}%, "
                    f"passes: {secondary.get('meets_limit')}."
                )

                explanations.append(explanation)

            corrected["decision_metrics_json"] = (
                projected_metrics
            )

            existing_evidence = corrected.get(
                "evidence_refs_json", []
            )

            corrected["evidence_refs_json"] = (
                existing_evidence
                + deepcopy(baseline["evidence"])
            )

            selected = baseline["allocations"]

            if selected:

                decision = "; ".join(
                    f"Book {a['ad_variant_id']} in "
                    f"{a['scope']['scope_id']} for "
                    f"${a['allocation_usd']:.2f}"
                    for a in selected
                )

            else:

                decision = (
                    "Do not book either reservation "
                    "because no eligible positive-value "
                    "option was established."
                )

            corrected["rationale"] = (
                "Fixed reservation analysis. "
                + " ".join(explanations)
                + " Final decision: "
                + decision
                + f". Unallocated budget: "
                f"${baseline['unallocated_budget_usd']:.2f}."
            )

            self.corrections.append({
                "case_id": request["case_id"],

                "changes": [
                    "Validated indivisible booking "
                    "prices and projected metrics"
                ],

                "original_allocations":
                    original_allocations,

                "allocated_budget_usd":
                    baseline["allocated_budget_usd"],

                "unallocated_budget_usd":
                    baseline["unallocated_budget_usd"],

                "baseline_allocated_budget_usd":
                    baseline["allocated_budget_usd"]
            })

            return corrected

        # Normal budget allocation

        metrics = {
            (
                row["ad_variant_id"],
                row["scope"]["scope_id"]
            ): row
            for row in performance
        }

        scopes = {
            row["scope_id"]: row
            for row in data["scopes"]
        }

        limits = {}

        for row in data.get("ad_limits", []):

            key = (
                row["ad_id"],
                row["scope_id"]
            )

            maximum = row.get("max_spend_usd")

            if maximum not in (None, ""):

                maximum = float(maximum)

                limits[key] = min(
                    limits.get(key, math.inf),
                    maximum
                )

        budget = float(request["budget_usd"])

        remaining = budget

        scope_used = defaultdict(float)
        ad_used = defaultdict(float)

        allocations = []
        changes = []

        for allocation in result["allocations_json"]:

            ad_id = allocation["ad_variant_id"]

            scope_id = allocation["scope"]["scope_id"]

            requested = float(
                allocation["allocation_usd"]
            )

            key = (ad_id, scope_id)

            row = metrics.get(key)

            if row is None:

                changes.append(
                    f"Removed unsupported allocation {key}"
                )

                continue

            if (
                not row.get("eligible")
                or row.get("ad_source") != "campaign"
                or row["primary"]["status"] != "confirmed"
                or row["secondary"]["status"] != "confirmed"
                or row["secondary"].get(
                    "meets_limit"
                ) is not True
            ):

                changes.append(
                    f"Removed non-qualified allocation {key}"
                )

                continue

            if (
                not math.isfinite(requested)
                or requested <= 0
            ):

                changes.append(
                    f"Removed invalid amount for {key}"
                )

                continue

            scope_limit = scopes[scope_id].get(
                "max_spend_usd"
            )

            scope_limit = (
                float(scope_limit)
                if scope_limit not in (None, "")
                else math.inf
            )

            scope_available = max(
                0,
                scope_limit - scope_used[scope_id]
            )

            ad_available = max(
                0,
                limits.get(key, math.inf) - ad_used[key]
            )

            amount = min(
                requested,
                remaining,
                scope_available,
                ad_available
            )

            amount = math.floor(
                max(0, amount) * 100 + 1e-8
            ) / 100

            if amount < requested:

                changes.append(
                    f"{ad_id} in {scope_id}: "
                    f"${requested:.2f} corrected "
                    f"to ${amount:.2f}"
                )

            if amount <= 0:
                continue

            allocations.append({
                "ad_variant_id": ad_id,

                "scope": {
                    "scope_id": scope_id
                },

                "allocation_usd": amount
            })

            remaining -= amount

            scope_used[scope_id] += amount
            ad_used[key] += amount

        merged = defaultdict(float)

        for item in allocations:

            key = (
                item["ad_variant_id"],
                item["scope"]["scope_id"]
            )

            merged[key] += item["allocation_usd"]

        corrected["allocations_json"] = [
            {
                "ad_variant_id": ad_id,

                "scope": {
                    "scope_id": scope_id
                },

                "allocation_usd": round(amount, 2)
            }

            for (ad_id, scope_id), amount
            in merged.items()
        ]

        allocated = round(
            sum(
                item["allocation_usd"]
                for item in corrected["allocations_json"]
            ),
            2
        )

        corrected["unallocated_budget_usd"] = round(
            budget - allocated,
            2
        )

        if changes:

            original_rationale = corrected["rationale"]

            corrected["rationale"] = (
                "Final rollout allocation: "
                + "; ".join(
                    f"{item['ad_variant_id']} in "
                    f"{item['scope']['scope_id']}: "
                    f"${item['allocation_usd']:.2f}"
                    for item in corrected["allocations_json"]
                )

                + f". Unallocated rollout budget: "
                f"${corrected['unallocated_budget_usd']:.2f}. "

                + "Budget validation adjustments: "
                + "; ".join(changes)

                + ". Original model analysis "
                "before allocation correction: "

                + original_rationale
            )

        self.corrections.append({
            "case_id": request["case_id"],

            "changes": changes,

            "allocated_budget_usd": allocated,

            "unallocated_budget_usd": corrected[
                "unallocated_budget_usd"
            ],

            "baseline_allocated_budget_usd": baseline[
                "allocated_budget_usd"
            ]
        })

        corrected, response_changes = correct_response(
            request,
            corrected,
            data,
            performance,
            baseline
        )

        self.corrections[-1]["changes"].extend(
            response_changes
        )

        self.corrections[-1]["allocated_budget_usd"] = round(
            sum(
                item["allocation_usd"]
                for item in corrected["allocations_json"]
            ),
            2
        )

        self.corrections[-1]["unallocated_budget_usd"] = (
            corrected["unallocated_budget_usd"]
        )

        return corrected


if __name__ == "__main__":

    import json
    from pathlib import Path

    from data_loader import DataLoader

    root = Path(__file__).resolve().parent.parent

    loader = DataLoader()

    test_cases = {
        "case_01",
        "case_59",
        "case_293",
        "case_442"
    }

    requests = (
        loader.load_requests(sample=True)
        + loader.load_requests()
    )

    tested = set()

    for request in requests:

        case_id = request["case_id"]

        if case_id not in test_cases:
            continue

        if case_id in tested:
            continue

        trace_path = (
            root
            / "code"
            / "evaluation"
            / "traces"
            / f"{case_id}.json"
        )

        if not trace_path.exists():

            print(
                f"Trace unavailable: {case_id}"
            )

            continue

        with trace_path.open(
            encoding="utf-8"
        ) as file:

            trace = json.load(file)

        request = trace["request"]

        result = trace["agent_response"]

        data = loader.get_case_data(request)

        corrector = DecisionCorrector()

        corrected = corrector.correct(
            request,
            result,
            data
        )

        tested.add(case_id)

        print("\nCASE:", case_id)

        print("\nCORRECTED ALLOCATIONS:")

        print(json.dumps(
            corrected["allocations_json"],
            indent=2
        ))

        print("\nUNALLOCATED BUDGET:")

        print(
            corrected["unallocated_budget_usd"]
        )

        print("\nCORRECTED METRICS:")

        print(json.dumps(
            corrected["decision_metrics_json"],
            indent=2
        ))

        print("\nRATIONALE:")

        print(corrected["rationale"])

        print("\nCORRECTIONS:")

        print(json.dumps(
            corrector.corrections,
            indent=2
        ))

    print("\nDECISION CORRECTION COMPLETED")
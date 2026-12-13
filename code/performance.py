import re
import math

from datetime import date
from collections import defaultdict


def number(value, default=None):

    if value is None or value == "":
        return default

    try:
        result = float(value)

        if not math.isfinite(result):
            return default

        return result

    except (TypeError, ValueError):
        return default


def divide(numerator, denominator):

    if numerator is None or denominator is None:
        return None

    if denominator == 0:
        return None

    return numerator / denominator


def check_limit(value, operator, limit):

    if value is None or limit is None:
        return None

    if operator in ("<=", "â‰¤"):
        return value <= limit

    if operator in (">=", "â‰¥"):
        return value >= limit

    if operator == "<":
        return value < limit

    if operator == ">":
        return value > limit

    if operator in ("=", "=="):
        return abs(value - limit) < 1e-9

    if operator == "!=":
        return value != limit

    return None


def latest_report(reports):

    if not reports:
        return None

    return max(
        reports,
        key=lambda row: (
            str(row.get("reported_on") or ""),
            str(row.get("report_id") or "")
        )
    )


def settled(report, as_of):

    if not report:
        return False

    reported_on = str(
        report.get("reported_on") or ""
    )[:10]

    settles_on = str(
        report.get("settles_on") or ""
    )[:10]

    cutoff = str(as_of)[:10]

    if not reported_on or reported_on > cutoff:
        return False

    if settles_on and settles_on > cutoff:
        return False

    return True


def report_status(report, as_of):

    if report is None:
        return "unavailable"

    if not settled(report, as_of):
        return "pending"

    return "confirmed"


def get_signed_contribution(request, ad_id):

    question = request.get("question", "") or ""

    if not re.search(
        r"signed\s+contribution",
        question,
        re.IGNORECASE
    ):
        return None

    dates = re.findall(
        r"(?:published|effective)"
        r"(?:\s+and\s+effective)?"
        r"\s+on\s+(\d{4}-\d{2}-\d{2})",
        question,
        re.IGNORECASE
    )

    as_of = request.get("as_of", "")

    if not dates or not as_of:
        return None

    try:

        cutoff = date.fromisoformat(as_of[:10])

        for value in dates:

            if date.fromisoformat(value) > cutoff:
                return None

    except ValueError:
        return None

    pattern = (
        r"\$\s*([\d,]+(?:\.\d+)?)"
        r"\s+(?:per\s+qualifying\s+unit\s+)?"
        r"for\s+(ad_\d+)\b"
    )

    matches = re.findall(
        pattern,
        question,
        re.IGNORECASE
    )

    for amount, variant in matches:

        if variant.lower() == str(ad_id).lower():

            return float(
                amount.replace(",", "")
            )

    return None


def combined_status(statuses):

    if not statuses:
        return "unavailable"

    if all(s == "confirmed" for s in statuses):
        return "confirmed"

    if any(s == "confirmed" for s in statuses):
        return "partial_window"

    if any(s == "pending" for s in statuses):
        return "pending"

    return "unavailable"


def calculate_performance(data):

    request = data["request"]

    as_of = request["as_of"]

    objective = request.get(
        "objective",
        "cost_per_outcome"
    )

    success_event = request.get(
        "success_event",
        ""
    )

    secondary_metric = request.get(
        "secondary_metric",
        ""
    )

    secondary_operator = request.get(
        "secondary_operator",
        "<="
    )

    secondary_limit = number(
        request.get("secondary_limit_pct")
    )

    outcome_value = number(
        request.get("outcome_value_usd")
    )

    incentive_cost = number(
        request.get("incentive_cost_usd"),
        0.0
    )

    ads = {
        row["ad_id"]: row
        for row in data.get("ads", [])
    }

    scopes = {
        row["scope_id"]: row
        for row in data.get("scopes", [])
    }

    outcome_index = defaultdict(list)

    for row in data.get("outcomes", []):

        if row.get("event") != success_event:
            continue

        reported = str(
            row.get("reported_on") or ""
        )[:10]

        if reported and reported <= as_of[:10]:

            outcome_index[
                row["delivery_id"]
            ].append(row)

    secondary_index = defaultdict(list)

    for row in data.get("secondary", []):

        if row.get("metric") != secondary_metric:
            continue

        reported = str(
            row.get("reported_on") or ""
        )[:10]

        if reported and reported <= as_of[:10]:

            secondary_index[
                row["delivery_id"]
            ].append(row)

    grouped = defaultdict(list)

    for delivery in data.get("deliveries", []):

        delivery_date = str(
            delivery.get("delivery_date") or ""
        )[:10]

        if delivery_date and delivery_date > as_of[:10]:
            continue

        key = (
            delivery["ad_id"],
            delivery["scope_id"]
        )

        grouped[key].append(delivery)

    results = []

    for (ad_id, scope_id), deliveries in grouped.items():

        ad = ads.get(ad_id, {})
        scope = scopes.get(scope_id, {})

        spend = 0.0
        impressions = 0
        clicks = 0

        qualifying_outcomes = 0

        secondary_numerator = 0
        secondary_denominator = 0

        primary_statuses = []
        secondary_statuses = []

        evidence = []
        delivery_ids = []

        for delivery in deliveries:

            delivery_id = delivery["delivery_id"]

            delivery_ids.append(delivery_id)

            delivery_spend = number(
                delivery.get("spend_usd"),
                0.0
            )

            spend += delivery_spend

            impressions += int(number(
                delivery.get("impressions"),
                0
            ))

            clicks += int(number(
                delivery.get("clicks"),
                0
            ))

            evidence.append({
                "source_id": delivery_id,
                "detail": (
                    f"Observed spend: "
                    f"${delivery_spend:.2f}"
                )
            })

            candidates = outcome_index.get(
                delivery_id,
                []
            )

            final_candidates = [
                row for row in candidates
                if str(
                    row.get("stage") or ""
                ).lower() in (
                    "outcome",
                    "final",
                    "confirmed",
                    "settled",
                    "net"
                )
            ]

            if final_candidates:
                candidates = final_candidates

            question = request.get("question", "").lower()

            if "signed seven-day reconciliation" in question:

                candidates = [
                    row for row in candidates
                    if "signed seven-day reconciliation"
                    in str(
                        row.get("measurement_definition") or ""
                    ).lower()
                    and "operational dashboard"
                    not in str(
                        row.get("measurement_definition") or ""
                    ).lower()
                ]

            outcome = latest_report(candidates)

            status = report_status(
                outcome,
                as_of
            )

            if outcome:

                count = number(
                    outcome.get("count")
                )

                if status == "confirmed":

                    if count is None:
                        status = "unavailable"

                    else:
                        qualifying_outcomes += count

                evidence.append({
                    "source_id": outcome["report_id"],
                    "detail": (
                        f"{success_event}: "
                        f"{count}; status={status}"
                    )
                })

            primary_statuses.append(status)

            secondary = latest_report(
                secondary_index.get(
                    delivery_id,
                    []
                )
            )

            sec_status = report_status(
                secondary,
                as_of
            )

            if secondary:

                numerator = number(
                    secondary.get("numerator")
                )

                denominator = number(
                    secondary.get("denominator")
                )

                if sec_status == "confirmed":

                    if (
                        numerator is None
                        or denominator is None
                        or denominator <= 0
                    ):
                        sec_status = "unavailable"

                    else:

                        secondary_numerator += numerator
                        secondary_denominator += denominator

                evidence.append({
                    "source_id": secondary["report_id"],
                    "detail": (
                        f"{secondary_metric}: "
                        f"{numerator}/{denominator}; "
                        f"status={sec_status}"
                    )
                })

            secondary_statuses.append(
                sec_status
            )

        primary_status = combined_status(
            primary_statuses
        )

        secondary_status = combined_status(
            secondary_statuses
        )

        cost_per_outcome = None

        if primary_status == "confirmed":

            cost_per_outcome = divide(
                spend,
                qualifying_outcomes
            )

        primary_value = None
        primary_unit = "USD"

        signed_contribution = get_signed_contribution(
            request,
            ad_id
        )

        if primary_status == "confirmed":

            if objective == "cost_per_outcome":

                primary_value = cost_per_outcome

                if primary_value is None:
                    primary_status = "unavailable"

            elif objective == "max_confirmed_outcomes":

                primary_value = qualifying_outcomes
                primary_unit = "count"

            elif objective == "net_value":

                if signed_contribution is not None:

                    primary_value = (
                        qualifying_outcomes
                        * signed_contribution
                    )

                elif outcome_value is not None:

                    primary_value = (
                        qualifying_outcomes
                        * (outcome_value - incentive_cost)
                        - spend
                    )

                else:

                    primary_value = None
                    primary_status = "unavailable"

            else:

                primary_value = None
                primary_status = "unavailable"

        secondary_value = None

        if secondary_status == "confirmed":

            rate = divide(
                secondary_numerator,
                secondary_denominator
            )

            if rate is not None:
                secondary_value = rate * 100

            else:
                secondary_status = "unavailable"

        meets_limit = None

        if secondary_status == "confirmed":

            meets_limit = check_limit(
                secondary_value,
                secondary_operator,
                secondary_limit
            )

        eligible = str(
            scope.get("eligible", False)
        ).lower() in (
            "true",
            "1",
            "yes",
            "1.0"
        )

        row = {
            "ad_variant_id": ad_id,

            "scope": {
                "scope_id": scope_id
            },

            "region": scope.get("region"),

            "eligible": eligible,

            "ad_source": ad.get("ad_source"),

            "spend_usd": round(spend, 2),

            "qualifying_outcomes": (
                int(qualifying_outcomes)
                if primary_statuses
                and all(
                    s == "confirmed"
                    for s in primary_statuses
                )
                and qualifying_outcomes.is_integer()
                else qualifying_outcomes
                if all(
                    s == "confirmed"
                    for s in primary_statuses
                )
                else None
            ) if isinstance(
                qualifying_outcomes, float
            ) else (
                qualifying_outcomes
                if all(
                    s == "confirmed"
                    for s in primary_statuses
                )
                else None
            ),

            "impressions": impressions,

            "clicks": clicks,

            "cost_per_outcome": (
                round(cost_per_outcome, 6)
                if cost_per_outcome is not None
                else None
            ),

            "secondary_numerator": secondary_numerator,

            "secondary_denominator": secondary_denominator,

            "primary": {
                "name": objective,
                "value": (
                    round(primary_value, 6)
                    if primary_value is not None
                    else None
                ),
                "unit": primary_unit,
                "status": primary_status
            },

            "secondary": {
                "name": secondary_metric,
                "value": (
                    round(secondary_value, 2)
                    if secondary_value is not None
                    else None
                ),
                "unit": "percent",
                "status": secondary_status,
                "operator": secondary_operator,
                "limit": secondary_limit,
                "meets_limit": meets_limit
            },

            "delivery_ids": delivery_ids,

            "evidence": evidence
        }

        if signed_contribution is not None:

            row["signed_contribution_per_unit_usd"] = (
                signed_contribution
            )

        results.append(row)

    return results


def get_qualified_ads(performance):

    qualified = []

    for row in performance:

        if not row.get("eligible"):
            continue

        if row.get("ad_source") != "campaign":
            continue

        primary = row["primary"]
        secondary = row["secondary"]

        if primary["status"] != "confirmed":
            continue

        if primary.get("value") is None:
            continue

        if secondary["status"] != "confirmed":
            continue

        if secondary.get("meets_limit") is not True:
            continue

        qualified.append(row)

    return qualified


if __name__ == "__main__":

    import json
    from data_loader import DataLoader

    loader = DataLoader()

    from pathlib import Path

    root = Path(__file__).resolve().parent.parent

    trace_path = (
        root / "code" / "evaluation" /
        "traces" / "case_36.json"
    )

    with trace_path.open(
        encoding="utf-8"
    ) as file:

        trace = json.load(file)

    request = trace["request"]

    data = loader.get_case_data(request)

    performance = calculate_performance(data)

    print("\nCALCULATED PERFORMANCE:\n")

    print(json.dumps(
        performance,
        indent=2,
        ensure_ascii=False
    ))

    print("\nQUALIFIED ADVERTISEMENTS:\n")

    print(json.dumps(
        get_qualified_ads(performance),
        indent=2,
        ensure_ascii=False
    ))

    print("\nPERFORMANCE CALCULATION COMPLETED")
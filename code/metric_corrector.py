from copy import deepcopy


def correct_metrics(result, performance):

    corrected = deepcopy(result)

    actual_metrics = {
        (
            row["ad_variant_id"],
            row["scope"]["scope_id"]
        ): row
        for row in performance
    }

    verified_metrics = []

    seen = set()

    changes = []

    for decision in corrected["decision_metrics_json"]:

        key = (
            decision.get("ad_variant_id"),
            decision.get("scope", {}).get("scope_id")
        )

        if key not in actual_metrics:

            changes.append(
                f"Removed unsupported metric: {key}"
            )

            continue

        if key in seen:

            changes.append(
                f"Removed duplicate metric: {key}"
            )

            continue

        seen.add(key)

        actual = actual_metrics[key]

        verified = {
            "ad_variant_id": actual["ad_variant_id"],
            "scope": deepcopy(actual["scope"]),
            "spend_usd": actual["spend_usd"],
            "qualifying_outcomes":
                actual["qualifying_outcomes"],
            "primary": deepcopy(actual["primary"]),
            "secondary": deepcopy(actual["secondary"])
        }

        if decision != verified:

            changes.append(
                f"Reconciled metrics with source evidence: {key}"
            )

        verified_metrics.append(verified)

    for key, actual in actual_metrics.items():

        if key in seen:
            continue

        if actual.get("ad_source") != "campaign":
            continue

        verified_metrics.append({
            "ad_variant_id": actual["ad_variant_id"],
            "scope": deepcopy(actual["scope"]),
            "spend_usd": actual["spend_usd"],
            "qualifying_outcomes":
                actual["qualifying_outcomes"],
            "primary": deepcopy(actual["primary"]),
            "secondary": deepcopy(actual["secondary"])
        })

        changes.append(
            f"Added source-backed candidate metrics: {key}"
        )

    corrected["decision_metrics_json"] = verified_metrics

    return corrected, changes
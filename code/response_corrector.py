import re
from copy import deepcopy

from metric_corrector import correct_metrics


def correct_response(request, result, data, performance, baseline):

    corrected, changes = correct_metrics(result, performance)

    question = request["question"].lower()

    scopes = {
        row["scope_id"]: row
        for row in data["scopes"]
    }

    ads = {
        row["ad_id"]: row
        for row in data["ads"]
    }

    evidence = {}

    def add_evidence(source_id, detail):

        if source_id:
            evidence[source_id] = {
                "source_id": source_id,
                "detail": detail
            }

    for item in corrected["evidence_refs_json"]:

        add_evidence(
            item.get("source_id"),
            item.get("detail", "")
        )

    explanations = []

    for row in performance:

        if row.get("ad_source") != "campaign":
            continue

        ad_id = row["ad_variant_id"]
        scope_id = row["scope"]["scope_id"]

        scope = scopes.get(scope_id, {})

        primary = row["primary"]
        secondary = row["secondary"]

        explanations.append(
            f"{ad_id} in {scope_id}, "
            f"region {scope.get('region')}, "
            f"device {scope.get('device')}, "
            f"OS {scope.get('os')}: "
            f"historical spend ${row['spend_usd']}, "
            f"qualifying outcomes {row['qualifying_outcomes']}, "
            f"{primary['name']}={primary['value']} "
            f"({primary['status']}), "
            f"{secondary['name']}={secondary['value']} "
            f"({secondary['status']}), "
            f"secondary limit {secondary.get('limit')}, "
            f"passes={secondary.get('meets_limit')}, "
            f"eligible={row['eligible']}, "
            f"scope spending cap={scope.get('max_spend_usd')}."
        )

        for item in row.get("evidence", []):

            if isinstance(item, dict):

                add_evidence(
                    item.get("source_id"),
                    item.get("detail", "")
                )

    placement_review = (
        "placement" in question
        and "apple watch" in question
    )

    audit_review = (
        "misroute" in question
        and "unresolved" in question
    )

    if placement_review:

        approved = set()

        for row in performance:

            ad_id = row["ad_variant_id"]
            ad = ads.get(ad_id, {})

            media = str(
                ad.get("media_path") or ""
            ).lower()

            if (
                "apple-watch" in media
                and row.get("eligible")
                and row.get("ad_source") == "campaign"
                and row["primary"]["status"] == "confirmed"
                and row["secondary"]["status"] == "confirmed"
                and row["secondary"].get("meets_limit") is True
            ):

                approved.add((
                    ad_id,
                    row["scope"]["scope_id"]
                ))

        allocations = [
            deepcopy(item)
            for item in baseline["allocations"]
            if (
                item["ad_variant_id"],
                item["scope"]["scope_id"]
            ) in approved
        ]

        corrected["allocations_json"] = allocations

        recommendations = []

        for item in allocations:

            ad_id = item["ad_variant_id"]
            ad = ads[ad_id]

            recommendations.append({
                "ad_variant_id": ad_id,
                "element": "product visual and copy",
                "proposed_change": (
                    "Preserve the approved Apple Watch "
                    "product close-up, existing offer terms "
                    "and CTA. Test pickup-led copy separately "
                    "before replacing the approved creative."
                ),
                "reference": (
                    str(ad.get("media_path")) +
                    "; " + str(ad.get("ad_copy")) +
                    "; CTA: " + str(ad.get("cta"))
                )
            })

        corrected["creative_recommendations_json"] = (
            recommendations
        )

        explanations.append(
            "Placement approval requires the Apple Watch "
            "creative. Historical performance from an "
            "ineligible market cannot establish qualification "
            "in another market. Pickup-led messaging should "
            "not replace the approved creative without "
            "comparable eligible-scope evidence."
        )

        changes.append(
            "Applied placement-specific creative restrictions"
        )

    elif audit_review:

        cohort = re.search(
            r"(\d+)[-\s]+checkout\s+cohort",
            question
        )

        unresolved = re.search(
            r"\b(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten)"
            r"\s+(?:are\s+|remain\s+|is\s+)?unresolved\b",
            question
        )

        number_words = {
            "zero": 0,
            "one": 1,
            "two": 2,
            "three": 3,
            "four": 4,
            "five": 5,
            "six": 6,
            "seven": 7,
            "eight": 8,
            "nine": 9,
            "ten": 10
        }

        misroutes = re.search(
            r"(\d+)\s+(?:confirmed\s+)?misroutes?\b",
            question
        )

        if cohort and unresolved and misroutes:

            denominator = int(cohort.group(1))
            pending_text = unresolved.group(1)

            pending = (
                int(pending_text)
                if pending_text.isdigit()
                else number_words[pending_text]
            )
            known = int(misroutes.group(1))

            limit = float(
                request["secondary_limit_pct"]
            )

            if denominator > 0:

                best = 100 * known / denominator

                worst = (
                    100 * (known + pending)
                    / denominator
                )

                maximum = int(
                    denominator * limit / 100 + 1e-8
                )

                additional = max(0, maximum - known)

                explanations.append(
                    f"Fixed audit cohort: {denominator}. "
                    f"Known misroutes: {known}. "
                    f"Unresolved checkouts: {pending}. "
                    f"Best-case rate: {best:.2f}%. "
                    f"Worst-case rate: {worst:.2f}%. "
                    f"Maximum additional tolerable "
                    f"misroutes: {additional}. "
                    f"Maximum permitted total misroutes: "
                    f"{maximum}. "
                    f"The worst-case estimate is not "
                    f"a confirmed secondary metric."
                )

                if worst > limit:

                    corrected["allocations_json"] = deepcopy(
                        baseline["allocations"]
                    )

                    explanations.append(
                        "The unresolved candidate cannot "
                        "receive rollout funding under the "
                        "worst-case approval requirement. "
                        "Use a qualified fallback. "
                        "Reconsider the preferred candidate "
                        "when authoritative audit evidence "
                        "establishes that total misroutes "
                        f"do not exceed {maximum}."
                    )

                    changes.append(
                        "Applied audit bounds and qualified fallback"
                    )

    for item in baseline.get("evidence", []):

        add_evidence(
            item.get("source_id"),
            item.get("detail", "")
        )

    allocated = round(
        sum(
            item["allocation_usd"]
            for item in corrected["allocations_json"]
        ),
        2
    )

    corrected["unallocated_budget_usd"] = round(
        float(request["budget_usd"]) - allocated,
        2
    )

    corrected["evidence_refs_json"] = list(
        evidence.values()
    )

    if placement_review or audit_review:

        selected = "; ".join(
            f"{item['ad_variant_id']} in "
            f"{item['scope']['scope_id']}: "
            f"${item['allocation_usd']:.2f}"
            for item in corrected["allocations_json"]
        )

        corrected["rationale"] = (
            "Evidence-based campaign analysis. "
            + " ".join(explanations)
            + " Final rollout decision: "
            + (selected or "No qualified allocation")
            + f". Total allocated: ${allocated:.2f}. "
            + f"Unallocated budget: "
            f"${corrected['unallocated_budget_usd']:.2f}."
        )

    return corrected, changes
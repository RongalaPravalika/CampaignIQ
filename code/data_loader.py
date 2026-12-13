import csv
import sqlite3
import re
from pathlib import Path
from functools import lru_cache

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "dataset"


class DataLoader:

    def __init__(self, dataset_path=DATASET):
        self.dataset = Path(dataset_path)
        self.briefs = {}
        self.load_briefs()

    def query(self, database, sql, params=()):

        path = self.dataset / f"{database}.sqlite"

        with sqlite3.connect(
            path.resolve().as_uri() + "?mode=ro",
            uri=True
        ) as conn:

            conn.row_factory = sqlite3.Row
            rows = conn.execute(sql, params).fetchall()

            return [dict(row) for row in rows]

    def load_requests(self, sample=False):

        filename = (
            "sample_marketing_requests.csv"
            if sample else "marketing_requests.csv"
        )

        with open(
            self.dataset / filename,
            encoding="utf-8-sig",
            newline=""
        ) as f:

            return list(csv.DictReader(f))

    def load_briefs(self):

        folder = self.dataset / "campaign_briefs"

        for path in folder.rglob("*.md"):

            content = path.read_text(encoding="utf-8")

            match = re.search(
                r"campaign_\d+", content
            )

            if match:

                self.briefs[match.group()] = {
                    "filename": path.name,
                    "content": content
                }

    def get_brief(self, campaign_id):

        return self.briefs.get(campaign_id, {})

    @lru_cache(maxsize=None)
    def get_ads(self, campaign_id):

        return self.query(
            "ads",
            "SELECT * FROM ads WHERE campaign_id = ?",
            (campaign_id,)
        )

    def get_scopes(self, case_id):

        return self.query(
            "case_scopes",
            "SELECT * FROM case_scopes WHERE case_id = ?",
            (case_id,)
        )

    def get_deliveries(self, scope_ids, as_of):

        if not scope_ids:
            return []

        placeholders = ",".join(
            "?" for _ in scope_ids
        )

        return self.query(
            "delivery_report",
            f"""
            SELECT * FROM delivery_report
            WHERE scope_id IN ({placeholders})
            AND delivery_date <= ?
            """,
            (*scope_ids, as_of)
        )

    def get_reports(
        self, table, delivery_ids, as_of
    ):

        allowed = {
            "outcome_reports",
            "secondary_reports",
            "ab_tests",
            "video_segment_metrics"
        }

        if table not in allowed:
            raise ValueError("Invalid report table")

        if not delivery_ids:
            return []

        placeholders = ",".join(
            "?" for _ in delivery_ids
        )

        return self.query(
            table,
            f"""
            SELECT * FROM {table}
            WHERE delivery_id IN ({placeholders})
            AND reported_on <= ?
            """,
            (*delivery_ids, as_of)
        )

    def get_ad_limits(self, scope_ids, as_of):

        if not scope_ids:
            return []

        placeholders = ",".join(
            "?" for _ in scope_ids
        )

        return self.query(
            "ad_limits",
            f"""
            SELECT * FROM ad_limits
            WHERE scope_id IN ({placeholders})
            AND effective_on <= ?
            AND reported_on <= ?
            ORDER BY effective_on, reported_on
            """,
            (*scope_ids, as_of, as_of)
        )

    def get_comparisons(self, delivery_ids, as_of):

        initial = self.get_reports(
            "ab_tests",
            delivery_ids,
            as_of
        )

        comparison_ids = sorted({
            row["comparison_id"]
            for row in initial
        })

        if not comparison_ids:
            return []

        placeholders = ",".join(
            "?" for _ in comparison_ids
        )

        return self.query(
            "ab_tests",
            f"""
            SELECT * FROM ab_tests
            WHERE comparison_id IN ({placeholders})
            AND reported_on <= ?
            """,
            (*comparison_ids, as_of)
        )

    def get_reference_deliveries(self, request):

        reference_ids = sorted(set(re.findall(
            r"\bdelivery_\d+\b",
            request.get("question", "")
        )))

        if not reference_ids:
            return []

        placeholders = ",".join(
            "?" for _ in reference_ids
        )

        return self.query(
            "delivery_report",
            f"""
            SELECT * FROM delivery_report
            WHERE delivery_id IN ({placeholders})
            AND delivery_date <= ?
            """,
            (*reference_ids, request["as_of"])
        )

    def get_case_data(self, request):

        case_id = request["case_id"]
        campaign_id = request["campaign_id"]
        as_of = request["as_of"]

        scopes = self.get_scopes(case_id)

        scope_ids = [
            s["scope_id"]
            for s in scopes
        ]

        deliveries = self.get_deliveries(
            scope_ids,
            as_of
        )

        delivery_ids = [
            d["delivery_id"]
            for d in deliveries
        ]

        comparisons = self.get_comparisons(
            delivery_ids,
            as_of
        )

        reference_deliveries = (
            self.get_reference_deliveries(request)
        )

        reference_ids = [
            row["delivery_id"]
            for row in reference_deliveries
        ]

        reference_scopes = []

        for scope_id in sorted({
            row["scope_id"]
            for row in reference_deliveries
        }):

            reference_scopes.extend(
                self.query(
                    "case_scopes",
                    """
                    SELECT * FROM case_scopes
                    WHERE scope_id = ?
                    """,
                    (scope_id,)
                )
            )

        return {

            "reference_deliveries": reference_deliveries,

            "reference_scopes": reference_scopes,

            "reference_outcomes": self.get_reports(
                "outcome_reports",
                reference_ids,
                as_of
            ),

            "reference_secondary": self.get_reports(
                "secondary_reports",
                reference_ids,
                as_of
            ),

            "reference_video_segments": self.get_reports(
                "video_segment_metrics",
                reference_ids,
                as_of
            ),

            "request": request,

            "brief": self.get_brief(campaign_id),

            "ads": self.get_ads(campaign_id),

            "scopes": scopes,

            "deliveries": deliveries,

            "outcomes": self.get_reports(
                "outcome_reports",
                delivery_ids,
                as_of
            ),

            "secondary": self.get_reports(
                "secondary_reports",
                delivery_ids,
                as_of
            ),

            "comparisons": comparisons,

            "video_segments": self.get_reports(
                "video_segment_metrics",
                delivery_ids,
                as_of
            ),

            "ad_limits": self.get_ad_limits(
                scope_ids,
                as_of
            )
        }


if __name__ == "__main__":

    loader = DataLoader()

    requests = loader.load_requests()
    samples = loader.load_requests(sample=True)

    print("Total scored requests:", len(requests))
    print("Total sample requests:", len(samples))
    print("Campaign briefs:", len(loader.briefs))

    data = loader.get_case_data(samples[0])

    print("\nTesting:", samples[0]["case_id"])

    for key, value in data.items():

        if isinstance(value, list):

            print(key, ":", len(value), "records")

    print("\nTESTING REFERENCE DELIVERY RETRIEVAL")

    reference_requests = [
        request
        for request in requests
        if re.search(
            r"\bdelivery_\d+\b",
            request.get("question", "")
        )
    ]

    for request in reference_requests[:5]:

        data = loader.get_case_data(request)

        print("\nCase:", request["case_id"])

        for delivery in data["reference_deliveries"]:

            print(
                "Reference delivery:",
                delivery["delivery_id"],
                "| Advertisement:",
                delivery["ad_id"],
                "| Impressions:",
                delivery["impressions"],
                "| Interactions:",
                delivery["interactions"]
            )

    print("\nDATA LOADER SUCCESSFUL")
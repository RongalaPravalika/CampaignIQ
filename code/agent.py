import os
import json
import time
import base64

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv
from google import genai
from google.genai import types

from data_loader import DataLoader
from performance import calculate_performance
from creative_analyzer import CreativeAnalyzer
from budget_optimizer import optimize_budget
from prompts import SYSTEM_PROMPT, build_user_prompt


ROOT = Path(__file__).resolve().parent.parent

load_dotenv(ROOT / ".env", override=True)


class MarketingAgent:

    def __init__(self):

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing")

        self.model = os.getenv(
            "GEMINI_MODEL",
            "gemini-3.1-flash-lite"
        )

        self.client = genai.Client(api_key=api_key)

        self.loader = DataLoader()
        self.creative = CreativeAnalyzer()

        self.trace_dir = (
            ROOT / "code" / "evaluation" / "traces"
        )

        self.trace_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        self.usage = {
            "requests": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "thinking_tokens": 0,
            "total_tokens": 0
        }

    def prepare_context(self, request):

        data = self.loader.get_case_data(request)

        performance = calculate_performance(data)

        budget = optimize_budget(data, performance)

        reference_deliveries = data.get(
            "reference_deliveries", []
        )

        selected_ads = {
            row["ad_id"]
            for row in data["deliveries"]
        }

        reference_ads = {
            row["ad_id"]
            for row in reference_deliveries
        }

        selected_ads.update(reference_ads)

        inspection_data = dict(data)

        inspection_data["deliveries"] = (
            data["deliveries"]
            + reference_deliveries
        )

        inspection_data["video_segments"] = (
            data.get("video_segments", [])
            + data.get("reference_video_segments", [])
        )

        creatives = self.creative.analyze_case(
            inspection_data,
            selected_ad_ids=selected_ads
        )

        creative_metadata = []
        media = []

        if isinstance(creatives, dict):
            creative_items = creatives.items()
        else:
            creative_items = [
                (
                    item.get(
                        "ad_id",
                        item.get("ad_variant_id", "unknown")
                    ),
                    item
                )
                for item in creatives
            ]

        def collect_media(value, ad_id, timestamp=None):

            if isinstance(value, dict):

                current_time = value.get(
                    "timestamp",
                    value.get(
                        "timestamp_s",
                        value.get("timestamp_seconds", timestamp)
                    )
                )

                cleaned = {}

                for key, item in value.items():

                    result = collect_media(
                        item,
                        ad_id,
                        current_time
                    )

                    if result is not None:
                        cleaned[key] = result

                return cleaned

            if isinstance(value, (list, tuple)):

                return [
                    collect_media(item, ad_id, timestamp)
                    for item in value
                ]

            if isinstance(value, str):

                if value.startswith("data:image/"):

                    label = f"Advertisement {ad_id}"

                    if timestamp is not None:
                        label += (
                            f", video timestamp {timestamp}s"
                        )

                    media.append({
                        "label": label,
                        "url": value
                    })

                    return "[Image attached separately]"

            return value

        for ad_id, creative in creative_items:

            metadata = collect_media(
                creative,
                ad_id
            )

            creative_metadata.append({
                "ad_id": ad_id,
                "inspection": metadata
            })

        context = {
            "case_data": data,
            "calculated_performance": performance,
            "baseline_budget_plan": budget,
            "creative_metadata": creative_metadata
        }

        return context, media

    def call_model(self, context, media):

        context_json = json.dumps(
            context,
            ensure_ascii=False,
            allow_nan=False,
            default=str
        )

        parts = [
            types.Part.from_text(
                text=build_user_prompt(context_json)
            )
        ]

        for item in media:

            parts.append(
                types.Part.from_text(
                    text=item["label"]
                )
            )

            header, encoded = item["url"].split(",", 1)

            mime_type = (
                header.split(":")[1].split(";")[0]
            )

            parts.append(
                types.Part.from_bytes(
                    data=base64.b64decode(encoded),
                    mime_type=mime_type
                )
            )

        response = self.client.models.generate_content(
            model=self.model,
            contents=parts,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                temperature=0.1
            )
        )

        metadata = response.usage_metadata

        usage = {
            "input_tokens": int(
                getattr(
                    metadata,
                    "prompt_token_count",
                    0
                ) or 0
            ),
            "output_tokens": int(
                getattr(
                    metadata,
                    "candidates_token_count",
                    0
                ) or 0
            ),
            "thinking_tokens": int(
                getattr(
                    metadata,
                    "thoughts_token_count",
                    0
                ) or 0
            ),
            "total_tokens": int(
                getattr(
                    metadata,
                    "total_token_count",
                    0
                ) or 0
            )
        }

        self.usage["requests"] += 1

        for key, value in usage.items():
            self.usage[key] += value

        if not response.text:
            raise RuntimeError(
                "Gemini returned an empty response"
            )

        result = json.loads(response.text)

        return result, usage

    def validate_structure(self, result, request):

        required_fields = [
            "case_id",
            "allocations_json",
            "unallocated_budget_usd",
            "decision_metrics_json",
            "creative_recommendations_json",
            "comparisons_json",
            "evidence_refs_json",
            "rationale"
        ]

        if not isinstance(result, dict):
            raise ValueError(
                "Agent response must be a JSON object"
            )

        for field in required_fields:

            if field not in result:
                raise ValueError(
                    f"Missing output field: {field}"
                )

        if result["case_id"] != request["case_id"]:
            raise ValueError("Incorrect case ID")

        array_fields = [
            "allocations_json",
            "decision_metrics_json",
            "creative_recommendations_json",
            "comparisons_json",
            "evidence_refs_json"
        ]

        for field in array_fields:

            if isinstance(result[field], str):
                result[field] = json.loads(result[field])

            if not isinstance(result[field], list):
                raise ValueError(
                    f"{field} must be a JSON array"
                )

            if not all(
                isinstance(item, dict)
                for item in result[field]
            ):
                raise ValueError(
                    f"{field} must contain JSON objects"
                )

        result["unallocated_budget_usd"] = float(
            result["unallocated_budget_usd"]
        )

        if result["unallocated_budget_usd"] < 0:
            raise ValueError(
                "Unallocated budget cannot be negative"
            )

        if not isinstance(result["rationale"], str):
            raise ValueError(
                "Rationale must be a string"
            )

        return {
            field: result[field]
            for field in required_fields
        }

    def save_trace(
        self,
        request,
        context,
        media,
        result,
        usage,
        elapsed
    ):

        trace = {
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),

            "case_id": request["case_id"],

            "model": self.model,

            "elapsed_seconds": round(elapsed, 3),

            "request": request,

            "system_prompt": SYSTEM_PROMPT,

            "user_prompt": build_user_prompt(
                json.dumps(
                    context,
                    ensure_ascii=False,
                    default=str
                )
            ),

            "tool_results": context,

            "media_references": [
                item["label"]
                for item in media
            ],

            "agent_response": result,

            "token_usage": usage
        }

        trace_path = (
            self.trace_dir /
            f"{request['case_id']}.json"
        )

        with trace_path.open(
            "w",
            encoding="utf-8",
            newline="\n"
        ) as file:

            json.dump(
                trace,
                file,
                ensure_ascii=False,
                indent=2,
                default=str
            )

        return trace_path

    def run_case(self, request):

        started = time.perf_counter()

        context, media = self.prepare_context(request)

        print(
            "Creative images/frames:",
            len(media)
        )

        result, usage = self.call_model(
            context,
            media
        )

        result = self.validate_structure(
            result,
            request
        )

        elapsed = time.perf_counter() - started

        self.save_trace(
            request,
            context,
            media,
            result,
            usage,
            elapsed
        )

        return result


if __name__ == "__main__":

    import csv

    agent = MarketingAgent()

    sample_path = (
        ROOT /
        "dataset" /
        "sample_marketing_requests.csv"
    )

    with sample_path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        requests = list(csv.DictReader(file))

    request = requests[0]

    print("Running case:", request["case_id"])
    print("Model:", agent.model)

    result = agent.run_case(request)

    print("\nAGENT RESPONSE:\n")

    print(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False
        )
    )

    print("\nTOKEN USAGE:\n")

    print(
        json.dumps(
            agent.usage,
            indent=2
        )
    )

    print("\nAI AGENT SUCCESSFUL")

import argparse
import json
import time
import traceback
import threading

from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

from agent import MarketingAgent
from data_loader import DataLoader
from evaluator import MarketingEvaluator
from decision_corrector import DecisionCorrector

from main import (
    ROOT,
    DATASET,
    EVALUATION,
    read_requests,
    save_json,
    load_checkpoint,
    write_output,
    generate_evaluation_report,
    generate_usage_report
)

stop_event = threading.Event()
worker_state = threading.local()


def get_worker(trace_dir):

    if not hasattr(worker_state, "agent"):

        worker_state.agent = MarketingAgent()
        worker_state.loader = DataLoader()

        worker_state.agent.trace_dir = trace_dir

        trace_dir.mkdir(
            parents=True,
            exist_ok=True
        )

    return worker_state.agent, worker_state.loader


def process_case(request, trace_dir, retries, delay):

    case_id = request["case_id"]
    started = time.perf_counter()

    agent, loader = get_worker(trace_dir)

    evaluator = MarketingEvaluator()
    corrector = DecisionCorrector()

    usage_before = dict(agent.usage)

    last_error = None

    for attempt in range(1, retries + 1):

        if stop_event.is_set():

            return case_id, None, {
                "error_type": "Stopped",
                "message": "Execution paused"
            }

        try:

            original = agent.run_case(request)

            data = loader.get_case_data(request)

            corrected = corrector.correct(
                request,
                original,
                data
            )

            evaluation = evaluator.evaluate(
                request,
                corrected,
                data
            )

            usage = {
                key: agent.usage.get(key, 0)
                - usage_before.get(key, 0)
                for key in (
                    "input_tokens",
                    "output_tokens",
                    "thinking_tokens",
                    "total_tokens"
                )
            }

            elapsed = time.perf_counter() - started

            record = {
                "result": corrected,
                "evaluation": evaluation,
                "corrections": corrector.corrections[-1],
                "usage": usage,
                "api_calls": (
                    agent.usage.get("requests", 0)
                    - usage_before.get("requests", 0)
                ),
                "elapsed_seconds": round(elapsed, 3),
                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat()
            }

            trace_path = trace_dir / f"{case_id}.json"

            with trace_path.open(
                "r",
                encoding="utf-8"
            ) as file:

                trace = json.load(file)

            trace["final_response"] = corrected
            trace["evaluation"] = evaluation
            trace["corrections"] = record["corrections"]

            save_json(trace_path, trace)

            if delay > 0:
                stop_event.wait(delay)

            return case_id, record, None

        except Exception as error:

            status = str(getattr(error, "code", ""))

            last_error = {
                "attempt": attempt,
                "error_type": type(error).__name__,
                "message": str(error),
                "traceback": traceback.format_exc(),
                "status": status
            }

            print(
                f"{case_id}: Attempt {attempt} failed - "
                f"{type(error).__name__}",
                flush=True
            )

            if status in ("400", "401", "403", "404", "429"):

                stop_event.set()

                print(
                    f"API error {status}. "
                    "Pausing new requests.",
                    flush=True
                )

                break

            if attempt < retries:

                if stop_event.wait(3 * attempt):
                    break

    return case_id, None, last_error


def main():

    stop_event.clear()

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--workers",
        type=int,
        default=5
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=0
    )

    parser.add_argument(
        "--retries",
        type=int,
        default=2
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None
    )

    parser.add_argument(
        "--sample",
        action="store_true"
    )

    args = parser.parse_args()

    if args.workers < 1:
        parser.error("--workers must be positive")

    if args.retries < 1:
        parser.error("--retries must be positive")

    if args.delay < 0:
        parser.error("--delay cannot be negative")

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")

    mode = "sample" if args.sample else "scored"

    if args.sample:

        request_path = (
            DATASET / "sample_marketing_requests.csv"
        )

        output_path = (
            ROOT / "sample_generated_output.csv"
        )

        run_dir = EVALUATION / "sample"

    else:

        request_path = (
            DATASET / "marketing_requests.csv"
        )

        output_path = ROOT / "output.csv"

        run_dir = EVALUATION

    run_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    trace_dir = run_dir / "traces"

    trace_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    checkpoint_path = (
        run_dir / f"{mode}_checkpoint.json"
    )

    error_path = run_dir / "errors.json"

    requests = read_requests(request_path)

    records = load_checkpoint(checkpoint_path)

    errors = load_checkpoint(error_path)

    pending = [
        request
        for request in requests
        if request["case_id"] not in records
    ]

    if args.limit is not None:

        pending = pending[:args.limit]

    initial_completed = len(records)

    model = MarketingAgent().model

    total_requests = len(requests)

    print("=" * 65)
    print("FAST PARALLEL MARKETING AI AGENT")
    print("=" * 65)

    print("Mode:", mode)
    print("Model:", model)
    print("Parallel workers:", args.workers)
    print("Total requests:", total_requests)
    print("Previously completed:", initial_completed)
    print("Pending this run:", len(pending))

    print("=" * 65)

    started = time.perf_counter()

    new_completed = 0

    def save_progress():

        save_json(checkpoint_path, records)

        save_json(error_path, errors)

        write_output(
            requests,
            records,
            output_path
        )

    def handle_result(future, request):

        nonlocal new_completed

        case_id = request["case_id"]

        try:

            case_id, record, error = future.result()

        except Exception as exc:

            record = None

            error = {
                "error_type": type(exc).__name__,
                "message": str(exc),
                "traceback": traceback.format_exc()
            }

        if record is None:

            errors[case_id] = error

            save_json(error_path, errors)

            print(
                f"{case_id}: ERROR",
                flush=True
            )

            return

        records[case_id] = record

        errors.pop(case_id, None)

        new_completed += 1

        save_json(checkpoint_path, records)

        save_json(error_path, errors)

        if new_completed % 5 == 0:

            write_output(
                requests,
                records,
                output_path
            )

        elapsed = time.perf_counter() - started

        remaining = total_requests - len(records)

        speed = (
            new_completed / elapsed
            if elapsed > 0 else 0
        )

        eta = (
            remaining / speed / 60
            if speed > 0 else 0
        )

        evaluation = record["evaluation"]

        print(
            f"[{len(records)}/{total_requests}] "
            f"{case_id} | "
            f"{evaluation['verdict']} | "
            f"Score: {evaluation['score']} | "
            f"Tokens: {record['usage']['total_tokens']} | "
            f"ETA: {eta:.1f} min",
            flush=True
        )

    try:

        with ThreadPoolExecutor(
            max_workers=args.workers
        ) as executor:

            for start in range(
                0,
                len(pending),
                args.workers
            ):

                if stop_event.is_set():
                    break

                batch = pending[
                    start:start + args.workers
                ]

                futures = {
                    executor.submit(
                        process_case,
                        request,
                        trace_dir,
                        args.retries,
                        args.delay
                    ): request
                    for request in batch
                }

                handled = set()

                try:

                    for future in as_completed(futures):

                        handle_result(
                            future,
                            futures[future]
                        )

                        handled.add(future)

                except KeyboardInterrupt:

                    stop_event.set()

                    print(
                        "\nStopping safely. "
                        "Saving active requests...",
                        flush=True
                    )

                    for future in as_completed(futures):

                        if future not in handled:

                            handle_result(
                                future,
                                futures[future]
                            )

                    break

    finally:

        save_progress()

        generate_evaluation_report(
            requests,
            records,
            run_dir / "evaluation.md"
        )

        generate_usage_report(
            records,
            model,
            run_dir / "usage_report.md"
        )

        passed = sum(
            record["evaluation"]["verdict"] == "PASS"
            for record in records.values()
        )

        failed = len(records) - passed

        elapsed = time.perf_counter() - started

        print("\n" + "=" * 65)
        print("EXECUTION SUMMARY")
        print("=" * 65)

        print("Total requests:", total_requests)
        print("Previously completed:", initial_completed)
        print("Newly completed:", new_completed)
        print("Total completed:", len(records))
        print("Passed:", passed)
        print("Failed:", failed)
        print("Remaining:", total_requests - len(records))
        print("Elapsed minutes:", round(elapsed / 60, 2))
        print("Output:", output_path)
        print("Checkpoint:", checkpoint_path)

        if len(records) == total_requests:

            print("ALL REQUESTS COMPLETED")

        else:

            print("PARTIAL RUN SAVED")

        print("=" * 65)


if __name__ == "__main__":

    main()


import argparse
import asyncio
import json

from datetime import datetime, timezone
from pathlib import Path

from evaluator import evaluate_intent
from metrics import calculate_metrics


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[2]

INTENTS_PATH = PROJECT_ROOT / "data" / "raw" / "intents.json"

RESULTS_DIR = PROJECT_ROOT / "backend" / "evals" / "results"

REPORT_PATH = RESULTS_DIR / "eval_report.json"


def load_intents() -> list[dict]:
    """Load the original evaluation dataset."""

    with open(INTENTS_PATH, "r", encoding="utf-8") as file:
        intents = json.load(file)

    if not isinstance(intents, list):
        raise ValueError("intents.json must contain a JSON array.")

    if not intents:
        raise ValueError("No intents found.")

    return intents


def save_report(results: list[dict], summary: dict):
    """Save execution results and metrics."""

    report = {
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "results": results,
        "summary": summary,
    }

    with open(REPORT_PATH, "w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=2,
            ensure_ascii=False,
            default=str,
        )


async def main(limit: int):

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    intents = load_intents()

    if limit <= 0:
        raise ValueError("Limit must be greater than zero.")

    selected_intents = intents[:limit]

    if not selected_intents:
        raise ValueError("No intents selected.")

    results = []

    print("\n======================================")
    print("       TWIGGY GENIE EVALUATION")
    print("======================================")

    print(f"Dataset intents: {len(intents)}")
    print(f"Selected intents: {len(selected_intents)}")
    print(f"Report: {REPORT_PATH}\n")

    for index, intent in enumerate(selected_intents, start=1):

        print(
            f"\n[{index}/{len(selected_intents)}] "
            f"Intent ID: {intent['id']}"
        )

        result = await evaluate_intent(intent)

        results.append(result)

        # Save after every intent so progress isn't lost.
        summary = calculate_metrics(results)
        save_report(results, summary)

        print(f"Status: {result['status']}")
        print(f"Tool calls: {result.get('tool_call_count', 0)}")
        print(
            f"Latency: "
            f"{result.get('latency_seconds', 0)} seconds"
        )

        if result.get("error"):
            print(f"Error: {result['error']}")

    # Final metrics
    summary = calculate_metrics(results)
    save_report(results, summary)

    print("\n======================================")
    print("          FINAL SUMMARY")
    print("======================================")

    print(json.dumps(summary, indent=2))

    print(f"\nFull report saved at:\n{REPORT_PATH}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Twiggy Genie evaluation runner"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=25,
        help="Number of intents to execute (default: 25)",
    )

    args = parser.parse_args()

    asyncio.run(main(args.limit))

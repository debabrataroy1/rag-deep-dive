#!/usr/bin/env python3
"""Run offline+live evaluation scenarios against the agent."""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agents.graph import run_agent
from app.config import settings
from app.embeddings.ollama import OllamaEmbeddingService
from app.evaluation.dataset import load_eval_dataset
from app.evaluation.evaluator import Timer, evaluate_case_result
from app.llm.ollama import OllamaChatService
from app.medusa.client import MedusaClient
from app.vectorstore.qdrant import QdrantStore


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("evaluation")


async def run(case_ids: list[str] | None = None) -> dict:

    dataset = load_eval_dataset()
    if case_ids:
        dataset = [case for case in dataset if case["id"] in case_ids]

    embeddings = OllamaEmbeddingService()
    chat = OllamaChatService()
    qdrant = QdrantStore()
    await qdrant.initialize()

    results = []

    async with httpx.AsyncClient(
        base_url=settings.MEDUSA_BASE_URL.rstrip("/"),
        headers={
            "x-publishable-api-key": settings.MEDUSA_PUBLISHABLE_KEY,
            "Content-Type": "application/json",
        },
        timeout=httpx.Timeout(30.0, connect=5.0),
    ) as http_client:

        medusa = MedusaClient(http_client)

        for case in dataset:
            logger.info("Evaluating case=%s", case["id"])

            with Timer() as timer:
                result = await run_agent(
                    query=case["query"],
                    embeddings=embeddings,
                    qdrant=qdrant,
                    chat=chat,
                    medusa_client=medusa,
                    authenticated=bool(case.get("requires_auth")),
                    confirm_sensitive_action=bool(
                        case.get("confirm_sensitive_action")
                    ),
                    principal_role="customer" if case.get("requires_auth") else "anonymous",
                    max_retries=0,
                )

            scored = evaluate_case_result(case, result, timer.elapsed_ms)
            results.append(scored)
            logger.info(
                "case=%s passed=%s latency_ms=%s checks=%s",
                scored["id"],
                scored["passed"],
                scored["latency_ms"],
                scored["checks"],
            )

    await embeddings.close()
    await chat.close()
    await qdrant.close()

    passed = sum(1 for item in results if item["passed"])
    total = len(results)
    latencies = [item["latency_ms"] for item in results]

    summary = {
        "passed": passed,
        "total": total,
        "pass_rate": round(passed / total, 3) if total else 0.0,
        "latency_ms": {
            "avg": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
            "max": round(max(latencies), 2) if latencies else 0.0,
            "min": round(min(latencies), 2) if latencies else 0.0,
        },
        "results": results,
    }

    return summary


def main():

    parser = argparse.ArgumentParser(description="Run Medusa Agentic RAG evaluation")
    parser.add_argument("--case", action="append", default=None)
    parser.add_argument(
        "--output",
        default="data/evaluation_report.json",
        help="Where to write the JSON report",
    )
    args = parser.parse_args()

    summary = asyncio.run(run(case_ids=args.case))

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(json.dumps(summary, indent=2))
    print(f"Wrote report to {output_path}")

    if summary["passed"] < summary["total"]:
        sys.exit(1)


if __name__ == "__main__":
    main()

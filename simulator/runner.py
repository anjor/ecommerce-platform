"""Drive a mix of personas against a running platform and label every session.

Usage:
    python -m simulator.runner --base-url http://127.0.0.1:8000 \
        --legit 8 --card-testing 2

For each simulated session it writes one line to `ground_truth.jsonl`:
    {"session_id": "...", "label": "legit", "persona": "legit_shopper", "summary": {...}}

That file is the ground truth a detector is scored against: join it to the event
feed on `session_id` to know which sessions were actually fraudulent.
"""
from __future__ import annotations

import argparse
import asyncio
import json

from .personas.base import Persona
from .personas.card_tester import CardTester
from .personas.legit_shopper import LegitShopper

# The registry a new persona is added to. Keyed by the CLI/label name.
PERSONAS: dict[str, type[Persona]] = {
    "legit": LegitShopper,
    "card-testing": CardTester,
}


async def _run_one(persona: Persona, index: int) -> dict:
    """Run a single persona session and return its ground-truth record."""
    client = persona.new_client(
        user_agent=f"testbed-sim/{persona.label}/{index}",
        device_fingerprint=f"fp-{persona.label}-{index}",
    )
    try:
        summary = await persona.run(client)
    finally:
        session_id = client.session_id
        await client.aclose()
    return {
        "session_id": session_id,
        "label": persona.label,
        "persona": type(persona).__name__,
        "summary": summary,
    }


async def run_simulation(base_url: str, counts: dict[str, int]) -> list[dict]:
    """Build the persona mix from `counts`, run all sessions, return their records."""
    tasks = []
    index = 0
    for name, count in counts.items():
        persona_cls = PERSONAS[name]
        for _ in range(count):
            tasks.append(_run_one(persona_cls(base_url, seed=index), index))
            index += 1
    return list(await asyncio.gather(*tasks))


def write_ground_truth(records: list[dict], path: str = "ground_truth.jsonl") -> None:
    with open(path, "w") as fh:
        for record in records:
            fh.write(json.dumps(record) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run persona-driven traffic.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--legit", type=int, default=8, help="legit shopper sessions")
    parser.add_argument("--card-testing", type=int, default=2, help="card-tester sessions")
    parser.add_argument("--out", default="ground_truth.jsonl")
    args = parser.parse_args()

    counts = {"legit": args.legit, "card-testing": args.card_testing}
    records = asyncio.run(run_simulation(args.base_url, counts))
    write_ground_truth(records, args.out)

    labels: dict[str, int] = {}
    for r in records:
        labels[r["label"]] = labels.get(r["label"], 0) + 1
    print(f"Ran {len(records)} sessions: {labels}")
    print(f"Ground truth written to {args.out}")


if __name__ == "__main__":
    main()

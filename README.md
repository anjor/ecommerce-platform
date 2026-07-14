# E-commerce Fraud-Detection Testbed

A deliberately simple e-commerce platform built to serve as a **testbed for
developing and evaluating fraud-detection mechanisms**. It is not a real store: no
money moves, no real user data. Its job is to (a) expose realistic commerce flows,
(b) emit rich telemetry for every action, and (c) let you generate labelled
traffic — legitimate shoppers plus known fraud patterns — so detectors can be
trained and scored against ground truth.

The direction of the fraud-detection work is still open, so the platform is
**broad and shallow**: it covers the standard commerce surface without deeply
building out any one fraud scenario. Adding scenarios is the intended next step.

## Architecture

```
platform_app/           The FastAPI + SQLite commerce API
  models.py             SQLAlchemy schema (accounts, catalog, orders, payments,
                        coupons, refunds) + the Event telemetry table
  payments.py           Deterministic MOCK payment gateway (magic test cards)
  events.py             Middleware: every request -> events table + events.jsonl
  routers/              auth, catalog/cart, checkout/coupons/refunds, events feed
  seed.py               Seeds ~50 products, ~20 users, 2 coupons

simulator/              Persona-driven traffic generator
  client.py             Async API client = one "device" (UA + fingerprint + session)
  personas/base.py      Persona base class — the extension point
  personas/             legit_shopper, card_tester (one worked fraud example)
  runner.py             Runs a persona mix, writes ground_truth.jsonl
```

**Telemetry is the point.** Every HTTP request produces one structured `Event`
(timestamp, session, user, IP, user-agent, client device fingerprint, action,
status, latency, and a JSON metadata blob) written to both the `events` table and
`events.jsonl`. That feed is what a detector consumes.

**Ground truth.** The simulator labels every session it creates in
`ground_truth.jsonl` (`session_id` → label). Join it to the event feed on
`session_id` to know which sessions were actually fraudulent, and score a detector
with precision/recall.

## Mock payment gateway

The card number encodes the outcome (see `platform_app/payments.py`):

| Card number        | Outcome                                   |
| ------------------ | ----------------------------------------- |
| `4111111111111111` | approved, AVS + CVV match (happy path)    |
| `4000000000000002` | declined — insufficient_funds             |
| `4000000000000010` | approved, **AVS mismatch**                |
| `4000000000000101` | approved, **CVV mismatch**                |
| `4000000000000259` | declined — do_not_honor                   |
| any other 16 digits| approved, matching (mint fresh cards freely) |

## Running it

```bash
uv venv && uv pip install -e ".[dev]"

# Seed the database
python -m platform_app.seed

# Start the API
uvicorn platform_app.app:app --reload

# In another shell: generate labelled traffic
python -m simulator.runner --base-url http://127.0.0.1:8000 --legit 8 --card-testing 2
```

Then inspect `events.jsonl` (the feed) and `ground_truth.jsonl` (the labels), or
query the `/events` endpoint.

## Adding a fraud persona (the main extension point)

1. Add a module under `simulator/personas/` with a `Persona` subclass.
2. Set its `label` to a ground-truth class name and implement `run(client)`.
3. Register it in the `PERSONAS` map in `simulator/runner.py`.

See `simulator/personas/card_tester.py` for a fully worked example.

## Tests

```bash
pytest
```

Covers auth and failed-login tracking, checkout approve/decline paths, AVS
surfacing, coupon limits, refunds, and event emission.

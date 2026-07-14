# Candidate Fraud Attack Vectors

A menu of fraud scenarios this testbed can support, to help decide which
detection directions are worth pursuing. Each vector lists the attacker's goal,
the behavioural **signals already available** in the event feed / schema, and the
**work needed** to stage it (most are a new `Persona`).

The platform emits, for every request: session id, user id, IP, user-agent,
device fingerprint, action, status, latency, and a per-action metadata blob
(payment result, AVS/CVV, card BIN/last4, address-match, coupon, etc.). That is
the raw material for all of the below.

Only **card testing** ships as a worked example today (`personas/card_tester.py`);
the rest are the extension menu.

---

## 1. Card testing (shipped example)

**Attacker goal:** validate a batch of stolen card numbers by running many small
authorizations and keeping the ones that approve.

**Signals available now:** many `checkout` events from one session/device/IP in a
short window; a different `card_bin`/`card_last4` per attempt; low order values;
high decline rate with sparse approvals; often AVS/CVV mismatch.

**Status:** implemented. In the last run, each card-tester session fired 5
checkouts with rotating cards, ~60% declines, and AVS mismatches — a clean
signature to detect against.

## 2. Account takeover (ATO)

**Attacker goal:** log into a legitimate user's account (via credential stuffing)
and purchase or drain stored value.

**Signals available now:** `failed_login_count` on the user and per-login
`outcome` in event metadata (a burst of failures then a success); a *new* device
fingerprint / IP / user-agent on the successful login versus that user's history;
a high-value purchase shipped to a new address immediately after.

**Work to stage:** a `CredentialStuffer` persona that tries a password list across
many seeded accounts from one device, then transacts on any that succeed.

## 3. Promo / coupon abuse

**Attacker goal:** extract discounts beyond intended limits — one person farming a
single-use or per-user coupon across many throwaway accounts.

**Signals available now:** `coupon_redemptions` joined by `user_id`; many fresh
registrations sharing a device fingerprint or IP; the same coupon redeemed across
those accounts. The `FLASH50` (limited) and `WELCOME10` coupons already exist.

**Work to stage:** a `PromoFarmer` persona that registers N burner accounts from
one device and redeems the same coupon on each. (May want a per-user coupon limit
added to the schema to make the abuse sharper.)

## 4. Refund / return abuse

**Attacker goal:** obtain goods for free by buying, then extracting a refund
(claiming non-delivery / "item not received").

**Signals available now:** `refunds` table and `request_refund` events; refund
rate per user; short time between `checkout` and `request_refund`; concentration
of refunds on one device/payment instrument.

**Work to stage:** a `RefundAbuser` persona that completes real purchases and
refunds a high fraction of them, plus (optionally) a refund-approval step to model
the decision the detector protects.

## 5. Bot scalping / inventory hoarding

**Attacker goal:** buy out limited-stock, high-demand items faster than humans, to
resell.

**Signals available now:** `inventory` decrements per product; request `latency_ms`
and inter-request timing (bots are fast and regular); volume of `add_to_cart` /
`checkout` per session; many accounts one device.

**Work to stage:** a low-stock "drop" product in the seed, plus a `Scalper`
persona that races checkout at machine speed. Human-vs-bot timing is the core
signal.

## 6. Friendly fraud / chargeback abuse

**Attacker goal:** a real cardholder disputes a legitimate charge after receiving
goods.

**Signals available now:** order + payment history per user; would pair naturally
with the refund-abuse signals.

**Work to stage:** a chargeback event type (not yet modelled) and a persona that
raises disputes on delivered orders. Lower priority — needs the most new schema.

---

## Suggested starting point

For an intern project, **account takeover (#2)** and **promo abuse (#3)** are the
best first targets: both are fully expressible with the current schema and event
feed, both have crisp, learnable signatures (device/IP reuse, failed-login
bursts), and each is one new persona plus a detector. Card testing is already
staged as a reference for what "done" looks like.

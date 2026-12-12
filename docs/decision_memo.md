# Decision memo: reduce the review damage from late deliveries

**To:** Head of Marketplace Operations · **From:** Analytics · **Data:** Olist orders, Jan 2017 – Aug 2018 (96,019 delivered orders)

## The ask

Approve three changes and one pilot that, together, target the 6.8% of orders that arrive after the promised date.

## Why it matters

- A late order is **52 percentage points** more likely to get a 1–2 star review than an on-time order from the same seller (95% CI 50.5–53.3). Even 1–3 days late adds 22 points.
- Over the last 12 months that is about **2,990 negative reviews** caused by lateness, on R$855k of late GMV.
- Late first orders do **not** measurably reduce repeat purchase (−0.4 pp, not significant). The cost is reputation, which drives conversion for every seller on the platform.

## Where the delay comes from

| Stage | On-time orders | Late orders |
|---|---|---|
| Payment approval | 0.4 days | 0.5 days |
| Seller handling | 2.5 days | 5.4 days |
| Carrier transit | 7.9 days | 27.9 days |

- **Carrier transit** is the main gap, concentrated on routes out of São Paulo: SP → RJ (14% late, 17.6% of all late orders), SP → MA, PI, CE, BA (13–19% late).
- **Seller hand-off:** 8.9% of orders miss the seller's shipping deadline, and those are late 21% of the time vs 5%.
- **Not a seller-quality problem:** only 6 sellers are credibly twice the platform late rate.

## Recommendations

| # | Action | Expected impact | Owner |
|---|---|---|---|
| 1 | Enforce the seller hand-off deadline: reminder at 24h, ranking penalty after a miss | −12% late orders, ≈370 fewer negative reviews a year (upper bound: assumes every seller meets the deadline) | Seller ops |
| 2 | Carrier review on SP → RJ and SP → Northeast lanes; re-allocate volume where a second carrier exists | Target: halve the late rate on the top 3 lanes | Logistics |
| 3 | Pilot proactive delay messages for orders flagged at hand-off | Flag tier catches late orders at 5.3× base rate; pilot detects a 3-point drop in 1–2 star share with 2,336 orders per arm (≈12 weeks) | CX + Analytics |
| 4 | Do **not** shorten the delivery promise now | Route models only gained 0.6–0.9 days in 2018 and failed during the Black Friday quarter | Product |

## What we don't know yet

- Whether proactive messages change reviews: the pilot answers this.
- Carrier-level performance: the public data has no carrier field.
- Effects of the SLA on seller churn: watch seller activity in the first month.

## Decision needed

Approve recommendations 1 and 2, and the pilot design in 3, by the next planning cycle so the pilot can run before the November peak.

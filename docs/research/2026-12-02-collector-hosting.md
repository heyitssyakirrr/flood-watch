# Research: where can the live collector run? (input to decision 0003)

Date: 2026-12-02. Sources read on that date; limits and prices change, so re-check before relying on them.

## 1. Databricks Free Edition

Source: https://docs.databricks.com/aws/en/getting-started/free-edition-limitations (page updated 16 Nov 2026)

| Limit | What the docs say | Impact on us |
|---|---|---|
| Compute | Serverless only, "limited compute size and usage" | Fine for our data size |
| Daily quota | Size **not stated**. If exceeded, compute is "shut down and unavailable for the rest of the day (and in extreme cases, the rest of the month)". Data is kept | **Main risk:** a 15-min collector shares the quota with all our development work |
| Jobs | "Max of 5 concurrent job tasks per account". No minimum schedule interval stated | Fine |
| Pipelines | "One active pipeline per pipeline type" | Fine |
| SQL warehouse | One, 2X-Small | Fine (dbt check still open) |
| Outbound internet | "restricted to a limited set of trusted domains" (list not given) | Our test on 2 Dec **did** reach JPS and ipinfo.io, but this could change |
| Reliability | No SLA, no support; inactive accounts may be deleted | OK for a prototype; we must say so |
| Use | Non-commercial only | OK for a portfolio project |
| External storage (S3/ADLS) | Not stated; "custom workspace storage locations" unsupported | Raw layer goes in a Databricks Volume |

Observed: workspace runs on AWS US (Amazon IP); JPS reachable, same bytes as home PC.

## 2. Azure Functions (Flex Consumption)

Sources: Microsoft Learn (Flex Consumption, Consumption, scale pages); Azure Retail Prices API (`prices.azure.com`), queried 2 Dec 2026, USD; USD→MYR 4.13.

- New Python apps should use **Flex Consumption**; Linux Consumption retires 30 Sep 2028.
- Free grant (docs): 100,000 GB-s + 250,000 executions per month per subscription (pay-as-you-go only).
  The price list shows these free tiers for **Southeast Asia** but **no free-tier rows for Malaysia West**.

| Meter (on-demand) | Southeast Asia | Malaysia West |
|---|---|---|
| Execution time | first 100,000 GB-s free, then $0.000037 / GB-s | $0.000033 / GB-s, no free tier listed |
| Executions | first 250,000 free, then $0.0000004 each | $0.0000004 each |
| Blob storage, Hot LRS | $0.02 / GB-month | $0.018 / GB-month |
| Blob writes | $0.05 / 10,000 | $0.045 / 10,000 |
| Log ingestion (App Insights) | first 5 GB free, then $2.99 / GB | (same model) |

### Our usage (estimate)
- 96 runs/day × 30 = **2,880 runs/month**; each run fetches 8 stations ≈ 20 s.
- At 512 MB: 2,880 × 20 s × 0.5 GB = **28,800 GB-s**. At the 2,048 MB default: 115,200 GB-s.

| Item | SEA, 512 MB | Malaysia West, 512 MB | SEA, 2,048 MB (default) |
|---|---|---|---|
| Compute | $0 (inside free grant) | ~$0.95 | ~$0.56 |
| Executions | $0 | ~$0.001 | $0 |
| Storage + writes (gzip raw, ~1 GB/month) | ~$0.3–0.5 | ~$0.3–0.5 | ~$0.3–0.5 |
| Logs (keep small) | $0 | $0 | $0 |
| **Total / month** | **~$0.5 ≈ RM2** | **~$1.4 ≈ RM6** | **~$1 ≈ RM4** |

Cost traps: leaving memory at 2,048 MB; storing uncompressed 7-day responses every 15 min (~5 GB/month per sensor type, growing); verbose logging; "always ready" instances (billed even when idle). Free account: USD200 credit for 30 days, no charge unless upgraded to pay-as-you-go; after that the costs above apply.

Not verified: whether Flex is enabled in Malaysia West (pricing rows exist; confirm with `az functionapp list-flexconsumption-locations` after login).

## 3. Key insight: collection frequency ≠ alert frequency

The live endpoint returns the **last 7 days**. So for *collecting data* (Phase 1–5), a run every few hours loses nothing. Only *live flood alerts* (Phase 6) need a run every 15 minutes. That splits the decision in two:
- Now: collector for data → can run rarely (e.g., every 3 hours) → light on the Free Edition quota.
- Phase 6: 15-minute scoring for alerts → decide then, using quota usage measured in Phases 1–5.

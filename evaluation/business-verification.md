# Business requirements & local verification report

Bazario 1.5.1 · `keyword-and-v3` vs `verified-fields-and-associations-v7` · verified against Case 04 constraints, pilot architecture gates, and the supplied course dataset.

## Summary against Case 04 & architecture gates

| Requirement / Gate | Target threshold | Measured local result | Status |
| --- | --- | --- | --- |
| Automated unit & business-gate suite (`python3 -m unittest discover -s evaluation`) | 15 / 15 tests passing | **15 / 15 `OK`** | Pass |
| Hard-field safety (Demo Day frozen controls `bazario-demo-day-final-v2`) | **0 / 50 (0.0%)** incompatible offers in top 20 | **0 / 50 (0.0%)**; **0 / 1,597** returned slots flagged | Pass |
| Hard-field safety (Engineering frozen controls `bazario-offers-final-v1`) | **0 / 50 (0.0%)** incompatible offers in top 20 | **0 / 50 (0.0%)** (`fixed_offer_gate_passed = true`) | Pass |
| Target retrieval on Demo Day holdout (`bazario-demo-day-final-v2`) | Beat baseline (`14 / 50 = 28.0%`) | **39 / 50 (78.0%)** (+50.0 pp; all 5 fields improved) | Pass |
| Historical purchase replay (`248` sessions, `2026-08-16`..`2026-08-29`) | No degradation vs baseline (`122 / 248 = 49.2%`) | **127 / 248 (51.2%)** (+8 targets gained; 3 withheld listings had conflicting/spam seller fields) | Pass |
| Empty-result reduction on 6-month session log (`1/3` uniform sample of `33,252` dated zero-result sessions, `n = 11,084`) | Pilot gate: **≥ 20.0%** relative reduction; platform goal: **< 6.0%** overall empty rate | **68.34% relative reduction** (`7,575 / 11,084` empty sessions recovered; equivalent to `11.0% → ~3.5%` offline) | Pass |
| Single-article zero-result recovery (full dated single-code cohort, `n = 2,895`) | Architecture gate: **≥ 25** verified matches per 100 failed code queries | **41.3 per 100** (`1,196 / 2,895 = 41.31%`) | Pass |
| Buyer support zero-result tickets (`zero_result_support.csv`, `n = 2,000`) | Diagnostic ticket recovery | **71.70% recovered** (`1,434 / 2,000`) | Pass |
| In-process pilot lookup latency (`n = 13,006` log queries) | Parallel lookup timeout **≤ 40.0 ms**; added server p95 **≤ 10.0 ms** | `p50 = 0.20 ms`, **`p95 = 3.61 ms`**, `p99 = 6.02 ms` | Pass |
| Concurrent local HTTP stress check (`500` requests across `8` threads to `bazario.server`) | Peak `27.2 req/s` (`81.6 req/s` at `3×` stress); HTTP `p95 ≤ 40.0 ms` | **`790.9 req/s`** throughput; HTTP `p50 = 6.56 ms`, **`p95 = 27.24 ms`** | Pass |
| Seller onboarding & relevance protection | No mandatory new seller attributes; preserve compatible baseline order | Title + optional attribute extraction across `73,918` SKUs (`27,006` in apparel & auto); compatible baseline order preserved | Pass |
| Budget limits (Case 04 non-negotiables) | Build **≤ $50,000** (CPO limit); infra **≤ $8,000/mo** | Build **$38,000**; operating **$2,840/mo** at peak (**$4,520/mo** at `3×` traffic with `6` index + `6` serving VMs) | Pass |

## Limits of offline verification

Offline checks validate deterministic field verification, retrieval coverage, fallback behavior, and local lookup speed on the supplied 73,918-SKU snapshot. Confirming actual purchase-conversion lift (`2.8% → ~3.08%`), live seller complaint volume, and production end-to-end `p95 ≤ 200 ms` with concurrent catalog updates requires the independent 100-offer human audit, staging load replay (given the `222 ms` sale-week p95 observed in the historical log), and the two-week 50/50 visitor-level A/B test.

# Demo Day search evaluation

Bazario 1.5.1 · keyword-and-v3 versus verified-fields-and-associations-v7 · input `bazario-demo-day-final-v2`.

| Check | Keyword | Improved |
| --- | ---: | ---: |
| Compatible frozen target in top 20 | 14/50 (28.0%) | 39/50 (78.0%) |
| Incompatible frozen target in top 20 (threshold 0) | 0/50 (0.0%) | 0/50 (0.0%) |
| Historical purchased target in top 20 | 122/248 (49.2%) | 127/248 (51.2%) |

The frozen set contains 100 distinct apparel and automotive offers through five fields. The automated evidence check flagged 0 of 1597 returned slots on the improved engine. Each flag points to an item the evidence checker could not validate. Independent human review of the 100 selected offers is pending.

The replay covers 248 completed synthetic search sessions from 2026-08-16 through 2026-08-29, inclusive. Each selected session ended with the purchase of an apparel or automotive SKU shown by the original search. The original query and that purchased SKU were fixed before scoring. Both comparisons measure whether the predetermined target SKU reaches the top 20. The frozen targets were labeled from the catalog. The replay uses the purchased SKU as a relevance proxy.

Because the replay selects recorded purchases, it cannot estimate conversion lift, the overall empty-result rate, or latency under production load. The synthetic log also favors products exposed by the original ranker. The two scores come from different query mixes.

Frozen input SHA-256 `f758643c0965783cd8e77f2ca4274e87d81cde2a7d9803cb9afb7684ad9a46c3`.

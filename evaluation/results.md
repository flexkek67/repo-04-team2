# Frozen offer evaluation

Prototype 1.5.1 · keyword-and-v3 vs verified-fields-and-associations-v7

Test set `bazario-offers-final-v1` · 100 query–offer checks · top 20.

| Metric | Threshold | Keyword | Improved |
| --- | --- | ---: | ---: |
| Incompatible fixed offer shown | 0 of 50 incompatible controls | 0/50 | 0/50 |
| Compatible fixed offer in top 20 | Report coverage | 16/50 | 39/50 |
| Returned slots flagged by frozen hard-field labels | Diagnostic review | 280/985 | 3/1609 |

These engineering checks cover apparel and automotive listings. Each of 50 selected offers is paired with one compatible query and one query with a different specification. A sampled offer can miss the top 20 when other compatible products rank higher. Other listings for the requested specification can legitimately appear in an incompatible-control query.

The architecture release gate calls for independent review of 100 offers. That review is still pending.

A slot flag means the returned copy did not appear in the frozen field labels for that query. It is a review signal. The frozen labels use a conservative parser and can miss evidence the engine accepts.

| Field | Keyword compatible shown | Improved compatible shown | Keyword incompatible shown | Improved incompatible shown |
| --- | ---: | ---: | ---: | ---: |
| tyre_size | 1/10 | 6/10 | 0/10 | 0/10 |
| size | 3/10 | 7/10 | 0/10 | 0/10 |
| shoe_size | 2/10 | 9/10 | 0/10 | 0/10 |
| article | 5/10 | 10/10 | 0/10 | 0/10 |
| compat | 5/10 | 7/10 | 0/10 | 0/10 |

Catalog SHA-256 `79cd09dd2a58d604f033f7c8dc20cd390aef86381ea8dd5c2c3e035582bb3208`
Synonyms SHA-256 `53afe9ccd09fbce3341b35244cc745bcfaba8f9f86583875d118dbf10bf827d0`
Frozen test SHA-256 `f5bc41da6b69fba5ce1876495e284c10fd0060c6023afcd5d8543a6fb6dd7c7b`

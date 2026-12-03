# Review of flagged improved-search results

The frozen checker reported three flagged result slots out of 1,609. They represent two listings. Reviewing the raw catalog fields resolves all three flags.

| Frozen check | Returned SKU | Requested | Raw listing evidence | Decision |
| --- | --- | --- | --- | --- |
| final-021 | K017966 | S | `'size': 'S'` in the seller attributes for Miro jacket cotton | Exact size verified |
| final-027 and final-040 | K043716 | XL | `'size': 'XL'` in the seller attributes for Velo jacket wool leather | Exact size verified in both slots |

Both sellers' attribute rows use Python dictionary strings with single quotes. The frozen JSON-only label reader omitted those fields. The search reader can parse them as literal dictionaries. The recorded query results and frozen labels are unchanged. The review is an adjudication of these three flags against the supplied data.

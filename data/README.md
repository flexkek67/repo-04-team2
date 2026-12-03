# Bazario data pack (synthetic)

All data is synthetic. Period: 2026-03-01 to 2026-08-29.

## Files
- `sessions.csv.gz` — a uniform sample of search sessions: session_id, timestamp, visitor_id (hashed; one visitor can search several times), query (as typed), results_top20 (SKUs in the order shown), click_positions (1-based), add_to_cart, purchase, purchased_sku, order_value, zero_result, latency_ms (server-side search latency).
- `catalog.csv.gz` — a slice of the catalog: every SKU that was shown in the sampled sessions, plus a random part of the listings that were never shown. A listing that does not appear here may still exist in the full catalog. Columns: sku, title (as written by the seller), category (as chosen by the seller), seller_id, seller_total_listings (on the whole platform, not in this slice), listed_at, attributes (JSON as filled by the seller; `article` is the part number when the seller gave one), price.
- `synonyms.csv` — the search team's dictionary: term, maps_to, added_at. The engine applies it to queries and to listing titles.
- `zero_result_support.csv` — zero-result searches that buyers reported to support: query, flagged_at, buyer_note.

## How the current engine works
Every word of the query must be found in the listing's title or attribute values (strict AND), after the synonym dictionary is applied. A small typo-correction library handles a missing or an extra letter in dictionary words; it does not handle swapped letters. Results are ordered by keyword relevance weighted with popularity; only the first twenty are logged here.

## Key attributes (what Category Management calls "all key attributes filled")
A listing is complete when every key attribute of its product type is filled. Key attributes by category: {"Apparel and shoes": ["color", "fit", "material", "shoe_size", "size"], "Car parts and accessories": ["axle", "brand_line", "capacity_ah", "color", "compat", "length_mm", "tyre_size"], "Electronics and accessories": ["capacity_mah", "color", "connection", "connector", "length_m", "model", "watt"], "Home and garden": ["bed_size", "color", "diameter_cm", "material", "volume_l"], "Beauty and health": ["color", "count", "hair_type", "shade", "skin_type", "volume_ml"], "Other": ["age", "breed_size", "color", "pages", "pieces", "thickness_mm", "volume_l", "weight_kg"]}. Which of them apply depends on the product type.

## Not included
The full session log, buyer identities, the ranking formula, order contents beyond the item bought from the search page.

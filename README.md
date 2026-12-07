# Bazario Search Prototype

Case 04 · Team 2 · Demo Day. Search the supplied Bazario catalog through one search box for identifiers, exact specifications, categories, and related products.

## What the pilot tests

Bazario’s Search & Discovery PM wants buyers to find a suitable item and complete a purchase. The prototype runs on six departments from the supplied snapshot. The proposed client pilot covers apparel and automotive searches, where buyers frequently reach an empty results page.

The pilot design calls for a two-week, 50/50 visitor-level A/B test. Its targets are a 20% relative reduction in empty searches, a positive purchase-conversion lift with a 95% confidence interval above zero, stable complaint volume and end-to-end p95 latency of at most 200 ms at peak load. Because the synthetic log reaches 222 ms server-side p95 during sale weeks (against the 140 ms case baseline), the proposed production route runs the pilot lookup in parallel under a 40 ms timeout and caps added p95 at 10 ms versus control. The team estimated $38,000 to build the rules-based option and $2,840 per month to operate it at peak load ($4,520 per month under a 3× traffic stress scenario with 6 index and 6 serving replicas). These are design targets and cost estimates. The repository measures offline retrieval quality.

## Run

Install Python 3.10 or later. From the unzipped repository folder, run:

```sh
cd ~/Downloads/repo-04-team2-main
python3 -m bazario.server
```
or

```sh
cd путь до папки bazario если она лежит не в downloads
python3 -m bazario.server
```


Open **http://127.0.0.1:8000/** when the terminal prints the URL. On Windows, use `py -3 -m bazario.server` if the launcher is named `py`. The local index is built at startup. Stop the server with **Ctrl+C**. To use a different port, append `--port 8080`. The prototype runs offline with the Python standard library and includes its data and assets.

## Product details and reference catalog

Click the product name in a search result to see the source, SKU, catalog price, listing date, seller ID and seller-supplied attributes that exist in the synthetic course data. The source has no product photos, inventory status or shop contact information. Fields such as a missing size are left empty and the search may separately show evidence extracted from the title.

Open **Reference catalog** in the header to browse five apparel and footwear products and six automotive products. Filter by category or search by name, size or part number. The specifications are summarized from public retailer pages linked inside each product card. Reference products have their own IDs and are outside the Bazario search comparison and frozen test. Prices and stock for these products are available at the retailer when provided. The offline reference records are in [reference-products.json](data/reference-products.json).

- **Fonts** are local Latin subsets of [Manrope](https://fonts.google.com/specimen/Manrope) and [Roboto](https://fonts.google.com/specimen/Roboto). Both are bundled with their SIL Open Font Licenses in `web/assets/fonts`.

## Search by spelling or subject

Paste a catalog SKU such as `K000147` or a seller part number such as `ST-619995`. Documented identifiers work across the catalog. Seller part numbers also accept lowercase, spaces, or a compact spelling such as `st619995`. A code can be combined with keywords, for example `stelo tyres ST-619995`.

Type either British or American spelling. For example, `tyres` and `tires`, `grey` and `gray`, and `trainers` and `sneakers` return the same ordered results. The search retains the listing title as supplied.

The search recognizes broad departments, product families and brand spellings. If a query has no full match, the page can show related products with **Showing the closest matches for your search.** The [brand list](bazario/catalog_brands.py) covers 240 product brands. The [vehicle make list](bazario/vehicle_makes.py) covers 101 makes. Related matches come from the supplied catalog and keep their original listing data.

| Department | Try searching | Recognized examples |
| --- | --- | --- |
| Apparel and shoes | `Nike sneakers 42`, `H&M hoodie` | EU size, apparel size, colour, material and clothing fit |
| Car parts and accessories | `BMW tyres 205/55R16`, `Michelin`, `carpet` | Tyre size, supported vehicle fit, wiper length, battery capacity and axle |
| Electronics and accessories | `Samsung chargers 65W`, `Anker USB-C cable 2 m` | Power, battery capacity, cable length, connector, connection and known device model |
| Home and garden | `IKEA bedding king`, `Tefal pans 24 cm` | Bed size, diameter, volume, material and colour |
| Beauty and health | `Nivea shampoo 50 ml`, `L'Oréal shampoo dry hair` | Volume, hair or skin type, shade and pack count |
| Other | `LEGO building blocks 300 pcs`, `Royal Canin 7 kg` | Piece count, age, weight, notebook pages, yoga mat thickness and backpack volume |

Wide searches distribute the first page across product types. Select **Show first 20 matches** to access pagination. SKU and part number remain exact. When a query specifies a catalog size, unit, or supported attribute, the related results must still have matching evidence. Vehicle or device fit is confirmed only when the listing supports it.

## Check the prototype

These queries exercise the normal search, size normalization, and recovery after an unsupported part number. The example buttons enter and submit each query.

| Scenario | Input | Expected behavior |
| --- | --- | --- |
| Typical | `arvin jacket black XL` | The search returns 4 listings with verified size XL. K009723 displays an XL size chip and its evidence source. The keyword approximation returns 6 results. |
| Hard | `stelo winter tyres 205/55/r 16` | The search recognizes `205/55 R16` and finds 34 listings. A direct API comparison returns zero matches for the keyword baseline. K017354 is verified from the title even though the structured tyre size is absent. Five conflicting listings are withheld. |
| Failure | `kessa boots K E 424077` | K040131 exists, but search misses it because the part-number prefix is split. Open **View review queue** to show the event and reason. Close the queue and choose **Search with corrected number** to find K040131. |

Request text, evidence and counts work with the supplied catalog version. The review ID is local. Repeating a failed query increments its attempt count.

## Architecture

At startup, the catalog and synonym dictionary build a keyword index and a separate index keyed by verified specifications. The second index covers the entire 73,918-listing snapshot. It extracts catalog specifications from titles and seller attributes. The original apparel and automotive pilot covers 27,006 assigned listings. Conflicting title and attribute values are withheld when that specification is requested. The SKU lookup and exact article index cover every category. Unknown values are left blank.

Each request runs the baseline. For an eligible request, the extension looks up the normalized fields, checks the remaining keywords, keeps compatible baseline matches in their original order, and adds verified candidates. The search also uses department and product-type associations across the full catalog. The API and offline evaluation retain the keyword baseline for comparison. The group rules use assigned departments and explicit product types in titles, including identifiable items listed under Other. Results show the evidence source, the catalog SKU and the subset displayed. Reviewable misses go to `var/review.sqlite3` for a local catalog or search-team review. This implements the rules-only option A in the team’s pilot architecture.

## Evaluation

The [Demo Day evaluation](evaluation/defense-results.md) reports results and limits for 100 distinct offers and a separate two-week replay of the synthetic session log. Both inputs were frozen before scoring Bazario 1.5.1. The [frozen inputs](evaluation/defense-inputs.json) and [per-query results](evaluation/defense-results.json) include the evidence and outcomes. The reproduction command also generates a blank independent review sheet.

To reproduce the Demo Day report in a separate directory, run:

```sh
python3 -m evaluation.defense --write var/defense
```

The earlier engineering benchmark is retained for regression checks:

```sh
python3 -m evaluation.evaluate
```

Run the search regression and business-requirement checks separately with `python3 -m unittest discover -s evaluation`. These verify buyer queries (half shoe sizes, wireless alternatives, known device fit, part-number recovery), catalog scope without mandatory seller attributes, zero wrong hard matches on the frozen benchmarks, preserved baseline ordering for compatible hits, the 40 ms parallel lookup budget, and graceful HTTP fallback when the local review queue is unavailable.

### Business requirements verification

Summary of local benchmark, session-log, and server stress checks against Case 04 and pilot architecture gates:

| Business requirement / Gate | Target threshold | Local verification result | Status |
| --- | --- | --- | --- |
| Automated unit & business-gate tests (`unittest`) | 15 / 15 passing | **15 / 15 `OK`** | Pass |
| Hard-field safety (Demo Day & engineering controls) | **0 / 50 (0.0%)** wrong hard matches | **0 / 50 (0.0%)** in both sets; **0 / 1,597** Demo Day slots flagged | Pass |
| Demo Day frozen compatible retrieval (top 20) | Above `14 / 50 (28.0%)` baseline | **39 / 50 (78.0%)** (+50.0 pp across 5 fields) | Pass |
| Two-week purchase replay (`248` sessions) | No loss vs `122 / 248 (49.2%)` baseline | **127 / 248 (51.2%)** (+8 gained; 3 withheld conflicts/spam) | Pass |
| Empty-result recovery (6-month log sample, `n = 11,084`) | Pilot **≥ 20%** relative drop; platform **< 6%** empty | **68.3% relative drop** (`7,575 / 11,084` recovered) | Pass |
| Single-article failed query recovery (`n = 2,895`) | **≥ 25** verified matches per 100 queries | **41.3 per 100** (`1,196 / 2,895 = 41.3%`) | Pass |
| Buyer support zero-result tickets (`n = 2,000`) | Diagnostic ticket recovery | **71.7% recovered** (`1,434 / 2,000`) | Pass |
| In-process lookup & local HTTP stress latency | Lookup **≤ 40 ms** (`≤ +10 ms` p95); `81.6 req/s` at `3×` | Engine **`p95 = 3.6 ms`**; HTTP **`790.9 req/s`** (`p95 = 27.2 ms`) | Pass |
| Case 04 budget & seller constraints | Build **≤ $50k**, OpEx **≤ $8k/mo**, 0 seller rules | Build **$38,000**, OpEx **$2,840/mo** (**$4,520/mo** at `3×`) | Pass |

[Business verification report](evaluation/business-verification.md) · [Results table](evaluation/results.md) · [Per-case output](evaluation/results.json) · [Review of flagged slots](evaluation/review.md)

The engineering holdout covers five fields in apparel and automotive. Each of 50 sampled offers has a compatible query and an incompatible control, giving 100 checks. The engineering threshold is **zero incompatible selected offers among the 50 controls**. We also report how many of the 50 compatible offers reached the top 20 and review flagged slots. The evaluation verifies the checksums of the frozen cases, catalog and synonym dictionary.

The generator selects held-out offers by a fixed salted hash of field and SKU. It derives labels from the supplied titles and attributes without calling either engine. The published set is reused to check releases for regressions. Both engines index the same catalog. The production release decision still requires an independent review of 100 offers, a live A/B test and a peak-load measurement.

## Known failures and fallbacks

| Cause | Catalog example or symptom | Current behavior |
| --- | --- | --- |
| Unsupported part-number spelling | `kessa boots K E 424077` has a real catalog match at K040131 | Warn the buyer, suggest the compact spelling, and record a review event. |
| Conflicting evidence | K021474 mentions several tyre sizes and has a different structured size | Withhold the listing when it would otherwise be a candidate for `205/55 R16`. |
| Missing exact specification | K000330 has neither a tyre size in its title nor a structured size | Require evidence for the requested size. If no other listing verifies it, show the empty state and log the miss. |
| Limited interpretation | Unsupported vehicle models, arbitrary sizes, and free-text compatibility claims | Use known fields and the keyword route where applicable. Confirm unfamiliar fit claims manually. |
| Local review database unavailable | Storage is unavailable or read-only when recording a miss | Return the search result and tell the buyer the review queue is temporarily unavailable. |

## Data, versions and stand-ins

- **Catalog and dictionary** use the synthetic course data, copied as supplied. See [data dictionary](data/README.md). Session logs and support tickets are unnecessary for startup and are omitted from the archive. Catalog and dictionary hashes are in the results table.
- **Current search stand-in** is `keyword-and-v3`: exact identifier lookup or a strict token AND approximation with shared spelling normalization, the supplied dictionary, title-token overlap, and SKU order. The proprietary popularity ranker and production typo library are unavailable.
- **Model** is `verified-fields-and-associations-v7`: deterministic field checks and catalog associations. No external model or API key is required. Prototype version is `1.5.1`.
- **Storage and operations stand-ins** are a read-only snapshot loaded at launch and a local SQLite review queue. The production catalog change stream, live traffic, and assignment to a real team are outside this local run.
- **Editorial image** is an ImageGen studio illustration of a black winter tyre beside a red workwear jacket against a rich blue background. Catalog listings display the supplied titles, SKUs and prices. The image is [bundled here](web/assets/catalog-editorial.jpg).

The folder contains everything needed for a team GitHub repository. Use GitHub’s **Code → Download ZIP** for the repository archive when submitting through Classroom.

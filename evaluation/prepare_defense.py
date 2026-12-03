"""Freeze the Demo Day evaluation inputs before running either search engine."""
import argparse
import csv
import gzip
import hashlib
import json
import re
from pathlib import Path

from evaluation.freeze import APPAREL, AUTO, CATALOG, FAMILIES, canonical, label, query_value, read_rows

EVALUATION = CATALOG.parents[1] / "evaluation"
DATA = CATALOG.parent
ROOT = DATA.parent
PERIOD = ("2026-08-16", "2026-08-29")


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else (
            hashlib.sha256(source.read()).hexdigest()
        )


def query_key(text):
    return tuple(re.findall(r"[^\W_]+", text.casefold()))


def replay_cases(path, categories):
    cases = []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            date = row["timestamp"][:10]
            sku = row["purchased_sku"]
            query = row["query"].strip()
            if (PERIOD[0] <= date <= PERIOD[1] and query and row["purchase"] == "1"
                    and sku in categories and sku in row["results_top20"].split()):
                cases.append({"date": date, "sku": sku, "query": query, "department": categories[sku]})
    return cases


def offer_cases(rows, excluded_skus, excluded_queries):
    cases = []
    occupied_skus, occupied_queries = set(excluded_skus), set(excluded_queries)
    for field, (department, product, title_product, _, values) in FAMILIES.items():
        display = {canonical(field, value): value for value in values}
        candidates = sorted(rows, key=lambda pair: hashlib.sha256(
            f"bazario-team2-demo-day-final-2026/{field}/{pair[0]['sku']}".encode()
        ).digest())
        expected = {True: 0, False: 0}
        for row, attrs in candidates:
            sku = row["sku"]
            brand = attrs.get("brand") if isinstance(attrs, dict) else None
            if (sku in occupied_skus or row["category"] != department or not brand
                    or not re.match(rf"{re.escape(brand)}\s+{title_product}\b", row["title"], re.I)):
                continue
            known, source = label(field, row, attrs)
            if field == "article":
                if not re.fullmatch(r"[A-Z]{2}\d{6}", known):
                    continue
                matched = f"{known[:2]}-{known[2:]}"
                other = matched[:-1] + str((int(matched[-1]) + 1) % 10)
            else:
                if known not in display:
                    continue
                matched = display[known]
                other = values[(values.index(matched) + 1) % len(values)]
            for compatible in sorted(expected, key=lambda yes: (expected[yes], not yes)):
                if expected[compatible] == 10:
                    continue
                requested = matched if compatible else other
                formatted = query_value(field, requested, alternate=expected[compatible] % 2 == 0)
                query = f"{brand.lower()} {product} {formatted}"
                query_id = query_key(query)
                if query_id in occupied_queries:
                    continue
                cases.append({
                    "id": f"H{len(cases) + 1:03d}", "department": department, "query": query, "sku": sku,
                    "field": field, "requested": canonical(field, requested), "known": known,
                    "expected_offer": compatible, "title": row["title"], "seller_attributes": attrs, "source": source,
                })
                expected[compatible] += 1
                occupied_skus.add(sku)
                occupied_queries.add(query_id)
                break
            if sum(expected.values()) == 20:
                break
        if sum(expected.values()) != 20:
            raise ValueError(f"{field} has insufficient disjoint cases: {expected}")
    return cases


def prepare(sessions, development):
    rows = list(read_rows())
    categories = {row["sku"]: row["category"] for row, _ in rows if row["category"] in {APPAREL, AUTO}}
    replay = replay_cases(sessions, categories)
    prior = [case for source in (EVALUATION / "frozen-offers.json", development)
             for case in json.loads(source.read_text())["cases"]]
    demo_skus = {"K000147", "K009723", "K017354", "K040131"}
    holdout = offer_cases(
        rows, {case["sku"] for case in prior + replay} | demo_skus,
        {query_key(case["query"]) for case in prior + replay},
    )
    inputs = [CATALOG, DATA / "synonyms.csv", *sorted((ROOT / "bazario").glob("*.py"))]
    return {
        "version": "bazario-demo-day-final-v2",
        "prototype_inputs": {path.relative_to(ROOT).as_posix(): digest(path) for path in inputs},
        "source_sha256": {"sessions": digest(sessions), "development": digest(development),
                          "previous_holdout": digest(EVALUATION / "frozen-offers.json")},
        "period": list(PERIOD),
        "holdout": holdout,
        "replay": replay,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sessions", required=True, type=Path)
    parser.add_argument("--development", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    payload = prepare(args.sessions, args.development)
    with args.output.open("x", encoding="utf-8") as target:
        json.dump(payload, target, ensure_ascii=False, indent=2)
        target.write("\n")
    print(f"Frozen {len(payload['holdout'])} holdout cases and {len(payload['replay'])} replay sessions.")
    print(f"Input SHA-256: {digest(args.output)}")


if __name__ == "__main__":
    main()

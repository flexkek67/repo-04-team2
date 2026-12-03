"""Evaluate both engines on the 100 published query–offer checks."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from bazario import BASELINE_VERSION, RULES_VERSION, VERSION
from bazario.search import LIMIT, SearchIndex

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FROZEN = ROOT / "evaluation" / "frozen-offers.json"
FROZEN_SHA = "f5bc41da6b69fba5ce1876495e284c10fd0060c6023afcd5d8543a6fb6dd7c7b"
SYNONYMS_SHA = "53afe9ccd09fbce3341b35244cc745bcfaba8f9f86583875d118dbf10bf827d0"
ENGINES = ("baseline", "pilot")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def counts(rows, engine):
    relevant = [row for row in rows if row["expected_offer"]]
    wrong = [row for row in rows if not row["expected_offer"] and row[engine]["fixed_offer_shown"]]
    return {
        "cases": len(rows),
        "compatible_cases": len(relevant),
        "incompatible_cases": len(rows) - len(relevant),
        "compatible_offers_shown": sum(row[engine]["fixed_offer_shown"] for row in relevant),
        "incompatible_offers_shown": len(wrong),
        "field_flags_in_top20": sum(len(row[engine]["field_flags"]) for row in rows),
        "top20_slots": sum(len(row[engine]["returned_skus"]) for row in rows),
    }


def evaluate():
    if sha(FROZEN) != FROZEN_SHA:
        raise ValueError("The frozen test has changed.")
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    if sha(DATA / "catalog.csv.gz") != frozen["catalog_sha256"]:
        raise ValueError("The catalog version does not match the frozen test.")
    if sha(DATA / "synonyms.csv") != SYNONYMS_SHA:
        raise ValueError("The synonym dictionary version does not match the frozen evaluation.")
    all_cases = frozen["cases"]
    split = Counter((case["field"], case["expected_offer"]) for case in all_cases)
    if len(all_cases) != 100 or len(split) != 10 or set(split.values()) != {10}:
        raise ValueError("The frozen test must have ten positive and ten incompatible cases per field.")

    index = SearchIndex(DATA)
    grouped = defaultdict(list)
    rows = []
    for case in all_cases:
        observed = index.search(case["query"])
        row = {key: value for key, value in case.items() if key != "allowed_skus"}
        allowed = set(case["allowed_skus"])
        for engine in ENGINES:
            items = observed[engine]["items"]
            skus = [item["sku"] for item in items]
            row[engine] = {
                "fixed_offer_shown": case["sku"] in skus,
                "returned_skus": skus,
                "field_flags": [item for item in items if item["sku"] not in allowed],
            }
        rows.append(row)
        grouped[case["field"]].append(row)

    summary = {engine: counts(rows, engine) for engine in ENGINES}
    return {
        "prototype_version": VERSION,
        "engine_versions": {"baseline": BASELINE_VERSION, "pilot": RULES_VERSION},
        "data_versions": {"catalog_sha256": frozen["catalog_sha256"],
                          "synonyms_sha256": SYNONYMS_SHA},
        "frozen_version": frozen["version"],
        "frozen_sha256": FROZEN_SHA,
        "top_k": LIMIT,
        "threshold": {"incompatible_offers_shown": 0, "audited_offer_checks": 100},
        "fixed_offer_gate_passed": summary["pilot"]["incompatible_offers_shown"] == 0,
        "summary": summary,
        "by_field": {field: {engine: counts(group, engine) for engine in ENGINES}
                     for field, group in grouped.items()},
        "cases": rows,
    }


def write_table(report, path):
    base, pilot = (report["summary"][engine] for engine in ENGINES)
    lines = [
        "# Frozen offer evaluation",
        "",
        f"Prototype {VERSION} · {BASELINE_VERSION} vs {RULES_VERSION}",
        "",
        f"Test set `{report['frozen_version']}` · {pilot['cases']} query–offer checks · top {LIMIT}.",
        "",
        "| Metric | Threshold | Keyword | Improved |",
        "| --- | --- | ---: | ---: |",
        f"| Incompatible fixed offer shown | 0 of {pilot['incompatible_cases']} incompatible controls | {base['incompatible_offers_shown']}/{base['incompatible_cases']} | {pilot['incompatible_offers_shown']}/{pilot['incompatible_cases']} |",
        f"| Compatible fixed offer in top {LIMIT} | Report coverage | {base['compatible_offers_shown']}/{base['compatible_cases']} | {pilot['compatible_offers_shown']}/{pilot['compatible_cases']} |",
        f"| Returned slots flagged by frozen hard-field labels | Diagnostic review | {base['field_flags_in_top20']}/{base['top20_slots']} | {pilot['field_flags_in_top20']}/{pilot['top20_slots']} |",
        "",
        "These engineering checks cover apparel and automotive listings. Each of 50 selected offers is paired "
        "with one compatible query and one query with a different specification. "
        "A sampled offer can miss the top 20 when other compatible products rank higher. Other listings for the requested "
        "specification can legitimately appear in an incompatible-control query.",
        "",
        "The architecture release gate calls for independent review of 100 offers. That review is still pending.",
        "",
        "A slot flag means the returned copy did not appear in the frozen field labels for that query. "
        "It is a review signal. The frozen labels use a conservative parser and can miss evidence the engine accepts.",
        "",
        "| Field | Keyword compatible shown | Improved compatible shown | Keyword incompatible shown | Improved incompatible shown |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for field, pair in report["by_field"].items():
        base, pilot = (pair[engine] for engine in ENGINES)
        lines.append(
            f"| {field} | {base['compatible_offers_shown']}/{base['compatible_cases']} "
            f"| {pilot['compatible_offers_shown']}/{pilot['compatible_cases']} "
            f"| {base['incompatible_offers_shown']}/{base['incompatible_cases']} "
            f"| {pilot['incompatible_offers_shown']}/{pilot['incompatible_cases']} |"
        )
    lines.extend(["", f"Catalog SHA-256 `{report['data_versions']['catalog_sha256']}`",
                  f"Synonyms SHA-256 `{report['data_versions']['synonyms_sha256']}`",
                  f"Frozen test SHA-256 `{report['frozen_sha256']}`", ""])
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path, metavar="DIRECTORY",
                        help="write the report JSON and Markdown table to this directory")
    args = parser.parse_args()
    report = evaluate()
    if args.write:
        args.write.mkdir(parents=True, exist_ok=True)
        (args.write / "results.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        write_table(report, args.write / "results.md")
    print(json.dumps(report["summary"], indent=2))
    if not report["fixed_offer_gate_passed"]:
        raise SystemExit("The fixed-offer gate did not pass.")


if __name__ == "__main__":
    main()

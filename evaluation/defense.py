"""Reproduce the fixed Demo Day holdout and two-week historical replay."""
import argparse
import ast
import csv
import json
from collections import Counter
from pathlib import Path

from bazario import BASELINE_VERSION, RULES_VERSION, VERSION
from bazario.search import LIMIT, SearchIndex
from evaluation.freeze import label, read_rows
from evaluation.prepare_defense import DATA, EVALUATION, ROOT, digest, query_key

INPUTS = EVALUATION / "defense-inputs.json"
INPUTS_SHA = "f758643c0965783cd8e77f2ca4274e87d81cde2a7d9803cb9afb7684ad9a46c3"
ENGINES = ("baseline", "pilot")


def load_inputs():
    if digest(INPUTS) != INPUTS_SHA:
        raise ValueError("The Demo Day evaluation inputs changed.")
    inputs = json.loads(INPUTS.read_text())
    for path, expected in inputs["prototype_inputs"].items():
        if digest(ROOT / path) != expected:
            raise ValueError(f"{path} differs from the frozen prototype inputs.")
    holdout = inputs["holdout"]
    keys = {query_key(case["query"]) for case in holdout}
    skus = {case["sku"] for case in holdout}
    counts = Counter((case["field"], case["expected_offer"]) for case in holdout)
    if len(holdout) != 100 or len(keys) != 100 or len(skus) != 100 or len(counts) != 10 or set(counts.values()) != {10}:
        raise ValueError("The holdout must have 100 distinct queries and offers, balanced by field and expected match.")
    if any(case["sku"] in skus or query_key(case["query"]) in keys for case in inputs["replay"]):
        raise ValueError("An offer or query overlaps between the holdout and replay.")
    return inputs


def evidence_rows():
    rows = {}
    for row, attrs in read_rows():
        if attrs is None:
            try:
                attrs = ast.literal_eval(row["attributes"])
            except (ValueError, SyntaxError):
                attrs = None
        rows[row["sku"]] = row, attrs
    return rows


def observe(index, cases, evidence=None):
    results = []
    for case in cases:
        found = index.search(case["query"])
        row = dict(case)
        for engine in ENGINES:
            skus = [item["sku"] for item in found[engine]["items"]]
            row[engine] = {"target_rank": skus.index(case["sku"]) + 1 if case["sku"] in skus else None,
                           "count": found[engine]["count"]}
        if evidence is not None:
            row["improved_flags"] = [
                {"sku": item["sku"], "title": item["title"]}
                for item in found["pilot"]["items"]
                if item["sku"] not in evidence or label(case["field"], *evidence[item["sku"]])[0] != case["requested"]
            ]
        results.append(row)
    return results


def hits(rows, engine):
    return sum(row[engine]["target_rank"] is not None for row in rows)


def write_review(path, rows):
    columns = ("id", "department", "query", "sku", "field", "title", "seller_attributes",
               "reviewer", "verdict", "evidence_note")
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row | {"seller_attributes": json.dumps(row["seller_attributes"], ensure_ascii=False)})


def evaluate(output):
    inputs = load_inputs()
    index = SearchIndex(DATA)
    holdout = observe(index, inputs["holdout"], evidence_rows())
    replay = observe(index, inputs["replay"])
    positive = [row for row in holdout if row["expected_offer"]]
    controls = [row for row in holdout if not row["expected_offer"]]
    flagged_slots = sum(len(row["improved_flags"]) for row in holdout)
    stats = {
        "holdout_compatible": {engine: hits(positive, engine) for engine in ENGINES},
        "holdout_incompatible": {engine: hits(controls, engine) for engine in ENGINES},
        "replay_coverage": {engine: hits(replay, engine) for engine in ENGINES},
        "replay_paired_counts": {
            "only_keyword": sum(row["baseline"]["target_rank"] is not None and row["pilot"]["target_rank"] is None
                                for row in replay),
            "only_improved": sum(row["pilot"]["target_rank"] is not None and row["baseline"]["target_rank"] is None
                                 for row in replay),
        },
        "improved_returned_slots": sum(min(row["pilot"]["count"], LIMIT) for row in holdout),
        "improved_slots_flagged": flagged_slots,
    }

    def report_line(title, key, total):
        left, right = (stats[key][engine] for engine in ENGINES)
        return f"| {title} | {left}/{total} ({left / total:.1%}) | {right}/{total} ({right / total:.1%}) |"

    start, end = inputs["period"]
    count = len(replay)
    lines = [
        "# Demo Day search evaluation", "",
        f"Bazario {VERSION} · {BASELINE_VERSION} versus {RULES_VERSION} · input `{inputs['version']}`.",
        "",
        "| Check | Keyword | Improved |", "| --- | ---: | ---: |",
        report_line("Compatible frozen target in top 20", "holdout_compatible", len(positive)),
        report_line("Incompatible frozen target in top 20 (threshold 0)", "holdout_incompatible", len(controls)),
        report_line("Historical purchased target in top 20", "replay_coverage", count),
        "",
        f"The frozen set contains {len(holdout)} distinct apparel and automotive offers through five fields. "
        f"The automated evidence check flagged {flagged_slots} of {stats['improved_returned_slots']} returned slots "
        "on the improved engine. Each flag points to an item the evidence checker could not validate. "
        "Independent human review of the 100 selected offers is pending.",
        "",
        f"The replay covers {count} completed synthetic search sessions from {start} through {end}, inclusive. "
        "Each selected session ended with the purchase of an apparel or automotive SKU shown by the original search. "
        "The original query and that purchased SKU were fixed before scoring. "
        "Both comparisons measure whether the predetermined target SKU reaches the top 20. "
        "The frozen targets were labeled from the catalog. The replay uses the purchased SKU as a relevance proxy.",
        "",
        "Because the replay selects recorded purchases, it cannot estimate conversion lift, "
        "the overall empty-result rate, or latency under production load. "
        "The synthetic log also favors products exposed by the original ranker. "
        "The two scores come from different query mixes.",
        "",
        f"Frozen input SHA-256 `{INPUTS_SHA}`.",
    ]
    output.mkdir(parents=True, exist_ok=True)
    write_review(output / "defense-review.csv", inputs["holdout"])
    (output / "defense-results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    report = {"prototype_version": VERSION, "input_sha256": INPUTS_SHA, "stats": stats,
              "holdout": holdout, "replay": replay}
    (output / "defense-results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf-8")
    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", required=True, type=Path)
    evaluate(parser.parse_args().write)


if __name__ == "__main__":
    main()

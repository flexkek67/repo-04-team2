"""Build the course holdout from source fields without importing the search engine."""
import argparse
import csv
import gzip
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data/catalog.csv.gz"
SALT = "bazario-case04-team2-offers-v1"
APPAREL = "Apparel and shoes"
AUTO = "Car parts and accessories"
TIRES = ("195/65 R15", "205/55 R16", "215/60 R16", "225/45 R17", "235/55 R18")
SIZES = ("XS", "S", "M", "L", "XL", "XXL")
CARS = ("Astra-K", "Kodar X", "Lima 5", "Solara 3", "Terra 7", "Vento II")
FAMILIES = {
    "tyre_size": (AUTO, "winter tyres", r"winter (?:tyres|tires)", r"\b[123]\d{2}/\d{2}\s*R\d{2}\b", TIRES),
    "size": (APPAREL, "jacket", r"jacket", r"\b(?:XXL|XL|XS|S|M|L)\b", SIZES),
    "shoe_size": (APPAREL, "boots", r"boots", r"(?<![\w-])(?:3[6-9]|4[0-6])(?![\w-])", tuple(map(str, range(36, 47)))),
    "article": (AUTO, "oil filter", r"oil filter", r"\b[A-Z]{2}-\d{6}\b", ()),
    "compat": (AUTO, "brake pads", r"brake pads", r"\b(?:" + "|".join(map(re.escape, CARS)) + r")\b", CARS),
}


def read_rows():
    with gzip.open(CATALOG, "rt", encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            if row["category"] not in {APPAREL, AUTO}:
                continue
            try:
                attrs = json.loads(row["attributes"])
            except json.JSONDecodeError:
                # Unclean source rows are outside the sampling frame for this holdout.
                attrs = None
            yield row, attrs


def canonical(field, value):
    if field == "tyre_size":
        return value.upper().replace(" ", "")
    return re.sub(r"[\s-]", "", value).upper()


def label(field, row, attrs):
    """Independent, conservative evidence check for the audit's five field types."""
    category, _, product, pattern, _ = FAMILIES[field]
    if row["category"] != category:
        return "", ""
    title = row["title"]
    matches = {canonical(field, v) for v in re.findall(pattern, title, flags=re.I)}
    if field == "article":
        # Compact codes also count when the catalog spells them this way.
        matches.update(re.findall(r"\b[A-Z]{2}\d{6}\b", title.upper()))
    if field in {"size", "shoe_size", "compat", "tyre_size"} and not re.search(
        {"size": r"\b(?:jacket|coat|hoodie|shirt|tee|jeans|dress|denims|gown|bomber|denim pants|tshirt)\b",
         "shoe_size": r"\b(?:boots|trainers|sneakers|running shoes)\b",
         "tyre_size": r"\b(?:tyres|tires|winter rubber)\b",
         "compat": r"\b(?:pads|filters?|mats|liners|wipers?|batter(?:y|ies)|blades)\b"}[field],
        title, re.I
    ):
        matches.clear()
    attribute = attrs.get(field) if isinstance(attrs, dict) else None
    if isinstance(attribute, str) and attribute:
        matches.add(canonical(field, attribute))
    if len(matches) != 1:
        return "", ""
    return matches.pop(), "listing attribute" if attribute else "listing title"


def query_value(field, value, alternate):
    if field == "tyre_size":
        width, aspect, diameter = re.fullmatch(r"(\d+)/(\d+) R(\d+)", value).groups()
        return f"{width}/{aspect} R{diameter}" if not alternate else f"{width}-{aspect}/r {diameter}"
    if field == "size":
        words = dict(zip(SIZES, ("extra small", "small", "medium", "large", "extra large", "double extra large")))
        return f"size {words[value]}" if alternate else value
    if field == "shoe_size":
        return f"EU {value}" if alternate else value
    if field in {"article", "compat"} and alternate:
        return value.replace("-", "").replace(" ", "")
    return value


def build(split):
    rows = list(read_rows())
    cases = []
    for field, (category, product, title_product, _, values) in FAMILIES.items():
        candidates = []
        ground_truth = {}
        display_values = {canonical(field, value): value for value in values}
        for row, attrs in rows:
            value, origin = label(field, row, attrs)
            if not value:
                continue
            ground_truth.setdefault(value, []).append(row["sku"])
            if not isinstance(attrs, dict) or row["sku"] == "K040131":
                continue
            brand = attrs.get("brand")
            title = row["title"]
            if row["category"] == category and brand and re.match(
                rf"{re.escape(brand)}\s+{title_product}\b", title, re.I
            ):
                stamp = hashlib.sha256(f"{SALT}/{field}/{row['sku']}".encode()).hexdigest()
                if (int(stamp[:8], 16) % 5 == 0) == (split == "final"):
                    candidates.append((stamp, row, brand, value, origin))

        seen = set()
        selected = 0
        for _, row, brand, value, origin in sorted(candidates, key=lambda candidate: candidate[0]):
            if len(value) != 8 and field == "article":
                continue
            if field != "article" and value not in display_values:
                continue
            form = display_values.get(value, value[:2] + "-" + value[2:])
            if field == "article":
                chars = list(form)
                chars[-1] = str((int(chars[-1]) + 1) % 10)
                wrong = "".join(chars)
            else:
                wrong = values[(values.index(form) + 1) % len(values)]
            key = (brand, value)
            if key in seen:
                continue
            seen.add(key)
            alternate = selected % 2 == 0
            for wanted, matches in ((form, True), (wrong, False)):
                canonical_value = canonical(field, wanted)
                cases.append({
                    "id": f"{split}-{len(cases) + 1:03d}",
                    "query": f"{brand.lower()} {product} {query_value(field, wanted, alternate)}",
                    "sku": row["sku"],
                    "field": field,
                    "requested": canonical_value,
                    "known": value,
                    "source": origin,
                    "expected_offer": matches,
                    "allowed_skus": sorted(ground_truth.get(canonical_value, ())),
                })
            selected += 1
            if selected == 10:
                break
        if selected != 10:
            raise ValueError(f"{field}: selected {selected} offers")
    return {
        "version": f"bazario-offers-{split}-v1",
        "catalog_sha256": hashlib.sha256(CATALOG.read_bytes()).hexdigest(),
        "label_method": "Catalog evidence, ten hash-selected offers per hard field with one compatible and one incompatible query for each offer.",
        "cases": cases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["development", "final"])
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    options.output.write_text(json.dumps(build(options.split), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

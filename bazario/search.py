"""In-memory keyword search with a separate exact-field index."""
import ast
import csv
import gzip
import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path

from bazario.associations import (
    APPAREL,
    AUTO,
    DEPARTMENT_DISPLAY_FAMILIES,
    ELECTRONICS,
    GROUP_DEPARTMENTS,
    OTHER,
    LABELS as ASSOCIATION_LABELS,
    LINK_WORDS,
    OTHER_TYRE_VEHICLE,
    TYRE_SUBJECT,
    UNPARSED_TYRE_SIZE,
    associate,
    normalize_english,
    product_groups,
    tyre_qualifiers,
)
from bazario.catalog_brands import catalog_brand, catalog_brand_intent
from bazario.specifications import (
    SPECIFICATIONS, UNSUPPORTED_MEASUREMENT, canonical_number, display_value,
    listing_specifications, search_specifications,
)
from bazario.vehicle_makes import vehicle_make

SCOPE = {APPAREL, AUTO}
LIMIT = 20
RELATED_NOTICE = "Showing the closest matches for your search."

WORD = re.compile(r"[^\W_]+")
SKU = re.compile(r"(?<![\w])k[\s-]*(\d{6})(?![\w])")
IDENTIFIER_PREFIX = re.compile(r"^(?:(?:sku|article(?: number)?|part(?: number)?|артикул)[\s:#]+|#\s*)")
ARTICLE = re.compile(r"(?<![\w])([a-z]{2})[\s-]*(\d{6})(?![\w])")
SPLIT_ARTICLE = re.compile(r"(?<![\w])([a-z])[\s-]+([a-z])[\s-]+(\d{6})(?![\w])")
TYRE = re.compile(r"(?<![\w])([123]\d{2})[\s/-]*(\d{2})[\s/-]*r[\s/-]*(\d{2})(?![\w])")
FOOTWEAR = re.compile(r"\b(?:boots?|trainers?|sneakers?|running shoes?|ankle boots?)\b")
CLOTHING = re.compile(r"\b(?:jackets?|coats?|hoodies?|(?:t[ -]?)?shirts?|tees?|jeans|dress(?:es)?|denims|gowns?|bombers?|denim pants)\b")
AUTO_QUALIFIER = re.compile(r"\b(?:auto(?:motive)?|cars?|vehicles?)\b")
AUTO_PRODUCT = re.compile(r"\b(?:tyres?|tires?|winter rubber|brake|pads|mats|carpets?|floor mat|liners|filters?|wipers?|blades|batter(?:y|ies))\b")
_SHOE_AMOUNT = r"\d{1,2}(?:[.,]\d+)?"
EU = re.compile(rf"\b(?:eu[\s-]*({_SHOE_AMOUNT})|({_SHOE_AMOUNT})[\s-]*eu)\b")
SHOE_NUMBER = re.compile(rf"(?<![\w.,-])({_SHOE_AMOUNT})(?![\w-]|[.,]\d)")
_NON_EU = r"(?:u\.?\s*[sk]\.?|au|jp|cn|br|american|british|australian|japanese|mondopoint)"
_SHOE_MODIFIERS = (
    r"(?:[\s-]+(?:size|shoes?|sneakers?|trainers?|boots?|wide|narrow|men(?:['’]s|s)?|women(?:['’]s|s)?|kids?))*[\s-]*"
)
NON_EU_SHOE = re.compile(rf"\b(?:{_NON_EU}{_SHOE_MODIFIERS}{_SHOE_AMOUNT}|{_SHOE_AMOUNT}{_SHOE_MODIFIERS}{_NON_EU})\b")
SHOE_FRACTION = re.compile(r"\d\s*[/⁄]\s*\d")
SIGNED_OR_RANGE = re.compile(r"(?<![\w/-])-\s*\d|(?<!\w)\d+(?:[.,]\d+)?\s*-\s*\d")
LETTER_SIZE = re.compile(r"\b(?:xxl|xl|xs|s|m|l)\b")
SIZE_WORD = re.compile(r"\b(?:size\s+)?(double extra large|extra small|extra large|small|medium|large)\b")
SIZE_NAMES = {
    "double extra large": "XXL", "extra small": "XS", "extra large": "XL",
    "small": "S", "medium": "M", "large": "L",
}
VEHICLES = {
    "astrak": "Astra-K", "kodarx": "Kodar X", "lima5": "Lima 5",
    "solara3": "Solara 3", "terra7": "Terra 7", "ventoii": "Vento II",
}
VEHICLE = re.compile(r"\b(?:astra[\s-]*k|kodar[\s-]*x|lima[\s-]*5|solara[\s-]*3|terra[\s-]*7|vento[\s-]*ii)\b")
LENGTH = re.compile(r"(?<![\w.,])(\d{3}(?:[.,]\d+)?)(?:\s*-?\s*(?:mm|millimet(?:er|re)s?))?(?!\w|[.,]\d)")
CAPACITY = re.compile(r"(?<![\w.,])(\d{2,3}(?:[.,]\d+)?)(?:\s*-?\s*(?:ah|amp(?:ere)?[ -]?hours?))?(?!\w|[.,]\d)")
CONTEXTUAL_UNIT = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*-?\s*(?:mm|millimet(?:er|re)s?|ah|amp(?:ere)?[ -]?hours?"
    r"|pcs?|pieces?|tablets?|capsules?|blocks?)\b"
)
AXLE = re.compile(r"\b(?:front|rear)\b")
LABELS = {
    "tyre_size": "Tyre size", "size": "Apparel size", "shoe_size": "EU shoe size",
    "sku": "SKU", "article": "Part number", "compat": "Vehicle fit", "length_mm": "Wiper length",
    "capacity_ah": "Battery capacity", "axle": "Axle",
} | {field: detail.label for field, detail in SPECIFICATIONS.items()}
REASONS = {
    "unsupported_format": "The search could not read that part-number format.",
    "ambiguous_request": "The request contains conflicting specifications. Try searching for one value at a time.",
    "unsupported_measurement": "The catalog cannot verify the requested measurement.",
    "unsupported_shoe_scale": "This catalog lists EU shoe sizes. Enter an EU size to search for a verified match.",
    "unverified_match": "The catalog has related listings, but their details do not verify this specification.",
    "no_exact_match": "No listing in this catalog snapshot matched the requested specification.",
    "no_keyword_match": "No listings in this catalog snapshot matched the search terms.",
}


def clean(text):
    return unicodedata.normalize("NFKC", text).casefold().translate(str.maketrans("‐‑‒–—−", "------"))


def tokens(text):
    return WORD.findall(clean(text))


def fields_dict(raw):
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        try:
            parsed = ast.literal_eval(raw)
        except (ValueError, SyntaxError, TypeError, RecursionError):
            return {}
    if not isinstance(parsed, dict):
        return {}
    return {key: str(value) for key, value in parsed.items()
            if isinstance(key, str) and isinstance(value, (str, int, float)) and str(value).strip()}


def tyre_value(match):
    return f"{match[1]}/{match[2]} R{match[3]}"


def article_value(match):
    return f"{match[1].upper()}-{match[2]}"


def sku_value(match):
    return f"K{match[1]}"


def identifier_query(query):
    code = IDENTIFIER_PREFIX.sub("", query).strip()
    if match := SKU.fullmatch(code):
        return "sku", sku_value(match)
    if match := ARTICLE.fullmatch(code):
        return "article", article_value(match)
    return None


def tyre_values(text):
    return {tyre_value(match) for match in TYRE.finditer(text)}


def vehicle_value(match):
    return VEHICLES[re.sub(r"[\s-]+", "", match[0])]


def letter_sizes(text):
    return {m[0].upper() for m in LETTER_SIZE.finditer(text)} | {SIZE_NAMES[m[1]] for m in SIZE_WORD.finditer(text)}


def shoe_sizes(text):
    text = EU.sub(lambda match: " " + (match[1] or match[2]) + " ", text)
    return {canonical_number(value) for value in SHOE_NUMBER.findall(text)}


def show_value(field, value):
    if field in SPECIFICATIONS:
        return display_value(field, value)
    if field == "shoe_size":
        return f"EU {value}"
    if field == "length_mm":
        return f"{value} mm"
    if field == "capacity_ah":
        return f"{value} Ah"
    return value


def merge_evidence(from_title, attributes):
    checked, values = {}, {}
    for field in from_title.keys() | attributes.keys():
        title_values = from_title.get(field, set())
        attr_values = attributes.get(field, set())
        choices = title_values | attr_values
        values[field] = choices
        if len(choices) == 1:
            origin = "Title + seller attribute" if title_values and attr_values else (
                "Seller attribute" if attr_values else "Listing title"
            )
            checked[field] = (next(iter(choices)), origin)
    return checked, values


PARSERS = {
    "article": lambda text: {article_value(m) for m in ARTICLE.finditer(text)},
    "tyre_size": tyre_values,
    "compat": lambda text: {vehicle_value(m) for m in VEHICLE.finditer(text)},
    "size": letter_sizes,
    "shoe_size": shoe_sizes,
    "length_mm": lambda text: {canonical_number(value) for value in LENGTH.findall(text)},
    "capacity_ah": lambda text: {canonical_number(value) for value in CAPACITY.findall(text)},
    "axle": lambda text: set(AXLE.findall(text)),
}


def listing_evidence(title, category, attributes, families):
    text = clean(title)
    from_title = {"article": PARSERS["article"](text)}
    context = ARTICLE.sub(" ", text)
    if category == APPAREL:
        if FOOTWEAR.search(context):
            from_title["shoe_size"] = shoe_sizes(context)
        elif CLOTHING.search(context):
            from_title["size"] = letter_sizes(context)
    if category == AUTO:
        if TYRE_SUBJECT.search(context):
            from_title["tyre_size"] = tyre_values(context)
        if AUTO_PRODUCT.search(context):
            from_title["compat"] = PARSERS["compat"](context)
        if re.search(r"\b(?:wipers?|blades)\b", context):
            from_title["length_mm"] = PARSERS["length_mm"](context)
        if re.search(r"\b(?:batter(?:y|ies)|accu)\b", context):
            from_title["capacity_ah"] = PARSERS["capacity_ah"](context)
        if re.search(r"\b(?:brakes?|pads)\b", context):
            from_title["axle"] = PARSERS["axle"](context)
    from_attributes = {
        field: parse(clean(attributes[field]))
        for field, parse in PARSERS.items()
        if field in attributes and (category in SCOPE or field == "article")
    }
    title_specs, attribute_specs = listing_specifications(context, attributes, category, families, clean)
    confirmed, values = merge_evidence(from_title | title_specs, from_attributes | attribute_specs)
    # An explicit but unreadable value cannot corroborate a title extraction.
    for field, parsed in (from_attributes | attribute_specs).items():
        if not parsed:
            confirmed.pop(field, None)
    return confirmed, values


class Dictionary:
    def __init__(self, path):
        self.aliases = {}
        self.max_words = 1
        with path.open(encoding="utf-8", newline="") as source:
            for row in csv.DictReader(source):
                term, target = tuple(tokens(row["term"])), tuple(tokens(row["maps_to"]))
                if term and target and term != target:
                    self.aliases[term] = target
                    self.max_words = max(self.max_words, len(term))

    def words(self, text, *, pilot=False):
        original = tokens(text)
        words = []
        i = 0
        while i < len(original):
            length = min(len(original) - i, self.max_words)
            while length > 0:
                mapped = self.aliases.get(tuple(original[i:i + length]))
                if mapped is not None:
                    words.extend(mapped)
                    i += length
                    break
                length -= 1
            else:
                words.append(original[i])
                i += 1
        if pilot:
            words = normalize_english(" ".join(words)).split()
        return frozenset(words)


@dataclass(frozen=True)
class SearchTerms:
    rest: str
    required: dict
    category: str | None
    issue: str | None


def topic_department(group):
    return group if group in DEPARTMENT_DISPLAY_FAMILIES else GROUP_DEPARTMENTS.get(group)


def search_terms(query, *, topic=None, brand=None):
    text = clean(query)
    constraints = {}

    def consume(field, pattern, convert=lambda match: match[0]):
        nonlocal text
        found = {convert(match) for match in pattern.finditer(text)}
        if found:
            constraints.setdefault(field, set()).update(found)
            text = pattern.sub(" ", text)

    consume("article", ARTICLE, article_value)
    consume("sku", SKU, sku_value)
    consume("tyre_size", TYRE, tyre_value)
    # Check delimiters after removing identifiers and valid compound tyre sizes.
    unsupported_measurement = bool(SIGNED_OR_RANGE.search(text) or UNSUPPORTED_MEASUREMENT.search(text))
    department = topic_department(topic.group) if topic else None
    departments = {department} if department else set(brand.departments if brand else ())
    families = {topic.group} if topic else set(brand.focus if brand else ())
    text, extra = search_specifications(text, departments, families, branded=brand is not None)
    constraints.update(extra)
    auto_terms = AUTO_PRODUCT.search(text) or (AUTO_QUALIFIER.search(text) and VEHICLE.search(text))
    is_auto = bool("tyre_size" in constraints or department == AUTO or (not departments and auto_terms))
    is_apparel = not departments or APPAREL in departments
    explicit_footwear = topic and topic.group in {"footwear", "sneakers", "boots"}
    footwear_brand = brand and families.intersection({"footwear", "sneakers", "boots"}) and SHOE_NUMBER.search(text)
    is_shoe = bool(is_apparel and (FOOTWEAR.search(text) or EU.search(text) or explicit_footwear or footwear_brand))
    is_clothing = bool(is_apparel and (CLOTHING.search(text) or (
        brand and APPAREL in departments and (LETTER_SIZE.search(text) or SIZE_WORD.search(text))
    )))
    unsupported_scale = is_shoe and NON_EU_SHOE.search(text)
    unsupported_shoe_fraction = is_shoe and SHOE_FRACTION.search(text)
    if is_auto:
        consume("compat", VEHICLE, vehicle_value)
        if re.search(r"\b(?:wipers?|blades)\b", text):
            consume("length_mm", LENGTH, lambda match: canonical_number(match[1]))
        if re.search(r"\b(?:batter(?:y|ies)|accu)\b", text):
            consume("capacity_ah", CAPACITY, lambda match: canonical_number(match[1]))
        if re.search(r"\b(?:brakes?|pads)\b", text):
            consume("axle", AXLE)
    # A remaining explicit quantity has no field in this product context.
    # Detect it before a bare shoe size could consume its numeric portion.
    if CONTEXTUAL_UNIT.search(text):
        unsupported_measurement = True
    if not is_auto and is_shoe:
        if not (unsupported_scale or unsupported_shoe_fraction or unsupported_measurement):
            consume("shoe_size", EU, lambda match: canonical_number(match[1] or match[2]))
            consume("shoe_size", SHOE_NUMBER, lambda match: canonical_number(match[1]))
    elif not is_auto and is_clothing:
        consume("size", SIZE_WORD, lambda match: SIZE_NAMES[match[1]])
        consume("size", LETTER_SIZE, lambda match: match[0].upper())
    if "size" in constraints or "shoe_size" in constraints:
        text = re.sub(r"\bsize\b", " ", text)
    category = AUTO if is_auto else (APPAREL if is_shoe or is_clothing else None)
    issue = None
    if SPLIT_ARTICLE.search(text):
        issue = "unsupported_format"
    elif unsupported_scale:
        issue = "unsupported_shoe_scale"
    elif unsupported_shoe_fraction or unsupported_measurement:
        issue = "unsupported_measurement"
    elif any(len(values) > 1 for values in constraints.values()) or (is_auto and (is_shoe or is_clothing)):
        issue = "ambiguous_request"
    single = {field: next(iter(values)) for field, values in constraints.items() if len(values) == 1}
    return SearchTerms(text, single, category, issue)


@dataclass(frozen=True)
class Listing:
    sku: str
    title: str
    category: str
    price: str
    title_words: frozenset
    pilot_title_words: frozenset
    confirmed: dict
    attributes: dict
    seller_id: str
    seller_total_listings: str
    listed_at: str

    def public(self, requested, recovered):
        evidence = []
        for field, value in requested.items():
            if field in self.confirmed and self.confirmed[field][0] == value:
                evidence.append({"label": LABELS[field], "value": show_value(field, value),
                                 "source": self.confirmed[field][1]})
        return {"sku": self.sku, "title": self.title, "category": self.category, "price": self.price,
                "evidence": evidence, "recovered": recovered}

    def details(self):
        return {
            "sku": self.sku, "title": self.title, "category": self.category, "price": self.price,
            "attributes": self.attributes, "seller_id": self.seller_id,
            "seller_total_listings": self.seller_total_listings, "listed_at": self.listed_at,
            "source": "Bazario case dataset",
        }


def intersection(groups):
    ordered = sorted(groups, key=len)
    if not ordered or not ordered[0]:
        return set()
    return ordered[0].intersection(*ordered[1:])


@dataclass(frozen=True)
class RelatedResults:
    skus: list[str]
    association: str | None
    alternative_fields: dict | None = None


class SearchIndex:
    def __init__(self, root: Path):
        self.dictionary = Dictionary(root / "synonyms.csv")
        self.listings = {}
        self.keyword = defaultdict(set)
        self.pilot_words = defaultdict(set)
        self.verified = defaultdict(set)
        self.possible = defaultdict(set)
        self.scope = set()
        self.categories = defaultdict(set)
        self.groups = defaultdict(set)
        self.brand_skus = defaultdict(set)
        self.invalid_attributes = 0
        with gzip.open(root / "catalog.csv.gz", "rt", encoding="utf-8", newline="") as catalog:
            for row in csv.DictReader(catalog):
                self.add_listing(row)

    def add_listing(self, row):
        sku, title, category = row["sku"], row["title"], row["category"]
        if sku in self.listings:
            raise ValueError(f"Duplicate SKU in the catalog: {sku}")
        attributes = fields_dict(row["attributes"])
        if row["attributes"] not in {"", "{}"} and not attributes:
            self.invalid_attributes += 1
        attr_words = " ".join(attributes.values())
        words = self.dictionary.words(title)
        for word in words | self.dictionary.words(attr_words):
            self.keyword[word].add(sku)
        self.categories[category].add(sku)
        groups = set(product_groups(clean(title), category))
        for group in groups:
            self.groups[group].add(sku)
        pilot_title = self.dictionary.words(title, pilot=True)
        for word in pilot_title | self.dictionary.words(attr_words, pilot=True):
            self.pilot_words[word].add(sku)
        if category in SCOPE:
            self.scope.add(sku)
        inferred_departments = {GROUP_DEPARTMENTS[group] for group in groups if group in GROUP_DEPARTMENTS}
        if category == OTHER and len(inferred_departments) == 1:
            evidence_category = next(iter(inferred_departments))
        else:
            evidence_category = category
        if brand := catalog_brand(attributes.get("brand", title)):
            self.brand_skus[brand.name].add(sku)
        confirmed, potential = listing_evidence(title, evidence_category, attributes, groups)
        for field, (value, _) in confirmed.items():
            self.verified[field, value].add(sku)
        for field, values in potential.items():
            for value in values:
                self.possible[field, value].add(sku)
        self.listings[sku] = Listing(
            sku, title, category, row["price"], words, pilot_title, confirmed,
            attributes, row["seller_id"], row["seller_total_listings"], row["listed_at"],
        )

    def rank(self, candidates, words, *, pilot):
        if not words:
            return sorted(candidates)

        def key(sku):
            listing = self.listings[sku]
            title_words = listing.pilot_title_words if pilot else listing.title_words
            return -len(words & title_words), sku
        return sorted(candidates, key=key)

    def associated_candidates(self, association):
        if association.group in self.categories:
            return self.categories[association.group]
        return self.groups.get(association.group, set())

    def department_candidates(self, departments):
        candidates = set()
        for department in departments:
            candidates.update(self.categories.get(department, ()))
            for family in DEPARTMENT_DISPLAY_FAMILIES.get(department, ()):
                candidates.update(self.groups.get(family, ()))
        return candidates

    def browse_departments(self, candidates, departments):
        remaining = set(candidates)
        batches = []
        for family in dict.fromkeys(
            family for department in departments for family in DEPARTMENT_DISPLAY_FAMILIES.get(department, ())
        ):
            family_skus = remaining.intersection(self.groups.get(family, ()))
            batches.append(sorted(family_skus))
            remaining.difference_update(family_skus)
        return [sku for batch in zip_longest(*batches) for sku in batch if sku is not None] + sorted(remaining)

    def related_tyres(self, requested, words):
        if OTHER_TYRE_VEHICLE.search(requested.rest) or UNPARSED_TYRE_SIZE.search(requested.rest):
            return None
        if requested.required.keys() - {"tyre_size", "compat"}:
            return None
        scopes = [self.groups.get("passenger_tyres", set())]
        scopes.extend(self.verified.get((field, value), set()) for field, value in requested.required.items())
        for qualifier in tyre_qualifiers(requested.rest):
            scopes.extend(self.pilot_words.get(word, set()) for word in self.dictionary.words(qualifier, pilot=True))
        matches = intersection(scopes)
        if not matches:
            return None
        return RelatedResults(
            self.rank(matches, words, pilot=True),
            "Passenger-car tyres",
        )

    def related_vehicle(self, requested, words):
        if requested.required.keys() - {"compat", "length_mm", "capacity_ah", "axle"}:
            return None

        automotive = self.categories.get(AUTO, set()) | self.groups.get("vehicle_products", set())
        candidates = intersection((
            automotive,
            *(self.verified.get((field, value), set()) for field, value in requested.required.items()),
        ))
        topic = associate(requested.rest, automotive=True)
        if topic and topic.group != AUTO:
            candidates.intersection_update(self.associated_candidates(topic))
            if candidates:
                return RelatedResults(self.rank(candidates, words, pilot=True), ASSOCIATION_LABELS[topic.group])
        elif candidates:
            return RelatedResults(self.browse_departments(candidates, (AUTO,)), AUTO)
        return None

    def related_brand(self, brand, requested, association, words):
        if requested.required.keys() & {"sku", "article"}:
            return None
        departments = brand.departments
        candidates = self.department_candidates(departments)
        if association:
            label = ASSOCIATION_LABELS[association.group]
            if association.group in departments:
                departments = (association.group,)
                candidates = self.department_candidates(departments)
            else:
                candidates.intersection_update(self.associated_candidates(association))
        else:
            focus = brand.focus
            label = departments[0] if len(departments) == 1 else None
            if focus:
                candidates.intersection_update(set().union(*(self.groups.get(group, set()) for group in focus)))
                if len(focus) == 1:
                    label = ASSOCIATION_LABELS[focus[0]]
        candidates = intersection((
            candidates,
            *(self.verified.get((field, value), set()) for field, value in requested.required.items()),
        ))
        if not candidates:
            return None
        if association and association.group not in departments:
            return RelatedResults(self.rank(candidates, words, pilot=True), label)
        return RelatedResults(self.browse_departments(candidates, departments), label)

    def related_products(self, requested, association, brand):
        words = self.dictionary.words(requested.rest, pilot=True) - LINK_WORDS
        if requested.required.get("connection") == "bluetooth" and association and association.group == "audio":
            if requested.required.keys() & {"sku", "article"}:
                return None
            # Wireless is a broader alternative. It does not verify the Bluetooth protocol.
            alternative = requested.required | {"connection": "wireless"}
            candidates = intersection((
                self.associated_candidates(association),
                *(self.verified.get((field, value), set()) for field, value in alternative.items()),
            ))
            if candidates:
                return RelatedResults(self.rank(candidates, words, pilot=True), ASSOCIATION_LABELS["audio"], alternative)
            return None
        if TYRE_SUBJECT.search(requested.rest):
            return self.related_tyres(requested, words)
        if brand:
            return self.related_brand(brand, requested, association, words)
        if vehicle_make(requested.rest):
            return self.related_vehicle(requested, words)
        if requested.required:
            if requested.required.keys() & {"sku", "article"} or not requested.required.keys() & SPECIFICATIONS.keys():
                return None
            topic = association or associate(requested.rest, allow_partial=True)
            if not topic or topic_department(topic.group) == AUTO:
                return None
            candidates = intersection((
                self.associated_candidates(topic),
                *(self.verified.get((field, value), set()) for field, value in requested.required.items()),
            ))
            if candidates:
                return RelatedResults(self.rank(candidates, words, pilot=True), ASSOCIATION_LABELS[topic.group])
            return None
        if len(words) < 2 or any(any(ch.isdigit() for ch in word) for word in words):
            return None
        topic = association or associate(requested.rest, allow_partial=True)
        if topic:
            candidates = self.associated_candidates(topic)
            label = ASSOCIATION_LABELS[topic.group]
        else:
            candidates = set().union(*(self.pilot_words.get(word, set()) for word in words))
            label = None
        if candidates:
            return RelatedResults(self.rank(candidates, words, pilot=True), label)
        return None

    def search(self, query, *, offset=0):
        normalized_query = normalize_english(clean(query))
        identifier = identifier_query(normalized_query)
        brand_intent = catalog_brand_intent(normalized_query)
        brand, query_text = brand_intent if brand_intent else (None, normalized_query)
        if SKU.search(query_text) or ARTICLE.search(query_text):
            query_text = re.sub(r"\bfor\s+a\s+gift\b", " ", query_text)
        departments = brand.departments if brand else None
        if not departments and SPECIFICATIONS["model"].pattern.search(query_text):
            departments = (ELECTRONICS,)
        topic = associate(query_text, allow_partial=True, departments=departments)
        requested = search_terms(query_text, topic=topic, brand=brand)
        association = associate(requested.rest, allow_partial=brand is not None, departments=departments)
        association_label = ASSOCIATION_LABELS[association.group] if association else None
        displayed_requirements = requested.required
        related_notice = None
        associated = self.associated_candidates(association) if association else None
        brand_matches = self.brand_skus.get(brand.name, set()) if brand else None
        keywords = self.dictionary.words(normalized_query)
        base = self.rank(intersection(self.keyword.get(word, set()) for word in keywords), keywords, pilot=False)
        pilot = base
        reason = requested.issue
        suppressed = 0
        if identifier:
            field, value = identifier
            displayed_requirements = {field: value}
            if field == "sku":
                base = [value] if value in self.listings else []
            else:
                base = sorted(self.verified.get((field, value), ()))
            pilot = base
            if not pilot:
                reason = "no_exact_match"
        elif requested.issue:
            pilot = []
        elif requested.required:
            sku = requested.required.get("sku")
            article = requested.required.get("article")
            if sku:
                scope = {sku} if sku in self.listings else set()
            elif article:
                scope = self.verified.get(("article", article), set())
            elif requested.category:
                scope = self.categories[requested.category]
            else:
                field, value = next(iter(requested.required.items()))
                scope = self.possible.get((field, value), set())
            if (sku or article) and association and association.group == AUTO:
                associated = associated | self.groups.get("vehicle_products", set())
            residual = association.remaining if association else requested.rest
            words = self.dictionary.words(residual, pilot=True)
            groups = [scope, *(self.pilot_words.get(word, set()) for word in words)]
            if associated is not None:
                groups.append(associated)
            if brand_matches is not None:
                groups.append(brand_matches)
            group = intersection(groups)
            constraints = tuple((field, value) for field, value in requested.required.items() if field != "sku")
            eligible = intersection((group, *(self.verified.get(field, set()) for field in constraints)))
            potential = intersection((group, *(self.possible.get(field, set()) for field in constraints)))
            suppressed = len(potential - eligible)
            # Keep the baseline ordering for hits that satisfy every constraint.
            preserved = [sku for sku in base if sku in eligible]
            pilot = preserved + self.rank(eligible.difference(preserved), words, pilot=True)
            if not pilot:
                reason = "unverified_match" if group else "no_exact_match"
        elif association or brand:
            residual = association.remaining if association else requested.rest
            words = self.dictionary.words(residual, pilot=True) - LINK_WORDS
            groups = []
            if associated is not None:
                groups.append(associated)
            if brand_matches is not None:
                groups.append(brand_matches)
            matches = intersection((*groups, *(self.pilot_words.get(word, set()) for word in words)))
            if association and association.group in DEPARTMENT_DISPLAY_FAMILIES and not words:
                pilot = self.browse_departments(matches, (association.group,))
            else:
                pilot = self.rank(matches, words, pilot=True)
        elif not requested.issue:
            words = self.dictionary.words(normalized_query, pilot=True)
            matches = intersection(self.pilot_words.get(word, set()) for word in words)
            pilot = base + self.rank(matches.difference(base), words, pilot=True)
        if not pilot and not identifier and not requested.issue:
            if related := self.related_products(requested, association, brand):
                pilot = related.skus
                if related.association:
                    association_label = related.association
                related_notice = RELATED_NOTICE
                if related.alternative_fields:
                    displayed_requirements = related.alternative_fields
                suppressed = 0
        if not pilot and not reason:
            reason = "no_keyword_match"

        note = REASONS[reason] if not pilot and reason else None
        suggested_query = None
        if note and reason == "unsupported_format":
            match = SPLIT_ARTICLE.search(clean(query))
            if match:
                correction = f"{match[1].upper()}{match[2].upper()}-{match[3]}"
                note += f" Try {correction}."
                suggested_query = SPLIT_ARTICLE.sub(correction, clean(query), count=1)

        base_top = base[offset:offset + LIMIT]
        pilot_top = pilot[offset:offset + LIMIT]
        base_top20 = set(base[:LIMIT])
        base_all = set(base)
        added = {sku for sku in pilot_top if sku not in base_all}
        return {
            "query": query,
            "offset": offset,
            "page_size": LIMIT,
            "association": association_label,
            "related_notice": related_notice,
            "constraints": [{"label": LABELS[field], "value": show_value(field, value)}
                            for field, value in displayed_requirements.items()],
            "baseline": {"count": len(base), "items": [self.listings[sku].public({}, False) for sku in base_top]},
            "pilot": {"count": len(pilot), "items": [
                self.listings[sku].public(displayed_requirements, sku in added) for sku in pilot_top
            ]},
            "recovered_shown": len(added),
            "new_to_top20": sum(sku not in base_top20 for sku in pilot[:LIMIT]),
            "suppressed_conflicts": suppressed,
            "reason": reason if not pilot else None,
            "note": note,
            "suggested_query": suggested_query,
        }

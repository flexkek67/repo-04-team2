"""Exact catalog fields shared by search queries and listing evidence."""

import re
from dataclasses import dataclass

from bazario.associations import APPAREL, AUTO, BEAUTY, ELECTRONICS, HOME, OTHER


# US and UK catalog searches use commas for thousands and a dot for decimals.
# Also accept grouped spaces and the existing short decimal-comma spelling.
_NUMBER = r"(?:[1-9]\d{0,2}(?:,\d{3})+(?:\.\d+)?|[1-9]\d{0,2}(?: +\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"
_COMMA_GROUPED = re.compile(r"[1-9]\d{0,2}(?:,\d{3})+(?:\.\d+)?")


def canonical_number(value: str) -> str:
    value = value.replace(",", "") if _COMMA_GROUPED.fullmatch(value) else value.replace(",", ".")
    whole, _, fraction = value.replace(" ", "").partition(".")
    fraction = fraction.rstrip("0")
    whole = whole.lstrip("0") or "0"
    return f"{whole}.{fraction}" if fraction else whole


def measurement(units: str) -> re.Pattern:
    return re.compile(r"(?<![\w.,])(" + _NUMBER + r")\s*-?\s*(?:" + units + r")\b")


# These common units have no corresponding indexed evidence. Recognize an
# explicit request before a broad related-category search can drop it.
UNSUPPORTED_MEASUREMENT = measurement(
    r"(?:[kmgt]?b|bytes?|(?:kilo|mega|giga|tera)bytes?)|(?:m|k)?v|(?:milli|kilo)?volts?"
    r"|amps?|amperes?|ma|khz|mhz|ghz|hz|rpm|psi|bar|inches|inch|feet|foot|ft"
    r"|(?:fl\.?\s*)?oz|ounces?|pounds?|lbs?|gallons?|gal|wh|kwh"
)


def words(choices: str, suffix: str = "") -> re.Pattern:
    return re.compile(r"\b(" + choices + r")\b" + suffix)


@dataclass(frozen=True)
class Specification:
    label: str
    pattern: re.Pattern
    departments: tuple[str, ...]
    families: tuple[str, ...] = ()
    unit: str = ""
    brand_qualifier: bool = False


SPECIFICATIONS = {
    "capacity_mah": Specification("Battery capacity", measurement(r"m\s*a\s*h"), (ELECTRONICS,), ("power_banks",), "mAh"),
    "watt": Specification("Power", measurement(r"w|watts?"), (ELECTRONICS,), ("wall_chargers", "chargers"), "W"),
    "length_m": Specification("Cable length", measurement(r"m|metres?|meters?"), (ELECTRONICS,), ("cables",), "m"),
    "connector": Specification("Connector", words(r"micro[ -]*usb|usb[ -]*c|type[ -]*c|lightning(?:[ -]type)?"),
                               (ELECTRONICS,), ("cables", "wall_chargers", "chargers", "power_banks")),
    "connection": Specification("Connection", words(r"bluetooth|wireless|wired"), (ELECTRONICS,), ("audio",)),
    "model": Specification("Device model", words(r"nova[ -]+x2|nova[ -]+x|orion[ -]+1[23]|pixa[ -]+[78]|zentra[ -]+s"),
                           (ELECTRONICS,), ("phone", "phone_cases", "screen_protectors")),
    "diameter_cm": Specification("Diameter", measurement(r"cm|centimetres?|centimeters?"), (HOME,), ("cookware",), "cm"),
    "bed_size": Specification("Bed size", words(r"single|double|king|queen|twin", r"(?:[ -]+size)?"), (HOME,), ("bedding",)),
    "volume_l": Specification("Volume", measurement(r"l|litres?|liters?"), (HOME, OTHER), ("storage", "backpacks"), "L"),
    "volume_ml": Specification("Volume", measurement(r"ml|millilitres?|milliliters?"), (BEAUTY,), ("shampoo", "skincare"), "ml"),
    "hair_type": Specification("Hair type", words(r"dry|oily|normal|colou?red", r"(?:[ -]+hair)?"), (BEAUTY,), ("shampoo",)),
    "skin_type": Specification("Skin type", words(r"dry|oily|sensitive|normal", r"(?:[ -]+skin)?"), (BEAUTY,), ("skincare",)),
    "shade": Specification("Shade", words(r"nude|red|rose|coral"), (BEAUTY,), ("makeup",)),
    "count": Specification("Pack count", measurement(r"pcs?|pieces?|tablets?|capsules?"), (BEAUTY,), ("vitamins",), "pcs"),
    "pieces": Specification("Pieces", measurement(r"pcs?|pieces?|blocks?"), (OTHER,), ("building_toys", "toys"), "pcs"),
    "pages": Specification("Pages", measurement(r"pages?|pp"), (OTHER,), ("notebooks",), "pages"),
    "thickness_mm": Specification("Thickness", measurement(r"mm|millimetres?|millimeters?"), (OTHER,), ("yoga_mats",), "mm"),
    "weight_kg": Specification("Weight", measurement(r"kg|kilograms?"), (OTHER,), ("dog_food", "pets"), "kg"),
    "age": Specification("Age", re.compile(r"(?<![\w.])(\d+)\s*\+(?!\d)"), (OTHER,), ("building_toys", "toys")),
    "breed_size": Specification("Breed size", words(r"small|medium|large", r"(?:[ -]+breeds?)?"), (OTHER,), ("dog_food", "pets")),
    "fit": Specification("Clothing fit", words(r"slim|loose|regular", r"(?:[ -]+fit)?"), (APPAREL,), ("jeans",), brand_qualifier=True),
    "material": Specification("Material", words(r"denim|leather|polyester|cotton|wool|linen|wood|plastic|rattan|metal"),
                              (APPAREL, HOME), brand_qualifier=True),
    "color": Specification("Colour", words(r"beige|black|gr[ea]y|green|red|purple|brown|blue|navy|yellow|pink|white|orange|silver|gold"),
                           (APPAREL, AUTO, ELECTRONICS, HOME, BEAUTY, OTHER), brand_qualifier=True),
}

# Number-and-unit forms can be interpreted without a product type when the unit
# is unique in the catalog. Millimetres and pack counts need category context.
_UNAMBIGUOUS_UNITS = {
    "capacity_mah", "watt", "length_m", "diameter_cm", "volume_l",
    "volume_ml", "pages", "weight_kg",
}
_CONNECTORS = {"microusb": "micro-USB", "usbc": "USB-C", "typec": "USB-C",
               "lightning": "Lightning-type", "lightningtype": "Lightning-type"}


def canonical_value(field: str, value: str) -> str:
    if SPECIFICATIONS[field].unit:
        return canonical_number(value)
    if field == "connector":
        return _CONNECTORS[re.sub(r"[ -]", "", value)]
    if field == "model":
        return " ".join(value.replace("-", " ").split()).title()
    return {"gray": "grey", "coloured": "colored"}.get(value, value)


def display_value(field: str, value: str) -> str:
    if field == "age":
        return value + "+"
    unit = SPECIFICATIONS[field].unit
    return f"{value} {unit}" if unit else value


def literal_values(field: str, text: str) -> set[str]:
    return {canonical_value(field, match[1]) for match in SPECIFICATIONS[field].pattern.finditer(text)}


BED_LINEN = re.compile(r"\bbed[\s-]+linens?\b")


def listing_specifications(text: str, attributes: dict, department: str, families: set[str], clean) -> tuple[dict, dict]:
    from_title, from_attributes = {}, {}
    for field, spec in SPECIFICATIONS.items():
        if field in attributes:
            from_attributes[field] = literal_values(field, clean(attributes[field]))
        general_attribute = spec.brand_qualifier and not spec.families and department in spec.departments
        if families.intersection(spec.families) or (general_attribute and (field != "color" or "makeup" not in families)):
            source = BED_LINEN.sub("bedding", text) if field == "material" else text
            from_title[field] = literal_values(field, source)
    return from_title, from_attributes


def search_specifications(text: str, departments: set[str], families: set[str], *, branded: bool) -> tuple[str, dict]:
    if "bedding" in families:
        text = BED_LINEN.sub("bedding", text)
    requested = {}
    for field, spec in SPECIFICATIONS.items():
        if spec.brand_qualifier and not branded:
            continue
        if departments and not departments.intersection(spec.departments) and field not in _UNAMBIGUOUS_UNITS:
            continue
        if not families.intersection(spec.families):
            if field not in _UNAMBIGUOUS_UNITS and not (spec.brand_qualifier and not spec.families):
                continue
        values = literal_values(field, text)
        if values:
            requested[field] = values
            text = spec.pattern.sub(" ", text)
    return text, requested

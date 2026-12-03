"""English spelling variants and catalog associations for broad queries."""
import re
from dataclasses import dataclass

APPAREL = "Apparel and shoes"
AUTO = "Car parts and accessories"
ELECTRONICS = "Electronics and accessories"
HOME = "Home and garden"
BEAUTY = "Beauty and health"
OTHER = "Other"

DIALECT_WORDS = {
    "tire": "tyres", "tires": "tyres", "tyre": "tyres",
    "colour": "color", "colours": "colors", "gray": "grey",
    "windshield": "windscreen", "windshields": "windscreens",
    "trainer": "sneakers", "trainers": "sneakers", "sneaker": "sneakers",
    "trousers": "pants", "aluminium": "aluminum",
    "colouring": "coloring", "coloured": "colored", "greyish": "grayish",
    "flavour": "flavor", "flavours": "flavors", "millilitre": "milliliter",
    "millilitres": "milliliters", "litre": "liter", "litres": "liters",
    "centimetre": "centimeter", "centimetres": "centimeters",
    "millimetre": "millimeter", "millimetres": "millimeters",
    "metre": "meter", "metres": "meters",
    "jewellery": "jewelry", "pyjamas": "pajamas",
    "organiser": "organizer", "organisers": "organizers",
    "moisturiser": "moisturizer", "moisturisers": "moisturizers",
}

_DEPARTMENTS = {
    APPAREL: ("apparel and shoes", "apparel", "fashion", "clothing and footwear"),
    AUTO: (
        "car parts and accessories", "car part", "car parts", "auto part", "auto parts", "automotive parts",
        "vehicle parts", "automobile parts", "car spares", "auto spares", "carparts",
        "car components", "cars", "car", "auto", "automotive", "vehicle", "vehicles",
    ),
    ELECTRONICS: ("electronics and accessories", "electronics", "electronic accessories", "tech", "gadgets"),
    HOME: ("home and garden", "home goods", "homeware", "housewares", "household", "home"),
    BEAUTY: ("beauty and health", "health and beauty", "beauty", "health", "personal care"),
    OTHER: ("other", "miscellaneous"),
}
_GROUPS = {
    "parts": ("parts", "part", "components", "spare parts", "spares", "replacement parts"),
    "car_accessories": ("car accessories", "auto accessories", "automotive accessories", "vehicle accessories"),
    "car_mats": (
        "carpet", "carpets", "car carpet", "car carpets", "automotive carpet", "carpet mats",
        "mat", "mats", "car mat", "car mats", "car floor mat", "car floor mats", "floor mat", "floor mats",
        "cabin mat", "cabin mats", "rubber liner", "rubber liners", "floor liner", "floor liners",
        "car floor liner", "car floor liners", "carpet floor mats", "auto mat", "auto mats",
    ),
    "tyres": ("tyres", "car tyres", "auto tyres", "automotive tyres"),
    "batteries": ("car battery", "car batteries", "auto battery", "automotive batteries", "starter batteries"),
    "brakes": ("brake pads", "brake pad", "brakes"),
    "filters": ("oil filter", "oil filters", "engine filters"),
    "wipers": ("wiper", "wipers", "wiper blade", "wiper blades", "windscreen wipers", "windscreen wiper"),
    "phone": ("phone", "phones", "phone accessories", "mobile accessories", "cell phones", "mobile phones"),
    "audio": ("headphones", "earphones", "earbuds", "headsets"),
    "chargers": ("chargers", "charging accessories"),
    "cosmetics": ("cosmetics", "makeup", "skin care", "skincare"),
    "clothing": ("clothes", "clothing", "garments"),
    "footwear": ("shoes", "footwear"),
    "garden": ("garden", "outdoor furniture", "garden furniture", "furniture", "garden chair", "garden chairs", "patio chairs"),
    "pets": ("pets", "pet supplies", "pet products"),
    "toys": ("toys", "kids toys"),
    "sports": ("sports", "fitness", "exercise equipment"),
    "stationery": ("stationery", "office supplies", "school supplies"),
    "sneakers": ("sneakers", "running shoe", "running shoes", "sports shoe", "sports shoes", "gym shoes", "athletic shoes"),
    "boots": ("boot", "boots", "booties", "ankle boot", "ankle boots"),
    "hoodies": ("hoodie", "hoodies", "hoody", "hooded sweatshirt", "hooded sweatshirts", "sweatshirt", "sweatshirts"),
    "outerwear": ("outerwear",),
    "jackets": ("jacket", "jackets", "bomber jacket", "bomber jackets"),
    "coats": ("coat", "coats", "parka", "parkas", "overcoat", "overcoats"),
    "jeans": ("jeans", "denims", "denim pants", "denim trousers"),
    "dresses": ("dress", "dresses", "frock", "frocks", "gown", "gowns"),
    "tshirts": ("shirt", "shirts", "t shirt", "t shirts", "tshirt", "tshirts", "tee", "tees", "tee shirt", "tee shirts"),
    "phone_cases": ("phone case", "phone cases", "mobile phone case", "phone cover", "phone covers", "phone bumper"),
    "screen_protectors": (
        "screen protector", "screen protectors", "protective film", "screen guard", "screen guards", "tempered glass",
    ),
    "power_banks": (
        "power bank", "power banks", "powerbank", "powerbanks", "portable charger", "portable chargers",
        "portable battery", "portable batteries", "external battery", "external batteries",
    ),
    "cables": ("cable", "cables", "charging cable", "charging cables", "usb cable", "usb cables", "charging cord", "charging lead"),
    "wall_chargers": ("charger", "wall charger", "wall chargers", "power adapter", "power adapters", "wall plug", "wall plugs"),
    "lights": ("lamp", "lamps", "light", "lights", "lighting", "table lamp", "table lamps", "bedside light", "desk lamp", "desk light"),
    "cookware": ("cookware", "pan", "pans", "frying pan", "frying pans", "skillet", "skillets", "saute pan", "pots and pans"),
    "bedding": ("bedding", "bed linen", "bed linens", "bed sheets", "sheet sets", "duvet sets", "bedding sets"),
    "storage": ("storage", "storage box", "storage boxes", "organizer", "organizers", "container bin", "storage crate"),
    "shampoo": ("shampoo", "shampoos", "hair wash", "hair care", "haircare"),
    "skincare": ("face cream", "face creams", "day cream", "day creams", "moisturizer", "moisturizers", "facial moisturizer"),
    "makeup": ("lipstick", "lipsticks", "lip tint", "lip tints", "lip color", "lip colors"),
    "oral_care": ("oral care", "dental care", "toothbrush", "toothbrushes", "tooth brush", "electric brush", "sonic brush"),
    "vitamins": ("vitamin", "vitamins", "multivitamin", "multivitamins", "supplement", "supplements"),
    "backpacks": ("backpack", "backpacks", "rucksack", "rucksacks", "school bag", "school bags"),
    "building_toys": ("building blocks", "building block", "brick set", "brick sets", "construction toy", "construction toys"),
    "dog_food": ("dog food", "dog foods", "canine feed", "dog kibble", "kibble"),
    "yoga_mats": ("yoga mat", "yoga mats", "yoga rug", "exercise mat", "exercise mats", "fitness mat", "workout mat"),
    "notebooks": ("notebook", "notebooks", "writing pad", "writing pads", "exercise book", "exercise books"),
}

LABELS = {department: department for department in _DEPARTMENTS} | {
    "parts": "Replacement parts", "car_accessories": "Car accessories", "car_mats": "Car mats and floor liners",
    "tyres": "Tyres",
    "batteries": "Car batteries", "brakes": "Brake pads", "filters": "Oil and engine filters",
    "wipers": "Wiper blades", "phone": "Phone accessories", "audio": "Headphones and earphones",
    "chargers": "Charging accessories", "cosmetics": "Cosmetics and skincare",
    "clothing": "Clothing", "footwear": "Footwear", "garden": "Garden and outdoor",
    "pets": "Pet supplies", "toys": "Toys", "sports": "Sports and fitness", "stationery": "Stationery",
    "sneakers": "Sneakers", "boots": "Boots", "hoodies": "Hoodies and sweatshirts", "outerwear": "Outerwear",
    "jackets": "Jackets", "coats": "Coats", "jeans": "Jeans", "dresses": "Dresses", "tshirts": "T-shirts",
    "phone_cases": "Phone cases", "screen_protectors": "Screen protectors", "power_banks": "Power banks",
    "cables": "Cables", "wall_chargers": "Wall chargers", "lights": "Lamps and lighting", "cookware": "Cookware",
    "bedding": "Bedding", "storage": "Storage", "shampoo": "Shampoo", "skincare": "Face creams and moisturizers",
    "makeup": "Lipstick and lip tint", "oral_care": "Oral care", "vitamins": "Vitamins and supplements",
    "backpacks": "Backpacks", "building_toys": "Building toys", "dog_food": "Dog food",
    "yoga_mats": "Yoga and exercise mats", "notebooks": "Notebooks and writing pads",
}
AUTO_DISPLAY_FAMILIES = ("tyres", "car_mats", "brakes", "filters", "wipers", "batteries")
DEPARTMENT_DISPLAY_FAMILIES: dict[str, tuple[str, ...]] = {
    APPAREL: ("sneakers", "jackets", "hoodies", "jeans", "dresses", "boots", "tshirts", "coats"),
    AUTO: AUTO_DISPLAY_FAMILIES,
    ELECTRONICS: ("wall_chargers", "audio", "phone_cases", "screen_protectors", "power_banks", "cables"),
    HOME: ("lights", "cookware", "bedding", "storage", "garden"),
    BEAUTY: ("shampoo", "skincare", "makeup", "oral_care", "vitamins"),
    OTHER: ("building_toys", "dog_food", "backpacks", "notebooks", "yoga_mats"),
}
GROUP_DEPARTMENTS: dict[str, str] = {
    group: department
    for department, groups in DEPARTMENT_DISPLAY_FAMILIES.items()
    for group in groups
} | {
    "parts": AUTO, "car_accessories": AUTO, "passenger_tyres": AUTO, "vehicle_products": AUTO,
    "outerwear": APPAREL, "clothing": APPAREL, "footwear": APPAREL,
    "phone": ELECTRONICS, "chargers": ELECTRONICS, "cosmetics": BEAUTY,
    "pets": OTHER, "toys": OTHER, "sports": OTHER, "stationery": OTHER,
}
_WORD = re.compile(r"[^\W_]+")
_ALIASES = {tuple(alias.split()): group for group, aliases in (_DEPARTMENTS | _GROUPS).items() for alias in aliases}
# Only broad phrases and unambiguous group names can consume part of a longer
# query. For example, "running shoes" keeps its product-specific meaning.
_QUALIFIED = sorted(
    (alias for alias, group in _ALIASES.items()
     if (len(alias) > 1 and (group in _DEPARTMENTS or group in {"parts", "car_accessories", "car_mats"}))
     or alias[0] in {"parts", "clothing", "clothes", "electronics", "carpet", "carpets"}),
    key=lambda alias: (-len(alias), alias),
)
_RELATED_ALIASES = sorted(
    (alias for alias in _ALIASES if alias not in {("mat",), ("mats",), ("part",)}),
    key=lambda alias: (-len(alias), alias),
)
_AUTOMOTIVE_ALIASES = {
    alias: group for alias, group in _ALIASES.items()
    if group in {AUTO, "parts", "car_accessories", "car_mats", "tyres", "batteries", "brakes", "filters", "wipers"}
} | {
    ("accessories",): "car_accessories",
    ("accessory",): "car_accessories",
    ("battery",): "batteries",
    ("batteries",): "batteries",
    ("parts", "and", "accessories"): AUTO,
}
_AUTOMOTIVE_QUALIFIED = sorted(_AUTOMOTIVE_ALIASES, key=lambda alias: (-len(alias), alias))
LINK_WORDS = frozenset({"for", "with", "in", "and", "of", "the", "a", "an", "to", "all"})
_SCOPED_ALIASES = {
    **_ALIASES,
    ("case",): "phone_cases", ("cases",): "phone_cases",
    ("cover",): "phone_cases", ("covers",): "phone_cases",
    ("adapter",): "wall_chargers", ("adapters",): "wall_chargers",
    ("brush",): "oral_care", ("brushes",): "oral_care",
}
_BROAD_GROUPS = {
    "clothing", "footwear", "outerwear", "phone", "chargers", "cosmetics",
    "pets", "toys", "sports", "stationery", "parts", "car_accessories",
}

TYRE_SUBJECT = re.compile(r"\b(?:tyres?|tires?|winter rubber)\b")
OTHER_TYRE_VEHICLE = re.compile(
    r"\b(?:truck|lorr(?:y|ies)|suv|buses|bus|trailer|motorcycle|bicycle|bike|tractor|van|atv)s?\b"
)
_TYRE_QUALIFIER = re.compile(
    r"\b(?:all[ -](?:season|weather|terrain)|off[ -]road|run[ -]flat|"
    r"summer|winter|snow|studded|studless|performance)\b"
)
UNPARSED_TYRE_SIZE = re.compile(
    r"\b(?:\d{3}(?:\s*[/x-]\s*|\s+)\d{2}(?!\d)|\d{5}\s*r\s*\d{1,2}|r\s*\d{2}\b)"
)
_CAR_FAMILIES = {
    "tyres": TYRE_SUBJECT,
    "batteries": re.compile(r"\b(?:(?:car|starter) batter(?:y|ies)|accu(?:mulator)?s?)\b"),
    "brakes": re.compile(r"\b(?:brake (?:pads?|linings?|blocks?)|(?:front|rear) pads|pads (?:front|rear))\b"),
    "filters": re.compile(r"\b(?:oil|engine|lube) filters?\b"),
    "wipers": re.compile(r"\b(?:wipers?|(?:screen|rain) blades)\b"),
}
_ELECTRONIC_FAMILIES = {
    "phone": re.compile(r"\b(?:phone cases?|cases?|screen protectors?|tempered glass|protective films?)\b"),
    "audio": re.compile(r"\b(?:earphones?|headphones?|headsets?|earbuds?)\b"),
    "chargers": re.compile(r"\b(?:chargers?|power banks?|(?:portable|external) batter(?:y|ies)|wall plugs?)\b"),
}
_COSMETICS = re.compile(r"\b(?:face cream|lipstick|lip tint|shampoo)\b")
_EXPLICIT_REPLACEMENT = re.compile(
    r"\b(?:spare|replacement) (?:motors?|belts?|blades?|filters?|pumps?|switches?|"
    r"batter(?:y|ies)|screens?(?!\s+protectors?)|hinges?|seals?|brush heads?)\b"
)
_CAR_MATS = re.compile(r"\b(?:car mats?|cabin mats?|floor mats?|rubber liners?|floor liners?|carpet mats?)\b")
_FOOTWEAR = re.compile(r"\b(?:boots?|trainers?|sneakers?|running shoes?|sport shoes?|gym shoes?)\b")
_CLOTHING = re.compile(r"\b(?:jackets?|coats?|hoodies?|t[ -]?shirts?|tees?|jeans|pants|"
                       r"dress(?:es)?|denims|gowns?|frocks?|bombers?)\b")
_GARDEN = re.compile(r"\b(?:(?:garden|patio|lawn|outdoor) chairs?)\b")
_FAMILY_TITLES = {
    APPAREL: {
        "sneakers": r"sneakers?|trainers?|(?:running|sport|gym|athletic) shoes?",
        "boots": r"boots?|booties",
        "hoodies": r"hoodies?|hoody|hood sweaters?|sweatshirts?",
        "outerwear": r"jackets?|coats?|bombers?|parkas?|overcoats?",
        "jackets": r"jackets?|bombers?",
        "coats": r"coats?|parkas?|overcoats?",
        "jeans": r"jeans|denims|denim pants|denim trousers",
        "dresses": r"dress(?:es)?|frocks?|gowns?",
        "tshirts": r"t[ -]?shirts?|tee(?: shirts?)?|tops?",
    },
    ELECTRONICS: {
        "phone_cases": r"phone cases?|cases?|covers?|bumpers?|shells?",
        "screen_protectors": r"screen protectors?|tempered glass|protective films?",
        "power_banks": r"power[ -]?banks?|(?:portable|external) batter(?:y|ies)|portable chargers?",
        "cables": r"cables?|cords?|leads?",
        "wall_chargers": r"(?<!portable )chargers?|wall plugs?|power adapters?",
    },
    HOME: {
        "lights": r"lamps?|(?:table|desk|bedside) lights?",
        "cookware": r"pans?|skillets?",
        "bedding": r"bed[ -]?linens?|bedding sets?|sheet sets?|duvet sets?",
        "storage": r"storage[ -]?box(?:es)?|container bins?|storage crates?|organi[sz]ers?",
    },
    BEAUTY: {
        "shampoo": r"shampoos?|hair wash",
        "skincare": r"face[ -]?creams?|day creams?|moisturi[sz]ers?",
        "makeup": r"lipsticks?|lip tints?|lip colou?rs?",
        "oral_care": r"tooth[ -]?brush(?:es)?|(?:electric|sonic) brush(?:es)?",
        "vitamins": r"vitamins?|multivitamins?|supplements?",
    },
    OTHER: {
        "backpacks": r"backpacks?|rucksacks?|school bags?",
        "building_toys": r"building[ -]?blocks?|brick sets?|construction (?:sets?|toys?)",
        "dog_food": r"dog[ -]?foods?|canine feed|kibble",
        "yoga_mats": r"yoga[ -]?mats?|exercise mats?|yoga rugs?",
        "notebooks": r"notebooks?|writing pads?|exercise books?",
    },
}
_FAMILY_PATTERNS = {
    department: {name: re.compile(rf"\b(?:{pattern})\b") for name, pattern in patterns.items()}
    for department, patterns in _FAMILY_TITLES.items()
}
_OTHER_PARENT_GROUPS = {
    "building_toys": "toys", "dog_food": "pets", "yoga_mats": "sports", "notebooks": "stationery",
}


@dataclass(frozen=True)
class Association:
    group: str
    remaining: str


def normalize_english(text):
    return _WORD.sub(lambda match: DIALECT_WORDS.get(match[0], match[0]), text)


def tyre_qualifiers(text):
    return {
        "winter" if value == "snow" else value.replace("-", " ")
        for value in _TYRE_QUALIFIER.findall(text)
    }


def associate(text, *, allow_partial=False, automotive=False, departments: tuple[str, ...] | None = None):
    aliases = _AUTOMOTIVE_ALIASES if automotive else _ALIASES
    qualified = _AUTOMOTIVE_QUALIFIED if automotive else (_RELATED_ALIASES if allow_partial else _QUALIFIED)
    if departments is not None:
        within_scope = _AUTOMOTIVE_ALIASES if automotive else _SCOPED_ALIASES
        aliases = {
            alias: group for alias, group in within_scope.items()
            if group in departments or GROUP_DEPARTMENTS.get(group) in departments
        }
        if not automotive and OTHER in departments and AUTO not in departments:
            aliases.update({("mat",): "yoga_mats", ("mats",): "yoga_mats"})
        qualified = sorted(aliases, key=lambda alias: (
            aliases[alias] in _DEPARTMENTS,
            aliases[alias] in _BROAD_GROUPS,
            -len(alias),
            alias,
        ))
    words = tuple(_WORD.findall(text))
    key = tuple(word for word in words if word not in LINK_WORDS)
    # Compound labels containing connectors still work as written.
    for candidate in (words, key):
        if candidate in aliases:
            return Association(aliases[candidate], "")
    for alias in qualified:
        length = len(alias)
        for start in range(len(words) - length + 1):
            if words[start:start + length] == alias:
                remaining = " ".join(word for word in words[:start] + words[start + length:] if word not in LINK_WORDS)
                return Association(aliases[alias], remaining)
    return None


def product_groups(title, category):
    """Assign groups from specific product types, using the actual catalog vocabulary."""
    car_families = [name for name, pattern in _CAR_FAMILIES.items() if pattern.search(title)] if category in {AUTO, OTHER} else []
    yield from car_families
    if car_families or _EXPLICIT_REPLACEMENT.search(title):
        yield "parts"
    if "tyres" in car_families and not OTHER_TYRE_VEHICLE.search(title):
        yield "passenger_tyres"
    is_car_mat = category in {AUTO, OTHER} and _CAR_MATS.search(title)
    if is_car_mat:
        yield "car_mats"
        yield "car_accessories"
    if car_families or is_car_mat:
        yield "vehicle_products"
    if category in {ELECTRONICS, OTHER}:
        for name, pattern in _ELECTRONIC_FAMILIES.items():
            if pattern.search(title):
                yield name
    if category == BEAUTY and _COSMETICS.search(title):
        yield "cosmetics"
    if category in {APPAREL, OTHER}:
        if _FOOTWEAR.search(title):
            yield "footwear"
        elif _CLOTHING.search(title):
            yield "clothing"
    if category in {HOME, OTHER} and _GARDEN.search(title):
        yield "garden"
    departments = _FAMILY_PATTERNS if category == OTHER else (category,)
    for department in departments:
        for name, pattern in _FAMILY_PATTERNS.get(department, {}).items():
            if pattern.search(title):
                yield name
                if name in _OTHER_PARENT_GROUPS:
                    yield _OTHER_PARENT_GROUPS[name]

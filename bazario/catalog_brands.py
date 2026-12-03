"""Recognize retailer brand queries and their relevant catalog departments."""

import re
import unicodedata
from dataclasses import dataclass

from bazario.associations import APPAREL, AUTO, BEAUTY, ELECTRONICS, HOME, OTHER


@dataclass(frozen=True)
class Brand:
    name: str
    departments: tuple[str, ...]
    focus: tuple[str, ...] = ()


_DEPARTMENT_BRANDS = {
    APPAREL: (
        "Nike", "Adidas", "Puma", "New Balance", "Reebok", "ASICS", "Converse", "Vans",
        "Under Armour", "The North Face", "Patagonia", "Levi's", "Zara", "H&M",
        "Uniqlo", "Mango", "Lacoste", "Tommy Hilfiger", "Ralph Lauren", "Calvin Klein",
        "Jordan", "Skechers", "Timberland", "Dr. Martens", "Carhartt", "Columbia",
        "Champion", "Gap", "Hanes", "Fruit of the Loom", "Fila", "Lululemon",
        "Wrangler", "Lee", "Gildan", "Goodfellow & Co.", "All In Motion",
    ),
    AUTO: (
        "Michelin", "Bridgestone", "Goodyear", "Continental", "Pirelli", "Dunlop",
        "Yokohama", "Hankook", "Kumho", "Toyo Tires", "Nokian Tyres", "Falken",
        "Cooper Tires", "BFGoodrich", "Firestone", "Maxxis", "General Tire", "Uniroyal",
        "Valeo", "Denso", "NGK", "ATE", "Brembo", "TRW", "Monroe", "Ferodo",
        "Akebono", "MANN-FILTER", "FRAM", "WIX Filters", "MAHLE", "K&N", "Mobil 1",
        "Castrol", "Shell Helix", "Motul", "Liqui Moly", "Varta", "Exide", "Yuasa",
        "Interstate Batteries", "Duralast", "WeatherTech", "Husky Liners", "Thule",
        "Yakima", "Meguiar's", "Sonax", "Turtle Wax",
    ),
    ELECTRONICS: (
        "Apple", "Sony", "Google", "Microsoft", "Lenovo", "Dell", "HP", "ASUS", "Acer",
        "Xiaomi", "Huawei", "Honor", "OnePlus", "OPPO", "Vivo", "Motorola", "Nokia",
        "JBL", "Logitech", "Anker", "Belkin", "Bose", "Sennheiser", "Canon", "Nikon",
        "TP-Link", "Kingston", "SanDisk", "Razer", "Corsair", "UGREEN", "Spigen",
        "OtterBox", "Baseus", "Soundcore", "Beats",
    ),
    HOME: (
        "IKEA", "Tefal", "Le Creuset", "Lodge", "Pyrex", "CorningWare", "Corelle",
        "Staub", "OXO", "Joseph Joseph", "Brabantia", "Vileda", "Kärcher",
        "Gardena", "Fiskars", "DeWalt", "Makita", "BLACK+DECKER", "Stanley",
        "Bissell", "Shark", "Instant Pot", "KitchenAid", "Cuisinart", "Ninja",
        "Miele", "Whirlpool", "Electrolux", "West Elm", "Pottery Barn",
        "Thermos", "Zwilling", "WMF", "GreenPan", "JYSK",
    ),
    BEAUTY: (
        "L’Oréal Paris", "Maybelline", "Garnier", "Nivea", "Dove", "Olay",
        "Neutrogena", "CeraVe", "La Roche-Posay", "Vichy", "Eucerin", "Cetaphil",
        "Bioderma", "Clinique", "Estée Lauder", "MAC Cosmetics",
        "NYX Professional Makeup", "Revlon", "CoverGirl", "The Ordinary",
        "Pantene", "Head & Shoulders", "TRESemmé", "Oral-B", "Colgate", "Sensodyne",
        "Gillette", "Braun", "Solgar", "Centrum", "NOW Foods", "Nature Made",
        "Nature’s Bounty", "OLLY", "Schwarzkopf",
    ),
    OTHER: (
        "LEGO", "Hasbro", "Mattel", "Fisher-Price", "Playmobil", "Ravensburger",
        "Bandai", "Hot Wheels", "Barbie", "Crayola", "BIC", "Pilot", "Pentel",
        "Moleskine", "Leuchtturm1917", "Paper Mate", "STABILO", "Faber-Castell",
        "Sharpie", "Purina", "Pedigree", "Royal Canin", "Hill’s Science Diet",
        "Iams", "Whiskas", "Friskies", "Trixie", "KONG", "Nylabone",
        "Gaiam", "Manduka", "Eastpak", "Herschel", "JanSport", "Osprey", "Samsonite",
        "Fjällräven",
    ),
}

_MULTIPLE_DEPARTMENTS = {
    "Amazon Basics": (ELECTRONICS, HOME, OTHER),
    "Bosch": (AUTO, HOME, ELECTRONICS),
    "Decathlon": (APPAREL, OTHER),
    "Dyson": (HOME, BEAUTY),
    "Garmin": (ELECTRONICS, AUTO, OTHER),
    "LG": (ELECTRONICS, HOME),
    "Muji": (HOME, OTHER, APPAREL),
    "Panasonic": (ELECTRONICS, HOME, BEAUTY),
    "Philips": (ELECTRONICS, BEAUTY, HOME),
    "Salomon": (APPAREL, OTHER),
    "Samsung": (ELECTRONICS, HOME),
}

_SPELLINGS = {
    "All In Motion": ("AllInMotion",),
    "Amazon Basics": ("AmazonBasics",),
    "Apple": ("iPhone", "iPad", "MacBook", "AirPods"),
    "BFGoodrich": ("BF Goodrich", "B F Goodrich"),
    "BLACK+DECKER": ("Black and Decker", "Black Decker", "Black & Decker", "BlackDecker"),
    "Bridgestone": ("Bridge Stone",),
    "Cooper Tires": ("Cooper Tyres",),
    "CoverGirl": ("Cover Girl",),
    "Dr. Martens": ("Doc Martens", "Dr Martens"),
    "Estée Lauder": ("EsteeLauder",),
    "Fjällräven": ("Fjall Raven",),
    "General Tire": ("General Tyre",),
    "Goodyear": ("Good Year",),
    "Goodfellow & Co.": ("Goodfellow and Co", "Goodfellow Co", "Goodfellow"),
    "H&M": ("HM", "Hennes & Mauritz", "Hennes and Mauritz"),
    "Head & Shoulders": ("Head and Shoulders",),
    "Hill’s Science Diet": ("Hills Science Diet", "Science Diet"),
    "Jordan": ("Air Jordan", "AirJordan"),
    "K&N": ("KN Filters", "K and N"),
    "Kärcher": ("Kaercher",),
    "KitchenAid": ("Kitchen Aid",),
    "L’Oréal Paris": ("L’Oréal", "Loreal", "Loreal Paris"),
    "La Roche-Posay": ("LaRochePosay",),
    "Levi's": ("Levis", "Levi Strauss"),
    "MAC Cosmetics": ("MAC Makeup", "MAC"),
    "MANN-FILTER": ("Mann Filter", "MannFilter"),
    "Maybelline": ("Maybelline New York",),
    "Meguiar's": ("Meguiars",),
    "Mobil 1": ("Mobil One",),
    "Nature’s Bounty": ("Natures Bounty",),
    "New Balance": ("NewBalance",),
    "Nokian Tyres": ("Nokian", "Nokian Tires"),
    "NYX Professional Makeup": ("NYX",),
    "OnePlus": ("One Plus",),
    "Oral-B": ("OralB",),
    "Paper Mate": ("PaperMate",),
    "SanDisk": ("San Disk",),
    "Shell Helix": ("Shell Motor Oil",),
    "STABILO": ("Stabilo Boss",),
    "TP-Link": ("TPLink",),
    "Toyo Tires": ("Toyo Tyres", "Toyo"),
    "Varta": ("Varta Batteries",),
    "WeatherTech": ("Weather Tech",),
    "WIX Filters": ("Wix Filter",),
}

# A bare brand name is a useful query. In a longer query, ambiguous aliases
# require a product term so ordinary words do not take over catalog searches.
_AMBIGUOUS_WORDS = {
    ('apple',): (
        "airpods cable case charger charging earbuds headphones ipad iphone laptop mac "
        "macbook mouse phone tablet usb watch"
    ),
    ('ate',): (
        "auto brake brakes car pad pads part parts rotor rotors"
    ),
    ('beats',): (
        "audio buds earbuds earphones headphones headset solo studio wireless"
    ),
    ('champion',): (
        "apparel clothing hoodie jacket shirt shoes sportswear sweatshirt"
    ),
    ('columbia',): (
        "apparel boots clothing coat fleece hiking jacket shoes vest"
    ),
    ('continental',): (
        "auto car rubber tire tires tyre tyres wheel wheels"
    ),
    ('dove',): (
        "body conditioner cream deodorant hair lotion shampoo skincare soap wash"
    ),
    ('gap',): (
        "apparel clothing hoodie jacket jeans leggings shirt sweatshirt"
    ),
    ('google',): (
        "adapter charger chromebook home nest phone pixel speaker tablet usb"
    ),
    ('honor',): (
        "adapter charger laptop magic phone smartphone tablet usb"
    ),
    ('hp',): (
        "adapter charger desktop laptop monitor mouse notebook printer toner"
    ),
    ('jordan',): (
        "apparel basketball clothing hoodie jacket shoe shoes sneaker sneakers trainers"
    ),
    ('kong',): (
        "cat chew dog pet puppy squeaker toy toys treat treats"
    ),
    ('lee',): (
        "apparel clothing denim jacket jeans shirt shorts trousers"
    ),
    ('lodge',): (
        "cast cookware dutch griddle iron oven pan skillet"
    ),
    ('mac',): (
        "blush concealer cosmetic cosmetics foundation lipstick makeup mascara powder"
    ),
    ('mango',): (
        "apparel clothing coat dress jacket jeans shirt shoes skirt"
    ),
    ('ninja',): (
        "air blender coffee cookware food fryer grill kitchen oven pan processor"
    ),
    ('osprey',): (
        "backpack bag bags daypack hike hiking rucksack travel"
    ),
    ('pedigree',): (
        "canine dog dogs food pet puppy treat treats"
    ),
    ('pilot',): (
        "fountain gel ink marker pen pencil pens refill stationery"
    ),
    ('puma',): (
        "apparel clothing footwear hoodie jacket runner runners running shoe shoes "
        "sneaker sneakers tee trainers"
    ),
    ('shark',): (
        "carpet cleaner cleaning mop robot steam vacuum"
    ),
    ('stanley',): (
        "bottle cup drill hardware mug thermos tool tools tumbler"
    ),
    ('vans',): (
        "apparel clothing footwear hoodie jacket shoe shoes skate sneaker sneakers tee "
        "trainers"
    ),
}
_AMBIGUOUS = {alias: frozenset(words.split()) for alias, words in _AMBIGUOUS_WORDS.items()}

_FOCUS_BRANDS = {
    ("sneakers", "hoodies"): ("Nike", "Adidas", "Puma", "Jordan", "Under Armour", "Reebok"),
    ("sneakers",): ("New Balance", "ASICS", "Converse", "Vans", "Skechers", "Fila"),
    ("tyres",): (
        "Michelin", "Bridgestone", "Goodyear", "Continental", "Pirelli", "Dunlop",
        "Yokohama", "Hankook", "Kumho", "Toyo Tires", "Nokian Tyres", "Falken",
        "Cooper Tires", "BFGoodrich", "Firestone", "Maxxis", "General Tire", "Uniroyal",
    ),
    ("brakes",): ("ATE", "Brembo", "Ferodo", "Akebono"),
    ("batteries",): ("Varta", "Exide", "Yuasa", "Interstate Batteries"),
    ("filters",): ("MANN-FILTER", "FRAM", "WIX Filters", "MAHLE", "K&N"),
    ("car_mats",): ("WeatherTech", "Husky Liners"),
    ("audio",): ("JBL", "Bose", "Sennheiser", "Soundcore", "Beats"),
    ("phone_cases", "cables", "wall_chargers", "audio"): ("Apple",),
    ("phone_cases",): ("Spigen", "OtterBox"),
    ("power_banks", "cables", "wall_chargers"): ("Anker", "Belkin", "UGREEN", "Baseus"),
    ("cookware",): (
        "Tefal", "Le Creuset", "Lodge", "Pyrex", "CorningWare", "Corelle",
        "Staub", "OXO", "Instant Pot", "KitchenAid", "Cuisinart", "Ninja",
        "Zwilling", "WMF", "GreenPan",
    ),
    ("skincare",): (
        "Nivea", "Olay", "Neutrogena", "CeraVe", "La Roche-Posay", "Vichy",
        "Eucerin", "Cetaphil", "Bioderma", "The Ordinary",
    ),
    ("makeup",): ("Maybelline", "MAC Cosmetics", "NYX Professional Makeup", "Revlon", "CoverGirl", "Estée Lauder"),
    ("shampoo",): ("Pantene", "Head & Shoulders", "TRESemmé", "Schwarzkopf"),
    ("oral_care",): ("Oral-B", "Colgate", "Sensodyne"),
    ("vitamins",): ("Solgar", "Centrum", "NOW Foods", "Nature Made", "Nature’s Bounty", "OLLY"),
    ("building_toys",): ("LEGO", "Playmobil"),
    ("dog_food",): ("Royal Canin", "Purina", "Pedigree", "Hill’s Science Diet", "Iams"),
    ("notebooks",): ("Moleskine", "Leuchtturm1917"),
    ("backpacks",): ("Herschel", "Eastpak", "JanSport", "Osprey", "Samsonite", "Fjällräven"),
    ("yoga_mats",): ("Gaiam", "Manduka"),
}
_FOCUS = {name: groups for groups, names in _FOCUS_BRANDS.items() for name in names}

BRANDS = tuple(
    Brand(name, (department,), _FOCUS.get(name, ()))
    for department, names in _DEPARTMENT_BRANDS.items() for name in names
) + tuple(Brand(name, departments, _FOCUS.get(name, ())) for name, departments in _MULTIPLE_DEPARTMENTS.items())

_WORD = re.compile(r"[^\W_]+")


def _fold(word: str) -> str:
    decomposed = unicodedata.normalize("NFKD", word.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _words(text: str) -> tuple[str, ...]:
    return tuple(_fold(word) for word in _WORD.findall(unicodedata.normalize("NFKC", text)))


_BRAND_BY_ALIAS = {
    _words(alias): brand
    for brand in BRANDS
    for alias in (brand.name, *_SPELLINGS.get(brand.name, ()))
}
_MAX_ALIAS_WORDS = max(map(len, _BRAND_BY_ALIAS))


def catalog_brand_intent(query: str) -> tuple[Brand, str] | None:
    """Return the strongest bounded brand and the query with its alias removed."""
    text = unicodedata.normalize("NFKC", query)
    matches = tuple(_WORD.finditer(text))
    words = tuple(_fold(match[0]) for match in matches)
    terms = set(words)
    for length in range(min(_MAX_ALIAS_WORDS, len(words)), 0, -1):
        for start in range(len(words) - length + 1):
            alias = words[start:start + length]
            brand = _BRAND_BY_ALIAS.get(alias)
            context = _AMBIGUOUS.get(alias)
            if brand and (not context or len(words) == length or context & terms):
                before = text[:matches[start].start()].rstrip()
                after = text[matches[start + length - 1].end():].lstrip()
                return brand, f"{before} {after}".strip()
    return None


def catalog_brand(query: str) -> Brand | None:
    """Return the strongest bounded brand name or alias in a query."""
    if intent := catalog_brand_intent(query):
        return intent[0]
    return None

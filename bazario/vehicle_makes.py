"""Common vehicle names and alternate spellings used to identify search intent."""

import re
import unicodedata


_MAKES = {
    "Abarth": (),
    "Acura": (),
    "Alfa Romeo": ("AlfaRomeo",),
    "Alpine": (),
    "Aston Martin": ("AstonMartin",),
    "Audi": (),
    "BAIC": (),
    "Bentley": (),
    "BMW": ("B M W",),
    "Bugatti": (),
    "Buick": (),
    "BYD": ("B Y D",),
    "Cadillac": (),
    "Changan": ("Chang An",),
    "Chery": (),
    "Chevrolet": ("Chevy",),
    "Chrysler": (),
    "Citroën": (),
    "Cupra": (),
    "Dacia": (),
    "Daewoo": (),
    "Daihatsu": (),
    "Denza": (),
    "Dodge": (),
    "Dongfeng": ("Dong Feng",),
    "DS Automobiles": ("DS Auto",),
    "Ferrari": (),
    "Fiat": (),
    "Ford": (),
    "GAC": ("GAC Motor",),
    "Geely": (),
    "Genesis": ("Hyundai Genesis",),
    "GMC": (),
    "Great Wall Motor": ("Great Wall", "GWM"),
    "Haval": (),
    "Holden": (),
    "Honda": (),
    "Hongqi": ("Hong Qi",),
    "Hyundai": (),
    "Infiniti": (),
    "Isuzu": (),
    "JAC": ("JAC Motors",),
    "Jaecoo": (),
    "Jaguar": (),
    "Jeep": (),
    "Jetour": (),
    "Kia": (),
    "KGM": ("KG Mobility", "SsangYong", "Ssang Yong"),
    "Koenigsegg": (),
    "Lada": ("AvtoVAZ", "VAZ"),
    "Lamborghini": ("Lambo",),
    "Lancia": (),
    "Land Rover": ("LandRover", "Range Rover", "RangeRover"),
    "Leapmotor": ("Leap Motor",),
    "Lexus": (),
    "Li Auto": ("Li Xiang", "LiXiang"),
    "Lincoln": (),
    "Lotus": (),
    "Lucid": ("Lucid Motors", "Lucid Air", "Lucid Gravity"),
    "Lynk & Co": ("Lynk and Co", "Lynk Co", "LynkCo"),
    "Mahindra": ("Mahindra and Mahindra", "Mahindra Mahindra"),
    "Maruti Suzuki": ("Maruti",),
    "Maserati": (),
    "Mazda": (),
    "McLaren": ("Mc Laren",),
    "Mercedes-Benz": ("Mercedes", "MercedesBenz", "Mercedes AMG", "Mercedes Maybach"),
    "MG": ("MG Motor",),
    "MINI": ("Mini Cooper", "Mini Countryman", "Mini Clubman", "Mini Paceman"),
    "Mitsubishi": (),
    "Nio": (),
    "Nissan": (),
    "Omoda": (),
    "Opel": (),
    "Pagani": (),
    "Perodua": (),
    "Peugeot": (),
    "Polestar": (),
    "Porsche": (),
    "Proton": (),
    "Ram": ("Ram Trucks", "Dodge Ram", "Ram 1500", "Ram 2500", "Ram 3500"),
    "Renault": (),
    "Rimac": (),
    "Rivian": (),
    "Rolls-Royce": ("RollsRoyce",),
    "Saab": (),
    "SEAT": ("Seat Ibiza", "Seat Leon", "Seat Ateca", "Seat Arona"),
    "Škoda": (),
    "Smart": ("Smart Fortwo", "Smart Forfour"),
    "Subaru": (),
    "Suzuki": (),
    "Tata": ("Tata Motors",),
    "Tesla": (),
    "Toyota": (),
    "TVR": (),
    "UAZ": (),
    "Vauxhall": (),
    "VinFast": ("Vin Fast",),
    "Volkswagen": ("Volks Wagen", "VW", "V W"),
    "Volvo": (),
    "XPeng": ("X Peng",),
    "Zeekr": (),
}
VEHICLE_MAKE_COUNT = len(_MAKES)

_WORD = re.compile(r"[^\W_]+")
_AMBIGUOUS = {
    (name,) for name in (
        "alpine", "dodge", "genesis", "holden", "lotus", "lucid", "mg", "mini", "proton", "ram", "seat",
        "smart", "tata",
    )
}
_AUTO_WORDS = {
    "auto", "automotive", "brake", "brakes", "bumper", "car", "cars", "exhaust", "headlight",
    "headlights", "rim", "rims", "tire", "tires", "tyre", "tyres", "vehicle", "vehicles", "wheel",
    "wheels", "windshield", "windscreen", "wiper", "wipers",
}
_AUTO_PHRASES = {
    ("cabin", "mat"), ("cabin", "mats"), ("engine", "filter"), ("floor", "liner"), ("floor", "liners"),
    ("floor", "mat"), ("floor", "mats"), ("oil", "filter"), ("oil", "filters"),
}


def _words(text: str) -> tuple[str, ...]:
    folded = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(char for char in folded if not unicodedata.combining(char))
    return tuple(_WORD.findall(plain))


_MAKE_BY_ALIAS = {
    _words(alias): make for make, aliases in _MAKES.items() for alias in (make, *aliases)
}
_MAX_ALIAS_WORDS = max(map(len, _MAKE_BY_ALIAS))


def vehicle_make(query: str) -> str | None:
    """Return the first bounded make, preferring a longer alias at the same position."""
    words = _words(query)
    has_auto_context = bool(_AUTO_WORDS.intersection(words)) or any(
        pair in _AUTO_PHRASES for pair in zip(words, words[1:])
    )
    for start in range(len(words)):
        longest = min(_MAX_ALIAS_WORDS, len(words) - start)
        for length in range(longest, 0, -1):
            alias = words[start:start + length]
            make = _MAKE_BY_ALIAS.get(alias)
            if make and (alias not in _AMBIGUOUS or len(words) == length or has_auto_context):
                return make
    return None

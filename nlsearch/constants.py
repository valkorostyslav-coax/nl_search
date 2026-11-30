import re

# --- cache
CACHE_TTL_S = 24 * 3600
NUM_RE = re.compile(r"(?<![\w.])(\d+(?:[.,]\d+)?)(?![\w.])")
SLOT_RE = re.compile(r"\{\{((CITY|NUM)_\d+)\}\}")

# --- chips
ORDER_LABELS = {
    "price": "Price ↑",
    "-price": "Price ↓",
    "-rating": "Rating ↓",
    "distance": "Distance ↑",
    "-created_at": "Newest",
    "check_in": "Check-in ↑",
    "-check_in": "Check-in ↓",
    "total_price": "Total ↑",
    "-total_price": "Total ↓",
}
GROUP_LABELS = {
    "city": "City",
    "type": "Type",
    "price": "Price / night",
    "bedrooms": "Bedrooms",
    "guests": "Guests",
    "amenities": "Amenities",
    "rating": "Rating",
    "instant_book": "Booking",
    "location": "Location",
    "dates": "Dates",
    "ordering": "Sort",
    "status": "Status",
    "total": "Total",
    "guest_name": "Guest",
    "property": "Property",
}

# --- cities
ALIASES: dict[str, str] = {
    "kiev": "Kyiv",
    "kiew": "Kyiv",
    "київ": "Kyiv",
    "києві": "Kyiv",
    "киев": "Kyiv",
    "lvov": "Lviv",
    "lwow": "Lviv",
    "lemberg": "Lviv",
    "львів": "Lviv",
    "львові": "Lviv",
    "львов": "Lviv",
    "odessa": "Odesa",
    "одеса": "Odesa",
    "одесі": "Odesa",
    "одесса": "Odesa",
    "kharkov": "Kharkiv",
    "харків": "Kharkiv",
    "харкові": "Kharkiv",
    "dnepr": "Dnipro",
    "dnipropetrovsk": "Dnipro",
    "дніпро": "Dnipro",
    "дніпрі": "Dnipro",
    "ivano frankivsk": "Ivano-Frankivsk",
    "frankivsk": "Ivano-Frankivsk",
    "франківськ": "Ivano-Frankivsk",
    "івано-франківськ": "Ivano-Frankivsk",
    "івано-франківську": "Ivano-Frankivsk",
    "uzhgorod": "Uzhhorod",
    "ужгород": "Uzhhorod",
    "ужгороді": "Uzhhorod",
    "буковель": "Bukovel",
    "буковелі": "Bukovel",
    "chernovtsy": "Chernivtsi",
    "чернівці": "Chernivtsi",
    "чернівцях": "Chernivtsi",
}

# --- contract
CITIES_CACHE_KEY = "nl:cities"
CITIES_CACHE_TTL_S = 600
#: (low, high) params that must satisfy low <= high.
RANGE_PAIRS: dict[str, tuple[tuple[str, str], ...]] = {
    "properties": (("min_price", "max_price"), ("min_bedrooms", "max_bedrooms")),
    "bookings": (("min_total", "max_total"), ("check_in_from", "check_in_to")),
}

# --- llm
MAX_TOKENS = 4096
MAX_RETRIES = 1
TOKENS_PER_PRICE_UNIT = 1_000_000
#: USD per 1M tokens: (input, output, cache read, cache write 5m)
PRICING: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}

# --- normalize
NEAR_ME_RADIUS_KM = 5.0
FLEXIBLE_WINDOW_NIGHTS = 14  # longer windows ("in December") are not filtered
NEAR_ME_CITY_OPTIONS = 6
PROPERTY_SORT = {
    "price_asc": "price",
    "price_desc": "-price",
    "rating": "-rating",
    "distance": "distance",
    "newest": "-created_at",
}
BOOKING_SORT = {
    "check_in_asc": "check_in",
    "check_in_desc": "-check_in",
    "total_desc": "-total_price",
    "total_asc": "total_price",
    "newest": "-created_at",
}
#: IR field -> chip group, to attach the user's words to each chip.
FIELD_GROUP = {
    "city": "city",
    "property_types": "type",
    "price_min": "price",
    "price_max": "price",
    "price_level": "price",
    "bedrooms_min": "bedrooms",
    "bedrooms_max": "bedrooms",
    "guests": "guests",
    "guests_min": "guests",
    "amenities": "amenities",
    "min_rating": "rating",
    "instant_book": "instant_book",
    "near_me": "location",
    "radius_km": "location",
    "dates": "dates",
    "sort": "ordering",
    "statuses": "status",
    "total_min": "total",
    "total_max": "total",
    "guest_name": "guest_name",
}

# --- pipeline
STATE_SALT = "nlsearch.clarification"
STATE_MAX_AGE_S = 3600
MAX_QUERY_CHARS = 300
CONFIDENCE_FALLBACK = 0.5  # below: classic filter form, prefilled
MAX_MODEL_OPTIONS = 4
NO_FILTERS_CONFIDENCE = 0.3
UNMAPPED_FACTOR, UNMAPPED_FLOOR = 0.88, 0.6
SEVERITY_FACTOR = {"info": 0.97, "warning": 0.85, "error": 0.7}
#: range params -> IR fields, to build contradiction fixes
PARAM_TO_IR = {
    "min_price": "price_min",
    "max_price": "price_max",
    "min_bedrooms": "bedrooms_min",
    "max_bedrooms": "bedrooms_max",
    "min_total": "total_min",
    "max_total": "total_max",
}
FALLBACK_MESSAGES = {
    "timeout": "Smart search took too long.",
    "rate_limited": "Smart search is busy right now.",
    "not_configured": "Smart search is not configured (no API credentials).",
    "connection": "Smart search is unreachable.",
    "refused": "Smart search could not process this request.",
    "truncated": "Smart search could not finish.",
    "malformed_output": "Smart search returned something unexpected.",
}


# --- validate
BLOCKING = {"contradiction", "unknown_city"}
MAX_TEXT_CHARS = 120

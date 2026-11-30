import random
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from .choices import AmenityCode, BookingStatus, PropertyType
from .models import Amenity, Booking, Property

CITIES: dict[str, dict] = {
    "Kyiv": {"lat": 50.4501, "lng": 30.5234, "base": 2200, "weight": 5},
    "Lviv": {"lat": 49.8397, "lng": 24.0297, "base": 1800, "weight": 4},
    "Odesa": {"lat": 46.4825, "lng": 30.7233, "base": 1900, "weight": 4},
    "Kharkiv": {"lat": 49.9935, "lng": 36.2304, "base": 1300, "weight": 2},
    "Dnipro": {"lat": 48.4647, "lng": 35.0462, "base": 1400, "weight": 2},
    "Ivano-Frankivsk": {"lat": 48.9226, "lng": 24.7111, "base": 1200, "weight": 2},
    "Uzhhorod": {"lat": 48.6208, "lng": 22.2879, "base": 1100, "weight": 1},
    "Bukovel": {"lat": 48.3640, "lng": 24.4000, "base": 3000, "weight": 2},
    "Chernivtsi": {"lat": 48.2915, "lng": 25.9403, "base": 1100, "weight": 1},
}
MOUNTAIN_CITIES = {"Bukovel", "Ivano-Frankivsk", "Uzhhorod"}

TYPE_PROFILE: dict[str, dict] = {
    PropertyType.ROOM: {"mult": 0.45, "bedrooms": (1, 1), "weight": 2},
    PropertyType.STUDIO: {"mult": 0.7, "bedrooms": (0, 0), "weight": 3},
    PropertyType.APARTMENT: {"mult": 1.0, "bedrooms": (1, 3), "weight": 6},
    PropertyType.HOUSE: {"mult": 1.6, "bedrooms": (2, 5), "weight": 2},
    PropertyType.CABIN: {"mult": 1.3, "bedrooms": (1, 3), "weight": 2},
    PropertyType.VILLA: {"mult": 3.2, "bedrooms": (3, 6), "weight": 1},
}

ADJECTIVES = ["Cozy", "Sunny", "Modern", "Quiet", "Spacious", "Charming", "Bright", "Stylish", "Rustic", "Elegant"]
LANDMARKS = {
    "Kyiv": ["Podil", "Pechersk", "Obolon", "Khreshchatyk"],
    "Lviv": ["Rynok Square", "Old Town", "Vysokyi Zamok", "Sykhiv"],
    "Odesa": ["Arcadia", "Deribasivska", "Potemkin Stairs", "Lanzheron"],
    "Kharkiv": ["Freedom Square", "Shevchenko Park", "Saltivka"],
    "Dnipro": ["Embankment", "Monastyrskyi Island", "Center"],
    "Ivano-Frankivsk": ["Old Town", "City Lake", "Market Square"],
    "Uzhhorod": ["Castle", "Linden Alley", "Old Town"],
    "Bukovel": ["Ski Lift 1", "Lake", "Polianytsia"],
    "Chernivtsi": ["University", "Olha Kobylianska St", "Theatre Square"],
}
GUESTS = [
    "Olena Kovalenko",
    "Andrii Shevchenko",
    "Iryna Bondarenko",
    "Taras Melnyk",
    "Maria Tkachenko",
    "Dmytro Kravchenko",
    "Sofiia Oliinyk",
    "Bohdan Lysenko",
    "Kateryna Moroz",
    "Oleksii Petrenko",
    "John Smith",
    "Anna Müller",
    "Piotr Nowak",
    "Emma Brown",
    "Lucas Martin",
    "Yulia Savchenko",
]


def _weighted(rng: random.Random, options: dict[str, dict]) -> str:
    keys = list(options)
    return rng.choices(keys, weights=[options[k]["weight"] for k in keys])[0]


def _amenities(rng: random.Random, city: str, ptype: str) -> list[str]:
    chances = {
        AmenityCode.WIFI: 0.92,
        AmenityCode.KITCHEN: 0.1 if ptype == PropertyType.ROOM else 0.8,
        AmenityCode.PARKING: 0.65 if ptype in (PropertyType.HOUSE, PropertyType.VILLA, PropertyType.CABIN) else 0.3,
        AmenityCode.AIR_CONDITIONING: 0.5,
        AmenityCode.WORKSPACE: 0.4,
        AmenityCode.PETS_ALLOWED: 0.3,
        AmenityCode.POOL: 0.7 if ptype == PropertyType.VILLA else 0.06,
        AmenityCode.SAUNA: 0.5 if (ptype == PropertyType.CABIN or city == "Bukovel") else 0.05,
        AmenityCode.SEA_VIEW: 0.45 if city == "Odesa" else 0.0,
        AmenityCode.MOUNTAIN_VIEW: 0.6 if city in MOUNTAIN_CITIES else 0.0,
    }
    return [code for code, p in chances.items() if rng.random() < p]


@transaction.atomic
def seed_demo_data(n_properties: int = 240, n_bookings: int = 450, today: date | None = None, seed: int = 42) -> None:
    """Wipe and re-create demo properties and bookings.

    Args:
        n_properties: Number of properties to create.
        n_bookings: Number of bookings, ~14 months back to 4 ahead.
        today: Reference date for booking dates and statuses.
        seed: Random seed, so the data is the same on every run.
    """
    today = today or timezone.localdate()
    rng = random.Random(seed)  # nosec B311 - demo data, not security

    Booking.objects.all().delete()
    Property.objects.all().delete()
    for code in AmenityCode.values:
        Amenity.objects.get_or_create(code=code)

    properties: list[Property] = []
    amenity_map: list[list[str]] = []
    for _ in range(n_properties):
        city = _weighted(rng, CITIES)
        ptype = _weighted(rng, TYPE_PROFILE)
        profile = TYPE_PROFILE[ptype]
        bedrooms = rng.randint(*profile["bedrooms"])
        price = CITIES[city]["base"] * profile["mult"] * (1 + 0.25 * max(bedrooms - 1, 0)) * rng.uniform(0.7, 1.4)
        properties.append(
            Property(
                title=f"{rng.choice(ADJECTIVES)} {PropertyType(ptype).label.lower()} "
                f"near {rng.choice(LANDMARKS[city])}",
                city=city,
                property_type=ptype,
                price_per_night=int(round(price / 50) * 50),
                bedrooms=bedrooms,
                max_guests=max(1, bedrooms * 2 + rng.choice([0, 0, 1, 2])) if bedrooms else rng.choice([1, 2]),
                rating=round(rng.triangular(3.4, 5.0, 4.6), 2),
                review_count=rng.randint(0, 400),
                instant_book=rng.random() < 0.45,
                lat=CITIES[city]["lat"] + rng.uniform(-0.06, 0.06),
                lng=CITIES[city]["lng"] + rng.uniform(-0.08, 0.08),
            )
        )
        amenity_map.append(_amenities(rng, city, ptype))
    Property.objects.bulk_create(properties)

    through = Property.amenities.through
    through.objects.bulk_create(
        [
            through(property_id=p.pk, amenity_id=code)
            for p, codes in zip(properties, amenity_map, strict=True)
            for code in codes
        ]
    )

    bookings = []
    for _ in range(n_bookings):
        prop = rng.choice(properties)
        check_in = today + timedelta(days=rng.randint(-420, 120))
        nights = rng.choice([1, 2, 2, 3, 3, 4, 5, 7, 10])
        check_out = check_in + timedelta(days=nights)
        if check_out <= today:
            status = BookingStatus.COMPLETED if rng.random() < 0.82 else BookingStatus.CANCELLED
        else:
            status = rng.choices(
                [BookingStatus.CONFIRMED, BookingStatus.PENDING, BookingStatus.CANCELLED], weights=[65, 20, 15]
            )[0]
        bookings.append(
            Booking(
                property=prop,
                guest_name=rng.choice(GUESTS),
                guests=rng.randint(1, prop.max_guests),
                check_in=check_in,
                check_out=check_out,
                status=status,
                total_price=prop.price_per_night * nights,
            )
        )
    Booking.objects.bulk_create(bookings)

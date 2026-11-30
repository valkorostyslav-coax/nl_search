from django.db import models


class PropertyType(models.TextChoices):
    APARTMENT = "apartment", "Apartment"
    HOUSE = "house", "House"
    STUDIO = "studio", "Studio"
    VILLA = "villa", "Villa"
    CABIN = "cabin", "Cabin"
    ROOM = "room", "Room"


class AmenityCode(models.TextChoices):
    WIFI = "wifi", "Wi-Fi"
    PARKING = "parking", "Parking"
    POOL = "pool", "Pool"
    KITCHEN = "kitchen", "Kitchen"
    AIR_CONDITIONING = "air_conditioning", "Air conditioning"
    WORKSPACE = "workspace", "Workspace"
    PETS_ALLOWED = "pets_allowed", "Pets allowed"
    SAUNA = "sauna", "Sauna"
    SEA_VIEW = "sea_view", "Sea view"
    MOUNTAIN_VIEW = "mountain_view", "Mountain view"


class BookingStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    CONFIRMED = "confirmed", "Confirmed"
    CANCELLED = "cancelled", "Cancelled"
    COMPLETED = "completed", "Completed"


#: Bookings in these states block a property's calendar.
BLOCKING_STATUSES = (BookingStatus.PENDING, BookingStatus.CONFIRMED)

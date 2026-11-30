MAX_STAY_NIGHTS = 60
KM_PER_DEG = 111.32

PROPERTY_ORDERING = {
    "price": ("price_per_night", "id"),
    "-price": ("-price_per_night", "id"),
    "-rating": ("-rating", "-review_count", "id"),
    "distance": ("distance_km", "id"),
    "-created_at": ("-created_at", "-id"),
}
BOOKING_ORDERING = {
    "check_in": ("check_in", "id"),
    "-check_in": ("-check_in", "-id"),
    "total_price": ("total_price", "id"),
    "-total_price": ("-total_price", "id"),
    "-created_at": ("-created_at", "-id"),
}

from django.db import models

from .choices import AmenityCode, BookingStatus, PropertyType


class Amenity(models.Model):
    code = models.CharField(max_length=32, primary_key=True, choices=AmenityCode.choices)

    def __str__(self) -> str:
        return self.code


class Property(models.Model):
    title = models.CharField(max_length=200)
    city = models.CharField(max_length=64, db_index=True)
    property_type = models.CharField(max_length=16, choices=PropertyType.choices, db_index=True)
    price_per_night = models.PositiveIntegerField(help_text="UAH per night")
    bedrooms = models.PositiveSmallIntegerField()
    max_guests = models.PositiveSmallIntegerField()
    amenities = models.ManyToManyField(Amenity, related_name="properties", blank=True)
    rating = models.DecimalField(max_digits=3, decimal_places=2)
    review_count = models.PositiveIntegerField(default=0)
    instant_book = models.BooleanField(default=False)
    lat = models.FloatField()
    lng = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "properties"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.title} ({self.city})"


class Booking(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="bookings")
    guest_name = models.CharField(max_length=120)
    guests = models.PositiveSmallIntegerField()
    check_in = models.DateField(db_index=True)
    check_out = models.DateField()
    status = models.CharField(max_length=16, choices=BookingStatus.choices, db_index=True)
    total_price = models.PositiveIntegerField(help_text="UAH for the whole stay")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-check_in"]

    def __str__(self) -> str:
        return f"{self.guest_name} @ {self.property_id} {self.check_in}"

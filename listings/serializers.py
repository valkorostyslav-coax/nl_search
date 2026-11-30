from rest_framework import serializers

from .models import Booking, Property


class PropertySerializer(serializers.ModelSerializer):
    amenities: serializers.SlugRelatedField = serializers.SlugRelatedField(many=True, read_only=True, slug_field="code")
    rating = serializers.FloatField()
    distance_km = serializers.SerializerMethodField()

    class Meta:
        model = Property
        fields = [
            "id",
            "title",
            "city",
            "property_type",
            "price_per_night",
            "bedrooms",
            "max_guests",
            "amenities",
            "rating",
            "review_count",
            "instant_book",
            "lat",
            "lng",
            "distance_km",
        ]

    def get_distance_km(self, obj: Property) -> float | None:
        distance = getattr(obj, "distance_km", None)
        return round(distance, 1) if distance is not None else None


class BookingSerializer(serializers.ModelSerializer):
    property_title = serializers.CharField(source="property.title", read_only=True)
    city = serializers.CharField(source="property.city", read_only=True)
    property_type = serializers.CharField(source="property.property_type", read_only=True)
    nights = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            "id",
            "property",
            "property_title",
            "city",
            "property_type",
            "guest_name",
            "guests",
            "check_in",
            "check_out",
            "nights",
            "status",
            "total_price",
            "created_at",
        ]

    def get_nights(self, obj: Booking) -> int:
        return (obj.check_out - obj.check_in).days
